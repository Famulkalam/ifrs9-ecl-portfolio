"""Scenario-weighted illustrative principal-only loss calculation."""

import numpy as np
import pandas as pd

from src.ead import META, project
from src.macro_scenarios import WEIGHTS, iter_scenario_curve
from src.sicr import RULES

RESCORE = ["rescored_raw_default_logit", "rescored_raw_repayment_logit"]


FIELDS = ["pd_12m", "pd_remaining", "survival_remaining"]


SCENARIOS = tuple(WEIGHTS)


VARIANTS = (
    "after_payment",
    "recast",
    "constant_ead",
    "recovery_delay_0",
    "recovery_delay_6",
    "recovery_delay_24",
    "scheduled_lgd",
    "age_lgd",
    "recovery_stress",
    "terminal_zero",
    "terminal_full",
    "maturity_zero",
    "maturity_full",
    "adverse_weights",
    "fico_rescore",
    *(f"policy_{p}" for p in RULES if p != "central"),
)


COMPONENTS = ("ordinary", "terminal", "exception", "total")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def recovery_lgd(rr, rate, delay):
    """Loss measured at default; rate is monthly nominal-rate proxy."""
    rr, rate = np.asarray(rr), np.asarray(rate)
    require(
        np.isfinite(rr).all() and ((rr >= 0) & (rr <= 1)).all(), "Invalid recovery rate"
    )
    require(
        np.isfinite(rate).all() and (rate >= 0).all() and delay >= 0,
        "Invalid discount inputs",
    )
    return 1 - rr * np.exp(-delay * np.log1p(rate))


def masses(logits, alpha, term, age, shift):
    """Materialise only one batch of marginal default masses."""
    rem = term - age
    md = np.zeros((len(term), int(rem.max(initial=0))))
    repay = np.zeros(len(term))
    survival = np.ones(len(term))
    for k, idx, d, r, s in iter_scenario_curve(logits, alpha, term, age, shift):
        md[idx, k - 1] = d
        repay[idx] += r
        survival[idx] = s
    np.testing.assert_allclose(md.sum(axis=1) + repay + survival, 1, rtol=0, atol=1e-12)
    return md, survival


def horizon_sums(md, discounted_ead, severity, terminal, survival, rem, terminal_lgd):
    """Stage 1 and Stage 2 ordinary and terminal components; not stage 3."""
    flow = md * discounted_ead * severity
    # A surviving residual is assigned a hypothetical default at nominal maturity.
    # This is disjoint from ordinary default and repayment events.
    tail = survival * terminal * terminal_lgd
    return np.column_stack(
        (flow[:, :12].sum(axis=1), flow.sum(axis=1), np.where(rem <= 12, tail, 0), tail)
    )


def choose_stage(stage, scope, sums, immediate):
    """Return ordinary, terminal, exception components for a fixed stage policy."""
    stage, scope = np.asarray(stage), np.asarray(scope)
    require(np.isin(stage, [1, 2, 3]).all(), "Unknown stage")
    require(
        np.isin(
            scope, ["within_contract", "maturity_exception", "observed_default"]
        ).all(),
        "Unknown scope",
    )
    require(
        (stage[scope == "observed_default"] == 3).all(), "Observed default not stage 3"
    )
    require((stage[scope == "maturity_exception"] >= 2).all(), "Maturity stage 1")
    projected = (scope == "within_contract") & (stage != 3)
    ordinary = np.where(projected, np.where(stage == 1, sums[:, 0], sums[:, 1]), 0)
    terminal = np.where(projected, np.where(stage == 1, sums[:, 2], sums[:, 3]), 0)
    exception = np.where(projected, 0, immediate)
    return np.column_stack(
        (ordinary, terminal, exception, ordinary + terminal + exception)
    )


