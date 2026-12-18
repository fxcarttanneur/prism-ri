"""Default locations of the data, output and docs folders.

From a source checkout (``pip install -e .``) they sit at the repository root. Anywhere else, such
as a wheel installed in JupyterLite, they are resolved against the current working directory.
"""

from __future__ import annotations

from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
ROOT = _REPO if (_REPO / "pyproject.toml").exists() else Path.cwd()
DATA_DIR = ROOT / "data" / "synthetic"
OUTPUT_DIR = ROOT / "outputs"
DOCS_DIR = ROOT / "docs"
