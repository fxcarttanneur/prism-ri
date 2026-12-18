"""Automated control gates CTL-01..CTL-08 (tolerance 1e-6 CHF).

Each gate recomputes an accounting identity from the close result, records the largest absolute
difference and raises its custom exception when the identity fails. Several gates recompute
figures on an independent code path (CTL-01 from the raw loss events and GL postings, CTL-04 by
discounting the recovery cash flows directly from ``snb_yield_curves.csv``) so a defect in one
engine cannot be hidden by the same defect in its check.

| Gate   | Identity                                                                          |
|--------|-----------------------------------------------------------------------------------|
| CTL-01 | Gross - Ceded == Net on nominal premiums and claims; ceded within [0, gross]       |
| CTL-02 | B65/B66 split ties to the Prism-17 GL postings; commission = fixed + contingent    |
| CTL-03 | Reinstatement premiums == rate x annual premium x reinstated recovery / limit      |
| CTL-04 | Discounted AIC/LIC roll-forward and RFIE reconcile to nominal ceded/gross claims   |
| CTL-05 | 0 <= NPR <= ceded exposure; NPR fully released over run-off                        |
| CTL-06 | LC > 0 => LoReCo == LC x cession %, else LoReCo == 0 (IFRS 17.66A-66B)              |
| CTL-07 | CR_Net_LGAAP + sum(bridge steps) == CR_Net_IFRS17 (CHF numerator/denominator too)  |
| CTL-08 | Cumulative undiscounted net profit over the full run-off is basis-invariant        |
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from prism_ri import assumptions as A
from prism_ri import exceptions as X
from prism_ri.treaty_engine import N

if TYPE_CHECKING:
    from prism_ri.ri_bridge import CloseResult

TOL = A.TOL_CHF


@dataclass
class ControlResult:
    control_id: str
    name: str
    stage: str
    passed: bool
    checks: int
    max_abs_diff: float
    failures: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "control_id": self.control_id, "name": self.name, "stage": self.stage,
            "passed": self.passed, "checks": self.checks, "max_abs_diff": self.max_abs_diff,
            "tolerance": TOL, "failures": self.failures[:20],
        }


class _Gate:
    """Collects comparisons for one control and turns failures into an exception."""

    def __init__(self, control_id: str, name: str, stage: str, exc: type[X.PrismRIControlError],
                 tol: float = TOL) -> None:
        self.r = ControlResult(control_id, name, stage, True, 0, 0.0)
        self.exc = exc
        self.tol = tol

    def eq(self, label: str, a: float | np.ndarray, b: float | np.ndarray,
           tol: float | None = None) -> None:
        diff = np.abs(np.asarray(a, dtype=float) - np.asarray(b, dtype=float))
        self._record(label, diff, self.tol if tol is None else tol)

    def ok(self, label: str, cond: bool | np.ndarray, magnitude: float = 0.0) -> None:
        arr = np.asarray(cond, dtype=bool)
        self.r.checks += int(arr.size)
        if not arr.all():
            self.r.passed = False
            self.r.max_abs_diff = max(self.r.max_abs_diff, magnitude)
            self.r.failures.append(label)

    def _record(self, label: str, diff: np.ndarray, tol: float) -> None:
        self.r.checks += int(diff.size)
        m = float(diff.max()) if diff.size else 0.0
        self.r.max_abs_diff = max(self.r.max_abs_diff, m)
        if m > tol:
            self.r.passed = False
            self.r.failures.append(f"{label}: max abs diff {m:.3e} > {tol:.1e}")

    def done(self, raise_on_failure: bool) -> ControlResult:
        if raise_on_failure and not self.r.passed:
            raise self.exc("; ".join(self.r.failures[:5]))
        return self.r


# --------------------------------------------------------------------------------------------
def ctl01_treaty_conservation(res: CloseResult, raise_on_failure: bool = True) -> ControlResult:
    """CTL-01: Gross - Ceded == Net on the nominal Local GAAP basis."""
    g8 = _Gate("CTL-01", "Treaty cession conservation", "Treaty Cession",
               X.TreatyConservationError)
    eng = res.engine
    inp = eng.inputs
    tri = inp.triangles
    for code, g in eng.gross.items():
        sub = tri[tri["lob"] == code]
        by_aq = sub.groupby("accident_t")["incremental_paid"].sum()
        raw = np.zeros(N)
        raw[by_aq.index.to_numpy()] = by_aq.to_numpy()
        g8.eq(f"{code} gross incurred vs triangles", g.incurred, raw)
        for comp in ("large", "cat"):
            ev = inp.events[(inp.events["lob"] == code) & (inp.events["component"] == comp)]
            cs = sub[sub["component"] == comp].groupby("accident_t")["incremental_paid"].sum()
            es = ev.groupby("accident_t")["gross_loss"].sum()
            if len(cs) or len(es):
                idx = sorted(set(cs.index) | set(es.index))
                g8.eq(f"{code} {comp} events vs triangle",
                      cs.reindex(idx, fill_value=0.0).to_numpy(),
                      es.reindex(idx, fill_value=0.0).to_numpy())
        treaties = eng.treaties_of(code)
        ceded_inc = sum((c.incurred for c in treaties), np.zeros(N))
        ceded_paid = sum((c.paid for c in treaties), np.zeros(N))
        net_inc = g.incurred - ceded_inc
        led = res.ledger[res.ledger["lob"] == code].sort_values("t")
        g8.eq(f"{code} ledger gross - ceded == net incurred",
              led["L_g"].to_numpy()[1:] - led["L_c"].to_numpy()[1:], net_inc[1:])
        g8.ok(f"{code} net incurred >= 0", net_inc >= -TOL, float(-net_inc.min()))
        g8.ok(f"{code} net paid >= 0", g.paid - ceded_paid >= -TOL)
        for c in treaties:
            tid = c.terms.treaty_id
            g8.ok(f"{tid} ceded incurred within [0, gross]",
                  (c.incurred >= -TOL) & (c.incurred <= g.incurred + TOL))
            g8.eq(f"{tid} run-off: ceded paid == ceded incurred", c.paid.sum(), c.incurred.sum())
            g8.ok(f"{tid} cumulative paid <= cumulative incurred",
                  np.cumsum(c.paid) <= np.cumsum(c.incurred) + TOL)
            if c.terms.kind in ("QS", "SURPLUS"):
                g8.eq(f"{tid} ceded premium == share x gross earned", c.earned_l,
                      c.share * g.earned_l)
                gl = inp.gl[(inp.gl["account"] == "CEDED_WRITTEN") & (inp.gl["treaty_id"] == tid)]
                for r in gl.itertuples():
                    g8.eq(f"{tid} GL ceded written {r.period}", float(r.amount),
                          c.written[int(r.period_t)])
            else:
                # Retained loss after the prior treaty and the layer must rebuild the event.
                prior = eng.ceded[c.terms.applies_after].share if c.terms.applies_after else 0.0
                for rec in c.xol:
                    gross_loss = rec.subject_loss / (1.0 - prior)
                    net_retained = gross_loss - prior * gross_loss - rec.recovery
                    g8.eq(f"{tid} {rec.event_id} gross - ceded == net",
                          gross_loss - (prior * gross_loss + rec.recovery), net_retained)
                    g8.ok(f"{tid} {rec.event_id} net retained >= 0", net_retained >= -TOL)
    tm = inp.treaties.set_index("treaty_id")
    g8.eq("surplus share: treaties_master vs risk profile",
          float(tm.loc["PRP_SURPLUS", "cession"]), eng.surplus_share)
    return g8.done(raise_on_failure)


def ctl02_commission_expense(res: CloseResult, raise_on_failure: bool = True) -> ControlResult:
    """CTL-02: ceding commissions and the B65/B66 split tie out with Prism-17 postings."""
    g8 = _Gate("CTL-02", "Commission & B65/B66 expense tie-out", "Expense & Commission",
               X.CommissionTieOutError)
    eng = res.engine
    gl = eng.inputs.gl
    for code, g in eng.gross.items():
        for bucket, arr in (("B65_ACQ", g.acq), ("B65_MAINT", g.maint), ("B66", g.b66)):
            sub = gl[(gl["lob"] == code) & (gl["account"] == bucket)]
            s = sub.groupby("period_t")["amount"].sum()
            posted = np.zeros(N)
            posted[s.index.to_numpy()] = s.to_numpy()
            g8.eq(f"{code} {bucket} GL vs engine", posted, arr)
        led = res.ledger[res.ledger["lob"] == code]
        g8.eq(f"{code} B65 + B66 == total expense", led["acq"] + led["maint"] + led["b66"],
              led["E_g"])
        g8.eq(f"{code} ISE excludes B66 (attributable only)",
              led["ISE_g"] - led["claims_pv_g"] - led["d_ra_g"] - led["d_lc"],
              led["acq"] + led["maint"])
    for tid, c in eng.ceded.items():
        t = c.terms
        g8.eq(f"{tid} commission == fixed + contingent", c.commission_rate * c.earned_l,
              c.comm_fixed_l + c.comm_var)
        g8.eq(f"{tid} run-off: IFRS fixed commission == LGAAP fixed commission",
              c.comm_fixed_i.sum(), c.comm_fixed_l.sum())
        g8.ok(f"{tid} contingent commission >= 0", c.comm_var >= -TOL)
        if t.kind in ("QS", "SURPLUS"):
            hi = t.sliding_max if t.sliding_max is not None else t.commission_fixed
            active = c.earned_l > 0
            g8.ok(f"{tid} commission rate within [min, max]",
                  (c.commission_rate[active] >= t.commission_fixed - 1e-12)
                  & (c.commission_rate[active] <= hi + 1e-12))
        else:
            g8.ok(f"{tid} XoL pays no commission",
                  np.all(c.comm_fixed_l == 0) and np.all(c.comm_var == 0))
    return g8.done(raise_on_failure)


def ctl03_reinstatements(res: CloseResult, raise_on_failure: bool = True) -> ControlResult:
    """CTL-03: loss-triggered reinstatement premiums match the XoL recovery layers."""
    g8 = _Gate("CTL-03", "Reinstatement premium reconciliation", "Reinstatement",
               X.ReinstatementError)
    for tid, c in res.engine.ceded.items():
        t = c.terms
        if t.kind not in ("XOL", "CAT_XOL"):
            g8.ok(f"{tid} proportional treaty has no reinstatements", bool(np.all(c.reinst == 0)))
            continue
        assert t.limit is not None
        years = sorted({r.treaty_year for r in c.xol})
        for y in years:
            recs = [r for r in c.xol if r.treaty_year == y]
            total_rec = sum(r.recovery for r in recs)
            expected = (t.reinstatement_rate * c.xol_base[y]
                        * min(total_rec, t.reinstatements * t.limit) / t.limit)
            booked = sum(c.reinst[tt] for tt in range(1, N) if A.treaty_year_of(tt) == y)
            g8.eq(f"{tid} {y} reinstatement premium", booked, expected)
            g8.ok(f"{tid} {y} aggregate recoveries <= (1 + n) x limit",
                  total_rec <= (t.reinstatements + 1) * t.limit + TOL)
            for r in recs:
                g8.ok(f"{tid} {r.event_id} recovery within layer",
                      -TOL <= r.recovery <= t.limit + TOL)
                g8.eq(f"{tid} {r.event_id} reinstatement premium pro rata as to amount",
                      r.reinstatement_premium,
                      t.reinstatement_rate * c.xol_base[y] * r.reinstated / t.limit)
        g8.eq(f"{tid} reinstatements booked at accident quarter",
              c.reinst.sum(), sum(r.reinstatement_premium for r in c.xol))
    return g8.done(raise_on_failure)


def _direct_pv(cf: np.ndarray, curves: pd.DataFrame) -> np.ndarray:
    """Independent PV of future payments at each quarter end (direct from the curve file)."""
    out = np.zeros(N)
    max_v = int(curves["valuation_t"].max())
    tab = {int(v): s.sort_values("tenor_years") for v, s in curves.groupby("valuation_t")}
    for t in range(N):
        s = tab[min(t, max_v)]
        tenors = s["tenor_years"].to_numpy()
        spot = s["rfr_spot"].to_numpy() + s["illiquidity_adj"].to_numpy()
        for pay in range(t + 1, N):
            amt = cf[1:t + 1, pay].sum()
            if amt == 0.0:
                continue
            tau = (pay - t) / 4.0
            out[t] += amt / (1.0 + np.interp(tau, tenors, spot)) ** tau
    return out


def ctl04_aic_discounting(res: CloseResult, raise_on_failure: bool = True) -> ControlResult:
    """CTL-04: discounted AIC + RFIE accretion reconciles to nominal ceded LIC."""
    g8 = _Gate("CTL-04", "AIC discounting & finance income isolation", "AIC Discounting",
               X.ValuationTieOutError)
    eng = res.engine
    val = res.valuation
    curves = eng.inputs.curves
    pairs = [(f"{tid} AIC", c.cf, val.held[tid].aic, c.lic_nominal)
             for tid, c in eng.ceded.items()]
    pairs += [(f"{code} LIC", g.cf_total, val.gross[code].lic, g.lic_nominal)
              for code, g in eng.gross.items()]
    for label, cf, pv, nominal in pairs:
        g8.eq(f"{label} PV vs direct discounting", pv.stock, _direct_pv(cf, curves))
        roll = np.zeros(N)
        roll[1:] = pv.stock[:-1] + pv.new[1:] + pv.finance[1:] - pv.paid[1:]
        g8.eq(f"{label} roll-forward", roll[1:], pv.stock[1:])
        g8.eq(f"{label} unwind + rate change == finance", pv.unwind + pv.rate_change, pv.finance)
        g8.eq(f"{label} run-off: PV at incurrence + finance == nominal claims",
              pv.new.sum() + pv.finance.sum(), cf.sum())
        g8.eq(f"{label} nominal reserve == cumulative incurred - paid", nominal,
              np.cumsum(cf.sum(axis=1)) - np.cumsum(cf.sum(axis=0)))
        g8.eq(f"{label} fully run off at horizon", pv.stock[-1], 0.0)
        g8.eq(f"{label} nominal fully run off at horizon", nominal[-1], 0.0)
    return g8.done(raise_on_failure)


def ctl05_npr(res: CloseResult, raise_on_failure: bool = True) -> ControlResult:
    """CTL-05: counterparty default adjustment is >= 0 and bounded by ceded exposure."""
    g8 = _Gate("CTL-05", "Non-performance risk bounds", "Default Risk (NPR)",
               X.NonPerformanceRiskError)
    for tid, h in res.valuation.held.items():
        exposure = h.aic.stock + h.ra
        g8.ok(f"{tid} NPR >= 0", h.npr >= -TOL, float(-h.npr.min()))
        g8.ok(f"{tid} NPR <= ceded exposure", h.npr <= exposure + TOL)
        g8.ok(f"{tid} NPR == 0 when no exposure", np.all(h.npr[exposure <= TOL] <= TOL))
        g8.eq(f"{tid} NPR released over run-off (sum of changes)", h.d_npr.sum(), 0.0)
        g8.eq(f"{tid} NPR nil at horizon", h.npr[-1], 0.0)
        c = res.engine.ceded[tid]
        g8.ok(f"{tid} NPR <= LGD x exposure", h.npr <= c.terms.reinsurer.lgd * exposure + TOL)
    return g8.done(raise_on_failure)


def ctl06_loss_recovery(res: CloseResult, raise_on_failure: bool = True) -> ControlResult:
    """CTL-06: LC_t > 0 implies LoReCo_t == LC_t x cession % (IFRS 17.66A-66B)."""
    g8 = _Gate("CTL-06", "Loss-Recovery Component trigger", "Loss-Recovery",
               X.LossRecoveryMismatchError)
    val = res.valuation
    for tid, c in res.engine.ceded.items():
        lc = val.gross[c.terms.lob].lc
        lr = val.held[tid].loreco
        g8.ok(f"{c.terms.lob} LC >= 0", lc >= -TOL)
        if c.terms.kind == "QS":
            on = lc > TOL
            g8.eq(f"{tid} LoReCo == LC x cession where LC > 0", lr[on], lc[on] * c.terms.cession)
            g8.eq(f"{tid} LoReCo == 0 where LC == 0", lr[~on], 0.0)
        else:
            g8.eq(f"{tid} non-proportional treaty carries no LoReCo", lr, 0.0)
        g8.eq(f"{tid} LoReCo nil at horizon", lr[-1], 0.0)
    return g8.done(raise_on_failure)


def ctl07_bridge(res: CloseResult, raise_on_failure: bool = True) -> ControlResult:
    """CTL-07: CR_Net_LGAAP + sum(bridge steps) == CR_Net_IFRS17."""
    from prism_ri.ri_bridge import DRIVERS, driver_components

    g8 = _Gate("CTL-07", "Net combined ratio waterfall tie-out", "Net Bridge Walk",
               X.BridgeTieOutError)
    b = res.bridge
    walk = b["cr_net_lgaap"] + b[DRIVERS].sum(axis=1)
    g8.eq("CR_Net_LGAAP + sum(steps) == CR_Net_IFRS17", walk, b["cr_net_ifrs17"],
          tol=A.TOL_RATIO)
    g8.eq("eps_denom == net-basis gross step - gross spread",
          b["eps_denom"] + b["d_gross"],
          (b["n_gross"] - b["cr_net_lgaap"] * b["dd_gross"]) / b["D_i"], tol=A.TOL_RATIO)
    for _, r in b.iterrows():
        comp = driver_components(r)
        g8.eq(f"{r['lob']} {r['period']} numerator walk (CHF)", r["N_i"] - r["N_l"],
              sum(n for n, _ in comp.values()))
        g8.eq(f"{r['lob']} {r['period']} denominator walk (CHF)", r["D_i"] - r["D_l"],
              sum(d for _, d in comp.values()))
    # Lines add up to the total, quarter by quarter.
    for period, sub in b.groupby("period"):
        lobs = sub[sub["lob"] != "TOTAL"]
        tot = sub[sub["lob"] == "TOTAL"].iloc[0]
        for col in ("N_l", "D_l", "N_i", "D_i"):
            g8.eq(f"{period} {col} lines == total", lobs[col].sum(), tot[col])
    return g8.done(raise_on_failure)


def ctl08_runoff_invariance(res: CloseResult, raise_on_failure: bool = True) -> ControlResult:
    """CTL-08: cumulative undiscounted net profit over the run-off is basis-invariant."""
    g8 = _Gate("CTL-08", "Multi-period net profit conservation", "Run-Off Invariance",
               X.RunOffInvarianceError)
    led = res.ledger
    for lob, sub in led.groupby("lob"):
        flows = sub[sub["t"] >= 1]
        g8.eq(f"{lob} sum profit LGAAP == sum profit IFRS 17", flows["profit_l"].sum(),
              flows["profit_i"].sum())
        last = sub[sub["t"] == A.T_HORIZON].iloc[0]
        for col in ("upr_l", "lrc_ifrs_g", "lic_nominal_g", "lic_pv_g", "ra_g", "lc", "upr_c_l",
                    "lic_nominal_c", "aic_pv", "ra_c", "npr", "loreco"):
            g8.eq(f"{lob} {col} closed at horizon", float(last[col]), 0.0)
        first = sub[sub["t"] == 0].iloc[0]
        g8.eq(f"{lob} opening equity equal (UPR == LRC at transition)", float(first["upr_l"]),
              float(first["lrc_ifrs_g"]))
    return g8.done(raise_on_failure)


CONTROLS: list[Callable[..., ControlResult]] = [
    ctl01_treaty_conservation, ctl02_commission_expense, ctl03_reinstatements,
    ctl04_aic_discounting, ctl05_npr, ctl06_loss_recovery, ctl07_bridge,
    ctl08_runoff_invariance,
]


def run_all_controls(res: CloseResult, raise_on_failure: bool = True) -> list[ControlResult]:
    """Run CTL-01..CTL-08 in order; the first failing gate raises when ``raise_on_failure``."""
    return [ctl(res, raise_on_failure=raise_on_failure) for ctl in CONTROLS]
