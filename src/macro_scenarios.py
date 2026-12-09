"""Scenario-conditioned competing-risk probabilities using supplied logits."""

import numpy as np

from src.pd_lifetime_core import AGE_BANDS

WEIGHTS = {"baseline": 0.4, "upside": 0.3, "downside": 0.3}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def iter_scenario_curve(logits, alpha, term, age, shift):
    """Yield future month, row indices, marginal default/repayment and survival.

    Inputs are already jointly calibrated. Survival is conditional on reporting date.
    No probabilities are generated beyond nominal maturity.
    """
    logits, alpha, term, age, shift = [
        np.asarray(x) for x in (logits, alpha, term, age, shift)
    ]
    n = len(term)
    check(
        logits.shape == (n, 2)
        and alpha.shape == (len(AGE_BANDS), 2)
        and age.shape == (n,)
        and term.shape == (n,)
        and shift.shape == (60,),
        "Curve shape",
    )
    check(
        all(np.isfinite(x).all() for x in (logits, alpha, term, age, shift)),
        "Nonfinite curve inputs",
    )
    check(
        np.isin(term, [36, 60]).all()
        and (age >= 0).all()
        and (age < term).all()
        and (age == np.floor(age)).all(),
        "Invalid term/age",
    )
    age = age.astype(int)
    remaining = term - age
    bands = np.full((2, 61), -1, dtype=int)
    for b, (j, lo, hi) in enumerate(AGE_BANDS):
        bands[int(j == 60), lo : hi + 1] = b
    survival = np.ones(n)
    for k in range(1, int(remaining.max(initial=0)) + 1):
        idx = np.flatnonzero(remaining >= k)
        band = bands[(term[idx] == 60).astype(int), age[idx] + k]
        check((band >= 0).all(), "Missing age band")
        z = logits[idx] + alpha[band]
        z[:, 0] += shift[k - 1]
        denom = np.logaddexp(0.0, np.logaddexp(z[:, 0], z[:, 1]))
        pd_m = survival[idx] * np.exp(z[:, 0] - denom)
        pr_m = survival[idx] * np.exp(z[:, 1] - denom)
        survival[idx] *= np.exp(-denom)
        yield k, idx, pd_m, pr_m, survival[idx].copy()
