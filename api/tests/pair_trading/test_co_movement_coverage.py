"""Co-movement coverage rule, gaps and states (Phase 03 Step CM4; REF 17.2) on bars written to the store."""
from __future__ import annotations

import copy
import shutil
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import screen
from api.analytics.pair_trading.anchors import AnchorError
from api.data.pair_trading import bar_store
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, _m, install

NOW = datetime(2026, 11, 18, 12, 30, tzinfo=timezone.utc)
END = pd.Timestamp("2026-11-18T12:00", tz="UTC")             # close of the newest completed 1h bar
H = pd.Timedelta(hours=1)
SPAN = 121 * 24 + 1                                            # bars from 121 days + one bar back
GRID = pd.date_range(END - SPAN * H, END - H, freq="1h")
RNG = np.random.default_rng(7)
R_BTC = RNG.normal(0, 0.01, SPAN)
R_COIN = 0.8 * R_BTC + RNG.normal(0, 0.005, SPAN)
FX = {"usdt-usd": 1 + 0.002 * np.sin(np.arange(SPAN) / 5),    # USDT/USD and USDC/USD rates that move
      "usdc-usd": 1 - 0.003 * np.cos(np.arange(SPAN) / 3)}

COINS = {  # coin -> (source, market, quote)
    "bitcoin": ("binance-spot", "BTCUSDT", "USDT"),
    "full-fixture": ("binance-spot", "FULUSD", "USD"),
    "n576-fixture": ("binance-spot", "NSXUSD", "USD"),
    "n575-fixture": ("binance-spot", "NSFUSD", "USD"),
    "w135-fixture": ("binance-spot", "WOKUSD", "USD"),
    "w134-fixture": ("binance-spot", "WNOUSD", "USD"),
    "gap-fixture": ("binance-spot", "GAPUSD", "USD"),
    "usdt-fixture": ("binance-spot", "UTXUSDT", "USDT"),
    "usdc-fixture": ("bybit-spot", "UCXUSDC", "USDC"),
}
SYM = {"bitcoin": "BTC", "full-fixture": "FUL", "n576-fixture": "NSX", "n575-fixture": "NSF", "w135-fixture": "WOK",
       "w134-fixture": "WNO", "gap-fixture": "GAP", "usdt-fixture": "UTX", "usdc-fixture": "UCX"}


def registry() -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"] = {cid: {"symbol": SYM[cid], "alt_ids": [], "lineage": [], "markets": [_m(*COINS[cid])]}
                    for cid in COINS}
    return reg


def closes(returns, base=100.0):
    return base * np.exp(np.cumsum(returns))


def rows(cid, idx, values, *, fx=False):
    sid, market, quote = ("bitstamp-spot", cid.replace("-", ""), "USD") if fx else COINS[cid]
    out = []
    for i in idx:
        c = float(values[i])
        o = float(values[i - 1]) if i > 0 else c
        out.append({"ts_open": GRID[i], "open": o, "high": max(o, c), "low": min(o, c), "close": c,
                    "volume_base": 1.0, "volume_quote": c, "trade_count": 1, "taker_buy_base": 0.5,
                    "source_id": sid, "market": market, "quote": quote, "fetched_at": NOW})
    return out


def last(k):
    """Indexes of the newest k bars."""
    return range(SPAN - k, SPAN)


def write_store(*, skip_fx: dict | None = None, no_btc=False, no_fx: tuple = (), btc_skip=()) -> None:
    skip_fx = skip_fx or {}
    c_btc, c_coin = closes(R_BTC, 50000), closes(R_COIN, 20)
    plan = {"bitcoin": ([i for i in range(SPAN) if i not in btc_skip], c_btc), "full-fixture": (range(SPAN), c_coin),
            "n576-fixture": (last(577), c_coin), "n575-fixture": (last(576), c_coin),
            "w135-fixture": (last(136), c_coin), "w134-fixture": (last(135), c_coin),
            "gap-fixture": ([i for i in range(SPAN) if i not in (SPAN - 50, SPAN - 49)], c_coin),
            "usdt-fixture": (range(SPAN), c_coin), "usdc-fixture": (range(SPAN), c_coin)}
    for cid, (idx, values) in plan.items():
        if cid == "bitcoin" and no_btc:
            continue
        sid, market, _ = COINS[cid]
        bar_store.write_bars(cid, sid, market, "1h", rows(cid, list(idx), values), now=NOW)
    for ref, market in (("usdt-usd", "usdtusd"), ("usdc-usd", "usdcusd")):
        if ref in no_fx:
            continue
        idx = [i for i in range(SPAN) if i not in skip_fx.get(ref, ())]
        data = rows(ref, idx, FX[ref], fx=True)
        for r in data:
            r["market"] = market
        bar_store.write_bars(ref, "bitstamp-spot", market, "1h", data, now=NOW)


