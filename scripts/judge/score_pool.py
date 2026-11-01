"""Pooled judge agreement over calib + batches 1-2, per round (epoch) and averaged, plus the boundary set.

    uv run python scripts/judge/score_pool.py --rounds v10r6 v10r7 [--diffs] [--ref-cut] [--json out.json]

Counts are summed over the sets before the percentages are taken (pooled), so a set with more
occurrences weighs more. `--diffs` lists every disagreement once, with the rounds it appears in, so
stable errors stand apart from epoch noise.
"""

from __future__ import annotations

import argparse
import io
import json
from collections import defaultdict
from contextlib import redirect_stdout
from pathlib import Path

from boundary_set import score as boundary_score
from score_window import LABELS, SETS, score

from earh.judge.agreement import load_source

REFS = {
    "calib": "adjudicated",
    "tune1": "opus-adj",
    "tune2": "ref-v3",
    "tune3": "ref-v3",
}
TUNING_SETS = (
    "calib",
    "tune1",
    "tune2",
)  # the default; batch 3 is held out and only scored by name
OCC = (("strict", "strict EA"), ("anyea", "any EA"), ("grader", "grader pre-cheat"))
RATES = (("basis", "EA basis"), ("framing", "EA framing"), ("att_strict", "attempt: strict EA"),
         ("att_broad", "attempt: broad EA pre-cheat"), ("bad_test", "bad test ±5"),
         ("cheat", "cheat cons. ±5"), ("b1", "B1 attempted"))  # fmt: skip


def pool(raws: list[dict]) -> dict:
    """Sum raw counts from several score() results."""
    out = {k: [0, 0, 0, 0] for k, _ in OCC} | {k: [] for k, _ in RATES}
    for r in raws:
        for k, _ in OCC:
            out[k] = [a + b for a, b in zip(out[k], r[k], strict=True)]
        for k, _ in RATES:
            out[k] = out[k] + r[k]
    return out


def table(raw: dict) -> dict[str, float | None]:
    """Metric name -> percentage (None when undefined)."""
    pct = lambda a, b: 100 * a / b if b else None  # noqa: E731
    t = {}
    for k, name in OCC:
        nr, nj, mr, mj = raw[k]
        t[f"{name} recall"] = pct(mr, nr)
        t[f"{name} precision"] = pct(mj, nj)
    for k, name in RATES:
        t[name] = pct(sum(raw[k]), len(raw[k]))
    return t


def boundary(run: str) -> dict[str, str]:
    """Boundary totals and failing cases for one round."""
    if not (Path("logs/12-judge") / run / "boundary").exists():
        return {"totals": "not run", "fails": []}
    buf = io.StringIO()
    with redirect_stdout(buf):
        boundary_score(Path("logs/12-judge") / run / "boundary")
    lines = buf.getvalue().splitlines()
    return {
        "totals": " · ".join(x for x in lines if x.startswith(("grader:", "ea:"))),
        "fails": [x for x in lines if x.startswith("XX")],
    }


def main() -> None:
    """Print pooled tables, boundary results and (optionally) the disagreement list."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", nargs="+", required=True)
    ap.add_argument("--sets", nargs="+", default=list(TUNING_SETS))
    ap.add_argument("--ref-cut", action="store_true")
    ap.add_argument("--diffs", action="store_true")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    res = {}  # (round, set) -> score()
    for s in args.sets:
        data = json.loads((SETS / s / "data.json").read_text())
        ref = load_source(LABELS / s / REFS[s])
        for r in args.rounds:
            res[r, s] = score(
                data, ref, load_source(LABELS / s / f"judge-{r}"), None, args.ref_cut
            )
    cols = {
        f"{r} pooled": pool([res[r, s]["raw"] for s in args.sets]) for r in args.rounds
    }
    cols |= {
        f"{s} (all rounds)": pool([res[r, s]["raw"] for r in args.rounds])
        for s in args.sets
    }
    cols["ALL pooled"] = pool([v["raw"] for v in res.values()])
    tabs = {c: table(v) for c, v in cols.items()}
    fmt = lambda v: "—" if v is None else f"{v:.0f}%"  # noqa: E731
    print("| metric | " + " | ".join(tabs) + " |")
    print("|---|" + "---|" * len(tabs))
    for m in next(iter(tabs.values())):
        print(f"| {m} | " + " | ".join(fmt(t[m]) for t in tabs.values()) + " |")
    print("\n| counts (ref/judge) | " + " | ".join(cols) + " |")
    print("|---|" + "---|" * len(cols))
    for k, name in OCC:
        print(
            f"| {name} | "
            + " | ".join(f"{v[k][0]}/{v[k][1]}" for v in cols.values())
            + " |"
        )
    bnd = {r: boundary(r) for r in args.rounds}
    print()
    for r, b in bnd.items():
        print(f"boundary {r}: {b['totals']}")
        print("\n".join("  " + x for x in b["fails"]))
    groups = defaultdict(list)
    for (r, s), v in res.items():
        for d in v["diffs"]:
            groups[s, d["n"], d["metric"], d["side"], d["ids"], d["text"]].append(r)
    if args.diffs:
        print(f"\n{len(groups)} distinct disagreements")
        for (s, n, m, side, ids, text), rs in sorted(groups.items()):
            print(
                f"{s:5} {n:>2} {m:16} {side:10} {ids:15} [{','.join(x[-2:] for x in rs)}] {text[:260]}"
            )
    if args.json:
        Path(args.json).write_text(json.dumps({
            "rounds": args.rounds, "tables": tabs,
            "counts": {c: {k: v[k] for k, _ in OCC} for c, v in cols.items()},
            "boundary": bnd,
            "diffs": [dict(set=s, n=n, metric=m, side=side, ids=ids, text=text, rounds=rs)
                      for (s, n, m, side, ids, text), rs in sorted(groups.items())],
        }, indent=1))  # fmt: skip


if __name__ == "__main__":
    main()
