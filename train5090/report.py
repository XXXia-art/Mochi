"""Verify all predictions against reference metadata, and build a portable paired report."""

import csv, json, sys, zipfile
from html import escape
from pathlib import Path
from collections import Counter
import numpy as np

home = Path(__file__).resolve().parent
sys.path.insert(0, str(home.parent / "compare25"))
from verify import distance

source = home.parent / "compare25"


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


dest = home / "dist"
dest.mkdir(exist_ok=True)
official = read(source / "results" / "pairs.csv")
audit = {
    a["id"]: a["missing_steps"]
    for a in json.loads((source / "corpus" / "audit.json").read_text(encoding="utf-8"))["detail"]
}
pilot = home / "pilot"
stats = json.loads((pilot / "results.json").read_text(encoding="utf-8"))
trained = {r["speaker"] for r in read(home / "sets" / "train.csv")}
validated = {r["speaker"] for r in read(home / "sets" / "valid.csv")}
combined = []
for a, b in zip(official, read(pilot / "paired.csv"), strict=True):
    assert (
        a["ref"] == b["ref"] and a["id"] == b["clip"] and a["speaker"] == b["speaker"]
    )
    assert a["current"] == b["before"]
    r = dict(
        id=a["id"],
        ref=a["ref"],
        speaker=a["speaker"],
        gap=audit[a["id"]],
        official=a["official"],
        current=b["before"],
        candidate=b["candidate"],
    )
    r["group"] = (
        "训练见过"
        if a["speaker"] in trained
        else "验证见过"
        if a["speaker"] in validated
        else "未见说话人"
    )
    for name, err in zip(
        ("official", "current", "candidate"),
        (a["official_err"], b["old_errors"], b["new_errors"]),
    ):
        r[name + "_err"] = distance(r["ref"], r[name])
        assert r[name + "_err"] == int(err)
    r["change"] = r["candidate_err"] - r["current_err"]
    combined.append(r)
assert len(combined) == 60 and sum(len(r["ref"]) for r in combined) == 406


def summary(group):
    n = sum(len(r["ref"]) for r in group)
    out = {}
    for name in ("official", "current", "candidate"):
        counts = [r[name + "_err"] for r in group]
        out[name] = dict(
            errors=sum(counts),
            cer=round(sum(counts) * 100 / n, 3),
            exact=counts.count(0),
            at_most_one=sum(c <= 1 for c in counts),
            clips=len(group),
            chars=n,
        )
    return out


totals = summary(combined)
for key1, key2 in [("before", "current"), ("candidate", "candidate")]:
    for field in ("errors", "chars", "exact", "clips"):
        assert totals[key2][field] == stats[key1][field]
assert totals["official"]["errors"] == 186 and totals["current"]["errors"] == 175
unseen = [r for r in combined if r["group"] == "未见说话人"]
assert len(unseen) == 12
for k, v in [("before", "current"), ("candidate", "candidate")]:
    assert summary(unseen)[v]["errors"] == stats[k]["unseen_speakers"]["errors"]
groups = {
    "全部短句": combined,
    "训练见过说话人": [r for r in combined if r["group"] == "训练见过"],
    "验证见过说话人": [r for r in combined if r["group"] == "验证见过"],
    "未见说话人": unseen,
    "时间戳完整": [r for r in combined if not r["gap"]],
}
results = {label: summary(seq) for label, seq in groups.items()}
diffs = Counter(
    "改善" if r["change"] < 0 else "退步" if r["change"] > 0 else "不变"
    for r in combined
)
sp = sorted({r["speaker"] for r in combined})
counts = np.array(
    [
        [
            sum(r["change"] for r in combined if r["speaker"] == s),
            sum(len(r["ref"]) for r in combined if r["speaker"] == s),
        ]
        for s in sp
    ]
)
idx = np.random.default_rng(202505).integers(0, len(sp), (20000, len(sp)))
sums = counts[idx].sum(axis=1)
lo, hi = np.percentile(100 * sums[:, 0] / sums[:, 1], [2.5, 97.5])
print("verified", results, "change", diffs, "interval", lo, hi)
print("by-speaker total errors change", list(zip(sp, counts[:, 0].tolist())))
print(
    "both same and wrong",
    sum(r["current"] == r["candidate"] != r["ref"] for r in combined),
)
with (pilot / "three.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(combined[0]))
    writer.writeheader()
    writer.writerows(combined)
(pilot / "checked.json").write_text(
    json.dumps(
        dict(
            scores=results,
            improvement_vs_current=dict(diffs),
            speaker_bootstrap_95_pp=[lo, hi],
        ),
        ensure_ascii=False,
        indent=2,
    ), encoding="utf-8"
)
labels = ["官方原版", "默词现版", "适配层试验"]
keys = ["official", "current", "candidate"]
top = "".join(
    f"<article><span>{name}</span><strong>{totals[k]['cer']:.2f}%</strong><span>整句全对 {totals[k]['exact']} / 60</span><small>最多改一处 {totals[k]['at_most_one']} / 60</small></article>"
    for k, name in zip(keys, labels)
)
sub = ""
for label, values in results.items():
    sub += (
        f"<tr><th>{label}<small>{values['current']['clips']} 句 · {values['current']['chars']} 字</small></th>"
        + "".join(
            f"<td>{v['cer']:.2f}%<small>{v['exact']} 句全对</small></td>"
            for v in values.values()
        )
        + "</tr>"
    )
detail = ""
for r in combined:
    state = "improve" if r["change"] < 0 else "worse" if r["change"] > 0 else "same"
    tags = " ".join(
        [
            state,
            "unseen" if r["group"] == "未见说话人" else "known",
            "gap" if r["gap"] else "complete",
            "hit" if not r["official_err"] else "miss",
        ]
    )
    detail += f"""<tr class="{tags}"><th>{escape(r["ref"])}<small>{escape(r["id"])} · {r["group"]}{" · 缺帧" if r["gap"] else ""}</small></th>"""
    for k in keys:
        n = r[k + "_err"]
        detail += f'<td>{escape(r[k]) or "（空）"}<small class="{"good" if n == 0 else ""}">{str(n) + " 处" if n else "全对"}</small></td>'
    detail += "</tr>"
html = (home / "report-template.html").read_text(encoding="utf-8")
for tag, value in dict(
    cards=top,
    rows=sub,
    detail=detail,
    change=f"{stats['delta_cer_pp']:+.2f}",
    better=diffs["改善"],
    worse=diffs["退步"],
    same=diffs["不变"],
    lo=f"{lo:+.2f}",
    hi=f"{hi:+.2f}",
).items():
    html = html.replace("@@" + tag + "@@", str(value))
assert "@@" not in html
report = pilot / "Mochi-free-speech.html"
report.write_text(html, encoding="utf-8")
with zipfile.ZipFile(
    dest / "Mochi-CPU-pilot.zip", "w", compression=zipfile.ZIP_DEFLATED
) as z:
    for path in [
        report,
        home / "protocol.md",
        pilot / "README.md",
        home.parent / "mochi_zh" / "CNVSRC-LICENSE.txt",
        home.parent / "mochi_zh" / "NOTICE.md",
    ] + [
        pilot / s
        for s in (
            "candidate.pt",
            "three.csv",
            "results.json",
            "paired.csv",
            "checked.json",
        )
    ]:
        z.write(path, "Mochi-CPU-pilot/" + path.name)