def universe(cids=tuple(COINS)) -> PairUniverse:
    return PairUniverse(reason="snapshot", as_of="2026-11-16", memberships=None,
                        coins=[UniverseRow(symbol=SYM[c], coin_id=c, name=None, market_cap_rank=i + 1)
                               for i, c in enumerate(cids)])


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    yield
    screen.clear_cache()


def _rows(resp):
    return {r.symbol: r for r in resp.rows}


def test_coverage_576_of_720_value_575_not():
    write_store()
    r = _rows(cm.build_co_movement("1h", "30d", [], None, NOW, universe=universe()))
    assert r["NSX"].corr_btc.state == "ok" and r["NSX"].span.bars_used == 576 and r["NSX"].span.bars_expected == 720
    n = r["NSF"]
    assert n.corr_btc.state == "not-enough-history" and n.corr_btc.value is None and n.span.bars_used == 575
    assert "575/720 returns (needs 576 = 80%)" in n.corr_btc.reason
    assert n.span.first_bar == bar_store._iso(GRID[SPAN - 576])
    assert r["FUL"].span.bars_used == 720 and r["FUL"].span.end == "2026-11-18T12:00:00Z"


def test_seven_day_window_135_of_168():
    write_store()
    r = _rows(cm.build_co_movement("1h", "7d", [], None, NOW, universe=universe()))
    assert r["WOK"].corr_btc.state == "ok" and r["WOK"].span.bars_used == 135
    assert r["WNO"].corr_btc.state == "not-enough-history" and r["WNO"].span.bars_used == 134


def test_two_bar_hole_removes_three_returns_and_nothing_is_filled():
    write_store()
    r = _rows(cm.build_co_movement("1h", "30d", [], None, NOW, universe=universe()))
    assert r["GAP"].span.bars_used == 717
    assert all(v != 0 for v in r["GAP"].corr_btc_history if v is not None)
    late = r["NSX"].corr_btc_history
    assert late[0] is None and late[-1] is not None and 0 not in late           # gaps in the line, never 0


def test_one_day_seven_day_is_refused():
    with pytest.raises(AnchorError) as e:
        cm.build_co_movement("1d", "7d", [], None, NOW, universe=universe())
    assert "daily returns over 7 days" in str(e.value)


def test_no_btc_reference_bars_gives_unavailable_input_everywhere():
    write_store(no_btc=True)
    resp = cm.build_co_movement("1h", "30d", [], None, NOW, universe=universe())
    for row in resp.rows:
        if row.symbol != "BTC":
            assert row.corr_btc.state == "unavailable-input" and "btc-reference" in row.corr_btc.reason
    assert resp.reference.span.value is None and resp.coverage.shown == 0
    assert resp.reference.btc_vol_per_day["7d"].value is None


def test_conversion_missing_entirely_or_partly():
    write_store(no_fx=("usdc-usd",))
    assert _rows(cm.build_co_movement("1h", "30d", [], None, NOW, universe=universe()))["UCX"].corr_btc.state \
        == "conversion-unavailable"
    screen.clear_cache()
    shutil.rmtree(bar_store._root())
    write_store(skip_fx={"usdc-usd": {SPAN - 10, SPAN - 20}})
    r = _rows(cm.build_co_movement("1h", "30d", [], None, NOW, universe=universe()))
    assert r["UCX"].corr_btc.state == "ok" and r["UCX"].span.bars_used == 716     # each missing bar: two returns


def test_leg_column_matches_coin_and_leg_only():
    """M1 (review): a BTC gap must not remove coin-leg returns; coin and leg complete -> 720 of 720."""
    write_store(btc_skip={SPAN - 30, SPAN - 31})
    read = bar_store.read_usd_bars_many(["usdt-fixture", "full-fixture", "btc-reference"], "1h",
                                        END - 121 * 24 * H, END, now=NOW)
    ctx = cm._Ctx(read["usdt-fixture"], read["btc-reference"], "1h", NOW, {})
    st, span, state, _ = ctx.stats("30d", cm.log_returns(read["full-fixture"]))
    assert state == "ok" and span.bars_used == 720
    _, btc_span, _, _ = ctx.stats("30d")
    assert btc_span.bars_used == 717                      # against BTC the two-bar hole removes three returns


def test_window_ends_at_the_newest_btc_bar():
    """L4: BTC's newest bar 3 h before now -> the window ends at its close and holds 720 returns."""
    write_store(btc_skip={SPAN - 1, SPAN - 2, SPAN - 3})
    r = _rows(cm.build_co_movement("1h", "30d", [], None, NOW, universe=universe()))
    assert r["FUL"].span.end == bar_store._iso(END - 3 * H) and r["FUL"].span.bars_used == 720
