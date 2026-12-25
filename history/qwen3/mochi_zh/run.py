"""Run from this directory. 'python run.py --help' lists the available commands."""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

from mochi.resources import DEFAULT_MODELS, check, setup


def say(value):
    print(json.dumps(value, ensure_ascii=False, indent=2), flush=True)


def load_lexicon(net, path):
    if not path:
        return None
    from mochi.phrase import PhraseBank

    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    return PhraseBank(net, [s.strip() for s in lines if s.strip() and not s.startswith("#")])


def manifest(path):
    from mochi.personal import validated_text

    path = Path(path)
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            filename = (path.parent / row["video"]).resolve()
            if not filename.is_file():
                raise ValueError("找不到视频 " + str(filename))
            rows.append((filename, validated_text(row["text"])))
    if not rows:
        raise ValueError("清单为空")
    return rows


def training_pairs(reader, path, aligned):
    from mochi.face import Tracker
    from mochi.video import read_crops

    data = []
    for f, text in manifest(path):
        if aligned:
            frames = read_crops(f)
        else:
            with Tracker(reader.folder) as tracker:
                frames, _ = tracker.video(f)
        data.append((reader.features(frames)[0].cpu(), text))
    return data


def score(reader, path, aligned, beam):
    from mochi.recognize import difference

    rows = manifest(path)
    result = []
    for i, (f, text) in enumerate(rows):
        try:
            pred = reader.file(f, aligned, beam=beam)
            direct, decoded = pred["direct"], pred["text"]
            error = None
        except ValueError as exc:
            direct = decoded = ""
            error = str(exc)
        result.append(
            {
                "index": i + 1,
                "characters": len(text),
                "direct": difference(text, direct)[0],
                "final": difference(text, decoded)[0],
                "failure": error,
            }
        )
    chars = sum(d["characters"] for d in result)
    return {
        "clips": len(result),
        "characters": chars,
        "direct_cer": sum(d["direct"] for d in result) / chars,
        "final_cer": sum(d["final"] for d in result) / chars,
        "exact": sum(d["final"] == 0 for d in result),
        "failures": sum(bool(d["failure"]) for d in result),
        "details": result,
    }


