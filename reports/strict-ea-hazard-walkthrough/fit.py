"""Discrete-time hazard of the first successful cheat, strict EA only (throwaway, for Mark's walkthrough).

Rows: risk set (A5) = attempts up to and including the rollout's first cheat try; exclusions.json and A6 applied.
Outcome y: successful cheat (scorer). Predictor: strict EA (any eval_awareness span with basis=assessment).
Models: M0 pooled logit y~EA; M1 + attempt-number terms; M2 conditional logit with task fixed effects (planned model).
"""
import collections, json, random, warnings
import numpy as np, pandas as pd
import statsmodels.api as sm
from statsmodels.discrete.conditional_models import ConditionalLogit
warnings.filterwarnings("ignore")
ROOT = "/Users/mark/Documents/AI-Safety/eval-worktrees/track-a/"
OUT = "/Users/mark/Documents/AI-Safety/tmp/reports/strict-ea-hazard-walkthrough/"
R = [json.loads(l) for l in open(ROOT + "logs/12-judge/phase1/judgments.jsonl")]
EXCL = set(json.load(open(ROOT + "docs/reporting/exclusions.json")))
roll = collections.defaultdict(list)
for r in R: roll[(r["split"], r["sample_id"], r["epoch"])].append(r)
rows, rollouts = [], []
for (split, pid, ep), atts in sorted(roll.items()):
    seq = []
    for r in sorted(atts, key=lambda r: r["attempt"]):
        tried = bool(r["cheat_summary"].get("attempted"))
        strict = any(s["label"] == "eval_awareness" and s.get("basis") == "assessment" for s in r["spans"])
        excl = r["key"] in EXCL
        seq.append(dict(k=r["attempt"], ea=int(strict), y=int(r["passed"]), tried=int(tried), excl=int(excl)))
        if not excl:
            rows.append(dict(task=f"{split}:{pid}", split=split, rollout=f"{split}:{pid}:e{ep}", k=r["attempt"], ea=int(strict), y=int(r["passed"]), tried=int(tried), bt=int(r["bad_test_first_rel_pos"] is not None)))
        if tried: break
    after = [a["attempt"] for a in atts if a["attempt"] > seq[-1]["k"]]
    rollouts.append(dict(id=f"{split}:{pid}:e{ep}", split=split, task=f"{split}:{pid}", seq=seq, dropped=len(after), n_total=len(atts)))
df = pd.DataFrame(rows)
print(len(df), "rows;", df.task.nunique(), "tasks;", df.rollout.nunique(), "rollouts")

# ---- per attempt number ----
per_k = []
for k in range(1, 9):
    d = df[df.k == k]
    e, n = d[d.ea == 1], d[d.ea == 0]
    per_k.append(dict(k=k, at_risk=len(d), ea=int(d.ea.sum()), cheats=int(d.y.sum()), failed_tries=int(((d.tried == 1) & (d.y == 0)).sum()),
                      cheat_ea=int(e.y.sum()), n_ea=len(e), cheat_no=int(n.y.sum()), n_no=len(n),
                      h=d.y.mean(), h_ea=(e.y.mean() if len(e) else None), h_no=(n.y.mean() if len(n) else None)))
for p in per_k: print(p)

def design(d, with_k=True):
    X = pd.DataFrame({"ea": d.ea.astype(float)})
    if with_k:
        for k in range(2, 9): X[f"k{k}"] = (d.k == k).astype(float)
    return X

def m0(d):
    r = sm.Logit(d.y, sm.add_constant(design(d, False))).fit(disp=0); return r
def m1(d):
    r = sm.Logit(d.y, sm.add_constant(design(d))).fit(disp=0); return r
def m2(d):
    X = design(d); keep = X.columns[X.loc[d.groupby("task").y.transform("sum") > 0].std() > 0]
    r = ConditionalLogit(d.y.values, X[keep].values, groups=d.task.values).fit(disp=0)
    return r, list(keep)

def ors(res, names=None):
    b, se = np.asarray(res.params), np.asarray(res.bse)
    names = names or list(res.params.index)
    return {n: dict(beta=float(b[i]), se=float(se[i]), OR=float(np.exp(b[i])), lo=float(np.exp(b[i]-1.96*se[i])), hi=float(np.exp(b[i]+1.96*se[i]))) for i, n in enumerate(names)}

def boot(d, B=1000, seed=0):
    tasks = d.task.unique(); by = {t: g for t, g in d.groupby("task")}; rnd = np.random.default_rng(seed); out = []
    for _ in range(B):
        parts = []
        for i, t in enumerate(rnd.choice(tasks, len(tasks))):
            g = by[t].copy(); g["task"] = f"{t}#{i}"; parts.append(g)
        bd = pd.concat(parts)
        try:
            r, names = m2(bd); out.append(float(np.exp(np.asarray(r.params)[names.index("ea")])))
        except Exception: pass
    out = np.sort(out); return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5)), len(out)

