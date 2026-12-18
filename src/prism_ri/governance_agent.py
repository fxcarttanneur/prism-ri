"""Probabilistic edge: CFO Gross-to-Net commentary drafted from the Audit Pack, never from ledgers.

Boundary (CLAUDE.md section 4): the agent reads only ``outputs/audit_pack.json``, writes only under
``governance/`` and cannot change a ledger figure. A draft is prose with placeholders such as
``{TOTAL.FY2026.cr_net_ifrs17:pct}``; figures are substituted from the audited close at render
time, and ``--verify`` rejects any draft that types a number of its own or cites an unknown key.

Engines
    offline  deterministic template (default, free, used by CI)
    api      Claude API (``pip install -e ".[ai]"``, credentials via ``ant auth login`` or
             ``ANTHROPIC_API_KEY``); the model only writes the placeholder prose

Usage::

    python -m prism_ri.governance_agent --engine offline   # draft + render
    python -m prism_ri.governance_agent --render           # re-render the committed draft
    python -m prism_ri.governance_agent --verify           # gate used by CI and pytest
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

from prism_ri.paths import OUTPUT_DIR, ROOT

GOV_DIR = ROOT / "governance"
PERIOD = "FY2026"
DRAFT = f"cfo_commentary_{PERIOD}.json"
RENDERED = f"cfo_commentary_{PERIOD}.md"
FLAGS = f"threshold_flags_{PERIOD}.json"
DEFAULT_MODEL = "claude-opus-5-5"

# Threshold flags proposed to the human reviewer (what-if, never applied to the ledger).
THRESHOLDS = {
    "abs_delta_cr_net_pts": 5.0,  # |CR_Net_IFRS17 - CR_Net_LGAAP| in points, per line, FY
    "npr_to_aic_pct": 0.25,  # year-end NPR as % of discounted AIC, per treaty
    "loss_recovery_cr_pts": 0.5,  # |d_LossRecovery| in points, per line, FY
}

_PLACEHOLDER = re.compile(r"\{([A-Z]+)\.([A-Za-z0-9]+)\.([a-z_0-9]+)(?::(pct|pts|chf))?\}")
_ALLOWED_DIGITS = re.compile(
    r"IFRS 17(\.\d+[A-Z]?)*|CTL-0[1-8]|Q[1-4]|FY20\d\d|20\d\d|\d+% quota share"
)


def load_pack(out_dir: Path | str = OUTPUT_DIR) -> dict[str, Any]:
    return json.loads((Path(out_dir) / "audit_pack.json").read_text(encoding="utf-8"))


def _lookup(pack: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {(b["lob"], b["period"]): b for b in pack["bridge"]}


def _fmt(value: float, kind: str | None) -> str:
    if kind == "pct":
        return f"{100 * value:.1f}%"
    if kind == "pts":
        return f"{100 * value:+.1f} pts"
    if kind == "chf":
        return f"CHF {value / 1e6:,.1f}M"
    return f"{value}"


def render(draft: dict[str, Any], pack: dict[str, Any]) -> str:
    """Substitute audited figures into the placeholder prose."""
    look = _lookup(pack)

    def sub(m: re.Match[str]) -> str:
        lob, period, key, kind = m.groups()
        if (lob, period) not in look or key not in look[(lob, period)]:
            raise KeyError(f"unknown placeholder {m.group(0)}")
        return _fmt(float(look[(lob, period)][key]), kind)

    body = "\n\n".join(_PLACEHOLDER.sub(sub, p) for p in draft["paragraphs"])
    header = (f"# CFO Gross-to-Net Combined Ratio commentary, {PERIOD}\n\n"
              f"_Draft by the governance agent ({draft['engine']} engine) for human review. "
              f"Figures are substituted from the audited close; all control gates passed: "
              f"{'yes' if pack['all_controls_passed'] else 'NO'}._\n\n")
    return header + body + "\n"


def threshold_flags(pack: dict[str, Any]) -> list[dict[str, Any]]:
    flags: list[dict[str, Any]] = []
    for b in pack["bridge"]:
        if b["period"] != PERIOD or b["lob"] == "TOTAL":
            continue
        if abs(100 * b["delta_cr_net"]) > THRESHOLDS["abs_delta_cr_net_pts"]:
            flags.append({"flag": "net_cr_spread", "lob": b["lob"],
                          "value_pts": round(100 * b["delta_cr_net"], 4),
                          "threshold_pts": THRESHOLDS["abs_delta_cr_net_pts"]})
        if abs(100 * b["d_loss_rec"]) > THRESHOLDS["loss_recovery_cr_pts"]:
            flags.append({"flag": "loss_recovery_component", "lob": b["lob"],
                          "value_pts": round(100 * b["d_loss_rec"], 4),
                          "threshold_pts": THRESHOLDS["loss_recovery_cr_pts"]})
    for t in pack["treaties"]:
        if t["ye_aic_pv"] > 0:
            ratio = 100 * t["ye_npr"] / t["ye_aic_pv"]
            if ratio > THRESHOLDS["npr_to_aic_pct"]:
                flags.append({"flag": "npr_to_aic", "treaty_id": t["treaty_id"],
                              "value_pct": round(ratio, 4),
                              "threshold_pct": THRESHOLDS["npr_to_aic_pct"]})
    return flags


def offline_draft() -> dict[str, Any]:
    p = PERIOD
    return {
        "engine": "offline",
        "paragraphs": [
            (f"**Headline.** The net combined ratio closes at {{TOTAL.{p}.cr_net_ifrs17:pct}} "
            f"under IFRS 17 against {{TOTAL.{p}.cr_net_lgaap:pct}} under Local GAAP, a spread of "
            f"{{TOTAL.{p}.delta_cr_net:pts}}. The gross spread imported from Prism-PC-Bridge "
            f"explains {{TOTAL.{p}.d_gross:pts}} of it; re-basing that spread from gross to net "
            f"premium contributes {{TOTAL.{p}.eps_denom:pts}}."),
            (f"**Reinsurance drivers.** Discounting of the Asset for Incurred Claims, together "
            f"with the risk adjustment for risk transferred, moves the net ratio by "
            f"{{TOTAL.{p}.d_aic_disc:pts}}. Reclassifying non-contingent ceding commissions and "
            f"reinstatement premiums under IFRS 17.86 moves it by "
            f"{{TOTAL.{p}.d_comm_reinst:pts}}, the Property coverage-pattern effect by "
            f"{{TOTAL.{p}.d_tb:pts}} and the reinsurer non-performance adjustment by "
            f"{{TOTAL.{p}.d_npr_cr:pts}}."),
            (f"**Commercial Liability.** The Q3 expense shock and the Q4 fall in CHF rates made "
            f"the 2026 cohort onerous. The 40% quota share recognises a Loss-Recovery Component "
            f"under IFRS 17.66A worth {{COMLIAB.{p}.d_loss_rec:pts}} on the line's net ratio, "
            f"which closes at {{COMLIAB.{p}.cr_net_ifrs17:pct}} (Local GAAP "
            f"{{COMLIAB.{p}.cr_net_lgaap:pct}})."),
            (f"**Property and Motor.** The Q2 storm loaded Property's gross ratio; after the "
            f"surplus and catastrophe covers the line nets at {{PROPERTY.{p}.cr_net_ifrs17:pct}} "
            f"under IFRS 17. Motor nets at {{MOTOR.{p}.cr_net_ifrs17:pct}}, with its sliding-scale "
            f"commission and per-occurrence XoL recoveries reconciled under CTL-02 and CTL-03."),
            ("**Controls.** Every figure above passed CTL-01 to CTL-08 before this draft was "
            "written. Threshold flags, if any, are proposals for the reviewer and change no "
            "ledger figure."),
        ],
    }


def api_draft(pack: dict[str, Any], model: str | None = None) -> dict[str, Any]:
    """Ask Claude for placeholder prose. Figures never come from the model."""
    import anthropic  # optional dependency: pip install -e ".[ai]"

    keys = sorted({k for b in pack["bridge"] for k in b if k not in ("lob", "period")})
    system = (
        "You draft CFO commentary on a reinsurance Gross-to-Net combined-ratio walk. "
        "Never write a number. Cite every figure with a placeholder {LOB.PERIOD.key:fmt}, where "
        "LOB is MOTOR, PROPERTY, COMLIAB or TOTAL, PERIOD is 2026Q1..2026Q4 or FY2026, key is "
        f"one of {', '.join(keys)}, and fmt is pct (ratios), pts (ratio changes) or chf "
        "(amounts). Return JSON only: {\"paragraphs\": [\"...\", ...]}, four to six paragraphs."
    )
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=model or os.environ.get("PRISM_GOVERNANCE_MODEL") or DEFAULT_MODEL,
        max_tokens=16000,
        output_config={"effort": "medium"},
        system=system,
        messages=[{"role": "user", "content": json.dumps(pack)}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("the model declined to draft; use --engine offline")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    text = text[text.find("{"): text.rfind("}") + 1]
    return {"engine": "api", "paragraphs": json.loads(text)["paragraphs"]}


def check_draft(draft: dict[str, Any], pack: dict[str, Any]) -> list[str]:
    """Gate: no typed numbers, only known placeholders."""
    problems = []
    for i, para in enumerate(draft["paragraphs"]):
        if re.search(r"\d", _ALLOWED_DIGITS.sub("", _PLACEHOLDER.sub("", para))):
            problems.append(f"paragraph {i + 1} types a number")
    try:
        render(draft, pack)
    except KeyError as e:
        problems.append(str(e))
    return problems


def write(draft: dict[str, Any], pack: dict[str, Any], gov_dir: Path = GOV_DIR) -> None:
    gov_dir.mkdir(parents=True, exist_ok=True)
    (gov_dir / DRAFT).write_text(json.dumps(draft, indent=2) + "\n", encoding="utf-8",
                                 newline="\n")
    (gov_dir / RENDERED).write_text(render(draft, pack), encoding="utf-8", newline="\n")
    (gov_dir / FLAGS).write_text(json.dumps(threshold_flags(pack), indent=2) + "\n",
                                 encoding="utf-8", newline="\n")


def verify(pack: dict[str, Any], gov_dir: Path = GOV_DIR) -> list[str]:
    draft = json.loads((gov_dir / DRAFT).read_text(encoding="utf-8"))
    problems = check_draft(draft, pack)
    if (gov_dir / RENDERED).read_text(encoding="utf-8") != render(draft, pack):
        problems.append(f"{RENDERED} differs from the draft rendered on the audited close")
    flags = json.loads((gov_dir / FLAGS).read_text(encoding="utf-8"))
    if flags != threshold_flags(pack):
        problems.append(f"{FLAGS} differs from the thresholds applied to the audited close")
    return problems


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Draft CFO Gross-to-Net commentary.")
    ap.add_argument("--engine", choices=["offline", "api"], default="offline")
    ap.add_argument("--render", action="store_true", help="re-render the committed draft")
    ap.add_argument("--verify", action="store_true", help="gate the committed draft")
    ap.add_argument("--out-dir", default=str(OUTPUT_DIR))
    args = ap.parse_args(argv)
    pack = load_pack(args.out_dir)
    if args.verify:
        problems = verify(pack)
        if problems:
            raise SystemExit("governance draft rejected:\n- " + "\n- ".join(problems))
        print("governance draft verified")
        return
    if args.render:
        draft = json.loads((GOV_DIR / DRAFT).read_text(encoding="utf-8"))
    else:
        draft = offline_draft() if args.engine == "offline" else api_draft(pack)
    problems = check_draft(draft, pack)
    if problems:
        raise SystemExit("draft rejected:\n- " + "\n- ".join(problems))
    write(draft, pack)
    print(f"wrote governance/{RENDERED} and governance/{FLAGS}")


if __name__ == "__main__":
    main()
