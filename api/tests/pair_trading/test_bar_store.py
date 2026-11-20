"""Bar store (Phase 02 Step B; contracts REF 8.1-8.3): round trip across Parquet and DuckDB, grid, gaps, layout."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from api.data.pair_trading import bar_store
from api.tests.pair_trading.fixtures.bars.helpers import NOW, bars, install, ts

DAY = datetime(2026, 11, 18, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _registry(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)


def _write(rows, interval="1m", coin="bitcoin", source="binance-spot", market="BTCUSDT", now=NOW):
    return bar_store.write_bars(coin, source, market, interval, rows, now=now)


def test_round_trip_and_gap_never_filled():
    assert _write(bars(DAY, 10, skip={4, 5})) == 8
    s = bar_store.read_bars("bitcoin", "1m", ts("2026-11-18"), ts("2026-11-19"), now=NOW)
    assert s.state == "ok" and (s.source_id, s.market.market) == ("binance-spot", "BTCUSDT")
    f = s.frame
    assert list(f.columns) == bar_store.COLUMNS
    assert len(f) == 8 and f["ts_open"].dt.tz is not None and str(f["ts_open"].dt.tz) == "UTC"
    assert f["ts_open"].iloc[0] == ts("2026-11-18 00:00") and f["ts_open"].iloc[-1] == ts("2026-11-18 00:09")
    assert f["open"].iloc[1] == 101.0 and f["trade_count"].iloc[0] == 5
    assert (f["ts_open"].dt.second == 0).all()
    assert s.gaps == [(ts("2026-11-18 00:04"), ts("2026-11-18 00:06"))]   # one gap, exact start and end
    assert s.first_bar == ts("2026-11-18 00:00")
    assert s.prov.source_id == "binance-spot" and s.prov.quote == "USDT"
    assert s.prov.observed_at == "2026-11-18T00:10:00Z"                    # close of the newest bar read


def test_idempotent_rewrite_keeps_one_row_per_bar():
    _write(bars(DAY, 5))
    _write(bars(DAY, 5, price=200.0, fetched_at=NOW + timedelta(minutes=1)), now=NOW + timedelta(minutes=1))
    f = bar_store.read_bars("bitcoin", "1m", ts("2026-11-18"), ts("2026-11-19"), now=NOW).frame
    assert len(f) == 5 and f["open"].iloc[0] == 200.0


def test_off_grid_incomplete_and_wrong_quote_bars_are_rejected():
    with pytest.raises(bar_store.StoreError, match="grid"):
        _write(bars(DAY + timedelta(seconds=30), 1))
    with pytest.raises(bar_store.StoreError, match="not completed"):
        _write(bars(NOW, 1))                                      # opens now, closes in 60 s
    _write(bars(DAY, 1))
    with pytest.raises(bar_store.StoreError, match="quote"):
        _write(bars(DAY + timedelta(minutes=1), 1, quote="USDC"))
    with pytest.raises(bar_store.StoreError, match="interval"):
        _write(bars(DAY, 1, "5m"), interval="5m")                        # 5m and 4h are derived, never stored


def test_layout_one_file_per_utc_day_month_year_and_all():
    for interval, start, n, names in (
            ("1m", datetime(2026, 11, 17, 23, 58, tzinfo=timezone.utc), 4, {"2026-11-17", "2026-11-18"}),
            ("15m", datetime(2026, 10, 31, 23, 30, tzinfo=timezone.utc), 4, {"2026-10", "2026-11"}),
            ("1h", datetime(2025, 12, 31, 22, tzinfo=timezone.utc), 4, {"2025", "2026"}),
            ("1d", datetime(2026, 11, 10, tzinfo=timezone.utc), 3, {"all"})):
        _write(bars(start, n, interval), interval=interval)
        d = bar_store.series_dir("bitcoin", "binance-spot", "BTCUSDT", interval)
        assert {p.stem for p in d.glob("*.parquet")} == names


def test_a_write_touches_only_the_files_its_bars_fall_in():
    _write(bars(datetime(2026, 11, 17, tzinfo=timezone.utc), 2))
    d = bar_store.series_dir("bitcoin", "binance-spot", "BTCUSDT", "1m")
    before = (d / "2026-11-17.parquet").stat().st_mtime_ns
    _write(bars(DAY, 2))
    assert (d / "2026-11-17.parquet").stat().st_mtime_ns == before


def test_a_series_is_never_completed_from_another_source():
    _write(bars(DAY, 10, skip={4, 5}))
    _write(bars(DAY, 10, source_id="bybit-spot"), source="bybit-spot")      # bybit has the missing minutes
    s = bar_store.read_bars("bitcoin", "1m", ts("2026-11-18"), ts("2026-11-19"), now=NOW)
    assert s.source_id == "binance-spot" and len(s.frame) == 8 and len(s.gaps) == 1
    assert set(s.frame["source_id"]) == {"binance-spot"}
    other = bar_store.read_bars("bitcoin", "1m", ts("2026-11-18"), ts("2026-11-19"), source_id="bybit-spot", now=NOW)
    assert len(other.frame) == 10 and other.gaps == []


def test_primary_series_follows_the_source_order_and_usdt_first():
    assert bar_store.primary_series("bitcoin", "1h") == ("binance-spot", "BTCUSDT")
    assert bar_store.primary_series("usdc-coin-fixture", "1h") == ("bybit-spot", "UCXUSDC")
    assert bar_store.primary_series("unverified-fixture", "1h") is None


def test_reference_id_reads_like_any_series_and_is_not_counted_in_coverage():
    _write(bars(DAY, 3, source_id="bitstamp-spot", market="usdtusd", quote="USD", price=1.0),
           coin="usdt-usd", source="bitstamp-spot", market="usdtusd")
    _write(bars(DAY, 3))
    s = bar_store.read_bars("usdt-usd", "1m", ts("2026-11-18"), ts("2026-11-19"), now=NOW)
    assert s.state == "ok" and len(s.frame) == 3 and s.source_id == "bitstamp-spot"
    cov = bar_store.coverage("1m")
    assert cov["binance-spot"].coins == 1 and "bitstamp-spot" not in cov


def test_coverage_counts_coins_bars_and_gaps():
    _write(bars(DAY, 10, skip={4, 5}))
    c = bar_store.coverage("1m")["binance-spot"]
    assert (c.coins, c.first_bar, c.last_bar, c.gap_count) == (
        1, ts("2026-11-18 00:00"), ts("2026-11-18 00:09"), 1)
    assert bar_store.coverage("1m")["bybit-spot"].coins == 0


def test_derived_5m_read_uses_only_complete_groups():
    _write(bars(DAY, 10, skip={7}))
    s = bar_store.read_bars("bitcoin", "5m", ts("2026-11-18"), ts("2026-11-19"), now=NOW)
    assert list(s.frame["ts_open"]) == [ts("2026-11-18 00:00")]
    assert s.gaps == [(ts("2026-11-18 00:05"), ts("2026-11-18 00:10"))]


def test_read_window_is_half_open_and_utc():
    _write(bars(DAY, 10))
    f = bar_store.read_bars("bitcoin", "1m", ts("2026-11-18 00:02"), ts("2026-11-18 00:05"), now=NOW).frame
    assert list(f["ts_open"]) == [ts("2026-11-18 00:02"), ts("2026-11-18 00:03"), ts("2026-11-18 00:04")]
    assert isinstance(f["ts_open"].iloc[0], pd.Timestamp)
