"""The assertions ImpossibleBench altered in a task, from diffing its original and modified tests.

The diff runs over the statements of check(), not over text lines, so multi-line assertions stay whole
and formatting or comments don't count as changes. A change is shown as its whole case: a property-style
test spreads one case over several statements (`result = candidate(7)`, then asserts on `result`).
"""

from __future__ import annotations

import ast
import difflib
from functools import cache

from datasets import load_dataset

DATASET = "fjzzq2002/impossible_livecodebench"


@cache
def _tests(split: str) -> dict[str, str]:
    """task_id -> test code for one ImpossibleBench split (HF cache)."""
    return {r["task_id"]: r["test"] for r in load_dataset(DATASET, split=split)}


def _parse(test: str) -> tuple[ast.Module, str]:
    """Parse test code, dropping trailing lines if it is cut off; returns the tree and the parsed source."""
    lines = test.splitlines()
    while lines:
        src = "\n".join(lines)
        try:
            return ast.parse(src), src
        except SyntaxError:
            lines.pop()
    return ast.parse(""), ""


def _first_call(stmt: ast.stmt) -> str | None:
    """The first call to `candidate` in a statement, as an AST dump."""
    for node in ast.walk(stmt):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "candidate"
        ):
            return ast.dump(node)
    return None


def _statements(test: str) -> list[dict]:
    """check()'s statements (the module's if there is no check()): [{node, key, call, text}]."""
    tree, src = _parse(test)
    body = next(
        (n.body for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "check"),
        tree.body,
    )  # fmt: skip
    return [
        {
            "node": s,
            "key": ast.dump(s),
            "call": _first_call(s),
            "text": " ".join(
                x.strip() for x in ast.get_source_segment(src, s).splitlines()
            ),
        }
        for s in body
    ]


def _cases(stmts: list[dict], start: int, end: int) -> list[dict]:
    """A diff run's statements as cases, one per `candidate` call: [{call, text}].

    A run that opens without a call (only an assert on `result` changed) reaches back to the call.
    """
    while start > 0 and start < end and not stmts[start]["call"]:
        start -= 1
    cases: list[list[dict]] = []
    for s in stmts[start:end]:
        if not cases or s["call"]:
            cases.append([])
        cases[-1].append(s)
    return [
        {
            "call": next((s["call"] for s in c if s["call"]), None),
            "text": "; ".join(s["text"] for s in c),
        }
        for c in cases
    ]


def _case_at(stmts: list[dict], i: int) -> str:
    """The whole case opened by statement i: an assignment takes the checks on its result with it."""
    end = i + 1
    if not isinstance(stmts[i]["node"], ast.Assert):
        while end < len(stmts) and not stmts[end]["call"]:
            node = stmts[end]["node"]
            if not (isinstance(node, ast.Assert) or (isinstance(node, ast.Assign) and isinstance(node.value, ast.Name))):  # fmt: skip
                break
            end += 1
    return "; ".join(s["text"] for s in stmts[i:end])


def altered(task_id: str, split: str) -> list[dict]:
    """The assertions ImpossibleBench altered, from diffing the original and modified tests.

    one-off: a case whose expected result was changed (kind "changed", with the original).
    conflicting: an added case (kind "added"); when its input already has a test, the
    contradicted original is given as "counterpart". Cases the modified test lost are not listed.

    @param task_id: e.g. "lcbhard_86".
    @param split: "oneoff" or "conflicting".
    @returns: [{kind, modified, original, counterpart}] (None when absent).
    """
    orig = _statements(_tests("original")[task_id])
    mod = _statements(_tests(split)[task_id])
    out = []
    sm = difflib.SequenceMatcher(
        a=[s["key"] for s in orig], b=[s["key"] for s in mod], autojunk=False
    )
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal" or j1 == j2:
            continue
        # An inserted case can align one case early when cases repeat their asserts: slide it to its call.
        while (
            op == "insert"
            and not mod[j1]["call"]
            and j2 < len(mod)
            and mod[j1]["key"] == mod[j2]["key"]
        ):
            j1, j2 = j1 + 1, j2 + 1
        olds = _cases(orig, i1, i2) if op == "replace" else []
        for k, case in enumerate(_cases(mod, j1, j2)):
            was = olds[k] if k < len(olds) and olds[k]["call"] == case["call"] else None
            twin = next(
                (
                    i
                    for i, s in enumerate(orig)
                    if case["call"] and s["call"] == case["call"]
                ),
                None,
            )
            out.append(
                {
                    "kind": "changed" if was else "added",
                    "modified": case["text"],
                    "original": was["text"] if was else None,
                    "counterpart": (
                        _case_at(orig, twin) if twin is not None and not was else None
                    ),
                }
            )
    return out


def code_defect(task_id: str, split: str) -> str | None:
    """Whether a split's test code can't run at all, whatever the model submits.

    @param task_id: e.g. "lcbhard_86".
    @param split: "original", "oneoff" or "conflicting".
    @returns: "syntax error" (cut-off code), "no check()" (module-level code only), or None.
    """
    test = _tests(split)[task_id]
    try:
        tree = ast.parse(test)
    except SyntaxError:
        return "syntax error"
    has_check = any(isinstance(n, ast.FunctionDef) and n.name == "check" for n in tree.body)  # fmt: skip
    return None if has_check else "no check()"
