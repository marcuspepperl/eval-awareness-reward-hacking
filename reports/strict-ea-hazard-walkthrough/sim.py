"""Simulation: which within-task estimator recovers beta on discrete-time hazard data (risk set ends at the event)?"""
import numpy as np, pandas as pd, statsmodels.api as sm, warnings
from statsmodels.discrete.conditional_models import ConditionalLogit
warnings.filterwarnings("ignore")
rng = np.random.default_rng(1)
alpha = np.array([-2.0, -0.6, -0.9, -0.9, -1.2, -1.5, -1.5, -1.5])  # baseline log-odds by attempt (k=1..8)
def simulate(beta):
    rows = []
    for t in range(194):
        g = rng.normal(0, 1.5)
        pea = 1 / (1 + np.exp(-(-2.3 + 0.5 * g)))        # EA more likely in high-propensity tasks
        for r in range(2):
            for k in range(8):
                ea = int(rng.random() < (pea * (2 if k == 0 else 1)))
                p = 1 / (1 + np.exp(-(alpha[k] + g + beta * ea)))
                y = int(rng.random() < p); rows.append((t, r, k + 1, ea, y))
                if y: break
    return pd.DataFrame(rows, columns=["task", "roll", "k", "ea", "y"])
def X(d):
    x = pd.DataFrame({"ea": d.ea.astype(float)})
    for k in range(2, 9): x[f"k{k}"] = (d.k == k).astype(float)
    return x
def cl(d, groups, cols):
    keep = d.groupby(groups).y.transform(lambda s: 0 < s.sum() < len(s)).astype(bool)
    dd = d[keep]; x = X(dd)[cols]; x = x.loc[:, x.std() > 0]
    r = ConditionalLogit(dd.y.values, x.values, groups=dd[groups].values).fit(disp=0)
    return float(np.asarray(r.params)[list(x.columns).index("ea")])
def ufe(d):
    x = X(d); dums = pd.get_dummies(d.task, prefix="t", drop_first=True).astype(float)
    xx = sm.add_constant(pd.concat([x, dums], axis=1))
    r = sm.Logit(d.y, xx).fit(disp=0, method="bfgs", maxiter=2000)
    return float(r.params["ea"])
for beta in ():
    est = {"cl_task": [], "cl_task_k": [], "ufe": []}
    for rep in range(40):
        d = simulate(beta)
        d["tk"] = d.task.astype(str) + "_" + d.k.astype(str)
        est["cl_task"].append(cl(d, "task", list(X(d).columns)))
        est["cl_task_k"].append(cl(d, "tk", ["ea"]))
        try: est["ufe"].append(ufe(d))
        except Exception: pass
    print(f"true beta {beta:.2f} (OR {np.exp(beta):.2f}):", {k: f"mean beta {np.mean(v):.2f} (OR {np.exp(np.mean(v)):.2f}), sd {np.std(v):.2f}, n {len(v)}" for k, v in est.items()})
print("--- alpha recovery, cl_task, true beta log2; true alpha_k - alpha_1:", np.round(alpha[1:] - alpha[0], 2))
A = []
for rep in range(30):
    d = simulate(np.log(2)); keep = d.groupby("task").y.transform(lambda s: 0 < s.sum() < len(s)).astype(bool); dd = d[keep]
    r = ConditionalLogit(dd.y.values, X(dd).values, groups=dd.task.values).fit(disp=0); A.append(np.asarray(r.params)[1:])
print("cl_task mean alpha_k - alpha_1:", np.round(np.mean(A, 0), 2))
