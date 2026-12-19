# Prism-RI: reinsurance held and the gross-to-net Combined Ratio walk for P&C insurers (Local GAAP to IFRS 17)

[![Docs on GitBook](https://img.shields.io/badge/docs-GitBook-blue?logo=gitbook)](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/prism-ri)
[![Run in your browser](https://jupyterlite.rtfd.io/en/latest/_static/badge.svg)](https://fxcarttanneur.github.io/prism-ri/lab/index.html?path=01_ri_gross_to_net_walk.ipynb)
[![CI Close Pipeline](https://github.com/fxcarttanneur/prism-ri/actions/workflows/monthly_close.yml/badge.svg)](https://github.com/fxcarttanneur/prism-ri/actions/workflows/monthly_close.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25393819.svg)](https://doi.org/10.5281/zenodo.25393819)

Prism-RI is an open-source Python pipeline for Property & Casualty insurers that buy reinsurance and report on two
bases. In one run it closes the ceded books under the Swiss statutory accounts (Local GAAP), where reinsurance mirrors
the gross accounting, and under IFRS 17, where reinsurance contracts held are measured on their own (IFRS 17.60-70A).
It then explains the gap between the two **net** Combined Ratios step by step, so the reconciliation comes out of the
close instead of being rebuilt by hand afterwards.

Gross figures usually lock first; the ceded side holds the close open for another two or three days. Under Local GAAP
ceded premiums, claims and commissions follow the gross. Under IFRS 17 the held treaty has its own contract boundary
(IFRS 17.34), a discounted Asset for Incurred Claims with a risk adjustment for the risk transferred (IFRS 17.64), an
allowance for reinsurer default (IFRS 17.63), a separate presentation of commissions and reinstatement premiums
(IFRS 17.86) and, when the underlying business is onerous, a Loss-Recovery Component (IFRS 17.66A-66B). This pipeline
does the net walk as part of the close.

> **Part of the Prism series.** Each project is a separate, self-contained case study on synthetic data, and none needs another to run.
>
> | Project | Business | IFRS 17 model | Question it answers |
> | :-- | :-- | :-- | :-- |
> | [Prism-17](https://github.com/fxcarttanneur/prism-17-ifrs17-expenses) | Life | expenses flow through the Contractual Service Margin (IFRS 17.B65-B66) | which costs are directly attributable (B65) or not (B66), and how they reach each group of contracts |
> | [Prism-CSM](https://github.com/fxcarttanneur/prism-csm-ifrs17-reconciler) | Life | Contractual Service Margin roll-forward under the GMM and the VFA | whether the CSM rolled forward from the actuarial projections ties out to the subledger, to the cent |
> | [Prism-PC-Bridge](https://github.com/fxcarttanneur/prism-pc-bridge) | Property & Casualty, gross | Premium Allocation Approach (IFRS 17.53-59), discounted Liability for Incurred Claims | why the gross IFRS 17 Combined Ratio differs from the Local GAAP one, driver by driver |
> | **Prism-RI** (this repository) | Property & Casualty, net of reinsurance | reinsurance contracts held under the PAA (IFRS 17.60-70A) | why the net Combined Ratios differ once quota share, surplus and excess of loss treaties are taken into account |
>
> Prism-RI starts its walk from the gross spread that Prism-PC-Bridge explains, and uses the same B65/B66 expense
> split as Prism-17. No code is shared between the repositories.
>
> [Prism Suite](https://github.com/fxcarttanneur/prism-suite) runs the four modules in one close from a single command line.

> **Status:** a working prototype on synthetic data. It has the dual-ledger close of five treaties, the net Combined
> Ratio walk, eight control gates, an Audit Pack, AI-drafted commentary that a person reviews, documentation generated
> from the code and a notebook that runs in the browser.

## Design principle

The calculations (treaty cession, valuation, the walk and every control) are plain, repeatable code. The AI agent sits
outside them: it can draft commentary and propose threshold flags, nothing more. It never types a figure, and nothing
it writes is used until a person approves a pull request.

## Quick start

```bash
pip install -e ".[dev]"
python -m prism_ri.data_generator   # writes data/synthetic/ (deterministic, seed 42)
python -m prism_ri.ri_bridge        # dual-ledger close, net CR walk, CTL-01..CTL-08, Audit Pack in outputs/
pytest
```

The close takes a few seconds. Results and the Audit Pack go to `outputs/`.

## Run in your browser

[**Open the notebook**](https://fxcarttanneur.github.io/prism-ri/lab/index.html?path=01_ri_gross_to_net_walk.ipynb):
Python runs inside the web page (JupyterLite and Pyodide). You install nothing, and no data leaves your browser.

| Notebook | What it shows |
|---|---|
| `01_ri_gross_to_net_walk` | the FY2026 close and its eight control gates, the net Combined Ratio waterfall, the Commercial Liability loss component and its recovery, and multi-period profit conservation |

The same notebook is in [`notebooks/`](notebooks/). `.github/workflows/jupyterlite.yml` rebuilds the site and publishes
it to GitHub Pages on every push to `main`, and `lite/build.sh` builds it locally.

## The synthetic insurer

The data describes a Swiss P&C insurer that writes **CHF 500M gross written premium** a year in three lines and buys
five treaties. The pipeline closes 2026 quarter by quarter on top of a 2025 back-book, then runs the portfolio off
until every claim and recovery is paid.

| Line | 2026 GWP | Treaties held | What it isolates |
|---|---|---|---|
| Motor Liability | CHF 220M | 30% quota share with sliding-scale commission; CHF 2M xs 1M per-occurrence excess of loss, 2 reinstatements | commission reclassification, reinstatement premiums, exhaustion of an XoL aggregate |
| Property | CHF 180M | surplus treaty (9 lines); CHF 15M xs 5M catastrophe excess of loss, 1 reinstatement | seasonal revenue against the treaty's coverage pattern, a Q2 windstorm |
| Commercial Liability | CHF 100M | 40% quota share | onerous contracts: loss component and Loss-Recovery Component, reinsurer default risk |

**Built-in scenario for the case study**

- A run of large Motor losses in Q1 to Q3 exhausts the excess of loss aggregate.
- A windstorm hits Property in Q2 and triggers the catastrophe layer and its reinstatement.
- In Q3 maintenance costs on Commercial Liability jump; in Q4 the CHF yield curve falls. The 2026 group becomes
  onerous, and the quota share recognises a Loss-Recovery Component.

## Input files (`data/synthetic/`)

| File | Contents |
|---|---|
| `treaties_master.csv` | treaty terms: type, share, commission scale, layers, reinstatements, counterparty and default risk |
| `property_risk_profile.csv` | sum-insured bands that drive the surplus cession |
| `gross_triangles_q1_q4.csv` | incremental paid claims by line, accident and development quarter, and component |
| `loss_events.csv` | individual large and catastrophe losses |
| `gl_ceded_postings.csv` | gross and ceded written premium and the B65/B66 expense postings by cost centre |
| `snb_yield_curves.csv` | synthetic CHF risk-free spot curves plus illiquidity adjustment at each valuation date |

The columns are specified in [Appendix A](docs/appendix-a-schema.md).

## How the bridge works

**Two net Combined Ratios.** Local GAAP uses nominal amounts with ceded items mirroring the gross. IFRS 17 nets the
amounts recovered from reinsurers against insurance service expenses and the allocation of reinsurance premiums against
insurance revenue:

$$CR^{L}_{Net} = \frac{L_g + E_g - L_c - C}{P_g - P_c - R} \qquad CR^{I}_{Net} = \frac{ISE_g - \text{REC}_i}{ISR_g - \text{RIEXP}_i}$$

**The walk.** The net spread splits exactly, with no residual and no dependence on order, into seven steps:

| Step | Driver | IFRS 17 |
|---|---|---|
| $$\Delta CR_{Gross}$$ | gross spread, as explained by Prism-PC-Bridge | B65-B66, 36-37, 57-58, B126 |
| $$\Delta_{TB}$$ | treaty boundary and coverage pattern of the held contract | 34, 69-70 |
| $$\Delta_{Comm/Reinst}$$ | fixed commission and reinstatement premiums presented within the reinsurance result | 86 |
| $$\Delta_{AIC}$$ | discounted recoveries and risk adjustment for risk transferred | 63-64 |
| $$\Delta_{NPR}$$ | reinsurer non-performance risk | 63, 67 |
| $$\Delta_{LoReCo}$$ | Loss-Recovery Component on onerous underlying business | 66A-66B, 70A |
| $$\varepsilon_{denom}$$ | re-basing of the gross step from gross to net premium | |

**Profit conservation.** Over the full run-off, total undiscounted net underwriting profit is the same on both bases.
The walk only moves profit between periods and between lines of the income statement:

$$\sum_{t=1}^{T} \Pi^{L}_{Net}(t) \equiv \sum_{t=1}^{T} \left( ISR_{Net}(t) - ISE_{Net}(t) + IFIE_{Net}(t) - E_{B66}(t) \right)$$

The derivation is in [Gross-to-net bridge mathematics](docs/02-gross-to-net-bridge-math.md) and the proof in
[Appendix C](docs/appendix-c-conservation-proof.md).

## Control gates (`src/prism_ri/controls.py`)

Every close must pass eight checks, at a tolerance of CHF 1e-6, before any figure is released:

| Control | Stage | Rule | On failure |
|---|---|---|---|
| CTL-01 | Treaty cession | gross less ceded equals net; cessions within [0, gross]; XoL events reconcile | `TreatyConservationError` |
| CTL-02 | Expense and commission | B65/B66 postings tie to the engine; fixed plus contingent commission equals the total | `CommissionTieOutError` |
| CTL-03 | Reinstatement | reinstatement premiums match the recoveries and the aggregate cap | `ReinstatementError` |
| CTL-04 | AIC discounting | every PV recomputed from the curve file; roll-forward and finance income tie out | `ValuationTieOutError` |
| CTL-05 | Default risk | non-performance allowance within [0, LGD x exposure] and nil at run-off | `NonPerformanceRiskError` |
| CTL-06 | Loss-Recovery | loss component above zero implies LoReCo = LC x cession | `LossRecoveryMismatchError` |
| CTL-07 | Net bridge walk | $$CR^{L}_{Net} + \sum \Delta = CR^{I}_{Net}$$ for every line and period | `BridgeTieOutError` |
| CTL-08 | Run-off invariance | cumulative net profit over the full run-off is the same on both bases | `RunOffInvarianceError` |

[Appendix B](docs/appendix-b-controls.md) specifies each control in enough detail for an auditor to re-perform it.

## AI governance agent (`src/prism_ri/governance_agent.py`)

The agent drafts the CFO's gross-to-net commentary from the audited close and proposes threshold flags. It never types
a figure: it refers to figures by name, code fills in the audited values, and a check rejects any draft that does
otherwise. The draft goes into `governance/` through a pull request, never straight onto `main`.

```bash
python -m prism_ri.governance_agent            # template draft, no model needed
python -m prism_ri.governance_agent --verify   # re-check the committed draft against a fresh close
```

`--engine api` uses the paid Claude API (`pip install -e ".[ai]"` and `ANTHROPIC_API_KEY`).

## Workflows (`.github/workflows/`)

| Workflow | Trigger | What it does |
|---|---|---|
| `monthly_close.yml` | every push and pull request | checks the generated data is unchanged, runs the close on Python 3.11 and 3.12, checks the docs and the governance draft, runs the tests and uploads the Audit Pack |
| `ai_governance_agent.yml` | by hand, or after a green close on `main` | drafts the commentary (template or API), gates it and opens a pull request for review |
| `jupyterlite.yml` | push to `main`, pull requests | builds the browser notebook site and publishes it to GitHub Pages |

## Documentation

The documentation is on GitBook:
**[https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/prism-ri](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/prism-ri)**.
If you are new, start with [Getting started](docs/getting-started.md). The same pages are in [`docs/`](docs/). Nobody
types the figures in them: `src/prism_ri/docs_tables.py` renders every table from a close run, and CI fails if one is
out of date.

**Reference**

- [Executive summary](docs/01-executive-summary.md): the problem and the approach
- [Gross-to-net bridge mathematics](docs/02-gross-to-net-bridge-math.md): the seven-step walk
- [Treaty mechanics](docs/03-treaty-mechanics-lgap-ifrs17.md): quota share, surplus, excess of loss and reinstatements under both bases
- [Loss-Recovery Component and default risk](docs/04-loss-recovery-and-default-risk.md): AIC, LoReCo and non-performance risk
- [Close acceleration DAG](docs/05-close-acceleration-dag.md): the order of the close and where each control sits
- [AI governance and control gates](docs/06-ai-governance-controls.md): what the agent may and may not do

**Results and paper**

- [Case study results](docs/07-q1-q4-case-study.md): the results of the synthetic FY2026 close
- [White paper](docs/white-paper.md): the method, the proofs and the results as one paper

**Appendices**

- [Data schema](docs/appendix-a-schema.md), [control assertions](docs/appendix-b-controls.md),
  [conservation proof](docs/appendix-c-conservation-proof.md), [references](docs/appendix-d-references.md)

To export the chapters as one Word document:

```bash
pandoc docs/0*.md docs/appendix-*.md -o prism-ri-whitepaper.docx --toc
```

## Roadmap

1. ✅ Repository, synthetic Swiss P&C insurer and treaty programme, input contracts
2. ✅ Treaty engine, IFRS 17 reinsurance held valuation, exact net Combined Ratio walk, eight control gates
3. ✅ Audit Pack, CI close pipeline, AI governance agent behind a pull-request review gate
4. ✅ Documentation generated from the code, Q1-Q4 case study, browser notebook
5. ✅ Archived releases with a DOI on Zenodo

## How to cite

Each GitHub release is archived on Zenodo. Cite all versions with
[10.5281/zenodo.25393819](https://doi.org/10.5281/zenodo.25393819), or v0.1.0 alone with
[10.5281/zenodo.25393821](https://doi.org/10.5281/zenodo.25393821). Citation details are in [`CITATION.cff`](CITATION.cff); GitHub's "Cite this repository" button gives them in APA and
BibTeX.

## Author

Francois-Xavier Cart-Tanneur, Independent Consultant ([@fxcarttanneur](https://github.com/fxcarttanneur)).
Questions and corrections are welcome through the [issue tracker](https://github.com/fxcarttanneur/prism-ri/issues).

## Licence

MIT
