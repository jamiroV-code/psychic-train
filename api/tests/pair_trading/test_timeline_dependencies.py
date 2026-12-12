"""Timetable v2 Slice 1a dependencies (T1a-21): `orjson==3.11.9` is a direct runtime dependency with no platform
marker, `hypothesis==6.173.2` is in the `dev` group only, and the lock adds no runtime package (only the dev-only
`hypothesis` and its dev dependency `sortedcontainers`)."""
from __future__ import annotations

import os
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

API = Path(__file__).resolve().parents[2]
PYPROJECT = tomllib.loads((API / "pyproject.toml").read_text(encoding="utf-8"))
LOCK = tomllib.loads((API / "uv.lock").read_text(encoding="utf-8"))


def _pkg(name: str) -> dict:
    return next(p for p in LOCK["package"] if p["name"] == name)


def test_orjson_is_a_direct_runtime_dependency_pinned_to_the_locked_version():
    assert "orjson==3.11.9" in PYPROJECT["project"]["dependencies"]
    assert _pkg("orjson")["version"] == "3.11.9"
    api = _pkg("api")
    edge = next(d for d in api["dependencies"] if d["name"] == "orjson")
    assert "marker" not in edge                                  # no platform marker on the direct edge


def test_hypothesis_is_dev_only():
    assert not any(d.startswith("hypothesis") for d in PYPROJECT["project"]["dependencies"])
    assert "hypothesis==6.173.2" in PYPROJECT["dependency-groups"]["dev"]
    for group, deps in PYPROJECT["dependency-groups"].items():
        if group != "dev":
            assert not any(str(d).startswith("hypothesis") for d in deps), group
    assert _pkg("hypothesis")["version"] == "6.173.2"
    dev = {d["name"] for d in _pkg("api")["dev-dependencies"]["dev"]}
    assert "hypothesis" in dev and "hypothesis" not in {d["name"] for d in _pkg("api")["dependencies"]}


def test_hypothesis_and_sortedcontainers_are_reachable_only_from_the_dev_group():
    runtime = {d["name"] for d in _pkg("api")["dependencies"]}
    seen, todo = set(), list(runtime)
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        todo.extend(d["name"] for d in _pkg(name).get("dependencies", []))
    assert not {"hypothesis", "sortedcontainers"} & seen


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not on PATH")
def test_uv_export_without_dev_lists_orjson_without_a_marker_and_no_hypothesis():
    env = {**os.environ, "UV_FROZEN": "1", "UV_OFFLINE": "1"}
    out = subprocess.run(["uv", "export", "--project", str(API), "--frozen", "--no-dev", "--no-hashes"],
                         capture_output=True, text=True, env=env, timeout=120, check=True).stdout
    lines = [ln.strip() for ln in out.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    orjson = [ln for ln in lines if ln.startswith("orjson")]
    assert orjson == ["orjson==3.11.9"]
    assert not any(ln.startswith(("hypothesis", "sortedcontainers")) for ln in lines)
