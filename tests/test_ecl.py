import numpy as np
import pandas as pd
import pytest

from src.ead import META
from src.ecl import (
    FIELDS,
    RESCORE,
    SCENARIOS,
    VARIANTS,
    calculate,
    choose_stage,
    horizon_sums,
    masses,
    recovery_lgd,
    reports,
)
from src.macro_scenarios import WEIGHTS
from src.pd_lifetime_core import AGE_BANDS
from src.sicr import RULES


@pytest.mark.parametrize("delay", [0, 6, 12, 24])
def test_recovery_discount(delay):
    assert recovery_lgd(0.1, 0.01, delay) == pytest.approx(1 - 0.1 / 1.01**delay)


@pytest.mark.parametrize(
    "rr,rate,delay",
    [(-0.1, 0.01, 12), (1.1, 0.01, 12), (0.1, -0.01, 12), (0.1, 0.01, -1)],
)
def test_invalid_discount(rr, rate, delay):
    with pytest.raises(ValueError):
        recovery_lgd(rr, rate, delay)


def test_marginal_default_and_terminal_disjoint():
    md = np.array([[0.1, 0.2]])
    h = horizon_sums(
        md,
        np.array([[100.0, 80.0]]),
        0.9,
        np.array([50.0]),
        np.array([0.4]),
        np.array([2]),
        0.9,
    )
    np.testing.assert_allclose(h, [[23.4, 23.4, 18, 18]])


def test_horizon():
    h = horizon_sums(
        np.ones((1, 13)) * 0.01,
        np.ones((1, 13)) * 100,
        0.9,
        np.array([50.0]),
        np.array([0.5]),
        np.array([13]),
        0.9,
    )
    np.testing.assert_allclose(h, [[10.8, 11.7, 0, 22.5]])


def test_stage_override_and_exceptions():
    x = choose_stage(
        [1, 2, 3, 2, 3],
        ["within_contract"] * 3 + ["maturity_exception", "observed_default"],
        np.tile([10.0, 20.0, 1.0, 2.0], (5, 1)),
        np.full(5, 90.0),
    )
    np.testing.assert_array_equal(
        x,
        [
            [10, 1, 0, 11],
            [20, 2, 0, 22],
            [0, 0, 90, 90],
            [0, 0, 90, 90],
            [0, 0, 90, 90],
        ],
    )


def test_observed_default_cannot_be_stage2():
    with pytest.raises(ValueError):
        choose_stage([2], ["observed_default"], np.zeros((1, 4)), [90.0])


def test_masses_analytic():
    z = np.zeros((1, 2))
    alpha = np.zeros((len(AGE_BANDS), 2))
    md, s = masses(z, alpha, np.array([36]), np.array([34]), np.zeros(60))
    np.testing.assert_allclose(md, [[1 / 3, 1 / 9]])
    np.testing.assert_allclose(s, [1 / 9])


