# Historical research overview

**IFRS 9 Expected Credit Loss | Credit risk model development and validation**

[Return to the engine](../README.md) · [Calculation methodology](methodology.md) · [Synthetic walkthrough](walkthrough.md) · [Validation](validation.md)

## Research objective

The historical project investigated how lifetime default and repayment probabilities translate into discounted credit impairment, and how assumptions about borrower deterioration, amortisation, recoveries and economic conditions affect financial estimates. The objective was an auditable illustrative research framework, not an approved accounting or lending system.

## Research scale and evidence

| Measure | Reviewed research scope |
|:--|--:|
| Development-eligible historical loan records | 2.25M+ |
| Reserved 2017 origination cohort | 442,605 |
| Reporting exposures | 907,904 |
| Outstanding principal (USD, rounded) | $9.51bn |
| Contractual projection loan-months | 24.49M |
| Independent loan-level numerical comparisons | 36,316,160 |
| Distinct integrated ECL specifications, including central | 32 |
| Passing automated tests at the private reporting checkpoint | 581 |

Historical loan originations span 2007–2018 Q4; the reporting snapshot is reconstructed using an assumed 31 March 2019 reporting date. Development-eligible records include distinct modelling and evaluation cohorts; the full eligible population was not the fitting sample. The 36.3M comparison count represents 40 financial values per reporting exposure, not 36.3M independent data points.

## Development and validation lifecycle

| Workstream | Approach | Key validation decision |
|:--|:--|:--|
| Data engineering | Loan-level data checks, feature eligibility, event-time reconstruction and reporting snapshot | Explicitly separate origination information from subsequent outcomes to reduce leakage |
| Lifetime PD | Monthly competing default, repayment and survival probabilities; temporal model development and calibration | Preserve a reserved origination cohort and assess joint probability quality as well as default discrimination |
| Economic scenarios | Historical macroeconomic diagnostics and illustrative forward-looking scenario overlays | Do not treat judgemental scenario shifts as empirically validated point-in-time coefficients |
| SICR and staging | Relative and absolute deterioration tests, qualitative status rules and exception handling | Challenge broad delinquency categories rather than claim precise days past due |
| EAD | Monthly contractual principal amortisation, alternative payment timing and terminal residual analysis | Measure financial sensitivity to exposure assumptions |
| LGD | Historical recovery-based severity, alternative exposure denominators, recovery costs and seasoning | Retain a pooled benchmark when tested segment models do not meet the pre-specified improvement threshold |
| Integrated ECL | Marginal default probability, projected principal, discounted recovery severity and scenario weights | Reconstruct losses with a separate numerical implementation and reconcile stage and portfolio totals |
| Model risk | Calibration, repayment odds, staging, FICO substitution, concentration and combined stresses | Quantify individual and interacting effects without refitting on the reserved evaluation cohort |

## Substantive research findings

- Probability calibration matters for financial impairment; discrimination alone does not establish reliable loss estimates.
- Broad delinquency categories make credit-impaired classification materially uncertain. Payment-month chronology cannot establish exact days past due.
- A small aggregate change under updated-credit-score substitution can conceal offsetting loan-level risk changes.
- Default and early repayment are competing events. Changing repayment behaviour changes future exposure to default.
- Combined stress results need not equal the sum of isolated sensitivities.
- Additional LGD segmentation was not justified by the pre-specified material improvement criterion. Simplicity was retained where supported by the evidence.

These are methodological conclusions of the reviewed research, not claims of production model accuracy. Detailed historical impairment values, economic series and fitted coefficients are not distributed here.

## Residual model risk and intended use

Material limitations remain: reconstructed default timing, incomplete arrears histories, origination-based PD rather than independently validated reporting-date behavioural PD, high-risk grade calibration weaknesses, judgemental macroeconomic overlays, proxy historical default balances, missing recovery cash-flow dates and no verified effective interest rates. Subsequent realised reporting-portfolio cash flows were unavailable for a full ECL backtest.

The separate numerical implementation verifies calculation consistency under shared assumptions; it does not establish empirical validity or organisationally independent model approval. Stress alternatives are not confidence intervals, regulatory capital estimates or prescribed management overlays.

The historical project is conditionally accepted for illustrative research only. It is not a production-approved IFRS 9 implementation.

## What this repository provides

The public-facing edition uses hand-authored fictional loans and parameters, with no historical data or fitted artefacts required. It exercises the extracted calculation functions, 22 specifications, 66 regression tests and 320 numerical comparisons. Its charts are reproducible from the synthetic engine outputs.

The complete research pipeline, historical loan-level data, fitted artefacts, original economic data and detailed historical reports remain separate. Sources used in the historical work include the LendingClub accepted-loan dataset and FRED economic data; their applicable terms and underlying rights are distinct from the code's publication rights. This overview describes research scope and methodology only and does not imply permission to distribute third-party materials.

[Run the synthetic engine →](../README.md#quick-start)
