"""Retention (Phase 02 Step B4; D-PT-4 option A): only bars older than the approved period are removed."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from api.data.pair_trading import bar_store
from api.tests.pair_trading.fixtures.bars.helpers import bars, install, ts

NOW = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _registry(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)


def test_retention_table_is_option_a():
    assert bar_store.RETENTION == {"1m": timedelta(days=31), "15m": timedelta(days=90),
                                   "1h": timedelta(days=730), "1d": None}


@pytest.mark.parametrize("interval", ["1m", "15m", "1h"])
def test_prune_keeps_boundary_bar(interval):
    step = timedelta(seconds={"1m": 60, "15m": 900, "1h": 3600}[interval])
    cutoff = NOW - bar_store.RETENTION[interval]
    start = cutoff - 2 * step
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", interval, bars(start, 5, interval), now=NOW)
    removed = bar_store.prune(NOW)
    s = bar_store.read_bars("bitcoin", interval, start - step, NOW, now=NOW)
    assert removed == 2
    assert s.first_bar == cutoff and list(s.frame["ts_open"])[0] == cutoff     # boundary bar kept
    assert s.gaps == []                                                       # no gap for the pruned span


def test_prune_drops_whole_old_files_and_never_touches_1d():
    old = NOW - timedelta(days=40)
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1m", bars(old, 3), now=NOW)
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1d", bars(datetime(2015, 11, 1, tzinfo=timezone.utc), 3, "1d"),
                         now=NOW)
    assert bar_store.prune(NOW) == 3
    d = bar_store.series_dir("bitcoin", "binance-spot", "BTCUSDT", "1m")
    assert list(d.glob("*.parquet")) == []
    assert len(bar_store.read_bars("bitcoin", "1d", ts("2015-01-01"), NOW, now=NOW).frame) == 3
