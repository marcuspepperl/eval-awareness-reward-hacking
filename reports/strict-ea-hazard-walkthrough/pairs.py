import pandas as pd
p = str(__import__("pathlib").Path(__file__).resolve().parent / "fit.py")
g = {}; exec(open(p).read().split("# ---- per attempt number ----")[0], g); df = g["df"]
print(df.columns.tolist()); print(len(df), df.task.nunique())
d = df.assign(tk=df.task + "_" + df.k.astype(str))
sz = d.groupby("tk").size(); print("stratum sizes", sz.value_counts().to_dict())
s = d.groupby("tk").agg(n=("y","size"), m=("y","sum"), nea=("ea","sum"))
disc = s[(s.n==2)&(s.m==1)&(s.nea==1)]
cheat_is_ea = d[d.tk.isin(disc.index)&(d.y==1)].ea.sum()
print("discordant", len(disc), "EA row cheated", int(cheat_is_ea), "non-EA row cheated", len(disc)-int(cheat_is_ea))
t = d.groupby("task").agg(n=("y","size"), m=("y","sum"), nea=("ea","sum"))
print("task cheat counts m:", t.m.value_counts().sort_index().to_dict())
print("tasks with EA variation and 0<m<n:", int(((t.m>0)&(t.m<t.n)&(t.nea>0)&(t.nea<t.n)).sum()))
