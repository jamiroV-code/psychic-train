"""Derived 5m and 4h bars (Phase 02 Step B3): only from complete constituents, hand-computed."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from api.data.pair_trading import bar_derive
from api.tests.pair_trading.fixtures.bars.helpers import bars, ts


def _frame(rows):
    f = pd.DataFrame(rows)
    f["ts_open"] = pd.to_datetime(f["ts_open"], utc=True)
    return f


def test_5m_bar_hand_computed():
    f = _frame(bars(datetime(2026, 11, 18, tzinfo=timezone.utc), 5))   # opens 100..104, close = open + 0.5
    d = bar_derive.derive(f, "5m")
    assert len(d) == 1
    r = d.iloc[0]
    assert r["ts_open"] == ts("2026-11-18 00:00")
    assert (r["open"], r["high"], r["low"], r["close"]) == (100.0, 105.0, 99.0, 104.5)
    assert (r["volume_base"], r["volume_quote"], r["trade_count"], r["taker_buy_base"]) == (50.0, 5100.0, 25, 20.0)
    assert (r["source_id"], r["market"], r["quote"]) == ("binance-spot", "BTCUSDT", "USDT")


def test_4h_bar_from_1h_on_the_utc_grid():
    f = _frame(bars(datetime(2026, 11, 18, 2, tzinfo=timezone.utc), 8, "1h"))   # 02:00 .. 09:00
    d = bar_derive.derive(f, "4h")
    assert list(d["ts_open"]) == [ts("2026-11-18 04:00")]                        # 00:00 and 08:00 groups incomplete
    assert d.iloc[0]["open"] == 102.0 and d.iloc[0]["close"] == 105.5


def test_one_missing_constituent_gives_no_derived_bar():
    f = _frame(bars(datetime(2026, 11, 18, tzinfo=timezone.utc), 10, skip={3}))
    assert list(bar_derive.derive(f, "5m")["ts_open"]) == [ts("2026-11-18 00:05")]


def test_null_field_in_any_constituent_gives_null():
    rows = bars(datetime(2026, 11, 18, tzinfo=timezone.utc), 5)
    rows[2]["trade_count"] = None
    rows[4]["volume_quote"] = None
    r = bar_derive.derive(_frame(rows), "5m").iloc[0]
    assert pd.isna(r["trade_count"]) and pd.isna(r["volume_quote"])
    assert r["taker_buy_base"] == 20.0


def test_only_5m_and_4h_are_derived():
    with pytest.raises(ValueError):
        bar_derive.derive(_frame(bars(datetime(2026, 11, 18, tzinfo=timezone.utc), 5)), "15m")
