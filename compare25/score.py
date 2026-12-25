"""Paired analysis. Predictions are made without access to the Mandarin prompts."""

from pathlib import Path
from collections import Counter
import csv
import json
import numpy as np
import editdistance
from pypinyin import lazy_pinyin, Style


def load(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def norm(s):
    return s.replace("<unk>", "□").replace("<blank>", "□")


def edit_cost(ref, text):
    return int(editdistance.eval(ref, text))


def edits(ref, text):
    """Use Levenshtein alignment with diagonal, deletion, insertion tie priority."""
    m, n = len(ref), len(text)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            dp[i][j] = min(
                dp[i - 1][j - 1] + (ref[i - 1] != text[j - 1]),
                dp[i - 1][j] + 1,
                dp[i][j - 1] + 1,
            )
    out = Counter(dict(sub=0, delete=0, insert=0))
    i, j = m, n
    while i or j:
        if i and j and dp[i][j] == dp[i - 1][j - 1] + (ref[i - 1] != text[j - 1]):
            out["sub"] += int(ref[i - 1] != text[j - 1])
            i -= 1
            j -= 1
        elif i and dp[i][j] == dp[i - 1][j] + 1:
            out["delete"] += 1
            i -= 1
        else:
            out["insert"] += 1
            j -= 1
    assert sum(out.values()) == edit_cost(ref, text)
    return out


def pinyin(s):
    return lazy_pinyin(s, style=Style.NORMAL, errors=lambda z: list(z))


def paired(records, a, b):
    speakers = sorted({r["speaker"] for r in records})
    b_minus_a = []
    den = []
    for s in speakers:
        rows = [r for r in records if r["speaker"] == s]
        b_minus_a.append(sum(r[b + "_err"] - r[a + "_err"] for r in rows))
        den.append(sum(len(r["ref"]) for r in rows))
    ids = np.random.default_rng(202505).integers(
        0, len(speakers), (20000, len(speakers))
    )
    diffs = np.array(b_minus_a)[ids].sum(axis=1) / np.array(den)[ids].sum(axis=1)
    delta = np.array([r[b + "_err"] - r[a + "_err"] for r in records])
    return dict(
        a=a,
        b=b,
        changed=sum(r[a] != r[b] for r in records),
        better=int((delta < 0).sum()),
        equal=int((delta == 0).sum()),
        worse=int((delta > 0).sum()),
        errors_delta=sum(b_minus_a),
        pp=100 * sum(b_minus_a) / sum(den),
        speaker_bootstrap_95_pp=np.percentile(100 * diffs, [2.5, 97.5]).tolist(),
        speakers_better=sum(x < 0 for x in b_minus_a),
        speakers_worse=sum(x > 0 for x in b_minus_a),
    )


def score(records, names):
    N = sum(len(r["ref"]) for r in records)
    scores = {}
    for name in names:
        e = sum(r[name + "_err"] for r in records)
        counts = Counter()
        for r in records:
            counts.update(edits(r["ref"], r[name]))
        scores[name] = dict(
            errors=e,
            cer=100 * e / N,
            exact=sum(r[name] == r["ref"] for r in records),
            out_chars=sum(len(r[name]) for r in records),
            **counts,
        )
        if name in ("official", "current"):
            py = sum(edit_cost(pinyin(r["ref"]), pinyin(r[name])) for r in records)
            scores[name].update(pinyin_errors=py, pinyin_er=100 * py / N)
    return dict(
        clips=len(records),
        speakers=len({r["speaker"] for r in records}),
        characters=N,
        results=scores,
    )


def analyze(partial=False):
    labels = load("labels.json")
    units = dict(
        s.split() for s in Path("../mochi_zh/models/char_units.txt").read_text(encoding="utf-8").splitlines()
    )
    plan = list(csv.DictReader(open("corpus/plan.csv")))
    assert (
        len(plan)
        == len({r["number"] for r in plan})
        == len({r["id"] for r in plan})
        == 60
    )
    off = {}
    for f in sorted(Path("work").glob("part*.json")):
        chunk = load(f)
        ids = {
            Path(line.split(",")[1]).stem
            for line in f.with_suffix(".csv").read_text(encoding="utf-8").splitlines()
        }
        assert set(chunk) == ids and not set(off) & ids
        off.update(chunk)
    ids = {r["id"] for r in plan}
    if not partial:
        assert set(off) == {p.stem for p in Path("work/check").glob("*.json")} == ids
        assert list(csv.DictReader(open("corpus/manifest.csv"))) == plan
    records = []
    stats = []
    rawN = rawErr = 0
    for row in plan:
        k = row["id"]
        inp = Path("work/check", k + ".json")
        if partial and (not inp.is_file() or k not in off):
            continue
        rec = load(inp)
        ref = labels[row["number"]]
        assert k == rec["id"] and off[k]["targ"] == "".join(
            c if c in units else "<unk>" for c in ref
        )
        rawN += len(off[k]["targ"])
        rawErr += edit_cost(off[k]["targ"], off[k]["pred"])
        result = {
            "official": norm(off[k]["pred"]),
            **{n: norm(t) for n, t in rec["outputs"].items()},
        }
        if not partial:
            geo = load(Path("work/geometry", k + ".json"))
            assert geo["frames"] == rec["stats"]["frames"]
            result["geometry"] = norm(geo["geometry"])
        names = list(result)
        records.append(
            dict(
                id=k,
                speaker=row["speaker"],
                number=row["number"],
                ref=ref,
                frames=rec["stats"]["frames"],
                **result,
                **{n + "_err": edit_cost(ref, p) for n, p in result.items()},
            )
        )
        stats.append(rec["stats"])
    if not records:
        raise RuntimeError("No completed pairs")
    report = score(records, names)
    report["raw_official"] = {
        "errors": rawErr,
        "characters": rawN,
        "cer": 100 * rawErr / rawN,
    }
    report["model_validation"] = {
        k: max(s[k] for s in stats) for k in ["input_max", "logit_max", "hidden_max"]
    }
    report["model_validation"].update(
        frames=sum(s["frames"] for s in stats),
        argmax_diff=sum(s["argmax_diff"] for s in stats),
        avg_abs_logit_diff=np.average(
            [s["logit_mean"] for s in stats], weights=[s["frames"] for s in stats]
        ),
    )
    sequence = [
        "official",
        "official6_60",
        "official6_24",
        "forward6",
        "reverse6",
        "ctc10",
        "reranked6",
        "same_features",
        "same_tensor",
        "current",
    ]
    comparisons = [
        ("official", "current"),
        *list(zip(sequence, sequence[1:])),
        ("official", "forward40_60"),
        ("forward40_60", "forward6_60"),
        ("reranked40_60", "reranked6"),
        ("forward6", "current"),
    ]
    report["paired"] = [paired(records, *pr) for pr in comparisons]
    report["by_speaker"] = {
        s: score([r for r in records if r["speaker"] == s], ["official", "current"])
        for s in sorted({r["speaker"] for r in records})
    }
    report["both_exact"] = sum(
        r["official"] == r["current"] == r["ref"] for r in records
    )
    report["both_same_wrong"] = sum(
        r["official"] == r["current"] != r["ref"] for r in records
    )
    report["joint_error_floor"] = sum(
        min(r["official_err"], r["current_err"]) for r in records
    )
    if partial:
        print(
            report["clips"],
            report["characters"],
            {n: r["errors"] for n, r in report["results"].items()},
        )
        return
    assert report["characters"] == 406 and report["speakers"] == 10
    report["geometry_effect"] = paired(records, "current", "geometry")
    if Path("corpus/audit.json").exists():
        details = load("corpus/audit.json")["detail"]
        assert {r["id"] for r in details} == ids
        full = {r["id"] for r in details if not r["missing_steps"]}
        report["intact_timelines"] = score(
            [r for r in records if r["id"] in full], ["official", "current"]
        )
    Path("results").mkdir(exist_ok=True)
    Path("results/scores.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    with open("results/pairs.csv", "w", encoding="utf-8-sig", newline="") as out:
        w = csv.DictWriter(out, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    print(
        report["clips"],
        report["characters"],
        {n: r["errors"] for n, r in report["results"].items()},
    )


if __name__ == "__main__":
    import sys

    analyze("--partial" in sys.argv)
