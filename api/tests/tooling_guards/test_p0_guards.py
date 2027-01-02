"""WP9 Step 85: P0 architectural, storage, privacy, and network-isolation guards (AC-17, AC-18)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from api.tests.network_guard import deny_network
from api.tests.tooling_guards import (
    test_freshness_coverage_guards as fc_guards,
    test_pc_collector_guards as pc_guards,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
API_DIR = REPO_ROOT / "api"

P0_PURE_MODULES = (
    "source_catalog.py",
    "scoring_settings.py",
    "coin_matcher.py",
    "spacing.py",
)

P0_NEW_MODULES = (
    "api/data/attention/source_catalog.py",
    "api/data/attention/scoring_settings.py",
    "api/data/attention/coin_matcher.py",
    "api/data/attention/coin_aliases.py",
    "api/data/attention/ledger_pacer.py",
    "api/data/attention/spacing.py",
    "api/data/attention/close_archive.py",
    "api/data/attention/close_fetch.py",
)

P0_TEST_FILES = (
    "api/tests/analytics/attention/test_v3_hash_pin.py",
    "api/tests/data/attention/test_source_catalog.py",
    "api/tests/data/attention/test_store_specs.py",
    "api/tests/data/attention/test_web_evidence_points.py",
    "api/tests/data/attention/test_evidence_required.py",
    "api/tests/analytics/attention/test_sources_states.py",
    "api/tests/analytics/attention/test_scoring_settings.py",
    "api/tests/analytics/attention/test_history_gate.py",
    "api/tests/analytics/attention/test_breadth_floor.py",
    "api/tests/analytics/attention/test_not_applicable.py",
    "api/tests/routers/test_discovery_v3_payload_keys.py",
    "api/tests/analytics/attention/test_v3_differential_oracle.py",
    "api/tests/analytics/attention/test_smoothed_change.py",
    "api/tests/analytics/attention/test_v3_parity_replay.py",
    "api/tests/data/attention/test_coin_matcher.py",
    "api/tests/data/attention/test_coin_aliases.py",
    "api/tests/data/attention/test_coin_matcher_bench.py",
    "api/tests/pair_trading/test_budget_utc_day.py",
    "api/tests/pair_trading/test_budget_callers_remote.py",
    "api/tests/pair_trading/test_budget_isolation.py",
    "api/tests/data/attention/test_ledger_pacer.py",
    "api/tests/data/attention/test_quota_simulation.py",
    "api/tests/data/attention/test_spacing.py",
    "api/tests/analytics/attention/test_signal_snapshots_profile.py",
    "api/tests/data/attention/test_close_archive.py",
    "api/tests/data/attention/test_close_fetch.py",
    "api/tests/scripts/test_refresh_attention_close_archive.py",
    "api/tests/analytics/attention/test_v3_parity_suite.py",
    "api/tests/tooling_guards/test_p0_guards.py",
)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_new_p0_modules_are_on_the_pure_list_when_pure():
    pure_names = {p.name for p in pc_guards.PURE_MODULES}
    for mod in P0_PURE_MODULES:
        assert mod in pure_names, f"{mod} missing from PURE_MODULES"


def test_no_os_replace_or_to_parquet_in_p0_modules():
    bad_os = "os." + "replace("
    bad_pq = ".to_" + "parquet("
    for rel in P0_NEW_MODULES:
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert bad_os not in text, rel
        assert not re.search(r"(?<!_atomic)" + re.escape(bad_pq), text), rel


def test_p0_modules_use_cache_root_function_only():
    bad_cr = "cache." + "CACHE_ROOT"
    bad_par = "Path(__file__).resolve()." + "parents["
    for rel in P0_NEW_MODULES:
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert bad_cr not in text, rel
        assert bad_par not in text, rel


def test_no_sqlite_or_duckdb_connect_in_p0_modules():
    bad_sq = "sqlite3." + "connect("
    bad_dk = "duckdb." + "connect("
    for rel in P0_NEW_MODULES:
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert bad_sq not in text, rel
        assert bad_dk not in text, rel


def test_no_first_seen_name_in_p0_modules():
    bad_fs = "first_" + "seen"
    for rel in P0_NEW_MODULES:
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert bad_fs not in text, rel


def test_no_author_or_username_key_in_p0_modules():
    bad_re = re.compile(r'["\'](?:author|username|voice_name)["\']\s*:')
    for rel in P0_NEW_MODULES:
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert not bad_re.search(text), rel


def _missing_deny_network(paths: list[Path]) -> list[str]:
    return [str(p) for p in paths if "deny_network(" not in p.read_text(encoding="utf-8")]


def test_every_p0_test_file_calls_deny_network(tmp_path):
    assert _missing_deny_network([REPO_ROOT / rel for rel in P0_TEST_FILES]) == []
    planted = tmp_path / "test_bad_network.py"
    planted.write_text("def test_x():\n    pass\n", encoding="utf-8")
    assert _missing_deny_network([planted]) == [str(planted)]


def test_no_p0_test_opens_a_socket_or_imports_a_provider_client_unmocked():
    bad_sock = "socket." + "socket("
    for rel in P0_TEST_FILES:
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        if "httpx.Client(" in text and rel != "api/tests/tooling_guards/test_p0_guards.py":
            assert "MockTransport" in text, rel
        assert bad_sock not in text, rel


def test_frozen_allowlists_did_not_grow():
    assert len(fc_guards.LEGACY_CACHE_ROOT_ALLOWLIST) == 50  # -1 signal_snapshots.py (29-12-26)
    assert len(fc_guards.LEGACY_PARENTS_ALLOWLIST) == 22
    assert len(fc_guards.SQLITE_CONNECT_ALLOWLIST) == 10  # +1 Step 12A portfolio/store.py, +2 Step 1 (D-39), +1 Step 9 execution/ledger.py (D-42)
    assert len(fc_guards.DUCKDB_CONNECT_ALLOWLIST) == 3  # +1 Step 1 catalog_store.py


def test_launcher_source_sets_pin_includes_close_archive():
    from api.tests.deploy import test_attention_refresh_deploy_shape as deploy_shape

    assert "close_archive" in deploy_shape.SOURCE_SETS


def _scan_close_imports(paths: list[Path]) -> list[str]:
    banned = {"close_fetch", "close_archive"}
    hits: list[str] = []
    for p in paths:
        text = p.read_text(encoding="utf-8")
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(b in alias.name for b in banned):
                        hits.append(f"{p}:{alias.name}")
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                names = [a.name for a in node.names]
                if any(b in mod for b in banned) or any(b in n for n in names for b in banned):
                    hits.append(f"{p}:{mod}")
        if any(b in text for b in banned):
            if str(p) not in [h.split(":")[0] for h in hits]:
                hits.append(f"{p}:text")
    return hits


def test_routers_and_main_never_import_close_fetch_or_close_archive(tmp_path):
    targets = sorted((API_DIR / "routers").glob("*.py")) + [API_DIR / "main.py"]
    assert _scan_close_imports(targets) == []
    planted = tmp_path / "bad_router.py"
    planted.write_text("from api.data.attention import close_fetch\n", encoding="utf-8")
    assert _scan_close_imports([planted]) != []
