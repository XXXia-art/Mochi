"""Collect only unassisted visual results. The plan has no reference sentences."""

import csv
import hashlib
import json
from pathlib import Path
import cv2
import torch
from mochi.recognize import Reader
from mochi.resources import check


def main():
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    folder = Path("../models")
    check(folder)
    reader = Reader(folder)
    root = Path("../compare25")
    keys = [r["id"] for r in csv.DictReader(open(root / "corpus/plan.csv"))]
    assert len(set(keys)) == len(keys) == 60
    with open("visual.jsonl.tmp", "w") as out:
        for i, k in enumerate(keys, 1):
            path = root / "work/roi" / (k + ".avi")
            hyp = reader.file(path, aligned=True, beam=6)
            assert (
                "direct" in hyp
                and hyp["candidates"]
                and hyp["candidates"][0] == hyp["text"]
            )
            record = {
                "id": k,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                **{
                    j: hyp[j]
                    for j in ("frames", "text", "candidates", "direct", "supported")
                },
            }
            print(json.dumps(record, ensure_ascii=False), file=out, flush=True)
            if i % 5 == 0:
                print(i, flush=True)
    Path("visual.jsonl.tmp").replace("visual.jsonl")


if __name__ == "__main__":
    main()