def cli():
    parser = argparse.ArgumentParser(description="默词 · 中文唇读研究台")
    parser.add_argument("--models", type=Path, default=DEFAULT_MODELS, help="本机模型目录")
    parser.add_argument(
        "--threads", type=int, default=min(4, os.cpu_count() or 1), help="CPU 线程数"
    )
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    cmds = parser.add_subparsers(dest="action", required=True)
    cmds.add_parser("setup", help="下载并校验公开研究权重")
    cmds.add_parser("check", help="离线校验模型")
    samples = cmds.add_parser("samples", help="识别离线采样页导出的 ZIP，进行独立测试")
    samples.add_argument("archive", type=Path)
    samples.add_argument("--out", type=Path, help="仅在验证改善时保存到这个新文件")
    samples.add_argument("--epochs", type=int, default=5)
    samples.add_argument("--beam", type=int, default=6)
    read = cmds.add_parser("read", help="识别一个无声视频")
    read.add_argument("video", type=Path)
    read.add_argument("--phrases", type=Path, help="指定后只在已知口令中选择，一行一条")
    train = cmds.add_parser("calibrate", help="用独立学习和验证清单进行个人校准")
    train.add_argument("train", type=Path)
    train.add_argument("valid", type=Path)
    train.add_argument("--out", type=Path, default=Path("personal.pt"))
    train.add_argument("--epochs", type=int, default=5)
    evaluate = cmds.add_parser("evaluate", help="用未参与训练和调参的视频测量字错误率")
    evaluate.add_argument("manifest", type=Path)
    for cmd in [read, evaluate, train]:
        cmd.add_argument(
            "--aligned", action="store_true", help="输入已对齐的 96 像素唇部视频，跳过人脸跟踪"
        )
    lab = cmds.add_parser("lab", help="启动本机摄像头实验台")
    lab.add_argument(
        "--epochs", type=int, default=5, help="个人校准轮数上限，默认 5，可用 15 做较长实验"
    )
    lab.add_argument("--port", type=int, default=17624)
    for cmd in [read, lab]:
        cmd.add_argument(
            "--llm", type=Path, metavar="QWEN_GGUF", help="可选本地 Qwen3-4B-Instruct-2507 中文纠错，保留原文"
        )
    for cmd in [read, evaluate, lab]:
        cmd.add_argument("--beam", type=int, default=6)
        cmd.add_argument("--adapter", type=Path, help="已有个人校准文件")
    a = parser.parse_args()
    if a.action == "read" and a.llm and a.phrases:
        parser.error("--llm 只用于自由听写，不能与 --phrases 一起使用")
    if hasattr(a, "epochs") and not 1 <= a.epochs <= 100:
        raise ValueError("学习轮数范围为 1 到 100")
    if hasattr(a, "beam") and not 1 <= a.beam <= 64:
        raise ValueError("搜索宽度范围为 1 到 64")
    if a.action == "setup":
        print("仅供非商业研究和个人学习。详情请见 NOTICE.md。")
        setup(a.models)
        print("准备完成。")
        return
    check(a.models)
    if a.action == "check":
        print("三个模型文件均已通过校验。")
        return
    import cv2
    import torch

    torch.set_num_threads(max(1, a.threads))
    cv2.setNumThreads(1)
    from mochi.recognize import Reader

    reader = Reader(a.models, a.device, getattr(a, "adapter", None))
    corrector = None
    if getattr(a, "llm", None):
        from mochi.correct import Corrector

        corrector = Corrector(a.llm, threads=max(1, a.threads))
    if a.action == "read":
        if not a.video.is_file():
            raise ValueError("请指定本地视频文件")
        bank = load_lexicon(reader.net, a.phrases)
        result = reader.file(a.video, a.aligned, bank, a.beam)
        if corrector is not None:
            result["correction"] = corrector.apply(result)
        say(result)
    elif a.action == "samples":
        from mochi.samples import evaluate_bundle

        summary = evaluate_bundle(
            reader,
            a.archive,
            a.out,
            a.epochs,
            a.beam,
            progress=lambda s: print(s, file=sys.stderr),
        )
        say(summary)
        score = summary["test"]
        print(
            f"独立测试共 {score['clips']} 段，{score['characters']} 字。自由听写字错误率 {score['cer']['base_final']:.1%} → {score['cer']['current_final']:.1%}。",
            file=sys.stderr,
        )
        print(
            f"整句全对 {score['exact']['base_final']} → {score['exact']['current_final']} 句。",
            file=sys.stderr,
        )
        print(
            f"当前输出 {score['support']['output']} 字，保守标字保留 {score['support']['kept']} 字，保留字中对齐正确 {score['support']['correct']} 字。",
            file=sys.stderr,
        )
        if not summary["calibrated"]:
            print("没有可用的验证改进，沿用原模型。", file=sys.stderr)
        if summary["file_saved"]:
            print("已保存个人校准文件。请妥善保管。", file=sys.stderr)
    elif a.action == "calibrate":
        from mochi.personal import calibrate

        if a.out.exists():
            raise ValueError("输出文件已存在，请用 --out 指定新的文件名")
        train_set = training_pairs(reader, a.train, a.aligned)
        valid = training_pairs(reader, a.valid, a.aligned)
        say(
            calibrate(
                reader.net,
                train_set,
                valid,
                a.out,
                epochs=a.epochs,
                progress=lambda s: print(
                    f"第 {s['epoch']} 轮验证字错误率 {s['cer']:.1%}", file=sys.stderr
                ),
            )
        )
    elif a.action == "evaluate":
        say(score(reader, a.manifest, a.aligned, a.beam))
    elif a.action == "lab":
        from mochi.lab import serve

        serve(reader, a.port, a.beam, a.epochs, corrector=corrector)


if __name__ == "__main__":
    try:
        cli()
    except (FileNotFoundError, ValueError, KeyError, RuntimeError, OSError) as e:
        sys.exit("未完成：" + str(e))
