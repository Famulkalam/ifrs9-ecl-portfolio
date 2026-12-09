"""Illustrative impairment-stage rules for fictional cases."""

import numpy as np

STATUS = (
    "Current",
    "In Grace Period",
    "Late (16-30 days)",
    "Late (31-120 days)",
    "Default",
)


SCOPE = ("within_contract", "observed_default", "maturity_exception")


RULES = {
    "central": (2.0, 0.005, False, False, False),
    "lower_threshold": (1.5, 0.0025, False, False, False),
    "higher_threshold": (3.0, 0.01, False, False, False),
    "late_bucket_stage3": (2.0, 0.005, True, False, False),
    "maturity_stage3": (2.0, 0.005, False, True, False),
    "early_delinquency_stage2": (2.0, 0.005, False, False, True),
    "combined_conservative": (1.5, 0.0025, True, True, True),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def allocate(status, scope, reference, current, eligible, rule):
    """Priority-based policy. Thresholds are assumptions, not IFRS prescriptions."""
    status, scope, reference, current, eligible = map(
        np.asarray, (status, scope, reference, current, eligible)
    )
    require(
        status.ndim == 1
        and all(x.shape == status.shape for x in (scope, reference, current, eligible)),
        "Allocation shape",
    )
    require(
        np.isin(status, STATUS).all() and np.isin(scope, list(SCOPE)).all(),
        "Unknown status/scope",
    )
    require(
        np.array_equal(status == "Default", scope == "observed_default"),
        "Default scope mismatch",
    )
    require(eligible.dtype == np.bool_, "Eligibility must be boolean")
    rel, absolute, late3, maturity3, early2 = rule
    require(
        np.isfinite([rel, absolute]).all() and rel > 1 and 0 < absolute < 1,
        "Invalid thresholds",
    )
    valid = (scope == "within_contract") & eligible
    for p in (reference, current):
        require(
            np.isfinite(p[valid]).all() and ((p[valid] >= 0) & (p[valid] <= 1)).all(),
            "Invalid quantitative PD",
        )
    quantitative = (
        valid & (current >= rel * reference) & (current - reference >= absolute)
    )
    late = status == "Late (31-120 days)"
    maturity = scope == "maturity_exception"
    early = np.isin(status, ["In Grace Period", "Late (16-30 days)"])
    conditions = [
        status == "Default",
        late & late3,
        maturity & maturity3,
        maturity,
        late,
        early & early2,
        (scope == "within_contract") & ~eligible,
        quantitative,
    ]
    stage = np.select(conditions, [3, 3, 3, 2, 2, 2, 2, 2], default=1).astype(np.int8)
    reason = np.select(
        conditions,
        [
            "observed_default",
            "ambiguous_late_stage3",
            "maturity_stage3_assumption",
            "maturity_stage2_exception",
            "over_30_day_bucket",
            "early_delinquency_override",
            "missing_fico_conservative",
            "quantitative_sicr",
        ],
        default="no_identified_sicr",
    )
    return stage, reason, quantitative
