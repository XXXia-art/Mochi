"""Offline recreation of the previous run's shared aligned ROIs, without any text labels."""

import csv
from pathlib import Path
import sys
import cv2

root = Path("../compare25")
sys.path.insert(0, str(root))
from crop import ensure_roi

if __name__ == "__main__":
    cv2.setNumThreads(1)
    manifest = root / "corpus/manifest.csv"
    if manifest.read_bytes() != (root / "corpus/plan.csv").read_bytes():
        raise ValueError("Incomplete manifest")
    rows = list(csv.DictReader(manifest.open()))
    if len(rows) != 60:
        raise ValueError("Expected 60 clips")
    for row in rows:
        ensure_roi(root / "corpus" / row["video"], root / "work/roi")
