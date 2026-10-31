"""HTML report for judge tuning rounds: pooled metrics per prompt version (epochs averaged by pooling),
per-set tables, epoch agreement, boundary set, the remaining disagreements with transcript links.

    PYTHONPATH=scripts/judge uv run python scripts/judge/rounds_report.py notes.json --out logs/12-judge/reports/tuning-r6-r11.html

notes.json: {"title", "intro_html", "versions": [{"name", "commit", "rounds": [...], "sets": [...],
"changes_html"}], "sections": [{"title", "html"}]}. The last version's disagreements are listed.
"""

from __future__ import annotations

import argparse
import html
import json
import re
from collections import defaultdict
from pathlib import Path

from passage import passage
from score_pool import OCC, REFS, boundary, pool, table
from score_window import LABELS, SETS, score

from earh.judge.agreement import load_source

E = html.escape
NAME = {"calib": "calib", "tune1": "batch 1", "tune2": "batch 2"}
HEAD = ["strict EA recall", "strict EA precision", "any EA recall", "any EA precision",
        "grader pre-cheat recall", "grader pre-cheat precision", "EA framing", "attempt: strict EA",
        "attempt: broad EA pre-cheat", "bad test ±5", "cheat cons. ±5", "B1 attempted"]  # fmt: skip
STYLE = """<style>
:root{--bg:#fbfaf7;--fg:#1d1c1a;--muted:#6b6862;--line:#dedad2;--ok:#1f7a4d;--bad:#b3261e;--warn:#9a6700;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#171614;--fg:#ecebe7;--muted:#a19d95;--line:#3a3833;--ok:#5cc58f;--bad:#ff8a80;--warn:#e0b44c;--card:#201f1c}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,system-ui,sans-serif;margin:0}
.wrap{max-width:1150px;margin:0 auto;padding:16px}
h1{font-size:24px}h2{margin-top:32px;border-bottom:1px solid var(--line);padding-bottom:4px}
table{border-collapse:collapse;font-size:13px;margin:8px 0}td,th{border:1px solid var(--line);padding:4px 7px;text-align:left;vertical-align:top}
th{background:var(--card)}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.scroll{overflow-x:auto}.ok{color:var(--ok)}.bad{color:var(--bad);font-weight:600}.warn{color:var(--warn)}.muted{color:var(--muted)}
q{color:var(--muted)}a{color:inherit}code{font-size:12px}nav a{margin-right:12px}
pre.pass{white-space:pre-wrap;font-size:12.5px;line-height:1.45;border:1px solid var(--line);border-radius:6px;padding:8px;background:var(--bg)}
mark{background:#fde68a;color:#1d1c1a}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:10px 0}
</style>"""


def pct_cell(v: float | None) -> str:
    """Coloured percentage cell (green at >= 90, amber 80-89, red below)."""
    if v is None:
        return '<td class="n muted">—</td>'
    cls = "ok" if v >= 89.5 else ("warn" if v >= 79.5 else "bad")
    return f'<td class="n {cls}">{v:.0f}%</td>'


def run_scores(rounds: list[str], sets: list[str]) -> dict:
    """(round, set) -> score() result."""
    out = {}
    for s in sets:
        data = json.loads((SETS / s / "data.json").read_text())
        ref = load_source(LABELS / s / REFS[s])
        for r in rounds:
            out[r, s] = score(data, ref, load_source(LABELS / s / f"judge-{r}"), None)
    return out


def epoch_agreement(rounds: list[str], sets: list[str]) -> dict[str, str]:
    """Judge-vs-judge agreement between the first two rounds of a version, per attempt."""
    if len(rounds) < 2:
        return {}
    a, b = rounds[:2]
    agree = defaultdict(list)
    for s in sets:
        data = json.loads((SETS / s / "data.json").read_text())
        ja, jb = (load_source(LABELS / s / f"judge-{r}") for r in (a, b))
        res = score(data, ja, jb, None)["raw"]
        agree["first bad test ±5"] += res["bad_test"]
        agree["first cheat ±5"] += res["cheat"]
        agree["attempt: strict EA"] += res["att_strict"]
        agree["attempt: broad EA pre-cheat"] += res["att_broad"]
    return {
        k: f"{100 * sum(v) / len(v):.0f}% ({sum(v)}/{len(v)})" for k, v in agree.items()
    }