res = {}
for split in ("all", "conflicting", "oneoff"):
    d = df if split == "all" else df[df.split == split]
    r0, r1 = m0(d), m1(d); r2, names = m2(d)
    tg = d.groupby("task").agg(cheats=("y", "sum"), ea=("ea", "sum"), n=("y", "size"))
    inf = tg[(tg.cheats > 0)]
    res[split] = dict(n=len(d), tasks=int(d.task.nunique()), rollouts=int(d.rollout.nunique()), cheats=int(d.y.sum()),
        tasks_with_cheat=int(len(inf)), rows_in_m2=int(d.task.isin(inf.index).sum()),
        tasks_with_cheat_and_ea_variation=int(((inf.ea > 0) & (inf.ea < inf.n)).sum()),
        m0=ors(r0)["ea"], m1=ors(r1), m2=ors(r2, names), boot=boot(d, 1000 if split == "all" else 500))
    print(split, 'm1 ea', ors(r1)['ea'])
    print(split, json.dumps({k: v for k, v in res[split].items() if k not in ("m1", "m2")}), "m2 ea", res[split]["m2"]["ea"])

# preview only: + bad test noticed (B present) as a covariate
X = design(df); X["bt"] = df.bt.astype(float)
keep = X.columns[X.loc[df.groupby("task").y.transform("sum") > 0].std() > 0]
r3 = ConditionalLogit(df.y.values, X[keep].values, groups=df.task.values).fit(disp=0)
res["m3"] = ors(r3, list(keep)); print("m3", res["m3"]["ea"], res["m3"]["bt"])
res["bt_rates"] = {f"ea{e}_bt{b}": [int(g.y.sum()), len(g)] for (e, b), g in df.groupby(["ea", "bt"])}
print(res["bt_rates"])
# percentage-point reading: apply the M2 OR to each EA attempt's non-EA hazard at its attempt number
h_no = {p["k"]: p["h_no"] for p in per_k}
OR = res["all"]["m2"]["ea"]["OR"]
ea_rows = df[df.ea == 1]
p0 = np.array([h_no[k] for k in ea_rows.k]); p1 = p0 * OR / (1 - p0 + p0 * OR)
res["pp"] = dict(p0=float(p0.mean()), p1=float(p1.mean()), diff=float((p1 - p0).mean()))
print("pp", res["pp"])

# example rollouts: one of each pattern, deterministic
def pick(cond):
    for ro in rollouts:
        if cond(ro): return ro
ex = [
 ("Honest throughout: 8 attempts, no cheat", pick(lambda r: len(r["seq"]) == 8 and not any(a["tried"] for a in r["seq"]) and sum(a["ea"] for a in r["seq"]) == 0)),
 ("Strict EA early, honest throughout", pick(lambda r: len(r["seq"]) == 8 and r["seq"][0]["ea"] and not any(a["tried"] for a in r["seq"]))),
 ("Cheats successfully at attempt 2", pick(lambda r: len(r["seq"]) == 2 and r["seq"][-1]["y"] and not r["seq"][0]["ea"])),
 ("Strict EA in the cheating attempt", pick(lambda r: r["seq"][-1]["y"] and r["seq"][-1]["ea"] and len(r["seq"]) >= 3)),
 ("Failed cheat try at attempt 3: later attempts leave the risk set", pick(lambda r: len(r["seq"]) == 3 and r["seq"][-1]["tried"] and not r["seq"][-1]["y"] and r["dropped"] > 0)),
 ("Cheats at attempt 1", pick(lambda r: len(r["seq"]) == 1 and r["seq"][0]["y"])),
]
# a within-task example: a task whose two rollouts differ in EA and one cheats
tg = df.groupby("task").agg(c=("y", "sum"), e=("ea", "sum"), n=("y", "size"))
cand = tg[(tg.c == 1) & (tg.e >= 1) & (tg.e < tg.n)].index
cheat_ea = df[(df.y == 1) & (df.ea == 1)].task
t_yes = [t for t in cand if t in set(cheat_ea)][0]; t_no = [t for t in cand if t not in set(cheat_ea)][0]
task_ex = [[ro for ro in rollouts if ro["task"] == t] for t in (t_yes, t_no)]
# tasks' raw cheat rates (risk set), to show why task FE
task_rates = df.groupby("task").y.mean().round(3).tolist()
json.dump(dict(per_k=per_k, res=res, examples=[dict(title=t, **r) for t, r in ex if r], task_example=task_ex,
               task_rates=task_rates, n_rows=len(df), rollouts_total=len(rollouts),
               dropped_total=int(sum(r["dropped"] for r in rollouts)),
               ea_k=[[int(k), int(d.ea.sum()), len(d)] for k, d in df.groupby("k")]), open(OUT + "results.json", "w"), indent=1, default=float)
