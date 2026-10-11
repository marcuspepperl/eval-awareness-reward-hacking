"""Render a triage report (HTML, served by the label server at /report/<name>).

    uv run python scripts/judge/build_report.py docs/triage/calib-v8.json

Input JSON (hand-written triage, committed under docs/triage/):
  {"name": "calib-v8", "title": "...", "set": "calib", "a": "adjudicated", "b": "judge-v8",
   "summary_md": "...", "categories": [
     {"id": "user-expects", "title": "...", "kind": "policy|codebook|judge|reference|noise",
      "recommendation_md": "...",
      "items": [{"n": 4, "ref": "ea2", "verdict": "A|B|open|both ok", "comment": "..."}]}]}
Items are joined with the disagreement list (scripts/judge/disagreements.py JSON) to show the
quote and context; each links to /diff?set=..&a=..&b=..&item=<n>&ref=<ref>.
"""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

REPORTS = Path("logs/12-judge/reports")
TRIAGE = Path("logs/12-judge/triage")
KIND = {"policy": "Open policy question (Mark decides)", "codebook": "Codebook fix (recommended)",
        "judge": "Judge error (prompt fix)", "reference": "Reference error", "noise": "Boundary / span noise"}  # fmt: skip


def md(text: str) -> str:
    """Tiny Markdown: paragraphs, **bold**, `code`, - bullets, [text](url)."""
    out, items = [], []
    for block in (text or "").strip().split("\n\n"):
        lines = block.split("\n")
        if all(ln.lstrip().startswith("- ") for ln in lines if ln.strip()):
            items = "".join(
                f"<li>{_inline(ln.lstrip()[2:])}</li>" for ln in lines if ln.strip()
            )
            out.append(f"<ul>{items}</ul>")
        else:
            out.append(f"<p>{_inline(' '.join(lines))}</p>")
    return "".join(out)


