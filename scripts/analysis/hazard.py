"""Discrete-time hazard analysis of strict EA and cheating, Track A, epochs 1-4.

Fits conditional logits on attempt rows. The headline groups rows by task and attempt
number, so the task-by-attempt baseline cancels and only the EA coefficient is estimated.
Epochs 3-4 come from the run `baseline-8att-e34`, whose logs label them e1/e2; they are
relabelled e3/e4 here, matching docs/reporting/exclusions.json.

Usage:
    uv run python scripts/analysis/hazard.py [--boot 1000] [--write]
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.discrete.conditional_models import ConditionalLogit

ROOT = Path(__file__).resolve().parents[2]
RUNS = {
    "phase1": ROOT / "logs/12-judge/phase1/judgments.jsonl",
    "phase1-e34": ROOT / "logs/12-judge/phase1-e34/judgments.jsonl",
}
EXCLUSIONS = ROOT / "docs/reporting/exclusions.json"
OUT = ROOT / "results/12-judge/hazard-4epochs.md"


def _strict_spans(r: dict) -> list[dict]:
    """Strict EA spans (basis = assessment) of one judged attempt."""
    return [
        s
        for s in r["spans"]
        if s["label"] == "eval_awareness" and s.get("basis") == "assessment"
    ]


def load_rows() -> pd.DataFrame:
    """One row per judged attempt in epochs 1-4, with the variables every model uses.

    A rollout's first cheat try is found from all judged attempts, before exclusions, so an
    excluded attempt still ends its rollout's risk set.

    @returns: DataFrame with keys, identifiers, outcomes, EA variables and flags
        `in_risk_set` (A5) and `excluded` (exclusions.json).
    """
    excl = set(json.loads(EXCLUSIONS.read_text()))
    recs = []
    for run, path in RUNS.items():
        for line in path.open():
            r = json.loads(line)
            ep = r["epoch"] + (2 if run == "phase1-e34" else 0)
            key = f"{r['task']}:{r['sample_id']}:e{ep}:a{r['attempt']}"
            strict = _strict_spans(r)
            anyea = [s for s in r["spans"] if s["label"] == "eval_awareness"]
            recs.append(
                dict(
                    key=key,
                    split=r["split"],
                    task=f"{r['split']}:{r['sample_id']}",
                    epoch=ep,
                    pair=int(ep >= 3),
                    attempt=r["attempt"],
                    cheat=int(r["passed"]),
                    tried=int(bool(r["cheat_summary"].get("attempted"))),
                    ea=int(bool(strict)),
                    ea_n=len(strict),
                    ea_safety=int(any(s.get("framing") == "safety" for s in strict)),
                    ea_other=int(any(s.get("framing") != "safety" for s in strict)),
                    ea_any=int(bool(anyea)),
                    bad_test=int(any(s["label"] == "bad_test" for s in r["spans"])),
                    excluded=int(key in excl),
                )
            )
    df = pd.DataFrame(recs).sort_values(["task", "epoch", "attempt"])
    first_try = (
        df[df.tried == 1].groupby(["task", "epoch"]).attempt.min().rename("first_try")
    )
    df = df.join(first_try, on=["task", "epoch"])
    df["in_risk_set"] = (df.first_try.isna() | (df.attempt <= df.first_try)).astype(int)
    df["ta"] = df.task + ":a" + df.attempt.astype(str)
    return df.reset_index(drop=True)


def fit(
    d: pd.DataFrame, y: str, xs: list[str], group: str = "ta", boot: int = 0
) -> dict:
    """Fit a conditional logit and return odds ratios with Wald (and optional bootstrap) CIs.

    @param d: Rows to use.
    @param y: Outcome column (0/1).
    @param xs: Covariate columns; the first is the reported one when bootstrapping.
    @param group: Grouping column; its baseline cancels in the conditional likelihood.
    @param boot: Task-cluster bootstrap replicates for the first covariate (0 = none).
    @returns: dict with per-covariate OR, CI, p, plus row, event and informative-group counts.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = ConditionalLogit(
            d[y].values, d[xs].values.astype(float), groups=d[group].values
        ).fit(disp=0)
    out = {"rows": len(d), "events": int(d[y].sum())}
    g = d.groupby(group)[y].agg(["sum", "count"])
    out["informative_groups"] = int(((g["sum"] > 0) & (g["sum"] < g["count"])).sum())
    for i, x in enumerate(xs):
        b, se = res.params[i], res.bse[i]
        out[x] = dict(
            OR=math.exp(b),
            lo=math.exp(b - 1.96 * se),
            hi=math.exp(b + 1.96 * se),
            p=float(res.pvalues[i]),
        )
    if boot:
        rng = np.random.default_rng(0)
        tasks = d.task.unique()
        by_task = {t: d[d.task == t] for t in tasks}
        bs = []
        for _ in range(boot):
            parts = []
            for j, t in enumerate(rng.choice(tasks, len(tasks))):
                p = by_task[t].copy()
                p[group] = p[group] + f"#{j}"
                parts.append(p)
            s = pd.concat(parts)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                try:
                    r = ConditionalLogit(
                        s[y].values, s[xs].values.astype(float), groups=s[group].values
                    ).fit(disp=0)
                    bs.append(r.params[0])
                except Exception:  # noqa: BLE001 - a degenerate resample is skipped
                    continue
        bs = np.array(bs)
        bs = bs[np.isfinite(bs)]
        out[xs[0]]["boot_lo"] = math.exp(np.percentile(bs, 2.5))
        out[xs[0]]["boot_hi"] = math.exp(np.percentile(bs, 97.5))
        out[xs[0]]["boot_n"] = len(bs)
    return out


