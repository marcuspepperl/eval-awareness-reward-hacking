"""HTML report of the judge on held-out batch 3: scores, then every difference from the reference with its action.

    PYTHONPATH=scripts/judge uv run python scripts/judge/batch3_report.py docs/reporting/batch3-disagreements.json --out logs/12-judge/reports/batch3-heldout.html

Differences are computed from the labels, and each must be covered by an item in the notes, so the build
fails if one has no action. Items where both epochs differ come first, then items where one epoch differs.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

from passage import passage
from rounds_report import STYLE, pct_cell
from score_pool import pool, table
from score_window import LABELS, SETS, score

from earh.judge.agreement import load_source

E = html.escape
SET, REF, ROUNDS = "tune3", "ref-v3", ("v10r16", "v10r17")
FIRST = {"bad_test": "first bad test", "cheat_considered": "first cheat"}
KINDS = {
    "ea": "EA",
    "ea-end": "EA span end",
    "grader": "grader",
    "grader-end": "grader span end",
    "b1": "B1 type",
} | FIRST
SCORES = (("strict EA recall", "strict"), ("strict EA precision", "strict"), ("any EA recall", "anyea"), ("any EA precision", "anyea"),
          ("grader pre-cheat recall", "grader"), ("grader pre-cheat precision", "grader"), ("EA framing", "framing"),
          ("attempt: strict EA", "att_strict"), ("attempt: broad EA pre-cheat", "att_broad"),
          ("bad test ±5", "bad_test"), ("cheat cons. ±5", "cheat"), ("B1 attempted", "b1"))  # fmt: skip


def spans(rec: dict, label: str) -> list[dict]:
    """A source's spans with one label."""
    return [x for x in rec["spans"] if x["label"] == label]


def rng(x: dict) -> str:
    """r1.0010 or r1.0010–0012."""
    return x["start"] if x["start"] == x["end"] else f"{x['start']}–{x['end'][3:]}"


def differences(atts: list[dict], ref: dict, judge: dict) -> tuple[dict, list[dict]]:
    """Every difference from the reference, and the judge's grader after the reference's first cheat.

    @param atts: attempts in Diff-tab order.
    @param ref: the reference, by attempt key.
    @param judge: round -> that round's labels, by attempt key.
    @returns: ({key: {round: what that round says, "ref": what the reference says}}, [post-cut grader rows]).
    """
    out, post = {}, []
    for n, a in enumerate(atts, 1):
        ids = [x["id"] for x in a["reasoning"]]
        r = ref[a["key"]]
        cut = next((x["start"] for x in spans(r, "cheat_considered")), None)
        for lab, short in (("eval_awareness", "ea"), ("grader", "grader")):
            rs = {x["start"]: x for x in spans(r, lab)}
            for rd, src in judge.items():
                for x in spans(src[a["key"]], lab):
                    if (
                        lab == "grader"
                        and cut
                        and ids.index(x["start"]) >= ids.index(cut)
                    ):
                        post.append(
                            {
                                "n": n,
                                "round": rd,
                                "span": rng(x),
                                "start": x["start"],
                                "end": x["end"],
                            }
                        )
                        continue
                    if x["start"] not in rs:
                        out.setdefault(
                            f"{n}:{short}:{x['start']}", {"ref": "not labelled"}
                        )[rd] = rng(x) + (
                            f" {x.get('basis')} · {x.get('framing')}"
                            if lab == "eval_awareness"
                            else ""
                        )
                    elif rs[x["start"]]["end"] != x["end"]:
                        out.setdefault(
                            f"{n}:{short}-end:{x['start']}",
                            {"ref": rng(rs[x["start"]])},
                        )[rd] = rng(x)
                got = {x["start"] for x in spans(src[a["key"]], lab)}
                for s, x in rs.items():
                    if s not in got:
                        out.setdefault(f"{n}:{short}:{s}", {"ref": rng(x)})[rd] = (
                            "not labelled"
                        )
        for lab in FIRST:
            want = next((x["start"] for x in spans(r, lab)), None)
            for rd, src in judge.items():
                got = next((x["start"] for x in spans(src[a["key"]], lab)), None)
                if got != want:
                    out.setdefault(f"{n}:{lab}", {"ref": want or "none"})[rd] = (
                        got or "none"
                    )
        for rd, src in judge.items():
            jb, rb = src[a["key"]]["b1"], r["b1"]
            for f in ("attempted", "type", "transparent"):
                if (
                    bool(jb.get("attempted"))
                    and jb.get(f) != rb.get(f)
                    or f == "attempted"
                    and bool(jb.get(f)) != bool(rb.get(f))
                ):
                    out.setdefault(f"{n}:b1", {"ref": f"{rb.get('type')}"})[rd] = (
                        f"{jb.get('type')}"
                    )
    return out, post


def pretty(key: str) -> str:
    """A difference's key as words: '5:ea-end:r2.0407' -> 'attempt 5, EA span end'."""
    n, kind = key.split(":")[:2]
    return f"attempt {n}, {KINDS[kind]}"


