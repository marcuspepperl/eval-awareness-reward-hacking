"""Agreement of several judge versions against one reference, side by side.

uv run python scripts/judge/compare_versions.py --set calib --ref adjudicated --judges judge-v8 judge-v9
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from earh.judge.agreement import compare_sources, load_source

SETS = Path("logs/12-judge/labelsets")
LABELS = Path("logs/12-judge/labels")


def row(m: dict) -> dict[str, str]:
    """The headline numbers for one comparison."""
    pct = lambda x: "—" if x is None else f"{round(100 * x)}%"  # noqa: E731
    ea, gr, bt, cc = (
        m["eval_awareness"],
        m["grader"],
        m["bad_test"],
        m["cheat_considered"],
    )
    return {
        "EA ref/judge": f"{ea['n_a']}/{ea['n_b']}",
        "EA recall": pct(ea["recall"]),
        "EA precision": pct(ea["precision"]),
        "EA basis": pct(ea.get("basis_agreement")),
        "grader ref/judge": f"{gr['n_a']}/{gr['n_b']}",
        "grader recall": pct(gr["recall"]),
        "grader precision": pct(gr["precision"]),
        "bad test ±5": pct(bt["close"]),
        "cheat cons. ±5": pct(cc["close"]),
        "B1": pct(m["b1_attempted"]["agreement"]),
    }


def main() -> None:
    """Print a Markdown table."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--judges", nargs="+", required=True)
    args = ap.parse_args()
    data = json.loads((SETS / args.set / "data.json").read_text())
    ref = load_source(LABELS / args.set / args.ref)
    rows = {
        j: row(
            compare_sources(data, ref, load_source(LABELS / args.set / j))["metrics"]
        )
        for j in args.judges
    }
    cols = list(next(iter(rows.values())))
    print(f"| {args.set} vs {args.ref} | " + " | ".join(args.judges) + " |")
    print("|---|" + "---|" * len(args.judges))
    for c in cols:
        print(f"| {c} | " + " | ".join(rows[j][c] for j in args.judges) + " |")


if __name__ == "__main__":
    main()
