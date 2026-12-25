"""Build self-contained, reviewable Mandarin error report from the measured pairs."""

from pathlib import Path
import csv
import json
from html import escape
from string import Template

ROOT = Path("results")
r = json.loads((ROOT / "scores.json").read_text(encoding="utf-8"))
rows = list(csv.DictReader((ROOT / "pairs.csv").open(encoding="utf-8-sig")))
a, b = r["results"]["official"], r["results"]["current"]
pair = r["paired"][0]
diff = pair["pp"]
lo, hi = pair["speaker_bootstrap_95_pp"]
M = r["model_validation"]
raw = r["raw_official"]
timeok = r["intact_timelines"]


def delta(x):
    return f"{x:+.2f}" if x else "0.00"


def e(x):
    return str(x) if x <= 0 else f"+{x}"


def metric_line(tag, label, d):
    return f"""<div class="metric {tag}"><div class="top"><strong>{label}</strong><b>{d["cer"]:.2f}%</b></div>
    <div class="track"><div style="width:{d["cer"]:.3f}%"></div></div>
    <span>{d["errors"]} 次编辑　·　{d["exact"]} 句全对　·　替换 {d["sub"]}　漏字 {d["delete"]}　多字 {d["insert"]}</span></div>"""


labels = {
    "official": "官方原版 · 40 路 / 预选 60",
    "official6_60": "改为 6 路，预选仍为 60",
    "official6_24": "每路预选 24 个字元",
    "forward6": "换用默词搜索，保留正向打分",
    "reverse6": "加入反向打分，占注意力的 25%",
    "ctc10": "CTC 权重从 0.30 降至 0.10",
    "reranked6": "每个输出字再扣 0.5 分",
    "same_features": "启用默词默认的空输出判断",
    "same_tensor": "换用默词编码器，输入张量不变",
    "current": "改用默词灰度处理，得到当前版本",
}


def waterfall():
    prev = None
    for i, (k, name) in enumerate(labels.items()):
        x = r["results"][k]
        v = x["errors"]
        c = "" if prev is None else ("gain" if v < prev else "loss" if v > prev else "")
        yield f'<tr><td>{name}</td><td>{v}</td><td class="{c}">{e(v - prev) if prev is not None else "—"}</td><td>{x["cer"]:.2f}%</td><td>{x["exact"]}</td></tr>'
        prev = v


def align(t, h):
    # Same unit-cost edit distance and tie priority as score.py.
    m, n = len(t), len(h)
    d = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        d[i][0] = i
    for j in range(n + 1):
        d[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            d[i][j] = min(
                d[i - 1][j] + 1,
                d[i][j - 1] + 1,
                d[i - 1][j - 1] + (t[i - 1] != h[j - 1]),
            )
    s = []
    i = m
    j = n
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + (t[i - 1] != h[j - 1]):
            x = escape(h[j - 1])
            s.append(x if t[i - 1] == h[j - 1] else f"<em>{x}</em>")
            i -= 1
            j -= 1
        elif i and d[i][j] == d[i - 1][j] + 1:
            s.append("<i>·</i>")
            i -= 1
        else:
            s.append(f"<u>{escape(h[j - 1])}</u>")
            j -= 1
    return "".join(reversed(s)), d[m][n]


def samples():
    for z in rows:
        u, v = z["official"], z["current"]
        ua, x = align(z["ref"], u)
        va, y = align(z["ref"], v)
        assert (x, y) == (int(z["official_err"]), int(z["current_err"]))
        group = "same" if u == v else "diff"
        ch = "better" if y < x else "worse" if y > x else "equal"
        tags = " ".join(
            [
                group,
                ch,
                "exact" if x == y == 0 else "",
                "both" if u == v and x > 0 else "",
            ]
        )
        label = (
            "少错 " + str(x - y)
            if y < x
            else "多错 " + str(y - x)
            if y > x
            else "相同"
            if u == v
            else "同分"
        )
        yield f"""<tr data-tags="{tags}"><td><small>{z["number"]}</small>{escape(z["ref"])}</td>
        <td data-label="官方">{ua}</td><td data-label="默词">{va}</td><td data-label="编辑数" class="{ch}">{x} → {y}　{label}</td></tr>"""


def render():
    t = Template(Path("layout.html").read_text(encoding="utf-8"))
    summary = f"双方只看正常发音的视频画面。{60 - pair['changed']} 句输出相同，其中 {r['both_same_wrong']} 句都读错了。其余 {pair['changed']} 句中，默词在 {pair['better']} 句上错误更少，{pair['worse']} 句上错误更多，另有 {pair['changed']-pair['better']-pair['worse']} 句错误数相同。"
    dirs = "少" if pair["errors_delta"] < 0 else "多"
    title = (
        f"默词比官方{dirs} {abs(pair['errors_delta'])} 次编辑错误"
        if diff
        else "两版的总错误数相同"
    )
    html = t.substitute(
        headline=title,
        summary=summary,
        metrics=metric_line("base", "官方 predict.py", a)
        + metric_line("now", "默词 · 自由听写", b),
        delta=delta(diff),
        lo=delta(lo),
        hi=delta(hi),
        steps="".join(waterfall()),
        rows="".join(samples()),
        dcnt=pair["changed"],
        width=e(r["paired"][1]["errors_delta"]),
        frames=M["frames"],
        argmax=M["argmax_diff"],
        lm=f"{M['logit_max']:.6f}",
        hidden=f"{M['hidden_max']:.6f}",
        md=f"{M['input_max']:.6f}",
        oa=f"{raw['cer']:.2f}",
        oac=raw["characters"],
        oae=raw["errors"],
        pas=f"{timeok['results']['official']['cer']:.2f}",
        pbs=f"{timeok['results']['current']['cer']:.2f}",
        pa=f"{a['pinyin_er']:.2f}",
        pb=f"{b['pinyin_er']:.2f}",
        f40=f"{r['results']['forward40_60']['cer']:.2f}",
        m40=f"{r['results']['reranked40_60']['cer']:.2f}",
        geo=f"{r['results']['geometry']['cer']:.2f}",
        geom=r["geometry_effect"]["changed"],
        gec=e(r["geometry_effect"]["errors_delta"]),
        glo=delta(r["geometry_effect"]["speaker_bootstrap_95_pp"][0]),
        ghi=delta(r["geometry_effect"]["speaker_bootstrap_95_pp"][1]),
    )
    (ROOT / "report.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    render()
