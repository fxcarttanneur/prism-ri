# Getting started

This page gets you to a first audited close of the synthetic Swiss P&C insurer and its reinsurance programme: both net
Combined Ratios, the walk between them and the Audit Pack. Use the browser to look around without installing anything.
Run it locally if you want the full pipeline, the tests and the documentation checks.

## Option 1: run it in your browser

[**Open the notebook**](https://fxcarttanneur.github.io/prism-ri/lab/index.html?path=01_ri_gross_to_net_walk.ipynb).
Python runs inside the web page (JupyterLite and Pyodide). You install nothing, and no data leaves your browser. Run
the cells in order with **Shift + Enter**. The first cell takes a few seconds while Python loads.

| Notebook | What it shows |
|---|---|
| `01_ri_gross_to_net_walk` | the FY2026 close and its eight control gates, the net Combined Ratio waterfall, the Commercial Liability loss component and its recovery, and multi-period profit conservation |

## Option 2: run it locally

You need Python 3.11 or later and git.

```bash
git clone https://github.com/fxcarttanneur/prism-ri.git
cd prism-ri
pip install -e ".[dev]"
```

### 1. Generate the synthetic insurer

```bash
python -m prism_ri.data_generator
```

This writes six CSV files to `data/synthetic/`: the treaty programme, the Property risk profile, gross claims
triangles, large and catastrophe losses, ledger postings and CHF yield curves. The generator is seeded, so the files
are identical on every machine; CI checks that they match the committed copies. The columns are described in
[Appendix A](appendix-a-schema.md).

### 2. Run the close

```bash
python -m prism_ri.ri_bridge
```

This runs the treaty engine, the IFRS 17 valuation of the gross business and of each treaty held, the dual ledger, the
net Combined Ratio walk and the eight control gates. It prints the walk and the gate results, and writes to `outputs/`:

| File | Content |
|---|---|
| `ledger_runoff.csv` | the dual ledger by line and quarter, to the end of the run-off |
| `treaty_ledger.csv` | premiums, commissions, recoveries, AIC, risk adjustment, default allowance and Loss-Recovery Component by treaty |
| `cr_bridge_q1_q4.csv` | the seven-step walk by line, quarter and full year |
| `audit_pack.json`, `audit_pack.md` | control results, headline figures and the SHA-256 hash of every input |

If any accounting identity fails, the run stops with the exception of the failing gate and writes nothing.

### 3. Run the tests

```bash
pytest -v
```

The tests run every gate, tamper with one figure per gate to prove that it fails, check profit conservation under
shifted yield curves, execute the notebook and check that the documentation is current.

### 4. Draft the commentary

```bash
python -m prism_ri.governance_agent
```

This writes a draft of the CFO's gross-to-net commentary and the threshold flags to `governance/`. The draft names
figures instead of typing them; code fills them in from the Audit Pack. Commit it on a branch and open a pull request
for review. See [AI governance and control gates](06-ai-governance-controls.md).

## Where to go next

* The results of the case study: [Case study results](07-q1-q4-case-study.md)
* The algebra of the walk: [Gross-to-net bridge mathematics](02-gross-to-net-bridge-math.md)
* What each control checks: [Appendix B](appendix-b-controls.md)
