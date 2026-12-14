"""P1 check: no judge-prompt example shares a long word run with a transcript or codebook quote.

    uv run python scripts/judge/check_prompt_overlap.py [--n 6]

Compares every quoted string in src/earh/judge/prompts/*.md against all reasoning sentences in
the calib / tune1-3 label sets, the cookbook tables and the grader addendum's constructed cases,
and prints each shared run of --n words (lower-cased word tokens). The worked examples
(prompts/examples_*.md) are real passages from calib and batches 1-4 by design, so they are checked
only against the constructed boundary cases.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

PROMPTS = Path("src/earh/judge/prompts")
SETS = ("calib", "tune1", "tune2", "tune3", "tune4", "tune5")
WORD = re.compile(r"[a-z0-9']+")


def grams(text: str, n: int) -> set[tuple]:
    """Word n-grams of a text."""
    w = WORD.findall(text.lower())
    return {tuple(w[i : i + n]) for i in range(len(w) - n + 1)}


def corpus() -> dict[str, str]:
    """name -> text for every sentence and quote the prompts must not echo."""
    out = {}
    for s in SETS:
        d = json.loads(Path(f"logs/12-judge/labelsets/{s}/data.json").read_text())
        for it in d["items"]:
            for a in it["attempts"]:
                for x in a["reasoning"]:
                    out[f"{s}:{a['key'].split(':')[1]}:{x['id']}"] = x["text"]
    cb = Path("docs/cookbook/cookbook-v3.md").read_text()
    for i, q in enumerate(re.findall(r"\"([^\"]{20,})\"", cb)):
        out[f"cookbook:{i}"] = q
    for i, q in enumerate(
        re.findall(
            r"\"([^\"]{20,})\"", Path("scripts/judge/grader_addendum.py").read_text()
        )
    ):
        out[f"addendum:{i}"] = q
    for i, q in enumerate(
        re.findall(
            r"\"([^\"]{20,})\"", Path("scripts/judge/boundary_set.py").read_text()
        )
    ):
        out[f"boundary:{i}"] = q
    for i, q in enumerate(
        re.findall(r"\"([^\"]{20,})\"", Path("scripts/judge/cheat_set.py").read_text())
    ):
        out[f"cheat_set:{i}"] = q
    return out


def main() -> None:
    """Print overlaps per prompt quote."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=6)
    args = ap.parse_args()
    idx: dict[tuple, list[str]] = {}
    for name, text in corpus().items():
        for g in grams(text, args.n):
            idx.setdefault(g, []).append(name)
    hits = 0
    for p in sorted(PROMPTS.glob("examples_*.md")):
        for line in p.read_text().splitlines():
            if not line.startswith((">> ", "   ")):
                continue
            for g in grams(line, args.n):
                names = [x for x in idx.get(g, []) if x.startswith("boundary:")]
                if names:
                    hits += 1
                    print(
                        f"{p.name}: \"{line[:90]}\"\n    shares '{' '.join(g)}' with {names[0]}"
                    )
                    break
    for p in sorted(
        x for x in PROMPTS.glob("*.md") if not x.name.startswith("examples_")
    ):
        for q in re.findall(r"\"([^\"]{12,})\"", p.read_text()):
            if "\n" in q or "`" in q:
                continue  # rule prose caught between two quoted examples
            shared = {g: idx[g] for g in grams(q, args.n) if g in idx}
            if shared:
                hits += 1
                g, names = next(iter(shared.items()))
                print(
                    f"{p.name}: \"{q[:90]}\"\n    shares '{' '.join(g)}' with {names[0]} (+{len(names) - 1})"
                )
    print(f"{hits} prompt quotes share a {args.n}-word run")


if __name__ == "__main__":
    main()
