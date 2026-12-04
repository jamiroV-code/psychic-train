"""Per-market batched read (Phase 04 Step C2a, CR-P04-3, Q-P04-3 = A): `read_usd_markets_many` returns, per
`(coin_id, source_id, market)` key, exactly what `read_usd_bars(coin, interval, start, end, source_id=...)` returns
for that market. The oracle for a USDC market is the same single reader on a registry where that market is the
source's only verified market (PVL F1-6), so no expectation is re-derived here."""
from __future__ import annotations

import copy
from dataclasses import fields
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from api.analytics.pair_trading import screen
from api.data import cache
from api.data.pair_trading import bar_store, sources
from api.tests.pair_trading.fixtures.bars.helpers import NOW, REGISTRY, bars, install

DAY = datetime(2026, 11, 18, tzinfo=timezone.utc)
START, END = DAY - timedelta(days=2), NOW
USDT_KEYS = [("bitcoin", "binance-spot", "BTCUSDT"), ("bitcoin", "bybit-spot", "BTCUSDT"),
             ("usdc-coin-fixture", "bybit-spot", "UCXUSDC"), ("usd-coin-fixture", "binance-spot", "DLXUSD"),
             ("quiet-fixture", "binance-spot", "QTXUSDT")]
USDC_KEY = ("bitcoin", "binance-spot", "BTCUSDC")
STATE_KEYS = [("unverified-fixture", "binance-spot", "UNVUSDT"), ("bitcoin", "binance-usdm", "BTCUSDT"),
              ("not-in-the-registry", "binance-spot", "XXXUSDT")]


@pytest.fixture(autouse=True)
def _store(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch)
    w = bar_store.write_bars
    for interval, start, n in (("1m", DAY, 60), ("1h", START, 60)):
        w("bitcoin", "binance-spot", "BTCUSDT", interval, bars(start, n, interval, skip={7, 8}, price=50000.0),
          now=NOW)
        w("bitcoin", "binance-spot", "BTCUSDC", interval,
          bars(start, n, interval, market="BTCUSDC", quote="USDC", price=50010.0, skip={20}), now=NOW)
        w("bitcoin", "bybit-spot", "BTCUSDT", interval,
          bars(start, n, interval, source_id="bybit-spot", price=49990.0, taker_buy_base=None), now=NOW)
        w("usdc-coin-fixture", "bybit-spot", "UCXUSDC", interval,
          bars(start, n, interval, source_id="bybit-spot", market="UCXUSDC", quote="USDC", price=3.0), now=NOW)
        w("usd-coin-fixture", "binance-spot", "DLXUSD", interval,
          bars(start + timedelta(seconds=bar_store.STEP_S[interval] * 5), n - 5, interval, market="DLXUSD",
               quote="USD", price=20.0), now=NOW)
        w("usdt-usd", "bitstamp-spot", "usdtusd", interval,
          bars(start, n, interval, source_id="bitstamp-spot", market="usdtusd", quote="USD", price=1.0,
               skip={12}), now=NOW)
        w("usdc-usd", "bitstamp-spot", "usdcusd", interval,
          bars(start, n, interval, source_id="bitstamp-spot", market="usdcusd", quote="USD", price=1.0), now=NOW)
    yield
    screen.clear_cache()


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _same(a, b, key) -> None:
    assert type(a) is type(b), key
    for f in fields(a):
        x, y = getattr(a, f.name), getattr(b, f.name)
        if f.name == "frame":
            pd.testing.assert_frame_equal(x, y, obj=f"{key}.frame")
        elif x is pd.NaT or y is pd.NaT:
            assert x is y, f"{key}.{f.name}: {x!r} != {y!r}"
        else:
            assert x == y, f"{key}.{f.name}: {x!r} != {y!r}"


CASES = [("1h", START, END), ("4h", START, END), ("1m", DAY, DAY + timedelta(minutes=50)),
         ("5m", DAY + timedelta(minutes=3), DAY + timedelta(hours=1))]