def fixture():
    tab = pd.DataFrame(
        dict(
            id=["a", "b", "c", "d", "e"],
            loan_status=[
                "Current",
                "Late (31-120 days)",
                "Current",
                "Default",
                "Current",
            ],
            grade=["A", "B", "C", "D", "E"],
            term_months=[36, 36, 36, 36, 36],
            reporting_age_months=[22, 34, 34, 36, 36],
            remaining_months=[14, 2, 2, 0, 0],
            principal_cents=[100000, 100000, 100000, 100000, 100000],
            score_status=["within_contract"] * 3
            + ["observed_default", "maturity_exception"],
            stage_central=[1, 2, 2, 3, 2],
            annual_rate_pct=[12.0] * 5,
            installment=[100.0] * 5,
            fico_eligible=[True, True, False, False, False],
        )
    )
    for p in RULES:
        tab[f"stage_{p}"] = tab.stage_central
    tab.loc[1, "stage_late_bucket_stage3"] = 3
    raw = np.array(
        [[-3.0, -3.0], [-3.0, -3.0], [-3.0, -3.0], [np.nan, np.nan], [np.nan, np.nan]]
    )
    for i, col in enumerate(RESCORE):
        tab[col] = np.where(tab.fico_eligible, raw[:, i], np.nan)
    alpha = np.zeros((len(AGE_BANDS), 2))
    theta = np.array([0.0, 0.0, 1.0, 1.0])
    shifts = {
        s: np.full(60, v) for s, v in zip(SCENARIOS, [0.0, -0.1, 0.2], strict=True)
    }
    ref = pd.DataFrame(index=tab.index)
    for s in SCENARIOS:
        md, surv = masses(
            raw[:3], alpha, np.array([36] * 3), np.array([22, 34, 34]), shifts[s]
        )
        for f, v in zip(
            FIELDS, [md[:, :12].sum(axis=1), md.sum(axis=1), surv], strict=True
        ):
            ref[f"{s}__{f}"] = np.r_[v, np.nan, np.nan]
    tab["rescored_baseline_pd_remaining"] = ref["baseline__pd_remaining"].where(
        tab.fico_eligible
    )
    for f in ["pd_12m", "pd_remaining"]:
        tab[f"rescored_weighted_{f}"] = sum(
            WEIGHTS[s] * ref[f"{s}__{f}"] for s in SCENARIOS
        ).where(tab.fico_eligible)
    return (
        tab,
        raw,
        ref,
        alpha,
        theta,
        shifts,
        {"unrecovered": 0.1, "scheduled": 0.11},
        np.array([0.08, 0.1, 0.12]),
    )


def test_integrated_batch():
    a = calculate(*fixture())
    assert len(a) == 5
    assert set(VARIANTS).issubset(a.columns)
    assert set(META).issubset(a.columns)
    np.testing.assert_allclose(a["weighted__total"], a["fico_rescore"])
    np.testing.assert_allclose(
        a["weighted__total"],
        sum(a[f"weighted__{x}"] for x in ["ordinary", "terminal", "exception"]),
    )
    assert a.loc[0, "weighted__terminal"] == 0
    assert a.loc[1, "weighted__terminal"] > 0
    assert a.loc[1, "policy_late_bucket_stage3"] > a.loc[1, "weighted__total"]
    assert a.loc[3, "weighted__ordinary"] == 0
    assert a.loc[4, "maturity_zero"] == pytest.approx(0)
    assert a.loc[4, "maturity_full"] == pytest.approx(1000)
    assert (a["terminal_zero"] <= a["weighted__total"] + 1e-8).all()
    assert (a["terminal_full"] >= a["weighted__total"] - 1e-8).all()
    assert (a["recovery_delay_0"] <= a["weighted__total"] + 1e-8).all()
    assert (a["recovery_delay_24"] >= a["weighted__total"] - 1e-8).all()
    for name in VARIANTS:
        assert a[name].between(0, 1000).all()
    assert len(reports(a)) == 4


def test_exception_only():
    args = list(fixture())
    args[0] = args[0].iloc[3:].reset_index(drop=True)
    args[1] = args[1][3:]
    args[2] = args[2].iloc[3:].reset_index(drop=True)
    a = calculate(*args)
    assert a["weighted__ordinary"].eq(0).all()
    assert a["weighted__terminal"].eq(0).all()
    assert a["weighted__exception"].gt(0).all()


def test_direct_cash_shortfall_identity():
    # Discount exposure to default, and recoveries from default to their receipt.
    p, r, t, delay, rr = 1000.0, 0.01, 5, 12, 0.1
    factorised = p * recovery_lgd(rr, r, delay) / (1 + r) ** t
    direct = p / (1 + r) ** t - p * rr / (1 + r) ** (t + delay)
    assert factorised == pytest.approx(direct)


def test_batch_additivity():
    args = fixture()
    all_rows = calculate(*args)
    pieces = []
    for lo, hi in [(0, 1), (1, 3), (3, 5)]:
        x = list(args)
        x[0] = args[0].iloc[lo:hi].reset_index(drop=True)
        x[1] = args[1][lo:hi]
        x[2] = args[2].iloc[lo:hi].reset_index(drop=True)
        pieces.append(calculate(*x))
    pd.testing.assert_frame_equal(
        all_rows,
        pd.concat(pieces, ignore_index=True),
        check_exact=False,
        rtol=1e-12,
        atol=1e-10,
    )
