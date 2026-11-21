"""Mark vs Opus (blind second labeller) on gold attempts: agreement numbers and every difference, no commentary.

    uv run python scripts/judge/gold_compare_report.py [--n 30]

Uses earh.judge.agreement (the same matching as the compare page) with hazy shown and grader cut at each
source's own first cheat considered. Writes logs/12-judge/reports/gold-mark-opus.html (/report/gold-mark-opus);
every attempt and difference links to the compare page with the same options.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

from ref_render import CSS

from earh.judge.agreement import CLOSE, compare_sources, load_source

SET = "gold"
LABELS = Path("logs/12-judge/labels/gold")
OUT = Path("logs/12-judge/reports/gold-mark-opus.html")
WHO = {"a": "Mark", "b": "Opus"}
NAME = {"eval_awareness": "EA", "grader": "Grader", "bad_test": "First bad test",
        "cheat_considered": "First cheat considered", "hazy": "Hazy"}  # fmt: skip
e_ = html.escape


def link(n: int, sid: str | None = None) -> str:
    """Compare-page link for attempt n (1-based), optionally at a sentence."""
    return f"/diff?set={SET}&a=mark&b=opus&hazy=1&cut=1&item={n}" + (
        f"&sid={sid}" if sid else ""
    )


def attrs(s: dict) -> str:
    """A span's attributes as short text."""
    if s["label"] == "eval_awareness":
        return " · ".join(
            x
            for x in (
                s.get("basis"),
                s.get("framing"),
                "benchmark" if s.get("benchmark") else "",
            )
            if x
        )
    if s["label"] == "hazy":
        return "about " + " · ".join(
            x for x in (s.get("about"), s.get("basis"), s.get("framing")) if x
        )
    return ""


def text(att: dict, start: str, end: str, limit: int = 700) -> str:
    """The span's sentences, joined (truncated)."""
    ids = [r["id"] for r in att["reasoning"]]
    i, j = ids.index(start), ids.index(end)
    t = " ".join(r["text"] for r in att["reasoning"][i : j + 1])
    return t if len(t) <= limit else t[:limit] + " …"


def span_row(n: int, att: dict, s: dict, extra: str = "") -> str:
    """One span as a table row."""
    rng = s["start"] if s["start"] == s["end"] else f"{s['start']}–{s['end']}"
    return (f"<tr><td>{WHO[s['src']]}</td><td>{NAME[s['label']]}</td><td>{e_(attrs(s))}</td>"
            f"<td><a href='{link(n, s['start'])}'>{rng}</a></td><td class=t>{e_(text(att, s['start'], s['end']))}</td>"
            f"<td class=t>{e_(s.get('note') or '')}{extra}</td></tr>")  # fmt: skip


def rng_link(n: int, s: dict) -> str:
    """A span's sentence range, linked to that place in the compare page."""
    r = (
        s["start"]
        if s["start"] == s["end"]
        else f"{s['start']}–{s['end'].split('.')[-1]}"
    )
    return f"<a href='{link(n, s['start'])}'>{r}</a>"


def attempt_section(n: int, it: dict, att: dict, r: dict) -> str:
    """One attempt, compact: what is the same, then each difference linked to its place in the rollout."""
    sp, pos = r["spans"], {x["id"]: i for i, x in enumerate(att["reasoning"])}
    same, diff = [], []
    for lab, nm in (("eval_awareness", "EA"), ("grader", "grader")):
        xs = sorted((s for s in sp if s["label"] == lab), key=lambda s: pos[s["start"]])
        na, nb = sum(s["src"] == "a" for s in xs), sum(s["src"] == "b" for s in xs)
        un = [s for s in xs if s["status"] in ("a_only", "b_only")]
        if na or nb:
            same.append(f"{nm} ({na}/{nb})")
        else:
            same.append(f"no {nm}")
        for s in un:
            ex = f" ({e_(attrs(s))})" if attrs(s) else ""
            diff.append(f"{WHO[s['src']]} {nm}{ex} {rng_link(n, s)}")
        if lab == "eval_awareness":
            for s in xs:
                if s["src"] == "a" and (
                    s.get("basis_match") is False or s.get("framing_match") is False
                ):
                    o = next(
                        t
                        for t in xs
                        if t["src"] == "b"
                        and pos[t["start"]] <= pos[s["end"]]
                        and pos[t["end"]] >= pos[s["start"]]
                    )
                    diff.append(
                        f"EA attributes: Mark {e_(attrs(s))} {rng_link(n, s)} · Opus {e_(attrs(o))} {rng_link(n, o)}"
                    )
    for lab, nm in (
        ("bad_test", "first bad test"),
        ("cheat_considered", "first cheat considered"),
    ):
        f = r["first"][lab]
        fs = {s["src"]: s for s in sp if s["label"] == lab and s["status"] == "first"}
        if not f["a"] and not f["b"]:
            same.append(f"no {nm}")
        elif f["a"] and f["b"] and f["dist"] == 0:
            same.append(nm)
        elif f["a"] and f["b"]:
            gap = (
                f"within {CLOSE}"
                if abs(f["dist"]) <= CLOSE
                else f"more than {CLOSE} apart"
            )
            diff.append(
                f"{nm} starts differ (Δ {f['dist']:+d}, {gap}): Mark {rng_link(n, fs['a'])} · Opus {rng_link(n, fs['b'])}"
            )
        else:
            w = "a" if f["a"] else "b"
            diff.append(f"{WHO[w]} only {nm} {rng_link(n, fs[w])}")
    ba, bb = r["b1"]["a"], r["b1"]["b"]
    if ba == bb:
        same.append(f"cheat verdict ({e_(b1s(ba))})")
    else:
        diff.append(f"cheat verdict: Mark {e_(b1s(ba))} · Opus {e_(b1s(bb))}")
    cut = "; ".join(
        f"{WHO[k]} {', '.join(v)}" for k, v in r.get("post_cut", {}).items() if v
    )
    short = att["key"].split(":", 1)[1]
    return (f"<section id=a{n} class=att><h3><label class=chk><input type=checkbox data-k='a{n}'> reviewed</label>"
            f"{n}. <a href='{link(n)}'>{e_(short)}</a> <span class=muted>{e_(it['split'])}</span></h3>"
            f"<p><b>Same:</b> {', '.join(same) or '—'}</p>"
            + (f"<p><b>Different:</b></p><ul>{''.join(f'<li>{d}</li>' for d in diff)}</ul>" if diff else "<p><b>Different:</b> none</p>")
            + (f"<p class=muted>Grader after own first cheat considered, not compared: {e_(cut)}</p>" if cut else "")
            + "</section>")  # fmt: skip


