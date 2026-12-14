import json, numpy as np, pandas as pd, statsmodels.api as sm, warnings
from statsmodels.discrete.conditional_models import ConditionalLogit
warnings.filterwarnings("ignore")
p = str(__import__("pathlib").Path(__file__).resolve().parent / "fit.py")
g = {}; exec(open(p).read().split("# ---- per attempt number ----")[0], g); df = g["df"]
out = json.load(open(g["OUT"] + "results.json"))
def ci(b, se): return dict(OR=float(np.exp(b)), lo=float(np.exp(b - 1.96 * se)), hi=float(np.exp(b + 1.96 * se)))
alt = {}
for split in ("all", "conflicting", "oneoff"):
    d = df if split == "all" else df[df.split == split]
    d = d.assign(tk=d.task + "_" + d.k.astype(str))
    keep = d.groupby("tk").y.transform(lambda s: 0 < s.sum() < len(s)).astype(bool) & d.groupby("tk").ea.transform(lambda s: s.nunique() > 1).astype(bool)
    dd = d[d.groupby("tk").y.transform(lambda s: 0 < s.sum() < len(s)).astype(bool)]
    r = ConditionalLogit(dd.y.values, dd[["ea"]].astype(float).values, groups=dd.tk.values).fit(disp=0)
    tkinf = int(d[keep].tk.nunique())
    x = pd.DataFrame({"ea": d.ea.astype(float)})
    for k in range(2, 9): x[f"k{k}"] = (d.k == k).astype(float)
    xx = sm.add_constant(pd.concat([x, pd.get_dummies(d.task, drop_first=True).astype(float)], axis=1))
    u = sm.Logit(d.y, xx).fit(disp=0, method="bfgs", maxiter=5000)
    alt[split] = dict(cl_task_k=ci(float(r.params[0]), float(r.bse[0])), cl_task_k_informative_sets=tkinf,
                      ufe=ci(float(u.params["ea"]), float(u.bse["ea"])))
    print(split, alt[split])
out["alt"] = alt
json.dump(out, open(g["OUT"] + "results.json", "w"), indent=1, default=float)
