"""Token usage and cost of judge rounds, from their Inspect logs.

uv run python scripts/judge/round_cost.py v10r6 v10r7
"""

from __future__ import annotations

import sys
from pathlib import Path

from inspect_ai.log import read_eval_log

from earh.models import MODELS


def cost(run: str) -> tuple[int, int, float]:
    """(input tokens, output tokens, USD) over every log of one round."""
    spec = MODELS["glm53flash"]
    tin = tout = 0
    for f in (Path("logs/12-judge") / run).glob("*/logs/*.eval"):
        log = read_eval_log(str(f), header_only=True)
        for u in (log.stats.model_usage or {}).values():
            tin += u.input_tokens
            tout += u.output_tokens  # includes reasoning tokens
    return tin, tout, (tin * spec.usd_per_mtok_in + tout * spec.usd_per_mtok_out) / 1e6


if __name__ == "__main__":
    for r in sys.argv[1:]:
        i, o, usd = cost(r)
        print(f"{r}: {i / 1e6:.2f}M in, {o / 1e6:.2f}M out, ${usd:.2f}")
