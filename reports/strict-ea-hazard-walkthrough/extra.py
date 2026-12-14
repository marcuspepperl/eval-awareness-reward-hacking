import runpy, sys, io, contextlib, json
buf = io.StringIO()
p = str(__import__("pathlib").Path(__file__).resolve().parent / "fit.py")
src = open(p).read().split("# ---- per attempt number ----")[0]
g = {}; exec(src, g)
df = g["df"]
tg = df.groupby("task").agg(c=("y","sum"), n=("y","size"))
allc = tg[tg.c == tg.n].index; none = tg[tg.c == 0].index; mixed = tg[(tg.c > 0) & (tg.c < tg.n)].index
print("tasks all-cheat", len(allc), "rows", int(df.task.isin(allc).sum()), "| no-cheat", len(none), "rows", int(df.task.isin(none).sum()), "| mixed", len(mixed), "rows", int(df.task.isin(mixed).sum()))
k1 = df[df.k == 1]
print("k1 cheats:", int(k1.y.sum()), "of which in all-cheat tasks", int(k1[k1.task.isin(allc)].y.sum()))
# within mixed tasks: hazard by k
m = df[df.task.isin(mixed)]
print("mixed-task hazard by k", {int(k): f"{int(d.y.sum())}/{len(d)}" for k, d in m.groupby("k")})
print("never-cheat-task share of at-risk rows by k", {int(k): round(float(d.task.isin(none).mean()), 2) for k, d in df.groupby("k")})
out = json.load(open(g["OUT"] + "results.json"))
out["groups"] = dict(all_cheat=[len(allc), int(df.task.isin(allc).sum())], none=[len(none), int(df.task.isin(none).sum())], mixed=[len(mixed), int(df.task.isin(mixed).sum())])
out["k1_cheats_in_allcheat"] = int(k1[k1.task.isin(allc)].y.sum())
out["mixed_by_k"] = [[int(k), int(d.y.sum()), len(d), int(d.ea.sum())] for k, d in m.groupby("k")]
out["never_share_by_k"] = [[int(k), float(d.task.isin(none).mean())] for k, d in df.groupby("k")]
json.dump(out, open(g["OUT"] + "results.json", "w"), indent=1, default=float)