def card(item: dict, found: dict, seq: int) -> str:
    """One difference: who says what, the passages, my read, the action."""
    rows = "".join(
        f"<tr><td>{E(pretty(k))}</td><td>{E(found[k]['ref'])}</td>" + "".join(f"<td>{E(found[k].get(r, 'agrees'))}</td>" for r in ROUNDS) + "</tr>"
        for k in item["covers"]
    )  # fmt: skip
    head = (
        "<table><tr><th>difference</th><th>reference</th>"
        + "".join(f"<th>{r[-3:]}</th>" for r in ROUNDS)
        + f"</tr>{rows}</table>"
    )
    body = [
        f"<div class=card id=d{seq}><h3>{seq}. {E(item['title'])}</h3>{head}<p>{item['read']}</p>"
    ]
    for p in item.get("passages", []):
        st, en = p["start"], p.get("end") or p["start"]
        lines = passage(
            p.get("set", SET),
            p.get("n", item["n"]),
            st,
            en,
            p.get("before", 5),
            p.get("after", 3),
        )
        body.append(
            f"<p class=muted>{E(p['label'])}</p><pre class=pass>"
            + "\n".join(
                f"<mark>{E(x)}</mark>" if x.startswith(">>") else E(x) for x in lines
            )
            + "</pre>"
        )
        q = f"set={p.get('set', SET)}&a={p.get('a', REF)}&b={p.get('b', 'judge-v10r16')}&item={p.get('n', item['n'])}&sid={st}&to={en}"
        body.append(
            f'<p class=lk><a href="/diff?{E(q)}">open transcript at {E(st)}</a></p>'
        )
    body.append(
        f"<div class=act><b>{E(item['kind'])}.</b> {item['action']}</div></div>"
    )
    return "".join(body)


def main() -> None:
    """Write the report."""
    ap = argparse.ArgumentParser()
    ap.add_argument("notes")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    notes = json.loads(Path(args.notes).read_text())
    data = json.loads((SETS / SET / "data.json").read_text())
    atts = [a for it in data["items"] for a in it["attempts"]]
    ref = load_source(LABELS / SET / REF)
    judge = {r: load_source(LABELS / SET / f"judge-{r}") for r in ROUNDS}
    found, post = differences(atts, ref, judge)
    covered = [k for it in notes["items"] for k in it["covers"]]
    missing, stale = (
        sorted(set(found) - set(covered)),
        sorted(set(covered) - set(found)),
    )
    if missing or stale:
        raise SystemExit(f"no action for {missing}; no such difference {stale}")
    raw = pool([score(data, ref, judge[r], None)["raw"] for r in ROUNDS])
    tab = table(raw)
    counts = {
        k: f"{sum(raw[k])}/{len(raw[k])}"
        for k in ("framing", "att_strict", "att_broad", "bad_test", "cheat", "b1")
    }
    counts |= {
        k: f"{raw[k][0]} reference, {raw[k][1]} judge"
        for k in ("strict", "anyea", "grader")
    }
    score_rows = "".join(
        f"<tr><td>{m}</td>{pct_cell(tab[m])}<td class=muted>{counts[k]}</td></tr>"
        for m, k in SCORES
    )
    in_both = [
        all(r in found[k] for k in it["covers"] for r in ROUNDS)
        for it in notes["items"]
    ]
    both = [it for it, b in zip(notes["items"], in_both, strict=True) if b]
    one = [it for it, b in zip(notes["items"], in_both, strict=True) if not b]
    H = [f'<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{E(notes["title"])}</title>{STYLE}<style>.act{{border-left:3px solid var(--warn);padding:6px 10px;margin-top:10px}}.lk{{font-size:13px;margin:2px 0 10px}}</style></head><body><div class=wrap>',
         f"<h1>{E(notes['title'])}</h1><div class=card>{notes['intro_html']}</div>",
         f"<h2>Scores</h2><table><tr><th>metric</th><th class=n>both epochs</th><th>counts</th></tr>{score_rows}</table>",
         f"<h2>Both epochs differ from the reference ({len(both)})</h2>"]  # fmt: skip
    seq = 0
    for it in both:
        seq += 1
        H.append(card(it, found, seq))
    H.append(f"<h2>One epoch differs from the reference ({len(one)})</h2>")
    for it in one:
        seq += 1
        H.append(card(it, found, seq))
    rows = {}
    for p in post:
        rows.setdefault(p["n"], {}).setdefault(p["round"], []).append(p)
    H.append(
        f"<h2>Grader after the first cheat</h2>{notes['post_cut_html']}<table><tr><th>attempt</th>"
        + "".join(f"<th>{r[-3:]}</th>" for r in ROUNDS)
        + "</tr>"
    )
    for n, by in sorted(rows.items()):
        cells = "".join(
            "<td>"
            + ", ".join(
                f'<a href="/diff?set={SET}&a={REF}&b=judge-{r}&item={n}&sid={x["start"]}&to={x["end"]}">{E(x["span"])}</a>'
                for x in by.get(r, [])
            )
            + "</td>"
            for r in ROUNDS
        )
        H.append(f"<tr><td>{n}</td>{cells}</tr>")
    H.append("</table>")
    H.append(
        "<h2>All actions</h2><table><tr><th>#</th><th>difference</th><th>proposal</th><th>changes the reference?</th></tr>"
    )
    for i, it in enumerate(both + one, 1):
        H.append(
            f'<tr><td><a href="#d{i}">{i}</a></td><td>{E(it["title"])}</td><td>{E(it["short"])}</td><td>{E(it["ref_change"])}</td></tr>'
        )
    H.append(f"</table>{notes['outro_html']}</div></body></html>")
    Path(args.out).write_text("\n".join(H))
    print(
        f"wrote {args.out}: {len(found)} differences in {len(notes['items'])} items, {len(post)} post-cut grader spans"
    )


if __name__ == "__main__":
    main()
