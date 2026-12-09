import numpy as np
import pytest
from test_ecl import fixture

from src.ecl import calculate
from src.independent import cash_loss, monthly_masses, rebuild, schedules
from src.pd_lifetime_core import AGE_BANDS


def test_direct_cash_loss():
    assert cash_loss(1000.0, 0.01, 5, 0.1, 12) == pytest.approx(
        1000 / 1.01**5 - 100 / 1.01**17
    )


def test_vectorised_masses():
    md, surv = monthly_masses(
        np.zeros((1, 2)),
        np.zeros((2, 61, 2)),
        np.array([0.0, 0.0, 1.0, 1.0]),
        np.array([36]),
        np.array([34]),
        np.zeros(60),
    )
    np.testing.assert_allclose(md, [[1 / 3, 1 / 9]])
    np.testing.assert_allclose(surv, [1 / 9])


def test_schedule_zero_rate():
    path, tail, _ = schedules(
        np.array([100.0]), np.array([0.0]), np.array([30.0]), np.array([3])
    )
    np.testing.assert_allclose(path["begin"], [[100.0, 70.0, 40.0]])
    np.testing.assert_allclose(tail, [10.0])


@pytest.mark.parametrize("subset", [slice(None), slice(0, 1), slice(3, 5)])
def test_independent_reconstruction(subset):
    args = list(fixture())
    args[0] = args[0].iloc[subset].reset_index(drop=True)
    args[1] = args[1][subset]
    args[2] = args[2].iloc[subset].reset_index(drop=True)
    tab, raw, _, alpha, theta, shifts, rates, age_rates = args
    lookup = np.full((2, 61, 2), np.nan)
    for (term, lo, hi), a in zip(AGE_BANDS, alpha, strict=True):
        lookup[int(term == 60), lo : hi + 1] = a
    a = calculate(*args)
    x, extra = rebuild(
        tab,
        raw,
        lookup,
        theta,
        theta,
        {s: -v / 0.03 for s, v in shifts.items()},
        rates["unrecovered"],
        rates["scheduled"],
        age_rates,
    )
    assert len(x.columns) == 40
    for col in x:
        np.testing.assert_allclose(x[col], a[col], rtol=0, atol=1e-9, err_msg=col)
    np.testing.assert_allclose(extra.raw_pd, x.weighted__total)
    np.testing.assert_allclose(extra.intercept_pd, x.weighted__total)


def test_varied_contracts_and_nonzero_calibration():
    from src.ecl import FIELDS, masses
    from src.macro_scenarios import WEIGHTS

    args = list(fixture())
    tab, raw, ref, alpha, _, shifts, rates, age_rates = args
    rng = np.random.default_rng(12)
    raw[:3] = rng.normal(-3, 0.6, (3, 2))
    alpha[:] = rng.normal(0, 0.3, alpha.shape)
    theta = np.array([0.4, -0.15, 1.04, 0.95])
    tab["annual_rate_pct"] = [0.0, 21.0, 8.0, 15.0, 18.0]
    tab["installment"] = [30.0, 210.0, 15.0, 50.0, 40.0]
    tab.loc[1, "rescored_raw_default_logit"] = raw[1, 0] + 0.8
    tab.loc[0, "rescored_raw_default_logit"] = raw[0, 0] - 0.2
    tab.loc[:1, "rescored_raw_repayment_logit"] = raw[:2, 1]
    new = tab.loc[
        :2, ["rescored_raw_default_logit", "rescored_raw_repayment_logit"]
    ].to_numpy()
    new[2] = raw[2]
    calibrated = alpha * theta[2:] + theta[:2]
    mix = np.zeros((3, 2))
    for s, w in WEIGHTS.items():
        md, sv = masses(
            raw[:3] * theta[2:],
            calibrated,
            np.array([36] * 3),
            np.array([22, 34, 34]),
            shifts[s],
        )
        for f, value in zip(FIELDS, [md[:, :12].sum(1), md.sum(1), sv], strict=True):
            ref[f"{s}__{f}"] = np.r_[value, np.nan, np.nan]
        md2, _ = masses(
            new * theta[2:],
            calibrated,
            np.array([36] * 3),
            np.array([22, 34, 34]),
            shifts[s],
        )
        if s == "baseline":
            tab["rescored_baseline_pd_remaining"] = np.r_[
                md2.sum(1)[:2], np.nan, np.nan, np.nan
            ]
        mix += w * np.column_stack((md2[:, :12].sum(1), md2.sum(1)))
    for j, f in enumerate(["pd_12m", "pd_remaining"]):
        tab[f"rescored_weighted_{f}"] = np.r_[mix[:2, j], np.nan, np.nan, np.nan]
    lookup = np.full((2, 61, 2), np.nan)
    for (term, lo, hi), a in zip(AGE_BANDS, alpha, strict=True):
        lookup[int(term == 60), lo : hi + 1] = a
    expected = calculate(tab, raw, ref, calibrated, theta, shifts, rates, age_rates)
    actual, _ = rebuild(
        tab,
        raw,
        lookup,
        theta,
        np.array([0.2, 0.1, 1.0, 1.0]),
        {s: -v / 0.03 for s, v in shifts.items()},
        rates["unrecovered"],
        rates["scheduled"],
        age_rates,
    )
    for col in actual:
        np.testing.assert_allclose(
            actual[col], expected[col], rtol=0, atol=1e-9, err_msg=col
        )
