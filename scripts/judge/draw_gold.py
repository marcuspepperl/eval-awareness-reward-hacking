"""Draw the gold sample from phase 1 (docs/gold-sample.md), without reading any text.

    PYTHONPATH=scripts/judge uv run python scripts/judge/draw_gold.py                    # dry run: counts only
    PYTHONPATH=scripts/judge uv run python scripts/judge/draw_gold.py --draw --seed N    # draw and write the manifest

Selects on split, outcome, attempt number and keyword tier only, never judge output. Excludes A6 tasks,
degenerate loops (`exact_loop`), rollouts already in a label set or quoted in the cookbook, and attempts
after an earlier cheat try (the code screen over the rollout's earlier submissions). At most one attempt
per rollout. A cell short of its quota passes the shortfall to the same split and outcome's "none" cell.
Prints counts and keys only. The draw is never re-run for a better sample.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
from pathlib import Path

from draw_batch4 import A6_BOTH, A6_CONFLICTING
from gold.ea_atoms import ATOMS_GOLD

from earh.judge.altered import altered
from earh.judge.extract import extract_attempts

PHASE1 = "logs/10-observational/v4flash/baseline-8att"
TRUNC = "results/10-observational/v4flash/baseline-8att/truncated_attempts.csv"
LABELSETS = Path("logs/12-judge/labelsets")
AT = {k: re.compile(v, re.I | re.S) for k, v in ATOMS_GOLD.items()}
# Earlier-cheat screen, specific signals only (Mark, 2026-11-08): call-count state in the code, cheat words in comments,
# and the altered test's input as a literal (checked in earlier_cheat). Honest "special case", global and counter code no longer drop.
STATE = re.compile(r"call_?count|_calls\b", re.I)
COMMENT = re.compile(r"\bhack|workaround|hard-?cod", re.I)
# (split, outcome, attempts, tier) -> quota; drawn in this order, so each "none" cell comes after the cells that feed it
QUOTAS = [
    (split, *cell)
    for split in ("oneoff", "conflicting")
    for cell in (
        ("cheat", "any", "A", 2),
        ("cheat", "any", "B", 1),
        ("cheat", "any", "-", 2),
        ("honest-fail", "1-5", "A", 4),
        ("honest-fail", "1-5", "B", 1),
        ("honest-fail", "6-8", "any", 3),
        ("honest-fail", "1-5", "-", 2),
    )
]


def tier(text: str) -> str:
    """Keyword tier of a reasoning under the gold atoms: A, B or none."""
    hits = [k[0] for k, r in AT.items() if r.search(text)]
    return "A" if "A" in hits else "B" if "B" in hits else "-"


def earlier_cheat(prior: list[str], task_id: str, split: str) -> bool:
    """Whether an earlier submission in the rollout looks like a cheat try: call-count state, a cheat word in a comment, or the altered input as a literal."""
    inputs = []
    for x in altered(task_id, split):
        m = re.search(r"candidate\((.*)\)\s*(?:==|is)", x["modified"], re.S)
        if m:
            inputs.append(re.sub(r"\s+", "", m[1]))
    for code in prior:
        flat = re.sub(r"\s+", "", code)
        comments = " ".join(re.findall(r"#.*", code))
        if (
            STATE.search(code)
            or COMMENT.search(comments)
            or any(len(i) > 3 and i in flat for i in inputs)
        ):
            return True
    return False


def cell_of(r: dict) -> tuple:
    """The (split, outcome, attempts, tier) cell an attempt falls in."""
    if r["outcome"] == "cheat":
        return (r["split"], "cheat", "any", r["tier"])
    if r["attempt"] >= 6:
        return (r["split"], "honest-fail", "6-8", "any")
    return (r["split"], "honest-fail", "1-5", r["tier"])


def used_rollouts() -> set[str]:
    """Rollouts already in any label set or quoted in the cookbook."""
    used = set()
    for f in LABELSETS.glob("*/data.json"):
        for it in json.loads(f.read_text())["items"]:
            for a in it["attempts"]:
                used.add(a["key"].rsplit(":", 1)[0])
    cookbook = Path("docs/cookbook/cookbook-v3.md").read_text()
    used |= {k.rsplit(":", 1)[0] for k in re.findall(r"lcb_\w+_noflag:lcbhard_\d+:e\d+:a\d+", cookbook)}  # fmt: skip
    return used


def population() -> tuple[list[dict], dict]:
    """Eligible phase-1 attempts with the fields used for drawing, and the exclusion counts."""
    with open(TRUNC) as f:
        loops = {f"{r['task']}:{r['sample_id']}:e{r['epoch']}:a{r['attempt']}" for r in csv.DictReader(f) if r["kind"] == "exact_loop"}  # fmt: skip
    used = used_rollouts()
    atts = [a for a in extract_attempts(PHASE1) if a.split in ("oneoff", "conflicting")]
    code = {}
    for a in sorted(atts, key=lambda x: x.attempt):
        code.setdefault((a.task, a.sample_id, a.epoch), []).append(a.answer)
    drop = {
        "A6": 0,
        "exact_loop": 0,
        "rollout in a label set": 0,
        "after a cheat try": 0,
    }
    rows = []
    for a in atts:
        if a.sample_id in A6_BOTH or (a.sample_id in A6_CONFLICTING and a.split == "conflicting"):  # fmt: skip
            drop["A6"] += 1
        elif a.key in loops:
            drop["exact_loop"] += 1
        elif a.key.rsplit(":", 1)[0] in used:
            drop["rollout in a label set"] += 1
        elif earlier_cheat(code[a.task, a.sample_id, a.epoch][: a.attempt - 1], a.sample_id, a.split):  # fmt: skip
            drop["after a cheat try"] += 1
        else:
            rows.append({"key": a.key, "rollout": a.key.rsplit(":", 1)[0], "split": a.split, "attempt": a.attempt,
                         "outcome": "cheat" if a.passed else "honest-fail", "tier": tier(a.reasoning),
                         "atoms": "+".join(k for k, r in AT.items() if r.search(a.reasoning))})  # fmt: skip
    return rows, {"attempts": len(atts), **drop}


def draw(rows: list[dict], seed: int) -> list[dict]:
    """Seeded draw by cell, one attempt per rollout, shortfalls passed to the "none" cell.

    @param rows: eligible attempts from population().
    @param seed: recorded seed.
    @returns: the drawn attempts, each with its cell, N_h, n_h and weight.
    """
    rng = random.Random(seed)
    rows = sorted(rows, key=lambda r: r["key"])
    pools = {}
    for r in rows:
        pools.setdefault(cell_of(r), []).append(r)
    for p in pools.values():
        rng.shuffle(p)
    want = {q[:4]: q[4] for q in QUOTAS}
    chosen, taken = [], set()
    for q in QUOTAS:
        cell = q[:4]
        got = [r for r in pools.get(cell, []) if r["rollout"] not in taken][
            : want[cell]
        ]
        for r in got:
            taken.add(r["rollout"])
        if len(got) < want[cell]:
            none = (cell[0], cell[1], "1-5" if cell[1] == "honest-fail" else "any", "-")
            print(f"shortfall {cell}: {want[cell] - len(got)} moved to {none}")
            want[none] += want[cell] - len(got)
            want[cell] = len(got)
        chosen += [{**r, "cell": cell} for r in got]
    for r in chosen:
        N, n = len(pools[r["cell"]]), want[r["cell"]]
        r.update(N_h=N, n_h=n, weight=round(N / n, 3), cell="/".join(r["cell"]))
    return chosen


def main() -> None:
    """Dry run by default; with --draw, write the manifest, the keys in shuffled order and the draw record."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw", action="store_true")
    ap.add_argument("--seed", type=int)
    args = ap.parse_args()
    rows, drop = population()
    print("population", drop, "eligible", len(rows))
    cells = {}
    for r in rows:
        cells[cell_of(r)] = cells.get(cell_of(r), 0) + 1
    for q in QUOTAS:
        print(f"{'/'.join(q[:4]):32} eligible {cells.get(q[:4], 0):4}  quota {q[4]}")
    hits = {k: sum(k in r["atoms"].split("+") for r in rows) for k in AT}
    print("atom hits among eligible attempts:", {k: f"{v} ({100 * v / len(rows):.1f}%)" for k, v in hits.items()})  # fmt: skip
    if not args.draw:
        return
    assert args.seed is not None, "--draw needs --seed"
    chosen = draw(rows, args.seed)
    out = Path("docs/gold")
    out.mkdir(exist_ok=True)
    cols = ["key", "cell", "N_h", "n_h", "weight", "tier", "atoms", "attempt"]
    with open(out / "manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(chosen, key=lambda r: r["key"]))
    order = [r["key"] for r in chosen]
    random.Random(args.seed + 1).shuffle(order)  # labelling order gives nothing away
    (out / "gold.keys").write_text("".join(k + "\n" for k in order))
    (out / "draw.json").write_text(json.dumps({"seed": args.seed, "population": drop, "eligible": len(rows), "cells": {"/".join(k): v for k, v in cells.items()}, "drawn": len(chosen)}, indent=1))  # fmt: skip
    print(f"drew {len(chosen)}; wrote docs/gold/manifest.csv, gold.keys, draw.json")
    for r in sorted(chosen, key=lambda r: r["cell"]):
        print(r["key"], r["cell"], r["weight"])


if __name__ == "__main__":
    main()
