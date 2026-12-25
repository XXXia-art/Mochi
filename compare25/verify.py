"""Recount all scores independently of inference. Requires no video or model."""

import csv
import json
from pathlib import Path
from collections import Counter


def distance(x, y):
    row = list(range(len(x) + 1))
    for j, b in enumerate(y, 1):
        old = row
        row = [j]
        for i, a in enumerate(x, 1):
            row.append(min(row[-1] + 1, old[i] + 1, old[i - 1] + (a != b)))
    return row[-1]


def main():
    path = Path(__file__).resolve().parent
    scores = json.loads((path / "results/scores.json").read_text(encoding="utf-8"))
    rows = list(csv.DictReader((path / "results/pairs.csv").open(encoding="utf-8-sig")))
    plan = list(csv.DictReader((path / "corpus/plan.csv").open()))
    labels = json.loads((path / "labels.json").read_text(encoding="utf-8"))
    assert [r["id"] for r in rows] == [r["id"] for r in plan]
    assert len(rows) == len(set(r["ref"] for r in rows)) == 60
    assert len(set(r["speaker"] for r in rows)) == 10 and set(
        Counter(r["speaker"] for r in rows).values()
    ) == {6}
    assert all(r["ref"] == labels[r["number"]] for r in rows)
    n = sum(len(r["ref"]) for r in rows)
    assert n == 406
    for path, d in scores["results"].items():
        errors = [distance(r["ref"], r[path]) for r in rows]
        assert errors == [int(r[path + "_err"]) for r in rows]
        assert sum(errors) == d["errors"] == d["sub"] + d["insert"] + d["delete"]
        assert errors.count(0) == d["exact"]
        assert abs(100 * sum(errors) / n - d["cer"]) < 1e-8
    for p in scores["paired"] + [scores["geometry_effect"]]:
        a, b = p["a"], p["b"]
        assert p["better"] + p["worse"] + p["equal"] == len(rows)
        assert p["changed"] == sum(r[a] != r[b] for r in rows)
        assert (
            p["errors_delta"]
            == scores["results"][b]["errors"] - scores["results"][a]["errors"]
        )
    assert (
        sum(p["errors_delta"] for p in scores["paired"][1:10])
        == scores["paired"][0]["errors_delta"]
    )
    print(
        f"Checked {len(rows)} paired clips, {n} characters, {len(scores['results'])} paths."
    )


if __name__ == "__main__":
    main()
