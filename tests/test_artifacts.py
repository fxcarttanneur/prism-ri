"""The notebook, the generated docs regions and the governance draft stay in sync with the close."""

from __future__ import annotations

import json
import re

import matplotlib
import pytest

from prism_ri import governance_agent as G
from prism_ri.paths import DOCS_DIR, OUTPUT_DIR, ROOT

matplotlib.use("Agg")
NOTEBOOK = ROOT / "notebooks" / "01_ri_gross_to_net_walk.ipynb"


def test_notebook_runs_end_to_end() -> None:
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    ns: dict[str, object] = {}
    for cell in nb["cells"]:
        if cell["cell_type"] != "code":
            continue
        src = "".join(cell["source"])
        if "piplite" in src:
            continue  # JupyterLite-only install cell
        exec(compile(src, "notebook", "exec"), ns)  # noqa: S102
    controls = ns["controls"]
    assert all(c.passed for c in controls)  # type: ignore[attr-defined]


def test_notebook_has_no_typed_chf_figures() -> None:
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    for cell in nb["cells"]:
        src = "".join(cell["source"])
        assert not re.search(r"\d{1,3}(,\d{3}){2,}", src), "hardcoded amount in notebook"
        assert cell.get("outputs", []) == [] or cell["cell_type"] == "code"


def test_docs_generated_regions_are_current() -> None:
    from prism_ri.docs_tables import update_docs

    if not any(DOCS_DIR.glob("0*.md")):
        pytest.skip("docs not written yet")
    assert update_docs(check=True) == []


def test_governance_draft_verifies() -> None:
    if not (G.GOV_DIR / G.DRAFT).exists() or not (OUTPUT_DIR / "audit_pack.json").exists():
        pytest.skip("no committed governance draft")
    assert G.verify(G.load_pack()) == []


def test_governance_gate_rejects_typed_numbers() -> None:
    pack = G.load_pack() if (OUTPUT_DIR / "audit_pack.json").exists() else None
    if pack is None:
        pytest.skip("no audit pack")
    bad = {"engine": "offline", "paragraphs": ["The net ratio is 95.2% this year."]}
    assert G.check_draft(bad, pack)
    unknown = {"engine": "offline", "paragraphs": ["{TOTAL.FY2026.not_a_key:pct}"]}
    assert G.check_draft(unknown, pack)
    assert G.check_draft(G.offline_draft(), pack) == []


def test_summary_links_resolve() -> None:
    summary = DOCS_DIR / "SUMMARY.md"
    links = re.findall(r"\]\(([^)]+\.md)\)", summary.read_text(encoding="utf-8"))
    chapters = {"01-executive-summary.md", "02-gross-to-net-bridge-math.md",
                "03-treaty-mechanics-lgap-ifrs17.md", "04-loss-recovery-and-default-risk.md",
                "05-close-acceleration-dag.md", "06-ai-governance-controls.md",
                "07-q1-q4-case-study.md", "appendix-a-schema.md", "appendix-b-controls.md",
                "appendix-c-conservation-proof.md", "appendix-d-references.md"}
    assert chapters <= set(links)
    missing = [l for l in links if not (DOCS_DIR / l).exists()]
    if missing and not any(DOCS_DIR.glob("0*.md")):
        pytest.skip("docs not written yet")
    assert missing == []


