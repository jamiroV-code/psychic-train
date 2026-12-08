"""Phase 08 Step A4: one golden fixture goes through `bar_store.write_bars` (Parquet) and `read_usd_bars` (DuckDB)
before the conditions analytics run on it."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from api.analytics.pair_trading import conditions as cd
from api.data.pair_trading import bar_store
from api.tests.pair_trading.fixtures.bars.helpers import install

NOW = datetime(2026, 12, 1, 5, 30, tzinfo=timezone.utc)
T0 = pd.Timestamp("2026-12-01T00:00", tz="UTC")
END = pd.Timestamp("2026-12-01T05:00", tz="UTC")           # bars opening 00:00 .. 04:00 are completed at 05:30


def _rows(sid, market, quote, closes):
    return [{"ts_open": (T0 + pd.Timedelta(hours=i)).to_pydatetime(), "open": c, "high": c, "low": c, "close": c,
             "volume_base": 1.0, "volume_quote": c, "trade_count": 1, "taker_buy_base": 0.5, "source_id": sid,
             "market": market, "quote": quote, "fetched_at": NOW} for i, c in enumerate(closes)]


@pytest.fixture(autouse=True)
def _store(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1h", _rows("binance-spot", "BTCUSDT", "USDT",
                                                                           [100.0] * 5), now=NOW)
    bar_store.write_bars("usdt-usd", "bitstamp-spot", "usdtusd", "1h", _rows(
        "bitstamp-spot", "usdtusd", "USD", [1.000, 0.999, 1.001, 1.000, 1.002]), now=NOW)


def test_written_bars_read_back_give_the_golden_average():
    files = list(bar_store._root().glob("bitcoin/binance-spot/BTCUSDT/1h/*.parquet"))
    assert len(files) == 1
    s = bar_store.read_usd_bars(cd.BTC_SERIES, "1h", T0, END, now=NOW)
    r = cd.series_average(s, END, 5)
    # close_usd 100.0, 99.9, 100.1, 100.0, 100.2 -> average 100.04, close 100.20, +0.160%
    assert r.state == "ok" and r.average == pytest.approx(100.04) and r.close == pytest.approx(100.20)
    assert round(r.distance_pct, 3) == 0.160
    assert r.window_start == T0 and r.window_end == END
