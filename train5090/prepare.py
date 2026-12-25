"""Build a minimal ROI-only data directory. Only public, cropped normal-speech clips."""

import csv
import hashlib
import shutil
from pathlib import Path

base = Path(__file__).resolve().parent
source = base.parent / "compare25"


def write(name, records):
    out = base / "reconstructed"
    (out / name).mkdir(parents=True, exist_ok=True)
    with (out / (name + ".csv")).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["video", "text", "speaker", "sha256"])
        for path, text, who in records:
            clip = out / name / path.name
            shutil.copyfile(path, clip)
            writer.writerow(
                [
                    clip.relative_to(out).as_posix(),
                    text,
                    who,
                    hashlib.sha256(clip.read_bytes()).hexdigest(),
                ]
            )
    print(name, len(records))


if (base / "reconstructed").exists():
    raise SystemExit("reconstructed 已存在。请先另存已有结果。")
if not (source / "work/roi").is_dir() or not (base / "corpus/roi").is_dir():
    raise SystemExit("重制需准备两组 ROI，请按 README.md 操作。日常使用直接读取 sets。")

with (source / "results/pairs.csv").open(encoding="utf-8-sig") as f:
    rows = [
        (source / "work/roi" / (r["id"] + ".avi"), r["ref"], r["speaker"])
        for r in csv.DictReader(f)
    ]
assert len(rows) == 60
write("benchmark", rows)
for split in ("train", "valid"):
    p = base / "corpus" / (split + ".csv")
    if p.exists():
        with p.open(encoding="utf-8-sig") as f:
            write(
                split,
                [
                    (p.parent / r["video"], r["text"], r["speaker"])
                    for r in csv.DictReader(f)
                ],
            )

from train import splits

splits(base / "reconstructed")
