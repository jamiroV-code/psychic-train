"""Phase 1 (RFC-001) tests for SupervisorStore, DatasetRegistry, data_root(), and sibling containment."""
from __future__ import annotations

import math
import os
import sqlite3
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from api.data import cache, direction_store, equities_store, htf_store, watchlist
from api.data.dataset_registry import CycleError, DatasetRegistry, DatasetSpec, REGISTRY
from api.data.perp import paths as perp_paths
from api.data.supervisor_store import EXPECTED_TABLES, SupervisorStore


def test_telegram_env_cleared_by_autouse(monkeypatch):
    assert os.environ.get("TELEGRAM_BOT_TOKEN") is None
    assert os.environ.get("TELEGRAM_CHAT_ID") is None


def test_data_root_precedence_isolated_cache_beats_env(tmp_path, monkeypatch):
    amb = tmp_path / "ambient_data"
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(amb))
    custom_cache = tmp_path / "isolated_area" / "cache"
    monkeypatch.setattr(cache, "CACHE_ROOT", custom_cache)
    assert cache.data_root() == custom_cache.parent
    assert cache.cache_root() == custom_cache


def test_data_root_uses_screener_data_root_when_cache_default(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_ROOT", cache.DEFAULT_CACHE_ROOT)
    monkeypatch.delenv("SCREENER_CACHE_ROOT", raising=False)
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path / "runtime_data"))
    assert cache.data_root() == (tmp_path / "runtime_data").resolve()
    assert cache.cache_root() == (tmp_path / "runtime_data").resolve() / "cache"
    assert watchlist._resolve(None) == (tmp_path / "runtime_data").resolve() / "watchlist.json"
    assert equities_store.equities_path() == (tmp_path / "runtime_data").resolve() / "equities.json"
    assert perp_paths.perp_root() == (tmp_path / "runtime_data").resolve() / "perp"


def test_data_root_rejects_inside_checkout(monkeypatch):
    checkout = Path(__file__).resolve().parents[3]
    monkeypatch.setattr(cache, "CACHE_ROOT", cache.DEFAULT_CACHE_ROOT)
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(checkout / "inside_data"))
    with pytest.raises(ValueError, match="outside repository checkout"):
        cache.data_root()


@pytest.mark.skipif(os.name != "nt", reason="Windows junction test applies only on Windows")
def test_data_root_rejects_windows_junction(tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    junction = tmp_path / "linked"
    res = subprocess.run(
        ["cmd.exe", "/c", "mklink", "/J", os.fspath(junction), os.fspath(outside)],
        capture_output=True, text=True, check=False,
    )
    if res.returncode:
        pytest.skip("Windows directory-junction capability unavailable")
    try:
        monkeypatch.setattr(cache, "CACHE_ROOT", cache.DEFAULT_CACHE_ROOT)
        monkeypatch.setenv("SCREENER_DATA_ROOT", str(junction / "data"))
        with pytest.raises(ValueError, match="link or junction"):
            cache.data_root()
    finally:
        junction.rmdir()


def test_sibling_htf_and_direction_stores_allowed_under_data_root(isolated_cache, tmp_path):
    assert cache.CACHE_ROOT == tmp_path / "cache"
    assert cache.data_root() == tmp_path
    # Sibling directories under <SCREENER_DATA_ROOT>/{htf,direction} must succeed
    htf_root = htf_store.private_root()
    dir_db = direction_store.database_path()
    assert htf_root == tmp_path / "htf"
    assert dir_db == tmp_path / "direction" / "history.sqlite3"
    # Checkout root and CACHE_ROOT itself remain strictly protected
    with pytest.raises(htf_store.StoreError, match="outside"):
        htf_store.private_root(cache.CACHE_ROOT / "nested_htf")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("SCREENER_DIRECTION_DB_PATH", str(cache.CACHE_ROOT / "history.sqlite3"))
        with pytest.raises(direction_store.HistoryError, match="outside"):
            direction_store.database_path()


def test_supervisor_store_initializes_wal_and_eight_tables(isolated_cache, tmp_path):
    store = SupervisorStore()
    assert store.db_path == tmp_path / "state" / "supervisor.sqlite3"
    assert store.db_path.exists()
    with sqlite3.connect(store.db_path) as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        tables = sorted(
            r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        )
    assert mode.lower() == "wal"
    assert version == 1
    assert tables == sorted(EXPECTED_TABLES)
    assert len(tables) == 11


def test_reserve_budget_rolling_24h_and_concurrent_contention(isolated_cache):
    store = SupervisorStore()
    t0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    first = store.reserve_budget("bg-etf", 86400, 1, t0)
    assert bool(first) is True
    assert first.used_units == 1
    assert first.remaining_units == 0

    second = store.reserve_budget("bg-etf", 86400, 1, t0 + timedelta(hours=23))
    assert bool(second) is False
    assert second.unlock_at_utc == first.unlock_at_utc

    third = store.reserve_budget("bg-etf", 86400, 1, t0 + timedelta(hours=24))
    assert bool(third) is True

    # Two-writer WAL contention for max_units=1 must allow strictly 1 winner
    t_race = t0 + timedelta(days=3)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda _: bool(store.reserve_budget("race-key", 86400, 1, t_race)),
            range(2),
        ))
    assert sorted(results) == [False, True]


