"""Blind stage, using only visual.jsonl and a local model. No scoring or prompts from labels."""

from pathlib import Path
import json
import time
from fetch_llm import NAME, SHA256, sha256
from mochi.correct import Corrector


def predict():
    path = Path("../models") / NAME
    if sha256(path) != SHA256:
        raise ValueError("Model file verification failed")
    llm = Corrector(path)
    inp = Path("visual.jsonl")
    results = Path("predictions.jsonl")
    partial = Path("predictions.jsonl.tmp")
    rows = [json.loads(s) for s in inp.read_text().splitlines()]
    assert len(rows) == len({r["id"] for r in rows}) == 60
    with partial.open("w", encoding="utf8") as f:
        for i, r in enumerate(rows, 1):
            t = time.monotonic()
            answer = llm.apply({k: r[k] for k in ("text", "candidates", "supported")})
            record = {
                "id": r["id"],
                **answer,
                "seconds": round(time.monotonic() - t, 4),
            }
            print(json.dumps(record, ensure_ascii=False), file=f, flush=True)
            print("Done", i, record["seconds"], flush=True)
    partial.replace(results)
    print("predictions", sha256(results))


if __name__ == "__main__":
    predict()
