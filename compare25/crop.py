"""Generate matching 25 fps *lossless* ROI videos. No audio and no time trimming."""

from pathlib import Path
import json
import sys
import cv2
import numpy as np
from mochi.face import Tracker
from mochi.video import read_crops


def ensure_roi(src, folder):
    path = folder / (src.stem + ".avi")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return len(read_crops(path))
    with Tracker("../mochi_zh/models") as t:
        c, info = t.video(src)
    tmp = path.with_suffix(".part.avi")
    writer = cv2.VideoWriter(
        str(tmp), cv2.VideoWriter_fourcc(*"FFV1"), 25, (96, 96), True
    )
    assert writer.isOpened()
    for frame in c:
        writer.write(cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR))
    writer.release()
    assert np.array_equal(c, read_crops(tmp))
    tmp.replace(path)
    print(src.stem, len(c), info, flush=True)
    return len(c)


def filelist(paths, output):
    labels = json.loads(Path("labels.json").read_text(encoding="utf-8"))
    units = dict(
        s.split() for s in Path("../mochi_zh/models/char_units.txt").read_text(encoding="utf-8").splitlines()
    )
    lines = []
    for src in paths:
        text = labels[src.stem.split("_")[-1]]
        tokens = " ".join(units.get(c, "1") for c in text)
        n = ensure_roi(src, Path("work/roi"))
        lines.append(f"roi,{src.stem}.avi,{n},{tokens}\n")
    assert lines
    output.write_text("".join(lines))


if __name__ == "__main__":
    cv2.setNumThreads(1)
    filelist([Path(p) for p in sys.argv[2:]], Path(sys.argv[1]))