def calculate(tab, raw, reference, alpha, theta, shifts, rates, age_rr):
    """All policies use the same scenario probabilities and immutable stage assignments."""
    n = len(tab)
    p = tab.principal_cents.to_numpy(dtype=float) / 100
    rate = tab.annual_rate_pct.to_numpy(dtype=float) / 1200
    stage = tab.stage_central.to_numpy(dtype=int)
    scope = tab.score_status.to_numpy()
    active = np.flatnonzero(scope == "within_contract")
    a = tab.iloc[active]
    rem = a.remaining_months.to_numpy(dtype=int)
    term = a.term_months.to_numpy(dtype=int)
    age = a.reporting_age_months.to_numpy(dtype=int)
    r = rate[active]
    rr = rates["unrecovered"]
    lgd = recovery_lgd(rr, rate, 12)
    sched = project(p[active], a.annual_rate_pct, a.installment, rem)
    terminal = (sched["terminal_residual"] * sched["discount"]).sum(axis=1)
    base_ead = sched["begin"] * sched["discount"]
    # Alternative scenario LGDs retain recovery discounting once, at default.
    future_age = age[:, None] + np.arange(1, base_ead.shape[1] + 1)
    band = np.where(future_age <= 12, 0, np.where(future_age <= 24, 1, 2))
    age_severity = recovery_lgd(age_rr[band], r[:, None], 12)
    immediate_band = np.where(
        tab.reporting_age_months <= 12,
        0,
        np.where(tab.reporting_age_months <= 24, 1, 2),
    )
    immediate_age = p * recovery_lgd(age_rr[immediate_band], rate, 12)
    values = {name: np.zeros(n) for name in VARIANTS}
    scenario = {}
    risk = {}
    rescore_pd = np.zeros((len(active), 2))
    new_logits = a[RESCORE].to_numpy(dtype=float, copy=True)
    eligible = a.fico_eligible.to_numpy(dtype=bool)
    require(np.isfinite(new_logits[eligible]).all(), "Missing eligible FICO logits")
    require(np.isnan(new_logits[~eligible]).all(), "Unexpected ineligible FICO logits")
    new_logits[~eligible] = raw[active][~eligible]

    def expand(x):
        full = np.zeros((n, 4))
        full[active] = x
        return full

    for s, w in WEIGHTS.items():
        md, surv = masses(raw[active] * theta[2:], alpha, term, age, shifts[s])
        d12, dl = md[:, :12].sum(axis=1), md.sum(axis=1)
        np.testing.assert_allclose(
            np.column_stack((d12, dl, surv)),
            reference.iloc[active][[f"{s}__{f}" for f in FIELDS]],
            rtol=0,
            atol=1e-10,
        )
        base = expand(
            horizon_sums(
                md, base_ead, lgd[active, None], terminal, surv, rem, lgd[active]
            )
        )
        central = choose_stage(stage, scope, base, p * lgd)
        scenario[s] = central
        # Reconcile independent Stage 5 risk-weighted exposure reference before LGD.
        risk[s] = np.zeros(n)
        pre = md * base_ead
        risk[s][active] = np.where(
            stage[active] == 1, pre[:, :12].sum(axis=1), pre.sum(axis=1)
        )
        values["adverse_weights"] += {"baseline": 0.2, "upside": 0.2, "downside": 0.6}[
            s
        ] * central[:, 3]
        for name in ("after_payment", "recast", "constant_ead"):
            key = {
                "after_payment": "after_regular",
                "recast": "recast_begin",
                "constant_ead": "no_amortisation",
            }[name]
            # Constant EAD changes default exposure only. Recast amortises to zero.
            tail = np.zeros_like(terminal) if name == "recast" else terminal
            h = horizon_sums(
                md,
                sched[key] * sched["discount"],
                lgd[active, None],
                tail,
                surv,
                rem,
                lgd[active],
            )
            values[name] += w * choose_stage(stage, scope, expand(h), p * lgd)[:, 3]
        for delay in (0, 6, 24):
            alt = recovery_lgd(rr, rate, delay)
            h = horizon_sums(
                md, base_ead, alt[active, None], terminal, surv, rem, alt[active]
            )
            values[f"recovery_delay_{delay}"] += (
                w * choose_stage(stage, scope, expand(h), p * alt)[:, 3]
            )
        for name, rr_alt in (
            ("scheduled_lgd", rates["scheduled"]),
            (
                "recovery_stress",
                rr * {"baseline": 1, "upside": 1.25, "downside": 0.5}[s],
            ),
        ):
            alt = recovery_lgd(rr_alt, rate, 12)
            h = horizon_sums(
                md, base_ead, alt[active, None], terminal, surv, rem, alt[active]
            )
            values[name] += w * choose_stage(stage, scope, expand(h), p * alt)[:, 3]
        age_tail = recovery_lgd(
            age_rr[np.where(term <= 12, 0, np.where(term <= 24, 1, 2))], r, 12
        )
        h = horizon_sums(md, base_ead, age_severity, terminal, surv, rem, age_tail)
        values["age_lgd"] += (
            w * choose_stage(stage, scope, expand(h), immediate_age)[:, 3]
        )
        values["terminal_zero"] += w * (central[:, 3] - central[:, 1])
        full_tail = np.zeros(n)
        full_tail[active] = np.where(
            (stage[active] == 2) | ((stage[active] == 1) & (rem <= 12)),
            surv * terminal,
            0,
        )
        values["terminal_full"] += w * (central[:, 3] - central[:, 1] + full_tail)
        maturity = scope == "maturity_exception"
        values["maturity_zero"] += w * (
            central[:, 3] - np.where(maturity, central[:, 2], 0)
        )
        values["maturity_full"] += w * (
            central[:, 3] + np.where(maturity, p - central[:, 2], 0)
        )
        for policy in RULES:
            if policy != "central":
                values[f"policy_{policy}"] += (
                    w * choose_stage(tab[f"stage_{policy}"], scope, base, p * lgd)[:, 3]
                )
        md_new, surv_new = masses(new_logits * theta[2:], alpha, term, age, shifts[s])
        dnew = np.column_stack((md_new[:, :12].sum(axis=1), md_new.sum(axis=1)))
        rescore_pd += w * dnew
        if s == "baseline":
            np.testing.assert_allclose(
                dnew[eligible, 1],
                a.loc[eligible, "rescored_baseline_pd_remaining"],
                rtol=0,
                atol=1e-10,
            )
        h = horizon_sums(
            md_new, base_ead, lgd[active, None], terminal, surv_new, rem, lgd[active]
        )
        values["fico_rescore"] += (
            w * choose_stage(stage, scope, expand(h), p * lgd)[:, 3]
        )
    np.testing.assert_allclose(
        rescore_pd[eligible],
        a.loc[eligible, ["rescored_weighted_pd_12m", "rescored_weighted_pd_remaining"]],
        rtol=0,
        atol=1e-10,
    )
    scenario["weighted"] = sum(WEIGHTS[s] * scenario[s] for s in SCENARIOS)
    # Scenario ordering is diagnostic, not imposed: surviving terminal exposure can offset default losses.
    for x in [*scenario.values(), *values.values()]:
        require(np.isfinite(x).all() and (x >= -1e-8).all(), "Invalid ECL")
        total = x[:, 3] if x.ndim == 2 else x
        require((total <= p + 1e-7).all(), "Principal-only ECL exceeds principal")
    out = tab[META].copy()
    out["fico_eligible"] = tab.fico_eligible
    for s, x in scenario.items():
        for k, field in enumerate(COMPONENTS):
            out[f"{s}__{field}"] = x[:, k]
    for name, x in values.items():
        out[name] = x
    for s, x in risk.items():
        out[f"{s}__risk_ead"] = x
    for policy in RULES:
        out[f"stage_{policy}"] = tab[f"stage_{policy}"]
    return out


