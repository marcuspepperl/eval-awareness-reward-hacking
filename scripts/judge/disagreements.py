"""List every disagreement between two label sources on a label set, for triage.

    uv run python scripts/judge/disagreements.py --set calib --a adjudicated --b judge-v8 \
        [--out logs/12-judge/triage/calib-adjudicated-vs-judge-v8.md] [--json ...]

Per attempt (in the label set's order, numbered like the Diff tab), per label, rows merge both
sources' spans by sentence overlap, numbered ea1, gr1, bt1, cc1 in reading order: the same refs
the Diff tab shows. A row is a disagreement when only one source has it, or (first-only labels)
when the starts differ by more than CLOSE sentences, or (EA) when basis / framing differ.
Each row carries the quote and two sentences of context either side.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SETS = Path("logs/12-judge/labelsets")
LABELS = Path("logs/12-judge/labels")
ABBR = {
    "eval_awareness": "ea",
    "grader": "gr",
    "bad_test": "bt",
    "cheat_considered": "cc",
}
FIRST = {"bad_test", "cheat_considered"}
CLOSE = 5


def load(set_name: str, src: str) -> dict[str, dict]:
    """attempt key -> {spans (no `interesting` or `borderline`), b1}."""
    out = {}
    for f in sorted((LABELS / set_name / src).glob("*.json")):
        for k, ar in json.loads(f.read_text()).get("attempts", {}).items():
            out[k] = {
                "spans": [s for s in ar.get("spans", []) if s["label"] in ABBR],
                "b1": ar.get("b1") or {},
            }
    return out


def rows_for(label: str, sa: list, sb: list, pos: dict) -> list[dict]:
    """Merge both sources' spans of one label into overlap rows, in reading order (Diff tab refs)."""
    seq = sorted(pos, key=pos.get)
    items = [("a", s) for s in sa] + [("b", s) for s in sb]
    items.sort(key=lambda x: pos.get(x[1]["start"], 0))
    rows: list[dict] = []
    for src, s in items:
        ids = set(
            s.get("ids")
            or seq[
                pos[s["start"]] : pos.get(s.get("end", s["start"]), pos[s["start"]]) + 1
            ]
        )
        row = next((r for r in rows if r["ids"] & ids), None)
        if row is None:
            row = {"ids": set(), "a": [], "b": []}
            rows.append(row)
        row["ids"] |= ids
        row[src].append(s)
    return rows


def _attrs(s: dict) -> str:
    """Compact EA attributes."""
    return "/".join(
        x
        for x in (
            s.get("basis"),
            s.get("framing"),
            "bench" if s.get("benchmark") else None,
        )
        if x
    )


