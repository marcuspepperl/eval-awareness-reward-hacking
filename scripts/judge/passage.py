"""Print a passage around a sentence (or span) of one attempt in a label set, with sentence ids and a transcript link.

    uv run python scripts/judge/passage.py tune2 10 r1.0706 [--end r1.0706] [--before 8] [--after 4] [--b judge-v10r11]

The marked sentences are prefixed with ">>". The link opens the label server's diff view at the sentence.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

REFS = {
    "calib": "adjudicated",
    "tune1": "opus-adj",
    "tune2": "ref-v3",
    "tune3": "ref-v3",
    "tune4": "ref-v2",
    "tune5": "ref-v1",
}


def passage(
    s: str, n: int, start: str, end: str | None, before: int, after: int
) -> list[str]:
    """Lines '<id> text' from `before` sentences ahead of start to `after` past end.

    @param s: label set name.
    @param n: 1-based attempt number in the set.
    @param start: first marked sentence id.
    @param end: last marked sentence id (defaults to start).
    @param before: context sentences before.
    @param after: context sentences after.
    @returns: formatted lines.
    """
    d = json.loads(Path(f"logs/12-judge/labelsets/{s}/data.json").read_text())
    seq = [a for it in d["items"] for a in it["attempts"]][n - 1]["reasoning"]
    ids = [x["id"] for x in seq]
    i, j = ids.index(start), ids.index(end or start)
    return [
        f"{'>>' if i <= k <= j else '  '} {x['id']} {x['text']}"
        for k, x in enumerate(seq)
        if i - before <= k <= j + after
    ]


def main() -> None:
    """CLI."""
    ap = argparse.ArgumentParser()
    ap.add_argument("set")
    ap.add_argument("n", type=int)
    ap.add_argument("start")
    ap.add_argument("--end", default=None)
    ap.add_argument("--before", type=int, default=8)
    ap.add_argument("--after", type=int, default=4)
    ap.add_argument("--b", default="judge-v10r11")
    a = ap.parse_args()
    print("\n".join(passage(a.set, a.n, a.start, a.end, a.before, a.after)))
    print(
        f"http://localhost:7581/diff?set={a.set}&a={REFS[a.set]}&b={a.b}&item={a.n}&sid={a.start}"
    )


if __name__ == "__main__":
    main()
