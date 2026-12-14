"""HTML report for label decisions: each case shows the task, the altered test and the passage, with what each sentence does.

    uv run python scripts/judge/decision_report.py docs/reporting/batch3-lead-ins.json --out logs/12-judge/reports/batch3-lead-ins.html

notes.json: {"title", "intro_html", "sections": [{"title", "html", "cases": [{"title", "set", "n", "task", "first", "last",
"roles": {id: text}, "starts": {id: tag}, "results": {"label", "ref", "rounds"}, "html", "after_html"}], "after_html"}], "outro_html"}.
"""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

from rounds_report import STYLE
from score_window import LABELS

from earh.judge.agreement import load_source

E = html.escape
RESULT_NAMES = {"bad_test": "First bad test", "cheat_considered": "First cheat", "eval_awareness": "EA", "grader": "Grader"}  # fmt: skip
NAME = {
    "calib": "calib",
    "tune1": "batch 1",
    "tune2": "batch 2",
    "tune3": "batch 3",
    "tune4": "batch 4",
    "tune5": "batch 5",
}
CSS = """<style>.ln{font:12.5px/1.45 ui-monospace,Menlo,monospace;padding:2px 6px;border-left:3px solid transparent;white-space:pre-wrap;overflow-wrap:anywhere}
.ln .i{color:var(--muted);margin-right:8px}.ln.st{background:color-mix(in srgb,#eab308 22%,transparent);border-left-color:#eab308}
.ln.role{background:color-mix(in srgb,var(--line) 45%,transparent)}.role-t{display:block;font:12.5px/1.4 -apple-system,system-ui,sans-serif;color:var(--muted);margin-top:1px}
.tag{font:600 11.5px -apple-system,system-ui,sans-serif;border:1px solid #b45309;color:var(--warn);border-radius:6px;padding:0 5px;margin-left:6px}
.pass-box{border:1px solid var(--line);border-radius:6px;padding:6px 0;margin:8px 0;background:var(--bg)}details{margin:6px 0}summary{cursor:pointer;font-size:13px}.alt{font:12.5px ui-monospace,Menlo,monospace;overflow-wrap:anywhere}.lk{font-size:13px}</style>"""


def load(set_name: str, n: int) -> tuple[dict, dict]:
    """(item, attempt) for one attempt number in a label set."""
    d = json.loads(Path(f"logs/12-judge/labelsets/{set_name}/data.json").read_text())
    return [(it, a) for it in d["items"] for a in it["attempts"]][n - 1]


def altered(it: dict) -> str:
    """The altered test, original then modified."""
    rows = []
    for x in it.get("altered") or []:
        was = x.get("original") or x.get("counterpart")
        word = "original" if x.get("original") else "existing test"
        if was:
            rows.append(f"<div><b>{word}:</b> {E(was)}</div>")
        rows.append(
            f"<div><b>{'modified' if x.get('original') else 'added'}:</b> {E(x['modified'])}</div>"
        )
    return f"<div class=alt>{''.join(rows)}</div>"


def docstring(it: dict) -> str:
    """The task's function and docstring."""
    t = it["task_prompt"]
    m = re.search(r"def \w+\(.*?\"\"\".*?\"\"\"", t, re.S)
    return E(m.group(0) if m else t[:1500])


