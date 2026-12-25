"""Evaluate closed-set commands and out-of-list rejections on a local silent-48 archive."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def validate_metadata(path):
    # Use only after mochi.samples.read_set has bounded the archive and validated pixels.
    with zipfile.ZipFile(path) as z:
        meta = json.loads(z.read("manifest.json"))
    if (meta.get("protocol"), meta.get("language")) != ("mochi-codex-48-v1", "zh-CN"):
        raise ValueError("需要 48 句版无声采集页导出的样本")
    order = load("order.json")
    records = meta["records"]
    if len(records) > len(order) or any(
        r.get("speech_mode") != "silent_self_report"
        or (r["text"], r["part"]) != (p["text"], p["part"])
        for r, p in zip(records, order)
    ):
        raise ValueError("无声确认、原句或采集顺序不符合 48 句方案")
    return len(records)


def score(test, recognize):
    phrases = set((HERE / "phrases.txt").read_text(encoding="utf-8").splitlines())
    neg = load("negatives.json")
    # Decode without the reference and without modifying the command set.
    items = []
    for pixels, ref in test:
        result = recognize(pixels)
        state, text = result["state"], result["text"]
        if state not in ("candidate", "ambiguous", "unknown") or (
            state == "candidate" and text not in phrases
        ):
            raise ValueError("模型返回了意外的口令或状态")
        group = "command" if ref in phrases else ("negated" if ref in neg else "other")
        items.append(
            {
                "group": group,
                "reference": ref,
                "decision": state,
                "suggested": text if state == "candidate" else "",
                "options": result.get("candidates", []),
            }
        )

    def counts(group):
        part = [r for r in items if r["group"] == group]
        d = {
            "clips": len(part),
            "candidate": sum(r["decision"] == "candidate" for r in part),
            "ambiguous": sum(r["decision"] == "ambiguous" for r in part),
            "unknown": sum(r["decision"] == "unknown" for r in part),
        }
        if group == "command":
            d["correct"] = sum(r["suggested"] == r["reference"] for r in part)
            d["wrong_candidate"] = d["candidate"] - d["correct"]
        else:
            d["false_candidate"] = d["candidate"]
            if group == "negated":
                d["opposite_candidate"] = sum(
                    r["suggested"] == neg[r["reference"]] for r in part
                )
                d["opposite_in_options"] = sum(
                    neg[r["reference"]] in r["options"] for r in part
                )
        return d

    return {
        "command": counts("command"),
        "negated": counts("negated"),
        "other": counts("other"),
        "details": items,
    }


def main():
    p = argparse.ArgumentParser(
        description="用默词原版 16 条词表检查命中、歧义和误触，不执行指令"
    )
    p.add_argument("archive", type=Path)
    p.add_argument(
        "--root", type=Path, default=HERE, help="已安装的默词实验台根目录"
    )
    p.add_argument("--models", type=Path, help="本地模型目录")
    a = p.parse_args()
    if not (a.root / "mochi" / "recognize.py").is_file():
        p.error("请用 --root 指定含 mochi 子目录的默词实验台")
    sys.path.insert(0, str(a.root.resolve()))
    import torch

    from mochi.phrase import PhraseBank
    from mochi.recognize import Reader
    from mochi.resources import DEFAULT_MODELS, check
    from mochi.samples import read_set

    torch.set_num_threads(min(4, torch.get_num_threads()))
    parts = read_set(a.archive)
    n = validate_metadata(a.archive)
    folder = a.models or DEFAULT_MODELS
    check(folder)
    reader = Reader(folder)
    bank = PhraseBank(
        reader.net, (HERE / "phrases.txt").read_text(encoding="utf-8").splitlines()
    )
    result = score(
        parts["test"], lambda pixels: reader.recognize(reader.features(pixels), bank)
    )
    print(
        json.dumps(
            {
                "recorded": n,
                "complete": n == 48,
                "speech_mode": "silent_self_report",
                "decoder": "fixed_16_unadapted",
                **result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, ImportError, OSError) as e:
        raise SystemExit(str(e))
