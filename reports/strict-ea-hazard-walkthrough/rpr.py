g = {}; exec(open(str(__import__("pathlib").Path(__file__).resolve().parent / "fit.py")).read().split("# ---- per attempt number ----")[0], g); df = g["df"]
r = df.groupby("rollout").agg(n=("y","size"), y=("y","max"), t=("tried","max"))
r["kind"] = r.apply(lambda x: "cheat" if x.y else ("failed try" if x.t else "honest"), axis=1)
print(r.groupby("kind").n.agg(["count","mean"]).round(2)); print("all", len(r), round(r.n.mean(),2))
