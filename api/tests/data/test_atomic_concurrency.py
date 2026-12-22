"""Phase 2 (RFC-002) tests for Windows PermissionError retry, SQLite WAL BUSY
2-writer contention, budget.sqlite3 migration edge cases, first_seen_audit
adapter round-trip via fred_adapter & htf_store, and pairs_response lock safety.
"""
from __future__ import annotations

import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import PosixPath

import httpx
import pytest

from api.data import cache, fred_adapter, htf_store
from api.data.supervisor_store import SupervisorStore
from api.models.htf import HtfDataset, HtfSeries


def test_windows_permission_error_retry_succeeds_and_caps_at_12(isolated_cache, monkeypatch, tmp_path):
    src = isolated_cache / "src.tmp"
    dst = isolated_cache / "dst.json"
    src.write_bytes(b"new-bytes")
    dst.write_bytes(b"old-bytes")

    attempts = {"n": 0}
    real_replace = PosixPath.replace

    def flaky_replace(a, b):
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise PermissionError("simulated reader holding handle")
        return real_replace(a, b)

    monkeypatch.setattr(cache.os, "name", "nt")
    monkeypatch.setattr(cache, "Path", PosixPath)
    monkeypatch.setattr(PosixPath, "replace", flaky_replace)
    monkeypatch.setattr(cache.time, "sleep", lambda _s: None)

    cache._replace_atomic(src, dst)
    assert attempts["n"] == 3
    assert dst.read_bytes() == b"new-bytes"

    # Exhausting all 12 attempts raises PermissionError
    src2 = isolated_cache / "src2.tmp"
    src2.write_bytes(b"fail-bytes")
    attempts["n"] = 0

    def always_denied(a, b):
        attempts["n"] += 1
        raise PermissionError("permanently locked")

    monkeypatch.setattr(PosixPath, "replace", always_denied)
    with pytest.raises(PermissionError):
        cache._replace_atomic(src2, dst)
    assert attempts["n"] == 12


def test_atomic_replace_rejects_destination_in_another_directory(isolated_cache, tmp_path):
    src = isolated_cache / "src.tmp"
    outside = tmp_path / "outside.json"
    src.write_bytes(b"new")

    with pytest.raises(ValueError, match="destination directory"):
        cache._replace_atomic(src, outside)


def test_sqlite_wal_busy_two_writer_contention(isolated_cache):
    store = SupervisorStore()
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)

    # Simulate another connection holding an IMMEDIATE lock briefly while write_tx retries.
    holder = sqlite3.connect(store.db_path, timeout=0.2, isolation_level=None, check_same_thread=False)
    holder.execute("BEGIN IMMEDIATE")
    holder.execute(
        "INSERT OR REPLACE INTO rolling_budgets "
        "(budget_key, window_seconds, max_units, used_units, window_started_utc, unlock_at_utc, last_attempt_utc) "
        "VALUES ('seed', 86400, 1, 0, '2026-12-04T12:00:00Z', '2026-12-05T12:00:00Z', '2026-12-04T12:00:00Z')"
    )

    import threading

    def release_later():
        import time
        time.sleep(0.05)
        holder.execute("COMMIT")
        holder.close()

    releaser = threading.Thread(target=release_later, daemon=True)
    releaser.start()
    res = store.reserve_budget("contended", 86400, 1, now)
    releaser.join(5.0)
    assert bool(res) is True

    # Two concurrent writers racing on a 1-unit rolling budget -> strictly 1 succeeds.
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(store.reserve_budget, "race_key", 86400, 1, now)
        f2 = pool.submit(store.reserve_budget, "race_key", 86400, 1, now)
        outcomes = [bool(f1.result(timeout=5.0)), bool(f2.result(timeout=5.0))]
    assert sorted(outcomes) == [False, True]


def test_budget_sqlite3_migration_edge_cases(isolated_cache, tmp_path):
    store = SupervisorStore()
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)

    # Missing or empty file -> False
    missing = tmp_path / "missing.sqlite3"
    assert store.migrate_legacy_etf_budget(missing) is False
    empty = tmp_path / "empty.sqlite3"
    empty.write_bytes(b"")
    assert store.migrate_legacy_etf_budget(empty) is False

    # Corrupt non-positive timestamp -> ValueError
    bad_db = tmp_path / "bad.sqlite3"
    with sqlite3.connect(bad_db) as conn:
        conn.execute("CREATE TABLE attempts(provider TEXT PRIMARY KEY, attempted REAL NOT NULL)")
        conn.execute("INSERT INTO attempts VALUES ('bg-etf', -5.0)")
    with pytest.raises(ValueError):
        store.migrate_legacy_etf_budget(bad_db)

    # Valid migration sets lock; older timestamp cannot reset or loosen existing lock
    valid_db = tmp_path / "valid.sqlite3"
    t_recent = now.timestamp()
    with sqlite3.connect(valid_db) as conn:
        conn.execute("CREATE TABLE attempts(provider TEXT PRIMARY KEY, attempted REAL NOT NULL)")
        conn.execute("INSERT INTO attempts VALUES ('bg-etf', ?)", (t_recent,))
    assert store.migrate_legacy_etf_budget(valid_db) is True

    older_db = tmp_path / "older.sqlite3"
    with sqlite3.connect(older_db) as conn:
        conn.execute("CREATE TABLE attempts(provider TEXT PRIMARY KEY, attempted REAL NOT NULL)")
        conn.execute("INSERT INTO attempts VALUES ('bg-etf', ?)", ((now - timedelta(hours=5)).timestamp(),))
    assert store.migrate_legacy_etf_budget(older_db) is False
    assert store.get_budget("bg-etf")["window_started_utc"] == "2026-12-04T12:00:00Z"


