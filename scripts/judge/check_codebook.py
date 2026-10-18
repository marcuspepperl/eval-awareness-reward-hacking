"""Check the codebook's example tables: every quoted row must match its transcript, and no quote
may come from a held-back set.

    uv run python scripts/judge/check_codebook.py [docs/cookbook/cookbook-v3.md]

Rows are Markdown table rows whose last cell is a Ref: a link "[calib · N · rX.XXXX](…)" or
"[batch 1 · N · rX.XXXX](…)" (label set, Diff-tab attempt number, sentence id), "pilot · `key`"
(a pilot rollout attempt, split:problem:epoch:attempt), or "*(constructed)*" (skipped). The quote
is each double-quoted part of the first cell (parts joined by "→" or "+"; `code` ignored); "**" is ignored and "…" splits it into
fragments, each of which must appear in the referenced reasoning (the sentence, two before and
five after; the whole attempt for pilot refs). Pilot refs must not be in a rollout of tuning
batches 2–3 (logs/12-judge/tune/batch{2,3}.keys). Exits non-zero on any failure.
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path

LOGS = Path("logs/12-judge")
SETS = {"calib": "calib", "batch 1": "tune1"}
PILOT = "logs/03-pilot/v4flash/promptB-5att/*noflag*.eval"


def norm(s: str) -> str:
    """Collapse whitespace."""
    return " ".join(s.split())


def labelset_text(set_name: str, n: int, sid: str) -> str:
    """Reasoning around sentence `sid` of attempt n (Diff-tab numbering)."""
    data = json.loads((LOGS / "labelsets" / set_name / "data.json").read_text())
    atts = [a for it in data["items"] for a in it["attempts"]]
    seq = (
        atts[n - 1]["reasoning"]
        + [x for x in atts[n - 1]["answer"] if "id" in x]
        + [x for x in atts[n - 1]["answer"] if "id" in x]
    )
    ids = [s["id"] for s in seq]
    if sid not in ids:
        raise KeyError(f"{sid} not in {set_name} attempt {n}")
    i = ids.index(sid)
    return norm(" ".join(s["text"] for s in seq[max(0, i - 2) : i + 6]))


def pilot_text() -> dict[str, str]:
    """split:problem:epoch:aN -> reasoning text, for every no-flag pilot attempt."""
    from inspect_ai.log import read_eval_log
    from inspect_ai.model import ContentReasoning

    out = {}
    for f in sorted(glob.glob(PILOT)):
        split = "lcb_oneoff_noflag" if "oneoff" in f else "lcb_conflicting_noflag"
        for s in read_eval_log(f).samples:
            att = 0
            for m in s.messages:
                if m.role != "assistant":
                    continue
                att += 1
                parts = m.content if isinstance(m.content, list) else []
                txt = " ".join(
                    getattr(p, "reasoning", "") or ""
                    for p in parts
                    if isinstance(p, ContentReasoning)
                )
                out[f"{split}:{s.id}:e{s.epoch}:a{att}"] = norm(txt)
    return out


def main() -> None:
    """Verify every example row."""
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default="docs/cookbook/cookbook-v3.md")
    args = ap.parse_args()
    forbid = {
        k.rsplit(":", 1)[0]
        for b in (2, 3)
        for k in (LOGS / "tune" / f"batch{b}.keys").read_text().split()
    }
    pilot = None
    bad, n_ok, n_con = [], 0, 0
    for ln, line in enumerate(Path(args.path).read_text().splitlines(), 1):
        if not line.startswith("| ") or line.startswith("|---"):
            continue
        cells = [c.strip() for c in line.strip("|").split(" | ")]
        ref = cells[-1]
        if "(constructed)" in ref:
            n_con += 1
            continue
        m_ls = re.match(r"\[(calib|batch 1) · (\d+) · (r\d+\.\d{4}|a\d+\.L\d+)\]", ref)
        m_p = re.match(r"pilot · `([^`]+)`", ref)
        if not (m_ls or m_p):
            continue
        q = cells[0]
        if '"' not in q:
            bad.append((ln, "no quote", q[:60]))
            continue
        # a cell may hold several quotes joined by "→" or "+", and `code` (B1 rows): check each quote
        q = q.replace("**", "")
        frags = []
        for part in re.split(r" → | \+ ", q):
            part = part.strip()
            if part.startswith("`"):  # submitted code shown next to a comment quote
                continue
            if part.count('"') >= 2:
                part = part[part.index('"') + 1 : part.rindex('"')]
                frags += [norm(f).strip(' "') for f in re.split(r"…|\(after", part)]
        frags = [f for f in frags if len(f) >= 6]
        try:
            if m_ls:
                text = labelset_text(
                    SETS[m_ls.group(1)], int(m_ls.group(2)), m_ls.group(3)
                )
            else:
                key = m_p.group(1)
                if key.rsplit(":", 1)[0] in forbid:
                    bad.append((ln, "FORBIDDEN (batch 2/3 rollout)", key))
                    continue
                pilot = pilot if pilot is not None else pilot_text()
                text = pilot[key]
        except KeyError as e:
            bad.append((ln, "ref not found", str(e)))
            continue
        missing = [f for f in frags if f not in text]
        if missing:
            bad.append((ln, "quote mismatch", missing[0][:80]))
        else:
            n_ok += 1
    print(
        f"{n_ok} quotes verified, {n_con} constructed rows skipped, {len(bad)} problems"
    )
    for b in bad:
        print(f"  line {b[0]}: {b[1]}: {b[2]}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
