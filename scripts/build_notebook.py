"""Write notebooks/01_ri_gross_to_net_walk.ipynb (no figures are typed: every number is computed)."""

from __future__ import annotations

import json
from pathlib import Path

NB = Path(__file__).resolve().parents[1] / "notebooks" / "01_ri_gross_to_net_walk.ipynb"


def md(src: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": src.strip("\n").splitlines(True)}


def code(src: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": src.strip("\n").splitlines(True)}


cells = [
    md("""
# Prism-RI: Gross-to-Net combined ratio walk, Local GAAP ↔ IFRS 17 Reinsurance Held

This notebook runs the full synthetic FY2026 close of a CHF 500M Swiss P&C insurer in one pass:
treaty cessions (quota share, surplus, per-occurrence and catastrophe XoL), the IFRS 17
Reinsurance Contracts Held valuation (ARC, discounted AIC, non-performance risk, Loss-Recovery
Component) and the exact waterfall from the net Local GAAP combined ratio to the net IFRS 17 one.

It runs unchanged in JupyterLite (Pyodide, in your browser) and in a local Jupyter. Every number
below is computed by `prism_ri`; nothing is typed in. Methodology: see the white paper in `docs/`.
"""),
    code("""
import sys

if sys.platform == "emscripten":  # JupyterLite: install the bundled wheel
    import piplite

    await piplite.install(["prism-ri"])
"""),
    md("## 1. Generate the deterministic inputs (seed 42) and run the close with CTL-01..CTL-08"),
    code("""
from pathlib import Path

import pandas as pd

from prism_ri import assumptions as A
from prism_ri.controls import run_all_controls
from prism_ri.data_generator import generate
from prism_ri.paths import DATA_DIR
from prism_ri.ri_bridge import DRIVER_LABELS, DRIVERS, run_close

data_dir = DATA_DIR  # repository data/synthetic, or ./data/synthetic in JupyterLite
if not (data_dir / "treaties_master.csv").exists():
    generate(data_dir)
res = run_close(data_dir, enforce_controls=False)
controls = run_all_controls(res, raise_on_failure=True)
pd.DataFrame([c.to_dict() for c in controls])[["control_id", "stage", "name", "passed", "checks", "max_abs_diff"]]
"""),
    md("## 2. Treaty programme and FY2026 ceded results (CHF M)"),
    code("""
tl = res.treaty_ledger
fy = tl[tl["t"].between(1, A.N_REPORT)].groupby("treaty_id", sort=False)[
    ["ceded_earned_l", "alloc_i", "comm_fixed_l", "comm_var", "reinst", "ceded_incurred"]].sum()
ye = tl[tl["t"] == A.N_REPORT].set_index("treaty_id")[["lic_nominal_c", "aic_pv", "ra_c", "npr", "loreco"]]
(fy.join(ye) / 1e6).round(3)
"""),
    md("## 3. Gross and net combined ratios by line and quarter"),
    code("""
b = res.bridge
cols = ["cr_gross_lgaap", "cr_gross_ifrs17", "cr_net_lgaap", "cr_net_ifrs17", "delta_cr_net"]
(b.set_index(["lob", "period"])[cols] * 100).round(2)
"""),
    md("""
## 4. The exact Gross-to-Net walk

Each driver moves the net numerator by $n_k$ and the net denominator by $d_k$; its effect is
$(n_k - CR_{\\text{Net, LGAAP}}\\, d_k)/D_{\\text{Net, IFRS 17}}$, so the steps add up exactly.
"""),
    code("""
walk = b.set_index(["lob", "period"])[["cr_net_lgaap", *DRIVERS, "cr_net_ifrs17"]] * 100
walk = walk.rename(columns=DRIVER_LABELS)
walk.loc["TOTAL"].round(2).T
"""),
    code("""
import matplotlib.pyplot as plt

def waterfall(lob="TOTAL", period=f"FY{A.FIRST_YEAR}"):
    r = b.set_index(["lob", "period"]).loc[(lob, period)]
    labels = ["CR Net LGAAP", "Gross", "Treaty boundary", "Comm./reinst.", "AIC disc. & RA",
              "NPR", "Loss-Recovery", "Re-basing", "CR Net IFRS 17"]
    steps = [r[d] * 100 for d in DRIVERS]
    start = r["cr_net_lgaap"] * 100
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.bar(0, start, color="#4C6A92")
    level = start
    for i, s in enumerate(steps, start=1):
        ax.bar(i, s, bottom=level, color="#C8553D" if s > 0 else "#2A9D8F")
        level += s
    ax.bar(len(labels) - 1, r["cr_net_ifrs17"] * 100, color="#4C6A92")
    ax.set_xticks(range(len(labels)), labels, rotation=30, ha="right")
    lo = min(start, level) - 8
    ax.set_ylim(lo, max(start, level) + 4)
    ax.set_ylabel("% of net premium")
    ax.set_title(f"{lob} {period}: net combined ratio, Local GAAP → IFRS 17")
    fig.tight_layout()
    return fig

waterfall();
"""),
    md("## 5. Commercial Liability: onerous 2026 cohort and the Loss-Recovery Component (IFRS 17.66A)"),
    code("""
led = res.ledger
cl = led[(led["lob"] == "COMLIAB") & led["t"].between(1, 8)].set_index("period")
(cl[["lc", "loreco", "d_lc", "d_loreco"]] / 1e6).round(3)
"""),
    md("## 6. Multi-period net profit conservation (CTL-08)"),
    code("""
tot = led[(led["lob"] == "TOTAL") & (led["t"] >= 1)].set_index("period")
path = pd.DataFrame({"cum_profit_lgaap": tot["profit_l"].cumsum(),
                     "cum_profit_ifrs17": tot["profit_i"].cumsum()}) / 1e6
ax = path.plot(figsize=(10, 3.5), title="Cumulative net profit (CHF M): different timing, same total")
ax.set_xlabel("")
summary = led[led["t"] >= 1].groupby("lob")[["profit_l", "profit_i"]].sum()
summary["difference"] = summary["profit_l"] - summary["profit_i"]
summary
"""),
    md("""
## 7. Try it

Change an assumption in `prism_ri.assumptions` (for example the cat event size or a reinsurer's
default probability), regenerate the data and re-run: the eight control gates and the run-off
conservation must still hold.
"""),
]

nb = {"cells": cells, "metadata": {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
NB.parent.mkdir(parents=True, exist_ok=True)
NB.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
print(f"wrote {NB}")
