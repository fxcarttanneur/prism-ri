"""Gross-to-Net dual-ledger close: CR_Net_LGAAP -> CR_Net_IFRS17 waterfall walk.

For every line of business and the total, and for each quarter 2026Q1..2026Q4 and FY2026, the
bridge decomposes the net combined-ratio spread exactly:

    CR_Net_IFRS17 - CR_Net_LGAAP = dCR_Gross + d_TreatyBoundary + d_CommReinst + d_AICDisc
                                   + d_NPR + d_LossRecovery + eps_denom

Each driver k moves the net numerator by n_k CHF and the net denominator by d_k CHF. Its effect is
``(n_k - CR_Net_LGAAP * d_k) / D_Net_IFRS17``, which sums exactly to the spread (Appendix C of
the white paper). ``dCR_Gross`` is reported on the gross basis (the Prism-PC-Bridge spread);
``eps_denom`` re-bases it onto the net denominator.

Run with ``python -m prism_ri.ri_bridge``: it runs the engine and the valuation, writes the ledgers
and the bridge to ``outputs/``, enforces CTL-01..CTL-08 and writes the Audit Pack.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from prism_ri import assumptions as A
from prism_ri.paths import DATA_DIR, OUTPUT_DIR
from prism_ri.ri_valuation import ValuationResult, run_valuation
from prism_ri.treaty_engine import EngineResult, N, run_engine

# Ledger columns (CHF, flows in the quarter unless marked as a stock).
FLOW_COLS = [
    # Local GAAP, gross
    "P_g", "L_g", "acq", "maint", "b66",
    # Local GAAP, ceded
    "P_c", "reinst", "L_c", "comm_fixed_l", "comm_var",
    # IFRS 17, gross
    "ISR_g", "claims_pv_g", "d_ra_g", "d_lc", "fin_g", "unwind_g", "rate_g",
    # IFRS 17, reinsurance held
    "alloc_i", "comm_fixed_i", "rec_pv", "d_ra_c", "d_npr", "d_loreco", "rfie",
    "unwind_c", "rate_c",
    # cash
    "paid_g", "paid_c",
]
STOCK_COLS = [
    "upr_l", "lic_nominal_g", "lrc_ifrs_g", "lic_pv_g", "ra_g", "lc",
    "upr_c_l", "lic_nominal_c", "arc", "aic_pv", "ra_c", "npr", "loreco",
]
DRIVERS = ["d_gross", "d_tb", "d_comm_reinst", "d_aic_disc", "d_npr_cr", "d_loss_rec", "eps_denom"]
DRIVER_LABELS = {
    "d_gross": "Gross LGAAP -> IFRS 17 spread",
    "d_tb": "Treaty boundary / coverage pattern (IFRS 17.34)",
    "d_comm_reinst": "Commission & reinstatement reclassification (IFRS 17.86)",
    "d_aic_disc": "AIC discounting & risk adjustment (IFRS 17.64)",
    "d_npr_cr": "Reinsurer non-performance risk (IFRS 17.63)",
    "d_loss_rec": "Loss-Recovery Component (IFRS 17.66A)",
    "eps_denom": "Denominator re-basing (gross -> net premium)",
}


@dataclass
class CloseResult:
    engine: EngineResult
    valuation: ValuationResult
    ledger: pd.DataFrame  # by lob (incl. TOTAL) and quarter t = 1..T, plus stocks at t = 0..T
    treaty_ledger: pd.DataFrame  # by treaty and quarter
    bridge: pd.DataFrame  # by lob and period (2026Q1..2026Q4, FY2026)


def _lob_ledger(eng: EngineResult, val: ValuationResult, code: str) -> pd.DataFrame:
    g = eng.gross[code]
    gv = val.gross[code]
    cols: dict[str, np.ndarray] = {
        "P_g": g.earned_l, "L_g": g.incurred, "acq": g.acq, "maint": g.maint, "b66": g.b66,
        "ISR_g": g.isr, "claims_pv_g": gv.lic.new, "d_ra_g": gv.d_ra, "d_lc": gv.d_lc,
        "fin_g": gv.lic.finance, "unwind_g": gv.lic.unwind, "rate_g": gv.lic.rate_change,
        "paid_g": g.paid,
        "upr_l": g.upr_l, "lic_nominal_g": g.lic_nominal, "lrc_ifrs_g": g.lrc_ifrs,
        "lic_pv_g": gv.lic.stock, "ra_g": gv.ra, "lc": gv.lc,
    }
    zero = np.zeros(N)
    ceded = {k: zero.copy() for k in [
        "P_c", "reinst", "L_c", "comm_fixed_l", "comm_var", "alloc_i", "comm_fixed_i", "rec_pv",
        "d_ra_c", "d_npr", "d_loreco", "rfie", "unwind_c", "rate_c", "paid_c", "upr_c_l",
        "lic_nominal_c", "arc", "aic_pv", "ra_c", "npr", "loreco"]}
    for c in eng.treaties_of(code):
        h = val.held[c.terms.treaty_id]
        ceded["P_c"] += c.earned_l
        ceded["reinst"] += c.reinst
        ceded["L_c"] += c.incurred
        ceded["comm_fixed_l"] += c.comm_fixed_l
        ceded["comm_var"] += c.comm_var
        ceded["alloc_i"] += c.alloc_i
        ceded["comm_fixed_i"] += c.comm_fixed_i
        ceded["rec_pv"] += h.aic.new
        ceded["d_ra_c"] += h.d_ra
        ceded["d_npr"] += h.d_npr
        ceded["d_loreco"] += h.d_loreco
        ceded["rfie"] += h.aic.finance
        ceded["unwind_c"] += h.aic.unwind
        ceded["rate_c"] += h.aic.rate_change
        ceded["paid_c"] += c.paid
        ceded["upr_c_l"] += c.upr_l
        ceded["lic_nominal_c"] += c.lic_nominal
        ceded["arc"] += h.arc
        ceded["aic_pv"] += h.aic.stock
        ceded["ra_c"] += h.ra
        ceded["npr"] += h.npr
        ceded["loreco"] += h.loreco
    cols.update(ceded)
    df = pd.DataFrame(cols)
    df.insert(0, "t", np.arange(N))
    df.insert(1, "period", [A.period_label(t) for t in range(N)])
    df.insert(0, "lob", code)
    for c in FLOW_COLS:
        df.loc[df["t"] == 0, c] = 0.0  # t = 0 carries opening stocks only
    return df


def build_ledger(eng: EngineResult, val: ValuationResult) -> pd.DataFrame:
    parts = [_lob_ledger(eng, val, code) for code in eng.gross]
    led = pd.concat(parts, ignore_index=True)
    tot = led.groupby(["t", "period"], as_index=False)[FLOW_COLS + STOCK_COLS].sum()
    tot.insert(0, "lob", "TOTAL")
    led = pd.concat([led, tot], ignore_index=True)
    return add_derived(led)


def add_derived(df: pd.DataFrame) -> pd.DataFrame:
    """Combined-ratio numerators/denominators and profit measures of both ledgers."""
    df = df.copy()
    df["E_g"] = df["acq"] + df["maint"] + df["b66"]
    df["C_l"] = df["comm_fixed_l"] + df["comm_var"]
    df["ISE_g"] = df["claims_pv_g"] + df["d_ra_g"] + df["d_lc"] + df["acq"] + df["maint"]
    # Amounts recovered from reinsurers (IFRS 17.86): claims-contingent commission included,
    # reinstatement premiums deducted, LoReCo income added, change in NPR deducted.
    df["REC_i"] = (df["rec_pv"] + df["d_ra_c"] + df["comm_var"] - df["reinst"]
                   + df["d_loreco"] - df["d_npr"])
    df["RIEXP_i"] = df["alloc_i"] - df["comm_fixed_i"]  # allocation of premiums paid
    df["N_l"] = df["L_g"] + df["E_g"] - df["L_c"] - df["C_l"]
    df["D_l"] = df["P_g"] - df["P_c"] - df["reinst"]
    df["N_i"] = df["ISE_g"] - df["REC_i"]
    df["D_i"] = df["ISR_g"] - df["RIEXP_i"]
    df["profit_l"] = df["D_l"] - df["N_l"]  # net LGAAP underwriting profit (incl. B66)
    df["isr_result_net"] = (df["ISR_g"] - df["ISE_g"]) - (df["RIEXP_i"] - df["REC_i"])
    df["ifie_net"] = -df["fin_g"] + df["rfie"]
    df["profit_i"] = df["isr_result_net"] + df["ifie_net"] - df["b66"]
    return df


def driver_components(row: pd.Series | dict[str, float]) -> dict[str, tuple[float, float]]:
    """CHF numerator and denominator change of every driver (net IFRS 17 minus net LGAAP)."""
    r = row
    return {
        "gross": (r["ISE_g"] - (r["L_g"] + r["E_g"]), r["ISR_g"] - r["P_g"]),
        "tb": (0.0, -((r["alloc_i"] - r["comm_fixed_i"]) - (r["P_c"] - r["comm_fixed_l"]))),
        "comm_reinst": (r["comm_fixed_l"] + r["reinst"], r["comm_fixed_l"] + r["reinst"]),
        "aic_disc": (-(r["rec_pv"] + r["d_ra_c"] - r["L_c"]), 0.0),
        "npr": (r["d_npr"], 0.0),
        "loss_rec": (-r["d_loreco"], 0.0),
    }


def bridge_row(r: pd.Series) -> dict[str, float]:
    """Exact ratio-change decomposition of one lob/period aggregate."""
    cr_l = r["N_l"] / r["D_l"]
    cr_i = r["N_i"] / r["D_i"]
    cr_g_l = (r["L_g"] + r["E_g"]) / r["P_g"]
    cr_g_i = r["ISE_g"] / r["ISR_g"]
    comp = driver_components(r)
    eff = {k: (n - cr_l * d) / r["D_i"] for k, (n, d) in comp.items()}
    out = {
        "cr_gross_lgaap": cr_g_l, "cr_gross_ifrs17": cr_g_i,
        "cr_net_lgaap": cr_l, "cr_net_ifrs17": cr_i, "delta_cr_net": cr_i - cr_l,
        "d_gross": cr_g_i - cr_g_l,
        "d_tb": eff["tb"], "d_comm_reinst": eff["comm_reinst"], "d_aic_disc": eff["aic_disc"],
        "d_npr_cr": eff["npr"], "d_loss_rec": eff["loss_rec"],
        "eps_denom": eff["gross"] - (cr_g_i - cr_g_l),
    }
    for k, (n, d) in comp.items():
        out[f"n_{k}"] = n
        out[f"dd_{k}"] = d
    return out


def build_bridge(ledger: pd.DataFrame) -> pd.DataFrame:
    flows = ledger[(ledger["t"] >= 1) & (ledger["t"] <= A.N_REPORT)]
    sum_cols = FLOW_COLS + ["E_g", "C_l", "ISE_g", "REC_i", "RIEXP_i", "N_l", "D_l", "N_i", "D_i",
                            "profit_l", "profit_i", "isr_result_net", "ifie_net"]
    rows = []
    for lob, sub in flows.groupby("lob", sort=False):
        for _, r in sub.iterrows():
            rows.append({"lob": lob, "period": r["period"], **r[sum_cols].to_dict()})
        fy = sub[sum_cols].sum()
        rows.append({"lob": lob, "period": f"FY{A.FIRST_YEAR}", **fy.to_dict()})
    agg = pd.DataFrame(rows)
    br = pd.DataFrame([bridge_row(r) for _, r in agg.iterrows()])
    return pd.concat([agg[["lob", "period"]], br, agg.drop(columns=["lob", "period"])], axis=1)


def build_treaty_ledger(eng: EngineResult, val: ValuationResult) -> pd.DataFrame:
    rows = []
    for tid, c in eng.ceded.items():
        h = val.held[tid]
        for t in range(N):
            rows.append({
                "treaty_id": tid, "lob": c.terms.lob, "kind": c.terms.kind, "t": t,
                "period": A.period_label(t),
                "ceded_earned_l": c.earned_l[t], "alloc_i": c.alloc_i[t],
                "commission_rate": c.commission_rate[t], "comm_fixed_l": c.comm_fixed_l[t],
                "comm_fixed_i": c.comm_fixed_i[t], "comm_var": c.comm_var[t],
                "reinst": c.reinst[t], "ceded_incurred": c.incurred[t], "ceded_paid": c.paid[t],
                "lic_nominal_c": c.lic_nominal[t], "aic_pv": h.aic.stock[t], "ra_c": h.ra[t],
                "npr": h.npr[t], "loreco": h.loreco[t], "arc": h.arc[t],
                "aic_total": h.aic_total[t], "rfie": h.aic.finance[t],
            })
    return pd.DataFrame(rows)


def run_close(data_dir: Path | str = DATA_DIR, enforce_controls: bool = True) -> CloseResult:
    """Run engine, valuation and bridge in one pass (and, by default, all control gates)."""
    eng = run_engine(data_dir=data_dir)
    val = run_valuation(eng)
    ledger = build_ledger(eng, val)
    res = CloseResult(engine=eng, valuation=val, ledger=ledger,
                      treaty_ledger=build_treaty_ledger(eng, val), bridge=build_bridge(ledger))
    if enforce_controls:
        from prism_ri.controls import run_all_controls

        run_all_controls(res, raise_on_failure=True)
    return res


def write_outputs(res: CloseResult, out_dir: Path | str = OUTPUT_DIR) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "ledger_runoff.csv": res.ledger,
        "treaty_ledger.csv": res.treaty_ledger,
        "cr_bridge_q1_q4.csv": res.bridge,
    }
    paths = []
    for name, df in files.items():
        p = out / name
        df.to_csv(p, index=False, float_format="%.6f", lineterminator="\n")
        paths.append(p)
    return paths


def format_bridge_console(bridge: pd.DataFrame) -> str:
    lines = [(f"{'LoB':<9}{'Period':<8}{'CR_L':>8}{'dGross':>8}{'dTB':>7}{'dC/R':>7}"
             f"{'dAIC':>7}{'dNPR':>7}{'dLoRe':>7}{'eps':>7}{'CR_I':>8}")]
    for _, r in bridge.iterrows():
        vals = [r["cr_net_lgaap"], r["d_gross"], r["d_tb"], r["d_comm_reinst"], r["d_aic_disc"],
                r["d_npr_cr"], r["d_loss_rec"], r["eps_denom"], r["cr_net_ifrs17"]]
        pct = [f"{100 * v:8.2f}" if i in (0, 8) else f"{100 * v:7.2f}" for i, v in enumerate(vals)]
        pct[1] = f"{100 * vals[1]:8.2f}"
        lines.append(f"{r['lob']:<9}{r['period']:<8}" + "".join(pct))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the Q1-Q4 Gross-to-Net close.")
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    parser.add_argument("--out-dir", default=str(OUTPUT_DIR))
    args = parser.parse_args(argv)
    from prism_ri.audit_pack import write_audit_pack
    from prism_ri.controls import run_all_controls

    res = run_close(args.data_dir, enforce_controls=False)
    results = run_all_controls(res, raise_on_failure=True)
    write_outputs(res, args.out_dir)
    write_audit_pack(res, results, args.out_dir)
    print("Net combined ratio walk, CR_Net_LGAAP -> CR_Net_IFRS17 (% of net premium)")
    print(format_bridge_console(res.bridge))
    print()
    for r in results:
        print(f"{r.control_id}  {'PASS' if r.passed else 'FAIL'}  {r.name}  "
              f"(max abs diff {r.max_abs_diff:.3e})")
    print(f"\nAudit Pack written to {Path(args.out_dir) / 'audit_pack.md'}")


if __name__ == "__main__":
    main()
