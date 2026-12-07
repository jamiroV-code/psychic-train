"""F3 owner decision: pytrends is installed in the api environment, pinned like the workflow's `--with` pin."""
from __future__ import annotations

import re
from importlib import metadata
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def test_pytrends_imports_in_the_api_env():
    import pytrends.request  # noqa: F401


def test_pytrends_version_matches_pyproject_and_workflow_pin():
    assert metadata.version("pytrends") == "4.9.2"
    assert '"pytrends==4.9.2"' in (REPO / "api" / "pyproject.toml").read_text(encoding="utf-8")
    pins = set(re.findall(r"pytrends==([0-9.]+)",
                          (REPO / ".github" / "workflows" / "attention-refresh.yml").read_text(encoding="utf-8")))
    assert pins == {"4.9.2"}
