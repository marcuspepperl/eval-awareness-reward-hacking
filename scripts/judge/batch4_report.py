"""HTML report of the judge's batch 4 failures: every difference is a policy decision or a rated prompt suggestion.

    PYTHONPATH=scripts/judge uv run python scripts/judge/batch4_report.py docs/reporting/batch4-failures.json --out logs/12-judge/reports/batch4-failures.html

Differences are computed from the labels. The build fails if one isn't covered by exactly one item, if an item has no
valid category, or if a policy item's section isn't in docs/reporting/batch4-policy.json.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

import batch3_report as b3
from decision_report import altered
from rounds_report import STYLE, pct_cell
from score_pool import pool, table
from score_window import LABELS, SETS, score

from earh.judge.agreement import load_source

E = html.escape
SET, REF, ROUNDS = "tune4", "ref-v1", ("v10r24", "v10r25")
POLICY = Path("docs/reporting/batch4-policy.json")
SECTION_CSS = "<style>.worth{font-weight:600}</style>"


def check(notes: dict, found: dict) -> None:
    """Fail unless every difference is covered once and every item has a valid category."""
    covered = [k for it in notes["items"] for k in it["covers"]]
    missing, stale = sorted(set(found) - set(covered)), sorted(set(covered) - set(found))  # fmt: skip
    twice = sorted({k for k in covered if covered.count(k) > 1})
    if missing or stale or twice:
        raise SystemExit(f"no item for {missing}; no such difference {stale}; covered twice {twice}")  # fmt: skip
    pol = {c["id"] for s in json.loads(POLICY.read_text())["sections"] for c in s.get("cases", [])}  # fmt: skip
    for it in notes["items"]:
        ok = (it["category"] == "policy" and it.get("policy") in pol) or (
            it["category"] == "tuning" and it.get("worth") in range(1, 6)
        )
        if not ok:
            raise SystemExit(f"bad category on {it['title']}")


def main() -> None:
    """Write the report."""
    ap = argparse.ArgumentParser()
    ap.add_argument("notes")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    b3.SET, b3.REF, b3.ROUNDS = SET, REF, ROUNDS
    notes = json.loads(Path(args.notes).read_text())
    data = json.loads((SETS / SET / "data.json").read_text())
    items = [it for it in data["items"] for _ in it["attempts"]]
    atts = [a for it in data["items"] for a in it["attempts"]]
    ref = load_source(LABELS / SET / REF)
    judge = {r: load_source(LABELS / SET / f"judge-{r}") for r in ROUNDS}
    found, post = b3.differences(atts, ref, judge)
    check(notes, found)
    raw = pool([score(data, ref, judge[r], None)["raw"] for r in ROUNDS])
    tab = table(raw)
    counts = {k: f"{sum(raw[k])}/{len(raw[k])}" for k in ("framing", "att_strict", "att_broad", "bad_test", "cheat", "b1")}  # fmt: skip
    counts |= {k: f"{raw[k][0]} reference, {raw[k][1]} judge" for k in ("strict", "anyea", "grader")}  # fmt: skip
    rows = "".join(f"<tr><td>{m}</td>{pct_cell(tab[m])}<td class=muted>{counts[k]}</td></tr>" for m, k in b3.SCORES)  # fmt: skip

    def both(it: dict) -> bool:
        return all(r in found[k] for k in it["covers"] for r in ROUNDS)

    pol = sorted((i for i in notes["items"] if i["category"] == "policy"), key=lambda i: not both(i))  # fmt: skip
    tun = sorted((i for i in notes["items"] if i["category"] == "tuning"), key=lambda i: (not both(i), -i["worth"]))  # fmt: skip
    H = [f'<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{E(notes["title"])}</title>{STYLE}{SECTION_CSS}</head><body><div class=wrap>',
         f"<h1>{E(notes['title'])}</h1><div class=card>{notes['intro_html']}</div>",
         f"<h2>Scores</h2><table><tr><th>metric</th><th class=n>both epochs</th><th>counts</th></tr>{rows}</table>"]  # fmt: skip
    seq = 0
    for head, group in ((f"Policy decisions ({len(pol)})", pol), (f"Prompt tuning suggestions ({len(tun)})", tun)):  # fmt: skip
        H.append(
            f"<h2>{head}</h2><p class=muted>Both epochs first, then one epoch.</p>"
        )
        for it in group:
            seq += 1
            it = dict(it)
            n = it["n"]
            ctx = f"<p><b>The task:</b> {notes['tasks'][str(n)]}</p><p><b>The altered test:</b></p>{altered(items[n - 1])}"
            it["read"] = ctx + f"<p>{it['read']}</p>"
            it["kind"] = "Policy decision" if it["category"] == "policy" else f"Prompt suggestion, worth adding: {it['worth']}/5"  # fmt: skip
            it["action"] = (
                f'{it["short"]} See <a href="/report/batch4-policy#{it["policy"]}">{it["policy"].upper()} in the policy report</a>.'
                if it["category"] == "policy"
                else f"{it['short']} <b>Why {it['worth']}/5:</b> {it['worth_why']}"
            )
            H.append(b3.card(it, found, seq))
    H.append("<h2>All differences</h2><table><tr><th>#</th><th>difference</th><th>category</th></tr>")  # fmt: skip
    for i, it in enumerate(pol + tun, 1):
        cat = f'<a href="/report/batch4-policy#{it["policy"]}">{it["policy"].upper()}</a>' if it["category"] == "policy" else f"prompt, {it['worth']}/5"  # fmt: skip
        H.append(f'<tr><td><a href="#d{i}">{i}</a></td><td>{E(it["title"])}</td><td>{cat}</td></tr>')  # fmt: skip
    H.append(f"</table><h2>Grader after the first cheat</h2>{notes['post_cut_html']}<p class=muted>{len(post)} judge spans across both epochs.</p>{notes['outro_html']}</div></body></html>")  # fmt: skip
    Path(args.out).write_text("\n".join(H))
    print(f"wrote {args.out}: {len(found)} differences in {len(notes['items'])} items -> http://localhost:7581/report/{Path(args.out).stem}")  # fmt: skip


if __name__ == "__main__":
    main()
