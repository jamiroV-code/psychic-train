"""Market-condition fixture for the Pair Trading E2E (Phase 08 Step D1). Runs after the Phase 06 Stage 2a seed.

Uses the series the Phase 03 seed wrote, through the real writers and the real analytics only:
  - `btc-reference` 1h bars for 121 days: the 200-bar average is computable at 1h and 4h; its 91 daily bars leave the
    1d average `not-enough-history`;
  - BCH's two-bar hole (100 bars before the newest) leaves it out of the share above its own 200-bar average;
  - AVAX (USDT) and HBAR (USDC) on the moving `usdt-usd` / `usdc-usd` conversion bars; XMR `identity-unverified`
    and QZX `no-market-data-source` are left out and counted;
  - SUI's newest 21 hourly bars are written again without a trade count, so its source has none in the window
    (`missing`, counted as without trade count); prices and volumes stay as they were;
  - CoinGecko rows 5-7: a global copy, a categories copy, the aggregate price and dated history of QZX and a latest
    price for TRX (a coin with a market, never shown), stored through `coingecko_store` (real DPAPI under Playwright;
    the fake codec under pytest). Off Windows DPAPI is absent: the CoinGecko copies are skipped, never in clear text.
The manifest's BTC 1h figure is worked from the stored native closes and conversion closes with plain arithmetic,
independent of `conditions.py`. The facts the earlier E2E specs read are recomputed after this seed and must be
equal; `check()` names every designed state that did not come out.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pandas as pd

from api.analytics.pair_trading import coingecko_market, conditions, screen
from api.data.pair_trading import (bar_store, coingecko_categories, coingecko_global, coingecko_market_chart,
                                   coingecko_store)
from api.scripts.pair_trading_seed import pair as pair_seed
from api.scripts.pair_trading_seed import screen as screen_seed

H = pd.Timedelta(hours=1)
ON_WINDOWS = os.name == "nt"                          # DPAPI exists only there; elsewhere the CoinGecko copies are skipped
NO_TRADES = "SUI"
NO_MARKET = ("QZX", "quartzine-fixture")
MARKET_COIN = "TRX"


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _strip_trade_count(now) -> int:
    cid = screen_seed.COINS[NO_TRADES][0]
    end = pd.Timestamp(now).floor("1h")
    s = bar_store.read_bars(cid, "1h", end - (conditions.LOOKBACK + 1) * H, end, now=now)
    rows = s.frame[bar_store.COLUMNS].copy()
    rows["trade_count"] = None
    return bar_store.write_bars(cid, s.source_id, s.market.market, "1h", rows.to_dict("records"), now=now)


def _coingecko(now: datetime) -> None:
    at = int(now.timestamp())
    coingecko_store.write(coingecko_global.SOURCE_ID, {
        "total_market_cap": {"usd": 3.1e12}, "total_volume": {"usd": 1.2e11},
        "market_cap_percentage": {"btc": 56.1, "eth": 12.0}, "market_cap_change_percentage_24h_usd": -1.25,
        "active_cryptocurrencies": 17000, "markets": 1300, "updated_at": at - 600}, fetched_at=now)
    coingecko_store.write(coingecko_categories.SOURCE_ID, {"rows": [
        {"id": "layer-1", "name": "Layer 1 (L1)", "market_cap": 2.5e12, "market_cap_change_24h": 0.8,
         "volume_24h": 9e10, "updated_at": _iso(now - timedelta(minutes=10))},
        {"id": "smart-contract-platform", "name": "Smart Contract Platform", "market_cap": 2.2e12,
         "market_cap_change_24h": -0.4, "volume_24h": 8e10, "updated_at": _iso(now - timedelta(minutes=10))}]},
        fetched_at=now)
    ms = int(now.timestamp() * 1000)
    day = 86_400_000
    for cid in (NO_MARKET[1], screen_seed.COINS[MARKET_COIN][0]):
        coingecko_market_chart.store_latest(cid, {"prices": [(ms - 3_600_000, 0.4321)]}, now=now)
    coingecko_market_chart.store_history(NO_MARKET[1], {
        "prices": [(ms - k * day, 0.40 + 0.001 * k) for k in range(1, 31)],
        "market_caps": [], "total_volumes": []}, now=now)


def _btc_by_hand(now) -> dict:
    """BTC 1h against its 200-bar average from the stored closes: native close times the same-hour conversion close,
    the mean of the 200 hours ending at the newest stored bar, the newest close over it."""
    cap = pd.Timestamp(now).floor("1h")
    native = bar_store.read_bars("btc-reference", "1h", cap - 2 * conditions.LENGTH * H, cap, now=now).frame
    end = native["ts_open"].max() + H
    native = native[native["ts_open"] >= end - conditions.LENGTH * H]
    fx = bar_store.read_bars("usdt-usd", "1h", end - conditions.LENGTH * H, end, now=now).frame
    closes = native.merge(fx[["ts_open", "close"]], on="ts_open", suffixes=("", "_fx"))
    usd = [float(a) * float(b) for a, b in zip(closes["close"], closes["close_fx"])]
    if len(usd) != conditions.LENGTH:
        return {"bars": len(usd), "distance_pct": None, "bar_time": _iso(end)}
    average = sum(usd) / len(usd)
    return {"bars": len(usd), "close": usd[-1], "average": average, "distance_pct": (usd[-1] / average - 1) * 100,
            "bar_time": _iso(end)}


def seed(today, facts: dict) -> dict:
    """Extend the fixture; `facts` is the manifest so far. Returns the Phase 08 facts."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    before = pair_seed.guarded(facts)
    screen.clear_cache()
    written = _strip_trade_count(now)
    try:
        _coingecko(now)
        coingecko_seeded = True
    except OSError:
        if ON_WINDOWS:
            raise
        coingecko_seeded = False
    screen.clear_cache()
    after = pair_seed._recompute(today, facts)
    hand = _btc_by_hand(now)
    r = conditions.build_conditions("1h", now)
    btc = {b.interval: b for b in r.btc_vs_average}
    agg = coingecko_market.aggregate_prices(now)
    mk = coingecko_market.market(now)
    return {
        "now": _iso(now), "tf": "1h", "coingecko_seeded": coingecko_seeded, "rewritten_bars": written,
        "guarded_before": before, "guarded_after": after,
        "btc_1h": hand, "short_interval": "1d", "no_trade_count_coin": NO_TRADES,
        "no_market": NO_MARKET[0], "market_coin": MARKET_COIN,
        "analytics": {
            "btc": {i: [b.distance_pct.state, b.distance_pct.value, b.bar_time] for i, b in btc.items()},
            "btc_fx": btc["1h"].distance_pct.prov.fx_source_id if btc["1h"].distance_pct.prov else None,
            "share_left_out": r.share_above_average.coins.left_out_states,
            "dispersion": [r.return_dispersion.value.state, r.return_dispersion.coins.used],
            "co_movement": [r.co_movement.value.state, r.co_movement.pair_count],
            "without_trade_count": r.relative_trade_count.without_trade_count,
            "aggregate": [[c.symbol, c.price_usd.state, c.price_usd.value] for c in agg.coins],
            "global": [mk.global_figures.markets.state, mk.global_figures.markets.value],
            "categories": len(mk.categories),
        },
    }


