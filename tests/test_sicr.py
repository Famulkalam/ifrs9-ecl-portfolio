import numpy as np
import pytest

from src.sicr import RULES, allocate


def classify(
    status="Current",
    scope="within_contract",
    reference=0.02,
    current=0.03,
    eligible=True,
    policy="central",
):
    stage, reason, quant = allocate(
        [status], [scope], [reference], [current], [eligible], RULES[policy]
    )
    return stage[0], reason[0], quant[0]


@pytest.mark.parametrize(
    "ref,current,expected",
    [
        (0.02, 0.04, 2),
        (0.002, 0.004, 1),
        (0.10, 0.19, 1),
        (0.05, 0.04, 1),
        (0.0, 0.006, 2),
    ],
)
def test_joint_thresholds(ref, current, expected):
    assert classify(reference=ref, current=current)[0] == expected


@pytest.mark.parametrize(
    "status,scope,eligible,policy,expected",
    [
        ("Default", "observed_default", False, "central", 3),
        ("Late (31-120 days)", "within_contract", True, "central", 2),
        ("Late (31-120 days)", "within_contract", True, "late_bucket_stage3", 3),
        ("Current", "maturity_exception", True, "central", 2),
        ("Current", "maturity_exception", True, "maturity_stage3", 3),
        ("Current", "within_contract", False, "central", 2),
        ("Late (16-30 days)", "within_contract", True, "central", 1),
        ("Late (16-30 days)", "within_contract", True, "early_delinquency_stage2", 2),
        ("In Grace Period", "within_contract", True, "early_delinquency_stage2", 2),
    ],
)
def test_policy_precedence(status, scope, eligible, policy, expected):
    assert classify(status, scope, eligible=eligible, policy=policy)[0] == expected


def test_missing_and_exception_pd_not_required():
    assert classify(eligible=False, reference=np.nan, current=np.nan)[0] == 2
    assert (
        classify(scope="maturity_exception", reference=np.nan, current=np.nan)[0] == 2
    )
    with pytest.raises(ValueError, match="Invalid quantitative PD"):
        classify(current=np.nan)


def test_default_scope_validation():
    with pytest.raises(ValueError, match="Default scope mismatch"):
        classify(status="Default")


def test_threshold_sensitivity():
    assert classify(reference=0.02, current=0.035, policy="lower_threshold")[0] == 2
    assert classify(reference=0.02, current=0.035, policy="central")[0] == 1
    assert classify(reference=0.02, current=0.045, policy="central")[0] == 2
    assert classify(reference=0.02, current=0.045, policy="higher_threshold")[0] == 1
