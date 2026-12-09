# Numerical validation and limitations

## Acceptance criteria for this edition

- 8 unique fictional exposures and exactly $69,900 principal.
- Weighted ECL of $12,741.875973822553 within $0.0000001 absolute numerical tolerance.
- 40 financial fields compared per loan against a separate numerical implementation (320 comparisons).
- Every scenario and alternative reconciles and remains within principal-only loss bounds.
- Explicit ordinary, terminal and workout components; no default/survival double-counting.
- Unit tests cover analytical softmax, amortisation, stage horizons, missing inputs, invalid rates, batch additivity, cash-shortfall equivalence and sensitivity scope.

The separate reconstruction uses cumulative survival products, closed-form amortisation and direct exposure PV minus recovery PV. It shares input parameters and staging assignments; it is computational cross-checking, not organisational independence or an empirical backtest.

## Residual limitations

| Area | Unresolved limitation |
|---|---|
| PD | Logits and calibration are hand-authored; no fitting or out-of-time empirical evidence in this edition. |
| SICR | Equal-horizon proxy, broad fictional status categories, judgemental overrides. |
| Macro | Fictional shifts and weights; no estimated PIT relationship. |
| EAD | Principal-only balance and nominal rates; no verified accounting EIR or complete contractual flows. |
| LGD | Assumed recovery rate, timing and workout treatment; no observed recovery development. |
| Validation | Numerical correctness only, no realised loss data or production approval. |

No claim of regulatory compliance is made. Do not interpret the fictional results as representative of a lending population.
