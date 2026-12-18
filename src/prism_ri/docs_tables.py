"""Generate every figure quoted in ``docs/`` from the close.

The Markdown chapters hold marked regions that this module rewrites:

* tables: ``<!-- prism-ri:table:NAME -->`` ... ``<!-- /prism-ri:table:NAME -->``
* inline facts: ``<!-- prism-ri:fact:NAME -->`` value ``<!-- /prism-ri:fact:NAME -->``

``python -m prism_ri.docs_tables`` refreshes them; ``--check`` exits non-zero if any region is
stale or names an unknown table or fact (run by CI and pytest). Prose never types a figure.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable
from pathlib import Path

from prism_ri import assumptions as A
from prism_ri.controls import ControlResult, run_all_controls
from prism_ri.paths import DATA_DIR, DOCS_DIR
from prism_ri.ri_bridge import DRIVER_LABELS, DRIVERS, CloseResult, run_close

LOB_NAMES = {lob.code: lob.name for lob in A.LOBS} | {"TOTAL": "Total"}
QUARTERS = [A.period_label(t) for t in range(1, A.N_REPORT + 1)]
PERIODS = QUARTERS + [f"FY{A.FIRST_YEAR}"]

_TABLE = re.compile(r"(<!-- prism-ri:table:([a-z0-9_]+) -->\n)(.*?)(<!-- /prism-ri:table:\2 -->)",
                    re.DOTALL)
_FACT = re.compile(r"(<!-- prism-ri:fact:([a-z0-9_]+) -->)(.*?)(<!-- /prism-ri:fact:\2 -->)")


def _r(x: float, nd: int) -> float:
    """Round and drop the sign of a rounded zero, so floating-point noise never flips '-0.00'."""
    v = round(x, nd)
    return 0.0 if v == 0 else v


def chf_m(x: float, nd: int = 2) -> str:
    return f"{_r(x / 1e6, nd):,.{nd}f}"


def pct(x: float, nd: int = 2) -> str:
    return f"{_r(100 * x, nd):.{nd}f}%"


def pts(x: float, nd: int = 2) -> str:
    return f"{_r(100 * x, nd):+.{nd}f}"


def within(x: float, tol: float) -> str:
    """A residual shown as its tolerance bound, so that the text does not depend on the platform's
    floating-point noise; a residual outside the tolerance is shown in full."""
    return f"< {tol:.0e}" if abs(x) < tol else f"{x:.2e}"


def md_table(header: list[str], rows: list[list[str]], align: str | None = None) -> str:
    align = align or ("l" + "r" * (len(header) - 1))
    sep = ["---:" if a == "r" else (":---:" if a == "c" else ":---") for a in align]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(sep) + " |"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines) + "\n"


class DocsContext:
    """Close result plus the control outcomes, with helpers for table builders."""

    def __init__(self, res: CloseResult, controls: list[ControlResult]) -> None:
        self.res = res
        self.controls = controls
        self.b = res.bridge.set_index(["lob", "period"])
        self.led = res.ledger
        self.tl = res.treaty_ledger

    def br(self, lob: str, period: str, key: str) -> float:
        return float(self.b.loc[(lob, period), key])

    def led_at(self, lob: str, t: int, key: str) -> float:
        row = self.led[(self.led["lob"] == lob) & (self.led["t"] == t)]
        return float(row[key].iloc[0])

    def fy_treaty(self, tid: str, key: str) -> float:
        sub = self.tl[(self.tl["treaty_id"] == tid) & self.tl["t"].between(1, A.N_REPORT)]
        return float(sub[key].sum())

    def ye_treaty(self, tid: str, key: str) -> float:
        sub = self.tl[(self.tl["treaty_id"] == tid) & (self.tl["t"] == A.N_REPORT)]
        return float(sub[key].iloc[0])


# ------------------------------------------------------------------------------------------
# Tables
# ------------------------------------------------------------------------------------------
def t_portfolio(c: DocsContext) -> str:
    rows = []
    eng = c.res.engine
    for lob in A.LOBS:
        g = eng.gross[lob.code]
        trs = ", ".join(t.terms.treaty_id for t in eng.treaties_of(lob.code))
        rows.append([lob.name, chf_m(lob.gwp_annual, 0), chf_m(float(g.earned_l[1:5].sum())),
                     chf_m(float(g.incurred[1:5].sum())), pct(lob.acq_ratio, 0),
                     pct(lob.maint_ratio, 0) + (f" → {pct(lob.maint_shock_ratio, 0)} from Q3"
                                                if lob.maint_shock_ratio else ""),
                     pct(lob.overhead_ratio, 0), trs])
    return md_table(["Line", "GWP 2026 (CHF M)", "Earned 2026 (CHF M)", "Incurred AY2026 (CHF M)",
                     "B65 acq.", "B65 maint.", "B66", "Treaties held"], rows, "lrrrrrrl")


def t_treaty_terms(c: DocsContext) -> str:
    rows = []
    for t in A.TREATIES:
        if t.kind == "QS":
            terms = f"{pct(t.cession, 0)} quota share"
        elif t.kind == "SURPLUS":
            terms = (f"{t.lines} lines × CHF {chf_m(t.retention_line or 0, 0)}M retention; "
                     f"effective cession {pct(c.res.engine.surplus_share)}")
        else:
            terms = (f"CHF {chf_m(t.limit or 0, 0)}M xs CHF {chf_m(t.priority or 0, 0)}M, "
                     f"{t.reinstatements} reinst. @ {pct(t.reinstatement_rate, 0)}; "
                     f"rate {pct(t.rate_on_subject or 0, 1)} of subject premium")
        if t.sliding_max is not None:
            comm = (f"sliding {pct(t.commission_fixed, 0)}–{pct(t.sliding_max, 0)} "
                    f"(prov. {pct(t.sliding_provisional or 0, 0)} at LR "
                    f"{pct(t.sliding_pivot_lr or 0, 0)}, slope {t.sliding_slope})")
        elif t.commission_fixed:
            comm = f"flat {pct(t.commission_fixed, 0)}"
        else:
            comm = "none"
        rows.append([f"`{t.treaty_id}`", LOB_NAMES[t.lob], t.kind, t.basis.replace("_", " "),
                     terms, comm, f"{t.reinsurer.name} ({t.reinsurer.rating})"])
    return md_table(["Treaty", "Line", "Type", "Basis", "Terms", "Ceding commission",
                     "Counterparty"], rows, "lllllll")


def t_treaty_results(c: DocsContext) -> str:
    rows = []
    for tid in A.TREATY_BY_ID:
        rows.append([f"`{tid}`", chf_m(c.fy_treaty(tid, "ceded_earned_l")),
                     chf_m(c.fy_treaty(tid, "alloc_i")), chf_m(c.fy_treaty(tid, "comm_fixed_l")),
                     chf_m(c.fy_treaty(tid, "comm_var")), chf_m(c.fy_treaty(tid, "reinst")),
                     chf_m(c.fy_treaty(tid, "ceded_incurred")),
                     chf_m(c.ye_treaty(tid, "lic_nominal_c")), chf_m(c.ye_treaty(tid, "aic_pv")),
                     chf_m(c.ye_treaty(tid, "ra_c")), chf_m(c.ye_treaty(tid, "npr"), 3),
                     chf_m(c.ye_treaty(tid, "loreco"))])
    return md_table(["Treaty", "Ceded prem. LGAAP", "RI prem. alloc. IFRS 17", "Fixed comm.",
                     "Contingent comm.", "Reinst. prem.", "Ceded incurred", "YE ceded LIC (nom.)",
                     "YE AIC (PV)", "YE RA ceded", "YE NPR", "YE LoReCo"], rows)


def _cr_grid(c: DocsContext, key_l: str, key_i: str) -> str:
    rows = []
    for lob in ["MOTOR", "PROPERTY", "COMLIAB", "TOTAL"]:
        for label, key in (("LGAAP", key_l), ("IFRS 17", key_i)):
            rows.append([f"{LOB_NAMES[lob]}", label] + [pct(c.br(lob, p, key)) for p in PERIODS])
        rows.append([f"{LOB_NAMES[lob]}", "Spread (pts)"]
                    + [pts(c.br(lob, p, key_i) - c.br(lob, p, key_l)) for p in PERIODS])
    return md_table(["Line", "Basis"] + PERIODS, rows, "ll" + "r" * len(PERIODS))


def t_gross_cr(c: DocsContext) -> str:
    return _cr_grid(c, "cr_gross_lgaap", "cr_gross_ifrs17")


def t_net_cr(c: DocsContext) -> str:
    return _cr_grid(c, "cr_net_lgaap", "cr_net_ifrs17")


def _walk(c: DocsContext, keys: list[tuple[str, str]]) -> str:
    header = ["Step"] + [k[1] for k in keys]
    rows = [["CR Net LGAAP"] + [pct(c.br(lob, p, "cr_net_lgaap")) for lob, p in keys]]
    for d in DRIVERS:
        rows.append([DRIVER_LABELS[d]] + [pts(c.br(lob, p, d)) for lob, p in keys])
    rows.append(["**CR Net IFRS 17**"] + [f"**{pct(c.br(lob, p, 'cr_net_ifrs17'))}**"
                                          for lob, p in keys])
    rows.append(["Check: sum of steps − spread"]
                + [within(c.br(lob, p, 'cr_net_lgaap') + sum(c.br(lob, p, d) for d in DRIVERS)
                          - c.br(lob, p, 'cr_net_ifrs17'), 1e-9)
                   for lob, p in keys])
    return md_table(header, rows)


def t_bridge_total(c: DocsContext) -> str:
    return _walk(c, [("TOTAL", p) for p in PERIODS])


def t_bridge_fy_lob(c: DocsContext) -> str:
    fy = f"FY{A.FIRST_YEAR}"
    keys = [(lob, fy) for lob in ["MOTOR", "PROPERTY", "COMLIAB", "TOTAL"]]
    out = _walk(c, keys)
    names = [LOB_NAMES[k[0]] for k in keys]
    _first, rest = out.split("\n", 1)
    return "| Step | " + " | ".join(names) + " |\n" + rest


def t_bridge_chf(c: DocsContext) -> str:
    fy = f"FY{A.FIRST_YEAR}"
    labels = {"gross": "Gross LGAAP → IFRS 17", "tb": "Treaty boundary / coverage pattern",
              "comm_reinst": "Commission & reinstatement reclass", "aic_disc": "AIC discount & RA",
              "npr": "Non-performance risk", "loss_rec": "Loss-Recovery Component"}
    rows = []
    for k, lab in labels.items():
        n = c.br("TOTAL", fy, f"n_{k}")
        d = c.br("TOTAL", fy, f"dd_{k}")
        rows.append([lab, chf_m(n, 3), chf_m(d, 3)])
    rows.append(["**Net numerator / denominator change**",
                 f"**{chf_m(c.br('TOTAL', fy, 'N_i') - c.br('TOTAL', fy, 'N_l'), 3)}**",
                 f"**{chf_m(c.br('TOTAL', fy, 'D_i') - c.br('TOTAL', fy, 'D_l'), 3)}**"])
    rows.append(["Net numerator N (LGAAP → IFRS 17)",
                 f"{chf_m(c.br('TOTAL', fy, 'N_l'), 3)} → {chf_m(c.br('TOTAL', fy, 'N_i'), 3)}",
                 ""])
    rows.append(["Net denominator D (LGAAP → IFRS 17)", "",
                 f"{chf_m(c.br('TOTAL', fy, 'D_l'), 3)} → {chf_m(c.br('TOTAL', fy, 'D_i'), 3)}"])
    return md_table(["Driver (FY2026, total)", "Numerator change n_k (CHF M)",
                     "Denominator change d_k (CHF M)"], rows)


def t_comliab_lc(c: DocsContext) -> str:
    rows = []
    gv = c.res.valuation.gross["COMLIAB"]
    g = c.res.engine.gross["COMLIAB"]
    for t in range(1, A.N_REPORT + 1):
        upr = g.upr_l[t] - sum(g.written[u] - sum(g.earned_l_cohort(u, s) for s in range(u, t + 1))
                               for u in A.LEGACY_COHORTS if u <= t)
        rows.append([A.period_label(t), pct(g.lob.maint_ratio_at(t), 0),
                     pct(c.res.valuation.curves.spot(t, 2.0)), chf_m(upr), chf_m(gv.fcf_remaining[t]),
                     chf_m(gv.lc[t], 3), chf_m(c.led_at("COMLIAB", t, "loreco"), 3),
                     chf_m(c.led_at("COMLIAB", t, "d_lc"), 3),
                     chf_m(c.led_at("COMLIAB", t, "d_loreco"), 3)])
    return md_table(["Quarter", "Maint. ratio", "2y spot (incl. IA)", "LRC 2026 group",
                     "FCF remaining coverage", "Loss component", "LoReCo (40%)", "ΔLC in ISE",
                     "ΔLoReCo income"], rows)


def t_xol(c: DocsContext) -> str:
    rows = []
    for tid in ("MOT_XL2X1", "PRP_CAT15X5"):
        ced = c.res.engine.ceded[tid]
        for r in ced.xol:
            if r.treaty_year != A.FIRST_YEAR or r.recovery <= 0:
                continue
            rows.append([f"`{tid}`", r.event_id, A.period_label(r.accident_t),
                         chf_m(r.subject_loss / (1 - c.res.engine.ceded[
                             ced.terms.applies_after].share), 3),
                         chf_m(r.subject_loss, 3), chf_m(r.recovery, 3),
                         chf_m(r.reinstatement_premium, 3)])
    return md_table(["Treaty", "Loss", "Quarter", "Gross loss", "Subject to layer",
                     "Recovery", "Reinst. premium"], rows, "lllrrrr")


def t_npr(c: DocsContext) -> str:
    rows = []
    for t in A.TREATIES:
        aic = c.ye_treaty(t.treaty_id, "aic_pv")
        npr = c.ye_treaty(t.treaty_id, "npr")
        rows.append([f"`{t.treaty_id}`", f"{t.reinsurer.name} ({t.reinsurer.rating})",
                     pct(t.reinsurer.pd_annual, 2), pct(t.reinsurer.lgd, 0), chf_m(aic, 3),
                     chf_m(npr, 4), f"{1e4 * npr / aic:.2f}" if aic else "–"])
    return md_table(["Treaty", "Counterparty", "PD (annual)", "LGD", "YE AIC PV (CHF M)",
                     "YE NPR (CHF M)", "NPR / AIC (bp)"], rows, "llrrrrr")


def t_curves(c: DocsContext) -> str:
    cv = c.res.valuation.curves
    rows = []
    for t in range(A.N_REPORT + 1):
        date = ("31.12.2025", "31.03.2026", "30.06.2026", "30.09.2026", "31.12.2026")[t]
        rows.append([date]
                    + [pct(cv.spot(t, tau) - A.ILLIQUIDITY_ADJ) for tau in (0.25, 1, 2, 3, 5, 10)]
                    + [pct(A.ILLIQUIDITY_ADJ)])
    return md_table(["Valuation date", "3m", "1y", "2y", "3y", "5y", "10y",
                     "Illiquidity adj."], rows)


def t_ifie(c: DocsContext) -> str:
    rows = []
    for lob in ["MOTOR", "PROPERTY", "COMLIAB", "TOTAL"]:
        sub = c.led[(c.led["lob"] == lob) & c.led["t"].between(1, A.N_REPORT)]
        rows.append([LOB_NAMES[lob], chf_m(sub["unwind_g"].sum(), 3),
                     chf_m(sub["rate_g"].sum(), 3), chf_m(sub["unwind_c"].sum(), 3),
                     chf_m(sub["rate_c"].sum(), 3), chf_m((sub["rfie"] - sub["fin_g"]).sum(), 3)])
    return md_table(["Line", "IFIE gross: unwind (expense)", "IFIE gross: rate change (expense)",
                     "RFIE: unwind (income)", "RFIE: rate change (income)",
                     "Net finance result (P&L)"], rows)


def t_profit(c: DocsContext) -> str:
    rows = []
    for lob in ["MOTOR", "PROPERTY", "COMLIAB", "TOTAL"]:
        q = [c.br(lob, p, "profit_l") for p in PERIODS]
        i = [c.br(lob, p, "profit_i") for p in PERIODS]
        rows.append([LOB_NAMES[lob], "LGAAP"] + [chf_m(x) for x in q])
        rows.append([LOB_NAMES[lob], "IFRS 17"] + [chf_m(x) for x in i])
    return md_table(["Line", "Basis"] + PERIODS, rows, "ll" + "r" * len(PERIODS))


def t_runoff(c: DocsContext) -> str:
    rows = []
    for lob in ["MOTOR", "PROPERTY", "COMLIAB", "TOTAL"]:
        sub = c.led[(c.led["lob"] == lob) & (c.led["t"] >= 1)]
        rep = sub[sub["t"] <= A.N_REPORT]
        a, b = float(sub["profit_l"].sum()), float(sub["profit_i"].sum())
        rows.append([LOB_NAMES[lob], chf_m(float(rep["profit_l"].sum()), 3),
                     chf_m(float(rep["profit_i"].sum()), 3), chf_m(a, 3), chf_m(b, 3),
                     within(a - b, A.TOL_CHF)])
    return md_table(["Line", "FY2026 profit LGAAP", "FY2026 profit IFRS 17",
                     f"Cumulative to {A.period_label(A.T_HORIZON)} LGAAP",
                     f"Cumulative to {A.period_label(A.T_HORIZON)} IFRS 17",
                     "Difference (CHF)"], rows)


def t_runoff_path(c: DocsContext) -> str:
    sub = c.led[(c.led["lob"] == "TOTAL") & (c.led["t"] >= 1)].copy()
    sub["cum_l"] = sub["profit_l"].cumsum()
    sub["cum_i"] = sub["profit_i"].cumsum()
    rows = []
    for t in (1, 2, 3, 4, 6, 8, 12, 16, 20, A.T_HORIZON):
        r = sub[sub["t"] == t].iloc[0]
        rows.append([str(r["period"]), chf_m(r["cum_l"]), chf_m(r["cum_i"]),
                     chf_m(r["cum_i"] - r["cum_l"], 4), chf_m(r["lic_pv_g"]), chf_m(r["aic_pv"]),
                     chf_m(r["lc"], 3), chf_m(r["npr"], 4)])
    return md_table(["Quarter end", "Cum. profit LGAAP", "Cum. profit IFRS 17", "Gap",
                     "LIC PV", "AIC PV", "LC", "NPR"], rows)


def t_controls(c: DocsContext) -> str:
    rows = [[r.control_id, r.stage, r.name, "PASS" if r.passed else "FAIL", str(r.checks),
             within(r.max_abs_diff, A.TOL_CHF)] for r in c.controls]
    return md_table(["Control", "Stage", "Name", "Result", "Checks", "Max abs diff (CHF)"], rows,
                    "lllcrr")


def t_inputs(c: DocsContext) -> str:
    inp = c.res.engine.inputs
    files = [("treaties_master.csv", inp.treaties), ("property_risk_profile.csv", inp.profile),
             ("gross_triangles_q1_q4.csv", inp.triangles), ("loss_events.csv", inp.events),
             ("gl_ceded_postings.csv", inp.gl), ("snb_yield_curves.csv", inp.curves)]
    rows = [[f"`{f}`", str(len(df)), str(len(df.columns))] for f, df in files]
    return md_table(["File", "Rows", "Columns"], rows, "lrr")


def t_risk_profile(c: DocsContext) -> str:
    p = c.res.engine.inputs.profile
    rows = [[r.band, chf_m(r.sum_insured, 1), pct(r.premium_share), pct(r.surplus_cession)]
            for r in p.itertuples()]
    rows.append(["**Effective**", "", "100.00%", f"**{pct(c.res.engine.surplus_share)}**"])
    return md_table(["Band", "Sum insured (CHF M)", "Premium share", "Surplus cession"], rows)


TABLES: dict[str, Callable[[DocsContext], str]] = {
    name[2:]: fn for name, fn in globals().items() if name.startswith("t_") and callable(fn)
}


# ------------------------------------------------------------------------------------------
# Inline facts
# ------------------------------------------------------------------------------------------
def facts(c: DocsContext) -> dict[str, str]:
    fy = f"FY{A.FIRST_YEAR}"
    out: dict[str, str] = {}
    for lob in ["MOTOR", "PROPERTY", "COMLIAB", "TOTAL"]:
        k = lob.lower()
        for key in ("cr_net_lgaap", "cr_net_ifrs17", "cr_gross_lgaap", "cr_gross_ifrs17"):
            out[f"{k}_fy_{key}"] = pct(c.br(lob, fy, key))
        out[f"{k}_fy_spread"] = pts(c.br(lob, fy, "delta_cr_net"))
        for d in DRIVERS:
            out[f"{k}_fy_{d}"] = pts(c.br(lob, fy, d))
        for q in QUARTERS:
            out[f"{k}_{q.lower()}_cr_net_lgaap"] = pct(c.br(lob, q, "cr_net_lgaap"))
            out[f"{k}_{q.lower()}_cr_net_ifrs17"] = pct(c.br(lob, q, "cr_net_ifrs17"))
            out[f"{k}_{q.lower()}_spread"] = pts(c.br(lob, q, "delta_cr_net"))
    out["gwp_total"] = chf_m(sum(lob.gwp_annual for lob in A.LOBS), 0)
    out["lc_q3"] = chf_m(c.led_at("COMLIAB", 3, "lc"), 3)
    out["lc_q4"] = chf_m(c.led_at("COMLIAB", 4, "lc"), 3)
    out["loreco_q4"] = chf_m(c.led_at("COMLIAB", 4, "loreco"), 3)
    cat = next(r for r in c.res.engine.ceded["PRP_CAT15X5"].xol if r.recovery > 0)
    out["cat_gross"] = chf_m(A.CAT_EVENT_GROSS, 1)
    out["cat_recovery"] = chf_m(cat.recovery, 3)
    out["cat_reinst"] = chf_m(cat.reinstatement_premium, 3)
    out["surplus_share"] = pct(c.res.engine.surplus_share)
    out["n_checks"] = f"{sum(r.checks for r in c.controls):,}"
    out["max_diff"] = within(max(r.max_abs_diff for r in c.controls), A.TOL_CHF)
    tot = c.led[(c.led["lob"] == "TOTAL") & (c.led["t"] >= 1)]
    out["runoff_profit"] = chf_m(float(tot["profit_l"].sum()), 3)
    out["runoff_diff"] = within(float(tot["profit_l"].sum() - tot["profit_i"].sum()), A.TOL_CHF)
    out["horizon"] = A.period_label(A.T_HORIZON)
    out["npr_ye_total"] = chf_m(c.led_at("TOTAL", A.N_REPORT, "npr"), 3)
    out["aic_ye_total"] = chf_m(c.led_at("TOTAL", A.N_REPORT, "aic_pv"), 2)
    out["ceded_ye_nominal"] = chf_m(c.led_at("TOTAL", A.N_REPORT, "lic_nominal_c"), 2)
    return out


# ------------------------------------------------------------------------------------------
def build_context(data_dir: Path | str = DATA_DIR) -> DocsContext:
    res = run_close(data_dir, enforce_controls=False)
    return DocsContext(res, run_all_controls(res, raise_on_failure=True))


def refresh_text(text: str, ctx: DocsContext, fact_map: dict[str, str],
                 rendered: dict[str, str]) -> str:
    def tsub(m: re.Match[str]) -> str:
        name = m.group(2)
        if name not in TABLES:
            raise KeyError(f"unknown table '{name}'")
        if name not in rendered:
            rendered[name] = TABLES[name](ctx)
        return m.group(1) + rendered[name] + m.group(4)

    def fsub(m: re.Match[str]) -> str:
        name = m.group(2)
        if name not in fact_map:
            raise KeyError(f"unknown fact '{name}'")
        return m.group(1) + fact_map[name] + m.group(4)

    return _FACT.sub(fsub, _TABLE.sub(tsub, text))


def update_docs(docs_dir: Path | str = DOCS_DIR, data_dir: Path | str = DATA_DIR,
                check: bool = False) -> list[str]:
    """Refresh every marked region; return the files that changed (or would change)."""
    ctx = build_context(data_dir)
    fact_map = facts(ctx)
    rendered: dict[str, str] = {}
    changed = []
    for p in sorted(Path(docs_dir).glob("*.md")):
        old = p.read_text(encoding="utf-8")
        new = refresh_text(old, ctx, fact_map, rendered)
        if new != old:
            changed.append(p.name)
            if not check:
                p.write_text(new, encoding="utf-8", newline="\n")
    return changed


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Refresh the generated figures in docs/.")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    changed = update_docs(check=args.check)
    if args.check and changed:
        print("stale generated regions in: " + ", ".join(changed), file=sys.stderr)
        raise SystemExit(1)
    print("docs up to date" if not changed else "refreshed: " + ", ".join(changed))


if __name__ == "__main__":
    main()