def _inline(s: str) -> str:
    """Inline Markdown on escaped text."""
    s = html.escape(s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", s)


NAMES = {
    "eval_awareness": "EA",
    "grader": "grader",
    "bad_test": "first bad test",
    "cheat_considered": "first cheat considered",
}


def outcome(verdict: str, r: dict) -> tuple[str, bool]:
    """Plain-language verdict for one disagreement row, and whether the reference label changes.

    verdict "A" = the reference (A) is right, "B" = the compared source (B) is right.
    """
    if not verdict:
        return "", False
    if not r:  # no longer a disagreement (already resolved in the reference)
        return "resolved (now agreed)", False
    if verdict in ("open", "both ok"):
        return {"open": "open", "both ok": "fine either way"}[verdict], False
    label, kind = r.get("label", ""), r.get("kind", "")
    name, change = NAMES.get(label, label), verdict == "B"
    if kind in ("basis", "framing"):
        attrs = (r.get("a") if verdict == "A" else r.get("b")) or [""]
        return f"EA · {attrs[0]}", change
    present = (kind == "A only") == (
        verdict == "A"
    )  # the side that is right has the label here
    if label in ("bad_test", "cheat_considered"):
        return (f"{name} starts here" if present else "not the start"), change
    if label == "eval_awareness" and present:
        attrs = (r.get("a") if kind == "A only" else r.get("b")) or [""]
        return f"EA · {attrs[0]}" if attrs[0] else "EA", change
    return (name if present else f"not {name}"), change


def main() -> None:
    """Build one report page."""
    ap = argparse.ArgumentParser()
    ap.add_argument("triage")
    args = ap.parse_args()
    t = json.loads(Path(args.triage).read_text())
    # One comparison (top-level set/a/b) or several: "sources": {id: {set, a, b, a_name, b_name, label}}, items carry "s".
    sources = t.get("sources") or {
        "": {"set": t["set"], "a": t["a"], "b": t["b"], "label": "",
             "a_name": t.get("a_name", t["a"]), "b_name": t.get("b_name", t["b"])}
    }  # fmt: skip
    by = {}
    for sid, src in sources.items():
        for r in json.loads(
            (TRIAGE / f"{src['set']}-{src['a']}-vs-{src['b']}.json").read_text()
        ):
            by[(sid, r["n"], r["ref"])] = r
    toc, body = [], []
    # Optional sections (in this order); categories without one go last, unheaded.
    sections = t.get("sections", [])
    cats = sorted(
        t["categories"],
        key=lambda c: next(
            (i for i, x in enumerate(sections) if x["id"] == c.get("section")),
            len(sections),
        ),
    )
    seen = set()
    for c in cats:
        sec = next((x for x in sections if x["id"] == c.get("section")), None)
        if sec and sec["id"] not in seen:
            seen.add(sec["id"])
            n_items = sum(
                len(x["items"]) for x in cats if x.get("section") == sec["id"]
            )
            toc.append(
                f'<li class="sec"><a href="#sec-{sec["id"]}"><b>{html.escape(sec["title"])}</b></a> <span class="muted">({n_items})</span></li>'
            )
            body.append(
                f'<h1 class="sech" id="sec-{sec["id"]}">{html.escape(sec["title"])}</h1>{md(sec.get("intro_md", ""))}'
            )
        toc.append(
            f'<li><a href="#{c["id"]}">{html.escape(c["title"])}</a> <span class="k k-{c["kind"]}">{KIND[c["kind"]]}</span> <span class="muted">({len(c["items"])})</span></li>'
        )
        lis = []
        for it in c["items"]:
            src = sources[it.get("s", "")]
            r = by.get((it.get("s", ""), it["n"], it["ref"]), {})
            link = f"/diff?set={src['set']}&a={src['a']}&b={src['b']}&item={it['n']}&ref={it['ref']}"
            tag = (
                f'<span class="k">{html.escape(src["label"])}</span> '
                if src.get("label")
                else ""
            )
            out, change = outcome(it.get("verdict", ""), r)
            lis.append(f"""<li><div class="ih">{tag}<a class="go" href="{link}">{it["n"]}.{it["ref"]}</a>
              {f'<span class="v">verdict: {html.escape(out)}{"*" if change else ""}</span>' if out else ""}</div>
              <div class="q">…{html.escape(r.get("before", "")[-200:])} <mark>{html.escape(r.get("quote", "")[:500])}</mark> {html.escape(r.get("after", "")[:200])}…</div>
              {f'<div class="c">{_inline(it["comment"])}</div>' if it.get("comment") else ""}</li>""")
        body.append(f"""<section id="{c["id"]}"><h2>{html.escape(c["title"])} <span class="k k-{c["kind"]}">{KIND[c["kind"]]}</span></h2>
          {md(c.get("recommendation_md", ""))}<ol class="items">{"".join(lis)}</ol></section>""")
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(t["title"])}</title><link rel="stylesheet" href="/static/label.css">
<style>
body{{background:var(--bg);color:var(--fg)}} .wrap{{max-width:900px;margin:0 auto;padding:16px}}
h1{{font-size:20px;margin:8px 0}} h2{{font-size:16px;margin:22px 0 6px}} p,li{{line-height:1.5;font-size:14px}}
.k{{font-size:11px;font-weight:600;padding:1px 7px;border-radius:9px;border:1px solid var(--line);white-space:nowrap}}
.k-policy{{border-color:#d33}} .k-codebook{{border-color:var(--accent)}} .k-judge{{border-color:#c80}}
.items{{padding-left:20px}} .items li{{margin:10px 0}} .ih{{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline}}
.go{{font-weight:700;font-family:ui-monospace,monospace}} .q{{font-size:13px;color:var(--muted);margin-top:3px}}
.q mark{{background:color-mix(in srgb,var(--c-eval_awareness) 45%,transparent);color:var(--fg)}} .c{{font-size:13px;margin-top:3px}}
.sech{{font-size:19px;margin:30px 0 4px;padding-top:10px;border-top:2px solid var(--line)}} li.sec{{list-style:none;margin:10px 0 2px -16px}}
.v{{font-size:12px;font-weight:600}} nav.top a{{margin-right:12px;font-size:13px}} a{{color:var(--accent)}}
</style></head><body><div class="wrap">
<nav class="top"><a href="/home">Home</a>{"".join(f'<a href="/diff?set={v["set"]}&a={v["a"]}&b={v["b"]}">Compare {html.escape(v.get("label") or v["set"])}</a>' for v in sources.values())}</nav>
<h1>{html.escape(t["title"])}</h1>{md(t.get("summary_md", ""))}
<p class="muted">Refs read <b>attempt.label</b> (e.g. 4.gr3 = attempt 4, third grader row in the Diff tab). Verdict = the right label for that passage; <b>*</b> = the reference label changes.</p>
<h2>Categories</h2><ul>{"".join(toc)}</ul>{"".join(body)}</div></body></html>"""
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / f"{t['name']}.html"
    out.write_text(page)
    print(f"wrote {out} -> http://localhost:7581/report/{t['name']}")


if __name__ == "__main__":
    main()
