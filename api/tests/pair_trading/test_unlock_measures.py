"""Four unlock size measures (Phase 06 S2-B2, S2-B2a, S2-B3; design decision 9; REF 12.1, 12.3, 8.6).

Hand-computed golden values: 10,000,000 tokens; circulating 400,000,000 -> 2.5 %; maximum 1,000,000,000 -> 1.0 %;
USDT close 2.00 x USDT/USD 0.999 = 1.998 US dollars -> 19,980,000 (not the 20,000,000 peg error); three-day window
50,000,000 x 1.000, 60,000,000 x 0.999, 70,000,000 x 1.001 = 50,000,000, 59,940,000, 70,070,000, mean
60,003,333.33, ratio 0.33298.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import pytest

from api.analytics.pair_trading import unlock_measures as um
from api.data.pair_trading import bar_store, coingecko_store, identity
from api.scripts.pair_trading_seed.supply import write_supply_day
from api.tests.pair_trading.cg_fakes import FakeCodec, RaisingCodec
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, install

NOW = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)
PRICE_DAY = date(2026, 11, 30)
SUPPLY = um.SupplyInput(state="ok", day=date(2026, 11, 30), circulating="400000000", max_supply="1000000000",
                        observed_at="2026-11-30T10:00:00Z", fetched_at="2026-11-30T10:05:00Z")
PRICE = um.PriceInput(state="ok", price_date=PRICE_DAY, close_usd=1.998, source_id="binance-spot",
                      source_label="Binance spot", venue="Binance spot", quote="USDT", fx_source_id="bitstamp-spot",
                      fx_observed_at="2026-12-01T00:00:00Z", fetched_at="2026-12-01T00:10:00Z",
                      window_start=date(2026, 11, 27), window_end=date(2026, 11, 29),
                      volumes_usd=(50_000_000.0, 59_940_000.0, 70_070_000.0))


# --- pure functions: golden values and named states ------------------------------------------------------------

def test_golden_values_of_the_four_measures():
    m, inputs = um.compute("10000000", SUPPLY, PRICE)
    assert m["pct_circulating"].value == pytest.approx(2.5)
    assert m["pct_max_supply"].value == pytest.approx(1.0)
    assert m["usd_value"].value == pytest.approx(19_980_000.0)
    assert m["usd_value"].value != pytest.approx(20_000_000.0)
    assert m["usd_vs_average_daily_volume"].value == pytest.approx(19_980_000 / 60_003_333.333333, rel=1e-9)
    assert round(m["usd_vs_average_daily_volume"].value, 5) == 0.33298
    assert all(v.state == "ok" for v in m.values())
    assert inputs.supply_date == "2026-11-30" and inputs.price_usd == pytest.approx(1.998)
    assert (inputs.window_start, inputs.window_end, inputs.days_used) == ("2026-11-27", "2026-11-29", 3)
    assert m["usd_value"].prov.fx_source_id == "bitstamp-spot" and m["usd_value"].prov.quote == "USDT"


def test_circulating_missing_touches_that_measure_only():
    s = um.SupplyInput(**{**SUPPLY.__dict__, "circulating": None})
    m, _ = um.compute("10000000", s, PRICE)
    assert m["pct_circulating"].state == "unavailable-input" and m["pct_circulating"].value is None
    assert [m[k].state for k in ("pct_max_supply", "usd_value", "usd_vs_average_daily_volume")] == ["ok"] * 3


def test_no_maximum_supply_is_missing_with_the_reason_and_total_supply_is_never_used():
    s = um.SupplyInput(**{**SUPPLY.__dict__, "max_supply": None, "circulating": None})
    m, _ = um.compute("10000000", s, PRICE)
    assert (m["pct_max_supply"].state, m["pct_max_supply"].reason) == ("missing", "the source states no maximum supply")
    assert m["pct_circulating"].state == "unavailable-input"            # never computed from total_supply


def test_one_window_day_missing_names_the_count_and_never_shortens_the_window():
    p = um.PriceInput(**{**PRICE.__dict__, "volumes_usd": (50_000_000.0, None, 70_070_000.0)})
    m, inputs = um.compute("10000000", SUPPLY, p)
    adv = m["usd_vs_average_daily_volume"]
    assert (adv.state, adv.value, adv.reason) == ("unavailable-input", None, "1 day missing")
    assert m["usd_value"].state == "ok" and inputs.days_used is None


def test_missing_price_gives_unavailable_input_for_both_dollar_measures_only():
    p = um.PriceInput(**{**PRICE.__dict__, "state": "unavailable-input", "close_usd": None,
                         "reason": "no conversion bar on 2026-11-30"})
    m, _ = um.compute("10000000", SUPPLY, p)
    assert m["usd_value"].state == m["usd_vs_average_daily_volume"].state == "unavailable-input"
    assert m["pct_circulating"].state == m["pct_max_supply"].state == "ok"


# --- loaders over the archive and the bar store ----------------------------------------------------------------

def _rec(cid="quiet-fixture", **kw):
    base = {"coin_id": cid, "circulating_supply": "400000000", "max_supply": "1000000000",
            "total_supply": "500000000", "observed_at": "2026-11-30T10:00:00Z", "fetched_at": "2026-11-30T10:05:00Z"}
    return {**base, **kw}


@pytest.fixture
def world(tmp_path, monkeypatch):
    reg = json.loads(json.dumps(REGISTRY))
    reg["coins"]["redenom-fixture"] = {"symbol": "RDX", "alt_ids": [], "markets": [], "lineage": [
        {"change": "redenomination", "prior_symbol": "OLDX", "effective_date": "2026-01-01", "ratio": None,
         "evidence": {"ref": "fixture"}}]}
    install(tmp_path, monkeypatch, registry=reg)
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    return tmp_path


def _day_bars(start: date, closes, volumes, *, quote_market=("binance-spot", "QTXUSDT")) -> list[dict]:
    out = []
    for i, (c, v) in enumerate(zip(closes, volumes)):
        if c is None:
            continue
        t = pd.Timestamp(start + timedelta(days=i), tz="UTC")
        out.append({"ts_open": t, "open": c, "high": c, "low": c, "close": c, "volume_base": 1.0, "volume_quote": v,
                    "trade_count": 1, "taker_buy_base": None, "fetched_at": pd.Timestamp(NOW)})
    return out


QUOTE = {"QTXUSDT": "USDT", "DLXUSD": "USD", "UCXUSDC": "USDC", "usdtusd": "USD", "usdcusd": "USD"}


def _write(cid, sid, market, rows):
    rows = [{**r, "source_id": sid, "market": market, "quote": QUOTE[market]} for r in rows]
    bar_store.write_bars(cid, sid, market, "1d", rows, now=NOW)


def _golden_store(fx_skip=()):
    start = date(2026, 11, 27)
    _write("quiet-fixture", "binance-spot", "QTXUSDT", _day_bars(start, [1.9, 1.95, 1.97, 2.00],
                                                                 [50e6, 60e6, 70e6, 80e6]))
    fx = [1.000, 0.999, 1.001, 0.999]
    fx = [None if i in fx_skip else x for i, x in enumerate(fx)]
    _write("usdt-usd", "bitstamp-spot", "usdtusd", _day_bars(start, fx, [1.0] * 4))


def test_store_round_trip_gives_the_golden_values(world):
    _golden_store()
    write_supply_day(PRICE_DAY, [_rec()])
    p = um.load_price("quiet-fixture", NOW, window_days=3)
    s = um.load_supply("quiet-fixture", NOW)
    m, inputs = um.compute("10000000", s, p)
    assert p.close_usd == pytest.approx(1.998) and p.venue and p.fx_source_id == "bitstamp-spot"
    assert m["usd_value"].value == pytest.approx(19_980_000.0)
    assert round(m["usd_vs_average_daily_volume"].value, 5) == 0.33298
    assert m["pct_circulating"].value == pytest.approx(2.5) and inputs.supply_date == "2026-11-30"


def test_store_missing_conversion_day_in_the_window(world):
    _golden_store(fx_skip=(1,))
    write_supply_day(PRICE_DAY, [_rec()])
    m, _ = um.compute("10000000", um.load_supply("quiet-fixture", NOW), um.load_price("quiet-fixture", NOW, window_days=3))
    assert m["usd_vs_average_daily_volume"].reason == "1 day missing" and m["usd_value"].state == "ok"


def test_store_missing_price_date_conversion_bar(world):
    _golden_store(fx_skip=(3,))
    m, _ = um.compute("10000000", SUPPLY, um.load_price("quiet-fixture", NOW, window_days=3))
    assert m["usd_value"].state == m["usd_vs_average_daily_volume"].state == "unavailable-input"
    assert "conversion" in m["usd_value"].reason


def test_usd_quote_uses_factor_one_and_usdc_its_own_series(world):
    start = date(2026, 11, 27)
    _write("usd-coin-fixture", "binance-spot", "DLXUSD", _day_bars(start, [3.0] * 4, [1e6] * 4))
    p = um.load_price("usd-coin-fixture", NOW, window_days=3)
    assert p.close_usd == pytest.approx(3.0) and p.fx_source_id is None and p.quote == "USD"
    _write("usdc-coin-fixture", "bybit-spot", "UCXUSDC", _day_bars(start, [4.0] * 4, [1e6] * 4))
    _write("usdc-usd", "bitstamp-spot", "usdcusd", _day_bars(start, [1.001] * 4, [1.0] * 4))
    q = um.load_price("usdc-coin-fixture", NOW, window_days=3)
    assert q.close_usd == pytest.approx(4.004) and q.quote == "USDC" and q.fx_source_id == "bitstamp-spot"


def test_no_verified_market_keeps_the_supply_measures(world):
    write_supply_day(PRICE_DAY, [_rec("nomarket-fixture")])
    m, _ = um.compute("10000000", um.load_supply("nomarket-fixture", NOW), um.load_price("nomarket-fixture", NOW))
    assert m["usd_value"].state == m["usd_vs_average_daily_volume"].state == "unavailable-input"
    assert m["pct_circulating"].value == pytest.approx(2.5)


def test_a_snapshot_after_the_computation_date_is_never_used(world):
    write_supply_day(date(2026, 12, 2), [_rec(circulating_supply="1")])
    s = um.load_supply("quiet-fixture", NOW)
    assert s.state == "unavailable-input" and s.circulating is None


def test_an_old_snapshot_is_stale_with_its_date(world):
    write_supply_day(date(2026, 11, 20), [_rec(observed_at="2026-11-20T10:00:00Z")])
    s = um.load_supply("quiet-fixture", NOW)
    m, _ = um.compute("10000000", s, PRICE)
    assert m["pct_circulating"].state == "stale" and m["pct_circulating"].value == pytest.approx(2.5)
    assert "2026-11-20" in m["pct_circulating"].reason


def test_redenomination_without_ratio_and_unapproved_source_are_unavailable_input(world):
    write_supply_day(PRICE_DAY, [_rec("redenom-fixture")])
    assert um.load_supply("redenom-fixture", NOW).state == "unavailable-input"
    p = os.environ["PAIR_TRADING_SOURCES_PATH"]
    doc = json.loads(open(p, encoding="utf-8").read())
    for r in doc["sources"]:
        if r["id"] == "coingecko-supply":
            r["approval"]["scope"]["display"] = False
    open(p, "w", encoding="utf-8").write(json.dumps(doc))
    s = um.load_supply("quiet-fixture", NOW)
    assert s.state == "unavailable-input" and "coingecko-supply" in s.reason


def test_an_unreadable_member_is_source_unavailable_never_zero(world, monkeypatch):
    write_supply_day(PRICE_DAY, [_rec()])
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", RaisingCodec())
    m, _ = um.compute("10000000", um.load_supply("quiet-fixture", NOW), PRICE)
    assert (m["pct_circulating"].state, m["pct_circulating"].value) == ("source-unavailable", None)
    assert m["pct_circulating"].reason == coingecko_store.UNREADABLE
    identity.load_registry()
