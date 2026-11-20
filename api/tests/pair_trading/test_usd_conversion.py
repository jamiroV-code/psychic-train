"""Quote to US-dollar conversion (Phase 02 Step C; contracts REF 8.6 frozen rule), hand-computed golden values."""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone

import pytest

from api.data.pair_trading import bar_store, usd_conversion
from api.tests.pair_trading.fixtures.bars.helpers import NOW, REGISTRY, bars, install, ts

DAY = datetime(2026, 11, 18, tzinfo=timezone.utc)
A, B = ts("2026-11-18"), ts("2026-11-19")


@pytest.fixture(autouse=True)
def _registry(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)


def _bar(i, o, c, interval="1m", **kw):
    row = bars(DAY + timedelta(seconds=bar_store.STEP_S[interval] * i), 1, interval, **kw)[0]
    row.update(open=o, close=c, high=max(o, c), low=min(o, c))
    return row


def _w(coin, source, market, rows, interval="1m"):
    bar_store.write_bars(coin, source, market, interval, rows, now=NOW)


def _fx(ref, market, pairs, skip=(), interval="1m"):
    _w(ref, "bitstamp-spot", market, [_bar(i, o, c, interval, source_id="bitstamp-spot", market=market, quote="USD")
                                      for i, (o, c) in enumerate(pairs) if i not in skip], interval)


def test_usd_values_hand_computed_and_missing_fx_bar():
    _w("bitcoin", "binance-spot", "BTCUSDT", [_bar(0, 100, 120, volume_quote=1000.0), _bar(1, 120, 130),
                                              _bar(2, 130, 125)])
    _fx("usdt-usd", "usdtusd", [(1.000, 0.999), (0.999, 0.998), (0.998, 0.997)], skip={1})
    s = bar_store.read_usd_bars("bitcoin", "1m", A, B, now=NOW)
    f = s.frame
    assert f["open_usd"].iloc[0] == pytest.approx(100.00) and f["close_usd"].iloc[0] == pytest.approx(119.88)
    assert f["volume_usd"].iloc[0] == pytest.approx(999.0)
    assert f["open_usd"].isna().iloc[1] and f["close_usd"].isna().iloc[1] and f["volume_usd"].isna().iloc[1]
    assert list(f["usd_state"]) == ["ok", "conversion-unavailable", "ok"]
    assert f["close_usd"].iloc[2] == pytest.approx(125 * 0.997)            # neighbours unaffected
    assert s.conversion_gaps == [(ts("2026-11-18 00:01"), ts("2026-11-18 00:02"))]
    assert s.prov.fx_source_id == "bitstamp-spot" and s.prov.quote == "USDT"
    assert s.prov.fx_observed_at == "2026-11-18T00:03:00Z"


def test_usdc_coin_hand_computed():
    _w("usdc-coin-fixture", "bybit-spot", "UCXUSDC",
       [_bar(0, 50, 45, source_id="bybit-spot", market="UCXUSDC", quote="USDC")])
    _fx("usdc-usd", "usdcusd", [(1.000, 1.001)])
    f = bar_store.read_usd_bars("usdc-coin-fixture", "1m", A, B, now=NOW).frame
    assert f["open_usd"].iloc[0] == pytest.approx(50.000) and f["close_usd"].iloc[0] == pytest.approx(45.045)


def test_usd_quoted_coin_has_factor_one_and_no_fx_source():
    _w("usd-coin-fixture", "binance-spot", "DLXUSD", [_bar(0, 10, 11, market="DLXUSD", quote="USD")])
    s = bar_store.read_usd_bars("usd-coin-fixture", "1m", A, B, now=NOW)
    assert (s.frame["open_usd"].iloc[0], s.frame["close_usd"].iloc[0]) == (10, 11)
    assert s.prov.fx_source_id is None and s.conversion_gaps == []


def test_an_earlier_conversion_bar_is_never_used():
    _w("bitcoin", "binance-spot", "BTCUSDT", [_bar(5, 100, 120)])
    _fx("usdt-usd", "usdtusd", [(1.0, 0.999)] * 5)                           # minutes 0-4 only
    f = bar_store.read_usd_bars("bitcoin", "1m", A, B, now=NOW).frame
    assert f["usd_state"].iloc[0] == "conversion-unavailable" and f["close_usd"].isna().iloc[0]


def test_a_corrected_conversion_bar_changes_the_value_without_rewriting_native_bars():
    _w("bitcoin", "binance-spot", "BTCUSDT", [_bar(0, 100, 120)])
    _fx("usdt-usd", "usdtusd", [(1.0, 0.999)])
    native = bar_store.series_dir("bitcoin", "binance-spot", "BTCUSDT", "1m") / "2026-11-18.parquet"
    before = native.stat().st_mtime_ns
    _fx("usdt-usd", "usdtusd", [(1.0, 0.990)])
    assert bar_store.read_usd_bars("bitcoin", "1m", A, B, now=NOW).frame["close_usd"].iloc[0] == pytest.approx(118.8)
    assert native.stat().st_mtime_ns == before


def test_derived_5m_conversion_uses_the_all_constituents_rule():
    _w("bitcoin", "binance-spot", "BTCUSDT", [_bar(i, 100 + i, 101 + i) for i in range(10)])
    _fx("usdt-usd", "usdtusd", [(1.0, 0.999)] * 10, skip={7})
    f = bar_store.read_usd_bars("bitcoin", "5m", A, B, now=NOW).frame
    assert list(f["usd_state"]) == ["ok", "conversion-unavailable"]
    assert f["close_usd"].iloc[0] == pytest.approx(105 * 0.999)


def test_quote_without_approved_conversion_source_reads_unavailable_naming_the_quote(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, approved=("binance-spot", "bybit-spot"))       # bitstamp-spot not approved
    _w("bitcoin", "binance-spot", "BTCUSDT", [_bar(0, 100, 120)])
    assert len(bar_store.read_bars("bitcoin", "1m", A, B, now=NOW).frame) == 1   # native bars still readable
    s = bar_store.read_usd_bars("bitcoin", "1m", A, B, now=NOW)
    assert list(s.frame["usd_state"]) == ["conversion-unavailable"] and "USDT" in s.reason


def test_unverified_reference_row_gives_conversion_unavailable(tmp_path, monkeypatch):
    reg = copy.deepcopy(REGISTRY)
    reg["references"]["usdt-usd"]["markets"][0]["status"] = "unverified"
    install(tmp_path, monkeypatch, registry=reg)
    _w("bitcoin", "binance-spot", "BTCUSDT", [_bar(0, 100, 120)])
    assert bar_store.read_bars("usdt-usd", "1m", A, B, now=NOW).state == "identity-unverified"
    s = bar_store.read_usd_bars("bitcoin", "1m", A, B, now=NOW)
    assert list(s.frame["usd_state"]) == ["conversion-unavailable"] and "usdt-usd" in s.reason


def test_reference_mapping_is_one_per_quote():
    assert usd_conversion.REFERENCE_FOR_QUOTE == {"USDT": "usdt-usd", "USDC": "usdc-usd"}
