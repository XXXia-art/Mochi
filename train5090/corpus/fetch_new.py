"""Build the predetermined, text-held-out ordinary-speech pilot for CNVSRC2025."""

import csv
import random
import sys
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BENCH = ROOT / "compare25"
sys.path.insert(0, str(BENCH / "corpus"))
import fetch

TRAIN = ("Fdx", "Fhy", "Fwml", "Mccy", "Mdyf", "Mpc")
VALID = ("Fpxj", "Mwq")


def plan():
    labels = json.loads((BENCH / "labels.json").read_text(encoding="utf-8"))
    with (BENCH / "results/pairs.csv").open(encoding="utf-8-sig", newline="") as f:
        heldout = list(csv.DictReader(f))
    excluded = {int(r["number"]) for r in heldout} | {104}
    banned = {r["ref"] for r in heldout} | {labels["104"]}
    available = sorted(
        int(k) for k, t in labels.items() if int(k) not in excluded and t not in banned
    )
    assert len(available) == 40 and len({labels[str(n)] for n in available}) == 40
    random.Random(5090).shuffle(available)
    rows = []
    for i in range(10):
        for j, s in enumerate(TRAIN):
            n = available[(j % 3) * 10 + i]
            rows.append(dict(split="train", number=n, speaker=s, text=labels[str(n)]))
        if i < 5:
            for j, s in enumerate(VALID):
                n = available[30 + i * 2 + j]
                rows.append(
                    dict(split="valid", number=n, speaker=s, text=labels[str(n)])
                )
    for key in ("speaker", "number", "text"):
        assert not {r[key] for r in rows if r["split"] == "train"} & {
            r[key] for r in rows if r["split"] == "valid"
        }
    assert not {r["text"] for r in rows} & banned
    assert not {r["number"] for r in rows} & excluded
    assert len(rows) == 70
    return rows


def main():
    rows = plan()
    with (HERE / "plan.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    source = HERE / "source.json"
    if not source.exists():
        source.write_bytes(fetch.get(fetch.API))
    metadata = json.loads(source.read_text(encoding="utf-8"))
    assert metadata["metadata"]["license"]["id"] == "cc-by-4.0"
    records = {f["key"][:-4]: f for f in metadata["files"] if f["key"].endswith(".zip")}
    raw = HERE / "input"
    raw.mkdir(exist_ok=True)
    indexes = {}
    for speaker in TRAIN + VALID:
        record = records[speaker]
        file = (
            BENCH
            / "corpus/.zip_index"
            / (speaker + "-" + record["checksum"].split(":")[-1] + ".json")
        )
        if file.exists():
            indexes[speaker] = json.loads(file.read_text(encoding="utf-8"))
        else:
            idx = fetch.directory(
                fetch.API + "/files/" + speaker + ".zip/content", record["size"]
            )
            indexes[speaker] = {str(n): i for n, i in idx.items()}
    expected = sum(indexes[x["speaker"]][str(x["number"])]["length"] for x in rows)
    print("planned byte ranges ≈", expected, flush=True)

    def download(row):
        who = row["speaker"]
        n = row["number"]
        dst = raw / f"{who}_{n}.avi"
        if dst.exists():
            return dst.name, fetch.probe(dst)["nb_frames"]
        entry = indexes[who][str(n)]
        assert entry["name"] == f"{who}/normal/{n}/{n}.avi"
        record = records[who]
        blob = fetch.entry(
            fetch.API + "/files/" + who + ".zip/content", record["size"], entry
        )
        info = fetch.video_only(dst, blob)
        return dst.name, info["nb_frames"]

    with ThreadPoolExecutor(max_workers=7) as pool:
        jobs = {pool.submit(download, row): row for row in rows}
        for future in as_completed(jobs):
            try:
                print("OK", *future.result(), flush=True)
            except Exception as exc:
                print(
                    "FAILED",
                    jobs[future]["speaker"],
                    jobs[future]["number"],
                    str(exc),
                    flush=True,
                )
    print("DONE", len(list(raw.glob("*_???.avi"))))


if __name__ == "__main__":
    main()
