"""Treaty cash-flow engine: gross Local GAAP ledger and the cession of every treaty held.

The engine works on the nominal (undiscounted) basis shared by both ledgers. It produces

* the gross ledger per line of business: written, earned (Local GAAP pro rata and IFRS 17
  revenue pattern, IFRS 17.B126), incurred claims by accident quarter, paid claims, and the B65/B66
  expense split received from Prism-17;
* the ceded ledger per treaty: ceded earned premium (Local GAAP mirrors the gross earning), the
  IFRS 17 allocation of reinsurance premiums (IFRS 17.69-70 with the contract boundary of
  IFRS 17.34), ceding commissions split into the non-contingent part (a reduction of premiums paid,
  IFRS 17.86) and the claims-contingent sliding-scale part, reinstatement premiums (contingent on
  claims, IFRS 17.86), ceded incurred claims and ceded recovery cash flows.

Cash flows are stored as matrices ``cf[aq, s]``: amount paid at the end of calendar quarter ``s``
for claims of accident quarter ``aq`` (both quarter indices, see ``assumptions``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from prism_ri import assumptions as A
from prism_ri.paths import DATA_DIR

T = A.T_HORIZON
N = T + 1  # array length: index 0 = opening date 31.12.2025


@dataclass
class Inputs:
    """The synthetic input files (``data/synthetic``)."""

    treaties: pd.DataFrame
    profile: pd.DataFrame
    triangles: pd.DataFrame
    events: pd.DataFrame
    gl: pd.DataFrame
    curves: pd.DataFrame


def load_inputs(data_dir: Path | str = DATA_DIR) -> Inputs:
    d = Path(data_dir)
    return Inputs(
        treaties=pd.read_csv(d / "treaties_master.csv"),
        profile=pd.read_csv(d / "property_risk_profile.csv"),
        triangles=pd.read_csv(d / "gross_triangles_q1_q4.csv"),
        events=pd.read_csv(d / "loss_events.csv"),
        gl=pd.read_csv(d / "gl_ceded_postings.csv", keep_default_na=False),
        curves=pd.read_csv(d / "snb_yield_curves.csv"),
    )


def _zeros() -> np.ndarray:
    return np.zeros(N)


@dataclass
class GrossLob:
    """Gross nominal ledger of one line of business."""

    lob: A.LobAssumptions
    written: dict[int, float]  # by underwriting cohort u
    earned_l: np.ndarray  # Local GAAP earned premium (pro rata temporis)
    isr: np.ndarray  # IFRS 17 insurance revenue (PAA, IFRS 17.B126)
    upr_l: np.ndarray  # Local GAAP unearned premium reserve at quarter end
    lrc_ifrs: np.ndarray  # IFRS 17 LRC excluding the loss component at quarter end
    cf: dict[str, np.ndarray]  # cash-flow matrix per claim component
    incurred: np.ndarray  # ultimate claims booked at the accident quarter (nominal)
    paid: np.ndarray
    acq: np.ndarray  # B65 acquisition (attributable)
    maint: np.ndarray  # B65 maintenance (attributable)
    b66: np.ndarray  # B66 overheads (non-attributable, outside insurance service result)

    @property
    def cf_total(self) -> np.ndarray:
        return sum(self.cf.values(), np.zeros((N, N)))

    @property
    def expenses(self) -> np.ndarray:
        return self.acq + self.maint + self.b66

    @property
    def lic_nominal(self) -> np.ndarray:
        return np.cumsum(self.incurred) - np.cumsum(self.paid)

    def earned_l_cohort(self, u: int, t: int) -> float:
        return self.written[u] / 4.0 if u <= t <= u + 3 else 0.0

    def isr_cohort(self, u: int, t: int) -> float:
        if not (u <= t <= u + 3):
            return 0.0
        if self.lob.ifrs_seasonal and u in A.COHORTS_2026:
            return self.written[u] * A.SEASON[A.season_of(t)]
        return self.written[u] / 4.0


@dataclass
class XolRecovery:
    """One loss recovered from an excess-of-loss layer."""

    event_id: str
    accident_t: int
    treaty_year: int
    subject_loss: float  # loss to the layer, after the prior treaty's cession
    recovery: float
    reinstated: float  # part of the recovery that consumed a paid reinstatement
    reinstatement_premium: float


@dataclass
class CededTreaty:
    """Ceded nominal ledger of one treaty held."""

    terms: A.TreatyTerms
    share: float  # QS / effective surplus cession (0 for XoL)
    earned_l: np.ndarray  # Local GAAP ceded earned premium (mirrors gross earning)
    alloc_i: np.ndarray  # IFRS 17 allocation of reinsurance premiums paid
    written: dict[int, float]
    comm_fixed_l: np.ndarray  # non-contingent commission, Local GAAP timing
    comm_fixed_i: np.ndarray  # non-contingent commission, IFRS 17 timing (reduces premium)
    comm_var: np.ndarray  # claims-contingent sliding-scale commission (IFRS 17.86: recoveries)
    commission_rate: np.ndarray
    reinst: np.ndarray  # reinstatement premiums (contingent on claims)
    cf: np.ndarray  # ceded recovery cash-flow matrix
    incurred: np.ndarray  # ceded incurred claims, nominal, at the accident quarter
    paid: np.ndarray
    upr_l: np.ndarray  # Local GAAP ceded unearned premium
    xol: list[XolRecovery] = field(default_factory=list)
    xol_base: dict[int, float] = field(default_factory=dict)  # annual premium by treaty year

    @property
    def comm_l(self) -> np.ndarray:
        return self.comm_fixed_l + self.comm_var

    @property
    def lic_nominal(self) -> np.ndarray:
        return np.cumsum(self.incurred) - np.cumsum(self.paid)


@dataclass
class EngineResult:
    gross: dict[str, GrossLob]
    ceded: dict[str, CededTreaty]
    surplus_share: float
    inputs: Inputs

    def treaties_of(self, lob: str) -> list[CededTreaty]:
        return [c for c in self.ceded.values() if c.terms.lob == lob]


def _build_gross(lob: A.LobAssumptions, inp: Inputs) -> GrossLob:
    gl = inp.gl[(inp.gl["lob"] == lob.code) & (inp.gl["account"] == "GWP")]
    written = {int(r.period_t): float(r.amount) for r in gl.itertuples()}
    g = GrossLob(
        lob=lob, written=written, earned_l=_zeros(), isr=_zeros(), upr_l=_zeros(),
        lrc_ifrs=_zeros(), cf={}, incurred=_zeros(), paid=_zeros(), acq=_zeros(),
        maint=_zeros(), b66=_zeros(),
    )
    for t in range(1, N):
        g.earned_l[t] = sum(g.earned_l_cohort(u, t) for u in A.ALL_COHORTS)
        g.isr[t] = sum(g.isr_cohort(u, t) for u in A.ALL_COHORTS)
    for t in range(N):
        g.upr_l[t] = sum(
            written[u] - sum(g.earned_l_cohort(u, s) for s in range(u, t + 1))
            for u in A.ALL_COHORTS if u <= t
        )
        g.lrc_ifrs[t] = sum(
            written[u]
            - sum(g.earned_l_cohort(u, s) if u <= 0 else g.isr_cohort(u, s)
                  for s in range(u, t + 1))
            for u in A.ALL_COHORTS if u <= t
        )
    tri = inp.triangles[inp.triangles["lob"] == lob.code]
    for comp, sub in tri.groupby("component"):
        m = np.zeros((N, N))
        np.add.at(m, (sub["accident_t"].to_numpy(), sub["calendar_t"].to_numpy()),
                  sub["incremental_paid"].to_numpy())
        g.cf[str(comp)] = m
    cf = g.cf_total
    g.incurred = cf.sum(axis=1)
    g.paid = cf.sum(axis=0)
    for t in range(1, N):
        g.acq[t] = lob.acq_ratio * written[t] if t in A.COHORTS_2026 else 0.0
        g.maint[t] = lob.maint_ratio_at(t) * g.earned_l[t]
        g.b66[t] = lob.overhead_ratio * g.earned_l[t]
    return g


def _treaty_year_base(terms: A.TreatyTerms, g: GrossLob) -> dict[int, float]:
    assert terms.rate_on_subject is not None
    base: dict[int, float] = {}
    for t in range(1, N):
        y = A.treaty_year_of(t)
        base[y] = base.get(y, 0.0) + terms.rate_on_subject * g.earned_l[t]
    return base


def _xol(terms: A.TreatyTerms, g: GrossLob, prior_share: float, inp: Inputs) -> CededTreaty:
    """Per-occurrence / per-event XoL on the loss retained after the prior proportional treaty."""
    assert terms.priority is not None and terms.limit is not None
    assert terms.rate_on_subject is not None
    pattern = np.array(g.lob.pattern_large)
    c = CededTreaty(
        terms=terms, share=0.0, earned_l=terms.rate_on_subject * g.earned_l,
        alloc_i=terms.rate_on_subject * g.isr, written={}, comm_fixed_l=_zeros(),
        comm_fixed_i=_zeros(), comm_var=_zeros(), commission_rate=_zeros(), reinst=_zeros(),
        cf=np.zeros((N, N)), incurred=_zeros(), paid=_zeros(), upr_l=_zeros(),
    )
    c.xol_base = _treaty_year_base(terms, g)
    ev = inp.events[inp.events["lob"] == g.lob.code].sort_values(["accident_t", "event_id"])
    used: dict[int, float] = {}
    reinstated: dict[int, float] = {}
    for e in ev.itertuples():
        t = int(e.accident_t)
        y = A.treaty_year_of(t)
        subject = (1.0 - prior_share) * float(e.gross_loss)
        layer = min(max(subject - terms.priority, 0.0), terms.limit)
        capacity = (terms.reinstatements + 1) * terms.limit - used.get(y, 0.0)
        rec = min(layer, max(capacity, 0.0))
        rein_amt = min(rec, max(terms.reinstatements * terms.limit - reinstated.get(y, 0.0), 0.0))
        rein_prem = terms.reinstatement_rate * c.xol_base[y] * rein_amt / terms.limit
        used[y] = used.get(y, 0.0) + rec
        reinstated[y] = reinstated.get(y, 0.0) + rein_amt
        c.xol.append(XolRecovery(str(e.event_id), t, y, subject, rec, rein_amt, rein_prem))
        c.reinst[t] += rein_prem
        for j, frac in enumerate(pattern):
            c.cf[t, t + j] += rec * frac
    c.incurred = c.cf.sum(axis=1)
    c.paid = c.cf.sum(axis=0)
    return c


def _proportional(terms: A.TreatyTerms, g: GrossLob, share: float) -> CededTreaty:
    earned_l = share * g.earned_l
    alloc_i = share * g.isr
    incurred = share * g.incurred
    rate = _zeros()
    if terms.sliding_max is not None:
        assert terms.sliding_provisional is not None and terms.sliding_pivot_lr is not None
        assert terms.sliding_slope is not None
        for t in range(1, N):
            if earned_l[t] > 0:
                lr = incurred[t] / earned_l[t]
                r = terms.sliding_provisional + terms.sliding_slope * (terms.sliding_pivot_lr - lr)
                rate[t] = min(max(r, terms.commission_fixed), terms.sliding_max)
    else:
        rate[earned_l > 0] = terms.commission_fixed
    comm_l = rate * earned_l
    comm_fixed_l = terms.commission_fixed * earned_l
    return CededTreaty(
        terms=terms, share=share, earned_l=earned_l, alloc_i=alloc_i,
        written={u: share * w for u, w in g.written.items()},
        comm_fixed_l=comm_fixed_l, comm_fixed_i=terms.commission_fixed * alloc_i,
        comm_var=comm_l - comm_fixed_l, commission_rate=rate, reinst=_zeros(),
        cf=share * g.cf_total, incurred=incurred, paid=share * g.paid, upr_l=share * g.upr_l,
    )


def run_engine(inp: Inputs | None = None, data_dir: Path | str = DATA_DIR) -> EngineResult:
    """Build the gross and ceded nominal ledgers for every line and treaty."""
    if inp is None:
        inp = load_inputs(data_dir)
    gross = {lob.code: _build_gross(lob, inp) for lob in A.LOBS}
    prof = inp.profile
    surplus_share = float((prof["premium_share"] * prof["surplus_cession"]).sum())
    ceded: dict[str, CededTreaty] = {}
    for terms in A.TREATIES:
        g = gross[terms.lob]
        if terms.kind == "QS":
            ceded[terms.treaty_id] = _proportional(terms, g, terms.cession)
        elif terms.kind == "SURPLUS":
            ceded[terms.treaty_id] = _proportional(terms, g, surplus_share)
        else:
            prior = ceded[terms.applies_after].share if terms.applies_after else 0.0
            ceded[terms.treaty_id] = _xol(terms, g, prior, inp)
    return EngineResult(gross=gross, ceded=ceded, surplus_share=surplus_share, inputs=inp)