def check(facts: dict) -> list[str]:
    a = facts.get("analytics", {})
    btc = a.get("btc", {})
    hand = facts.get("btc_1h", {})
    one = btc.get("1h", [None, None, None])
    want = {
        "guarded earlier facts unchanged": facts.get("guarded_before") == facts.get("guarded_after"),
        "BTC 1h average equal to the hand figure": one[0] == "ok" and hand.get("distance_pct") is not None
                                                   and abs(one[1] - hand["distance_pct"]) < 1e-9
                                                   and one[2] == hand.get("bar_time"),
        "BTC 4h average computable": btc.get("4h", [None])[0] == "ok",
        "short interval reads not-enough-history": btc.get(facts.get("short_interval"), [None])[0]
                                                   == "not-enough-history",
        "BTC converted to USD": a.get("btc_fx") is not None,
        "a coin left out by a gap": a.get("share_left_out", {}).get("unavailable-input", 0) >= 1,
        "identity-unverified and no-market coins counted": {"identity-unverified", "no-market-data-source"}
                                                            <= set(a.get("share_left_out", {})),
        "cross-coin numbers": a.get("dispersion", [None])[0] == "ok" and a.get("co_movement", [None])[0] == "ok",
        "a coin without trade count": (a.get("without_trade_count") or 0) >= 1,
    }
    if facts.get("coingecko_seeded", True):
        agg = a.get("aggregate", [])
        want.update({
            "aggregate price for the no-market coin only": [x[1] for x in agg if x[0] == facts.get("no_market")]
                                                           == ["ok"] and facts.get("market_coin") not in
                                                           [x[0] for x in agg],
            "CoinGecko global and categories": a.get("global", [None])[0] == "ok" and a.get("categories") == 2,
        })
    return [name for name, ok in want.items() if not ok]
