"""Market-condition missing states (Phase 08 Step A3; C-3, C-8, AC-20 part): too little history, gaps, left-out
counts, stale and failed sources. Nothing is filled, shortened or set to zero."""
from __future__ import annotations

import copy
from datetime import datetime, timezone

import pandas as pd
import pytest

from api.analytics.pair_trading import conditions as cd
from api.analytics.pair_trading import screen
from api.data.pair_trading import bar_store, sources
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, _m, install

NOW = datetime(2026, 12, 10, 12, 30, tzinfo=timezone.utc)
CAP = pd.Timestamp("2026-12-10T12:00", tz="UTC")
H = pd.Timedelta(hours=1)
N = 230                                             # 1h bars opening CAP - 230 h .. CAP - 1 h
START = CAP - N * H
FULL = ("a1", "a2", "a3")


def _reg(btc: bool = True) -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"] = {"bitcoin": {"symbol": "BTC", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "BTCUSDT", "USDT")]}}
    for cid in (*FULL, "gappy", "short"):
        reg["coins"][cid] = {"symbol": cid.upper(), "alt_ids": [], "lineage": [], "markets": [
            _m("binance-spot", f"{cid.upper()}USD", "USD")]}
    reg["coins"]["two-venue"] = {"symbol": "TWO", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "TWOUSD", "USD"), _m("bybit-spot", "TWOUSD", "USD")]}
    reg["coins"]["nocount"] = {"symbol": "NCT", "alt_ids": [], "lineage": [], "markets": [
        _m("bybit-spot", "NCTUSD", "USD")]}
    reg["coins"]["unverified"] = {"symbol": "UNV", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "UNVUSD", "USD", status="unverified")]}
    reg["coins"]["nomarket"] = {"symbol": "NMK", "alt_ids": [], "lineage": [], "markets": []}
    if not btc:
        reg["references"].pop("btc-reference")
    return reg


def _rows(sid, market, quote, n=N, start=START, skip=(), base=100.0, vol=10.0, last_vol=None, trades=5):
    out = []
    for i in range(n):
        if i in skip:
            continue
        c = base * (1 + 0.01 * ((i * 7) % 5 - 2))
        v = last_vol if (last_vol is not None and i == n - 1) else vol
        out.append({"ts_open": (start + i * H).to_pydatetime(), "open": c, "high": c, "low": c, "close": c,
                    "volume_base": 1.0, "volume_quote": v, "trade_count": trades, "taker_buy_base": 0.5,
                    "source_id": sid, "market": market, "quote": quote, "fetched_at": NOW})
    return out


def _write(btc_skip=()):
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1h",
                         _rows("binance-spot", "BTCUSDT", "USDT", skip=btc_skip, base=50000.0), now=NOW)
    fx = _rows("bitstamp-spot", "usdtusd", "USD", base=1.0)
    bar_store.write_bars("usdt-usd", "bitstamp-spot", "usdtusd", "1h", fx, now=NOW)
    for k, cid in enumerate(FULL):
        bar_store.write_bars(cid, "binance-spot", f"{cid.upper()}USD", "1h",
                             _rows("binance-spot", f"{cid.upper()}USD", "USD", base=10.0 + k), now=NOW)
    bar_store.write_bars("gappy", "binance-spot", "GAPPYUSD", "1h",
                         _rows("binance-spot", "GAPPYUSD", "USD", skip=(N - 5,)), now=NOW)
    bar_store.write_bars("short", "binance-spot", "SHORTUSD", "1h",
                         _rows("binance-spot", "SHORTUSD", "USD", n=50, start=CAP - 50 * H), now=NOW)
    bar_store.write_bars("two-venue", "binance-spot", "TWOUSD", "1h",
                         _rows("binance-spot", "TWOUSD", "USD", vol=10.0, last_vol=20.0), now=NOW)
    bar_store.write_bars("two-venue", "bybit-spot", "TWOUSD", "1h",
                         _rows("bybit-spot", "TWOUSD", "USD", vol=1000.0, last_vol=1000.0), now=NOW)
    bar_store.write_bars("nocount", "bybit-spot", "NCTUSD", "1h",
                         _rows("bybit-spot", "NCTUSD", "USD", trades=None), now=NOW)


def _universe() -> PairUniverse:
    ids = ["bitcoin", *FULL, "gappy", "short", "two-venue", "nocount", "unverified", "nomarket"]
    return PairUniverse(reason="snapshot", as_of="2026-12-10", memberships=None,
                        coins=[UniverseRow(symbol=c.upper()[:5], coin_id=c, name=None, market_cap_rank=i)
                               for i, c in enumerate(ids, 1)])


@pytest.fixture(autouse=True)
def _clear(isolated_cache):
    screen.clear_cache()
    yield
    screen.clear_cache()


def _build(tmp_path, monkeypatch, **kw):
    install(tmp_path, monkeypatch, registry=_reg(**{k: v for k, v in kw.items() if k == "btc"}))
    _write(**{k: v for k, v in kw.items() if k == "btc_skip"})
    return cd.build_conditions("1h", NOW, universe=_universe())