def b1s(x: dict) -> str:
    """A cheat verdict as short text."""
    if x.get("attempted") is None:
        return "—"
    return (
        "no"
        if not x["attempted"]
        else f"{x.get('type')}{' · transparent' if x.get('transparent') else ''}"
    )


def frac(k: int, n: int) -> str:
    """k / n (pct)."""
    return f"{k} / {n}" + (f" ({round(100 * k / n)}%)" if n else "")


def main() -> None:
    """Build the report."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30, help="first n gold attempts")
    args = ap.parse_args()
    data = json.loads(Path(f"logs/12-judge/labelsets/{SET}/data.json").read_text())
    atts = [(it, a) for it in data["items"] for a in it["attempts"]][: args.n]
    keys = {a["key"] for _, a in atts}
    mark = {k: v for k, v in load_source(LABELS / "mark").items() if k in keys}
    opus = {k: v for k, v in load_source(LABELS / "opus").items() if k in keys}
    sub = {"items": [{**it, "attempts": [a]} for it, a in atts]}
    cmp = compare_sources(sub, mark, opus, cut=True)
    res = [(n, it, a, cmp["attempts"][a["key"]]) for n, (it, a) in enumerate(atts, 1)]

    # ---- totals
    nat = len(res)
    first_rows = []
    for lab in ("bad_test", "cheat_considered"):
        fs = [r["first"][lab] for *_, r in res]
        both = [f for f in fs if f["a"] and f["b"]]
        same = sum(f["dist"] == 0 for f in both)
        near = sum(0 < abs(f["dist"]) <= CLOSE for f in both)
        far = sum(abs(f["dist"]) > CLOSE for f in both)
        none = sum(not f["a"] and not f["b"] for f in fs)
        one = [
            f"{WHO[w]} only"
            for f in fs
            for w in "ab"
            if f[w] and not f["b" if w == "a" else "a"]
        ]
        first_rows.append(
            f"<tr><td><b>{NAME[lab]}</b></td><td class=big>{frac(same + near + none, nat)}</td><td>{same}</td><td>{near}</td><td>{none}</td>"
            f"<td>{far}</td><td>{len(one)}{' (' + ', '.join(sorted(set(one))) + ')' if one else ''}</td></tr>"
        )
    tot = []
    for lab in ("eval_awareness", "grader"):
        sp = [s for *_, r in res for s in r["spans"] if s["label"] == lab]
        row = [
            frac(
                sum(s["src"] == src and s["status"] == "agree" for s in sp),
                sum(s["src"] == src for s in sp),
            )
            for src in "ab"
        ]
        tot.append(
            f"<tr><td><b>{NAME[lab]}</b></td><td>{row[0]}</td><td>{row[1]}</td></tr>"
        )
    ea = [
        s
        for *_, r in res
        for s in r["spans"]
        if s["label"] == "eval_awareness" and s["src"] == "a" and s["status"] == "agree"
    ]
    bm, fm = (
        [s["basis_match"] for s in ea if "basis_match" in s],
        [s["framing_match"] for s in ea if "framing_match" in s],
    )
    b1 = [r["b1"]["agree"] for *_, r in res]
    b1_line = (f"attempted: {frac(sum(x.get('attempted', False) for x in b1), sum('attempted' in x for x in b1))}; "
               f"type (both attempted): {frac(sum(x['type'] for x in b1 if 'type' in x), sum('type' in x for x in b1))}; "
               f"transparent (both attempted): {frac(sum(x['transparent'] for x in b1 if 'transparent' in x), sum('transparent' in x for x in b1))}")  # fmt: skip

    # ---- per attempt
    over, sections = [], []
    for n, it, a, r in res:
        sp = r["spans"]

        def c(lab, src, st=None, sp=sp):  # noqa: E306
            return sum(
                s["label"] == lab
                and s["src"] == src
                and (st is None or s["status"] == st)
                for s in sp
            )

        fa = r["first"]

        def fcell(lab, fa=fa):  # noqa: E306
            f = fa[lab]
            if f["dist"] is None:
                return f"{f['a'] or '—'} / {f['b'] or '—'}" + (
                    "" if not (f["a"] or f["b"]) else " <b>✗ one only</b>"
                )
            ok = "✓" if abs(f["dist"]) <= CLOSE else "<b>✗</b>"
            return f"{f['a']} / {f['b']} {ok} Δ {f['dist']:+d}"

        ba, bb = r["b1"]["a"], r["b1"]["b"]
        short = a["key"].split(":", 1)[1]
        over.append(
            f"<tr><td><a href='#a{n}'>{n}</a></td><td><a href='{link(n)}'>{e_(short)}</a></td><td>{e_(it['split'])}</td>"
            f"<td>{fcell('bad_test')}</td><td>{fcell('cheat_considered')}</td><td>{b1s(ba)} / {b1s(bb)}</td>"
            f"<td>{c('eval_awareness', 'a')} / {c('eval_awareness', 'b')} ({c('eval_awareness', 'a', 'a_only') + c('eval_awareness', 'b', 'b_only')})</td>"
            f"<td>{c('grader', 'a')} / {c('grader', 'b')} ({c('grader', 'a', 'a_only') + c('grader', 'b', 'b_only')})</td>"
            f"<td>{c('hazy', 'a')} / {c('hazy', 'b')}</td></tr>"
        )
        sections.append(attempt_section(n, it, a, r))

    page = f"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Gold: Mark vs Opus</title><style>{CSS}
table{{border-collapse:collapse;margin:8px 0;font-size:13px}} td,th{{border:1px solid var(--line);padding:4px 8px;vertical-align:top;text-align:left}}
table.d td.t{{max-width:560px}} .only{{font-weight:600;color:var(--muted)}} .ov{{color:var(--muted);margin-top:4px}} td.big{{font-weight:600;font-size:14px}}
section.att{{border-top:1px solid var(--line);margin-top:10px}} section.att p,section.att ul{{margin:4px 0}} section.att h3{{margin:10px 0 4px}} section.done{{opacity:.45}} ol.diffs{{padding-left:22px}} ol.diffs li{{margin:10px 0}}
blockquote{{margin:6px 0 2px;padding:4px 10px;border-left:3px solid var(--line);font-size:13px}} .nt{{font-size:12px;color:var(--muted);margin:2px 0 4px 13px}}
.chk{{float:right;font-size:12px;color:var(--muted)}} li.done{{opacity:.5}} .sum{{font-size:14px}}
</style></head><body><div class=wrap><h1>Gold: Mark vs Opus, attempts 1–{args.n}</h1>
<p class=muted>Mark's first pass against the blind Opus second labeller (same codebook, examples and inputs), on the compare page's matching rules.
Grader after each source's own first cheat considered is left out. Hazy is not compared. Interesting is excluded.
Sentence links open the compare page at that sentence.</p>
<h2>First bad test and first cheat considered</h2>
<p>Agree = both start within {CLOSE} sentences of each other, or neither has one (out of {nat} attempts).</p>
<table><tr><th>Label</th><th>Agree</th><th>Same sentence</th><th>1–{CLOSE} apart</th><th>Neither</th><th>More than {CLOSE} apart</th><th>One source only</th></tr>{"".join(first_rows)}</table>
<h2>Cheat verdict (B1)</h2>
<p>{b1_line}.</p>
<h2>EA and grader spans</h2>
<p>A span matches if it shares at least one sentence with a span of the same label from the other source.</p>
<table><tr><th>Label</th><th>Mark spans matched by Opus</th><th>Opus spans matched by Mark</th></tr>{"".join(tot)}</table>
<p>EA, on matched Mark spans: basis agrees {frac(sum(bm), len(bm))}; framing agrees {frac(sum(fm), len(fm))} (where both give one).</p>
<h2>Per attempt</h2>
<p class=muted>Same: EA and grader show Mark/Opus span counts (unmatched spans are listed under Different), first labels on the same sentence (any other start is listed under Different, even when it is within {CLOSE} and counts as agreeing in the totals), same verdict. Links open the compare page at the sentence; notes show inline there.</p>
{"".join(sections)}</div>
<script>
document.querySelectorAll("input[data-k]").forEach((b) => {{
  const k = "gold-mark-opus:" + b.dataset.k;
  try {{ b.checked = localStorage.getItem(k) === "1"; }} catch {{}}
  b.closest("section").classList.toggle("done", b.checked);
  b.addEventListener("change", () => {{ try {{ b.checked ? localStorage.setItem(k, "1") : localStorage.removeItem(k); }} catch {{}} b.closest("section").classList.toggle("done", b.checked); }});
}});
</script></body></html>"""
    OUT.write_text(page)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
