"""Render the paired scores and an offline local comparison table."""

from pathlib import Path
import csv
import json


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )


def main():
    s = json.loads(Path("summary.json").read_text())
    rows = list(csv.DictReader(open("comparison.csv", encoding="utf-8-sig")))
    assert len(rows) == 60
    t = Path("layout.html").read_text()
    html = t.replace("/*SCORES*/", compact(s)).replace("/*PAIRS*/", compact(rows))
    Path("report.html").write_text(html)


if __name__ == "__main__":
    main()
