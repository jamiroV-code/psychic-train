"""`GET /coverage` (PT-UI-2c1; D-P2c-2 to D-P2c-6; UI-18, P2c1-2 to P2c1-6).

Bars through the real writer on the seeded list; `stored`, `first_bar`, `last_bar` and `gap_count` equal the series
summaries (`bar_store.series_stats`) and `expected` equals the retention rule written out by hand for each interval.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from api.analytics.pair_trading import coverage
from api.data.pair_trading import bar_store
from api.data.pair_trading import universe as universe_data
from api.tests.pair_trading.fixtures.bars.helpers import bars

NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)          # the seeded stack's clock
SHIB = ("shiba-inu", "binance-usdm", "1000SHIBUSDT")


def _w(interval, start, n, **kw):
    cid, sid, market = SHIB
    bar_store.write_bars(cid, sid, market, interval, bars(start, n, interval, source_id=sid, market=market, **kw),
                         now=NOW)


@pytest.fixture
def store(seeded):
    _w("1m", NOW - timedelta(days=40), 3)                           # older than the 31-day retention
    _w("1m", NOW - timedelta(hours=1), 10, skip={4, 5})
    _w("15m", NOW - timedelta(hours=2), 4)                         # younger than its retention
    _w("1d", datetime(2026, 11, 10, tzinfo=timezone.utc), 3)


def _coins(now=NOW):
    return {c.symbol: c for c in coverage.bar_coverage(now)}


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_intervals_equal_the_series_summaries(store):
    shib = _coins()["SHIB"]
    assert (shib.state, shib.source_id, shib.market) == ("ok", "binance-usdm", "1000SHIBUSDT")
    assert [iv.interval for iv in shib.intervals] == ["1m", "15m", "1h", "1d"]
    for iv in shib.intervals:
        assert iv.source_id == "binance-usdm"
        st = bar_store.series_stats(*SHIB, iv.interval)
        if st is None:
            assert iv.state == "not-collected-yet" and iv.interval == "1h"
            assert (iv.stored, iv.expected, iv.first_bar, iv.last_bar, iv.gap_count) == (None,) * 5
            continue
        assert (iv.first_bar, iv.last_bar, iv.gap_count) == (_iso(st[0]), _iso(st[1]), st[2])
    one = shib.intervals[0]
    assert one.stored == 3 + 8 and one.gap_count == 2               # a hole between the chunks, one inside


def test_intervals_expected_by_the_retention_rule(store):
    ivs = {iv.interval: iv for iv in _coins()["SHIB"].intervals}
    last_1m = NOW - timedelta(hours=1) + timedelta(minutes=9)
    assert ivs["1m"].retention_days == 31
    assert ivs["1m"].expected == int((last_1m - (NOW - timedelta(days=31))).total_seconds() // 60) + 1  # 44,590
    assert ivs["1m"].expected == 44_590
    assert (ivs["15m"].stored, ivs["15m"].expected, ivs["15m"].retention_days) == (4, 4, 90)
    assert (ivs["1h"].retention_days, ivs["1d"].retention_days) == (730, None)
    assert (ivs["1d"].stored, ivs["1d"].expected) == (3, 3)           # 1d: from the first bar, no limit


def test_intervals_expected_off_grid_cutoff():
    first = datetime(2026, 1, 1, tzinfo=timezone.utc)
    now = datetime(2026, 11, 16, 23, 7, 30, tzinfo=timezone.utc)   # now - 31 d lands mid-minute
    last = pd.Timestamp("2026-11-16T23:05:00Z")
    lo = pd.Timestamp("2026-10-16T23:08:00Z")                       # the first whole minute at or after the cutoff
    assert coverage.expected_bars(pd.Timestamp(first), last, now, "1m") == (last - lo) // pd.Timedelta("1min") + 1


def test_intervals_coins_without_bars_name_their_state(store, tmp_path, monkeypatch):
    coins = _coins()
    order = [c.symbol for c in universe_data.load(NOW.date()).coins]
    assert list(coins) == order                                     # universe order
    assert coins["SKY"].state == "not-collected-yet" and coins["SKY"].source_id == "binance-spot"
    assert all(iv.state == "not-collected-yet" and iv.stored is None for iv in coins["SKY"].intervals)
    assert (coins["PEPE"].state, coins["PEPE"].intervals, coins["PEPE"].source_id) == ("no-market-data-source", [], None)
    ident = json.loads((tmp_path / "identity-seeded.json").read_text())
    ident["coins"]["sky"]["markets"][0]["status"] = "unverified"
    p = tmp_path / "identity-unverified.json"
    p.write_text(json.dumps(ident))
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(p))
    assert _coins()["SKY"].state == "identity-unverified"
