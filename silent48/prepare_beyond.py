"""Inspect Beyond Voice labels and index authorized mouth crops. This never downloads data."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIRED = {"tag", "pid", "lang", "session", "set", "task", "code", "phonation", "text"}
SPLIT = {"P01": "train", "P02": "train", "P03": "train", "P04": "valid", "P05": "test"}
MODE = {"1": "Normal", "2": "Whispered", "3": "Silent"}
LEX_SPLIT = {"emotion": ("123", "4", "5"), "command": ("123456", "78", "9A")}
GROUPS = ("train", "valid", "test")


def lexicon():
    with (HERE / "sources/beyond-voice-zh.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        return {(r["task"], r["label_id"]): r["text"] for r in csv.DictReader(f)}


def select(labels: Path, protocol="speaker"):
    if protocol not in ("speaker", "joint"):
        raise ValueError("未知划分方法")
    words = lexicon()
    records, counts, seen = [], Counter(), set()
    with labels.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        if len(set(cols)) != len(cols) or not REQUIRED.issubset(cols):
            raise ValueError("需要作者 make_labels.py 输出的完整表头，列名不能重复")
        for line, row in enumerate(reader, 2):

            def check(value, msg, line=line):
                if not value:
                    raise ValueError(f"第 {line} 行{msg}")

            check(
                None not in row and all(row.get(k) for k in REQUIRED),
                "缺少标签或列数不符",
            )
            r = {k: row[k].strip() for k in REQUIRED}
            pid, lang, tag = r["pid"], r["lang"], r["tag"]
            check(re.fullmatch(r"P(?:0[1-9]|10)", pid), "参与者编号未知")
            check(lang == ("ZH" if pid in SPLIT else "EN"), "语种和参与者不匹配")
            check(tag not in seen, "编号重复")
            seen.add(tag)
            check(re.fullmatch(r"S(?:0[1-9]|1[0-2])", r["session"]), "场次无效")
            task = "emotion" if int(r["session"][1:]) <= 9 else "command"
            check(r["task"] == task, "任务与场次不匹配")
            check(re.fullmatch(r"[0-9]{1,2}", r["set"]), "试次序号无效")
            i = int(r["set"])
            check(1 <= i <= (15 if task == "emotion" else 30), "序号超界")
            check(tag == f"{pid}-{r['session']}-u{i:02d}", "文件编号错误")
            code = r["code"].upper().removesuffix(".0")
            check(
                re.fullmatch(r"[123][123][1-9A]", code) and (task, code[2]) in words,
                "标签码错误",
            )
            mode = {"Silent Speech": "Silent", "Whispering": "Whispered"}.get(
                r["phonation"], r["phonation"]
            )
            check(mode == MODE[code[1]], "发声方式和标签码不匹配")
            if lang != "ZH":
                counts["english_skipped"] += 1
                continue
            check(r["text"] == words[task, code[2]], "中文原句与标签码不匹配")
            if mode != "Silent":
                counts[mode + "_skipped"] += 1
                continue
            counts["zh_silent"] += 1
            part = SPLIT[pid]
            if (
                protocol == "joint"
                and code[2] not in LEX_SPLIT[task][GROUPS.index(part)]
            ):
                counts["joint_holdout_skipped"] += 1
                continue
            counts[part] += 1
            records.append(
                {
                    "tag": tag,
                    "pid": pid,
                    "text": r["text"],
                    "task": task,
                    "part": part,
                    "session": r["session"],
                    "code": code,
                    "phonation": mode,
                    "lang": lang,
                }
            )
    counts["unique_texts"] = len({r["text"] for r in records})
    counts["speakers"] = len({r["pid"] for r in records})
    if not counts["zh_silent"]:
        raise ValueError("没有查到标签一致的普通话无声行")
    return sorted(records, key=lambda r: r["tag"]), dict(counts)


def inspect_crop(path):
    import cv2

    cap = cv2.VideoCapture(str(path))
    digest, n, motion = hashlib.sha256(), 0, False
    try:
        if not cap.isOpened():
            raise ValueError(f"{path.name} 无法打开")
        fps = cap.get(cv2.CAP_PROP_FPS)
        expected = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if not math.isfinite(fps) or not 8 <= fps <= 240:
            raise ValueError(f"{path.name} 无效帧率")
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            if bgr.shape[:2] != (96, 96) or n >= math.ceil(fps * 7):
                raise ValueError(f"{path.name} 需要作者导出的 96×96 短片")
            pixels = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).tobytes()
            if n == 0:
                first = pixels
            else:
                motion |= first != pixels
            digest.update(pixels)
            n += 1
    finally:
        cap.release()
    if (
        not motion
        or not 0.4 <= n / fps <= 7
        or (expected > 0 and abs(expected - n) > 1)
    ):
        raise ValueError(f"{path.name} 画面静止、过短或解码不完整")
    return digest.hexdigest(), n, round(fps, 4)


def export(rows, counts, protocol, mouth, out):
    if not rows:
        raise ValueError("指定划分无符合条件的视频")
    if out.exists():
        raise ValueError("请使用尚不存在的输出目录")
    mouth = mouth.resolve(strict=True)
    out = out.resolve()
    if not mouth.is_dir():
        raise ValueError("嘴部视频目录无效")
    checked, hashes = [], set()
    for row in rows:
        p = mouth / (row["tag"] + ".mp4")
        if p.is_symlink() or not p.is_file():
            raise ValueError(f"{p.name} 不存在或是链接")
        ident, frames, fps = inspect_crop(p)
        if ident in hashes:
            raise ValueError(f"{p.name} 和其他片段的解码画面重复")
        hashes.add(ident)
        try:
            rel = os.path.relpath(p, out)
        except ValueError:
            rel = str(p)
        checked.append(
            dict(video=rel, **row, frames=frames, fps=fps, gray_sha256=ident)
        )
    out.mkdir(parents=True, exist_ok=False)
    for part in GROUPS:
        subset = [r for r in checked if r["part"] == part]
        if not subset:
            continue
        with (out / f"{part}.csv").open("x", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(checked[0]))
            writer.writeheader()
            writer.writerows(subset)
    (out / "report.json").write_text(
        json.dumps(
            {"protocol": protocol, "indexed": len(checked), "counts": counts},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def main():
    args = argparse.ArgumentParser(description="仅处理本地获授权的 Beyond Voice 语料")
    args.add_argument("labels", type=Path, help="作者的 labels.csv")
    args.add_argument(
        "--protocol",
        choices=("speaker", "joint"),
        default="speaker",
        help="speaker 只隔离参与者，joint 同时隔离参与者和原句",
    )
    args.add_argument("--mouth", type=Path, help="作者裁剪的 segments/mouth 目录")
    args.add_argument("--out", type=Path, help="新的清单目录")
    a = args.parse_args()
    if bool(a.out) != bool(a.mouth):
        args.error("--mouth 和 --out 须同时指定")
    try:
        rows, counts = select(a.labels, a.protocol)
        print(
            json.dumps(
                {"protocol": a.protocol, "label_counts": counts},
                ensure_ascii=False,
                indent=2,
            )
        )
        if a.out:
            export(rows, counts, a.protocol, a.mouth, a.out)
            print(f"已索引 {len(rows)} 段，请人工复核口型、对齐及使用范围。")
        else:
            print("只检查了标签，未读取任何视频。")
    except (OSError, ValueError, csv.Error, ImportError) as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
