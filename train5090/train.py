"""A fixed small transfer experiment. No candidate list, audio, or external LM."""

import argparse
import csv
import hashlib
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "mochi_zh" if (HERE / "mochi_zh").is_dir() else HERE.parent / "mochi_zh"
sys.path.insert(0, str(SRC))
from dataclasses import dataclass

from mochi import resources
from run import configure_inference


@dataclass
class Sample:
    path: Path
    speaker: str
    text: str
    digest: str


def splits(root):
    data = {}
    seen_hashes = set()
    seen_text = set()
    for name, n, unique, people in [
        ("train", 60, 30, 6),
        ("valid", 10, 10, 2),
        ("benchmark", 60, 60, 10),
    ]:
        with (root / (name + ".csv")).open(encoding="utf-8-sig") as f:
            records = [
                Sample(root / r["video"], r["speaker"], r["text"], r["sha256"])
                for r in csv.DictReader(f)
            ]
        texts = {s.text for s in records}
        if (len(records), len(texts), len({s.speaker for s in records})) != (
            n,
            unique,
            people,
        ) or "" in texts:
            raise ValueError("划分数量不符 " + name)
        if seen_text & texts:
            raise ValueError("跨组原句重复")
        seen_text.update(texts)
        for s in records:
            if (
                s.path.is_symlink()
                or s.path.suffix.lower() != ".avi"
                or s.path.resolve().parent != root.resolve() / name
            ):
                raise ValueError("视频路径不属于本组 " + s.path.name)
            if (
                s.digest in seen_hashes
                or hashlib.sha256(s.path.read_bytes()).hexdigest() != s.digest
            ):
                raise ValueError("重复或损坏的视频 " + s.path.name)
            seen_hashes.add(s.digest)
        data[name] = records
    if {s.speaker for s in data["train"]} & {s.speaker for s in data["valid"]}:
        raise ValueError("训练与验证说话人重叠")
    trained = {s.speaker for s in data["train"]}
    validated = {s.speaker for s in data["valid"]}
    in_train = sum(s.speaker in trained for s in data["benchmark"])
    in_valid = sum(s.speaker in validated for s in data["benchmark"])
    if (in_train, in_valid) != (36, 12):
        raise ValueError("回归测试的说话人划分错误")
    return data


def write_json(p, obj):
    q = p.with_suffix(".tmp")
    q.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    q.replace(p)


