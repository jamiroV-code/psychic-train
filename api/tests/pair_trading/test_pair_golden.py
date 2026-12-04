"""Pair figures, both REF 8.5 worked checks (Phase 04 Step A4; P04-1, P04-3, P04-5), written into an isolated store
with the real writers and read back through `pair.build_pair`. Expected values are hand-worked fractions."""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from api.analytics.pair_trading import pair, screen
from api.analytics.pair_trading.anchors import AnchorError
from api.data.pair_trading import bar_store
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, _m, install

NOW = datetime(2026, 11, 19, 12, 30, tzinfo=timezone.utc)
ANCHOR = "2026-11-19T00:00Z"
T0 = pd.Timestamp("2026-11-19T00:00", tz="UTC")
H = timedelta(hours=1)
N_BARS = 12                                        # bars opening 00:00 .. 11:00, newest close 12:00

COINS = {  # coin id -> (symbol, source, market, quote)
    "long-usdt": ("LGT", "binance-spot", "LGTUSDT", "USDT"),
    "short-usdt": ("SHT", "binance-spot", "SHTUSDT", "USDT"),
    "short-usdc": ("SHC", "bybit-spot", "SHCUSDC", "USDC"),
    "long-usd": ("LGD", "binance-spot", "LGDUSD", "USD"),
    "short-usd": ("SHD", "binance-spot", "SHDUSD", "USD"),
}


def registry(extra: dict | None = None) -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"] = {cid: {"symbol": s, "alt_ids": [], "lineage": [], "markets": [_m(src, mkt, q)]}
                    for cid, (s, src, mkt, q) in COINS.items()}
    reg["coins"].update(extra or {})
    return reg


def universe(extra: tuple[tuple[str, str], ...] = ()) -> PairUniverse:
    items = [(cid, v[0]) for cid, v in COINS.items()] + list(extra)
    return PairUniverse(reason="snapshot", as_of="2026-11-16", memberships=None,
                        coins=[UniverseRow(symbol=s, coin_id=c, name=None, market_cap_rank=i + 1)
                               for i, (c, s) in enumerate(items)])


def write(cid: str, ohlc: dict[int, tuple[float, float]], *, interval="1h", t0=T0, coin=None) -> None:
    """Bars of `cid` at grid index -> (open, close)."""
    _, src, mkt, q = coin or COINS[cid]
    step = timedelta(seconds=bar_store.STEP_S[interval])
    bar_store.write_bars(cid, src, mkt, interval, [
        {"ts_open": t0 + i * step, "open": o, "high": max(o, c), "low": min(o, c), "close": c, "volume_base": 10.0,
         "volume_quote": 10.0 * c, "trade_count": 1, "taker_buy_base": 4.0, "source_id": src, "market": mkt,
         "quote": q, "fetched_at": NOW} for i, (o, c) in sorted(ohlc.items())], now=NOW)


def write_fx(ref: str, rates: dict[int, tuple[float, float]] | None = None, *, skip=(), n=N_BARS, interval="1h",
             t0=T0) -> None:
    market = ref.replace("-", "")
    step = timedelta(seconds=bar_store.STEP_S[interval])
    rates = rates or {}
    bar_store.write_bars(ref, "bitstamp-spot", market, interval, [
        {"ts_open": t0 + i * step, "open": rates.get(i, (1.0, 1.0))[0], "high": 1.01, "low": 0.99,
         "close": rates.get(i, (1.0, 1.0))[1], "volume_base": 1.0, "volume_quote": 1.0, "trade_count": 1,
         "taker_buy_base": None, "source_id": "bitstamp-spot", "market": market, "quote": "USD", "fetched_at": NOW}
        for i in range(n) if i not in skip], now=NOW)


def path(first_open: float, last_close: float, n=N_BARS) -> dict[int, tuple[float, float]]:
    """Bars from `first_open` (open of bar 0) to `last_close` (close of the last bar) in equal steps."""
    d = (last_close - first_open) / n
    return {i: (first_open + i * d, first_open + (i + 1) * d) for i in range(n)}


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    yield
    screen.clear_cache()


def build(long, short, wl=0.5, n=1000.0, anchor=ANCHOR, tf="1h", now=NOW, pu=None):
    return pair.build_pair(long, short, anchor, tf, wl, n, now, universe=pu or universe())


def test_ratio_golden_one_and_two_quotes():
    # One quote: L 100 -> 120, S 50 -> 45, both USDT, USDT/USD constant 1.
    write("long-usdt", path(100, 120))
    write("short-usdt", path(50, 45))
    write_fx("usdt-usd")
    r = build("LGT", "SHT")
    assert r.long_change.value == pytest.approx(0.2)                # 120/100 - 1
    assert r.short_change.value == pytest.approx(-0.1)              # 45/50 - 1
    assert r.ratio.values[0] == pytest.approx(2.0)                  # R_0 = 100/50
    assert r.ratio.values[-1] == pytest.approx(8 / 3)               # 120/45
    assert r.ratio_change.value == pytest.approx(1 / 3)             # (8/3)/2 - 1
    assert r.fixed_amount_result_fraction.value == pytest.approx(0.15)   # 0.5*0.2 - 0.5*(-0.1)
    assert r.fixed_amount_result_usd.value == pytest.approx(150.0)
    r7 = build("LGT", "SHT", wl=0.7)
    assert r7.fixed_amount_result_fraction.value == pytest.approx(0.17)  # 0.7*0.2 + 0.3*0.1
    assert r7.fixed_amount_result_usd.value == pytest.approx(170.0)
    assert len({r.ratio_change.value, r.fixed_amount_result_fraction.value, r.long_change.value}) == 3
    assert r.fixed_amount_label_key == "before-costs"
    assert r.wl == 0.5 and r.n == 1000.0


