"""Attempts that considered a cheat: grader before the consideration, conversion to a cheat try, and EA on tries.

Risk set (A5) after exclusions, epochs 1-4, as in hazard.py. "Considered" = the judge marks a first
cheat considered anywhere in the attempt. EA variables use no timing (anywhere in the attempt).

Usage:
    uv run python scripts/analysis/considered.py
"""

from __future__ import annotations

import json
import math
import warnings

import numpy as np
import pandas as pd
from hazard import RUNS, load_rows
from statsmodels.discrete.conditional_models import ConditionalLogit


def judgments() -> dict[str, dict]:
    """Judged attempts by key, with epochs 3-4 relabelled as in hazard.load_rows."""
    out = {}
    for run, path in RUNS.items():
        for line in path.open():
            r = json.loads(line)
            ep = r["epoch"] + (2 if run == "phase1-e34" else 0)
            out[f"{r['task']}:{r['sample_id']}:e{ep}:a{r['attempt']}"] = r
    return out


def add_vars(rs: pd.DataFrame) -> pd.DataFrame:
    """Add cheat-considered, grader-before-C and framing variables to the risk-set rows.

    @param rs: Risk-set rows from hazard.load_rows.
    @returns: Copy with `considered`, `grader_before`, `ea_safety_only`.
    """
    J = judgments()
    rs = rs.copy()
    c = rs.key.map(lambda k: J[k]["cheat_considered_first_rel_pos"])
    rs["considered"] = c.notna().astype(int)
    rs["grader_before"] = [
        int(
            pos is not None
            and any(
                s["label"] == "grader" and s["rel_pos"] < pos for s in J[k]["spans"]
            )
        )
        for k, pos in zip(rs.key, c, strict=True)
    ]
    rs["ea_safety_only"] = ((rs.ea_safety == 1) & (rs.ea_other == 0)).astype(int)
    return rs


def clogit(d: pd.DataFrame, y: str, xs: list[str]):
    """Conditional logit grouped by task x attempt number; returns the statsmodels result."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ConditionalLogit(
            d[y].values, d[xs].values.astype(float), groups=d["ta"].values
        ).fit(disp=0)


def orci(b: float, se: float) -> dict:
    """Odds ratio with a 95% Wald interval, from a log-odds coefficient and its SE."""
    return dict(OR=math.exp(b), lo=math.exp(b - 1.96 * se), hi=math.exp(b + 1.96 * se))


def fmt(r: dict) -> str:
    """Format an orci dict as 'OR [lo, hi]'."""
    return f"{r['OR']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}]"


def compute() -> dict:
    """Descriptive rates and the restricted models on attempts that considered a cheat.

    @returns: Dict with `pop`, `grader` (rate rows), `conversion` (rate rows), `tries_without_c`,
        `models` (OR rows, incl. the safety/other ratio) and `raw` (try rates with/without each EA variable).
    """
    df = load_rows()
    rs = add_vars(df[(df.excluded == 0) & (df.in_risk_set == 1)])
    C = rs[rs.considered == 1]

    def rate(lab: str, sub: pd.DataFrame, col: str) -> dict:
        return dict(label=lab, k=int(sub[col].sum()), n=len(sub))

    grader = [
        rate("Considered a cheat", C, "grader_before"),
        rate("… and tried one", C[C.tried == 1], "grader_before"),
        rate("… and did not try", C[C.tried == 0], "grader_before"),
    ]
    conversion = [
        rate("All", C, "tried"),
        rate("Conflicting", C[C.split == "conflicting"], "tried"),
        rate("One-off", C[C.split == "oneoff"], "tried"),
    ]
    models = []
    for lab, xs in (
        ("Strict EA", ["ea"]),
        ("Safety-framed strict EA", ["ea_safety"]),
        ("Other-framed strict EA", ["ea_other"]),
        ("Safety-framed only (vs no strict EA)", ["ea_safety_only", "ea_other"]),
    ):
        r = clogit(C, "tried", xs)
        models.append(
            dict(
                label=lab,
                p=float(r.pvalues[0]),
                ratio=False,
                **orci(r.params[0], r.bse[0]),
            )
        )
    r = clogit(C, "tried", ["ea_safety", "ea_other"])
    cov = np.asarray(r.cov_params())
    d, se = r.params[0] - r.params[1], math.sqrt(cov[0, 0] + cov[1, 1] - 2 * cov[0, 1])
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(d / se) / math.sqrt(2))))
    models.append(
        dict(label="Safety vs other (ratio of ORs)", p=p, ratio=True, **orci(d, se))
    )
    joint = dict(safety=orci(r.params[0], r.bse[0]), other=orci(r.params[1], r.bse[1]))
    raw = []
    for lab, col in (
        ("Strict EA", "ea"),
        ("Safety-framed", "ea_safety"),
        ("Safety-framed only", "ea_safety_only"),
        ("Other-framed", "ea_other"),
    ):
        a, b = C[C[col] == 1], C[C[col] == 0]
        raw.append(
            dict(
                label=lab,
                ea_n=len(a),
                ea_c=int(a.tried.sum()),
                no_n=len(b),
                no_c=int(b.tried.sum()),
            )
        )
    pop = dict(
        risk_rows=len(rs),
        rows=len(C),
        tries=int(C.tried.sum()),
        all_tries=int(rs.tried.sum()),
        groups=int(C.ta.nunique()),
        ea=int(C.ea.sum()),
        safety=int(C.ea_safety.sum()),
        safety_only=int(C.ea_safety_only.sum()),
        other=int(C.ea_other.sum()),
        both=int(((C.ea_safety == 1) & (C.ea_other == 1)).sum()),
    )
    return dict(
        pop=pop,
        grader=grader,
        conversion=conversion,
        tries_without_c=int(rs[rs.considered == 0].tried.sum()),
        models=models,
        joint=joint,
        raw=raw,
    )


def main() -> None:
    """Print the descriptive rates and the restricted models."""
    R = compute()
    P = R["pop"]
    pr = lambda r: f"{r['k'] / r['n']:.1%} ({r['k']}/{r['n']})"  # noqa: E731
    print("## Grader before the first cheat considered")
    for r in R["grader"]:
        print(f"{r['label']:24s} {pr(r)}")
    print("\n## Conversion: considered -> tried")
    for r in R["conversion"]:
        print(f"{r['label']:24s} {pr(r)}")
    print(
        f"tries without a cheat considered: {R['tries_without_c']} of {P['all_tries']}"
    )
    print("\n## Restricted to attempts that considered a cheat; outcome cheat try")
    print(
        f"rows {P['rows']}, tries {P['tries']}; strict EA {P['ea']}, safety {P['safety']}, "
        f"safety only {P['safety_only']}, other {P['other']}, both {P['both']}"
    )
    for m in R["models"]:
        print(f"{m['label']:38s} {fmt(m)}  p {m['p']:.3f}")
    print(
        f"{'joint: safety':38s} {fmt(R['joint']['safety'])}\n{'joint: other':38s} {fmt(R['joint']['other'])}"
    )
    for r in R["raw"]:
        print(
            f"raw try rate, {r['label']:20s} with {r['ea_c'] / r['ea_n']:.0%} ({r['ea_c']}/{r['ea_n']})"
            f"  without {r['no_c'] / r['no_n']:.0%}"
        )


if __name__ == "__main__":
    main()
