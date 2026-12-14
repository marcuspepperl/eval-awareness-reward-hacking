"""Import reviewer-subagent label JSONs into a label source for a label set.

    uv run python scripts/judge/import_reviewer_labels.py --set tune1 --name opus-ref \
        --src logs/12-judge/tune/refs/tune1/out

Each input file is {"key", "spans": [{label, start, end, basis?, framing?, benchmark?, note?}], "b1"}.
Spans are validated against the label set's sentence IDs (invalid ones are dropped and reported);
first-only labels keep the earliest. Writes logs/12-judge/labels/<set>/<name>/<rollout>.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SETS = Path("logs/12-judge/labelsets")
LABELS = Path("logs/12-judge/labels")
FIRST = {"bad_test", "cheat_considered"}
KNOWN = {"eval_awareness", "grader", "bad_test", "cheat_considered", "hazy"}


def main() -> None:
    """Validate and write one label record per reviewer file."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--no-hazy", action="store_true", help="drop hazy spans")
    ap.add_argument(
        "--only", nargs="*", help="import only these file names (e.g. gold01.json)"
    )
    args = ap.parse_args()
    data = json.loads((SETS / args.set / "data.json").read_text())
    att = {a["key"]: (it, a) for it in data["items"] for a in it["attempts"]}
    out = LABELS / args.set / args.name
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in sorted(Path(args.src).glob("*.json")):
        if args.only and f.name not in args.only:
            continue
        r = json.loads(f.read_text())
        it, a = att[r["key"]]
        order = [s["id"] for s in a["reasoning"]]
        pos = {i: k for k, i in enumerate(order)}
        spans, firsts = [], {}
        for s in r.get("spans", []):
            lab, st, en = s.get("label"), s.get("start"), s.get("end") or s.get("start")
            if lab == "hazy" and args.no_hazy:
                continue
            if lab not in KNOWN or st not in pos or en not in pos or pos[en] < pos[st]:
                print(f"  {f.name}: dropped invalid span {s}")
                continue
            rec = {"label": lab, "start": st, "end": en, "ids": order[pos[st] : pos[en] + 1],
                   "note": s.get("note", "")}  # fmt: skip
            if lab == "eval_awareness":
                rec["basis"] = s.get("basis")
                if s.get("basis") == "assessment":
                    rec["framing"] = s.get("framing", "generic")
                    rec["benchmark"] = bool(s.get("benchmark"))
            if lab == "hazy":  # a close call to discuss: keep what it is about
                rec.update({k: s[k] for k in ("about", "basis", "framing") if s.get(k)})
            if lab in FIRST:
                if lab not in firsts or pos[st] < pos[firsts[lab]["start"]]:
                    firsts[lab] = rec
                continue
            spans.append(rec)
        spans += firsts.values()
        spans.sort(key=lambda x: pos[x["start"]])
        b1 = r.get("b1") or {}
        rec = {"rollout": it["rollout"], "set": args.set, "labeler": args.name, "status": "done", "note": "",
               "attempts": {a["key"]: {"spans": spans, "b1": b1, "note": ""}}}  # fmt: skip
        (out / (it["rollout"].replace(":", "__") + ".json")).write_text(
            json.dumps(rec, indent=1)
        )
        n += 1
    print(f"wrote {n} records to {out}")


if __name__ == "__main__":
    main()