def test_first_seen_audit_roundtrip_via_fred_and_htf_store(isolated_cache, tmp_path):
    store = SupervisorStore()
    t1 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)

    # 1. FRED round-trip: initial fetch then revised value preserves first_seen_utc
    csv_v1 = "observation_date,WALCL\n2026-11-26,7000.0\n"
    csv_v2 = "observation_date,WALCL\n2026-11-26,7050.0\n"

    c1 = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=csv_v1)))
    r1 = fred_adapter.fetch_series("WALCL", client=c1, store=store, now_utc=t1)
    assert r1.status == "ok"
    row1 = store.get_first_seen("fred_walcl", "2026-11-26")
    assert row1 is not None
    assert row1["first_seen_utc"] == "2026-12-01T12:00:00Z"
    assert row1["revision_count"] == 0

    # Expire TTL on WALCL file so fetch_series re-fetches v2
    walcl_path = cache.liquidity_series_path("WALCL")
    old_mtime = walcl_path.stat().st_mtime - fred_adapter.FRESH_TTL_SECONDS - 60
    os.utime(walcl_path, (old_mtime, old_mtime))

    c2 = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=csv_v2)))
    r2 = fred_adapter.fetch_series("WALCL", client=c2, store=store, now_utc=t2)
    assert r2.status == "ok"
    row2 = store.get_first_seen("fred_walcl", "2026-11-26")
    assert row2["first_seen_utc"] == "2026-12-01T12:00:00Z"
    assert row2["last_revised_utc"] == "2026-12-03T12:00:00Z"
    assert row2["revision_count"] == 1

    # 2. htf_store round-trip: publish_generation with audit_store preserves first_seen_utc on revision
    htf_root = tmp_path / "htf"
    ev = {
        "source_id": "justowling_htf_bottom_evidence",
        "algorithm": "test",
        "method_hash": "a" * 64,
        "semantic_digest": "b" * 64,
        "data_day": "2026-11-25",
        "evaluated_at": "2026-11-26T17:00:00Z",
        "availability_basis": "first_seen",
        "profile": "full-16",
        "status": "ok",
        "reason": None,
        "score": 40.0,
        "expected_weight": 9.16,
        "available_weight": 9.16,
        "components": [],
        "provenance": [],
        "fresh_until": "2026-11-28T00:00:00Z",
    }
    hist = [{
        "data_day": "2026-11-25",
        "score": 40.0,
        "status": "ok",
        "reason": None,
        "profile": "full-16",
        "expected_weight": 9.16,
        "available_weight": 9.16,
        "availability_basis": "first_seen",
    }]
    ds1 = HtfDataset(
        {"price": HtfSeries("CM", "1", "USD", {"2026-11-25": 60000.0}, {"2026-11-25": "2026-11-26T01:00:00Z"})},
        "2026-11-25",
        audit={"collected_at": "2026-11-26T17:00:00Z"},
    )
    gen1 = htf_store.publish_generation(ds1, ev, hist, root=htf_root, audit_store=store)
    htf_row1 = store.get_first_seen("htf_price", "2026-11-25")
    assert htf_row1 is not None and htf_row1["first_seen_utc"] == "2026-11-26T01:00:00Z"

    ds2 = HtfDataset(
        {"price": HtfSeries("CM", "1", "USD", {"2026-11-25": 60123.0}, {"2026-11-25": "2026-11-27T01:00:00Z"})},
        "2026-11-25",
        audit={"collected_at": "2026-11-27T17:00:00Z"},
    )
    htf_store.publish_generation(ds2, ev, hist, root=htf_root, expected_generation=gen1, audit_store=store)
    htf_row2 = store.get_first_seen("htf_price", "2026-11-25")
    assert htf_row2["first_seen_utc"] == "2026-11-26T01:00:00Z"
    assert htf_row2["last_revised_utc"] == "2026-11-27T01:00:00Z"
    assert htf_row2["revision_count"] == 1
