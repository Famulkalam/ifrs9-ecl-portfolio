# Methodology | Synthetic edition

## Probability model

For month t, given survival at the beginning of the month, the conditional probabilities of default, repayment and remaining active are calculated by a three-state softmax of default and repayment logits and a zero survival logit. Hand-authored calibration intercepts/slopes and age-band terms modify the supplied logits. Scenario shifts affect default logits only. Marginal event probabilities equal conditional event probability multiplied by prior survival. The sum of marginal default, marginal repayment and terminal survival equals one. No extra survival or prepayment factor is applied to EAD.

## Stage allocation

The central policy uses both a twofold relative increase and a 0.005 absolute increase in the remaining-life PD proxy, supplemented by delinquency and missing-data overrides. Observed fictional defaults receive Stage 3; nominal maturity exceptions receive a separate immediate workout proxy. The comparison is an illustrative equal-horizon deterioration proxy, not an archived origination-PD comparison. The broad 31–120-day status does not establish actual 90-day delinquency. Thresholds are assumptions, not IFRS requirements.

## Financial measurement

Monthly rate r = annual nominal percentage / 1200. With beginning balance B and payment A, principal repaid is min(B, max(0, A − rB)). Principal is not capitalised. Central EAD is beginning-of-month principal, alternatives are after-payment, recast and constant principal. Discount factor at month t is (1+r)^(-t). Assumed net recovery fraction RR = 0.10 centrally, recovery delay 12 months. LGD at default = 1 − RR/(1+r)^12. Ordinary ECL is the sum over stage-eligible months of marginal PD × EAD × LGD × discount factor. Scenario weights: 40% baseline, 30% upside and 30% downside. Scenario shifts are fictional, not economic forecasts.

Terminal residuals are included only for surviving exposures with nominal maturity within the applicable default horizon, assuming hypothetical terminal default. Existing default and maturity exceptions use immediate workout principal less discounted recoveries; no future hazard is applied. These are judgemental, not empirically calibrated workout forecasts. The calculation is principal-only and does not verify gross carrying amounts, arrears interest or actual effective interest rates.

## Alternative specifications

21 alternatives challenge payment timing, amortisation, recovery timing, recovery severity, terminal and maturity treatment, economic weights, latest-score substitution and six alternative staging rules. Stresses are not confidence bounds and cannot be added without checking interactions. All alternative outputs preserve the fictional portfolio population. The independent implementation also evaluates additional hypothetical calibration and stress cases internally; these are not included in the 22-specification demo reports.