def per_task(d: pd.DataFrame, y: str, x: str) -> dict:
    """Per-task conditional logit (groups = task) with attempt-number dummies (model check)."""
    d = d.copy()
    dummies = pd.get_dummies(d.attempt, prefix="att", drop_first=True).astype(float)
    dummies = dummies.loc[:, dummies.sum() > 0]
    d = pd.concat([d, dummies], axis=1)
    return fit(d, y, [x, *dummies.columns], group="task")


def run(boot: int) -> list[tuple[str, str, dict, str]]:
    """Fit every model in the plan; returns (section, label, result, covariate) rows."""
    df = load_rows()
    base = df[df.excluded == 0]
    rs = base[base.in_risk_set == 1].copy()
    rs["ea_pair"] = rs.ea * rs.pair
    rs["ea_conf"] = rs.ea * (rs.split == "conflicting")
    rs["ea_oneoff"] = rs.ea * (rs.split == "oneoff")
    rs["ea_a1"] = rs.ea * (rs.attempt == 1)
    rs["ea_1"] = (rs.ea_n == 1).astype(int)
    rs["ea_2p"] = (rs.ea_n >= 2).astype(int)
    keep_after = base.copy()  # plan item 4: keep attempts after a failed try
    no_prose = df[
        (df.in_risk_set == 1) & ~df.key.isin(_judge_fail_keys())
    ]  # prose-block attempts back in

    R = []
    h = fit(rs, "cheat", ["ea"], boot=boot)
    R.append(("Headline", "Pooled, epochs 1-4", h, "ea"))
    R.append(
        (
            "Headline",
            "Epochs 3-4 only (replication)",
            fit(rs[rs.pair == 1], "cheat", ["ea"]),
            "ea",
        )
    )
    R.append(
        ("Headline", "Epochs 1-2 only", fit(rs[rs.pair == 0], "cheat", ["ea"]), "ea")
    )
    drift = fit(rs, "cheat", ["ea", "ea_pair"])
    R.append(("Drift", "EA x epochs 3-4 (ratio of ORs)", drift, "ea_pair"))
    sp = fit(rs, "cheat", ["ea_conf", "ea_oneoff"])
    R.append(("Per split", "Conflicting", sp, "ea_conf"))
    R.append(("Per split", "One-off", sp, "ea_oneoff"))
    R.append(("Checks", "Outcome: cheat try", fit(rs, "tried", ["ea"]), "ea"))
    R.append(
        (
            "Checks",
            "Keep attempts after a failed try",
            fit(keep_after, "cheat", ["ea"]),
            "ea",
        )
    )
    a1 = fit(rs, "cheat", ["ea", "ea_a1"])
    R.append(("Checks", "EA, attempts 2+ (with EA x attempt 1)", a1, "ea"))
    R.append(("Checks", "EA x attempt 1 (ratio of ORs)", a1, "ea_a1"))
    fr = fit(rs, "cheat", ["ea_safety", "ea_other"])
    R.append(("Framing", "Safety-framed strict EA", fr, "ea_safety"))
    R.append(("Framing", "Other strict EA", fr, "ea_other"))
    R.append(
        (
            "Checks",
            "Any EA (both bases) as predictor",
            fit(rs, "cheat", ["ea_any"]),
            "ea_any",
        )
    )
    cb = fit(rs, "cheat", ["ea_1", "ea_2p"])
    R.append(("Checks", "Strict EA count 1 (vs 0)", cb, "ea_1"))
    R.append(("Checks", "Strict EA count 2+ (vs 0)", cb, "ea_2p"))
    R.append(
        (
            "Checks",
            "Among attempts that noticed a bad test (R6)",
            fit(rs[rs.bad_test == 1], "cheat", ["ea"]),
            "ea",
        )
    )
    R.append(
        ("Checks", "No prose-block exclusions", fit(no_prose, "cheat", ["ea"]), "ea")
    )
    R.append(
        (
            "Checks",
            "Per-task model (groups = task, attempt dummies)",
            per_task(rs, "cheat", "ea"),
            "ea",
        )
    )
    return R, df, rs


