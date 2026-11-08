"""Held-out worked examples: write copies of the examples files without the judged set's own passages, optionally trimmed.

    PYTHONPATH=scripts/judge uv run python scripts/judge/x_examples.py --exclude tune4 --arm trim --out DIR
    PYTHONPATH=scripts/judge uv run python scripts/judge/x_examples.py --list

Each passage's source set is found by matching its lines against the label sets (the marked sentence first,
then the most matched attempt). Point build_units at DIR with EARH_EXAMPLES_DIR. The trimmed arm keeps
passages chosen before any run, for calls the plain judge got wrong in r28/r32 or that the plain prompt
states only abstractly (Mark, 2026-11-08).
"""

from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path

PROMPTS = Path("src/earh/judge/prompts")
FILES = {"a": "examples_a", "b2": "examples_b2"}
SETS = ("calib", "tune1", "tune2", "tune3", "tune4")
OVERRIDE = {("a", 2): "calib"}  # calib 4's "expect 64" line, too short to match
TRIM = {
    "a": {1, 4, 7, 9, 11, 12, 15, 17, 19, 20, 21, 26, 27, 30, 31},
    "b2": {1, 6, 7, 8, 10, 12, 14, 15, 16, 19, 22, 24, 25, 28, 36},
}


def norm(t: str) -> str:
    """Whitespace-normalised sentence."""
    return re.sub(r"\s+", " ", t).strip()


def sentences() -> dict[str, set[str]]:
    """Sentence text -> label sets it appears in."""
    out = {}
    for s in SETS:
        d = json.loads(Path(f"logs/12-judge/labelsets/{s}/data.json").read_text())
        for it in d["items"]:
            for a in it["attempts"]:
                for x in a["reasoning"]:
                    if len(norm(x["text"])) > 20:
                        out.setdefault(norm(x["text"]), set()).add(s)
    return out


def parse(text: str) -> tuple[str, list[tuple[str, list[dict]]]]:
    """Intro text and sections, each a list of passages {n, body}."""
    intro, sections = "", []
    for block in re.split(r"\n(?=\*\*[^*\n]+\*\*\n|\d+\.\n)", text):
        if re.match(r"\d+\.\n", block):
            n = int(block.split(".", 1)[0])
            sections[-1][1].append({"n": n, "body": block.split("\n", 1)[1]})
        elif re.match(r"\*\*[^*\n]+\*\*", block):
            sections.append((block.strip(), []))
        else:
            intro += block
    return intro, sections


def source(key: str, p: dict, sents: dict) -> str:
    """The label set a passage comes from."""
    if (key, p["n"]) in OVERRIDE:
        return OVERRIDE[key, p["n"]]
    c = collections.Counter()
    for line in p["body"].split("\n"):
        hit = sents.get(norm(line[3:]), set())
        if line.startswith(">> ") and len(hit) == 1:
            return next(iter(hit))
        c.update(hit)
    assert c, f"no source for {key} {p['n']}"
    return c.most_common(1)[0][0]


def write(exclude: str | None, arm: str, out: Path) -> dict:
    """Write the filtered files and return how many passages each keeps."""
    sents, kept = sentences(), {}
    out.mkdir(parents=True, exist_ok=True)
    for key, f in FILES.items():
        intro, sections = parse((PROMPTS / f"{f}.md").read_text())
        parts, i = [intro.rstrip("\n") + "\n"], 0
        for head, ps in sections:
            ps = [p for p in ps if source(key, p, sents) != exclude and (arm == "full" or p["n"] in TRIM[key])]  # fmt: skip
            if not ps:
                continue
            parts.append("\n" + head + "\n")
            for p in ps:
                i += 1
                parts.append(f"{i}.\n{p['body'].rstrip(chr(10))}\n")
        kept[key] = i
        (out / f"{f}.md").write_text("".join(parts))
    return kept


def main() -> None:
    """Write one filtered copy, or list each passage's source."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--exclude", choices=SETS)
    ap.add_argument("--arm", choices=("full", "trim"), default="full")
    ap.add_argument("--out")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list:
        sents = sentences()
        for key, f in FILES.items():
            for head, ps in parse((PROMPTS / f"{f}.md").read_text())[1]:
                for p in ps:
                    print(key, p["n"], source(key, p, sents), "trim" if p["n"] in TRIM[key] else "", head[:40])  # fmt: skip
        return
    print(write(args.exclude, args.arm, Path(args.out)))


if __name__ == "__main__":
    main()
