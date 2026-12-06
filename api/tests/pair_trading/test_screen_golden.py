"""Screen golden values (Phase 03 Step B6/B7; contracts REF 8.4, 8.6). Every expected value is the hand fraction in
its comment, worked from the fixture's prices, never the output of the code under test.

Fixture: 1h bars from 2026-11-01 00:00 to the bar opening 2026-11-18 11:00 (closing 12:00), `now` 12:30 UTC.
AAA quoted in USD, BBB in USDT, CCC in USDC, BTC (the `btc-reference` series, read from `bitcoin`) in USDT.
USDT/USD and USDC/USD conversion bars differ from 1 and move every hour.
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone

import pandas as pd
import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import bar_store
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, _m, install

NOW = datetime(2026, 11, 18, 12, 30, tzinfo=timezone.utc)
START = pd.Timestamp("2026-11-01T00:00", tz="UTC")
N = 17 * 24 + 12                                   # bars opening 1 Nov 00:00 .. 18 Nov 11:00
H = pd.Timedelta(hours=1)


def T(s: str) -> pd.Timestamp:
    return pd.Timestamp(s, tz="UTC")


DAY, WEEK, MONTH, BARS6, CUSTOM = (T("2026-11-18T00:00"), T("2026-11-16T00:00"), T("2026-11-01T00:00"),
                                   T("2026-11-18T06:00"), T("2026-11-17T10:00"))
LAST = START + (N - 1) * H

# Native anchor-bar opens and the last close (B6 table).
OPENS = {
    "aaa-fixture": {DAY: 20.0},
    "bbb-fixture": {DAY: 100.0, WEEK: 80.0, MONTH: 60.0, BARS6: 110.0, CUSTOM: 90.0},
    "ccc-fixture": {DAY: 50.0},
    "bitcoin": {DAY: 50000.0, WEEK: 48000.0, MONTH: 40000.0, BARS6: 51000.0, CUSTOM: 49000.0},
}
LAST_CLOSE = {"aaa-fixture": 22.0, "bbb-fixture": 120.0, "ccc-fixture": 45.0, "bitcoin": 52000.0}
FILLER = {"aaa-fixture": 21.0, "bbb-fixture": 95.0, "ccc-fixture": 48.0, "bitcoin": 50500.0}
FX_OPENS = {"usdt-usd": {DAY: 1.000, WEEK: 1.002, MONTH: 0.998, BARS6: 1.001, CUSTOM: 1.000},
            "usdc-usd": {DAY: 1.000}}
FX_LAST_CLOSE = {"usdt-usd": 0.999, "usdc-usd": 1.001}
SERIES = {"aaa-fixture": ("binance-spot", "AAAUSD", "USD"), "bbb-fixture": ("binance-spot", "BBBUSDT", "USDT"),
          "ccc-fixture": ("bybit-spot", "CCCUSDC", "USDC"), "bitcoin": ("binance-spot", "BTCUSDT", "USDT"),
          "usdt-usd": ("bitstamp-spot", "usdtusd", "USD"), "usdc-usd": ("bitstamp-spot", "usdcusd", "USD")}
SYMBOLS = {"bitcoin": "BTC", "aaa-fixture": "AAA", "bbb-fixture": "BBB", "ccc-fixture": "CCC"}


def registry(extra: dict | None = None) -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"] = {"bitcoin": {"symbol": "BTC", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "BTCUSDT", "USDT")]}}
    for cid in ("aaa-fixture", "bbb-fixture", "ccc-fixture"):
        sid, market, quote = SERIES[cid]
        reg["coins"][cid] = {"symbol": SYMBOLS[cid], "alt_ids": [], "lineage": [], "markets": [
            _m(sid, market, quote)]}
    reg["coins"].update(extra or {})
    return reg


def rows(cid: str, opens: dict, last_close: float | None, filler: float, *, n: int = N, start=START,
         skip=(), fx: bool = False) -> list[dict]:
    sid, market, quote = SERIES.get(cid, ("binance-spot", cid.upper(), "USD"))
    out = []
    for i in range(n):
        if i in skip:
            continue
        t = start + i * H
        k = 0.0001 if fx else 0.001                 # filler opens sit below `filler`, filler closes above it
        o = opens.get(t, filler * (1 - k * ((i % 7) + 1)))
        c = last_close if (i == n - 1 and last_close is not None) else filler * (1 + k * ((i % 11) + 1))
        out.append({"ts_open": t, "open": o, "high": max(o, c), "low": min(o, c), "close": c, "volume_base": 1.0,
                    "volume_quote": c, "trade_count": 1, "taker_buy_base": 0.5, "source_id": sid, "market": market,
                    "quote": quote, "fetched_at": NOW})
    return out


def write(cid: str, data: list[dict], series: tuple | None = None) -> None:
    sid, market, _ = series or SERIES[cid]
    folder = cid
    bar_store.write_bars(folder, sid, market, "1h", data, now=NOW)


def write_fixture(*, skip: dict | None = None) -> None:
    skip = skip or {}
    for cid in OPENS:
        write(cid, rows(cid, OPENS[cid], LAST_CLOSE[cid], FILLER[cid], skip=skip.get(cid, ())))
    for ref in FX_OPENS:
        write(ref, rows(ref, FX_OPENS[ref], FX_LAST_CLOSE[ref], 1.0, fx=True, skip=skip.get(ref, ())))


def universe(cids=("bitcoin", "aaa-fixture", "bbb-fixture", "ccc-fixture"), symbols=None) -> PairUniverse:
    symbols = {**SYMBOLS, **(symbols or {})}
    return PairUniverse(reason="snapshot", as_of="2026-11-16",
                        coins=[UniverseRow(symbol=symbols[c], coin_id=c, name=None, market_cap_rank=i + 1)
                               for i, c in enumerate(cids)], memberships=None)


@pytest.fixture(autouse=True)
def _fixture(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    write_fixture()
    yield
    screen.clear_cache()


def last(resp, cid):
    line = next(x for x in resp.lines if x.coin_id == cid)
    vals = [v for v in line.values if v is not None]
    return line, vals[-1]


# (anchor, coin, usd, btc) with hand fractions
GOLDEN = [
    ("day", "aaa-fixture", 22 / 20 - 1, (22 / 20) / (52000 * 0.999 / 50000) - 1),
    ("day", "bbb-fixture", 120 * 0.999 / (100 * 1.000) - 1, (120 / 100) / (52000 / 50000) - 1),
    ("day", "ccc-fixture", 45 * 1.001 / (50 * 1.000) - 1, (45 * 1.001 / 50) / (52000 * 0.999 / 50000) - 1),
    ("day", "bitcoin", 52000 * 0.999 / (50000 * 1.000) - 1, None),
    ("week", "bbb-fixture", 120 * 0.999 / (80 * 1.002) - 1, (120 / 80) / (52000 / 48000) - 1),
    ("week", "bitcoin", 52000 * 0.999 / (48000 * 1.002) - 1, None),
    ("month", "bbb-fixture", 120 * 0.999 / (60 * 0.998) - 1, (120 / 60) / (52000 / 40000) - 1),
    ("month", "bitcoin", 52000 * 0.999 / (40000 * 0.998) - 1, None),
    ("bars:6", "bbb-fixture", 120 * 0.999 / (110 * 1.001) - 1, (120 / 110) / (52000 / 51000) - 1),
    ("bars:6", "bitcoin", 52000 * 0.999 / (51000 * 1.001) - 1, None),
    ("2026-11-17T09:20:00Z", "bbb-fixture", 120 * 0.999 / (90 * 1.000) - 1, (120 / 90) / (52000 / 49000) - 1),
    ("2026-11-17T09:20:00Z", "bitcoin", 52000 * 0.999 / (49000 * 1.000) - 1, None),
]


@pytest.mark.parametrize("anchor,cid,usd,btc", GOLDEN, ids=[f"{a}-{c}" for a, c, _, _ in GOLDEN])
def test_golden_returns_usd_and_btc_three_quotes(anchor, cid, usd, btc):
    u = screen.build_screen(anchor, "1h", "usd", [], NOW, universe=universe())
    line, v = last(u, cid)
    assert line.state == "ok" and v == pytest.approx(usd, rel=1e-12, abs=1e-12)
    assert line.values[0] == 0 and u.times[0] == u.anchor_resolved.instant
    assert u.times[-1] == "2026-11-18T12:00:00Z"
    if btc is not None:
        b = screen.build_screen(anchor, "1h", "btc", [], NOW, universe=universe())
        line, v = last(b, cid)
        assert line.state == "ok" and v == pytest.approx(btc, rel=1e-12, abs=1e-12)
        assert line.values[0] == 0


@pytest.mark.parametrize("anchor", ["day", "week", "month", "bars:6", "2026-11-17T09:20:00Z"])
def test_every_same_period_line_is_zero_at_the_anchor(anchor):
    for mode in ("usd", "btc"):
        r = screen.build_screen(anchor, "1h", mode, [], NOW, universe=universe())
        for line in r.lines:
            if line.state == "ok":
                assert line.values[0] == 0, (anchor, mode, line.coin_id)


def test_hand_values_as_percentages():
    """The B6 table, rounded for reading."""
    u = screen.build_screen("day", "1h", "usd", [], NOW, universe=universe())
    b = screen.build_screen("day", "1h", "btc", [], NOW, universe=universe())
    assert round(last(u, "aaa-fixture")[1] * 100, 3) == 10.000 and round(last(b, "aaa-fixture")[1] * 100, 3) == 5.875
    assert round(last(u, "bbb-fixture")[1] * 100, 3) == 19.880 and round(last(b, "bbb-fixture")[1] * 100, 3) == 15.385
    assert round(last(u, "ccc-fixture")[1] * 100, 3) == -9.910 and round(last(b, "ccc-fixture")[1] * 100, 3) == -13.288
    assert round(last(u, "bitcoin")[1] * 100, 3) == 3.896


def test_no_peg_unconverted_values_are_not_returned():
    u = screen.build_screen("day", "1h", "usd", [], NOW, universe=universe())
    b = screen.build_screen("day", "1h", "btc", [], NOW, universe=universe())
    assert last(u, "bbb-fixture")[1] != pytest.approx(120 / 100 - 1, abs=1e-6)               # +20.000% unconverted
    assert last(b, "ccc-fixture")[1] != pytest.approx((45 / 50) / (52000 / 50000) - 1, abs=1e-6)   # -13.462%


def test_same_quote_shortcut_equals_the_converted_path():
    """BBB and BTC share USDT: native ratio == fully converted ratio on this moving-rate fixture (every bar)."""
    b = screen.build_screen("week", "1h", "btc", [], NOW, universe=universe())
    line = next(x for x in b.lines if x.coin_id == "bbb-fixture")
    rb = bar_store.read_usd_bars("bbb-fixture", "1h", WEEK, LAST + H, now=NOW).frame.set_index("ts_open")
    rt = bar_store.read_usd_bars("bitcoin", "1h", WEEK, LAST + H, now=NOW).frame.set_index("ts_open")
    p0c, p0b = rb.loc[WEEK, "open_usd"], rt.loc[WEEK, "open_usd"]
    for i, t in enumerate(b.times[1:], 1):
        ts = pd.Timestamp(t) - H
        conv = (rb.loc[ts, "close_usd"] / p0c) / (rt.loc[ts, "close_usd"] / p0b) - 1
        assert line.values[i] == pytest.approx(conv, rel=1e-9, abs=1e-12)


def test_btc_line_is_flagged_and_zero_in_btc_mode():
    b = screen.build_screen("week", "1h", "btc", [], NOW, universe=universe())
    btc = next(x for x in b.lines if x.coin_id == "bitcoin")
    assert btc.is_btc_reference and all(v == 0 for v in btc.values)
    assert [x.coin_id for x in b.lines if x.is_btc_reference] == ["bitcoin"]