def prepare_models(folder, offline):
    # Crops are pre-aligned. This CLI only needs the two VSR artifacts.
    all_files = resources.FILES
    try:
        resources.FILES = {k: all_files[k] for k in ("cn25.pth", "char_units.txt")}
        if not offline:
            resources.setup(folder)
        resources.check(folder)
    finally:
        resources.FILES = all_files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    parser.add_argument("--models", type=Path, default=resources.DEFAULT_MODELS)
    parser.add_argument("--out", type=Path, default=HERE / "output")
    parser.add_argument(
        "--offline", action="store_true", help="只校验已有识别模型和字表"
    )
    args = parser.parse_args()
    configure_inference(2)
    import torch
    from mochi.adapt import Residual
    from mochi.recognize import Reader, difference
    from mochi.video import read_crops
    from torch import nn
    from torch.nn import functional as F

    device = args.device
    if device == "cuda":
        if (
            not torch.cuda.is_available()
            or "RTX 5090" not in torch.cuda.get_device_name(0)
        ):
            raise RuntimeError("没有检测到可用的 RTX 5090，未在其他设备上自动训练。")
        print(
            "GPU",
            torch.cuda.get_device_name(0),
            torch.cuda.get_device_capability(),
            flush=True,
        )
    data = splits(HERE / "sets")
    prepare_models(args.models, args.offline)
    out = args.out
    out.mkdir(exist_ok=False, parents=True)
    seed = 5090
    rng = random.Random(seed)
    torch.manual_seed(seed)
    reader = Reader(args.models, device)
    net = reader.net
    for w in net.w.values():
        if w.requires_grad:
            w.requires_grad_(False)
    stats = {
        "device": torch.cuda.get_device_name(0) if device == "cuda" else "cpu",
        "torch": str(torch.__version__),
        "seed": seed,
        "beam": 6,
        "split_clips": {k: len(v) for k, v in data.items()},
        "validation": {},
        "loss": [],
    }
    started = time.monotonic()

    def encode(split):
        result = []
        for i, s in enumerate(data[split], 1):
            pixels = read_crops(s.path)
            h = reader.features(pixels)[0].detach().clone()
            result.append((s, h))
            if i % 10 == 0:
                print(split, "已提取视觉特征", i, flush=True)
        return result

    @torch.inference_mode()
    def evaluate(examples, layer):
        reader.adapter = layer
        scores = []
        try:
            for s, h in examples:
                hyp = reader.recognize(h[None], beam=6)["text"]
                err = difference(s.text, hyp)[0]
                scores.append(
                    dict(
                        clip=s.path.stem,
                        speaker=s.speaker,
                        ref=s.text,
                        text=hyp,
                        errors=err,
                    )
                )
        finally:
            reader.adapter = None
        return scores

    def totals(rows):
        count = sum(len(r["ref"]) for r in rows)
        err = sum(r["errors"] for r in rows)
        return dict(
            errors=err,
            chars=count,
            cer_pct=round(100 * err / count, 4),
            exact=sum(r["errors"] == 0 for r in rows),
            clips=len(rows),
        )

    train = encode("train")
    valid = encode("valid")
    baseline = totals(evaluate(valid, None))
    stats["validation"][0] = baseline
    print("验证 · 未训练", baseline, flush=True)
    training = []
    for s, h in train:
        ids = net.labels(s.text)
        if 1 in ids or h.size(0) < len(ids) + sum(a == b for a, b in zip(ids, ids[1:])):
            raise ValueError("标签无法对齐 " + s.path.name)
        training.append((h, ids))
    model = Residual(96).to(device)
    optim = torch.optim.AdamW(model.parameters(), lr=0.001, weight_decay=0.03)
    stats["parameters"] = sum(x.numel() for x in model.parameters())
    rank = None
    for epoch in range(1, 6):
        rng.shuffle(training)
        model.train()
        accum = 0.0
        for k in range(0, len(training), 6):
            group = training[k : k + 6]
            lengths = [h.size(0) for h, _ in group]
            ids = [v for _, v in group]
            x = torch.cat([h for h, _ in group])
            optim.zero_grad(set_to_none=True)
            y = model(x)
            lp = net.ctc(y).log_softmax(-1)
            ctc = F.ctc_loss(
                nn.utils.rnn.pad_sequence(lp.split(lengths)),
                torch.tensor([t for seq in ids for t in seq], device=device),
                torch.tensor(lengths),
                torch.tensor([len(seq) for seq in ids]),
                blank=0,
            )
            att = []
            for enc, seq in zip(y.split(lengths), ids):
                front = net.decoder(enc[None]).score([seq])[0]
                back = net.decoder(enc[None], reverse=True).score([seq[::-1]])[0]
                att.append(-(0.75 * front + 0.25 * back) / (len(seq) + 1))
            loss = (
                0.65 * ctc
                + 0.35 * torch.stack(att).mean()
                + 0.15 * (y - x).square().mean()
            )
            if not torch.isfinite(loss):
                raise ValueError("训练损失异常")
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 3.0, error_if_nonfinite=True)
            optim.step()
            accum += loss.item() * len(group)
        stats["loss"].append(accum / len(training))
        print("轮次", epoch, "损失", stats["loss"][-1], flush=True)
        if epoch in (1, 3, 5):
            score = totals(evaluate(valid, model.eval()))
            stats["validation"][epoch] = score
            order = (score["errors"], -score["exact"], epoch)
            if rank is None or order < rank:
                rank = order
                model.save(out / "candidate.pt")
            print("验证 · 第", epoch, "轮", score, flush=True)
        write_json(out / "progress.json", stats)
    stats["chosen"] = rank[2]
    stats["passed_valid"] = (
        rank[0] < baseline["errors"] and -rank[1] >= baseline["exact"]
    )
    selected = Residual.load(out / "candidate.pt", device)
    stats["auto_deploy"] = False
    print("冻结候选，验证是否通过", stats["passed_valid"], flush=True)
    write_json(out / "progress.json", stats)
    check_set = encode("benchmark")
    base = evaluate(check_set, None)
    trial = evaluate(check_set, selected)
    known = {s.speaker for split in ("train", "valid") for s in data[split]}
    for label, results in [("before", base), ("candidate", trial)]:
        stats[label] = totals(results)
        stats[label]["unseen_speakers"] = totals(
            [r for r in results if r["speaker"] not in known]
        )
    pairs = [
        dict(
            clip=a["clip"],
            ref=a["ref"],
            before=a["text"],
            candidate=b["text"],
            old_errors=a["errors"],
            new_errors=b["errors"],
            speaker=a["speaker"],
        )
        for a, b in zip(base, trial, strict=True)
    ]
    with (out / "paired.csv").open("w", encoding="utf-8-sig", newline="") as f:
        table = csv.DictWriter(f, fieldnames=list(pairs[0]))
        table.writeheader()
        table.writerows(pairs)
    stats["paired"] = {
        "better": sum(r["new_errors"] < r["old_errors"] for r in pairs),
        "equal": sum(r["new_errors"] == r["old_errors"] for r in pairs),
        "worse": sum(r["new_errors"] > r["old_errors"] for r in pairs),
    }
    stats["delta_cer_pp"] = round(
        100
        * (stats["candidate"]["errors"] - stats["before"]["errors"])
        / stats["before"]["chars"],
        4,
    )
    stats["seconds"] = round(time.monotonic() - started, 2)
    if device == "cuda":
        stats["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
    write_json(out / "results.json", stats)
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
