"""The bar store opens and closes its own DuckDB connections (go-live prep 06-12-26).

`claude/freshness-unified` turns `cache._connect()` into one cached connection per thread, and a DuckDB connection's
context exit closes it. If the bar store closed that shared connection, every later read on the thread (its own and
the screener's) would fail with "Connection already closed". So `bar_store` never calls `cache._connect()`: its own
`_connect()` opens an in-memory connection pinned to UTC, and each caller closes only that one.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import duckdb
import pytest

from api.data import cache
from api.data.pair_trading import bar_store
from api.tests.pair_trading.fixtures.bars.helpers import bars, install

NOW = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)
DAY = datetime(2026, 11, 18, tzinfo=timezone.utc)
SERIES = ("bitcoin", "binance-spot", "BTCUSDT")


@pytest.fixture(autouse=True)
def _registry(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)


def _seed() -> None:
    bar_store.write_bars(*SERIES, "1m", bars(DAY, 30, "1m", skip={5}), now=NOW)
    bar_store.write_bars(*SERIES, "1h", bars(DAY, 5, "1h"), now=NOW)


def _cached_cache_connection(monkeypatch) -> tuple[duckdb.DuckDBPyConnection, list[int]]:
    """`cache._connect` as on freshness-unified: the same connection on every call of the thread; calls recorded."""
    shared = duckdb.connect()
    shared.execute("SET TimeZone='UTC'")
    calls: list[int] = []

    def cached():
        calls.append(1)
        return shared

    monkeypatch.setattr(cache, "_connect", cached)
    return shared, calls


def _closed(conn: duckdb.DuckDBPyConnection) -> bool:
    try:
        conn.execute("SELECT 1")
    except duckdb.ConnectionException:
        return True
    return False


def test_two_reads_on_one_thread_work_and_the_cache_connection_is_never_used(monkeypatch):
    _seed()
    shared, calls = _cached_cache_connection(monkeypatch)
    end = DAY + timedelta(minutes=40)
    first = bar_store.read_bars("bitcoin", "1m", DAY, end, now=NOW)
    second = bar_store.read_bars("bitcoin", "1m", DAY, end, now=NOW)       # same thread, after the first closed
    many = bar_store.read_usd_bars_many(["bitcoin"], "1h", DAY, DAY + timedelta(hours=6), now=NOW)
    assert len(first.frame) == 29 and first.frame.equals(second.frame)
    assert len(many["bitcoin"].frame) == 5
    (bar_store.series_dir(*SERIES, "1m") / bar_store.SUMMARY).unlink()
    assert bar_store.rebuild_summaries() == 1
    assert bar_store.series_stats(*SERIES, "1m")[2] == 1
    bar_store.prune(NOW)
    assert calls == []
    assert shared.execute("SELECT 1").fetchone() == (1,)


def test_each_own_connection_is_utc_and_closed_after_use(monkeypatch):
    _seed()
    opened: list[duckdb.DuckDBPyConnection] = []
    real = duckdb.connect

    def recording(*args, **kwargs):
        conn = real(*args, **kwargs)
        opened.append(conn)
        return conn

    monkeypatch.setattr(duckdb, "connect", recording)
    with bar_store._connect() as conn:
        assert conn.execute("SELECT current_setting('TimeZone')").fetchone() == ("UTC",)
    bar_store.read_bars("bitcoin", "1m", DAY, DAY + timedelta(minutes=40), now=NOW)
    bar_store.read_usd_bars_many(["bitcoin"], "1h", DAY, DAY + timedelta(hours=6), now=NOW)
    assert len(opened) >= 3 and all(_closed(c) for c in opened)
