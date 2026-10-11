"""Apply a committed list of reference corrections to a label source, writing a new source.

    uv run python scripts/judge/correct_reference.py docs/triage/tune1-corrections.json

Corrections JSON: {"set", "base", "name", "edits": [{"key", "op": "remove"|"add"|"set_first",
"label", "start", "end"?, attrs?..., "why"}]}. `remove` drops the span of that label starting at
`start`; `add` adds a span; `set_first` replaces the (single) first-only span of that label.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SETS = Path("logs/12-judge/labelsets")
LABELS = Path("logs/12-judge/labels")


def main() -> None:
    """Copy the base source and apply the edits."""
    ap = argparse.ArgumentParser()
    ap.add_argument("corrections")
    args = ap.parse_args()
    c = json.loads(Path(args.corrections).read_text())
    data = json.loads((SETS / c["set"] / "data.json").read_text())
    seq = {
        a["key"]: [s["id"] for s in a["reasoning"]]
        for it in data["items"]
        for a in it["attempts"]
    }
    src, out = LABELS / c["set"] / c["base"], LABELS / c["set"] / c["name"]
    out.mkdir(parents=True, exist_ok=True)
    recs = {}
    for f in sorted(src.glob("*.json")):
        r = json.loads(f.read_text())
        r["labeler"] = c["name"]
        recs[f.name] = r
    n = 0
    for e in c["edits"]:
        fname = e["key"].replace(":", "__") + ".json"
        ar = recs[fname]["attempts"][e["key"]]
        ids = seq[e["key"]]
        if e["op"] == "remove":
            before = len(ar["spans"])
            ar["spans"] = [
                s
                for s in ar["spans"]
                if not (s["label"] == e["label"] and s["start"] == e["start"])
            ]
            assert len(ar["spans"]) == before - 1, (
                f"remove: no {e['label']} at {e['start']} in {e['key']}"
            )
        else:
            span = {
                "label": e["label"],
                "start": e["start"],
                "end": e.get("end", e["start"]),
                "note": "correction: " + e["why"],
            }
            span["ids"] = ids[ids.index(span["start"]) : ids.index(span["end"]) + 1]
            span.update({k: e[k] for k in ("basis", "framing", "benchmark") if k in e})
            if e["op"] == "set_first":
                ar["spans"] = [s for s in ar["spans"] if s["label"] != e["label"]]
            ar["spans"].append(span)
            ar["spans"].sort(key=lambda s: ids.index(s["start"]))
        n += 1
    for fname, r in recs.items():
        (out / fname).write_text(json.dumps(r, indent=1))
    print(f"applied {n} edits -> {out}")


if __name__ == "__main__":
    main()