def aggregate(tab, keys, cols):
    return tab.groupby(keys, as_index=False, observed=True).agg(
        records=("id", "size"),
        principal_cents=("principal_cents", "sum"),
        **{x: (x, "sum") for x in cols},
    )


def reports(tab):
    cols = [f"{s}__{f}" for s in (*SCENARIOS, "weighted") for f in COMPONENTS]
    central = aggregate(tab, ["stage_central", "score_status"], cols)
    segments = aggregate(
        tab,
        ["stage_central", "grade", "term_months", "loan_status"],
        [
            "weighted__total",
            "weighted__ordinary",
            "weighted__terminal",
            "weighted__exception",
        ],
    )
    sensitivity = []
    for name in ("central", *VARIANTS):
        stage_col = (
            "stage_" + name.removeprefix("policy_")
            if name.startswith("policy_")
            else "stage_central"
        )
        col = "weighted__total" if name == "central" else name
        x = aggregate(tab, [stage_col], [col]).rename(
            columns={stage_col: "stage", col: "ecl_usd"}
        )
        sensitivity.append(x.assign(variant=name))
    risk = aggregate(tab, ["stage_central"], [f"{s}__risk_ead" for s in SCENARIOS])
    return central, segments, pd.concat(sensitivity, ignore_index=True), risk
