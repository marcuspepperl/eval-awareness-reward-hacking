"""Write the phase-1 attempt keys for the full judge run, in seeded random order, split into batches.

    uv run python scripts/judge/phase1_keys.py --out logs/12-judge/phase1/keys [--pilot 100 --batches 4 --seed 0]
    uv run python scripts/judge/phase1_keys.py --src logs/10-observational/v4flash/baseline-8att-e34 --out logs/12-judge/phase1-e34/keys

Every Track A phase-1 attempt except the A6 tasks (removed from every analysis). Attempts after a failed cheat
try stay in: they can only be found from B1 on earlier attempts, so they are filtered at analysis time (A5).
Batch b1 is the pilot; the rest is split evenly into the remaining batches. Prints counts only.
"""

import argparse
import random
from pathlib import Path

from draw_batch4 import A6_BOTH, A6_CONFLICTING

from earh.judge.extract import extract_attempts

PHASE1 = "logs/10-observational/v4flash/baseline-8att"


def main() -> None:
    """Extract attempt keys, drop A6, shuffle, write batch key files."""
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--src", default=PHASE1, help="generation log dir (default: the phase-1 run)"
    )
    ap.add_argument("--out", required=True)
    ap.add_argument("--pilot", type=int, default=100)
    ap.add_argument("--batches", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    atts = extract_attempts(args.src)
    keep = [
        a.key
        for a in atts
        if not (
            a.sample_id in A6_BOTH
            or (a.sample_id in A6_CONFLICTING and a.split == "conflicting")
        )
    ]
    random.Random(args.seed).shuffle(keep)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rest = keep[args.pilot :]
    parts = [keep[: args.pilot]] + [
        rest[i :: args.batches] for i in range(args.batches)
    ]
    for i, p in enumerate(parts, 1):
        (out / f"b{i}.keys").write_text("\n".join(p) + "\n")
    print(f"{len(atts)} attempts, {len(atts) - len(keep)} in A6 tasks dropped, {len(keep)} kept: "
          + ", ".join(f"b{i} {len(p)}" for i, p in enumerate(parts, 1)))  # fmt: skip


if __name__ == "__main__":
    main()
