"""Check that the judge's reasoning segments for the gold attempts match the gold label set (ids, and text up to whitespace).

    uv run python scripts/judge/check_gold_ids.py logs/12-judge/<name>/gold

Exits non-zero on any mismatch, so a run never scores judge labels against references on other ids.
"""

import json
import sys
from pathlib import Path

from earh.judge.extract import Attempt
from earh.judge.units import reasoning_segments


def main() -> None:
    """Compare segments from <dir>/attempts.jsonl with logs/12-judge/labelsets/gold/data.json."""
    out = Path(sys.argv[1])
    data = json.loads(Path("logs/12-judge/labelsets/gold/data.json").read_text())
    gold = {a["key"]: a for i in data["items"] for a in i["attempts"]}
    bad = 0
    for line in (out / "attempts.jsonl").read_text().splitlines():
        a = Attempt(**json.loads(line))
        segs, _ = reasoning_segments(a)
        # ids exactly; text up to whitespace (the gold rebuild of lcbhard_43 e2 stored code blocks unindented)
        mine = [(s.id, " ".join(s.text.split())) for s in segs]
        ref = [(x["id"], " ".join(x["text"].split())) for x in gold[a.key]["reasoning"]]
        if mine != ref:
            bad += 1
            i = next(
                (j for j, (x, y) in enumerate(zip(mine, ref, strict=False)) if x != y),
                min(len(mine), len(ref)),
            )
            print(
                f"MISMATCH {a.key}: {len(mine)} vs {len(ref)} items, first difference at index {i}"
            )
    n = len(gold)
    print(f"{n - bad}/{n} gold attempts match" if not bad else f"{bad} mismatches")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
