"""Principal-only contractual amortisation and an independent balance formula."""

import numpy as np

META = [
    "id",
    "loan_status",
    "grade",
    "term_months",
    "reporting_age_months",
    "remaining_months",
    "principal_cents",
    "score_status",
    "stage_central",
]


FIELDS = (
    "begin",
    "after_regular",
    "recast_begin",
    "no_amortisation",
    "discount",
    "regular_principal",
    "terminal_residual",
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate_inputs(principal, rate_pct, installment, remaining):
    p, rate, pay, n = (
        np.asarray(x, dtype=float)
        for x in (principal, rate_pct, installment, remaining)
    )
    require(
        p.ndim == 1 and all(x.shape == p.shape for x in (rate, pay, n)),
        "Expected equal-length vectors",
    )
    require(
        all(np.isfinite(x).all() for x in (p, rate, pay, n)),
        "Non-finite contract input",
    )
    require(
        (p > 0).all() and (rate >= 0).all() and (pay > 0).all(),
        "Invalid principal, rate or installment",
    )
    require(
        ((n >= 1) & (n <= 60) & (n == np.floor(n))).all(), "Invalid remaining horizon"
    )
    return p, rate / 1200, pay, n.astype(int)


def annuity_payment(p, r, n):
    """Payment that amortises current principal over remaining months."""
    denom = -np.expm1(-n * np.log1p(r))
    return np.divide(p * r, denom, out=p / n, where=r != 0)


def project(principal, rate_pct, installment, remaining):
    """Return monthly arrays for positive remaining horizons only; inactive cells are zero."""
    p, r, pay, n = validate_inputs(principal, rate_pct, installment, remaining)
    width = int(n.max()) if len(n) else 0
    result = {key: np.zeros((len(p), width)) for key in FIELDS}
    balance = p.copy()
    recast = p.copy()
    recast_pay = annuity_payment(p, r, n)
    for j in range(width):
        t = j + 1
        active = n >= t
        begin = np.where(active, balance, 0.0)
        recast_begin = np.where(active, recast, 0.0)
        paid = np.clip(pay - begin * r, 0, begin)
        end = begin - paid
        recast_end = recast_begin - np.clip(
            recast_pay - recast_begin * r, 0, recast_begin
        )
        # A residual after the last regular payment is reported, not silently written off.
        residual = np.where(n == t, end, 0.0)
        for key, value in zip(
            FIELDS,
            (
                begin,
                end,
                recast_begin,
                np.where(active, p, 0),
                np.where(active, np.exp(-t * np.log1p(r)), 0),
                paid,
                residual,
            ),
            strict=True,
        ):
            result[key][:, j] = value
        balance, recast = end, recast_end
    return result


def independent_projection(principal, rate_pct, installment, remaining):
    """Closed-form alternative to the recursive principal schedule."""
    p, r, pay, n = validate_inputs(principal, rate_pct, installment, remaining)
    p, r, pay, n = (x[:, None] for x in (p, r, pay, n))
    t = np.arange(1, int(n.max()) + 1) if len(n) else np.arange(0)
    active = t <= n
    # Under principal-only convention, a payment below interest does not increase principal.
    effective = np.maximum(pay, p * r)

    def balance(k, payment):
        growth_minus_one = np.expm1(k * np.log1p(r))
        factor = np.divide(
            growth_minus_one,
            r,
            out=np.broadcast_to(k, growth_minus_one.shape).astype(float).copy(),
            where=r != 0,
        )
        return np.clip(p + (p * r - payment) * factor, 0, p)

    begin = balance(t - 1, effective)
    end = balance(t, effective)
    recast = balance(t - 1, annuity_payment(p, r, n))
    vals = (
        begin,
        end,
        recast,
        np.broadcast_to(p, active.shape),
        np.exp(-t * np.log1p(r)),
        begin - end,
        np.where(t == n, end, 0),
    )
    return {
        key: np.where(active, val, 0) for key, val in zip(FIELDS, vals, strict=True)
    }


def check_projection(p, remaining, result, reference):
    max_error = 0.0
    for key in FIELDS:
        np.testing.assert_allclose(
            result[key], reference[key], rtol=1e-11, atol=1e-7, err_msg=key
        )
        max_error = max(
            max_error, float(np.max(np.abs(result[key] - reference[key]), initial=0))
        )
    if len(p):
        np.testing.assert_array_equal(result["begin"][:, 0], p)
        np.testing.assert_allclose(
            result["regular_principal"].sum(axis=1)
            + result["terminal_residual"].sum(axis=1),
            p,
            rtol=1e-12,
            atol=1e-7,
        )
        require(
            (result["begin"] >= 0).all()
            and (result["begin"] <= p[:, None] + 1e-8).all(),
            "Principal bounds",
        )
        active = np.arange(1, result["begin"].shape[1] + 1) <= remaining[:, None]
        require(
            ((result["discount"] > 0) == active).all()
            and (result["discount"] <= 1).all(),
            "Discount bounds",
        )
    return max_error