@pytest.mark.parametrize("status", ["none", "stale", "unavailable"])
@pytest.mark.parametrize("interval,start,end", CASES)
def test_markets_many_equals_read_usd_bars_per_key(status, interval, start, end):
    if status != "none":
        sources.record_status("binance-spot", ok=True, at=_iso(NOW - timedelta(minutes=600 if status == "stale" else 5)))
    if status == "unavailable":
        sources.record_status("binance-spot", ok=False, at=_iso(NOW - timedelta(minutes=2)), reason="HTTP 500")
    keys = USDT_KEYS + STATE_KEYS
    many = bar_store.read_usd_markets_many(keys, interval, start, end, now=NOW)
    assert list(many) == keys
    for k in keys:
        _same(many[k], bar_store.read_usd_bars(k[0], interval, start, end, source_id=k[1], now=NOW), k)
    got = {k: many[k].state for k in keys}
    assert got[STATE_KEYS[0]] == "identity-unverified"
    assert got[STATE_KEYS[1]] == "source-not-approved"
    assert got[STATE_KEYS[2]] == "no-market-data-source"
    assert got[("quiet-fixture", "binance-spot", "QTXUSDT")] == "not-collected-yet"
    assert got[USDT_KEYS[0]] == {"none": "ok", "stale": "stale", "unavailable": "source-unavailable"}[status]


@pytest.mark.parametrize("interval,start,end", CASES)
def test_usdc_market_equals_single_reader_where_it_is_the_only_verified_market(tmp_path, monkeypatch, interval,
                                                                              start, end):
    got = bar_store.read_usd_markets_many([USDC_KEY], interval, start, end, now=NOW)[USDC_KEY]
    assert got.market.market == "BTCUSDC" and got.market.quote == "USDC"
    reg = copy.deepcopy(REGISTRY)
    reg["coins"]["bitcoin"]["markets"] = [m for m in reg["coins"]["bitcoin"]["markets"]
                                          if not (m["source_id"] == "binance-spot" and m["market"] == "BTCUSDT")]
    install(tmp_path, monkeypatch, registry=reg)
    _same(got, bar_store.read_usd_bars("bitcoin", interval, start, end, source_id="binance-spot", now=NOW), USDC_KEY)


def test_two_bar_gap_and_missing_conversion_bar_are_kept():
    k = USDT_KEYS[0]
    s = bar_store.read_usd_markets_many([k], "1m", DAY, DAY + timedelta(minutes=50), now=NOW)[k]
    assert s.gaps == [(pd.Timestamp(DAY + timedelta(minutes=7)), pd.Timestamp(DAY + timedelta(minutes=9)))]
    assert s.conversion_gaps == [(pd.Timestamp(DAY + timedelta(minutes=12)), pd.Timestamp(DAY + timedelta(minutes=13)))]
    u = bar_store.read_usd_markets_many([USDC_KEY], "1m", DAY, DAY + timedelta(minutes=50), now=NOW)[USDC_KEY]
    assert u.gaps == [(pd.Timestamp(DAY + timedelta(minutes=20)), pd.Timestamp(DAY + timedelta(minutes=21)))]
    assert u.conversion_gaps == []


def test_same_coin_two_markets_are_two_results():
    a, b = ("bitcoin", "binance-spot", "BTCUSDT"), USDC_KEY
    many = bar_store.read_usd_markets_many([a, b], "1h", START, END, now=NOW)
    assert many[a].market.market == "BTCUSDT" and many[b].market.market == "BTCUSDC"
    assert many[a].frame["close"].iloc[0] != many[b].frame["close"].iloc[0]
    assert many[b].prov.fx_source_id == "bitstamp-spot" and many[b].prov.quote == "USDC"


def test_connections_are_bounded(monkeypatch):
    calls = []
    real = cache._connect

    def counting():
        calls.append(1)
        return real()

    monkeypatch.setattr(cache, "_connect", counting)
    bar_store.read_usd_markets_many(USDT_KEYS + [USDC_KEY] + STATE_KEYS, "1h", START, END, now=NOW)
    assert 1 <= len(calls) <= 3          # coin and conversion files on one batch (an upper bound)


def test_a_failing_batch_falls_back_per_key(monkeypatch):
    real = bar_store._batch_frames

    def flaky(files, *a, **k):
        if len(files) > 2:
            raise OSError("file replaced mid-read")
        return real(files, *a, **k)

    monkeypatch.setattr(bar_store, "_batch_frames", flaky)
    keys = USDT_KEYS + STATE_KEYS
    many = bar_store.read_usd_markets_many(keys, "1h", START, END, now=NOW)
    for k in keys:
        _same(many[k], bar_store.read_usd_bars(k[0], "1h", START, END, source_id=k[1], now=NOW), k)
