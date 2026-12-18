# Prism-RI: Deterministic Reinsurance Held Mirroring & Gross-to-Net Close Bridge (Local GAAP ↔ IFRS 17)

[![CI Close Pipeline](https://github.com)](https://github.com)
[![Python 3.11+](https://shields.io)](https://python.org)
[![JupyterLite](https://shields.io)](https://readthedocs.io)
[![GitBook Docs](https://shields.io)](https://gitbook.com)
[![License: MIT](https://shields.io)](LICENSE)

An open-source, deterministic Python pipeline—paired with a human-in-the-loop AI governance agent—that accelerates the Property & Casualty (P&C) financial close by reconciling **Local GAAP (Swiss CO / FINMA-RS 2008/44) Net Combined Ratios** with **IFRS 17 Reinsurance Contracts Held (IFRS 17.60–70A)** in a single computational pass.

> **Ecosystem Context:** `Prism-RI` extends [`Prism-17`](https://github.com) (IFRS 17 expense attribution) and [`Prism-PC-Bridge`](https://github.com) (gross P&C LGAAP ↔ IFRS 17 Combined Ratio walk) to **net-of-reinsurance reporting**. Long-duration Life GMM CSM unlocking remains strictly scoped to [`Prism-CSM`](https://github.com).

---

## 1. The Problem: Reinsurance Close Latency

In dual-reporting P&C insurers (e.g., Swiss Statutory CO / FINMA alongside IFRS 17), gross numbers typically lock first while ceded reinsurance reporting creates a 2–3 day late-close bottleneck:
1. **Asymmetric Valuation Rules:** Under Local GAAP, reinsurance mirrors the underlying gross treaties (nominal ceded claims, proportional DAC/ceding commissions). Under IFRS 17 (`IFRS 17.60–70A`), Reinsurance Contracts Held are valued independently—introducing contract boundary mismatches (`IFRS 17.34`), separate discount curves, counterparty non-performance risk (`IFRS 17.63`), and **Loss-Recovery Components** (`IFRS 17.66A–66B`) whenever underlying cohorts become onerous.
2. **Manual Gross-to-Net Walks:** Finance and Actuarial teams spend days reconciling why the **Net LGAAP Combined Ratio ($CR_{\text{Net, LGAAP}}$)** diverges from the **Net IFRS 17 Combined Ratio ($CR_{\text{Net, IFRS 17}}$)** across Quota Share, Surplus, and Excess-of-Loss (XoL) treaties.

**`Prism-RI` turns Gross-to-Net reinsurance reconciliation from a post-close forensic spreadsheet scramble into an automated, penny-exact by-product of the close.**

---

## 2. Mathematical Specification

### 2.1 Net Local GAAP vs. Net IFRS 17 Combined Ratios
For reporting period $t$, the **Net Local GAAP Combined Ratio** is defined on an undiscounted nominal basis:

$$CR_{\text{Net, LGAAP}, t} = \frac{\left(L_{\text{Gross}, t} - L_{\text{Ceded}, t}\right) + \left(E_{\text{Gross}, t} - C_{\text{Comm}, t}\right)}{P_{\text{Earned, Gross}, t} - P_{\text{Ceded}, t}}$$

where $L_{\text{Ceded}, t}$ represents nominal ceded incurred claims (including XoL recoveries), $C_{\text{Comm}, t}$ represents earned ceding commissions (including sliding-scale adjustments), and $P_{\text{Ceded}, t}$ represents ceded earned premiums (including reinstatement premiums).

Under **IFRS 17 (`IFRS 17.60–70A`)**, Reinsurance Contracts Held are tracked via the **Asset for Remaining Coverage (`ARC`)** and **Asset for Incurred Claims (`AIC`)**, producing the **Net IFRS 17 Combined Ratio**:

$$CR_{\text{Net, IFRS 17}, t} = \frac{ISE_{\text{Gross}, t} - \left(R_{\text{Recoveries}, t}^{\text{disc}} + \Delta LRC^{\text{rec}}_t - \Delta NPR_t\right)}{ISR_{\text{rev, Gross}, t} - P_{\text{RI, Exp}, t}}$$

### 2.2 Exact Additive Gross-to-Net Bridge Identity
The pipeline decomposes the Net Combined Ratio spread $\Delta CR_{\text{Net}, t} = CR_{\text{Net, IFRS 17}, t} - CR_{\text{Net, LGAAP}, t}$ into orthogonal basis-point drivers:

$$\Delta CR_{\text{Net}, t} = \Delta CR_{\text{Gross}, t} + \Delta_{\text{Treaty Boundary}} + \Delta_{\text{Comm/Reinst}} + \Delta_{\text{AIC Disc}} + \Delta_{\text{NPR}} + \Delta_{\text{Loss-Recovery}} + \varepsilon_{\text{denom}}$$

* **$\Delta CR_{\text{Gross}, t}$:** Gross LGAAP-to-IFRS 17 spread (imported from `Prism-PC-Bridge`).
* **$\Delta_{\text{Treaty Boundary}}$:** Timing divergence where a multi-year or risk-attaching treaty covers underlying policies not yet written at valuation date (`IFRS 17.34`).
* **$\Delta_{\text{Comm/Reinst}}$:** IFRS 17 reclassification of fixed ceding commissions (as reduction of ceded premiums) vs. loss-contingent commissions and reinstatement premiums (`IFRS 17.65(a)`).
* **$\Delta_{\text{AIC Disc}}$:** Discounting of future ceded claim recoveries (`AIC`) and separation of Reinsurance Finance Income/Expense (`RFIE`).
* **$\Delta_{\text{NPR}}$:** Explicit adjustment for reinsurer non-performance / credit default risk (`IFRS 17.63`).
* **$\Delta_{\text{Loss-Recovery}}$:** Recognition and reversal of the **Loss-Recovery Component** (`IFRS 17.66A`) offsetting underlying onerous contract losses.

### 2.3 Multi-Period Net Profit Conservation Invariance
Over a complete run-off horizon $T$, cumulative undiscounted net underwriting profit is strictly invariant across accounting regimes:

$$\sum_{t=1}^{T} \left( P_{\text{Net, LGAAP}, t} - L_{\text{Net, LGAAP}, t} - E_{\text{Net, LGAAP}, t} \right) \equiv \sum_{t=1}^{T} \left( ISR_{\text{Net}, t} + IFIE_{\text{Net}, t} - E_{\text{B66}, t} \right)$$

---

## 3. Repository Structure

```text
prism-ri/
├── .github/workflows/
│   ├── monthly_close.yml                # CI/CD pipeline running Q1–Q4 Gross-to-Net close + pytest gates
│   └── ai_governance_agent.yml          # PR-gated LLM agent drafting CFO Gross-to-Net commentary
├── data/synthetic/
│   ├── treaties_master.csv              # Quota Share, Surplus, and Per-Risk / Cat XoL treaty structures
│   ├── gross_triangles_q1_q4.csv        # CHF 500M GWP Swiss P&C gross triangles (Motor, Property, Liability)
│   ├── gl_ceded_postings.csv            # Ceded premiums, ceding commissions, and B65/B66 expense mappings
│   └── snb_yield_curves.csv             # CHF risk-free spot curves + illiquidity adjustment (Q1–Q4)
├── docs/                                # GitBook-synced technical white paper (24+ pages equivalent)
│   ├── SUMMARY.md                       # GitBook navigation table of contents
│   ├── 01-executive-summary.md          # Reinsurance close bottleneck & executive overview
│   ├── 02-gross-to-net-bridge-math.md   # Exact algebraic Gross-to-Net bridge & conservation proof
│   ├── 03-treaty-mechanics-lgap-ifrs17.md # Quota Share, Surplus, XoL & reinstatement mechanics
│   ├── 04-loss-recovery-and-default-risk.md # Loss-Recovery Component (66A), contract boundaries & NPR
│   ├── 05-close-acceleration-dag.md     # Unified DAG connecting Prism-17, Prism-PC-Bridge & Prism-RI
│   ├── 06-ai-governance-controls.md     # PR-gated LLM commentary & FINMA Circular 2023/1 alignment
│   ├── 07-q1-q4-case-study.md           # CHF 500M Swiss P&C empirical simulation & benchmarks
│   ├── appendix-a-schema.md             # Unified treaty, triangle & GL data schema
│   ├── appendix-b-controls.md           # Formal specification of CTL-01 through CTL-08
│   ├── appendix-c-conservation-proof.md # Mathematical proof of multi-period net profit invariance
│   └── appendix-d-references.md         # Complete academic & regulatory bibliography
├── src/prism_ri/
│   ├── __init__.py
│   ├── data_generator.py                # Deterministic generator for Q1–Q4 treaties & claims
│   ├── treaty_engine.py                 # Applies Quota Share, Surplus & XoL layers + reinstatements
│   ├── ri_valuation.py                  # IFRS 17 ARC, discounted AIC, NPR & Loss-Recovery engine
│   ├── ri_bridge.py                     # Computes exact waterfall walk: CR_Net_LGAAP -> CR_Net_IFRS17
│   ├── controls.py                      # Automated penny-exact tie-outs & conservation assertions
│   └── audit_pack.py                    # Generates reproducible Markdown/JSON close Audit Pack
├── notebooks/
│   └── 01_ri_gross_to_net_walk.ipynb    # Zero-install JupyterLite interactive walkthrough
├── tests/
│   ├── test_controls.py                 # Unit tests for CTL-01 through CTL-08
│   └── test_ri_conservation.py          # Verifies exact multi-period net profit conservation
├── CLAUDE.md                            # Architecture & deterministic guardrails for Claude Code
├── PLAN.md                              # End-to-end execution roadmap
├── pyproject.toml
└── README.md
```

---

## 4. Synthetic Case Study Specification (Q1–Q4 Swiss P&C)

Extending the **CHF 500M GWP** Swiss P&C insurer from `Prism-PC-Bridge`, `Prism-RI` models three layered reinsurance programs across Q1–Q4:
* **Motor Liability (CHF 220M GWP):** **30% Quota Share** (with sliding-scale ceding commission) + **Per-Occurrence XoL (CHF 2M xs CHF 1M)** covering large bodily injury claims.
* **Property (CHF 180M GWP):** **Surplus Treaty** + **Catastrophe XoL (CHF 15M xs CHF 5M)** tested against a Q2 hail/storm event triggering mandatory reinstatement premiums.
* **Commercial Liability (CHF 100M GWP):** **40% Quota Share** subjected to a **Q3 cost-center expense shock** and **Q4 yield-curve drop**, pushing the underlying gross cohort into an onerous **Loss Component** and triggering an automated **Loss-Recovery Component (`IFRS 17.66A`)**.

---

## 5. Automated Control Gates (`src/prism_ri/controls.py`)

Every close run enforces eight hard programmatic assertions (`tol = 1e-6` CHF) before releasing figures:

| Control ID | Pipeline Stage | Verification Rule | Failure Behavior |
| :--- | :--- | :--- | :--- |
| **CTL-01** | Treaty Cession | $\text{Gross} - \text{Ceded} \equiv \text{Net}$ across nominal premiums & claims | Raises `TreatyConservationError` |
| CTL-02 | Expense & Commission | Ceding commissions & B65/B66 splits reconcile to Prism-17 | Raises CommissionTieOutError |
| CTL-03 | Reinstatement | Loss-triggered reinstatement premiums match XoL recovery layers | Raises ReinstatementError |
| CTL-04 | AIC Discounting | Discounted AIC + RFIE accretion reconciles to nominal ceded LIC | Raises ValuationTieOutError |
| CTL-05 | Default Risk (NPR) | Counterparty default adjustment $\geq 0$ and bounded by ceded exposure | Raises NonPerformanceRiskError |
| CTL-06 | Loss-Recovery | Underlying $LC_t > 0 \implies LRC^{\text{rec}}t = LC_t \times \text{Cession%}$ | Raises LossRecoveryMismatchError |
| CTL-07 | Net Bridge Walk | $CR{\text{Net, LGAAP}} + \sum \Delta \text{Bridge Steps} \equiv CR_{\text{Net, IFRS 17}}$ | Raises BridgeTieOutError |
| CTL-08 | Run-Off Invariance | Cumulative undiscounted net profit over run-off is basis-invariant | Fails CI test suite |

##  6. Quickstart & Local Execution

Installation

bash
git clone https://github.com
cd prism-ri
pip install -e ".[dev]"

Run the Q1–Q4 Gross-to-Net Close & Verification Suite

bash
# 1. Generate deterministic Q1–Q4 synthetic Swiss P&C treaty & claims dataset
python -m prism_ri.data_generator
# 2. Execute treaty engine, IFRS 17 Reinsurance Held valuation & Gross-to-Net bridge
python -m prism_ri.ri_bridge
# 3. Verify all 8 automated control gates and multi-period conservation proofs
pytest -v


Export Standalone Word (.docx) or PDF White Paper
All chapters in docs/ are formatted for GitBook Git Sync and compile into a single 24+ page Word document or PDF via Pandoc:
bash
pandoc docs/0*.md docs/appendix-*.md -o prism-ri-whitepaper.docx --toc


**Reference**
to be added

**Results and paper**
- [Case study results](docs/07-q1-q4-case-study.md): the results of the synthetic FY2026 close
- [White paper](docs/SUMMARY.md): the method, the proofs and the results as one paper

**Appendices**
- [Data schema](docs/appendix-a-schema.md), [control assertions](docs/appendix-b-controls.md),
  [conservation proof](docs/appendix-c-conservation-proof.md), [references](docs/appendix-d-references.md)

## Roadmap

## 7. Governance & AI agent workflow
Prism-RI separates deterministic actuarial calculation from probabilistic AI assistance:
• Deterministic Core (src/prism_ri/): Pure Python/NumPy/SciPy code executes all treaty cessions, reinstatement calculations, Chain-Ladder/Mack ceded reserving, AIC discounting, NPR adjustments, and tie-out checks.
• Probabilistic Edge (.github/workflows/ai_governance_agent.yml): After CTL-01 through CTL-08 pass, a GitHub Actions workflow triggers an LLM review agent that reads the structured variance JSON and opens a Pull Request containing:
	1. A first-draft executive Gross-to-Net Combined Ratio Walk commentary explaining basis-point drivers across treaties.
	2. Proposed threshold alerts if counterparty default adjustments or Loss-Recovery ratios breach configured limits.
• Human Sign-Off: No narrative or mapping update enters main without explicit human review and PR merge approval.






## 8. Citation & License

If you use this codebase, synthetic dataset, or reconciliation methodology in your research or actuarial transformation work, please cite:
bibtex
@techreport{carttanneur2026prismri,
  author      = {Cart-Tanneur, F.-X.},
  title       = {Reinsurance Held Mirroring and the Gross-to-Net Close Bridge: A Deterministic Pipeline for Reconciling Local GAAP and IFRS 17 Net Combined Ratios},
  year        = {2026},
  institution = {Open-Source Actuarial Series},
  url         = {https://github.com}
}
Released under the MIT License.

