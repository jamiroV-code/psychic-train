"""Per-venue activity (Phase 04 Step C6; P04-6, P04-7, P04-11, P04-14): one row per venue market from the stored 1h
bars and one per CoinGecko ticker or derivative, each with its own values and time; nothing is added across rows and
a measure a row does not have is a named state, never 0. Hand values in comments."""
from __future__ import annotations

import copy
import json
import os
from datetime import datetime, timedelta, timezone

import pytest

from api.analytics.pair_trading import activity, screen
from api.data.pair_trading import bar_store, coingecko_store, sources
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.models.pair_trading.pair import ActivityLeg, ActivityRow, PairActivityLegs, PairActivityResponse
from api.tests.pair_trading.cg_fakes import FakeCodec, RaisingCodec
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, _m, bars, install

NOW = datetime(2026, 11, 19, 12, 30, tzinfo=timezone.utc)
END = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)          # close of the newest completed 1h bar
START = END - timedelta(hours=24)
TICKERS, DERIVS = "coingecko-tickers", "coingecko-derivatives"
CG_ROWS = {TICKERS: "CoinGecko tickers", DERIVS: "CoinGecko derivatives"}

COIN = {"symbol": "ALP", "alt_ids": [], "lineage": [], "markets": [
    _m("binance-spot", "ALPUSDT", "USDT"), _m("binance-spot", "ALPUSDC", "USDC"), _m("bybit-spot", "ALPUSDT", "USDT"),
    _m("binance-spot", "ALPUSD", "USD", status="unverified"),
    _m("binance-usdm", "ALPUSDT", "USDT", kind="perp"), _m("bybit-linear", "ALPUSDT", "USDT", kind="perp"),
    _m("hyperliquid-perp", "ALP", "USDC", kind="perp")]}
OTHER = {"symbol": "BTA", "alt_ids": [], "lineage": [], "markets": [_m("bybit-spot", "BTAUSDT", "USDT")]}
NONE = {"symbol": "GMA", "alt_ids": [], "lineage": [], "markets": []}


def registry() -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"].update({"alpha-coin": COIN, "beta-coin": OTHER, "gamma-coin": NONE})
    return reg


def universe() -> PairUniverse:
    return PairUniverse(reason="snapshot", as_of="2026-11-16", memberships=None, coins=[
        UniverseRow(symbol=s, coin_id=c, name=None, market_cap_rank=i + 1)
        for i, (c, s) in enumerate([("alpha-coin", "ALP"), ("beta-coin", "BTA"), ("gamma-coin", "GMA")])])


