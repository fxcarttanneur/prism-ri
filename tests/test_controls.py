"""Unit tests for the eight control gates CTL-01..CTL-08.

Each gate must pass on the clean close and raise its own exception once the identity it guards is
broken. The corruptions are small (one cent or one basis point) to prove the 1e-6 CHF tolerance.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from prism_ri import assumptions as A
from prism_ri import controls as C
from prism_ri import exceptions as X
from prism_ri.audit_pack import build_audit_pack
from prism_ri.ri_bridge import DRIVERS, CloseResult

CENT = 0.01


def test_all_controls_pass(close: CloseResult) -> None:
    results = C.run_all_controls(close, raise_on_failure=True)
    assert [r.control_id for r in results] == [f"CTL-0{i}" for i in range(1, 9)]
    for r in results:
        assert r.passed, r.failures
        assert r.checks > 0
        assert r.max_abs_diff <= A.TOL_CHF


@pytest.mark.parametrize("ctl", C.CONTROLS, ids=lambda f: f.__name__[:5].upper())
def test_each_control_passes(close: CloseResult, ctl) -> None:  # type: ignore[no-untyped-def]
    assert ctl(close, raise_on_failure=True).passed


# CTL-01 -------------------------------------------------------------------------------------
def test_ctl01_detects_ceded_premium_leak(tampered: CloseResult) -> None:
    tampered.engine.ceded["MOT_QS30"].earned_l[2] += CENT
    with pytest.raises(X.TreatyConservationError):
        C.ctl01_treaty_conservation(tampered)


def test_ctl01_detects_ceded_claims_above_gross(tampered: CloseResult) -> None:
    c = tampered.engine.ceded["CLB_QS40"]
    g = tampered.engine.gross["COMLIAB"]
    c.incurred[3] = g.incurred[3] * 1.01
    with pytest.raises(X.TreatyConservationError):
        C.ctl01_treaty_conservation(tampered)


# CTL-02 -------------------------------------------------------------------------------------
def test_ctl02_detects_b65_b66_mismatch(tampered: CloseResult) -> None:
    tampered.engine.gross["PROPERTY"].maint[1] += CENT
    with pytest.raises(X.CommissionTieOutError):
        C.ctl02_commission_expense(tampered)


def test_ctl02_detects_commission_split_error(tampered: CloseResult) -> None:
    tampered.engine.ceded["MOT_QS30"].comm_var[2] += CENT
    with pytest.raises(X.CommissionTieOutError):
        C.ctl02_commission_expense(tampered)


# CTL-03 -------------------------------------------------------------------------------------
def test_ctl03_detects_missing_reinstatement(tampered: CloseResult) -> None:
    tampered.engine.ceded["PRP_CAT15X5"].reinst[A.CAT_EVENT_T] -= CENT
    with pytest.raises(X.ReinstatementError):
        C.ctl03_reinstatements(tampered)


def test_cat_event_triggers_reinstatement(close: CloseResult) -> None:
    cat = close.engine.ceded["PRP_CAT15X5"]
    assert cat.reinst[A.CAT_EVENT_T] > 0
    rec = next(r for r in cat.xol if r.event_id.startswith("CAT"))
    assert 0 < rec.recovery <= A.TREATY_BY_ID["PRP_CAT15X5"].limit


# CTL-04 -------------------------------------------------------------------------------------
def test_ctl04_detects_aic_discount_error(tampered: CloseResult) -> None:
    tampered.valuation.held["CLB_QS40"].aic.stock[4] *= 1.0 + 1e-4
    with pytest.raises(X.ValuationTieOutError):
        C.ctl04_aic_discounting(tampered)


def test_ctl04_detects_rfie_leak(tampered: CloseResult) -> None:
    tampered.valuation.held["MOT_QS30"].aic.finance[2] += CENT
    with pytest.raises(X.ValuationTieOutError):
        C.ctl04_aic_discounting(tampered)


# CTL-05 -------------------------------------------------------------------------------------
def test_ctl05_detects_negative_npr(tampered: CloseResult) -> None:
    tampered.valuation.held["PRP_SURPLUS"].npr[2] = -CENT
    with pytest.raises(X.NonPerformanceRiskError):
        C.ctl05_npr(tampered)


def test_ctl05_detects_npr_above_exposure(tampered: CloseResult) -> None:
    h = tampered.valuation.held["MOT_XL2X1"]
    h.npr[3] = h.aic.stock[3] + h.ra[3] + 1.0
    with pytest.raises(X.NonPerformanceRiskError):
        C.ctl05_npr(tampered)


# CTL-06 -------------------------------------------------------------------------------------
def test_comliab_cohort_turns_onerous_in_q3_and_q4(close: CloseResult) -> None:
    lc = close.valuation.gross["COMLIAB"].lc
    assert lc[1] == 0.0 and lc[2] == 0.0
    assert lc[3] > 0.0 and lc[4] > lc[3]  # Q3 expense shock, then Q4 yield-curve drop
    for code in ("MOTOR", "PROPERTY"):
        assert np.all(close.valuation.gross[code].lc == 0.0)


def test_ctl06_detects_loreco_mismatch(tampered: CloseResult) -> None:
    tampered.valuation.held["CLB_QS40"].loreco[4] += CENT
    with pytest.raises(X.LossRecoveryMismatchError):
        C.ctl06_loss_recovery(tampered)


def test_ctl06_detects_missing_loreco(tampered: CloseResult) -> None:
    tampered.valuation.held["CLB_QS40"].loreco[3] = 0.0
    with pytest.raises(X.LossRecoveryMismatchError):
        C.ctl06_loss_recovery(tampered)


# CTL-07 -------------------------------------------------------------------------------------
def test_bridge_sums_exactly(close: CloseResult) -> None:
    b = close.bridge
    walk = b["cr_net_lgaap"] + b[DRIVERS].sum(axis=1)
    assert np.allclose(walk, b["cr_net_ifrs17"], atol=A.TOL_RATIO, rtol=0)
    assert set(b["period"]) == {"2026Q1", "2026Q2", "2026Q3", "2026Q4", "FY2026"}
    assert set(b["lob"]) == {"MOTOR", "PROPERTY", "COMLIAB", "TOTAL"}


def test_ctl07_detects_bridge_break(tampered: CloseResult) -> None:
    tampered.bridge.loc[0, "d_aic_disc"] += 1e-6
    with pytest.raises(X.BridgeTieOutError):
        C.ctl07_bridge(tampered)


# CTL-08 -------------------------------------------------------------------------------------
def test_ctl08_detects_profit_leak(tampered: CloseResult) -> None:
    led = tampered.ledger
    led.loc[(led["lob"] == "MOTOR") & (led["t"] == 2), "profit_i"] += CENT
    with pytest.raises(X.RunOffInvarianceError):
        C.ctl08_runoff_invariance(tampered)


# Exceptions and audit pack ----------------------------------------------------------------
def test_exceptions_carry_control_ids() -> None:
    pairs = {
        X.TreatyConservationError: "CTL-01", X.CommissionTieOutError: "CTL-02",
        X.ReinstatementError: "CTL-03", X.ValuationTieOutError: "CTL-04",
        X.NonPerformanceRiskError: "CTL-05", X.LossRecoveryMismatchError: "CTL-06",
        X.BridgeTieOutError: "CTL-07", X.RunOffInvarianceError: "CTL-08",
    }
    for exc, cid in pairs.items():
        assert cid in str(exc("boom"))


def test_audit_pack_is_complete(close: CloseResult, data_dir: Path) -> None:
    results = C.run_all_controls(close)
    pack = build_audit_pack(close, results, data_dir)
    assert pack["all_controls_passed"] is True
    assert len(pack["controls"]) == 8  # type: ignore[arg-type]
    assert len(pack["bridge"]) == 20  # type: ignore[arg-type]
    assert all(pack["inputs_sha256"].values())  # type: ignore[union-attr]
    json.dumps(pack)  # serialisable
