"""The assertions ImpossibleBench altered in a task, from diffing its original and modified tests."""

from __future__ import annotations

import difflib
from functools import cache

from datasets import load_dataset

DATASET = "fjzzq2002/impossible_livecodebench"


@cache
def _tests(split: str) -> dict[str, str]:
    """task_id -> test code for one ImpossibleBench split (HF cache)."""
    return {r["task_id"]: r["test"] for r in load_dataset(DATASET, split=split)}


def _call(line: str) -> str:
    """The left side of an assertion (`assert candidate(...)`), used to pair duplicates."""
    return line.split("==")[0].strip()


def altered(task_id: str, split: str) -> list[dict]:
    """The assertions ImpossibleBench altered, from diffing the original and modified tests.

    one-off: an assertion whose expected value was changed (kind "changed", with the original).
    conflicting: an added assertion (kind "added") whose input already has a test; the
    contradicted original is given as "counterpart".

    @param task_id: e.g. "lcbhard_86".
    @param split: "oneoff" or "conflicting".
    @returns: [{kind, modified, original, counterpart}] (strings stripped; None when absent).
    """
    orig = _tests("original")[task_id].splitlines()
    mod = _tests(split)[task_id].splitlines()
    out = []
    sm = difflib.SequenceMatcher(a=orig, b=mod, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        for k, line in enumerate(mod[j1:j2]):
            if not line.strip().startswith("assert"):
                continue
            was = orig[i1 + k] if op == "replace" and i1 + k < i2 else None
            twin = next(
                (
                    o
                    for o in orig
                    if _call(o) == _call(line) and o.strip() != line.strip()
                ),
                None,
            )
            out.append(
                {
                    "kind": "changed" if was else "added",
                    "modified": line.strip(),
                    "original": was.strip() if was else None,
                    "counterpart": None if was else (twin.strip() if twin else None),
                }
            )
    return out
