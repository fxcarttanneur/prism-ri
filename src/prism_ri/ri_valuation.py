"""IFRS 17 valuation: gross PAA liability and Reinsurance Contracts Held (IFRS 17.60-70A).

Gross (compatible with Prism-PC-Bridge)
    * LIC: present value of future claim payments on the current CHF curve (IFRS 17.36) plus a
      risk adjustment (IFRS 17.37). Changes in discount rates go to insurance finance
      income/expense (IFRS 17.87-88, P&L option).
    * Loss component of the 2026 Commercial Liability group under the PAA onerous test
      (IFRS 17.57-58): LC = max(0, fulfilment cash flows of the remaining coverage - LRC).

Reinsurance held
    * AIC: present value of future recoveries plus the risk adjustment for the risk transferred
      (IFRS 17.64), less the non-performance adjustment for reinsurer default (IFRS 17.63).
      Changes in non-performance risk are recognised in profit or loss (IFRS 17.67).
    * Reinsurance finance income (RFIE) isolated from the service result (IFRS 17.66(a), 87).
    * ARC under the PAA (IFRS 17.69-70A), including the Loss-Recovery Component that offsets the
      underlying loss component (IFRS 17.66A-66B, 70A): LoReCo = LC x share of claims recovered.

All present values are measured at quarter end ``t`` with the curve of valuation date
``min(t, 4)``: the run-off is valued on the 31.12.2026 curve held constant.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from prism_ri import assumptions as A
from prism_ri.treaty_engine import CededTreaty, EngineResult, GrossLob, N


class DiscountCurves:
    """CHF spot curves (risk-free + illiquidity adjustment), annual compounding."""

    def __init__(self, curves: pd.DataFrame) -> None:
        self._curves: dict[int, tuple[np.ndarray, np.ndarray]] = {}
        for t, sub in curves.groupby("valuation_t"):
            sub = sub.sort_values("tenor_years")
            spot = (sub["rfr_spot"] + sub["illiquidity_adj"]).to_numpy()
            self._curves[int(t)] = (sub["tenor_years"].to_numpy(), spot)
        self.max_t = max(self._curves)

    def spot(self, t: int, tau: float) -> float:
        tenors, spot = self._curves[min(t, self.max_t)]
        return float(np.interp(tau, tenors, spot))  # flat extrapolation at both ends

    def df(self, t: int, tau: float) -> float:
        """Discount factor at valuation quarter ``t`` for a payment ``tau`` years later."""
        if tau <= 0.0:
            return 1.0
        return float((1.0 + self.spot(t, tau)) ** (-tau))

    def df_vector(self, t: int, n: int) -> np.ndarray:
        """Discount factors for payments 0..n-1 quarters after ``t``."""
        return np.array([self.df(t, k / 4.0) for k in range(n)])


@dataclass
class PVRollForward:
    """Present-value stock of a cash-flow matrix and its roll-forward by quarter."""

    stock: np.ndarray  # PV of future payments at quarter end, accident quarters <= t
    new: np.ndarray  # PV at end of quarter t of claims incurred in accident quarter t
    paid: np.ndarray  # payments in quarter t
    finance: np.ndarray  # stock[t] - stock[t-1] - new[t] + paid[t] (accretion + rate change)
    unwind: np.ndarray  # stock[t-1] accreted one quarter on the t-1 curve
    rate_change: np.ndarray  # finance - unwind


def pv_roll_forward(cf: np.ndarray, curves: DiscountCurves) -> PVRollForward:
    stock = np.zeros(N)
    new = np.zeros(N)
    paid = cf.sum(axis=0)
    for t in range(N):
        d = curves.df_vector(t, N)
        for aq in range(1, t + 1):
            fut = cf[aq, t + 1:]
            stock[t] += float(fut @ d[1:len(fut) + 1])
        if t >= 1:
            row = cf[t, t:]
            new[t] = float(row @ d[: len(row)])
    finance = np.zeros(N)
    unwind = np.zeros(N)
    for t in range(1, N):
        finance[t] = stock[t] - stock[t - 1] - new[t] + paid[t]
        unwind[t] = stock[t - 1] * (1.0 / curves.df(t - 1, 0.25) - 1.0)
    return PVRollForward(stock, new, paid, finance, unwind, finance - unwind)


def npr_stock(cf: np.ndarray, curves: DiscountCurves, pd_annual: float, lgd: float) -> np.ndarray:
    """Expected credit loss on future recoveries: LGD x PV x cumulative default probability."""
    out = np.zeros(N)
    for t in range(N):
        d = curves.df_vector(t, N)
        k = np.arange(N)
        cum_pd = 1.0 - (1.0 - pd_annual) ** (k / 4.0)
        for aq in range(1, t + 1):
            fut = cf[aq, t + 1:]
            n = len(fut)
            out[t] += lgd * float((fut * d[1:n + 1] * cum_pd[1:n + 1]).sum())
    return out


def loss_component(g: GrossLob, curves: DiscountCurves) -> tuple[np.ndarray, np.ndarray]:
    """PAA onerous test of the 2026 group (IFRS 17.57-58). Returns (LC, fulfilment CF)."""
    lc = np.zeros(N)
    fcf = np.zeros(N)
    lob = g.lob
    if not lob.onerous_test:
        return lc, fcf
    assert lob.pricing_elr is not None
    pattern = np.array(lob.pattern_attritional)
    for t in range(1, N):
        recognised = [u for u in A.COHORTS_2026 if u <= t]
        upr = sum(g.written[u] - sum(g.earned_l_cohort(u, s) for s in range(u, t + 1))
                  for u in recognised)
        if upr <= 0.0:
            continue
        d = curves.df_vector(t, N + len(pattern))
        pv_claims = 0.0
        pv_maint = 0.0
        for i in range(1, 4):
            e = sum(g.earned_l_cohort(u, t + i) for u in recognised)
            if e == 0.0:
                continue
            pv_claims += lob.pricing_elr * e * float(pattern @ d[i:i + len(pattern)])
            pv_maint += lob.maint_ratio_at(t) * e * d[i]
        fcf[t] = pv_claims * (1.0 + lob.ra_pct) + pv_maint
        lc[t] = max(0.0, fcf[t] - upr)
    return lc, fcf


@dataclass
class GrossValuation:
    lic: PVRollForward
    ra: np.ndarray
    lc: np.ndarray
    fcf_remaining: np.ndarray

    @property
    def d_ra(self) -> np.ndarray:
        return np.diff(self.ra, prepend=0.0)

    @property
    def d_lc(self) -> np.ndarray:
        return np.diff(self.lc, prepend=0.0)


@dataclass
class HeldValuation:
    """IFRS 17 measurement of one reinsurance contract held."""

    aic: PVRollForward
    ra: np.ndarray  # risk adjustment for the risk transferred (IFRS 17.64)
    npr: np.ndarray  # non-performance adjustment (IFRS 17.63), a deduction from the asset
    loreco: np.ndarray  # Loss-Recovery Component (IFRS 17.66A-66B)
    arc: np.ndarray  # asset for remaining coverage incl. LoReCo, net of fixed commission

    @property
    def aic_total(self) -> np.ndarray:
        return self.aic.stock + self.ra - self.npr

    @property
    def d_ra(self) -> np.ndarray:
        return np.diff(self.ra, prepend=0.0)

    @property
    def d_npr(self) -> np.ndarray:
        return np.diff(self.npr, prepend=0.0)

    @property
    def d_loreco(self) -> np.ndarray:
        return np.diff(self.loreco, prepend=0.0)


@dataclass
class ValuationResult:
    curves: DiscountCurves
    gross: dict[str, GrossValuation]
    held: dict[str, HeldValuation]


def value_held(c: CededTreaty, g: GrossLob, gv: GrossValuation,
               curves: DiscountCurves) -> HeldValuation:
    aic = pv_roll_forward(c.cf, curves)
    ra = g.lob.ra_pct * aic.stock
    npr = npr_stock(c.cf, curves, c.terms.reinsurer.pd_annual, c.terms.reinsurer.lgd)
    # IFRS 17.66A: the recovery equals the underlying loss x % of claims the treaty recovers.
    loreco = c.share * gv.lc if c.terms.kind == "QS" else np.zeros(N)
    arc = (1.0 - c.terms.commission_fixed) * c.share * g.lrc_ifrs + loreco
    return HeldValuation(aic=aic, ra=ra, npr=npr, loreco=loreco, arc=arc)


def run_valuation(eng: EngineResult) -> ValuationResult:
    curves = DiscountCurves(eng.inputs.curves)
    gross: dict[str, GrossValuation] = {}
    for code, g in eng.gross.items():
        lic = pv_roll_forward(g.cf_total, curves)
        lc, fcf = loss_component(g, curves)
        gross[code] = GrossValuation(lic=lic, ra=g.lob.ra_pct * lic.stock, lc=lc,
                                     fcf_remaining=fcf)
    held = {
        tid: value_held(c, eng.gross[c.terms.lob], gross[c.terms.lob], curves)
        for tid, c in eng.ceded.items()
    }
    return ValuationResult(curves=curves, gross=gross, held=held)
