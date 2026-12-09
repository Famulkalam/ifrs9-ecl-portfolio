"""Separate numerical reconstruction: closed-form balances and direct discounted cash shortfalls."""

import numpy as np
import pandas as pd

WEIGHTS = {"baseline": 0.4, "upside": 0.3, "downside": 0.3}


ADVERSE = {"baseline": 0.2, "upside": 0.2, "downside": 0.6}


POLICIES = (
    "central",
    "lower_threshold",
    "higher_threshold",
    "late_bucket_stage3",
    "maturity_stage3",
    "early_delinquency_stage2",
    "combined_conservative",
)


RESCORE = ["rescored_raw_default_logit", "rescored_raw_repayment_logit"]


PARTS = ("ordinary", "terminal", "exception", "total")


EXTRA = (
    "raw_pd",
    "intercept_pd",
    "half_macro",
    "double_macro",
    "default_odds_125",
    "joint_adverse",
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def monthly_masses(raw, lookup, theta, term, age, gaps, strength=0.03, odds=1.0):
    """Vectorised three-state softmax and cumulative product, no production scorer."""
    n = term - age
    t = np.arange(1, int(n.max(initial=0)) + 1)
    mask = t[None, :] <= n[:, None]
    attained = np.minimum(age[:, None] + t, term[:, None])
    z = (raw[:, None, :] + lookup[(term == 60).astype(int)[:, None], attained]) * theta[
        2:
    ] + theta[:2]
    z[:, :, 0] += (-strength * gaps[: len(t)] + np.log(odds))[None, :]
    z = np.concatenate((np.zeros((*z.shape[:2], 1)), z), axis=2)
    e = np.exp(z - z.max(axis=2, keepdims=True))
    q = e / e.sum(axis=2, keepdims=True)
    stay = np.where(mask, q[:, :, 0], 1.0)
    end = np.cumprod(stay, axis=1)
    previous = np.concatenate((np.ones((len(n), 1)), end), axis=1)[:, : len(t)]
    md = np.where(mask, previous * q[:, :, 1], 0.0)
    mr = np.where(mask, previous * q[:, :, 2], 0.0)
    survival = end[:, -1] if len(t) else np.ones(len(n))
    np.testing.assert_allclose(
        md.sum(axis=1) + mr.sum(axis=1) + survival, 1.0, rtol=0, atol=1e-12
    )
    return md, survival


def schedules(p, r, pay, n):
    """Closed form principal paths, independently expressed as annuity balances."""
    t = np.arange(1, int(n.max(initial=0)) + 1)
    mask = t <= n[:, None]
    x = p[:, None]
    rate = r[:, None]
    log = np.log1p(rate)
    effective = np.maximum(pay, p * r)[:, None]
    annuity = np.divide(p * r, -np.expm1(-n * np.log1p(r)), out=p / n, where=r != 0)[
        :, None
    ]

    def bal(k, payment):
        g = np.expm1(log * k)
        factor = np.divide(
            g,
            rate,
            out=np.broadcast_to(k, g.shape).astype(float).copy(),
            where=rate != 0,
        )
        return np.where(mask, np.clip(x - (payment - x * rate) * factor, 0, x), 0.0)

    begin = bal(t - 1, effective)
    after = bal(t, effective)
    tail = np.where(t == n[:, None], after, 0.0).sum(axis=1)
    return (
        {
            "begin": begin,
            "after": after,
            "recast": bal(t - 1, annuity),
            "constant": np.where(mask, x, 0.0),
        },
        tail,
        t,
    )


def cash_loss(p, r, t, rr, delay):
    """Direct reporting-date cash shortfall: exposure PV minus recovery PV."""
    return p * np.exp(-t * np.log1p(r)) - p * rr * np.exp(-(t + delay) * np.log1p(r))


def rebuild(tab, raw, lookup, theta, intercept, gaps, rr, scheduled_rr, age_rr):
    p = tab.principal_cents.to_numpy(dtype=float) / 100
    r = tab.annual_rate_pct.to_numpy(dtype=float) / 1200
    stage = tab.stage_central.to_numpy(dtype=int)
    scope = tab.score_status.to_numpy()
    ix = np.flatnonzero(scope == "within_contract")
    a = tab.iloc[ix]
    term = a.term_months.to_numpy(dtype=int)
    age = a.reporting_age_months.to_numpy(dtype=int)
    n = term - age
    pay = a.installment.to_numpy(dtype=float)
    paths, tail, t = schedules(p[ix], r[ix], pay, n)
    new = a[RESCORE].to_numpy(dtype=float, copy=True)
    eligible = a.fico_eligible.to_numpy(dtype=bool)
    require(
        np.isfinite(new[eligible]).all() and np.isnan(new[~eligible]).all(),
        "FICO input mismatch",
    )
    new[~eligible] = raw[ix][~eligible]
    age_rates = np.asarray(age_rr)[np.digitize(age[:, None] + t, [13, 25])]
    tail_rates = np.asarray(age_rr)[np.digitize(term, [13, 25])]
    report_rates = np.asarray(age_rr)[
        np.digitize(tab.reporting_age_months.to_numpy(), [13, 25])
    ]
    maturity = scope == "maturity_exception"
    result = {}
    extra = {name: np.zeros(len(tab)) for name in EXTRA}

    def components(
        md,
        survival,
        policy=stage,
        path="begin",
        recovery=rr,
        delay=12,
        tail_recovery=None,
        workout_recovery=None,
        tail_mode="central",
        maturity_mode="central",
    ):
        h = policy[ix]
        eligible_horizon = (h[:, None] == 2) | ((h[:, None] == 1) & (t <= 12))
        ordinary = np.zeros(len(tab))
        ordinary[ix] = (
            md
            * cash_loss(paths[path], r[ix, None], t, recovery, delay)
            * eligible_horizon
        ).sum(axis=1)
        terminal = np.zeros(len(tab))
        if tail_mode != "zero" and path != "recast":
            recovery_tail = recovery if tail_recovery is None else tail_recovery
            if tail_mode == "full":
                recovery_tail = 0.0
            terminal[ix] = (
                survival
                * cash_loss(tail, r[ix], n, recovery_tail, delay)
                * ((h == 2) | ((h == 1) & (n <= 12)))
            )
        workout = (scope != "within_contract") | (policy == 3)
        exception = np.where(
            workout,
            cash_loss(
                p,
                r,
                0,
                recovery if workout_recovery is None else workout_recovery,
                delay,
            ),
            0.0,
        )
        if maturity_mode == "zero":
            exception[maturity] = 0.0
        if maturity_mode == "full":
            exception[maturity] = p[maturity]
        return np.column_stack(
            (ordinary, terminal, exception, ordinary + terminal + exception)
        )

    def add(name, values, weight):
        if name not in result:
            result[name] = np.zeros(len(tab))
        result[name] += weight * values

    for s, weight in WEIGHTS.items():
        md, surv = monthly_masses(raw[ix], lookup, theta, term, age, gaps[s])
        central = components(md, surv)
        for j, part in enumerate(PARTS):
            result[f"{s}__{part}"] = central[:, j]
            add(f"weighted__{part}", central[:, j], weight)
        risk = np.zeros(len(tab))
        horizon = (stage[ix, None] == 2) | ((stage[ix, None] == 1) & (t <= 12))
        risk[ix] = (
            md * paths["begin"] * np.exp(-t * np.log1p(r[ix, None])) * horizon
        ).sum(axis=1)
        result[f"{s}__risk_ead"] = risk
        add("adverse_weights", central[:, 3], ADVERSE[s])
        for name, path in [
            ("after_payment", "after"),
            ("recast", "recast"),
            ("constant_ead", "constant"),
        ]:
            add(name, components(md, surv, path=path)[:, 3], weight)
        for delay in (0, 6, 24):
            add(
                f"recovery_delay_{delay}",
                components(md, surv, delay=delay)[:, 3],
                weight,
            )
        stress_rr = rr * {"baseline": 1.0, "upside": 1.25, "downside": 0.5}[s]
        add("scheduled_lgd", components(md, surv, recovery=scheduled_rr)[:, 3], weight)
        add("recovery_stress", components(md, surv, recovery=stress_rr)[:, 3], weight)
        add(
            "age_lgd",
            components(
                md,
                surv,
                recovery=age_rates,
                tail_recovery=tail_rates,
                workout_recovery=report_rates,
            )[:, 3],
            weight,
        )
        for mode in ("zero", "full"):
            add(f"terminal_{mode}", components(md, surv, tail_mode=mode)[:, 3], weight)
            add(
                f"maturity_{mode}",
                components(md, surv, maturity_mode=mode)[:, 3],
                weight,
            )
        for policy in POLICIES[1:]:
            add(
                f"policy_{policy}",
                components(md, surv, policy=tab[f"stage_{policy}"].to_numpy(dtype=int))[
                    :, 3
                ],
                weight,
            )
        dm, sm = monthly_masses(new, lookup, theta, term, age, gaps[s])
        add("fico_rescore", components(dm, sm)[:, 3], weight)
        for name, th, strength, odds in [
            ("raw_pd", np.array([0.0, 0.0, 1.0, 1.0]), 0.03, 1.0),
            ("intercept_pd", intercept, 0.03, 1.0),
            ("half_macro", theta, 0.015, 1.0),
            ("double_macro", theta, 0.06, 1.0),
            ("default_odds_125", theta, 0.03, 1.25),
        ]:
            dm, sm = monthly_masses(
                raw[ix], lookup, th, term, age, gaps[s], strength, odds
            )
            extra[name] += weight * components(dm, sm)[:, 3]
            if name == "double_macro":
                extra["joint_adverse"] += (
                    ADVERSE[s]
                    * components(
                        dm,
                        sm,
                        policy=tab.stage_combined_conservative.to_numpy(dtype=int),
                        recovery=stress_rr,
                        delay=24,
                    )[:, 3]
                )
    for name, vals in {**result, **extra}.items():
        require(
            np.isfinite(vals).all()
            and (vals >= -1e-7).all()
            and (vals <= p + 1e-7).all(),
            f"Loss bounds: {name}",
        )
    return pd.DataFrame(result), pd.DataFrame(extra)
