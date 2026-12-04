"""`co_movement.leg_rows` (Phase 04 Step B1a, CR-P04-4, Q-P04-4 = C): the Pair context reads the Screen's own row
numbers. Every field of each returned row equals the same coin's row of `build_co_movement(tf, window, [],
with_symbol=<with leg>)` for `1h-30d`, `4h-90d` and `1d-30d`, including `corr_with_leg` and the designed states."""
from __future__ import annotations

import pandas as pd
import pytest

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import screen
from api.analytics.pair_trading.anchors import AnchorError
from api.data.pair_trading import bar_store
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_co_movement_coverage import (COINS, NOW, R_BTC, R_COIN, SYM, closes, registry,
                                                              write_store)

D = pd.Timedelta(days=1)
DAYS = pd.date_range(pd.Timestamp(NOW).floor("1D") - 121 * D, pd.Timestamp(NOW).floor("1D") - D, freq="1D")
GHOST = "ghost-fixture"                     # a universe coin without an identity entry: no-market-data-source
DAILY = {"bitcoin": (range(len(DAYS)), closes(R_BTC[:len(DAYS)], 50000)),
         "full-fixture": (range(len(DAYS)), closes(R_COIN[:len(DAYS)], 20)),
         "usdc-fixture": (range(len(DAYS)), closes(R_COIN[:len(DAYS)], 20)),
         "n575-fixture": (range(len(DAYS) - 20, len(DAYS)), closes(R_COIN[:len(DAYS)], 20))}


def _daily(no_btc=False):
    for cid, (idx, values) in DAILY.items():
        if cid == "bitcoin" and no_btc:
            continue
        sid, market, quote = COINS[cid]
        bar_store.write_bars(cid, sid, market, "1d", [
            {"ts_open": DAYS[i], "open": float(values[i - 1]) if i else float(values[i]), "high": float(values[i]),
             "low": float(values[i]), "close": float(values[i]), "volume_base": 1.0, "volume_quote": 1.0,
             "trade_count": 1, "taker_buy_base": 0.5, "source_id": sid, "market": market, "quote": quote,
             "fetched_at": NOW} for i in idx], now=NOW)
    for ref, market, base in (("usdt-usd", "usdtusd", 1.0), ("usdc-usd", "usdcusd", 0.999)):
        bar_store.write_bars(ref, "bitstamp-spot", market, "1d", [
            {"ts_open": t, "open": base, "high": base, "low": base, "close": base, "volume_base": 1.0,
             "volume_quote": 1.0, "trade_count": 1, "taker_buy_base": None, "source_id": "bitstamp-spot",
             "market": market, "quote": "USD", "fetched_at": NOW} for t in DAYS], now=NOW)


def universe() -> PairUniverse:
    cids = [*COINS, GHOST]
    return PairUniverse(reason="snapshot", as_of="2026-11-16", memberships=None,
                        coins=[UniverseRow(symbol=SYM.get(c, "GHX"), coin_id=c, name=None, market_cap_rank=i + 1)
                               for i, c in enumerate(cids)])


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    yield
    screen.clear_cache()


CELLS = [("1h", "30d"), ("4h", "90d"), ("1d", "30d")]
LEGS = [("full-fixture", "usdc-fixture"), ("n575-fixture", "full-fixture"), ("usdc-fixture", GHOST)]


def _check(tf, window, ids, with_id):
    pu = universe()
    sym = {c.coin_id: c.symbol for c in pu.coins}
    screen_rows = {r.coin_id: r for r in cm.build_co_movement(tf, window, [], sym[with_id], NOW, universe=pu).rows}
    got = cm.leg_rows(ids, with_id, tf, window, NOW, universe=pu)
    assert [r.coin_id for r in got] == ids
    for r in got:
        assert r == screen_rows[r.coin_id], (tf, window, r.coin_id)
    return {r.coin_id: r for r in got}


@pytest.mark.parametrize("tf,window", CELLS)
@pytest.mark.parametrize("long_id,short_id", LEGS)
def test_leg_rows_equal_screen_rows_three_cells(tf, window, long_id, short_id):
    write_store()
    _daily()
    got = _check(tf, window, [long_id, short_id], short_id)
    states = {cid: r.corr_btc.state for cid, r in got.items()}
    if GHOST in states:
        assert states[GHOST] == "no-market-data-source"
        assert got[long_id].corr_with_leg.state == "unavailable-input"
    if long_id == "n575-fixture" and (tf, window) in (("1h", "30d"), ("1d", "30d")):
        assert states["n575-fixture"] == "not-enough-history"


@pytest.mark.parametrize("tf,window", CELLS)
def test_leg_rows_without_btc_equal_screen_rows(tf, window):
    write_store(no_btc=True)
    _daily(no_btc=True)
    got = _check(tf, window, ["full-fixture", "usdc-fixture"], "usdc-fixture")
    assert got["full-fixture"].corr_btc.state == "unavailable-input"
    assert got["full-fixture"].corr_with_leg.state == "ok"      # the leg column needs no BTC bars (REF 17.1)


def test_one_day_seven_day_is_refused_as_the_screen():
    with pytest.raises(AnchorError) as e:
        cm.leg_rows(["full-fixture", "usdc-fixture"], "usdc-fixture", "1d", "7d", NOW, universe=universe())
    assert "daily returns over 7 days" in str(e.value)
    with pytest.raises(AnchorError):
        cm.leg_rows(["full-fixture"], "usdc-fixture", "2h", "30d", NOW, universe=universe())


def test_unknown_leg_is_refused():
    with pytest.raises(cm.LegNotFound):
        cm.leg_rows(["full-fixture", "not-in-the-list"], "not-in-the-list", "1h", "30d", NOW, universe=universe())


def test_reads_only_the_legs_and_btc(monkeypatch):
    write_store()
    seen = []
    real = bar_store.read_usd_bars_many

    def spy(ids, *a, **k):
        seen.append(list(ids))
        return real(ids, *a, **k)

    monkeypatch.setattr(bar_store, "read_usd_bars_many", spy)
    cm.leg_rows(["full-fixture", "usdc-fixture"], "usdc-fixture", "1h", "30d", NOW, universe=universe())
    assert seen == [["full-fixture", "usdc-fixture", "btc-reference"]]
