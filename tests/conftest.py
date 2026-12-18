"""Shared fixtures: one deterministic close on freshly generated data."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from prism_ri.data_generator import generate
from prism_ri.ri_bridge import CloseResult, run_close


@pytest.fixture(scope="session")
def data_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("synthetic")
    generate(d)
    return d


@pytest.fixture(scope="session")
def close(data_dir: Path) -> CloseResult:
    return run_close(data_dir, enforce_controls=False)


@pytest.fixture()
def tampered(close: CloseResult) -> CloseResult:
    """A deep copy that a test may corrupt without touching the shared close."""
    return copy.deepcopy(close)
