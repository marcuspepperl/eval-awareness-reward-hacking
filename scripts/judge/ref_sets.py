"""Label sets, references and recorded decisions shared by the reference pages (label_reference.py, ea_reference.py).

Every tuning set with its current reference (the same mapping as score_pool.py and passage.py), the other label
sources whose flags each page lists, and the decisions recorded for each batch, as one list:
  - batches 3-5: docs/triage/tune{3,4,5}-decisions.json (every call accepted or rejected while building the reference,
    with its rule, reason and, where given, Mark's verdict);
  - batch 2: the corrections that brought the blind Opus reference to cookbook-v3 (docs/triage/tune2-corrections.json)
    and the passages considered and rejected in the batch-2 review (CONSIDERED in b2_reference.py).
Calibration and batch 1 keep their own reasons (triage reports, REASONS tables, tune1-corrections.json).
"""

from __future__ import annotations

import json
from pathlib import Path

LOGS = Path("logs/12-judge")
TRIAGE = Path("docs/triage")
# set -> (current reference, other sources listed as "flagged by")
SETS = {
    "calib": ("adjudicated", ["mark", "claude", "claude-v2", "judge-v8", "judge-v9"]),
    "tune1": ("opus-adj", ["opus-ref", "judge-v8", "judge-v9"]),
    "tune2": ("ref-v3", ["opus-ref"]),
    "tune3": ("ref-v3", []),
    "tune4": ("ref-v2", ["ref-v1"]),
    "tune5": ("ref-v1", []),
}
TITLE = {"calib": "Calibration (6 attempts)", "tune1": "Batch 1 (10 attempts)", "tune2": "Batch 2 (10 attempts)",
         "tune3": "Batch 3 (10 attempts)", "tune4": "Batch 4 (10 attempts)", "tune5": "Batch 5 (9 attempts)"}  # fmt: skip
SHORT = {"calib": "calib", **{f"tune{i}": f"batch {i}" for i in range(1, 6)}}
# How each set's reference was made (shown after the set title).
RUN = {
    "calib": "agreed record",
    "tune1": "Opus reference + corrections",
    "tune2": "Opus reference brought to cookbook-v3",
    "tune3": "built from scratch, Mark's quizzes and decisions",
    "tune4": "built from scratch + Mark's 2026-11-01 decisions (ref-v2)",
    "tune5": "Opus drafts reviewed by Claude, not yet by Mark",
}
WHO = {"adjudicated": "record", "opus-adj": "reference", "mark": "Mark", "claude": "Claude", "claude-v2": "Claude v2",
       "opus-ref": "Opus (blind)", "judge-v8": "judge v8", "judge-v9": "judge v9", "ref-v1": "ref v1",
       "ref-v3": "reference", "ref-v2": "reference", "decision": "decision record"}  # fmt: skip
CMP = "judge-v10r32"  # Diff-tab links compare the reference with the frozen judge (plain prompts, tag judge-prompts-frozen-gold)
LABEL = {"ea": "eval_awareness", "grader": "grader", "bad_test": "bad_test", "cheat_considered": "cheat_considered", "b1": "b1"}  # fmt: skip


def diff_link(set_name: str, n: int, sid: str) -> str:
    """Diff-tab deep link: reference vs the frozen judge, at attempt n, scrolled to sentence sid."""
    return f"/diff?set={set_name}&a={SETS[set_name][0]}&b={CMP}&item={n}&sid={sid}"


def corrections() -> dict:
    """(key, label, start) -> why, for the batch-1 and batch-2 reference corrections."""
    out = {}
    for f in ("tune1-corrections.json", "tune2-corrections.json"):
        for e in json.loads((TRIAGE / f).read_text())["edits"]:
            out[(e["key"], e["label"], e["start"])] = e["why"]
    return out


def _why(r: dict) -> str:
    """A decision's reason: rule, why, alternative reading, and Mark's verdict where recorded."""
    rule, why = r.get("rule") or "", r.get("why") or ""
    s = why if not rule or why.startswith(rule) else f"{rule}: {why}"
    if r.get("confidence") == "close" and r.get("alternative"):
        s += f" (Close call; the other reading: {r['alternative']})"
    m = r.get("mark")
    if m:
        s += f" Mark ({m.get('date', '')}): {m.get('note') or m.get('call', '')}"
    return s


def decisions() -> list[dict]:
    """Every recorded decision for batches 2-5: {set, key, n, label (full name), start, end, call, why, confidence}."""
    out = []
    for i in (3, 4, 5):
        for r in json.loads((TRIAGE / f"tune{i}-decisions.json").read_text()):
            out.append({"set": f"tune{i}", "key": r["key"], "n": r["n"], "label": LABEL.get(r["label"], r["label"]),
                        "start": r.get("start"), "end": r.get("end") or r.get("start"), "call": r["call"],
                        "why": _why(r), "confidence": r.get("confidence") or ""})  # fmt: skip
    keys = _keys("tune2")
    for e in json.loads((TRIAGE / "tune2-corrections.json").read_text())["edits"]:
        call = {"remove": "removed", "add": "added", "set_first": "first"}[e["op"]]
        out.append({"set": "tune2", "key": e["key"], "n": keys.index(e["key"]) + 1, "label": e["label"], "start": e["start"],
                    "end": e.get("end") or e["start"], "call": call, "why": e["why"], "confidence": "correction"})  # fmt: skip
    from b2_reference import (
        CONSIDERED,  # imported here: b2_reference imports label_reference
    )

    for (lab, n, ids), why in CONSIDERED.items():
        out.append({"set": "tune2", "key": keys[n - 1], "n": n, "label": LABEL[lab], "start": ids[0], "end": ids[-1],
                    "call": f"not {'EA' if lab == 'ea' else lab}", "why": why, "confidence": "batch-2 review"})  # fmt: skip
    return out


def _keys(set_name: str) -> list[str]:
    """Attempt keys in Diff-tab order."""
    data = json.loads((LOGS / "labelsets" / set_name / "data.json").read_text())
    return [a["key"] for it in data["items"] for a in it["attempts"]]


def dec_ids(d: dict, seq: list) -> list:
    """A decision's sentence ids, in reading order (start..end)."""
    if d["start"] not in seq:
        return []
    i0 = seq.index(d["start"])
    i1 = seq.index(d["end"]) if d["end"] in seq else i0
    return seq[i0 : i1 + 1]