def approve_cg() -> None:
    p = os.environ["PAIR_TRADING_SOURCES_PATH"]
    doc = json.loads(open(p, encoding="utf-8").read())
    known = {r["id"] for r in doc["sources"]}
    for sid, label in CG_ROWS.items():
        if sid not in known:
            doc["sources"].append({"id": sid, "label": label, "family": "activity", "hosts": ["api.coingecko.com"],
                                   "docs_url": None, "key_required": True, "phase": "04", "approval": {},
                                   "stale_after_seconds": 172800})
    for r in doc["sources"]:
        if r["id"] in CG_ROWS:
            r["approval"] = {"status": "approved", "date": "2026-11-19", "record_ref": "test",
                             "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False}}
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


def write_spot(cid, source, market, quote, *, n=24, end=END, skip=(), volume_quote=1000.0, taker=600.0):
    bar_store.write_bars(cid, source, market, "1h", bars(end - timedelta(hours=n), n, "1h", source_id=source,
                                                         market=market, quote=quote, skip=skip, price=10.0,
                                                         volume_quote=volume_quote, volume_base=1000.0,
                                                         taker_buy_base=taker), now=NOW)


def write_fx(ref, rate=0.999, skip=()):
    market = ref.replace("-", "")
    bar_store.write_bars(ref, "bitstamp-spot", market, "1h", [
        {"ts_open": START - timedelta(hours=2) + timedelta(hours=i), "open": rate, "high": rate, "low": rate,
         "close": rate, "volume_base": 1.0, "volume_quote": 1.0, "trade_count": 1, "taker_buy_base": None,
         "source_id": "bitstamp-spot", "market": market, "quote": "USD", "fetched_at": NOW}
        for i in range(26) if i not in skip], now=NOW)


def ticker(identifier, target, *, spread=0.02, up=150000.0, down=140000.0, vol=2.5e8, at="2026-11-19T11:50:00Z",
           name=None, base="ALP"):
    return {"market": {"identifier": identifier, "name": name or identifier.title()}, "base": base, "target": target,
            "coin_id": "alpha-coin", "target_coin_id": None, "bid_ask_spread_percentage": spread,
            "cost_to_move_up_usd": up, "cost_to_move_down_usd": down, "volume": 1e6, "converted_volume": {"usd": vol},
            "last_traded_at": at, "timestamp": at, "is_stale": False, "is_anomaly": False}


def deriv(exchange_id, symbol, index_id="ALP", **kw):
    row = {"market": exchange_id.title(), "exchange_id": exchange_id, "symbol": symbol, "index_id": index_id,
           "contract_type": "perpetual", "price": "10.25", "index": 10.2, "basis": 0.05, "funding_rate": 0.01,
           "open_interest": 5.5e7, "volume_24h": 3.1e8, "last_traded_at": int(datetime(2026, 11, 19, 11, 58,
                                                                                         tzinfo=timezone.utc).timestamp())}
    row.update(kw)
    return row


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    install(tmp_path, monkeypatch, registry=registry())
    approve_cg()
    write_fx("usdt-usd")
    write_fx("usdc-usd", rate=1.001)
    write_spot("alpha-coin", "binance-spot", "ALPUSDT", "USDT")
    write_spot("alpha-coin", "binance-spot", "ALPUSDC", "USDC", skip={5})
    write_spot("alpha-coin", "bybit-spot", "ALPUSDT", "USDT", volume_quote=2000.0, taker=None)
    yield
    screen.clear_cache()


def store_cg(tickers=None, derivs=None, fetched=NOW - timedelta(minutes=20)):
    if tickers is not None:
        coingecko_store.replace_newest(TICKERS, "alpha-coin", {"coin_id": "alpha-coin", "tickers": tickers},
                                       fetched_at=fetched)
    if derivs is not None:
        coingecko_store.write(DERIVS, {"tickers": derivs, "pages": 1}, fetched_at=fetched)


def build(long="ALP", short="BTA"):
    return activity.build_activity(long, short, NOW, universe=universe())


def rows(r, leg="long"):
    return getattr(r.legs, leg).rows


def test_venue_rows_24h_window_and_no_totals():
    r = build()
    own = [x for x in rows(r) if x.row_kind == "venue-bars"]
    assert [(x.venue, x.market, x.quote) for x in own] == [("Binance", "ALPUSDT", "USDT"), ("Binance", "ALPUSDC", "USDC"),
                                                           ("Bybit", "ALPUSDT", "USDT"), ("Binance", "ALPUSD", "USD")]
    b, c, y, u = own
    assert b.volume.value == pytest.approx(23976.00)              # 24 bars x 1000 USDT x 0.999
    assert y.volume.value == pytest.approx(47952.00)              # 24 bars x 2000 USDT x 0.999: its own value
    assert b.volume.prov.observed_at == "2026-11-19T12:00:00Z" and b.volume.prov.venue == b.label
    assert b.buyer_initiated_volume.value == pytest.approx(14400.0)      # 24 x 600 coins
    assert b.seller_initiated_volume.value == pytest.approx(9600.0)      # 24 x (1000 - 600) coins, derived
    assert "derived" in b.seller_initiated_volume.prov.unit
    for f in ("buyer_initiated_volume", "seller_initiated_volume"):
        v = getattr(y, f)
        assert v.state == "missing" and v.value is None and v.reason == "Bybit klines carry no taker-buy volume"
    assert c.volume.state == "unavailable-input" and "23 of 24 hourly bars" in c.volume.reason
    assert b.last_close_usd.value == pytest.approx((10.0 + 23 + 0.5) * 0.999)   # close of the newest bar x rate
    for f in ("open_interest", "funding_rate", "perp_spot_gap"):
        assert getattr(b, f).state == "not-covered" and getattr(b, f).value is None
    assert u.volume.state == "identity-unverified" and u.volume.value is None
    for model in (PairActivityResponse, PairActivityLegs, ActivityLeg, ActivityRow):     # this phase's own fields
        for name in model.model_fields:
            assert not any(w in name for w in ("total", "sum", "aggregate", "combined")), (model, name)


def test_window_ends_at_each_series_own_newest_bar():
    write_spot("beta-coin", "bybit-spot", "BTAUSDT", "USDT", end=END - timedelta(hours=1))
    r = build()
    y = rows(r, "short")[0]
    assert y.volume.state == "ok" and y.volume.prov.observed_at == "2026-11-19T11:00:00Z"


def test_missing_conversion_bar_gives_unavailable_input():
    screen.clear_cache()
    for f in bar_store._root().glob("usdt-usd/*/*/1h/*.parquet"):
        f.unlink()
    write_fx("usdt-usd", skip={10})
    v = rows(build())[0].volume
    assert v.state == "unavailable-input" and "conversion" in v.reason


def test_via_coingecko_row_sits_directly_under_its_venue_row():
    store_cg(tickers=[ticker("binance", "USDT", vol=2.6e8), ticker("binance", "FDUSD"),
                      ticker("okx", "USDT", name="OKX"), ticker("binance", "USDC", spread=0.05)])
    r = build()
    kinds = [(x.row_kind, x.venue, x.quote) for x in rows(r)]
    assert kinds[:7] == [("venue-bars", "Binance", "USDT"), ("coingecko-ticker", "Binance", "USDT"),
                         ("venue-bars", "Binance", "USDC"), ("coingecko-ticker", "Binance", "USDC"),
                         ("coingecko-ticker", "Binance", "FDUSD"), ("venue-bars", "Bybit", "USDT"),
                         ("coingecko-ticker", "Bybit", "USDT")]
    cg = rows(r)[1]
    assert cg.label == "Binance via CoinGecko" and cg.volume.value == 2.6e8 and cg.spread.value == 0.02
    assert cg.depth_up_usd.value == 150000.0 and cg.depth_down_usd.value == 140000.0
    assert cg.volume.prov.observed_at == "2026-11-19T11:50:00Z" and cg.source_id == TICKERS
    assert rows(r)[0].volume.value == pytest.approx(23976.0)        # the venue row keeps its own values
    bybit_cg = rows(r)[6]
    assert bybit_cg.spread.state == "missing" and bybit_cg.spread.reason == "not on CoinGecko's first ticker page"
    assert [x.venue for x in r.legs.long.other_coingecko_tickers] == ["OKX"]
    assert cg.last_close_usd.state == "not-covered" and cg.open_interest.state == "not-covered"


def test_coingecko_states_stale_unreadable_not_collected():
    r = build()
    assert rows(r)[1].spread.state == "not-collected-yet"
    screen.clear_cache()
    store_cg(tickers=[ticker("binance", "USDT", at="2026-11-18T12:29:59Z")])
    s = rows(build())[1].spread
    assert s.state == "stale" and s.reason == coingecko_store.STALE and s.value == 0.02
    screen.clear_cache()
    store_cg(tickers=[ticker("binance", "USDT", at="2026-11-18T12:30:00Z")], fetched=NOW - timedelta(minutes=10))
    assert rows(build())[1].spread.state == "ok"                    # exactly 24 h old
    screen.clear_cache()
    coingecko_store.DEFAULT_CODEC = RaisingCodec()
    u = rows(build())[1].spread
    assert u.state == "source-unavailable" and u.reason == coingecko_store.UNREADABLE and u.value is None


def test_one_failed_coingecko_source_marks_only_its_rows():
    store_cg(tickers=[ticker("binance", "USDT")], derivs=[deriv("binance_futures", "ALPUSDT")])
    sources.record_status(TICKERS, ok=False, at="2026-11-19T12:05:00Z", reason="Demo key missing")
    r = build()
    t = rows(r)[1]
    assert t.spread.state == "source-unavailable" and t.spread.value == 0.02
    assert t.spread.reason == "Demo key missing" and t.spread.unavailable_since == "2026-11-19T12:05:00Z"
    assert rows(r)[0].volume.state == "ok"
    d = next(x for x in rows(r) if x.row_kind == "coingecko-derivative")
    assert d.funding_rate.state == "ok"


def test_derivative_attaches_only_to_a_verified_perp_row():
    # CG6 symbol forms (04-12-26): Binance and Bybit = the identity market; Hyperliquid "<market>-USD".
    store_cg(derivs=[deriv("binance_futures", "ALPUSDT"), deriv("bybit", "ALPUSDT", funding_rate=None),
                     deriv("hyperliquid", "ALP-USD"), deriv("hyperliquid", "ALP"),
                     deriv("binance_futures", "ALPUSD_PERP"), deriv("binance_futures", "ZZZUSDT", index_id="ZZZ")])
    r = build()
    d = [x for x in rows(r) if x.row_kind == "coingecko-derivative"]
    assert [(x.venue, x.market) for x in d] == [("Binance USD-M perp", "ALPUSDT"), ("Bybit perp", "ALPUSDT"),
                                               ("Hyperliquid perp", "ALP-USD"), ("Hyperliquid perp", "ALP"),
                                               ("Binance USD-M perp", "ALPUSD_PERP")]
    a, b, h, hu, u = d
    assert h.funding_rate.state == "ok" and hu.funding_rate.state == "identity-unverified"
    assert a.label == "Binance USD-M perp via CoinGecko" and a.funding_rate.value == 0.01
    assert a.open_interest.value == 5.5e7 and a.volume.value == 3.1e8 and a.perp_spot_gap.value == 0.05
    assert "as CoinGecko states it" in a.perp_spot_gap.prov.unit
    assert a.open_interest.prov.observed_at == "2026-11-19T11:58:00Z"
    assert b.funding_rate.state == "missing" and b.funding_rate.value is None
    assert u.funding_rate.state == "identity-unverified" and u.open_interest.value is None
    assert all(x.market != "ZZZUSDT" for x in rows(r))


def test_a_verified_perp_market_without_a_ticker_is_named_never_0():
    store_cg(derivs=[deriv("binance_futures", "ALPUSDT")])
    d = [x for x in rows(build()) if x.row_kind == "coingecko-derivative"]
    assert [(x.venue, x.market) for x in d] == [("Binance USD-M perp", "ALPUSDT"), ("Bybit perp", "ALPUSDT"),
                                               ("Hyperliquid perp", "ALP")]
    assert d[1].funding_rate.state == "missing" and d[1].funding_rate.reason == "not listed by CoinGecko"
    screen.clear_cache()
    coingecko_store.write(DERIVS, {"tickers": [deriv("binance_futures", "ALPUSDT")], "pages": 5, "capped": True},
                          fetched_at=NOW - timedelta(minutes=1))
    d = [x for x in rows(build()) if x.row_kind == "coingecko-derivative"]
    assert d[2].open_interest.value is None and "page cap" in d[2].open_interest.reason


def test_leg_without_a_market_and_spot_perp_gap_on_spot_rows():
    r = build("ALP", "GMA")
    assert r.legs.short.state == "no-market-data-source" and r.legs.short.rows == []
    assert rows(r)[0].perp_spot_gap.reason == "spot market"


def test_unreadable_copy_without_a_failed_run_has_no_unavailable_since(monkeypatch):
    store_cg(tickers=[ticker("binance", "USDT")])
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", RaisingCodec())
    s = rows(build())[1].spread
    assert s.state == "source-unavailable" and s.reason == coingecko_store.UNREADABLE
    assert s.value is None and s.unavailable_since is None
    from api.data.pair_trading import sources as src
    cg = activity._cg(TICKERS, "alpha-coin", src.load(), NOW)
    assert cg.state == "source-unavailable" and cg.since is None          # no failed run: not the request time


def test_a_bar_without_base_volume_makes_seller_initiated_missing():
    screen.clear_cache()
    rows_ = bars(END - timedelta(hours=24), 24, "1h", source_id="bybit-spot", market="BTAUSDT", quote="USDT",
                 price=10.0, volume_quote=1000.0, volume_base=1000.0, taker_buy_base=600.0)
    rows_[7]["volume_base"] = None
    bar_store.write_bars("beta-coin", "bybit-spot", "BTAUSDT", "1h", rows_, now=NOW)
    y = rows(build(), "short")[0]
    assert y.buyer_initiated_volume.value == pytest.approx(14400.0)
    assert y.seller_initiated_volume.state == "missing" and y.seller_initiated_volume.value is None
    assert "base volume" in y.seller_initiated_volume.reason
