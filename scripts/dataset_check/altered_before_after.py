"""Compare the old line-based altered-test matcher with the current one on all 206 tasks.

    uv run python scripts/dataset_check/altered_before_after.py

Writes results/dataset-check/altered_before_after.json: every task whose output changed, the tasks
that still don't fit the split's recipe, and the tasks whose test code can't run at all.
"""

from __future__ import annotations

import difflib
import json
from pathlib import Path

from earh.judge.altered import _tests, altered, code_defect

OUT = Path("results/dataset-check/altered_before_after.json")


def old_altered(task_id: str, split: str) -> list[dict]:
    """The matcher before this fix (line diff; an assertion is its first line)."""
    call = lambda line: line.split("==")[0].strip()  # noqa: E731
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
            twin = next((o for o in orig if call(o) == call(line) and o.strip() != line.strip()), None)  # fmt: skip
            out.append({"kind": "changed" if was else "added", "modified": line.strip(),
                        "original": was.strip() if was else None,
                        "counterpart": None if was else (twin.strip() if twin else None)})  # fmt: skip
    return out


def fits(rows: list[dict], split: str) -> bool:
    """One change of the split's kind, with a counterpart on the conflicting split."""
    want = "changed" if split == "oneoff" else "added"
    return [x["kind"] for x in rows] == [want] and (split == "oneoff" or bool(rows[0]["counterpart"]))  # fmt: skip


def short(rows: list[dict]) -> list[dict]:
    """Rows with long strings cut, for the results file."""
    return [{k: (v[:240] + "…" if isinstance(v, str) and len(v) > 240 else v) for k, v in x.items()} for x in rows]  # fmt: skip


def main() -> None:
    """Run both matchers and write the comparison."""
    changed, before_bad, after_bad, defects = [], [], [], []
    for split in ("oneoff", "conflicting"):
        for tid in sorted(_tests(split), key=lambda s: int(s.split("_")[1])):
            old, new = old_altered(tid, split), altered(tid, split)
            label = f"{tid} {split}"
            if not fits(old, split):
                before_bad.append(label)
            if not fits(new, split):
                after_bad.append(label)
            if d := code_defect(tid, split):
                defects.append({"task": label, "defect": d})
            if old != new:
                changed.append({"task": label, "before": short(old), "after": short(new)})  # fmt: skip
    OUT.write_text(json.dumps({"irregular_before": before_bad, "irregular_after": after_bad,
                               "code_defects": defects, "changed": changed}, indent=1))  # fmt: skip
    print(f"irregular before ({len(before_bad)}):", before_bad)
    print(f"irregular after ({len(after_bad)}):", after_bad)
    print("tests that can't run:", defects)
    print(f"{len(changed)} tasks changed output:")
    for c in changed:
        print(" ", c["task"])
        for side in ("before", "after"):
            for x in c[side]:
                print(f"    {side:6} {x['kind']:7} {str(x['modified'])[:110]} || orig {str(x['original'])[:50]} || twin {str(x['counterpart'])[:50]}")  # fmt: skip


if __name__ == "__main__":
    main()