def test_migrate_legacy_etf_budget_edge_cases(isolated_cache, tmp_path):
    store = SupervisorStore()
    missing = tmp_path / "missing_budget.sqlite3"
    assert store.migrate_legacy_etf_budget(missing) is False

    empty_db = tmp_path / "empty_budget.sqlite3"
    empty_db.write_bytes(b"")
    assert store.migrate_legacy_etf_budget(empty_db) is False

    # Valid legacy budget timestamp
    legacy_db = tmp_path / "budget.sqlite3"
    t_legacy = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)
    with sqlite3.connect(legacy_db) as conn:
        conn.execute("CREATE TABLE attempts(provider TEXT PRIMARY KEY, attempted REAL NOT NULL)")
        conn.execute("INSERT INTO attempts VALUES('bg-etf', ?)", (t_legacy.timestamp(),))
        conn.commit()

    assert store.migrate_legacy_etf_budget(legacy_db) is True
    # Running again is idempotent (does not reset or loosen)
    assert store.migrate_legacy_etf_budget(legacy_db) is False
    # Lock still blocks +23h after legacy timestamp
    assert bool(store.reserve_budget("bg-etf", 86400, 1, t_legacy + timedelta(hours=23))) is False

    # Older legacy file never overrides a newer reservation
    t_newer = t_legacy + timedelta(days=2)
    assert bool(store.reserve_budget("bg-etf", 86400, 1, t_newer)) is True
    assert store.migrate_legacy_etf_budget(legacy_db) is False
    assert bool(store.reserve_budget("bg-etf", 86400, 1, t_newer + timedelta(hours=23))) is False

    # Non-finite timestamp fails cleanly without resetting
    bad_db = tmp_path / "bad_budget.sqlite3"
    with sqlite3.connect(bad_db) as conn:
        conn.execute("CREATE TABLE attempts(provider TEXT PRIMARY KEY, attempted REAL NOT NULL)")
        conn.execute("INSERT INTO attempts VALUES('bg-etf', ?)", (-1.0,))
        conn.commit()
    with pytest.raises(ValueError):
        store.migrate_legacy_etf_budget(bad_db)


def test_job_checkpoint_roundtrip(isolated_cache):
    store = SupervisorStore()
    t0 = datetime(2026, 12, 4, 8, 0, tzinfo=timezone.utc)
    store.save_checkpoint(
        job_id="htf_refresh_run1",
        dataset_id="htf_evidence",
        run_id="run1",
        step_index=2,
        total_steps=4,
        cursor={"provider": "bitview", "end": "2026-12-03"},
        status="in_progress",
        now_utc=t0,
    )
    cp = store.load_checkpoint("htf_refresh_run1")
    assert cp is not None
    assert cp["step_index"] == 2
    assert cp["cursor"]["provider"] == "bitview"
    assert cp["status"] == "in_progress"

    store.complete_checkpoint("htf_refresh_run1", now_utc=t0 + timedelta(minutes=1))
    cp2 = store.load_checkpoint("htf_refresh_run1")
    assert cp2["status"] == "completed"


def test_dataset_registry_validation_and_dag():
    with pytest.raises(ValueError, match="dataset_id"):
        DatasetSpec(
            dataset_id="Bad-ID",
            domain="screener",
            provider="ccxt",
            recovery_mode="backfillable",
            calendar_profile="crypto_24x7",
            freshness_ttl_seconds=60,
            stale_after_seconds=3600,
            proactive_lead_seconds=30,
            priority=1,
        )

    a = DatasetSpec("a_src", "screener", "ccxt", "backfillable", "crypto_24x7", 60, 3600, 30, 1)
    b = DatasetSpec("b_mid", "pairs", "internal", "derived", "crypto_24x7", 60, 3600, 30, 2, upstream_ids=("a_src",))
    c = DatasetSpec("c_top", "direction", "internal", "derived", "daily_utc_window", 60, 3600, 30, 3, upstream_ids=("b_mid",))
    reg = DatasetRegistry([c, b, a])
    order = [s.dataset_id for s in reg.topological_order()]
    assert order == ["a_src", "b_mid", "c_top"]
    assert reg.dependents_of("a_src") == ["b_mid", "c_top"]

    cyc_a = DatasetSpec("cyc_a", "screener", "p", "derived", "crypto_24x7", 60, 3600, 30, 1, upstream_ids=("cyc_b",))
    cyc_b = DatasetSpec("cyc_b", "screener", "p", "derived", "crypto_24x7", 60, 3600, 30, 1, upstream_ids=("cyc_a",))
    with pytest.raises(CycleError):
        DatasetRegistry([cyc_a, cyc_b])

    # Built-in default registry is acyclic and populated
    default_order = REGISTRY.topological_order()
    assert len(default_order) >= 8