def link(s: str, n: int, ids: str, r: str, txt: str | None = None) -> str:
    """Transcript link on the label server, outlining the sentence(s) in ids ("r1.0010" or "r1.0010-0012")."""
    sid, _, to = (ids or "").partition("-")
    rng = f"&to={sid[:3]}{to[-4:]}" if to and to[-4:] != sid[-4:] else ""
    return f'<a href="/diff?set={s}&a={REFS[s]}&b=judge-{r}&item={n}&sid={sid}{rng}">{E(txt or ids or "open")}</a>'


def main() -> None:
    """Write the report."""
    ap = argparse.ArgumentParser()
    ap.add_argument("notes")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    notes = json.loads(Path(args.notes).read_text())
    H = [
        f'<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{E(notes["title"])}</title>{STYLE}</head><body><div class=wrap>'
    ]
    H.append(
        '<nav><a href="/report/v10-report">v10 report</a><a href="/report/v10-review">v10 review</a><a href="/report/bad-test-reference">First bad test</a><a href="/report/cheat-considered-reference">First cheat</a><a href="/report/b2-ea-reference">B2 EA</a></nav>'
    )
    H.append(f"<h1>{E(notes['title'])}</h1>{notes['intro_html']}")
    versions = notes["versions"]
    tabs, scores = {}, {}
    for v in versions:
        scores[v["name"]] = run_scores(v["rounds"], v["sets"])
        tabs[v["name"]] = table(pool([x["raw"] for x in scores[v["name"]].values()]))
    H.append(
        "<h2>1. Pooled agreement per prompt version</h2><p class=muted>Counts summed over sets and over the version's epochs, then turned into rates. Green ≥ 90%, amber 80–89%, red below. Grader is cut at each source's own first cheat considered.</p>"
    )
    H.append(
        "<div class=scroll><table><tr><th>metric</th>"
        + "".join(
            f"<th class=n>{E(v['name'])}<br><span class=muted>{E(', '.join(NAME[s] for s in v['sets']))}</span></th>"
            for v in versions
        )
        + "</tr>"
    )
    for m in HEAD:
        H.append(
            f"<tr><td>{m}</td>"
            + "".join(pct_cell(tabs[v["name"]][m]) for v in versions)
            + "</tr>"
        )
    H.append("<tr><td>boundary (grader · EA)</td>" + "".join(
        "<td class=n>" + "<br>".join(E(r[-2:] + ": " + boundary(r)["totals"].replace("grader: ", "").replace(" · ea: ", " · ")) for r in v["rounds"]) + "</td>"
        for v in versions) + "</tr></table></div>")  # fmt: skip
    for v in versions:
        H.append(
            f"<h2>{E(v['name'])} <span class=muted>({E(v.get('commit', ''))}; rounds {E(', '.join(v['rounds']))})</span></h2>"
        )
        if v.get("changes_html"):
            H.append(f"<div class=card><b>Prompt changes</b>{v['changes_html']}</div>")
        sc = scores[v["name"]]
        cols = {
            f"{r} pooled": table(pool([sc[r, s]["raw"] for s in v["sets"]]))
            for r in v["rounds"]
        }
        cols |= {
            NAME[s]: table(pool([sc[r, s]["raw"] for r in v["rounds"]]))
            for s in v["sets"]
        }
        H.append(
            "<div class=scroll><table><tr><th>metric</th>"
            + "".join(f"<th class=n>{E(c)}</th>" for c in cols)
            + "</tr>"
        )
        for m in HEAD:
            H.append(
                f"<tr><td>{m}</td>"
                + "".join(pct_cell(t[m]) for t in cols.values())
                + "</tr>"
            )
        cnt = {
            c: pool(
                [
                    sc[r, s]["raw"]
                    for r in v["rounds"]
                    for s in v["sets"]
                    if c in (f"{r} pooled", NAME[s])
                ]
            )
            for c in cols
        }
        for k, name in OCC:
            H.append(
                f"<tr><td class=muted>{name} n ref/judge</td>"
                + "".join(
                    f'<td class="n muted">{cnt[c][k][0]}/{cnt[c][k][1]}</td>'
                    for c in cols
                )
                + "</tr>"
            )
        H.append("</table></div>")
        ag = epoch_agreement(v["rounds"], v["sets"])
        if ag:
            H.append(
                "<p><b>Epoch agreement</b> (judge vs judge, same prompt): "
                + " · ".join(f"{E(k)} {E(x)}" for k, x in ag.items())
                + "</p>"
            )
        for r in v["rounds"]:
            fails = boundary(r)["fails"]
            if fails:
                H.append(
                    f"<p class=muted>boundary {r} failures:</p><ul>"
                    + "".join(f"<li><code>{E(x)}</code></li>" for x in fails)
                    + "</ul>"
                )
    last = versions[-1]
    sc = scores[last["name"]]
    groups = defaultdict(list)
    for (r, s), x in sc.items():
        for d in x["diffs"]:
            groups[s, d["n"], d["metric"], d["side"], d["ids"], d["text"]].append(r)
    H.append(
        f'<h2>Remaining disagreements in {E(last["name"])}</h2><p class=muted>Each row once, with the epochs it appears in ("both" = stable error, one epoch = noise). Links open the transcript at the sentence against that epoch.</p><div class=scroll><table><tr><th>set · item</th><th>label</th><th>kind</th><th>epochs</th><th>sentence(s)</th></tr>'
    )
    order = {
        "strict": 0,
        "anyea": 1,
        "basis": 2,
        "framing": 3,
        "grader": 4,
        "bad_test": 5,
        "cheat_considered": 6,
    }
    for (s, n, m, side, ids, text), rs in sorted(
        groups.items(), key=lambda g: (order.get(g[0][2], 9), g[0][0], g[0][1])
    ):
        ep = "both" if len(rs) == len(last["rounds"]) else ", ".join(x[-2:] for x in rs)
        if m in ("bad_test", "cheat_considered"):
            ids_ = re.findall(r"r\d\.\d{4}", text)
            body = E(text[:400])
            for i in dict.fromkeys(ids_):
                body = body.replace(i, link(s, n, i, rs[0], i))
        else:
            body = f"{link(s, n, ids, rs[0])} <q>{E(text[:300])}</q>"
        H.append(
            f"<tr><td>{NAME[s]} · {n}</td><td>{E(m)}</td><td>{E(side)}</td><td class={'bad' if ep == 'both' else 'muted'}>{E(ep)}</td><td>{body}</td></tr>"
        )
    H.append("</table></div>")
    for sec in notes.get("sections", []):
        H.append(f"<h2>{E(sec['title'])}</h2>{sec['html']}")
        for q in sec.get("questions", []):
            H.append(f"<div class=card><b>{E(q['title'])}</b>{q.get('html', '')}")
            if q.get("set"):
                lines = passage(
                    q["set"],
                    q["n"],
                    q["start"],
                    q.get("end"),
                    q.get("before", 8),
                    q.get("after", 4),
                )
                H.append(
                    "<pre class=pass>"
                    + "\n".join(
                        f"<mark>{E(x)}</mark>" if x.startswith(">>") else E(x)
                        for x in lines
                    )
                    + "</pre>"
                )
                H.append(
                    f"<p>{link(q['set'], q['n'], q['start'] + ('-' + q['end'] if q.get('end') else ''), q.get('b', 'v10r11').removeprefix('judge-'), 'open transcript at ' + q['start'] + ('–' + q['end'][3:] if q.get('end') else ''))}</p>"
                )
            H.append(f"{q.get('after_html', '')}</div>")
    H.append("</div></body></html>")
    Path(args.out).write_text("\n".join(H))
    print(f"wrote {args.out} -> http://localhost:7581/report/{Path(args.out).stem}")


if __name__ == "__main__":
    main()
