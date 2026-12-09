# IFRS 9 Expected Credit Loss Engine

**Lifetime credit risk · Scenario-weighted impairment · Independent numerical reconstruction**

A credit risk research and model validation project that integrates lifetime default and repayment probabilities, impairment staging, contractual exposure and recovery assumptions into scenario-weighted expected credit loss (ECL). This repository contains the independently runnable synthetic edition of the financial calculation engine.

[![Synthetic ECL checks](https://github.com/Famulkalam/ifrs9-ecl-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/Famulkalam/ifrs9-ecl-portfolio/actions/workflows/ci.yml)

**Python 3.13 / 3.14** · NumPy + pandas · 66 regression tests · No external data or API keys

> **Scope:** this edition uses eight deliberately varied fictional loans and hand-authored parameters. It is a principal-only research demonstration, not a fitted credit model, an actual provision or a production-approved IFRS 9 implementation.

[Research scope](#historical-research-scope) · [Quick start](#quick-start) · [Architecture](#calculation-architecture) · [Results](#financial-results) · [Validation](#validation-and-model-risk) · [Documentation](#documentation)

![Synthetic portfolio dashboard: $69,900 principal, $12,741.88 weighted ECL, 18.23% coverage and 320 independent financial comparisons.](docs/assets/portfolio-overview.svg)

## Historical research scope

The standalone engine is part of a larger historical research project. The two editions serve different purposes: historical model development and financial validation in the private research environment; accessible, reproducible numerical demonstration here.

| Historical research | Standalone demonstration |
|:--|:--|
| 2.25M+ development-eligible historical loans | 8 deliberately varied fictional exposures |
| 907,904 reporting exposures; $9.51bn principal | $69,900 fictional principal |
| 32 integrated ECL specifications | 22 financial specifications |
| 36,316,160 loan-level numerical comparisons | 320 loan-level numerical comparisons |
| 581 passing research tests at the reviewed checkpoint | 66 regression tests |

The historical scope figures describe the separate research run; they are not reproduced by the synthetic edition. Development eligibility is not the final PD fitting sample. Numerical comparison counts are financial fields checked, not independent observations or empirical accuracy measures.

[Read the historical research overview →](docs/historical_research.md)

## Quick start

From the repository root, with Python 3.13 or 3.14:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip check
python -m src.synthetic_demo --output outputs/demo
python -m pytest -q
```

Windows PowerShell: activate with `.\.venv\Scripts\Activate.ps1` instead of `source`. The output directory must be new; omit `--output` for a repeat run that prints the results only. Package installation requires network access; the financial calculations do not. Direct dependencies are pinned by interpreter family; transitive dependencies are not fully locked.

Expected benchmark: **$12,741.875973822553 ECL** (absolute tolerance $0.0000001), 66 tests and 320 loan-level comparisons.

## Calculation architecture

PD = probability of default; SICR = significant increase in credit risk; EAD = exposure at default; LGD = loss given default.

![Calculation architecture: fictional inputs flow through PD, SICR, EAD and LGD into scenario-weighted ECL, alongside a separate cash-shortfall reconstruction.](docs/assets/architecture.svg)

| Component | Implementation | Key decision |
|:--|:--|:--|
| Lifetime PD | [`src/macro_scenarios.py`](src/macro_scenarios.py) | Three-state competing-risk recursion; marginal default probability already includes survival and repayment |
| SICR | [`src/sicr.py`](src/sicr.py) | Relative and absolute deterioration proxy, plus explicit qualitative overrides |
| EAD | [`src/ead.py`](src/ead.py) | Monthly contractual principal projection; alternative payment timing and amortisation |
| LGD + ECL | [`src/ecl.py`](src/ecl.py) | Recovery timing and discounting; stage horizons, scenario weights, terminal and workout losses |
| Numerical challenge | [`src/independent.py`](src/independent.py) | Closed-form principal balances and direct discounted cash-shortfall reconstruction |

Ordinary loss is calculated as the sum, over scenarios and stage-eligible months, of marginal default probability × projected principal × recovery-adjusted severity × reporting-date discount factor. Stage 1 considers defaults within 12 months; Stage 2 considers the remaining contractual horizon. Existing workout exposures and eligible terminal residuals are treated separately. See the [methodology](docs/methodology.md) for assumptions and limitations.

## Financial results

| Central stage | Loans | Principal (USD) | ECL (USD) | Coverage |
|:--|--:|--:|--:|--:|
| Stage 1 | 3 | 15,900 | 538.62 | 3.39% |
| Stage 2 | 4 | 49,000 | 7,605.32 | 15.52% |
| Stage 3 | 1 | 5,000 | 4,597.94 | 91.96% |
| **Total** | **8** | **69,900** | **12,741.88** | **18.23%** |

The demonstration evaluates 22 financial specifications, including the central estimate. The most material alternatives in this *fictional* portfolio involve late-bucket workout treatment and updated-score substitution. The figures are intentionally not representative of actual lending populations.

[Explore the worked loan cases and full sensitivity table →](docs/walkthrough.md)

![Selected hypothetical ECL sensitivities, expressed as dollar changes relative to central.](docs/assets/sensitivity.svg)

## Validation and model risk

- **66 regression tests** cover amortisation, probability conservation, stage rules, recovery discounting, loss bounds and alternative specifications.
- **320 financial comparisons** reconstruct 40 values for each of eight loans using a separate numerical implementation. The accepted absolute tolerance is $0.0000001; the reference run's maximum discrepancy is approximately $1.00 × 10⁻¹¹.
- **26 extracted calculation definitions** matched their corresponding local research definitions in an AST comparison. This is function-level provenance, not proof that the full modules are identical.
- **Reproducible visuals:** the charts are generated from the same demo outputs, rather than a separate hard-coded reporting dataset.

```sh
python -m scripts.build_visuals --check
```

The synthetic edition validates calculations under stated assumptions, not empirical PD or LGD accuracy. It does not include historical fitting, actual recovery dates, observed delinquency histories, effective interest rates or realised impairment backtesting. The separate reconstruction shares assumptions and staging assignments; it is not organisationally independent model approval.

## Documentation

| Guide | What to read |
|:--|:--|
| [Historical research overview](docs/historical_research.md) | Full research scope, development decisions and residual model risk |
| [Worked portfolio](docs/walkthrough.md) | Eight fictional cases, scenarios, loss components and sensitivities |
| [Methodology](docs/methodology.md) | Probability model, staging and financial equations |
| [Validation](docs/validation.md) | Numerical controls, test coverage and residual limitations |
| [Code provenance](docs/provenance.md) | Extracted kernels and research/publication boundary |

Generated CSV and JSON files are kept in `outputs/demo/` (ignored by Git). They include per-loan ECL, stage/scope and segment summaries, sensitivity totals and default-weighted discounted principal. The worked portfolio guide maps every output to its purpose.

**Intended use:** educational demonstration and technical portfolio review. Do not use for lending decisions, financial statements, capital estimates or regulatory reporting. Publication of this synthetic code is subject to the author's rights review; no permission to redistribute the separate historical research or its results is implied.