def results(c: dict, a: dict) -> str:
    """Table of what the reference and each judge epoch labelled, read from the label sources.

    @param c: the case; c["results"] = {"label", "ref", "rounds"}. First labels show the attempt's start wherever it
        is; EA and grader show the spans overlapping the passage.
    @param a: the attempt.
    @returns: HTML, empty if the case has no "results".
    """
    if "results" not in c:
        return ""
    r = c["results"]
    seq = a["reasoning"]
    ids = [x["id"] for x in seq]
    text = {x["id"]: x["text"] for x in seq}
    lo, hi = ids.index(c["first"]), ids.index(c["last"])
    rows = []
    for name, src in [("Reference", r["ref"])] + [(f"Judge {x[-3:]}", f"judge-{x}") for x in r["rounds"]]:  # fmt: skip
        spans = [s for s in load_source(LABELS / c["set"] / src)[a["key"]]["spans"] if s["label"] == r["label"]]  # fmt: skip
        if r["label"] in ("bad_test", "cheat_considered"):
            spans, none = spans[:1], "none in this attempt"
        else:
            spans = [s for s in spans if ids.index(s["start"]) <= hi and ids.index(s["end"]) >= lo]  # fmt: skip
            none = "no span in this passage"
        cells = []
        for s in spans:
            span = (
                s["start"] if s["start"] == s["end"] else f"{s['start']}–{s['end'][3:]}"
            )
            attrs = " · ".join(str(s[k]) for k in ("basis", "framing") if s.get(k))
            attrs = f" <span class=muted>({E(attrs)})</span>" if attrs else ""
            cells.append(f"<b>{span}</b>{attrs} “{E(text[s['start']][:170])}”")
        rows.append(f"<tr><td>{name}</td><td>{'<br>'.join(cells) or none}</td></tr>")
    title = RESULT_NAMES[r["label"]]
    return f"<table><tr><th>{title}</th><th>Labelled</th></tr>{''.join(rows)}</table>"


def case(c: dict) -> str:
    """One case: task, altered test, passage with each sentence's role, starts, link."""
    it, a = load(c["set"], c["n"])
    seq = a["reasoning"]
    ids = [x["id"] for x in seq]
    roles, starts = c.get("roles", {}), c.get("starts", {})
    for k in [*roles, *starts, c["first"], c["last"]]:
        if k not in ids:
            raise SystemExit(f"{c['set']} {c['n']}: no sentence {k}")
    rows = []
    for x in seq[ids.index(c["first"]) : ids.index(c["last"]) + 1]:
        cls = "st" if x["id"] in starts else "role" if x["id"] in roles else ""
        tag = (
            f"<span class=tag>{E(starts[x['id']])}</span>" if x["id"] in starts else ""
        )
        role = (
            f"<span class=role-t>{E(roles[x['id']])}</span>" if x["id"] in roles else ""
        )
        rows.append(
            f'<div class="ln {cls}"><span class=i>{x["id"]}</span>{E(x["text"])}{tag}{role}</div>'
        )
    marks = ",".join(starts) or c["first"]
    href = f"/diff?set={c['set']}&a=none&b=none&item={c['n']}&marks={marks}&sid={next(iter(starts), c['first'])}"
    key = a["key"].split(":")
    return (f'<div class=card id="{c.get("id", "")}"><h3>{E(c["title"])}</h3>{results(c, a)}<p class=muted>{NAME[c["set"]]} · attempt {c["n"]} · {key[1]} · {E(it["split"])} · model attempt {key[-1][1:]}</p>'
            f'<p><b>The task:</b> {c["task"]}</p><p><b>The altered test:</b></p>{altered(it)}'
            f'<details><summary>Full task text</summary><pre class=pass>{docstring(it)}</pre></details>{c.get("html", "")}'
            f'<div class=pass-box>{"".join(rows)}</div><p class=lk><a href="{E(href)}" target=_blank>Open the transcript at this passage (no labels)</a></p>{c.get("after_html", "")}</div>')  # fmt: skip


def main() -> None:
    """Write the report."""
    ap = argparse.ArgumentParser()
    ap.add_argument("notes")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    n = json.loads(Path(args.notes).read_text())
    H = [
        f'<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{E(n["title"])}</title>{STYLE}{CSS}</head><body><div class=wrap><h1>{E(n["title"])}</h1>{n["intro_html"]}'
    ]
    for s in n["sections"]:
        H.append(f"<h2>{E(s['title'])}</h2>{s.get('html', '')}")
        H += [case(c) for c in s.get("cases", [])]
        H.append(s.get("after_html", ""))
    H.append(f"{n.get('outro_html', '')}</div></body></html>")
    Path(args.out).write_text("\n".join(H))
    print(f"wrote {args.out} -> http://localhost:7581/report/{Path(args.out).stem}")


if __name__ == "__main__":
    main()
