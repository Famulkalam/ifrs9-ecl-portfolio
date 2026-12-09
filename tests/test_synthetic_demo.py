import numpy as np

from src.synthetic_demo import inputs, run_demo


def test_demo_reconstruction():
    summary, tables = run_demo()
    assert summary["records"] == 8
    assert summary["financial_fields_reconstructed"] == 40
    assert summary["specifications"] == 22
    assert summary["max_absolute_error_usd"] < 1e-7
    assert summary["production_approval"] is False
    assert len(tables["synthetic_ecl.csv"]) == 8


def test_demo_stage_and_exception_coverage():
    args, _, _ = inputs()
    tab = args[0]
    assert set(tab.stage_central) == {1, 2, 3}
    assert tab.loc[1, "stage_late_bucket_stage3"] == 3
    assert tab.loc[3, "central_reason"] == "quantitative_sicr"
    assert tab.loc[4, "central_reason"] == "missing_fico_conservative"
    _, tables = run_demo()
    result = tables["synthetic_ecl.csv"]
    assert result.loc[6:, "weighted__ordinary"].eq(0).all()
    assert result.loc[6:, "weighted__exception"].gt(0).all()
    assert result.loc[0, "weighted__terminal"] == 0
    assert result.loc[1, "weighted__terminal"] > 0
    assert np.isfinite(result.weighted__total).all()
    assert (result.weighted__total <= result.principal_cents / 100).all()