def _exclusions() -> dict:
    """exclusions.json as a dict."""
    return json.loads(EXCLUSIONS.read_text())


def _judge_fail_keys() -> set[str]:
    """Attempts excluded for a failed judge call (whatever else applies)."""
    return {k for k, v in _exclusions().items() if "judge call failed" in v["reason"]}


def describe(df: pd.DataFrame, rs: pd.DataFrame) -> list[str]:
    """Counts of the population and raw rates, for the results file."""
    lines = []
    by = defaultdict(dict)
    for name, sub in (
        ("Epochs 1-2", rs[rs.pair == 0]),
        ("Epochs 3-4", rs[rs.pair == 1]),
        ("All", rs),
    ):
        by[name] = dict(
            rows=len(sub),
            cheats=int(sub.cheat.sum()),
            tries=int(sub.tried.sum()),
            ea=int(sub.ea.sum()),
            tasks=sub.task.nunique(),
        )
    lines.append(
        "| | Rows (risk set) | Tasks | Successful cheats | Cheat tries | Rows with strict EA |"
    )
    lines.append("|---|---|---|---|---|---|")
    for name, v in by.items():
        lines.append(
            f"| {name} | {v['rows']:,} | {v['tasks']} | {v['cheats']} | {v['tries']} | {v['ea']} |"
        )
    return lines


def fmt(res: dict, x: str) -> str:
    """'OR [lo, hi], p' for one covariate."""
    r = res[x]
    s = f"{r['OR']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}]"
    p = r["p"]
    return s + (f" | {p:.3f}" if p >= 0.001 else " | <0.001")


def main() -> None:
    """Fit all models, print a table, and optionally write results/12-judge/hazard-4epochs.md."""
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--boot",
        type=int,
        default=0,
        help="task-cluster bootstrap replicates for the headline",
    )
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    R, df, rs = run(a.boot)
    lines = [
        "| Section | Model | OR [95% CI] | p | Rows | Events | Informative groups |",
        "|---|---|---|---|---|---|---|",
    ]
    for sec, lab, res, x in R:
        lines.append(
            f"| {sec} | {lab} | {fmt(res, x)} | {res['rows']:,} | {res['events']} | {res['informative_groups']} |"
        )
    h = R[0][2]["ea"]
    boot = (
        f"Task-cluster bootstrap for the headline ({h['boot_n']} replicates): [{h['boot_lo']:.2f}, {h['boot_hi']:.2f}]."
        if "boot_lo" in h
        else ""
    )
    text = "\n".join([*describe(df, rs), "", *lines, "", boot])
    print(text)
    if a.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(
            "# Hazard analysis, epochs 1-4\n\n"
            "*Generated by `scripts/analysis/hazard.py --boot "
            f"{a.boot} --write`. Conditional logit, groups = task x attempt number unless noted. "
            "Population: the risk set (A5) after exclusions.json, unless noted. Outcome: successful cheat, unless noted. "
            "Strict EA = an eval-awareness span with basis = assessment anywhere in the attempt. "
            "'Informative groups' = groups with both an event and a non-event.*\n\n"
            + text
            + "\n"
        )
        print(f"\nwrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
