import numpy as np
import pytest

from src.ead import annuity_payment, check_projection, independent_projection, project


def test_zero_rate():
    r = project([100], [0], [25], [4])
    np.testing.assert_array_equal(r["begin"], [[100, 75, 50, 25]])
    np.testing.assert_array_equal(r["after_regular"], [[75, 50, 25, 0]])
    np.testing.assert_array_equal(r["discount"], [[1, 1, 1, 1]])


def test_positive_rate():
    r = project([1000], [12], [100], [2])
    np.testing.assert_allclose(r["begin"], [[1000, 910]])
    np.testing.assert_allclose(r["after_regular"], [[910, 819.1]])
    np.testing.assert_allclose(r["discount"], [[1 / 1.01, 1 / 1.01**2]])


def test_residual_retained():
    r = project([100], [0], [20], [2])
    np.testing.assert_array_equal(r["terminal_residual"], [[0, 60]])
    assert r["regular_principal"].sum() + r["terminal_residual"].sum() == 100


def test_no_negative_amortisation():
    r = project([1000], [24], [10], [3])
    np.testing.assert_array_equal(r["begin"], [[1000, 1000, 1000]])
    assert r["terminal_residual"].sum() == 1000
    assert r["regular_principal"].sum() == 0


def test_early_payoff():
    r = project([100], [0], [70], [4])
    np.testing.assert_array_equal(r["begin"], [[100, 30, 0, 0]])
    np.testing.assert_array_equal(r["no_amortisation"], [[100, 100, 100, 100]])
    assert r["terminal_residual"].sum() == 0


def test_variable_horizons():
    r = project([100, 120], [0, 0], [10, 30], [1, 4])
    for x in r.values():
        np.testing.assert_array_equal(x[0, 1:], 0)


@pytest.mark.parametrize("rate", [0, 12, 35])
def test_recast_amortises(rate):
    p, n = np.array([1000.0]), np.array([36])
    payment = annuity_payment(p, np.array([rate / 1200]), n)
    r = project(p, [rate], payment, n)
    assert r["terminal_residual"].sum() < 1e-8
    np.testing.assert_allclose(r["begin"], r["recast_begin"], atol=1e-8)


@pytest.mark.parametrize(
    "p, rate, pay, n",
    [
        (0, 10, 20, 12),
        (-1, 10, 20, 12),
        (100, -1, 20, 12),
        (100, 10, 0, 12),
        (100, 10, 20, 0),
        (100, 10, 20, 61),
        (100, 10, 20, 1.5),
        (100, np.nan, 20, 12),
    ],
)
def test_invalid_input(p, rate, pay, n):
    with pytest.raises(ValueError):
        project([p], [rate], [pay], [n])


def test_shape():
    with pytest.raises(ValueError):
        project([100, 200], [10], [20], [12])


def test_independent_reconstruction():
    rng = np.random.default_rng(19)
    p = rng.uniform(1, 40000, 2000)
    rate = rng.uniform(0, 35, 2000)
    rate[:20] = 0
    pay = rng.uniform(1, 1500, 2000)
    n = rng.integers(1, 61, 2000)
    a = project(p, rate, pay, n)
    b = independent_projection(p, rate, pay, n)
    assert check_projection(p, n, a, b) < 1e-7


def test_independent_detects_changed_schedule():
    a = project([100], [10], [20], [4])
    b = independent_projection([100], [10], [20], [4])
    a["begin"][0, 1] += 1
    with pytest.raises(AssertionError):
        check_projection(np.array([100]), np.array([4]), a, b)


def test_empty_projection():
    assert project([], [], [], [])["begin"].shape == (0, 0)
    assert independent_projection([], [], [], [])["begin"].shape == (0, 0)
