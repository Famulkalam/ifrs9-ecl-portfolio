# Worked synthetic portfolio

All loan inputs and parameters are fictional; this is a deterministic calculation example, not an estimated historical loss. Amounts are in USD.

![Synthetic ECL overview](assets/portfolio-overview.svg)

## Loan-level calculation

| Loan | Case | Stage | Principal | ECL |
|:--|:--|--:|--:|--:|
| SYN-001 | Ordinary performing exposure | 1 | 12,000.00 | 445.38 |
| SYN-002 | Late bucket with terminal residual | 2 | 18,000.00 | 4,840.59 |
| SYN-003 | Short remaining term | 1 | 3,000.00 | 82.59 |
| SYN-004 | Quantitative SICR | 2 | 22,000.00 | 1,455.82 |
| SYN-005 | Missing credit information | 2 | 8,000.00 | 395.91 |
| SYN-006 | Early scheduled payoff | 1 | 900.00 | 10.65 |
| SYN-007 | Observed fictional default | 3 | 5,000.00 | 4,597.94 |
| SYN-008 | Maturity exception | 2 | 1,000.00 | 912.99 |

SYN-007 illustrates immediate workout treatment: $5,000 principal at a nominal annual rate of 22%, with 10% net recovery assumed after 12 months. The calculation is `5000 - 500 / (1 + 0.22/12)**12`, giving USD 4,597.94. No new default probability is applied to this already-defaulted case. The nominal rate is an illustrative discount proxy, not a verified effective interest rate.

## Economic scenarios

| Scenario | Weight | ECL (USD) |
|:--|--:|--:|
| Baseline | 40% | 12,570.94 |
| Upside | 30% | 12,324.37 |
| Downside | 30% | 13,387.29 |
| **Weighted** | **100%** | **12,741.88** |

The weighted figure is calculated at full precision; displayed rounded values can differ by a cent.

## Loss components

| Component | ECL (USD) |
|:--|--:|
| Ordinary | 5,694.91 |
| Terminal | 1,536.03 |
| Exception | 5,510.93 |
| **Total** | **12,741.88** |

Terminal loss is a judgemental default-on-residual assumption, restricted to the relevant stage horizon. Exception loss covers immediate workout treatment. Neither is a verified historical cash shortfall.

## Full sensitivity results

![Selected sensitivity changes](assets/sensitivity.svg)

| Specification | ECL (USD) | Change (USD) |
|:--|--:|--:|
| `policy_combined_conservative` | 24,395.79 | +11,653.91 |
| `policy_late_bucket_stage3` | 24,395.79 | +11,653.91 |
| `fico_rescore` | 16,764.15 | +4,022.27 |
| `constant_ead` | 15,056.15 | +2,314.28 |
| `adverse_weights` | 13,011.44 | +269.56 |
| `recovery_delay_24` | 12,928.65 | +186.78 |
| `terminal_full` | 12,882.07 | +140.20 |
| `recovery_stress` | 12,841.40 | +99.53 |
| `maturity_full` | 12,828.88 | +87.01 |
| `central` | 12,741.88 | 0.00 |
| `policy_early_delinquency_stage2` | 12,741.88 | 0.00 |
| `policy_lower_threshold` | 12,741.88 | 0.00 |
| `policy_maturity_stage3` | 12,741.88 | 0.00 |
| `recovery_delay_6` | 12,634.39 | -107.48 |
| `scheduled_lgd` | 12,625.37 | -116.51 |
| `age_lgd` | 12,622.60 | -119.27 |
| `after_payment` | 12,518.00 | -223.87 |
| `recovery_delay_0` | 12,516.23 | -225.64 |
| `policy_higher_threshold` | 12,027.86 | -714.02 |
| `maturity_zero` | 11,828.88 | -912.99 |
| `terminal_zero` | 11,205.85 | -1,536.03 |
| `recast` | 10,727.53 | -2,014.34 |

These are separate hypothetical alternatives, not additive effects or confidence intervals. Equal portfolio totals do not necessarily imply equal stage allocations or loan-level losses.

## Output dictionary

| Output | Purpose |
|:--|:--|
| `synthetic_loans.csv` | Fictional inputs and stage-policy assignments |
| `synthetic_ecl.csv` | Loan-level scenario components, sensitivities and stage assignments |
| `synthetic_scope.csv` | Central stage and scope reconciliation |
| `synthetic_segments.csv` | Grade, term and payment-status summaries |
| `synthetic_sensitivity.csv` | Stage-level outcomes for 22 specifications |
| `synthetic_risk_ead.csv` | Default-weighted discounted principal, before LGD |
| `synthetic_summary.json` | Benchmark, coverage and reconstruction discrepancy |

Run `python -m src.synthetic_demo --output outputs/demo` from the repository root to reproduce the files. Use a new output directory. See [validation](validation.md) for numerical checks.
