"""Multi-period net profit conservation (CLAUDE.md section 2, Appendix C).

Over the full run-off the cumulative undiscounted net underwriting profit is identical under
Local GAAP and IFRS 17: every difference between the ledgers is a timing difference carried by a
stock (discount, risk adjustment, loss component, Loss-Recovery Component, non-performance
adjustment, coverage-pattern deferral) that starts equal and ends at zero.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from prism_ri import assumptions as A
from prism_ri.data_generator import generate
from prism_ri.paths import DATA_DIR
from prism_ri.ri_bridge import CloseResult, run_close

STOCKS = ["upr_l", "lrc_ifrs_g", "lic_nominal_g", "lic_pv_g", "ra_g", "lc", "upr_c_l",
          "lic_nominal_c", "aic_pv", "ra_c", "npr", "loreco"]


def _cum(close: CloseResult, lob: str) -> tuple[float, float]:
    sub = close.ledger[(close.ledger["lob"] == lob) & (close.ledger["t"] >= 1)]
    return float(sub["profit_l"].sum()), float(sub["profit_i"].sum())


@pytest.mark.parametrize("lob", ["MOTOR", "PROPERTY", "COMLIAB", "TOTAL"])
def test_cumulative_net_profit_is_basis_invariant(close: CloseResult, lob: str) -> None:
    lgaap, ifrs = _cum(close, lob)
    assert abs(lgaap - ifrs) <= A.TOL_CHF


@pytest.mark.parametrize("lob", ["MOTOR", "PROPERTY", "COMLIAB", "TOTAL"])
def test_every_stock_runs_off(close: CloseResult, lob: str) -> None:
    last = close.ledger[(close.ledger["lob"] == lob) & (close.ledger["t"] == A.T_HORIZON)]
    for col in STOCKS:
        assert abs(float(last[col].iloc[0])) <= A.TOL_CHF, col


def test_quarterly_profits_differ_but_totals_agree(close: CloseResult) -> None:
    """Conservation is a run-off property: the reported quarters do differ between ledgers."""
    q = close.ledger[(close.ledger["lob"] == "TOTAL") & (close.ledger["t"].between(1, 4))]
    assert (q["profit_l"] - q["profit_i"]).abs().max() > 1_000.0


def test_profit_difference_equals_change_in_stocks(close: CloseResult) -> None:
    """Quarter by quarter, LGAAP - IFRS 17 profit is the change in the timing stocks."""
    led = close.ledger[close.ledger["lob"] == "TOTAL"].sort_values("t").reset_index(drop=True)
    # IFRS-minus-LGAAP equity: discount/RA on gross (-), LC (-), on ceded (+), NPR (-), LoReCo (+),
    # unearned-premium pattern on gross and ceded (net of fixed commission).
    equity_gap = (
        (led["lic_nominal_g"] - led["lic_pv_g"] - led["ra_g"]) - led["lc"]
        + (led["upr_l"] - led["lrc_ifrs_g"])
        - (led["lic_nominal_c"] - led["aic_pv"] - led["ra_c"]) - led["npr"] + led["loreco"]
    )
    tl = close.treaty_ledger
    ceded_pattern = (tl.assign(gap=tl["ceded_earned_l"] - tl["comm_fixed_l"]
                               - tl["alloc_i"] + tl["comm_fixed_i"])
                     .groupby("t")["gap"].sum().cumsum())
    equity_gap = equity_gap + ceded_pattern.reindex(led["t"]).to_numpy()
    diff = (led["profit_i"] - led["profit_l"]).to_numpy()
    assert np.allclose(diff[1:], np.diff(equity_gap.to_numpy()), atol=1e-5, rtol=0)


@pytest.mark.parametrize("shift", [-0.02, 0.0, 0.03])
def test_conservation_holds_under_any_discount_curve(tmp_path: Path, data_dir: Path,
                                                     shift: float) -> None:
    """Invariance must not depend on the curve: shift every spot rate and re-run."""
    for f in data_dir.iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())
    curves = pd.read_csv(tmp_path / "snb_yield_curves.csv")
    curves["rfr_spot"] += shift
    curves.to_csv(tmp_path / "snb_yield_curves.csv", index=False, float_format="%.10f")
    res = run_close(tmp_path, enforce_controls=True)
    for lob in ("MOTOR", "PROPERTY", "COMLIAB", "TOTAL"):
        lgaap, ifrs = _cum(res, lob)
        assert abs(lgaap - ifrs) <= A.TOL_CHF


def _digest(d: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.glob("*.csv"))}


def test_generator_is_deterministic(tmp_path: Path, data_dir: Path) -> None:
    generate(tmp_path)
    assert _digest(tmp_path) == _digest(data_dir)


def test_committed_data_matches_generator(data_dir: Path) -> None:
    if not DATA_DIR.exists():
        pytest.skip("data/synthetic not generated yet")
    assert _digest(DATA_DIR) == _digest(data_dir)
