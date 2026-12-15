"""The api suite runs in parallel by default (pytest-xdist), sized so it never starves the owner's PC.

`api/pyproject.toml` addopts carries `-n auto --dist worksteal`, so `uv run --project api pytest api/ -q` (the CI
command and the local gate) fans out without any flag. `pytest_xdist_auto_num_workers` in `api/tests/conftest.py`
picks the count: every core on CI, half the cores anywhere else (the owner's PC also serves the live site and its
collectors), and `PYTEST_XDIST_AUTO_NUM_WORKERS` overrides both. These checks keep that wiring from drifting.
"""
from __future__ import annotations

import os
import tomllib

import pytest

from api.tests import conftest as root_conftest
from api.tests.tooling_guards._common import API_DIR, WORKFLOWS

PYPROJECT = tomllib.loads((API_DIR / "pyproject.toml").read_text(encoding="utf-8"))
LOCK = tomllib.loads((API_DIR / "uv.lock").read_text(encoding="utf-8"))


def _addopts() -> str:
    return PYPROJECT["tool"]["pytest"]["ini_options"]["addopts"]


def test_xdist_is_pinned_in_the_dev_group_only():
    assert "pytest-xdist==3.8.0" in PYPROJECT["dependency-groups"]["dev"]
    assert not any(d.startswith("pytest-xdist") for d in PYPROJECT["project"]["dependencies"])
    for group, deps in PYPROJECT["dependency-groups"].items():
        if group != "dev":
            assert not any(str(d).startswith("pytest-xdist") for d in deps), group
    locked = next(p for p in LOCK["package"] if p["name"] == "pytest-xdist")
    assert locked["version"] == "3.8.0"
    api = next(p for p in LOCK["package"] if p["name"] == "api")
    assert "pytest-xdist" in {d["name"] for d in api["dev-dependencies"]["dev"]}
    assert "pytest-xdist" not in {d["name"] for d in api["dependencies"]}


def test_addopts_runs_parallel_and_keeps_integration_opt_in():
    opts = _addopts()
    assert "-m 'not integration'" in opts
    assert "-n auto" in opts
    assert "--dist worksteal" in opts


def test_ci_runs_the_default_command_so_it_inherits_the_parallel_addopts():
    """CI must not pin a worker count or force a single process: GitHub sets CI=true and the hook then uses every
    core. A `-n 0`, `-p no:xdist` or fixed `-n <k>` in ci.yml would silently undo the speed-up."""
    text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    pytest_lines = [ln.strip() for ln in text.splitlines() if "pytest api/" in ln and "run:" in ln]
    assert pytest_lines == ["run: uv run --project api pytest api/ -q"]


@pytest.mark.parametrize(
    ("env", "cpus", "expected"),
    [
        ({"CI": "true"}, 4, 4),
        ({}, 4, 2),
        ({}, 16, 8),
        ({}, 1, 1),
        ({"CI": "false"}, 8, 4),
        ({"PYTEST_XDIST_AUTO_NUM_WORKERS": "3"}, 16, 3),
        ({"PYTEST_XDIST_AUTO_NUM_WORKERS": "3", "CI": "true"}, 16, 3),
        ({"PYTEST_XDIST_AUTO_NUM_WORKERS": "lots"}, 8, 4),
    ],
)
def test_auto_worker_count(monkeypatch, env, cpus, expected):
    for name in ("CI", "PYTEST_XDIST_AUTO_NUM_WORKERS"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    if hasattr(os, "sched_getaffinity"):
        monkeypatch.setattr(os, "sched_getaffinity", lambda _pid: set(range(cpus)))
    else:
        monkeypatch.setattr(os, "cpu_count", lambda: cpus)
    assert root_conftest.pytest_xdist_auto_num_workers(None) == expected
