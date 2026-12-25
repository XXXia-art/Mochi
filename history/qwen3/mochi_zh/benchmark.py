"""Reproduce aggregate Mandarin benchmarks from a separately authorized local corpus.

No corpus or model is fetched here. Only visual frames are used. Only aggregates
are printed. Never use a test split to tune recognizer or threshold parameters.
"""

import argparse
import csv
import json
import random
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np
import torch
from mochi.adapt import Residual
from mochi.personal import calibrate
from mochi.phrase import PhraseBank, han
from mochi.recognize import Reader, difference, transcribe
from mochi.resources import DEFAULT_MODELS, ROOT, check
from mochi.video import read_crops


def metadata(root, suite):
    split = {
        "val": "valid",
        "test": "test",
        "short": "train",
        "replication": "train",
        "brief": "train",
    }[suite]
    with (root / f"meta_{split}.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if suite != "short":
        rows.sort(key=lambda r: r["ID"])
        random.Random({"replication": 1207, "brief": 3614}.get(suite, 781)).shuffle(rows)
    for d in rows:
        if re.search("[a-zA-Z0-9]", d["TEXT"]):
            continue
        key = d["ID"]
        yield (key, key.split("_")[0], han(d["TEXT"]))


def protocol(root, suite):
    """List of triples of (learn, select, evaluate), one per speaker."""
    rows = list(metadata(root, suite))
    if suite == "short":
        return [([], [], [r for r in rows if 2 <= len(r[2]) <= 8])]
    if suite == "brief":
        exclude = {te[0][1] for _, __, te in protocol(root, "replication")}
        by = defaultdict(dict)
        for k, s, t in rows:
            if s not in exclude and 3 <= len(t) <= 18:
                by[s].setdefault(t, (k, s, t))
        jobs = []
        for s in sorted(by):
            test = [r for r in by[s].values() if len(r[2]) > 8][:5]
            if len(test) < 5:
                continue
            avoid = {t for _, __, t in test}
            cal = sorted(
                [r for t, r in by[s].items() if t not in avoid], key=lambda d: len(d[2])
            )[:16]
            if len(cal) == 16:
                jobs.append(([r for j, r in enumerate(cal) if j % 4 != 0], cal[::4], test))
        return jobs
    if suite == "replication":
        exclude = {s for k, s, t in rows if 2 <= len(t) <= 8}
        by = defaultdict(dict)
        for k, s, t in rows:
            if s not in exclude and 9 <= len(t) <= 32:
                by[s].setdefault(t, (k, s, t))
        jobs = []
        for s in sorted(by):
            test = [r for r in by[s].values() if len(r[2]) <= 18][:5]
            cal = [r for r in by[s].values() if len(r[2]) >= 19][:16]
            if len(test) == 5 and len(cal) == 16:
                jobs.append((cal[:12], cal[12:], test))
        return jobs
    tests = defaultdict(list)
    count = Counter()
    exclude = set()
    for k, s, t in rows:
        if not 3 <= len(t) <= 32:
            continue
        if len(t) > 15:
            if count[s] >= 4:
                continue
            count[s] += 1
        tests[s].append((k, s, t))
        exclude.add(t)
    extra = defaultdict(dict)
    for k, s, t in rows:
        if len(t) >= 3 and t not in exclude:
            extra[s].setdefault(t, (k, s, t))
    jobs = []
    for s in sorted(tests):
        samples = sorted(extra[s].values(), key=lambda r: len(r[2]) > 36)[:16]
        jobs.append((samples[:12], samples[12:], tests[s]))
    return jobs


def verify(train, valid, test):
    for i, a in enumerate((train, valid, test)):
        for b in (train, valid, test)[i + 1 :]:
            if {r[2] for r in a} & {r[2] for r in b} or {r[0] for r in a} & {r[0] for r in b}:
                raise ValueError("有样本或原句跨分组重复")


def find_videos(root, suite, full):
    if full:
        sub = "full" + suite
    else:
        sub = {
            "short": "processed_train",
            "replication": "processed_train",
            "brief": "processed_train",
        }.get(suite, "processed_" + suite)
    directory = root / sub
    if not directory.is_dir() and suite in ("short", "replication"):
        directory = root / ("micro" if suite == "short" else "fresh21")
    paths = list(directory.rglob("*.mp4"))
    if not directory.is_dir() and suite == "brief":
        paths = list((root / "micro").rglob("*.mp4")) + list((root / "smallstudy").rglob("*.mp4"))
    videos = {}
    for path in paths:
        key = path.stem.removesuffix("_FACE") if full else path.stem
        if key in videos:
            raise ValueError("目录包含同名视频")
        videos[key] = path
    return videos


def bootstrap(per_speaker, y, x, total):
    """Paired cluster bootstrap. Keep each speaker's complete set of clips."""
    data = np.array([[r[y] - r[x], r[total]] for r in per_speaker.values() if r[total]], float)
    if not len(data):
        return {}
    ids = np.random.default_rng(241224).integers(0, len(data), (20000, len(data)))
    res = data[ids].sum(1)
    return {
        "speakers": len(data),
        "delta_pp": 100 * data[:, 0].sum() / data[:, 1].sum(),
        "ci95_pp": (100 * np.quantile(res[:, 0] / res[:, 1], [0.025, 0.975])).tolist(),
        "lower": int((data[:, 0] < 0).sum()),
        "equal": int((data[:, 0] == 0).sum()),
        "higher": int((data[:, 0] > 0).sum()),
    }


def closed_stats(bank, y, ref):
    s = Counter(clips=1)
    for mix, norm, key in ((0, False, "raw"), (0, True, "normalized"), (1, True, "pinyin")):
        ranking = bank.rank(y, mix, normalize=norm)
        index = next(j for j, r in enumerate(ranking) if r.text == ref)
        s[key + "_1"] = int(index == 0)
        s[key + "_3"] = int(index < 3)
    status, choices = bank.decide(ranking)
    s[status] += 1
    s["correct_single"] = int(status == "candidate" and choices[0].text == ref)
    s["incorrect_single"] = int(status == "candidate" and choices[0].text != ref)
    status, others = bank.decide([r for r in ranking if r.text != ref])
    s["absent_single"] = int(status == "candidate")
    s["absent_suggested"] = int(bool(others))
    return s


def dictation_stats(net, h, ref, layer=None, decode=transcribe):
    raw = decode(net, h)
    s = Counter(characters=len(ref), clips=1)

    def count_support(hyp, prefix):
        keep = [c != "□" for c in hyp["supported"]]
        truth = difference(hyp["text"], ref)[1]
        s[prefix + "output"] = len(truth)
        s[prefix + "kept"] = sum(keep)
        s[prefix + "correct_kept"] = sum(x and y for x, y in zip(truth, keep))

    count_support(raw, "")
    for key, txt in (("direct", raw["direct"]), ("final", raw["text"])):
        s[key + "_errors"] = difference(txt, ref)[0]
        s[key + "_exact"] = int(txt == ref)
    if layer is not None:
        current = decode(net, layer(h))
        count_support(current, "personal_")
        for key, txt in (
            ("personal_direct", current["direct"]),
            ("personal_final", current["text"]),
        ):
            s[key + "_errors"] = difference(txt, ref)[0]
            s[key + "_exact"] = int(txt == ref)
    return s


def report(args, reader, features=None):
    reverse = getattr(args, "reverse", False)
    if reverse and (args.suite != "short" or args.only != "closed"):
        raise ValueError("倒放对照请搭配 short --only closed")
    jobs = protocol(args.data, args.suite)
    if not jobs:
        raise ValueError("没有符合条件的记录")
    if args.personal and (args.suite == "short" or args.full or args.only == "closed"):
        raise ValueError("个人校准需要有学习样本的自由听写测试")
    if args.full and args.suite not in ("val", "test"):
        raise ValueError("全脸复核仅适用 val、test")
    if features is None:
        videos = find_videos(args.data, args.suite, args.full)

        def features(row):
            key = row[0]
            if key not in videos:
                raise ValueError("有视频缺失，请检查素材目录是否完整")
            if args.full:
                from mochi.face import Tracker

                with Tracker(reader.folder) as detector:
                    crops, _ = detector.video(videos[key])
            else:
                crops = read_crops(videos[key])
            return reader.features(crops[::-1].copy() if reverse else crops)

    n = 8 if args.suite == "short" else 15
    phrases = sorted({t for a, b, te in jobs for k, s, t in te if len(t) <= n})
    closed = args.only != "free" and args.suite not in ("replication", "brief")
    if args.suite in ("replication", "brief") and args.only == "closed":
        raise ValueError("复测仅评估自由听写")
    bank = PhraseBank(reader.net, phrases) if closed else None
    default = (ROOT / "phrases.txt").read_text(encoding="utf-8").splitlines()
    examples = PhraseBank(reader.net, default) if closed else None
    overall = defaultdict(Counter)
    by = defaultdict(lambda: defaultdict(Counter))

    def tally(k, s, score):
        by[k][s].update(score)
        overall[k].update(score)

    for i, (tr, va, te) in enumerate(jobs):
        verify(tr, va, te)
        if args.full:
            te = [r for r in te if len(r[2]) <= 15][: 2 if args.suite == "test" else 3]
        layer = None
        if args.personal:
            if len(tr) != 12 or len(va) != 4:
                raise ValueError("个人校准样本不足")
            with tempfile.TemporaryDirectory() as td:

                def pack(rows):
                    return [(features(row)[0], row[2]) for row in rows]

                dest = Path(td) / "personal.pt"
                outcome = calibrate(reader.net, pack(tr), pack(va), dest, epochs=args.epochs)
                layer = (
                    Residual.load(dest, reader.net.device)
                    if outcome["saved"]
                    else torch.nn.Identity()
                )
                overall["enrollment"].update(
                    speakers=1, train=len(tr), valid=len(va), saved=int(outcome["saved"])
                )
        for row in te:
            _key, s, t = row
            if args.only == "closed" and len(t) > n:
                continue
            with torch.inference_mode():
                h = features(row)
                if args.only != "closed":
                    st = dictation_stats(reader.net, h, t, layer)
                    tally("free", s, st)
                    if args.suite not in ("replication", "brief"):
                        tally("short_free" if len(t) <= n else "medium_free", s, st)
                if bank and len(t) <= n:
                    y = reader.net.ctc(h)[0]
                    score = closed_stats(bank, y, t)
                    tally("closed", s, score)
                    if len(t) <= 5:
                        tally("closed_up_to_5", s, score)
                    if t not in default:
                        decision, _ = examples.decide(examples.rank(y))
                        overall["default_outside"][decision] += 1
        print(f"完成 {i + 1} / {len(jobs)} 组", file=sys.stderr, flush=True)
    output = {
        "suite": args.suite,
        "counts": dict(overall),
        "epochs": args.epochs if args.personal else 0,
    }
    output["reversed_frames"] = reverse
    if "free" in by:
        output["decoder_delta"] = bootstrap(
            by["free"], "final_errors", "direct_errors", "characters"
        )
        if args.personal:
            output["personal_delta"] = bootstrap(
                by["free"], "personal_final_errors", "final_errors", "characters"
            )
    if "closed" in by:
        output["phrase_count"] = len(phrases)
        output["closed_delta"] = bootstrap(by["closed"], "pinyin_1", "raw_1", "clips")
    return output


def main():
    p = argparse.ArgumentParser(
        description="复核独立评估，仅限已获准使用的本地 Chinese-LiPS 数据"
    )
    p.add_argument("data", type=Path)
    p.add_argument("suite", choices=["val", "test", "short", "replication", "brief"])
    p.add_argument("--models", type=Path, default=DEFAULT_MODELS)
    p.add_argument("--only", choices=["both", "free", "closed"], default="both")
    p.add_argument("--personal", action="store_true")
    p.add_argument("--epochs", type=int, default=5)
    p.add_argument("--full", action="store_true")
    p.add_argument(
        "--reverse", action="store_true", help="在视觉网络前逐帧倒放，仅用于极短口令对照"
    )
    p.add_argument("--threads", type=int, default=3)
    args = p.parse_args()
    torch.set_num_threads(max(args.threads, 1))
    cv2.setNumThreads(1)
    check(args.models)
    print(json.dumps(report(args, Reader(args.models)), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
