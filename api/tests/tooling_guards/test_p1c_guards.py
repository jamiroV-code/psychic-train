"""Step 10: Static tooling guards for P1c OI archive backfill & DefiLlama DEX volume (AC-17, C-1)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from api.tests.network_guard import deny_network
from api.tests.tooling_guards import test_pc_collector_guards as pc_guards
from api.tests.tooling_guards._common import API_DIR, REPO_ROOT

ATTN_DIR = API_DIR / "data" / "attention"
SCRIPTS_DIR = API_DIR / "scripts"

P1C_PURE = (ATTN_DIR / "oi_archive_parse.py",)
P1C_FETCH = (ATTN_DIR / "oi_archive.py", ATTN_DIR / "defillama_dex.py")
P1C_CORE = P1C_PURE + P1C_FETCH + (SCRIPTS_DIR / "backfill_oi_archive.py",)
P1C_TESTS = (
    API_DIR / "tests" / "pair_trading" / "test_p1c_rows.py",
    API_DIR / "tests" / "data" / "attention" / "test_oi_archive_parse.py",
    API_DIR / "tests" / "data" / "attention" / "test_oi_archive.py",
    API_DIR / "tests" / "scripts" / "test_backfill_oi_archive.py",
    API_DIR / "tests" / "data" / "attention" / "test_defillama_dex.py",
    API_DIR / "tests" / "data" / "test_spot_volume_refresh_p1c.py",
    API_DIR / "tests" / "analytics" / "attention" / "test_sources_p1c.py",
    API_DIR / "tests" / "tooling_guards" / "test_p1c_guards.py",
)

ALLOWED_BINANCE_BULK_NAMES = frozenset({
    "MAX_MEMBER_BYTES",
    "METRICS_COLUMNS",
    "parse_metrics_csv",
    "read_archive",
})


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _imports(src: str) -> set[str]:
    mods: set[str] = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    return mods


def test_p1c_fetch_modules_use_honest_user_agent_and_no_evasion():
    for path in P1C_FETCH:
        src = _read(path)
        assert "HONEST_USER_AGENT" in src, path.name
        assert not pc_guards.EVASION.search(src), path.name


def test_p1c_modules_have_no_first_seen_cache_root_raw_atomic_or_db():
    for path in P1C_CORE:
        src = _read(path)
        assert "first_seen" not in src, path.name
        assert not re.search(r"\bCACHE_ROOT\b", src), path.name
        assert "os.replace(" not in src, path.name
        assert ".to_parquet(" not in src, path.name
        assert "perp_positioning" not in src, path.name
        assert "pair_trading/cache" not in src, path.name
        mods = _imports(src)
        assert not any(m in ("sqlite3", "duckdb") or m.startswith(("sqlite3.", "duckdb.")) for m in mods), path.name


def test_p1c_only_imports_pure_binance_bulk_parsers_never_perp_transport_or_cache():
    for path in P1C_CORE:
        tree = ast.parse(_read(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("api.data.perp"), f"{path.name}: {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("api.data.perp"):
                assert node.module == "api.data.perp.sources.binance_bulk", f"{path.name}: {node.module}"
                for alias in node.names:
                    assert alias.name in ALLOWED_BINANCE_BULK_NAMES, f"{path.name}: {alias.name}"


def test_backfill_script_is_never_wired_into_launcher_or_refresh_attention():
    assert "backfill_oi_archive" not in _read(SCRIPTS_DIR / "refresh_attention.py")
    deploy_dir = REPO_ROOT / "deploy"
    if deploy_dir.is_dir():
        for p in deploy_dir.rglob("*.ps1"):
            assert "backfill_oi_archive" not in _read(p), p.name


def test_every_p1c_test_file_carries_deny_network():
    for path in P1C_TESTS:
        assert path.exists(), path
        assert "deny_network(" in _read(path), path.name
