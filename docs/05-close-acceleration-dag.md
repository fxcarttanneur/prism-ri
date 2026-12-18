# 5. Monthly Close Acceleration Architecture (DAG)

## 5.1 Where the days go today

In a typical dual-reporting P&C close the reinsurance work runs in series after the gross close:

1. **Gross lock.** Premiums, claims and expenses are posted, and the gross Local GAAP technical account is closed.
2. **Ceded technical accounts.** Reinsurance accounting applies treaty terms to the gross figures, usually in a separate reinsurance system, and posts ceded premiums, commissions and claims.
3. **IFRS 17 valuation.** The actuarial team takes the ceded reserves, applies payment patterns and discount curves, adds the risk adjustment and the non-performance allowance, and runs the onerous test.
4. **Reconciliation.** Finance rebuilds the Local GAAP ↔ IFRS 17 walk in spreadsheets, investigates breaks and writes the commentary.

Each hand-off waits for the previous one and needs its own sign-off. Breaks found at step 4 send the work back to step 2 or 3. The structural fix is to compute all four steps from one data set in one pass, and to make the reconciliation a set of automatic checks rather than a manual task.

## 5.2 The Prism-RI graph

The close is a directed acyclic graph of pure functions. Each node reads the outputs of the nodes above it and writes nothing else:

```
data_generator ──► treaties_master.csv, property_risk_profile.csv,
                   gross_triangles_q1_q4.csv, loss_events.csv,
                   gl_ceded_postings.csv, snb_yield_curves.csv
        │
        ▼
treaty_engine.run_engine ──► gross ledger by line, ceded ledger by treaty, XoL events
        │
        ▼
ri_valuation.run_valuation ──► gross LIC/RA/LC, AIC/RA/NPR/LoReCo by treaty
        │
        ▼
ri_bridge.build_ledger ──► dual ledger by line and quarter (t = 0..T)
        │
        ├──► ri_bridge.build_bridge ──► 7-step walk by line and period
        │
        ▼
controls.run_all_controls ──► CTL-01 … CTL-08 (raise on failure)
        │
        ▼
audit_pack ──► outputs/audit_pack.json and .md (SHA-256 of every input)
        │
        ├──► docs_tables ──► tables and facts in docs/
        └──► governance_agent ──► draft CFO commentary (pull request only)
```

The gates sit between the computation and every output. If any identity fails, the corresponding exception (`TreatyConservationError`, `CommissionTieOutError`, `ReinstatementError`, `ValuationTieOutError`, `NonPerformanceRiskError`, `LossRecoveryMismatchError`, `BridgeTieOutError`, `RunOffInvarianceError`) stops the run before any file is written. There is no "close with known breaks" mode.

## 5.3 Design choices

* **One nominal cash-flow set.** The engine works only on undiscounted cash flows. Valuation adds discounting and IFRS 17 measurement on top. Because both ledgers read the same cash flows, the run-off conservation of Appendix C holds by construction and CTL-08 can check it.
* **Matrices by accident and payment quarter.** Every cash flow is stored as `cf[aq, s]`, the amount paid at the end of quarter `s` for claims of accident quarter `aq`. Discounting, roll-forwards and the split of finance income are then matrix operations, and CTL-04 can recompute any PV directly from the curve file.
* **Determinism.** The generator uses `np.random.default_rng(42)`. The same inputs produce the same outputs to the last bit, which the test suite checks by regenerating the data and comparing it with the committed files.
* **Pyodide compatibility.** Runtime dependencies are `numpy`, `pandas`, `scipy` and `matplotlib` only, so the full close runs in the browser through JupyterLite with no installation.
* **No figures in prose.** Documentation and notebooks read their numbers from the close. `python -m prism_ri.docs_tables --check` fails if any generated region in `docs/` is out of date.

## 5.4 Running the close

```bash
pip install -e ".[dev]"
python -m prism_ri.data_generator   # synthetic inputs, seed 42
python -m prism_ri.ri_bridge        # close, valuation, bridge, CTL-01..08, audit pack
python -m prism_ri.docs_tables      # refresh tables and figures in docs/
pytest -v
```

On the case study the full close, including all <!-- prism-ri:fact:n_checks -->3,020<!-- /prism-ri:fact:n_checks --> control checks, runs in a few seconds. The largest absolute difference found by any check is <!-- prism-ri:fact:max_diff -->6.3e-08<!-- /prism-ri:fact:max_diff --> CHF, against a tolerance of 1e-6 CHF.

## 5.5 Continuous integration

Three GitHub Actions workflows run the graph:

| Workflow | Trigger | What it does |
| :--- | :--- | :--- |
| `monthly_close.yml` | push to any branch, pull request, manual | regenerates the data and fails if it differs from the committed files; runs the close and all control gates; checks that `docs/` is current; verifies the committed governance draft; runs `pytest`; uploads the audit pack |
| `ai_governance_agent.yml` | after a successful close run on `main`, manual | builds the audit pack and lets the governance agent propose commentary and threshold flags as a pull request diff (Chapter 6) |
| `jupyterlite.yml` | push to `main`, pull request, manual | builds the JupyterLite site with the `prism_ri` wheel and the notebook |

## 5.6 Towards a 3-day close

The shorter calendar is a design goal, not a measured result. The saving it aims for does not come from a faster spreadsheet but from three changes:

1. **Steps 2 and 3 run with the gross close.** Treaty cession and IFRS 17 valuation are nodes of the same graph and need no separate hand-off.
2. **The reconciliation is the control layer.** CTL-07 proves the walk to $$10^{-9}$$ in every run. Finance reviews drivers rather than hunting for breaks.
3. **Commentary is drafted from structured data.** The governance agent writes a first draft from the audit pack; a person edits and approves it in a pull request.

What remains manual is judgement: setting assumptions, reviewing threshold flags, approving commentary and signing off the audit pack. The interactive walkthrough in [`notebooks/01_ri_gross_to_net_walk.ipynb`](../notebooks/01_ri_gross_to_net_walk.ipynb) runs every node of the graph in sequence.