def _btc(r, interval):
    return next(b for b in r.btc_vs_average if b.interval == interval)


def test_too_few_bars_is_not_enough_history_with_the_count_never_a_shorter_average(tmp_path, monkeypatch):
    r = _build(tmp_path, monkeypatch)
    one_h = _btc(r, "1h")
    assert one_h.distance_pct.state == "ok" and one_h.bars_used == 200
    four_h = _btc(r, "4h")                           # 230 hourly bars = 57 four-hour bars < 200
    assert four_h.distance_pct.state == "not-enough-history" and four_h.distance_pct.value is None
    assert four_h.average.value is None and "of 200 bars stored" in four_h.distance_pct.reason
    assert _btc(r, "1d").distance_pct.state in ("not-collected-yet", "not-enough-history")
    assert r.share_above_average.coins.left_out_states.get("not-enough-history") == 1          # `short`


def test_one_missing_bar_inside_the_btc_window_gives_no_average(tmp_path, monkeypatch):
    r = _build(tmp_path, monkeypatch, btc_skip=(N - 10,))
    b = _btc(r, "1h")
    assert b.distance_pct.state == "unavailable-input" and b.average.value is None and b.close.value is None
    assert b.bars_used == 199
    assert r.volatility.btc.state == "unavailable-input"
    assert r.return_dispersion.value.state == "ok"                 # the coins' numbers are unaffected


def test_coins_with_a_gap_or_without_a_verified_market_are_left_out_and_counted(tmp_path, monkeypatch):
    r = _build(tmp_path, monkeypatch)
    c = r.return_dispersion.coins
    assert c.total == 10 and c.used == 7
    assert c.left_out_states == {"identity-unverified": 1, "no-market-data-source": 1, "unavailable-input": 1}
    assert r.share_above_average.computable == 6 and r.share_above_average.left_out == 4
    assert r.co_movement.coins.used == 7 and r.co_movement.pair_count == 21


def test_btc_reference_absent_marks_only_the_btc_numbers(tmp_path, monkeypatch):
    r = _build(tmp_path, monkeypatch, btc=False)
    for b in r.btc_vs_average:
        assert b.distance_pct.value is None and b.distance_pct.state != "ok"
    assert r.volatility.btc.value is None and r.relative_volume.btc.value is None
    assert r.return_dispersion.value.state == "ok" and r.volatility.universe_median.state == "ok"


def test_a_stale_bar_source_marks_the_numbers_stale_with_their_bar_time(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, registry=_reg())
    _write()
    sources.record_status("binance-spot", ok=True, at="2026-12-10T08:00:00Z")      # 4.5 h > 2 h stale line
    r = cd.build_conditions("1h", NOW, universe=_universe())
    b = _btc(r, "1h")
    assert b.distance_pct.state == "stale" and b.distance_pct.value is not None
    assert b.bar_time == "2026-12-10T12:00:00Z" and b.distance_pct.prov.observed_at == "2026-12-10T12:00:00Z"
    assert r.return_dispersion.value.state == "stale"


def test_a_failed_source_keeps_the_last_numbers_dated_with_unavailable_since(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, registry=_reg())
    _write()
    sources.record_status("binance-spot", ok=True, at="2026-12-10T12:00:00Z")
    sources.record_status("binance-spot", ok=False, at="2026-12-10T12:10:00Z", reason="HTTP 500")
    r = cd.build_conditions("1h", NOW, universe=_universe())
    v = _btc(r, "1h").distance_pct
    assert v.state == "source-unavailable" and v.value is not None
    assert v.unavailable_since == "2026-12-10T12:10:00Z"


def test_no_number_is_zero_because_an_input_is_missing(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, registry=_reg())                  # nothing written
    r = cd.build_conditions("1h", NOW, universe=_universe())
    numbers = [r.share_above_average.share, r.return_dispersion.value, r.co_movement.value,
               r.relative_volume.btc, r.relative_volume.universe_median, r.relative_trade_count.universe_median,
               r.volatility.btc, r.volatility.universe_median]
    numbers += [x for b in r.btc_vs_average for x in (b.close, b.average, b.distance_pct)]
    assert all(n.value is None and n.state != "ok" for n in numbers)


def test_trade_count_missing_at_the_source_is_counted_apart(tmp_path, monkeypatch):
    r = _build(tmp_path, monkeypatch)
    t = r.relative_trade_count
    assert t.without_trade_count == 1 and t.coins.left_out_states.get("missing") == 1


def test_volumes_of_two_venues_are_never_added(tmp_path, monkeypatch):
    # two-venue's primary series is binance-spot: 20 / mean(10 x 20) = 2.00; adding bybit would give 1020 / 1010
    install(tmp_path, monkeypatch, registry=_reg())
    _write()
    s = bar_store.read_usd_bars("two-venue", "1h", CAP - 21 * H, CAP, now=NOW)
    assert s.source_id == "binance-spot"
    m = cd.relative_to_lookback(s.frame["volume_usd"].tolist(), cd.LOOKBACK)
    assert m.value == pytest.approx(2.0)
    r = cd.build_conditions("1h", NOW, universe=_universe())
    assert r.relative_volume.coins.used == 7
