"""WP4 Step 14: Static tooling guards for P2 keyed collectors (AC-17, D2-2, D2-5)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from api.tests.network_guard import deny_network
from api.tests.tooling_guards import test_pc_collector_guards as pc_guards
from api.tests.tooling_guards._common import API_DIR

ATTN_DIR = API_DIR / "data" / "attention"

P2_PURE = (
    ATTN_DIR / "gh_parse.py",
    ATTN_DIR / "yt_parse.py",
    ATTN_DIR / "fc_parse.py",
    ATTN_DIR / "monid_parse.py",
)
P2_FETCH = (
    ATTN_DIR / "github_dev.py",
    ATTN_DIR / "youtube_channels.py",
    ATTN_DIR / "farcaster.py",
    ATTN_DIR / "tiktok_rotated.py",
)
P2_CORE = P2_PURE + P2_FETCH
P2_TESTS = (
    API_DIR / "tests" / "data" / "attention" / "test_p2_registration.py",
    API_DIR / "tests" / "deploy" / "test_stream_keys_shape.py",
    API_DIR / "tests" / "data" / "attention" / "test_github_dev.py",
    API_DIR / "tests" / "data" / "attention" / "test_p2_voices.py",
    API_DIR / "tests" / "data" / "attention" / "test_tiktok_rotated.py",
    API_DIR / "tests" / "scripts" / "test_refresh_attention_p2.py",
    API_DIR / "tests" / "tooling_guards" / "test_p2_guards.py",
)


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


def test_p2_fetch_modules_have_honest_user_agent_and_no_evasion():
    for path in P2_FETCH:
        src = _read(path)
        assert "USER_AGENT" in src, path.name
        assert not pc_guards.EVASION.search(src), path.name


def test_p2_modules_have_no_forbidden_patterns():
    for path in P2_CORE:
        src = _read(path)
        assert "first_seen" not in src, path.name
        assert not re.search(r"\bCACHE_ROOT\b", src), path.name
        assert "os.replace(" not in src, path.name
        assert ".to_parquet(" not in src, path.name
        assert "search.list" not in src, path.name
        assert "api.telegram.org" not in src, path.name
        assert "perp_positioning" not in src, path.name
        mods = _imports(src)
        assert not any(m in ("sqlite3", "duckdb") or m.startswith(("sqlite3.", "duckdb.")) for m in mods), path.name


def test_p2_collectors_never_print_or_log_env_key_values():
    for path in P2_FETCH:
        src = _read(path)
        assert "print(" not in src, path.name
        assert "logger." not in src, path.name


def test_every_p2_test_file_carries_deny_network():
    for path in P2_TESTS:
        assert path.exists(), path
        assert "deny_network(" in _read(path), path.name
