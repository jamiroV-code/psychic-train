"""Step R R1: the two additive store tables, sub-source rows and the once-a-day payload (A7, A8, A12 store side)."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

import pandas as pd

from api.data import staging_quarantine
from api.data.reliability import audit
from api.data.supervisor_store import EXPECTED_TABLES, SupervisorStore
from api.tests.data.reliability._frames import bars, walk

NOW = datetime(2026, 11, 20, 0, 30, tzinfo=timezone.utc)


def _row(sid, day="2026-11-20", check="contract", verdict="refused", hits=1, first="2026-11-20T00:00:00Z",
         last="2026-11-20T00:00:00Z"):
    return dict(dataset_id="screener_ohlcv", subsource_id=sid, day_utc=day, check_id=check, verdict=verdict,
                hits=hits, first_utc=first, last_utc=last, last_run_id="r")


def test_version_1_file_gains_both_tables_on_open_without_a_version_bump(isolated_cache):
    store = SupervisorStore()
    with sqlite3.connect(store.db_path) as conn:
        conn.execute("DROP TABLE audit_results")
        conn.execute("DROP TABLE dataset_subsources")
    SupervisorStore(store.db_path)
    with sqlite3.connect(store.db_path) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        version = conn.execute("PRAGMA user_version").fetchone()[0]
    assert {"audit_results", "dataset_subsources"} <= tables
    assert version == 1 and len(EXPECTED_TABLES) == 11


def test_audit_counts_add_up_and_widen_their_times(isolated_cache):
    store = SupervisorStore()
    store.add_audit_counts([_row("X/1h", hits=2, first="2026-11-20T01:00:00Z", last="2026-11-20T01:00:00Z")])
    store.add_audit_counts([_row("X/1h", hits=4, first="2026-11-20T00:10:00Z", last="2026-11-20T05:00:00Z")])
    (row,) = store.list_audit_results("screener_ohlcv")
    assert row["hits"] == 6
    assert (row["first_utc"], row["last_utc"]) == ("2026-11-20T00:10:00Z", "2026-11-20T05:00:00Z")


def test_prune_keeps_ninety_days(isolated_cache):
    store = SupervisorStore()
    store.add_audit_counts([_row("X/1h", day="2026-08-01"), _row("X/1h", day="2026-11-19")])
    assert store.prune_audit_results(now_utc=NOW, retention_days=90) == 1
    assert [r["day_utc"] for r in store.list_audit_results()] == ["2026-11-19"]


def test_prune_runs_beside_the_event_prune(isolated_cache):
    store = SupervisorStore()
    store.add_audit_counts([_row("X/1h", day="2025-01-01")])
    out = staging_quarantine.prune_bounded_artifacts(store, now_utc=NOW)
    assert out["audit_rows_removed"] == 1


def test_new_quarantine_reasons_are_known():
    assert {"soft-403", "unit-shift"} <= staging_quarantine.QUARANTINE_REASONS


def _sub(sid, status="current", reason=None, audited=True, last="2026-11-20T00:00:00Z"):
    return dict(subsource_id=sid, status=status, reason=reason, audited=audited, last_bar_utc=last)


def test_targeted_run_leaves_other_rows_and_a_full_run_removes_only_ids_that_left(isolated_cache):
    store = SupervisorStore()
    store.write_subsources("screener_ohlcv", [_sub("A/1h"), _sub("B/1h"), _sub("C/1h")], now_utc=NOW)
    store.write_subsources("screener_ohlcv", [_sub("A/1h", "warning", "fetch-failed", audited=False)], now_utc=NOW)
    rows = {r["subsource_id"]: r for r in store.list_subsources("screener_ohlcv")}
    assert set(rows) == {"A/1h", "B/1h", "C/1h"} and rows["A/1h"]["status"] == "warning"
    # A full run that skipped B because it was fresh keeps its row; C left the list.
    store.write_subsources("screener_ohlcv", [_sub("A/1h")], known_ids=("A/1h", "B/1h"), now_utc=NOW)
    assert [r["subsource_id"] for r in store.list_subsources("screener_ohlcv")] == ["A/1h", "B/1h"]


def test_audit_reason_survives_a_run_from_the_cache_and_clears_on_an_audited_pass(isolated_cache):
    store = SupervisorStore()
    store.write_subsources("screener_ohlcv", [_sub("A/1h", "warning", "audit:contract")], now_utc=NOW)
    store.write_subsources("screener_ohlcv", [_sub("A/1h", audited=False)], now_utc=NOW)
    (row,) = store.list_subsources("screener_ohlcv")
    assert (row["status"], row["reason"]) == ("warning", "audit:contract")
    store.write_subsources("screener_ohlcv", [_sub("A/1h")], now_utc=NOW)
    (row,) = store.list_subsources("screener_ohlcv")
    assert (row["status"], row["reason"]) == ("current", None)


def test_refusals_keep_one_payload_a_day_across_runs(isolated_cache):
    """A7: the first refusal per sub-source, check and day keeps one payload; five repeats keep none."""
    store = SupervisorStore()
    history = bars("2026-11-17T00:00Z", walk(60, seed=1))
    malformed = history.tail(3).drop(columns=["close"])
    ctx = audit.AuditContext(provider="binance", subsource_id="X/1h", now_utc=NOW, history=history, timeframe="1h")
    for _ in range(6):
        with audit.audit_run(store, "screener_ohlcv", NOW):
            assert audit.audit_batch("screener_ohlcv", malformed, ctx).verdict == "quarantine"
    entries = store.list_quarantine_entries("screener_ohlcv")
    assert len(entries) == 1 and entries[0]["reason"] == "malformed-payload"
    hits = {(r["check_id"], r["verdict"]): r["hits"] for r in store.list_audit_results("screener_ohlcv")}
    assert hits[("contract", "quarantine")] == 6
    assert hits[("contract", "payload")] == 1


def test_challenge_page_is_kept_with_its_own_reason(isolated_cache):
    store = SupervisorStore()
    ctx = audit.AuditContext(provider="fred", subsource_id="WALCL", now_utc=NOW, time_column="date",
                             payload_head="<html>Just a moment...</html>", full_history=True)
    with audit.audit_run(store, "fred_liquidity", NOW):
        audit.audit_batch("fred_liquidity", pd.DataFrame(columns=["date", "value"]), ctx)
    (entry,) = store.list_quarantine_entries("fred_liquidity")
    assert entry["reason"] == "soft-403"