def _two_quotes():
    # L USDT 100 -> 120 with USDT/USD 1.000 -> 0.999; S USDC 50 -> 45 with USDC/USD 1.000 -> 1.001.
    write("long-usdt", path(100, 120))
    write("short-usdc", path(50, 45))
    write_fx("usdt-usd", {N_BARS - 1: (1.0, 0.999)})
    write_fx("usdc-usd", {N_BARS - 1: (1.0, 1.001)})


def test_two_quotes_are_converted_and_unconverted_figures_are_not_returned():
    _two_quotes()
    r = build("LGT", "SHC")
    assert r.long_change.value == pytest.approx(497 / 2500)         # 119.88/100 - 1
    assert r.short_change.value == pytest.approx(-991 / 10000)      # 45.045/50 - 1
    assert r.ratio.values[-1] == pytest.approx(119.88 / 45.045)     # 2.661339
    assert r.ratio_change.value == pytest.approx((119.88 / 45.045) / 2 - 1)    # +33.0669%
    assert r.fixed_amount_result_fraction.value == pytest.approx(2979 / 20000)  # +14.895%
    assert r.fixed_amount_result_usd.value == pytest.approx(148.95)
    r7 = build("LGT", "SHC", wl=0.7)
    assert r7.fixed_amount_result_fraction.value == pytest.approx(16889 / 100000)
    assert r7.fixed_amount_result_usd.value == pytest.approx(168.89)
    r3 = build("LGT", "SHC", wl=0.3)
    assert r3.fixed_amount_result_fraction.value == pytest.approx(12901 / 100000)  # 0.3*497/2500 - 0.7*(-991/10000)
    for unconverted in (1 / 3, 0.15, 0.17):
        assert unconverted != pytest.approx(r.ratio_change.value)
        assert unconverted != pytest.approx(r.fixed_amount_result_fraction.value)
        assert unconverted != pytest.approx(r7.fixed_amount_result_fraction.value)
    big = build("LGT", "SHC", n=2500.0)
    assert big.fixed_amount_result_usd.value == pytest.approx(372.375)
    assert big.fixed_amount_result_fraction.value == pytest.approx(r.fixed_amount_result_fraction.value)
    assert len({round(r.ratio_change.value, 9), round(r.fixed_amount_result_fraction.value, 9),
                round(r.long_change.value, 9)}) == 3
    assert r.legs.long.fx_source_id == "bitstamp-spot" and r.legs.short.quote == "USDC"


def test_shared_moving_rate_gives_the_same_ratio_by_both_paths():
    write("long-usdt", path(100, 120))
    write("short-usdt", path(50, 45))
    write_fx("usdt-usd", {i: (1 + 0.001 * i, 1 + 0.001 * (i + 1)) for i in range(N_BARS)})
    r = build("LGT", "SHT")
    assert r.ratio_change.value == pytest.approx(1 / 3)             # native path: the rate cancels
    # converted path by hand: (120*1.012)/(45*1.012) over (100*1)/(50*1)
    assert ((120 * 1.012) / (45 * 1.012)) / 2 - 1 == pytest.approx(r.ratio_change.value)
    assert r.long_change.value == pytest.approx(120 * 1.012 / 100 - 1)     # legs use converted prices
    assert r.short_change.value == pytest.approx(45 * 1.012 / 50 - 1)


@pytest.mark.parametrize("wl", [0.05, 0.95])
def test_split_bounds_accepted(wl):
    write("long-usdt", path(100, 120))
    write("short-usdt", path(50, 45))
    write_fx("usdt-usd")
    assert build("LGT", "SHT", wl=wl).wl == wl
    assert build("LGT", "SHT", n=0.01).fixed_amount_result_usd.value == pytest.approx(0.01 * 0.15)


@pytest.mark.parametrize("wl,n", [(0.0, 1000.0), (1.0, 1000.0), (float("nan"), 1000.0), (0.5, 0.0), (0.5, -5.0),
                                  (0.5, float("inf")), (0.5, float("nan"))])
def test_split_and_amount_refused(wl, n):
    with pytest.raises(AnchorError) as e:
        build("LGT", "SHT", wl=wl, n=n)
    assert e.value.kind == "bad"


def test_equal_legs_refused():
    with pytest.raises(AnchorError):
        build("LGT", "LGT")


def test_unknown_leg_is_refused():
    with pytest.raises(pair.LegNotFound):
        build("LGT", "NOPE")
