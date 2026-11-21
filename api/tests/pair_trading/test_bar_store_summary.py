"""Per-series coverage summary (Phase 02 preview fix, 2026-11-21): `/collection` reads small metadata, not bar files.

`series_stats` must equal the full-file computation it replaces (first bar, newest bar, gap count) after writes,
prunes, a rebuild from files, partition-boundary gaps, a summary that lost an update, and concurrent writers.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from api.data import cache
from api.data.pair_trading import bar_store
from api.tests.pair_trading.fixtures.bars.helpers import bars, install

NOW = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)
SERIES = ("bitcoin", "binance-spot", "BTCUSDT")


@pytest.fixture(autouse=True)
def _registry(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)


def _scan(interval: str, series=SERIES):
    """The pre-summary computation over every Parquet file of the series (the reference)."""
    files = sorted(bar_store.series_dir(*series, interval).glob("*.parquet"))
    if not files:
        return None
    with cache._connect() as conn:
        lo, hi, n = conn.execute(
            "SELECT min(ts_open)::TIMESTAMP, max(ts_open)::TIMESTAMP, "
            "count(*) FILTER (WHERE epoch(ts_open) - epoch(prev) > ?) FROM "
            "(SELECT ts_open, lag(ts_open) OVER (ORDER BY ts_open) AS prev FROM read_parquet(?))",
            [bar_store.STEP_S[interval], [str(p) for p in files]]).fetchone()
    if lo is None:
        return None
    return pd.Timestamp(lo, tz="UTC"), pd.Timestamp(hi, tz="UTC"), int(n)


def _no_reads(monkeypatch):
    def fail(*a, **k):
        raise AssertionError("series_stats read a bar file")
    monkeypatch.setattr(bar_store, "_scan_parts", fail)


def _write(start, n, interval="1m", **kw):
    bar_store.write_bars(*SERIES, interval, bars(start, n, interval, **kw), now=NOW)


def test_a_write_updates_the_summary_and_stats_need_no_bar_file(monkeypatch):
    day = datetime(2026, 11, 17, 23, 50, tzinfo=timezone.utc)
    _write(day, 30, skip={3, 4, 20})                          # two days, gaps inside both
    _write(datetime(2026, 11, 18, 3, 0, tzinfo=timezone.utc), 5)
    expected = _scan("1m")
    assert (bar_store.series_dir(*SERIES, "1m") / bar_store.SUMMARY).exists()
    _no_reads(monkeypatch)
    assert bar_store.series_stats(*SERIES, "1m") == expected
    assert expected[2] == 3


def test_a_prune_updates_the_summary(monkeypatch):
    cutoff = NOW - bar_store.RETENTION["1m"]
    _write(cutoff - timedelta(days=1, minutes=5), 10)         # a whole old day: deleted
    _write(cutoff - timedelta(minutes=3), 8, skip={5})        # straddles the cutoff: rewritten
    _write(NOW - timedelta(days=2), 4)
    bar_store.prune(NOW)
    expected = _scan("1m")
    _no_reads(monkeypatch)
    assert bar_store.series_stats(*SERIES, "1m") == expected and expected[0] == pd.Timestamp(cutoff)


def test_a_pruned_empty_series_leaves_no_folder():
    _write(NOW - timedelta(days=40), 3)
    bar_store.prune(NOW)
    assert not bar_store.series_dir(*SERIES, "1m").exists()
    assert bar_store.series_stats(*SERIES, "1m") is None


def test_stats_rebuild_from_files_when_the_summary_is_missing_and_persist_it():
    _write(datetime(2026, 11, 17, 23, 58, tzinfo=timezone.utc), 6, skip={2})
    _write(datetime(2026, 1, 1, tzinfo=timezone.utc), 5, "1h", skip={1})
    for iv in ("1m", "1h"):
        (bar_store.series_dir(*SERIES, iv) / bar_store.SUMMARY).unlink()
    assert bar_store.rebuild_summaries() == 2
    for iv in ("1m", "1h"):
        assert (bar_store.series_dir(*SERIES, iv) / bar_store.SUMMARY).exists()
        assert bar_store.series_stats(*SERIES, iv) == _scan(iv)


def test_a_summary_that_lost_an_update_is_corrected_from_the_changed_file():
    """Two writers on one series: the summary of the second overwrote the first's entry (a lost update)."""
    _write(datetime(2026, 11, 16, 0, 0, tzinfo=timezone.utc), 5)
    path = bar_store.series_dir(*SERIES, "1m") / bar_store.SUMMARY
    before = path.read_text()
    _write(datetime(2026, 11, 17, 0, 0, tzinfo=timezone.utc), 5, skip={2})
    _write(datetime(2026, 11, 16, 0, 10, tzinfo=timezone.utc), 3)   # changes the 16th after `before`
    path.write_text(before)                                   # the 17th missing, the 16th stale
    assert bar_store.series_stats(*SERIES, "1m") == _scan("1m")
    assert set(json.loads(path.read_text())["parts"]) == {"2026-11-16", "2026-11-17"}


@pytest.mark.parametrize(("second", "gaps"), [(0, 0), (60, 1)])
def test_gap_count_at_a_partition_boundary(second, gaps, monkeypatch):
    """23:59 then 00:00 is no gap; 23:59 then 00:01 is one gap, counted across the day files."""
    _write(datetime(2026, 11, 17, 23, 58, tzinfo=timezone.utc), 2)
    _write(datetime(2026, 11, 18, 0, 0, tzinfo=timezone.utc) + timedelta(seconds=second), 2)
    expected = _scan("1m")
    _no_reads(monkeypatch)
    assert bar_store.series_stats(*SERIES, "1m") == expected and expected[2] == gaps


def test_concurrent_writers_on_one_series_keep_stats_true():
    days = [datetime(2026, 11, d, 0, 0, tzinfo=timezone.utc) for d in range(1, 17)]
    errors = []

    def writer(mine):
        try:
            for d in mine:
                _write(d, 3, skip={1})
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(days[i::4],)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert bar_store.series_stats(*SERIES, "1m") == _scan("1m")
    assert bar_store.series_stats(*SERIES, "1m")[2] == 16 + 15      # one inside each day, one between days
