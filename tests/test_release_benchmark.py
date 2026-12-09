import numpy as np
import pytest

from src.synthetic_demo import run_demo


def test_fictional_benchmark_and_scenario_reconciliation():
    summary, tables = run_demo()
    assert summary["principal_usd"] == 69900
    assert summary["ecl_usd"] == pytest.approx(12741.875973822553, abs=1e-7, rel=0)
    tab = tables["synthetic_ecl.csv"]
    np.testing.assert_allclose(
        tab.weighted__total,
        0.4 * tab.baseline__total + 0.3 * tab.upside__total + 0.3 * tab.downside__total,
        rtol=0,
        atol=1e-7,
    )
    assert tab.id.is_unique
    assert summary["financial_fields_reconstructed"] * summary["records"] == 320


def test_all_variants_reconcile_to_fictional_population():
    _, tables = run_demo()
    for _, rows in tables["synthetic_sensitivity.csv"].groupby("variant"):
        assert rows.records.sum() == 8
        assert rows.principal_cents.sum() == 6990000
        assert (rows.ecl_usd >= 0).all()
        assert (rows.ecl_usd <= rows.principal_cents / 100 + 1e-7).all()
