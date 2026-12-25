"""Run the unaltered upstream predictor on batches of completed lossless inputs."""

from pathlib import Path
import csv
import sys
import time
import json
import cv2
from crop import ensure_roi, filelist


def planned():
    return {
        r["id"]: Path("corpus") / r["video"]
        for r in csv.DictReader(open("corpus/plan.csv"))
    }


def main(mode):
    cv2.setNumThreads(1)
    files = planned()
    Path("work/roi").mkdir(parents=True, exist_ok=True)
    if mode == "crop":
        done = set()
        while len(done) < len(files):
            for k, path in files.items():
                if k in done or not path.exists():
                    continue
                try:
                    ensure_roi(path, Path("work/roi"))
                except ValueError as exc:
                    print("Tracking failed", k, exc, flush=True)
                    Path(f"work/roi/{k}.failed").write_text(str(exc))
                done.add(k)
            time.sleep(1)
        return
    from upstream import config, predict
    from mochi.resources import check

    check("../mochi_zh/models")
    while True:
        done = set()
        batches = sorted(Path("work").glob("part*.json"))
        for f in batches:
            done.update(json.loads(f.read_text(encoding="utf-8")))
        failed = {s.stem for s in Path("work/roi").glob("*.failed")}
        assert done.isdisjoint(failed) and done | failed <= set(files)
        if len(done | failed) == len(files):
            break
        ready = [
            k for k in files if k not in done and Path(f"work/roi/{k}.avi").exists()
        ]
        if len(ready) < min(6, len(files) - len(done | failed)):
            time.sleep(2)
            continue
        tag = f"part{len(batches):03d}"
        keys = ready[:12]
        filelist([files[k] for k in keys], Path(f"work/{tag}.csv"))
        start = time.monotonic()
        predict.main.__wrapped__(config(tag))
        outputs = json.loads(Path(f"work/{tag}.json").read_text(encoding="utf-8"))
        assert set(outputs) == set(keys)
        print(
            tag,
            "completed",
            len(done) + len(keys),
            "elapsed",
            time.monotonic() - start,
            flush=True,
        )


if __name__ == "__main__":
    main(sys.argv[1])
