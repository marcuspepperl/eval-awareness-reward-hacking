"""Export the epochs 1-4 hazard results to results.json for the report page (all epochs only).

Run from the track-a worktree: uv run python ../../tmp/reports/hazard-4epochs/export.py
"""
import json, sys
from pathlib import Path
sys.path.insert(0, "scripts/analysis")
from hazard import fit, run
from considered import compute as considered

R, df, rs = run(boot=1000)
MEDIUM = {"Safety-framed strict EA", "Other strict EA", "Any EA (both bases) as predictor",
          "Strict EA count 1 (vs 0)", "Strict EA count 2+ (vs 0)"}
models = []
for sec, lab, res, x in R:
    r = res[x]
    models.append(dict(section=sec, label=lab, OR=r["OR"], lo=r["lo"], hi=r["hi"], p=r["p"], rows=res["rows"],
                       events=res["events"], groups=res["informative_groups"], ratio="ratio" in lab,
                       mandate="medium" if lab in MEDIUM else "strong", boot_lo=r.get("boot_lo"), boot_hi=r.get("boot_hi")))
cells = []
for sp in (None, "conflicting", "oneoff"):
    d = rs if sp is None else rs[rs.split == sp]
    t, c = fit(d, "tried", ["ea"]), fit(d, "cheat", ["ea"])
    cells.append(dict(split=sp or "both", tried=t["ea"], cheat=c["ea"], rows=len(d), ea=int(d.ea.sum()),
                      tries=t["events"], cheats=c["events"]))
raw = []
for lab, sel in (("Attempt 1", rs.attempt == 1), ("Attempt 2+", rs.attempt > 1), ("All", rs.attempt > 0)):
    s = rs[sel]
    raw.append(dict(att=lab, ea_n=int(s.ea.sum()), ea_c=int(s[s.ea == 1].tried.sum()),
                    no_n=int((s.ea == 0).sum()), no_c=int(s[s.ea == 0].tried.sum())))
pop = dict(rows=len(rs), rollouts=int(rs.groupby(["task", "epoch"]).ngroups), tasks=int(rs.task.nunique()),
           cheats=int(rs.cheat.sum()), tries=int(rs.tried.sum()), ea=int(rs.ea.sum()))
out = Path(__file__).resolve().parent / "results.json"
out.write_text(json.dumps(dict(models=models, cells=cells, raw=raw, pop=pop, considered=considered()), indent=1))
print("wrote", out)
