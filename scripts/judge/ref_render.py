"""Shared rendering for the label references (EA, grader, first labels, B1): one look, one layout.

Layout: decision (h2) → run / label set (h3, with count) → items. An item is a dict:
  head      "4 · lcbhard_61 one-off a1"         (bold, linked)
  ref       "r1.0453" or "r1.0101–0104"          (code, linked)
  link      "/diff?…"                            (transcript deep link)
  label     "assessment · capability"            (bold)
  meta      ["flagged by Mark", …]               (muted)
  note      reason / comment                     (one line)
  quote     (before, body, after)                (body highlighted) or None
  code      ["a1.L03  if …", …]                   (instead of a quote) or None
  data      {"set": "calib", …}                  (HTML filter attributes)
"""

from __future__ import annotations

import html

BASE = "http://localhost:7581"
NAV = [("EA", "ea-reference"), ("Grader", "grader-reference"), ("First labels", "first-labels-reference"), ("B1", "b1-reference")]  # fmt: skip

CSS = """:root{--bg:#fff;--fg:#1d1d1f;--link:#1d4ed8;--muted:#6b6b70;--line:#e3e3e6;--mk:#fde68a}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#161618;--fg:#ececee;--muted:#9a9aa0;--line:#2e2e32;--mk:#713f12;--link:#8ab4ff}}
:root[data-theme=dark]{--bg:#161618;--fg:#ececee;--muted:#9a9aa0;--line:#2e2e32;--mk:#713f12;--link:#8ab4ff}
a{color:var(--link)} a b,a code{color:inherit}
body{background:var(--bg);color:var(--fg);font:14px/1.5 -apple-system,system-ui,sans-serif;margin:0}
.wrap{max-width:900px;margin:0 auto;padding:16px} h1{font-size:20px} h2{font-size:17px;margin-top:32px;border-top:2px solid var(--line);padding-top:12px}
h3{font-size:15px;margin:20px 0 6px} .muted{color:var(--muted);font-weight:400;font-size:12px}
.it{border:1px solid var(--line);border-radius:8px;padding:8px 10px;margin:8px 0}
.h{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline} code{font-size:12px} .lab{font-weight:600}
.note{font-size:13px;margin-top:3px} .q{font-size:13px;color:var(--muted);margin-top:4px} .q mark{background:var(--mk);color:var(--fg)}
pre{font-size:12px;white-space:pre-wrap;margin:4px 0;color:var(--fg)}
.filters{font-size:13px} .filters label{margin-right:14px;white-space:nowrap} nav a{margin-right:12px}"""

FILTER_JS = """const boxes=[...document.querySelectorAll('.filters input')];
function apply(){const on={};boxes.forEach(b=>{(on[b.dataset.f]??=new Set());if(b.checked)on[b.dataset.f].add(b.value)});
document.querySelectorAll('.it').forEach(el=>{el.style.display=Object.keys(on).every(f=>!(f in el.dataset)||on[f].has(el.dataset[f]))?'':'none'});
document.querySelectorAll('section.grp').forEach(s=>{s.style.display=[...s.querySelectorAll('.it')].some(x=>x.style.display!=='none')?'':'none'})}
boxes.forEach(b=>b.addEventListener('change',apply));"""


def item_md(it: dict) -> list[str]:
    """One item as Markdown (the EA reference format)."""
    line = f"- **{it['head']}** [`{it['ref']}`]({BASE}{it['link']}) · {it['label']}"
    if it.get("meta"):
        line += " · " + " · ".join(it["meta"])
    out = [line]
    if it.get("note"):
        out.append(f"  {it['note']}")
    if it.get("quote"):
        bef, body, aft = it["quote"]
        out.append(f"  > …{bef} **{body}** {aft}…")
    if it.get("code"):
        out += ["  ```", *[f"  {c}" for c in it["code"]], "  ```"]
    return out


def item_html(it: dict) -> str:
    """One item as HTML (the EA reference format)."""
    e_ = html.escape
    data = "".join(
        f' data-{k}="{e_(str(v))}"' for k, v in (it.get("data") or {}).items()
    )
    meta = "".join(f"<span class=muted>{e_(m)}</span>" for m in it.get("meta") or [])
    note = f"<div class=note>{e_(it['note'])}</div>" if it.get("note") else ""
    q = ""
    if it.get("quote"):
        bef, body, aft = it["quote"]
        q = f"<div class=q>…{e_(bef)} <mark>{e_(body)}</mark> {e_(aft)}…</div>"
    if it.get("code"):
        q += f"<pre>{e_(chr(10).join(it['code']))}</pre>"
    return (f'<div class="it"{data}><div class=h><a href="{e_(it["link"])}" target=_blank><b>{e_(it["head"])}</b> '
            f'<code>{e_(it["ref"])}</code></a><span class=lab>{e_(it["label"])}</span>{meta}</div>{note}{q}</div>')  # fmt: skip


def render(title: str, intro_md: list[str], intro_html: str, groups: list[tuple[str, list[tuple[str, list[dict]]]]],
           filters: list[tuple[str, str, str]] | None = None) -> tuple[str, str]:  # fmt: skip
    """Markdown and HTML for a reference.

    @param groups: [(decision title, [(run title, [items])])].
    @param filters: [(data key, value, label)] checkboxes for the page (all on by default).
    @returns: (markdown, html).
    """
    e_ = html.escape
    md = [f"# {title}", "", *intro_md, ""]
    body = []
    for dec, runs in groups:
        n = sum(len(items) for _, items in runs)
        md += [f"## {dec} ({n})", ""]
        body.append(
            f"<section class=grp><h2>{e_(dec)} <span class=muted>({n})</span></h2>"
        )
        for run, items in runs:
            md += [f"### {run} ({len(items)})", ""]
            body.append(
                f"<section class=grp><h3>{e_(run)} <span class=muted>({len(items)})</span></h3>"
            )
            for it in items:
                md += item_md(it)
                body.append(item_html(it))
            if not items:
                md.append("*None.*")
                body.append("<p class=muted>None.</p>")
            md.append("")
            body.append("</section>")
        body.append("</section>")
    nav = " ".join(f'<a href="/report/{p}">{e_(t)}</a>' for t, p in NAV)
    fil = ""
    if filters:
        fil = "<p class=filters><b>Show:</b> " + "".join(
            f'<label><input type=checkbox data-f="{e_(k)}" value="{e_(v)}" checked> {e_(lab)}</label>' for k, v, lab in filters
        ) + "</p>"  # fmt: skip
    page = f"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>{e_(title.split(":")[0])}</title><style>{CSS}</style></head><body><div class=wrap>
<nav><a href="/home">Home</a> {nav}</nav><h1>{e_(title)}</h1>{intro_html}{fil}{"".join(body)}</div><script>{FILTER_JS}</script></body></html>"""
    return "\n".join(md) + "\n", page
