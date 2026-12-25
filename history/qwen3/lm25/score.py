"""Only call after predicting. Paired word-level evaluations are character edits in Mandarin."""

import csv
import json
from pathlib import Path
from collections import Counter
import numpy as np
from audit import audit, read_baseline, read_predictions, distance
from fetch_llm import sha256

base = Path("../compare25/results/pairs.csv")
pred = Path("predictions.jsonl")
vis = Path("visual.jsonl")
route = ("before", "selected", "generated", "after")


def score():
    with base.open(encoding="utf-8-sig") as b, pred.open() as p:
        stats = audit(b, p)
    with base.open(encoding="utf-8-sig") as b:
        refs = read_baseline(b)
    with pred.open() as p:
        rows = read_predictions(p)
    visual = {v["id"]: v for v in map(json.loads, vis.read_text().splitlines())}
    intact = {
        t["id"]
        for t in json.loads(Path("../compare25/corpus/audit.json").read_text())[
            "detail"
        ]
        if t["missing_steps"] == 0
    }
    assert len(intact) == 38 and len(rows) == 60 and stats["characters"] == 406
    assert (
        stats["results"]["before"]["errors"] == 175
        and stats["results"]["before"]["exact"] == 11
    )
    assert set(visual) == set(rows)
    detail = []
    for key, (ref, original) in refs.items():
        p = rows[key]
        assert (
            p["before"] == visual[key]["text"] == original
            and p["candidates"] == visual[key]["candidates"]
        )
        assert p["after"] in (p["before"], p["generated"])
        assert (p["reason"] == "accepted") == (p["after"] != original)
        detail.append(
            dict(
                id=key,
                ref=ref,
                **{m: p[m] for m in route},
                **{m + "_err": distance(ref, p[m]) for m in route},
                reason=p["reason"],
                candidates=" / ".join(p["candidates"]),
                supported=visual[key]["supported"],
                seconds=p["seconds"],
                intact=int(key in intact),
            )
        )
    people = sorted({r["id"].split("_")[0] for r in detail})
    assert len(people) == 10
    groups = np.array([people.index(r["id"].split("_")[0]) for r in detail])
    assert np.all(np.bincount(groups) == 6)
    ids = np.random.default_rng(202505).integers(0, len(people), (20000, len(people)))
    chars = np.bincount(groups, weights=[len(r["ref"]) for r in detail])
    denominator = chars[ids].sum(1)
    for k in route:
        result = stats["results"][k]
        delta = np.bincount(
            groups, weights=[r[k + "_err"] - r["before_err"] for r in detail]
        )
        assert int(delta.sum()) == result["errors_delta"]
        boot = 100 * delta[ids].sum(1) / denominator
        result["cer_delta_ci95pp"] = np.percentile(boot, [2.5, 97.5]).tolist()
        result["speakers_better_worse_equal"] = [
            int((delta < 0).sum()),
            int((delta > 0).sum()),
            int((delta == 0).sum()),
        ]
        valid = [r for r in detail if r["intact"]]
        n = sum(len(r["ref"]) for r in valid)
        e = sum(r[k + "_err"] for r in valid)
        result["intact"] = dict(
            clips=len(valid),
            characters=n,
            errors=e,
            cer=100 * e / n,
            exact=sum(r[k] == r["ref"] for r in valid),
        )
        result["rel_error_reduction_pct"] = (
            -100 * result["errors_delta"] / stats["results"]["before"]["errors"]
        )
    stats["decision_counts"] = dict(Counter(p["reason"] for p in rows.values()))
    stats["source_sha256"] = {str(f): sha256(f) for f in (base, vis, pred)}
    seconds = [p["seconds"] for p in rows.values()]
    stats["two_requests_in_seconds"] = {
        "median": float(np.median(seconds)),
        "p95": float(np.percentile(seconds, 95)),
        "sum": sum(seconds),
    }
    with open("comparison.csv", "w", encoding="utf-8-sig", newline="") as out:
        w = csv.DictWriter(out, fieldnames=detail[0].keys())
        w.writeheader()
        w.writerows(detail)
    Path("summary.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n"
    )
    for m, v in stats["results"].items():
        print(
            m,
            v["errors"],
            round(v["cer"], 2),
            v["exact"],
            v["better"],
            v["worse"],
            v.get("cer_delta_ci95pp"),
        )


if __name__ == "__main__":
    score()
