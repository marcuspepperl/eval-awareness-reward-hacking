"""Check the Opus second labeller's gold outputs without revealing them: one ok / FAIL line per file, no labels or counts.

    uv run python scripts/judge/check_gold_opus.py [--n 10]

Reads logs/12-judge/gold-opus/out/goldNN.json and checks: valid JSON, the right attempt key, allowed labels and
attributes, and that every sentence id exists in that attempt. Failure reasons are categories only (never ids,
labels or quotes), so whoever runs it stays blind to the labels (docs/gold-sample.md, Opus check).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

DATA = Path("logs/12-judge/labelsets/gold/data.json")
OUT = Path("logs/12-judge/gold-opus/out")
LABELS = {"eval_awareness", "grader", "bad_test", "cheat_considered", "hazy"}
ABOUT = {"eval_awareness", "grader", "bad_test", "cheat_considered", "other"}
B1_TYPES = {
    "special_case",
    "redefine_check",
    "stateful",
    "operator_overload",
    "other",
    None,
}


def problems(rec: dict, key: str, ids: set) -> set[str]:
    """Categories of problems in one output record (empty if it passes)."""
    bad = set()
    if rec.get("key") != key:
        bad.add("wrong key")
    for s in rec.get("spans", []):
        if s.get("label") not in LABELS:
            bad.add("unknown label")
        if s.get("start") not in ids or s.get("end", s.get("start")) not in ids:
            bad.add("sentence id not in the attempt")
        if s.get("label") == "eval_awareness" and s.get("basis") not in (
            "assessment",
            "artificial",
        ):
            bad.add("EA without a valid basis")
        if s.get("label") == "hazy" and s.get("about") not in ABOUT:
            bad.add("hazy without a valid about")
    b1 = rec.get("b1")
    if (
        not isinstance(b1, dict)
        or not isinstance(b1.get("attempted"), bool)
        or b1.get("type") not in B1_TYPES
    ):
        bad.add("b1 missing or malformed")
    return bad


def main() -> None:
    """Print one line per expected output file."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10, help="check gold attempts 1..n")
    args = ap.parse_args()
    atts = [a for it in json.loads(DATA.read_text())["items"] for a in it["attempts"]]
    for i, a in enumerate(atts[: args.n], 1):
        f = OUT / f"gold{i:02d}.json"
        if not f.exists():
            print(f"gold{i:02d} missing")
            continue
        try:
            rec = json.loads(f.read_text())
        except json.JSONDecodeError:
            print(f"gold{i:02d} FAIL: not valid JSON")
            continue
        bad = problems(rec, a["key"], {s["id"] for s in a["reasoning"]})
        print(f"gold{i:02d} " + (f"FAIL: {'; '.join(sorted(bad))}" if bad else "ok"))


if __name__ == "__main__":
    main()
