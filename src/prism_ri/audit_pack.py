"""Reproducible JSON / Markdown close Audit Pack.

The JSON is the only input the AI governance agent may read (CLAUDE.md section 4). It carries the
SHA-256 of every input file, the full Q1-Q4 + FY2026 bridge, treaty-level ceded results, the
loss-component / Loss-Recovery figures, the run-off conservation totals and the CTL-01..CTL-08
outcomes. Nothing in it depends on the clock, so identical inputs give a byte-identical pack.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

from prism_ri import __version__
from prism_ri import assumptions as A
from prism_ri.paths import DATA_DIR, OUTPUT_DIR

if TYPE_CHECKING:
    from prism_ri.controls import ControlResult
    from prism_ri.ri_bridge import CloseResult

INPUT_FILES = [
    "treaties_master.csv", "property_risk_profile.csv", "gross_triangles_q1_q4.csv",
    "loss_events.csv", "gl_ceded_postings.csv", "snb_yield_curves.csv",
]
BRIDGE_KEYS = [
    "cr_gross_lgaap", "cr_gross_ifrs17", "cr_net_lgaap", "cr_net_ifrs17", "delta_cr_net",
    "d_gross", "d_tb", "d_comm_reinst", "d_aic_disc", "d_npr_cr", "d_loss_rec", "eps_denom",
    "P_g", "ISR_g", "D_l", "D_i", "N_l", "N_i", "profit_l", "profit_i",
]


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else ""


def _r(x: float, nd: int = 6) -> float:
    return round(float(x), nd)


def build_audit_pack(res: CloseResult, results: list[ControlResult],
                     data_dir: Path | str = DATA_DIR) -> dict[str, object]:
    d = Path(data_dir)
    bridge = [
        {"lob": r["lob"], "period": r["period"], **{k: _r(r[k], 10 if k.startswith(("cr", "d_",
                                                         "eps", "delta")) else 2)
                                                  for k in BRIDGE_KEYS}}
        for _, r in res.bridge.iterrows()
    ]
    tl = res.treaty_ledger
    rep = tl[(tl["t"] >= 1) & (tl["t"] <= A.N_REPORT)]
    treaties = []
    for tid, sub in rep.groupby("treaty_id", sort=False):
        end = tl[(tl["treaty_id"] == tid) & (tl["t"] == A.N_REPORT)].iloc[0]
        treaties.append({
            "treaty_id": tid, "lob": str(sub["lob"].iloc[0]), "kind": str(sub["kind"].iloc[0]),
            "fy_ceded_premium_lgaap": _r(sub["ceded_earned_l"].sum(), 2),
            "fy_ri_premium_alloc_ifrs17": _r(sub["alloc_i"].sum(), 2),
            "fy_commission_fixed": _r(sub["comm_fixed_l"].sum(), 2),
            "fy_commission_contingent": _r(sub["comm_var"].sum(), 2),
            "fy_reinstatement_premium": _r(sub["reinst"].sum(), 2),
            "fy_ceded_incurred_nominal": _r(sub["ceded_incurred"].sum(), 2),
            "ye_lic_nominal_ceded": _r(end["lic_nominal_c"], 2),
            "ye_aic_pv": _r(end["aic_pv"], 2), "ye_ra_ceded": _r(end["ra_c"], 2),
            "ye_npr": _r(end["npr"], 2), "ye_loreco": _r(end["loreco"], 2),
            "ye_aic_total": _r(end["aic_total"], 2),
        })
    led = res.ledger
    q = led[(led["lob"] == "COMLIAB") & (led["t"] <= A.N_REPORT)]
    lc = [{"period": p, "loss_component": _r(a, 2), "loss_recovery_component": _r(b, 2)}
          for p, a, b in zip(q["period"], q["lc"], q["loreco"])]
    runoff = []
    for lob, sub in led[led["t"] >= 1].groupby("lob", sort=False):
        runoff.append({"lob": lob, "cumulative_profit_lgaap": _r(sub["profit_l"].sum(), 4),
                       "cumulative_profit_ifrs17": _r(sub["profit_i"].sum(), 4),
                       "difference": _r(sub["profit_l"].sum() - sub["profit_i"].sum(), 9)})
    return {
        "package": "prism-ri", "version": __version__, "seed": A.SEED,
        "reporting_periods": [A.period_label(t) for t in range(1, A.N_REPORT + 1)],
        "run_off_horizon": A.period_label(A.T_HORIZON), "currency": "CHF",
        "tolerance_chf": A.TOL_CHF,
        "inputs_sha256": {f: _sha256(d / f) for f in INPUT_FILES},
        "all_controls_passed": all(r.passed for r in results),
        "controls": [r.to_dict() for r in results],
        "bridge": bridge,
        "treaties": treaties,
        "loss_component_comliab": lc,
        "run_off_conservation": runoff,
        "surplus_effective_cession": _r(res.engine.surplus_share, 10),
    }


def render_markdown(pack: dict[str, object]) -> str:
    lines = [
        "# Prism-RI close Audit Pack",
        "",
        (f"Version {pack['version']}, seed {pack['seed']}, periods "
        f"{', '.join(pack['reporting_periods'])} (run-off to {pack['run_off_horizon']}), CHF."),
        "",
        (f"**All control gates passed: {'yes' if pack['all_controls_passed'] else 'NO'}** "
        f"(tolerance {pack['tolerance_chf']:.0e} CHF)."),
        "",
        "## Control gates",
        "",
        "| Control | Stage | Name | Result | Checks | Max abs diff |",
        "| :--- | :--- | :--- | :---: | ---: | ---: |",
    ]
    for c in pack["controls"]:  # type: ignore[union-attr]
        lines.append(f"| {c['control_id']} | {c['stage']} | {c['name']} | "
                     f"{'PASS' if c['passed'] else 'FAIL'} | {c['checks']} | "
                     f"{c['max_abs_diff']:.2e} |")
    lines += ["", "## Net combined ratio walk (TOTAL, % of net premium)", "",
              ("| Period | CR Net LGAAP | dGross | dTB | dComm/Reinst | dAIC | dNPR | dLoReCo | "
              "eps | CR Net IFRS 17 |"),
              "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for b in pack["bridge"]:  # type: ignore[union-attr]
        if b["lob"] != "TOTAL":
            continue
        vals = [b[k] for k in ("cr_net_lgaap", "d_gross", "d_tb", "d_comm_reinst", "d_aic_disc",
                               "d_npr_cr", "d_loss_rec", "eps_denom", "cr_net_ifrs17")]
        lines.append(f"| {b['period']} | " + " | ".join(f"{100 * v:.2f}" for v in vals) + " |")
    lines += ["", "## Run-off conservation (CTL-08)", "",
              "| LoB | Cumulative profit LGAAP | Cumulative profit IFRS 17 | Difference |",
              "| :--- | ---: | ---: | ---: |"]
    for r in pack["run_off_conservation"]:  # type: ignore[union-attr]
        lines.append(f"| {r['lob']} | {r['cumulative_profit_lgaap']:,.2f} | "
                     f"{r['cumulative_profit_ifrs17']:,.2f} | {r['difference']:.2e} |")
    lines += ["", "## Input fingerprints (SHA-256)", ""]
    for f, h in pack["inputs_sha256"].items():  # type: ignore[union-attr]
        lines.append(f"- `{f}`: `{h}`")
    return "\n".join(lines) + "\n"


def write_audit_pack(res: CloseResult, results: list[ControlResult],
                     out_dir: Path | str = OUTPUT_DIR, data_dir: Path | str = DATA_DIR
                     ) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pack = build_audit_pack(res, results, data_dir)
    pj = out / "audit_pack.json"
    pm = out / "audit_pack.md"
    pj.write_text(json.dumps(pack, indent=2) + "\n", encoding="utf-8", newline="\n")
    pm.write_text(render_markdown(pack), encoding="utf-8", newline="\n")
    return pj, pm
