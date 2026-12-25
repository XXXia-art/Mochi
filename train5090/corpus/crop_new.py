"""Resample, align and crop the planned data with the benchmark's original code."""

import csv, os, sys, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "mochi_zh"))
sys.path.insert(0, str(ROOT / "compare25"))
os.chdir(ROOT / "compare25")
import crop

crop.cv2.setNumThreads(1)


def main():
    with (HERE / "plan.csv").open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not (HERE / "input").is_dir():
        raise SystemExit("请先运行 fetch_new.py 准备全部源视频。")
    pending = {r["speaker"] + "_" + r["number"] for r in rows}
    assert len(pending) == len(rows)
    done = {}

    def publish():
        for split in ("train", "valid"):
            tmp = HERE / (split + ".csv.tmp")
            with tmp.open("w", newline="", encoding="utf8") as f:
                w = csv.writer(f)
                w.writerow(("video", "text", "speaker"))
                for r in rows:
                    stem = r["speaker"] + "_" + r["number"]
                    if r["split"] == split and stem in done:
                        w.writerow(("roi/" + stem + ".avi", r["text"], r["speaker"]))
            tmp.replace(HERE / (split + ".csv"))

    start = time.monotonic()
    while pending and time.monotonic() - start < 100:
        for r in rows:
            stem = r["speaker"] + "_" + r["number"]
            src = HERE / "input" / (stem + ".avi")
            if stem not in pending or not src.is_file():
                continue
            try:
                n = crop.ensure_roi(src, HERE / "roi")
                assert n > 0
                done[stem] = n
                publish()
            except Exception:
                print("FAILED", stem, flush=True)
                traceback.print_exc()
            pending.remove(stem)
            start = time.monotonic()
        if pending:
            time.sleep(0.4)
    print(
        "DONE",
        len(done),
        "clips",
        sum(done.values()),
        "frames. MISSING",
        sorted(pending),
    )
    if len(done) != len(rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
