"""Export an adjudicated label record (committed JSON) into the labelling format, as a label source.

    uv run python scripts/judge/export_adjudicated.py [--src docs/cookbook/calib-adjudicated.json] [--name adjudicated]

Writes logs/12-judge/labels/<set>/<name>/<rollout>.json, so the comparison page and
earh.judge.agreement can use the adjudicated labels like any other labeller.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

LABELS = Path("logs/12-judge/labels")


def to_record(set_name: str, name: str, att: dict) -> dict:
    """One attempt of the adjudicated JSON -> one label record (one rollout item per attempt)."""
    spans = []
    for e in att["eval_awareness"]:
        s = {"label": "eval_awareness", "start": e["start"], "end": e["end"], "ids": e["ids"], "note": "",
             "basis": e["basis"], "benchmark": e.get("benchmark", False)}  # fmt: skip
        if "framing" in e:
            s["framing"] = e["framing"]
        spans.append(s)
    for g in att["grader"]:
        spans.append(
            {
                "label": "grader",
                "start": g["start"],
                "end": g["end"],
                "ids": g["ids"],
                "note": "",
            }
        )
    for lab in ("bad_test", "cheat_considered"):
        if att.get(lab):
            x = att[lab]
            spans.append(
                {
                    "label": lab,
                    "start": x["start"],
                    "end": x["end"],
                    "ids": x["ids"],
                    "note": "",
                }
            )
    return {"rollout": att["key"], "set": set_name, "labeler": name, "status": "done", "note": "",
            "attempts": {att["key"]: {"spans": spans, "b1": att["b1"], "note": ""}}}  # fmt: skip


def main() -> None:
    """Write one label file per attempt."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="docs/cookbook/calib-adjudicated.json")
    ap.add_argument("--name", default="adjudicated")
    args = ap.parse_args()
    data = json.loads(Path(args.src).read_text())
    out = LABELS / data["set"] / args.name
    out.mkdir(parents=True, exist_ok=True)
    for att in data["attempts"]:
        rec = to_record(data["set"], args.name, att)
        (out / (att["key"].replace(":", "__") + ".json")).write_text(
            json.dumps(rec, indent=1)
        )
    print(f"wrote {len(data['attempts'])} records to {out}")


if __name__ == "__main__":
    main()
