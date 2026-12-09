"""Dataset-free demonstration of the actual ECL and SICR calculation kernels."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.ead import annuity_payment
from src.ecl import FIELDS, RESCORE, SCENARIOS, VARIANTS, calculate, masses, reports
from src.independent import rebuild
from src.macro_scenarios import WEIGHTS
from src.pd_lifetime_core import AGE_BANDS
from src.sicr import RULES, allocate


def inputs():
    """Hand-authored cases and illustrative parameters, not fitted historical data."""
    tab = pd.DataFrame(
        {
            "id": [f"SYN-{i:03d}" for i in range(1, 9)],
            "loan_status": [
                "Current",
                "Late (31-120 days)",
                "Current",
                "Current",
                "In Grace Period",
                "Current",
                "Default",
                "Current",
            ],
            "grade": list("ABCDCEGF"),
            "term_months": [36, 60, 36, 60, 36, 36, 60, 36],
            "reporting_age_months": [6, 30, 29, 12, 18, 33, 24, 36],
            "principal_cents": [
                1200000,
                1800000,
                300000,
                2200000,
                800000,
                90000,
                500000,
                100000,
            ],
            "score_status": ["within_contract"] * 6
            + ["observed_default", "maturity_exception"],
            "annual_rate_pct": [8.0, 18.0, 12.0, 16.0, 0.0, 10.0, 22.0, 14.0],
            "fico_eligible": [True, True, True, True, False, True, False, False],
        }
    )
    tab["remaining_months"] = (tab.term_months - tab.reporting_age_months).clip(lower=0)
    active = tab.score_status.eq("within_contract").to_numpy()
    eligible = tab.fico_eligible.to_numpy()
    a = tab.loc[active]
    p = a.principal_cents.to_numpy() / 100
    rate = a.annual_rate_pct.to_numpy() / 1200
    rem = a.remaining_months.to_numpy()
    term = a.term_months.to_numpy()
    age = a.reporting_age_months.to_numpy()
    pay = annuity_payment(p, rate, rem) * np.array([1.0, 0.8, 1.0, 1.0, 1.0, 2.0])
    tab["installment"] = 100.0
    tab.loc[active, "installment"] = pay
    raw = np.full((len(tab), 2), np.nan)
    raw[active] = [
        [-5.4, -4.3],
        [-4.3, -4.5],
        [-4.9, -4.1],
        [-5.6, -4.8],
        [-5.1, -4.2],
        [-4.7, -4.0],
    ]
    new = raw.copy()
    new[active, 0] += np.array([-0.3, 0.5, 0.0, 1.2, 0.0, 0.0])
    new[~eligible] = np.nan
    for j, col in enumerate(RESCORE):
        tab[col] = new[:, j]
    theta = np.array([0.1, -0.05, 1.02, 0.98])
    base = np.array([[0.002 * lo, -0.003 * lo] for _, lo, _ in AGE_BANDS])
    alpha = base * theta[2:] + theta[:2]
    gaps = {s: np.full(60, g) for s, g in zip(SCENARIOS, [0.0, 2.0, -6.0], strict=True)}
    shifts = {s: -0.03 * g for s, g in gaps.items()}
    ref = pd.DataFrame(index=tab.index)
    res = {}
    for s in SCENARIOS:
        md, surv = masses(raw[active] * theta[2:], alpha, term, age, shifts[s])
        for field, v in zip(FIELDS, [md[:, :12].sum(1), md.sum(1), surv], strict=True):
            ref.loc[active, f"{s}__{field}"] = v
        updated = np.where(eligible[active, None], new[active], raw[active])
        md, _ = masses(updated * theta[2:], alpha, term, age, shifts[s])
        res[s] = np.column_stack((md[:, :12].sum(1), md.sum(1)))
    tab.loc[active, "rescored_baseline_pd_remaining"] = res["baseline"][:, 1]
    weighted = sum(WEIGHTS[s] * res[s] for s in SCENARIOS)
    tab.loc[active, "rescored_weighted_pd_12m"] = weighted[:, 0]
    tab.loc[active, "rescored_weighted_pd_remaining"] = weighted[:, 1]
    cols = [
        "rescored_baseline_pd_remaining",
        "rescored_weighted_pd_12m",
        "rescored_weighted_pd_remaining",
    ]
    tab.loc[~eligible, cols] = np.nan
    for policy, rule in RULES.items():
        stage, reason, _ = allocate(
            tab.loan_status.to_numpy(),
            tab.score_status.to_numpy(),
            ref.baseline__pd_remaining.to_numpy(),
            tab.rescored_weighted_pd_remaining.to_numpy(),
            eligible,
            rule,
        )
        tab[f"stage_{policy}"] = stage
        if policy == "central":
            tab["central_reason"] = reason
    lookup = np.full((2, 61, 2), np.nan)
    for (t, lo, hi), coef in zip(AGE_BANDS, base, strict=True):
        lookup[int(t == 60), lo : hi + 1] = coef
    rates = {"unrecovered": 0.10, "scheduled": 0.11}
    age_rr = np.array([0.08, 0.10, 0.12])
    return (tab, raw, ref, alpha, theta, shifts, rates, age_rr), lookup, gaps


def run_demo():
    args, lookup, gaps = inputs()
    tab, raw, _, _, theta, _, rates, age_rr = args
    result = calculate(*args)
    other, _ = rebuild(
        tab,
        raw,
        lookup,
        theta,
        np.array([0.1, -0.05, 1.0, 1.0]),
        gaps,
        rates["unrecovered"],
        rates["scheduled"],
        age_rr,
    )
    fields = list(other.columns)
    np.testing.assert_allclose(result[fields], other[fields], rtol=0, atol=1e-7)
    scope, segments, sensitivity, risk = reports(result)
    total = float(result.weighted__total.sum())
    summary = {
        "dataset": "hand_authored_synthetic_not_historical",
        "records": len(result),
        "principal_usd": int(result.principal_cents.sum()) / 100,
        "ecl_usd": total,
        "coverage_pct": 100 * total / (result.principal_cents.sum() / 100),
        "financial_fields_reconstructed": len(fields),
        "max_absolute_error_usd": float(
            np.abs(result[fields] - other[fields]).to_numpy().max()
        ),
        "specifications": 1 + len(VARIANTS),
        "production_approval": False,
    }
    result = result.assign(central_reason=tab.central_reason)
    return summary, {
        "synthetic_loans.csv": tab,
        "synthetic_ecl.csv": result,
        "synthetic_scope.csv": scope,
        "synthetic_segments.csv": segments,
        "synthetic_sensitivity.csv": sensitivity,
        "synthetic_risk_ead.csv": risk,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New output directory (optional)")
    args = parser.parse_args()
    summary, tables = run_demo()
    print(json.dumps(summary, indent=2))
    print(
        tables["synthetic_ecl.csv"][
            [
                "id",
                "stage_central",
                "central_reason",
                "principal_cents",
                "weighted__total",
            ]
        ].to_string(index=False)
    )
    print("PASS: synthetic SICR, ECL and independent financial reconstruction")
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
        for name, table in tables.items():
            table.to_csv(args.output / name, index=False)
        (args.output / "synthetic_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
