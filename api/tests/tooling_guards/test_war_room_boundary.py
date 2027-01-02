"""Step F §1.2, §7.2, K23, and F-G13 AST import boundary guard for war-room and observations modules.

Enforces:
- Zero imports from `backtest`, `strategies`, `research_agent`, or `execution` (§1.2).
- Zero imports from untouched compass/direction or dormant BTC legs modules (§7.2).
- Zero imports of `sklearn` / `scikit_learn`, `jumpmodels`, or `skfolio` (K23).
- Negative-case tests plant each violation and prove the guard fails red.
"""
from __future__ import annotations

import ast
from pathlib import Path

from api.tests.tooling_guards._common import API_DIR, walk_py

FORBIDDEN_TOP_OR_SEGMENTS: frozenset[str] = frozenset({
    "backtest",
    "strategies",
    "research_agent",
    "execution",
    "sklearn",
    "scikit_learn",
    "jumpmodels",
    "skfolio",
})

FORBIDDEN_EXACT_PREFIXES: tuple[str, ...] = (
    "api.analytics.direction",
    "api.data.direction_store",
    "api.data.direction_computed_store",
    "api.routers.direction",
    "api.routers.research_direction",
    "api.analytics.regime.btc_legs",
)


def _target_files(api_root: Path) -> list[Path]:
    files: list[Path] = []
    for rel in (
        "routers/war_room.py",
        "routers/observations.py",
        "models/war_room.py",
        "models/observations.py",
        "data/observations_store.py",
    ):
        p = api_root / rel
        if p.is_file():
            files.append(p)
    wr_dir = api_root / "analytics" / "war_room"
    if wr_dir.is_dir():
        files.extend(sorted(walk_py(wr_dir)))
    return sorted(dict.fromkeys(files))


def _module_package(py_path: Path, api_root: Path) -> list[str]:
    rel = py_path.relative_to(api_root).with_suffix("")
    parts = ["api", *rel.parts]
    return parts[:-1] if parts[-1] != "__init__" else parts[:-1]


def _imported_modules(py_path: Path, api_root: Path) -> list[tuple[int, str]]:
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    pkg = _module_package(py_path, api_root)
    out: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                out.append((node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                base_len = max(0, len(pkg) - (node.level - 1))
                prefix = ".".join(pkg[:base_len])
                full = f"{prefix}.{node.module}" if (prefix and node.module) else (node.module or prefix)
            else:
                full = node.module or ""
            if full:
                out.append((node.lineno, full))
            for alias in node.names:
                if alias.name != "*":
                    out.append((node.lineno, f"{full}.{alias.name}" if full else alias.name))
    return out


def _is_forbidden(mod: str) -> str | None:
    parts = [p for p in mod.split(".") if p]
    for seg in parts:
        if seg in FORBIDDEN_TOP_OR_SEGMENTS:
            return seg
    for prefix in FORBIDDEN_EXACT_PREFIXES:
        if mod == prefix or mod.startswith(f"{prefix}."):
            return prefix
    return None


def find_war_room_boundary_violations(api_root: Path) -> list[str]:
    violations: list[str] = []
    for py_path in _target_files(api_root):
        rel = py_path.relative_to(api_root.parent).as_posix()
        for lineno, mod in _imported_modules(py_path, api_root):
            reason = _is_forbidden(mod)
            if reason is not None:
                violations.append(f"{rel}:{lineno}: forbidden import {mod!r} ({reason})")
    return violations


def test_war_room_and_observations_respect_import_boundary():
    assert _target_files(API_DIR), "Expected war_room and observations modules to exist"
    assert find_war_room_boundary_violations(API_DIR) == []


def test_negative_planted_forbidden_imports_fail_boundary_guard(tmp_path):
    fake_api = tmp_path / "api"
    (fake_api / "routers").mkdir(parents=True)
    (fake_api / "analytics" / "war_room").mkdir(parents=True)
    (fake_api / "data").mkdir(parents=True)

    (fake_api / "routers" / "war_room.py").write_text(
        "import api.analytics.backtest\n"
        "from api.analytics.strategies import rules\n"
        "from api.routers import direction\n",
        encoding="utf-8",
    )
    (fake_api / "analytics" / "war_room" / "cycles.py").write_text(
        "from ..backtest import engine\n"
        "import research_agent\n"
        "import sklearn\n"
        "import jumpmodels\n"
        "from skfolio import optimization\n",
        encoding="utf-8",
    )
    (fake_api / "data" / "observations_store.py").write_text(
        "from api.execution import gateway\n"
        "from api.analytics.regime import btc_legs\n",
        encoding="utf-8",
    )

    violations = find_war_room_boundary_violations(fake_api)
    joined = "\n".join(violations)
    for token in (
        "backtest",
        "strategies",
        "api.routers.direction",
        "research_agent",
        "sklearn",
        "jumpmodels",
        "skfolio",
        "execution",
        "api.analytics.regime.btc_legs",
    ):
        assert token in joined, f"Expected planted violation {token!r} in:\n{joined}"
    assert len(violations) >= 10
