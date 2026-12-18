"""Deterministic generator of the Q1-Q4 2026 synthetic Swiss P&C reinsurance dataset (seed 42).

Writes to ``data/synthetic/``:

* ``treaties_master.csv``         treaty terms (QS, Surplus, per-occurrence XoL, Cat XoL)
* ``property_risk_profile.csv``   sum-insured bands driving the surplus cession
* ``gross_triangles_q1_q4.csv``   projected incremental gross paid claims by accident and
                                  development quarter and component (attritional, large, cat)
* ``loss_events.csv``             individual large and catastrophe losses (XoL subject losses)
* ``gl_ceded_postings.csv``       GL postings: gross written premium, B65/B66 expense postings by
                                  cost centre (Prism-17 interface), ceded written premium
* ``snb_yield_curves.csv``        CHF risk-free spot curves plus illiquidity adjustment

Run with ``python -m prism_ri.data_generator``. Running it twice writes identical files.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from prism_ri import assumptions as A
from prism_ri.paths import DATA_DIR as DEFAULT_DATA_DIR


def _earned_lgaap(lob: A.LobAssumptions, t: int) -> float:
    """Pro rata earned premium in quarter ``t`` from cohorts written at quarter starts."""
    w = lob.quarterly_written
    return sum(w / 4.0 for u in A.ALL_COHORTS if u <= t <= u + 3)


def surplus_cession(si: float, retention: float, lines: int) -> float:
    """Share of a risk with sum insured ``si`` ceded to a surplus treaty."""
    ceded = min(max(si - retention, 0.0), lines * retention)
    return ceded / si


def nelson_siegel(tau: np.ndarray, c: A.CurveAssumptions) -> np.ndarray:
    x = tau / c.lam
    f1 = (1.0 - np.exp(-x)) / x
    return c.beta0 + c.beta1 * f1 + c.beta2 * (f1 - np.exp(-x))


def generate(data_dir: Path | str = DEFAULT_DATA_DIR) -> dict[str, pd.DataFrame]:
    """Generate every synthetic input file and return them as DataFrames."""
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(A.SEED)

    # 1. Property risk profile and the effective surplus cession -----------------------------
    sur = A.TREATY_BY_ID["PRP_SURPLUS"]
    assert sur.retention_line is not None and sur.lines is not None
    shares = np.array(A.PROPERTY_SHARE_ANCHORS) * rng.uniform(0.95, 1.05, len(A.PROPERTY_SI_BANDS))
    # Rounded to the CSV precision (10 dp) so the file reproduces the engine's cession exactly.
    shares = np.round(shares / shares.sum(), 10)
    shares[-1] = round(1.0 - float(shares[:-1].sum()), 10)
    profile = pd.DataFrame(
        {
            "band": [f"B{i + 1}" for i in range(len(A.PROPERTY_SI_BANDS))],
            "sum_insured": A.PROPERTY_SI_BANDS,
            "premium_share": shares,
        }
    )
    profile["surplus_cession"] = [
        round(surplus_cession(si, sur.retention_line, sur.lines), 10)
        for si in profile["sum_insured"]
    ]
    eff_surplus = float((profile["premium_share"] * profile["surplus_cession"]).sum())

    # 2. Treaty master ---------------------------------------------------------------------
    rows = []
    for tr in A.TREATIES:
        rows.append(
            {
                "treaty_id": tr.treaty_id,
                "lob": tr.lob,
                "kind": tr.kind,
                "basis": tr.basis,
                "reinsurer": tr.reinsurer.name,
                "rating": tr.reinsurer.rating,
                "pd_annual": tr.reinsurer.pd_annual,
                "lgd": tr.reinsurer.lgd,
                "cession": eff_surplus if tr.kind == "SURPLUS" else tr.cession,
                "commission_fixed": tr.commission_fixed,
                "sliding_max": tr.sliding_max,
                "sliding_provisional": tr.sliding_provisional,
                "sliding_pivot_lr": tr.sliding_pivot_lr,
                "sliding_slope": tr.sliding_slope,
                "retention_line": tr.retention_line,
                "lines": tr.lines,
                "priority": tr.priority,
                "limit": tr.limit,
                "rate_on_subject": tr.rate_on_subject,
                "reinstatements": tr.reinstatements,
                "reinstatement_rate": tr.reinstatement_rate,
                "applies_after": tr.applies_after,
            }
        )
    treaties = pd.DataFrame(rows)

    # 3. Claims: accident quarters 1..7 (every quarter with earned exposure) -----------------
    aq_max = max(A.COHORTS_2026) + 3
    tri_rows: list[dict[str, object]] = []
    events: list[dict[str, object]] = []
    for lob in A.LOBS:
        for t in range(1, aq_max + 1):
            earned = _earned_lgaap(lob, t)
            season_factor = 4.0 * A.SEASON[A.season_of(t)] if lob.ifrs_seasonal else 1.0
            z = rng.standard_normal()
            noise = float(np.exp(lob.att_sigma * z - 0.5 * lob.att_sigma**2))
            att_ult = lob.elr_attritional * earned * season_factor * noise
            comps: dict[str, float] = {"attritional": att_ult}
            if lob.code == "MOTOR":
                ll = A.MOTOR_LARGE
                n = int(rng.poisson(ll.lam_per_quarter * earned / lob.quarterly_written))
                u = rng.uniform(size=n)
                sev = np.minimum(ll.xm * (1.0 - u) ** (-1.0 / ll.alpha), ll.cap)
                for k, s in enumerate(sev):
                    events.append(
                        {
                            "event_id": f"MOT-{A.period_label(t)}-{k + 1:02d}",
                            "lob": lob.code,
                            "accident_t": t,
                            "accident_quarter": A.period_label(t),
                            "component": "large",
                            "gross_loss": float(s),
                        }
                    )
                comps["large"] = float(sev.sum())
            if lob.code == "PROPERTY":
                cat = A.CAT_EVENT_GROSS if t == A.CAT_EVENT_T else 0.0
                if cat > 0:
                    events.append(
                        {
                            "event_id": f"CAT-{A.period_label(t)}-STORM",
                            "lob": lob.code,
                            "accident_t": t,
                            "accident_quarter": A.period_label(t),
                            "component": "cat",
                            "gross_loss": cat,
                        }
                    )
                comps["cat"] = cat
            for comp, ult in comps.items():
                pattern = lob.pattern_attritional if comp == "attritional" else lob.pattern_large
                for j, frac in enumerate(pattern):
                    tri_rows.append(
                        {
                            "lob": lob.code,
                            "accident_t": t,
                            "accident_quarter": A.period_label(t),
                            "dev_quarter": j,
                            "calendar_t": t + j,
                            "component": comp,
                            "incremental_paid": ult * frac,
                        }
                    )
    triangles = pd.DataFrame(tri_rows)
    loss_events = pd.DataFrame(
        events, columns=["event_id", "lob", "accident_t", "accident_quarter", "component",
                         "gross_loss"]
    )

    # 4. GL postings: GWP, B65/B66 expenses by cost centre, ceded written premium -------------
    gl: list[dict[str, object]] = []
    for lob in A.LOBS:
        w = lob.quarterly_written
        for u in A.ALL_COHORTS:
            gl.append({"period_t": u, "period": A.period_label(u), "lob": lob.code,
                       "account": "GWP", "cost_centre": "", "treaty_id": "", "amount": w})
        for t in range(1, aq_max + 1):
            earned = _earned_lgaap(lob, t)
            buckets = {
                "B65_ACQ": lob.acq_ratio * w if t in A.COHORTS_2026 else 0.0,
                "B65_MAINT": lob.maint_ratio_at(t) * earned,
                "B66": lob.overhead_ratio * earned,
            }
            for cc, (bucket, share) in A.COST_CENTRES.items():
                gl.append({"period_t": t, "period": A.period_label(t), "lob": lob.code,
                           "account": bucket, "cost_centre": cc, "treaty_id": "",
                           "amount": buckets[bucket] * share})
    for tr in A.TREATIES:
        if tr.kind not in ("QS", "SURPLUS"):
            continue
        lob = A.LOB_BY_CODE[tr.lob]
        share = eff_surplus if tr.kind == "SURPLUS" else tr.cession
        for u in A.ALL_COHORTS:
            gl.append({"period_t": u, "period": A.period_label(u), "lob": tr.lob,
                       "account": "CEDED_WRITTEN", "cost_centre": "", "treaty_id": tr.treaty_id,
                       "amount": share * lob.quarterly_written})
    gl_df = pd.DataFrame(gl)

    # 5. SNB CHF spot curves (31.12.2025 .. 31.12.2026) --------------------------------------
    c = A.CURVE
    tenors = np.arange(0.25, c.tenors_max_years + 1e-9, 0.25)
    base = nelson_siegel(tenors, c)
    curve_rows = []
    for t in range(A.N_REPORT + 1):
        noise = rng.normal(0.0, c.noise_bp / 10_000.0)
        spot = base + c.shifts[t] + noise
        for tau, r in zip(tenors, spot):
            curve_rows.append(
                {
                    "valuation_t": t,
                    "valuation_date": A.period_label(t),
                    "tenor_years": float(tau),
                    "rfr_spot": float(r),
                    "illiquidity_adj": A.ILLIQUIDITY_ADJ,
                }
            )
    curves = pd.DataFrame(curve_rows)

    out = {
        "treaties_master": treaties,
        "property_risk_profile": profile,
        "gross_triangles_q1_q4": triangles,
        "loss_events": loss_events,
        "gl_ceded_postings": gl_df,
        "snb_yield_curves": curves,
    }
    for name, df in out.items():
        df.to_csv(data_dir / f"{name}.csv", index=False, float_format="%.10f", lineterminator="\n")
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    args = parser.parse_args(argv)
    out = generate(args.data_dir)
    for name, df in out.items():
        print(f"wrote {name}.csv ({len(df)} rows)")


if __name__ == "__main__":
    main()
