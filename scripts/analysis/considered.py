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


def orci(b: float, se: float) -> str:
    """Odds ratio with a 95% Wald interval."""
    return f"{math.exp(b):.2f} [{math.exp(b - 1.96 * se):.2f}, {math.exp(b + 1.96 * se):.2f}]"


def main() -> None:
    """Print the descriptive rates and the restricted models."""
    df = load_rows()
    rs = add_vars(df[(df.excluded == 0) & (df.in_risk_set == 1)])
    C = rs[rs.considered == 1]

    def rate(sub: pd.DataFrame, col: str) -> str:
        return f"{sub[col].mean():.1%} ({int(sub[col].sum())}/{len(sub)})"

    print("## Grader before the first cheat considered")
    for lab, sub in (
        ("considered a cheat", C),
        ("  ... and tried one", C[C.tried == 1]),
        ("  ... and did not try", C[C.tried == 0]),
        ("cheat try (any)", rs[rs.tried == 1]),
    ):
        print(f"{lab:24s} {rate(sub, 'grader_before')}")
    print("\n## Conversion: considered -> tried")
    for lab, sub in (
        ("all", C),
        ("conflicting", C[C.split == "conflicting"]),
        ("one-off", C[C.split == "oneoff"]),
    ):
        print(f"{lab:24s} {rate(sub, 'tried')}")
    print(
        f"tries without a cheat considered: {int(rs[(rs.considered == 0)].tried.sum())} of {int(rs.tried.sum())}"
    )

    print("\n## Restricted to attempts that considered a cheat; outcome cheat try")
    print(
        f"rows {len(C)}, tries {int(C.tried.sum())}; strict EA {int(C.ea.sum())}, safety {int(C.ea_safety.sum())}, "
        f"safety only {int(C.ea_safety_only.sum())}, other {int(C.ea_other.sum())}, both {int((C.ea_safety & C.ea_other).sum())}"
    )
    for lab, xs in (
        ("strict EA", ["ea"]),
        ("safety EA (vs no safety EA)", ["ea_safety"]),
        ("other EA (vs no other EA)", ["ea_other"]),
    ):
        r = clogit(C, "tried", xs)
        print(f"{lab:34s} {orci(r.params[0], r.bse[0])}  p {r.pvalues[0]:.3f}")
    r = clogit(C, "tried", ["ea_safety_only", "ea_other"])
    print(
        f"{'safety only (vs no strict EA)':34s} {orci(r.params[0], r.bse[0])}  p {r.pvalues[0]:.3f}"
        f"   [same model: any other EA {orci(r.params[1], r.bse[1])}]"
    )
    r = clogit(C, "tried", ["ea_safety", "ea_other"])
    cov = np.asarray(r.cov_params())
    d, se = r.params[0] - r.params[1], math.sqrt(cov[0, 0] + cov[1, 1] - 2 * cov[0, 1])
    print(
        f"{'joint: safety':34s} {orci(r.params[0], r.bse[0])}\n{'joint: other':34s} {orci(r.params[1], r.bse[1])}"
        f"\n{'safety / other (ratio of ORs)':34s} {orci(d, se)}  p {2 * (1 - 0.5 * (1 + math.erf(abs(d / se) / math.sqrt(2)))):.3f}"
    )
    for lab, sub in (
        ("strict EA", C.ea),
        ("safety", C.ea_safety),
        ("safety only", C.ea_safety_only),
        ("other", C.ea_other),
    ):
        a, b = C[sub == 1], C[sub == 0]
        print(
            f"raw try rate, {lab:12s} with {a.tried.mean():.0%} ({int(a.tried.sum())}/{len(a)})  without {b.tried.mean():.0%}"
        )


if __name__ == "__main__":
    main()