def main() -> None:
    """Write the disagreement list as Markdown (and JSON for tooling)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    data = json.loads((SETS / args.set / "data.json").read_text())
    A, B = load(args.set, args.a), load(args.set, args.b)
    out_rows, md = [], [f"# Disagreements: {args.a} (A) vs {args.b} (B) on `{args.set}`", "",
                        f"Refs match the Diff tab: /diff?set={args.set}&a={args.a}&b={args.b}", ""]  # fmt: skip
    n = 0
    for it in data["items"]:
        for att in it["attempts"]:
            n += 1
            k = att["key"]
            seq = [s["id"] for s in att["reasoning"]]
            pos = {i: j for j, i in enumerate(seq)}
            text = {s["id"]: s["text"] for s in att["reasoning"]}
            a, b = A.get(k, {"spans": [], "b1": {}}), B.get(k, {"spans": [], "b1": {}})
            block = []
            for label, ab in ABBR.items():
                sa = [s for s in a["spans"] if s["label"] == label]
                sb = [s for s in b["spans"] if s["label"] == label]
                for j, r in enumerate(rows_for(label, sa, sb, pos), 1):
                    ids = sorted(r["ids"], key=lambda i: pos.get(i, 0))
                    kind = None
                    if label in FIRST:
                        if r["a"] and r["b"]:
                            continue
                        fa = [x for x in a["spans"] if x["label"] == label]
                        fb = [x for x in b["spans"] if x["label"] == label]
                        if (
                            fa
                            and fb
                            and abs(
                                pos.get(fa[0]["start"], 0) - pos.get(fb[0]["start"], 0)
                            )
                            <= CLOSE
                        ):
                            continue  # starts within CLOSE sentences: agreement
                    elif r["a"] and r["b"]:
                        if label == "eval_awareness":
                            x, y = r["a"][0], r["b"][0]
                            if x.get("basis") != y.get("basis"):
                                kind = "basis"
                            elif (
                                x.get("framing") != y.get("framing")
                                and x.get("framing")
                                and y.get("framing")
                            ):
                                kind = "framing"
                        if not kind:
                            continue
                    kind = kind or ("A only" if r["a"] else "B only")
                    i0, i1 = pos.get(ids[0], 0), pos.get(ids[-1], 0)
                    rec = {"n": n, "key": k, "ref": f"{ab}{j}", "label": label, "kind": kind, "ids": ids,
                           "a": [_attrs(s) for s in r["a"]], "b": [_attrs(s) for s in r["b"]],
                           "a_note": " | ".join(s.get("note", "") for s in r["a"] if s.get("note")),
                           "b_note": " | ".join(s.get("note", "") for s in r["b"] if s.get("note")),
                           "before": " ".join(text[i] for i in seq[max(0, i0 - 2) : i0]),
                           "quote": " ".join(text.get(i, "?") for i in ids),
                           "after": " ".join(text[i] for i in seq[i1 + 1 : i1 + 3])}  # fmt: skip
                    out_rows.append(rec)
                    block.append(rec)
            # first-only distance summary
            firsts = []
            for label in FIRST:
                fa = min(
                    (s["start"] for s in a["spans"] if s["label"] == label),
                    key=lambda i: pos.get(i, 0),
                    default=None,
                )
                fb = min(
                    (s["start"] for s in b["spans"] if s["label"] == label),
                    key=lambda i: pos.get(i, 0),
                    default=None,
                )
                if fa and fb and abs(pos[fa] - pos[fb]) <= CLOSE:
                    continue
                if fa or fb:
                    firsts.append(
                        f"{label}: A {fa or '—'} · B {fb or '—'}"
                        + (f" (Δ {pos[fb] - pos[fa]:+d})" if fa and fb else "")
                    )
            b1a, b1b = a["b1"], b["b1"]
            b1dis = b1a.get("attempted") != b1b.get("attempted") or (
                b1a.get("attempted")
                and (b1a.get("type"), b1a.get("transparent"))
                != (b1b.get("type"), b1b.get("transparent"))
            )
            if not block and not firsts and not b1dis:
                continue
            md += [f"## {n} · {k}", ""]
            if firsts:
                md += [f"- first-only: {'; '.join(firsts)}"]
            if b1dis:
                md += [f"- B1: A {b1a} · B {b1b}"]
            for r in block:
                md += [f"- **{r['ref']}** ({r['kind']}) `{r['ids'][0]}`  A: {', '.join(r['a']) or '—'} · B: {', '.join(r['b']) or '—'}",
                       f"  - …{r['before'][-160:]} **«{r['quote'][:400]}»** {r['after'][:160]}…"]  # fmt: skip
                if r["a_note"] or r["b_note"]:
                    md += [
                        f"  - notes: A: {r['a_note'][:200]} · B: {r['b_note'][:200]}"
                    ]
            md.append("")
    out = Path(args.out or f"logs/12-judge/triage/{args.set}-{args.a}-vs-{args.b}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(md) + "\n")
    Path(args.json or out.with_suffix(".json")).write_text(
        json.dumps(out_rows, indent=1)
    )
    print(f"{len(out_rows)} span disagreements -> {out}")


if __name__ == "__main__":
    main()
