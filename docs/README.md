# Welcome to Prism-RI

Prism-RI is an open-source Python pipeline that closes a P&C insurer's reinsurance held on two bases in one run: the
Swiss statutory accounts (Local GAAP), where ceded items mirror the gross, and IFRS 17, where reinsurance contracts
held are measured on their own (IFRS 17.60-70A). It explains the gap between the two **net** Combined Ratios step by
step, so nobody has to reconstruct it by hand after the close.

These pages describe the method and the controls. They are written for reviewers, actuaries and auditors who need to
understand the close, re-perform it or challenge it.

## Where to start

| If you want to | Read |
| :-- | :-- |
| Run the close in ten minutes, in the browser or locally | [Getting started](getting-started.md) |
| Understand what the pipeline does and why | [1. Executive summary](01-executive-summary.md) |
| Check the algebra of the net Combined Ratio walk | [2. Bridge mathematics](02-gross-to-net-bridge-math.md) |
| See how each treaty is accounted for under both bases | [3. Treaty mechanics](03-treaty-mechanics-lgap-ifrs17.md) |
| Review the AIC, the Loss-Recovery Component and reinsurer default risk | [4. Loss-Recovery and default risk](04-loss-recovery-and-default-risk.md) |
| See the order of the close and where each control gate sits | [5. Close acceleration DAG](05-close-acceleration-dag.md) |
| Understand what the AI agent may and may not do | [6. AI governance and control gates](06-ai-governance-controls.md) |
| See the results of the synthetic FY2026 close | [Case study results](07-q1-q4-case-study.md) |
| Read the method, proofs and results as one paper | [White paper](white-paper.md) |
| Re-perform a control | [Appendix B. Control assertions](appendix-b-controls.md) |

## Single source of truth

Nobody types the financial figures in these pages. Every generated table sits between
`<!-- prism-ri:table:… -->` markers, and every figure in the text between `<!-- prism-ri:fact:… -->` markers. Both come
from [`src/prism_ri/docs_tables.py`](../src/prism_ri/docs_tables.py), which renders them from a close run on the
committed synthetic data. CI fails if any of them is out of date. To refresh them after you change the code or the
assumptions:

```bash
python -m prism_ri.data_generator
python -m prism_ri.ri_bridge
python -m prism_ri.docs_tables          # rewrite the generated regions
python -m prism_ri.docs_tables --check  # what CI runs
```

## Part of the Prism series

Each project is a separate, self-contained case study on synthetic data, and none needs another to run.

| Project | Business | IFRS 17 model | Question it answers |
| :-- | :-- | :-- | :-- |
| [Prism-17](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/prism-17) | Life | expenses flow through the Contractual Service Margin (IFRS 17.B65-B66) | which costs are directly attributable (B65) or not (B66), and how they reach each group of contracts |
| [Prism-CSM](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/prism-csm) | Life | Contractual Service Margin roll-forward under the GMM and the VFA | whether the CSM rolled forward from the actuarial projections ties out to the subledger, to the cent |
| [Prism-PC-Bridge](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/prism-pc-bridge) | Property & Casualty, gross | Premium Allocation Approach (IFRS 17.53-59), discounted Liability for Incurred Claims | why the gross IFRS 17 Combined Ratio differs from the Local GAAP one, driver by driver |
| **Prism-RI** (this site) | Property & Casualty, net of reinsurance | reinsurance contracts held under the PAA (IFRS 17.60-70A) | why the net Combined Ratios differ once quota share, surplus and excess of loss treaties are taken into account |

[Prism Suite](https://github.com/fxcarttanneur/prism-suite) runs the four modules in one close from a single command line.

## Links

* **This site:** [https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/prism-ri](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/prism-ri)
* **Source code:** [github.com/fxcarttanneur/prism-ri](https://github.com/fxcarttanneur/prism-ri)
* **Run the notebook in your browser:** [JupyterLite on GitHub Pages](https://fxcarttanneur.github.io/prism-ri/lab/index.html?path=01_ri_gross_to_net_walk.ipynb)
* **Archived releases with a DOI:** [Zenodo, DOI 10.5281/zenodo.25393819](https://doi.org/10.5281/zenodo.25393819)
* **Prism series:** [all projects and Prism Suite](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs)
* **Questions and corrections:** [GitHub issues](https://github.com/fxcarttanneur/prism-ri/issues)
* **Author:** Francois-Xavier Cart-Tanneur, Independent Consultant ([@fxcarttanneur](https://github.com/fxcarttanneur))

Prism-RI is released under the [MIT licence](https://github.com/fxcarttanneur/prism-ri/blob/main/LICENSE). All data in this
documentation is synthetic.
