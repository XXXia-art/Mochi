"""Independent, standard-library-only audit of visual and postprocessed text.

Run: python audit.py ../compare25/results/pairs.csv predictions.jsonl
Input text must already be normalized. No row is dropped or cleaned. An empty
hypothesis counts as deletion of every reference character. CER is a percentage
over all reference characters. Paired changes compare edit counts to 'before'.
Oracle@K uses the full candidate list on each line, never generated text outside
the list. It sees the reference and is an analysis bound, not a usable decoder.
"""

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

FIELDS = ("before", "after", "selected", "generated")
ORACLE = "oracle@K"


def distance(ref, text):
    """Unit-cost Unicode Levenshtein distance in linear space."""
    row = list(range(len(ref) + 1))
    for i, char in enumerate(text, 1):
        diagonal, row[0] = row[0], i
        for j, expected in enumerate(ref, 1):
            old = row[j]
            row[j] = min(old + 1, row[j - 1] + 1, diagonal + (expected != char))
            diagonal = old
    return row[-1]


def object_no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def check_id(key, seen, location):
    if not isinstance(key, str) or not key.strip():
        raise ValueError(f"{location}: expected a nonempty string ID")
    if key in seen:
        raise ValueError(f"{location}: duplicate ID {key!r}")


def read_baseline(f):
    reader = csv.DictReader(f, strict=True)
    headers = reader.fieldnames or []
    if len(set(headers)) != len(headers) or not {"id", "ref", "current"} <= set(
        headers
    ):
        raise ValueError("CSV needs unique headers including id, ref, current")
    data = {}
    for record in reader:
        key = record["id"]
        check_id(key, data, f"CSV line {reader.line_num}")
        if None in record or None in record.values() or not record["ref"].strip():
            raise ValueError(f"{key}: malformed CSV row or empty reference")
        ref, current = record["ref"], record["current"]
        if (
            "current_err" in record
            and str(distance(ref, current)) != record["current_err"]
        ):
            raise ValueError(
                f"{key}: current_err inconsistent with reference and current"
            )
        data[key] = (ref, current)
    if not data:
        raise ValueError("empty baseline")
    return data


def read_predictions(f):
    data = {}
    for line_number, line in enumerate(f, 1):
        where = f"JSONL line {line_number}"
        try:
            item = json.loads(line, object_pairs_hook=object_no_duplicates)
        except ValueError as exc:
            raise ValueError(f"{where}: {exc}") from exc
        if not isinstance(item, dict):
            raise TypeError(f"{where}: expected an object")
        key = item.get("id")
        check_id(key, data, where)
        for name in FIELDS:
            if not isinstance(item.get(name), str):
                raise TypeError(f"{key}: expected a string for {name}")
        choices = item.get("candidates")
        if (
            not isinstance(choices, list)
            or not choices
            or not all(isinstance(x, str) for x in choices)
        ):
            raise ValueError(f"{key}: candidates must be a nonempty list of strings")
        for name in ("before", "selected"):
            if item[name] not in choices:
                raise ValueError(f"{key}: {name} is not in candidates")
        data[key] = item
    return data


def audit(csv_stream, jsonl_stream):
    baseline = read_baseline(csv_stream)
    predictions = read_predictions(jsonl_stream)
    missing = sorted(baseline.keys() - predictions.keys())
    extra = sorted(predictions.keys() - baseline.keys())
    if missing or extra:
        raise ValueError(f"ID mismatch: missing={missing}, extra={extra}")

    counts = {name: Counter() for name in (*FIELDS, ORACLE)}
    sizes = Counter()
    duplicate_lists = 0
    for key, (ref, before) in baseline.items():
        p = predictions[key]
        if p["before"] != before:
            raise ValueError(f"{key}: before does not exactly equal baseline current")
        choices = p["candidates"]
        sizes[len(choices)] += 1
        duplicate_lists += len(set(choices)) != len(choices)
        errors = {
            x: distance(ref, x) for x in set(choices + [p["after"], p["generated"]])
        }
        original = errors[before]
        # On ties retain the original text, then prefer earlier candidates.
        best = min(choices, key=lambda x: (errors[x], x != before))
        for name, c in counts.items():
            text = best if name == ORACLE else p[name]
            err = errors[text]
            c["errors"] += err
            c["exact"] += err == 0
            c["out_chars"] += len(text)
            c["changed"] += text != before
            c["better"] += err < original
            c["worse"] += err > original
            c["equal"] += err == original
            c["changed_equal"] += text != before and err == original
            c["correct_to_wrong"] += original == 0 and err > 0
            c["wrong_to_correct"] += original > 0 and err == 0
            c["outside_candidates"] += text not in choices

    n = len(baseline)
    chars = sum(len(ref) for ref, _ in baseline.values())
    scores = {}
    for name, c in counts.items():
        delta = c["errors"] - counts["before"]["errors"]
        scores[name] = {
            **c,
            "cer": 100 * c["errors"] / chars,
            "exact_pct": 100 * c["exact"] / n,
            "errors_delta": delta,
            "cer_delta_pp": 100 * delta / chars,
        }
    return {
        "ok": True,
        "clips": n,
        "characters": chars,
        "cer_unit": "percent",
        "paired_against": "before",
        "candidates": {
            "k_histogram": dict(sorted(sizes.items())),
            "rows_with_duplicates": duplicate_lists,
            "before_in_list": n,
            "selected_in_list": n,
        },
        "results": scores,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("predictions", type=Path)
    args = parser.parse_args()
    try:
        with (
            args.baseline.open(encoding="utf-8-sig", newline="") as base,
            args.predictions.open(encoding="utf-8-sig") as pred,
        ):
            result = audit(base, pred)
    except (ValueError, TypeError, OSError, csv.Error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
