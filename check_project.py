"""Offline handoff checks. No downloads, cameras, training, GPU login or model loading."""

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "compare25"))
from verify import distance


def table(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def main():
    if not __debug__:
        raise SystemExit("Run this check without -O.")
    for name in (
        "mochi_zh/start.py",
        "mochi_zh/Mochi-Silent.html",
        "trial/server.py",
        "trial/app.js",
        "trial/offline/Mochi-Capture.html",
        "trial/demo/Mwq_126.avi",
        "train5090/pilot/Mochi-free-speech.html",
        "Start-Mochi.cmd",
        "AGENTS.md",
    ):
        assert (ROOT / name).stat().st_size > 0, name
    for script, *args in [("compare25/verify.py",), ("train5090/bundle.py", "--check")]:
        subprocess.run(
            [sys.executable, "-X", "utf8", "-B", script, *args], cwd=ROOT, check=True
        )
    original = table("compare25/results/pairs.csv")
    pilot = table("train5090/pilot/three.csv")
    manifest = table("train5090/sets/benchmark.csv")
    assert len(pilot) == 60
    for raw, row, sample in zip(original, pilot, manifest, strict=True):
        assert row["id"] == raw["id"] == Path(sample["video"]).stem
        assert row["ref"] == raw["ref"] == sample["text"]
        assert row["current"] == raw["current"] and row["official"] == raw["official"]
        for name in ("candidate", "current", "official"):
            assert distance(row["ref"], row[name]) == int(row[name + "_err"]), row["id"]
    result = json.loads(
        (ROOT / "train5090/pilot/results.json").read_text(encoding="utf-8")
    )
    for path, field in [("before", "current_err"), ("candidate", "candidate_err")]:
        counts = [int(row[field]) for row in pilot]
        assert (
            sum(counts) == result[path]["errors"]
            and counts.count(0) == result[path]["exact"]
        )
        print(path, "errors", sum(counts), "/ 406, exact", counts.count(0), "/ 60")
    assert (
        hashlib.sha256((ROOT / "train5090/pilot/candidate.pt").read_bytes()).hexdigest()
        == "187c99c1e2e85d929fd3e7b4c9e8d7501ca35f42bb7d5c39f52cd709e4960482"
    )
    print("Offline checks passed. No model downloaded or training started.")


if __name__ == "__main__":
    main()
