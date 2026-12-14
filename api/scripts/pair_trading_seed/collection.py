"""Collection fixture for the Pair Trading E2E (Phase 02 Step H1). Runs after the universe seed.

Writes through the real writers into the guarded cache root and the `PAIR_TRADING_*_PATH` overrides:
  - `references` rows (`usdt-usd`, `usdc-usd` on `kraken-spot`, `btc-reference` on `binance-spot`) and the
    `kraken-spot` approval in the fixture source file;
  - bars at 1m, 15m, 1h and 1d for the fixture coins quoted in USD (MNT), USDT (SHIB) and USDC (PEPE) and for the
    BTC reference series; SHIB's 1m series has a two-bar gap; POL has a verified market and no bars;
  - conversion series for USDT and USDC that differ from 1 and move, with one missing 1m USDT conversion bar;
  - a ledger state (grants and a halted host) and a collector heartbeat.
`check(facts)` names every designed state that did not come out, read back through the real `/collection` analytics
and `read_usd_bars`.
"""
from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta, timezone

from api.analytics.pair_trading import collection as collection_analytics
from api.data import cache
from api.data.pair_trading import bar_store, budget, collector_heartbeat, identity, sources

STEP = {"1m": 60, "15m": 900, "1h": 3600, "1d": 86400}
BARS = 12
SERIES = {  # coin or reference id -> (source_id, market, quote, base price, step per bar)
    "mantle": ("bybit-linear", "MNTUSD", "USD", 0.80, 0.001),
    "shiba-inu": ("binance-usdm", "1000SHIBUSDT", "USDT", 0.0125, 0.0001),
    "pepe": ("hyperliquid-perp", "kPEPE", "USDC", 0.0098, -0.0001),
    "btc-reference": ("binance-spot", "BTCUSDT", "USDT", 91000.0, 25.0),
    "usdt-usd": ("kraken-spot", "USDTUSD", "USD", 0.9991, 0.0001),
    "usdc-usd": ("kraken-spot", "USDCUSD", "USD", 1.0004, -0.0001),
}
GAP_COIN, GAP_SKIP = "shiba-inu", {5, 6}           # a two-bar hole in SHIB's 1m series
NO_BARS_COIN = "polygon-ecosystem-token"
MISSING_FX = ("usdt-usd", 7)                        # 1m USDT conversion bar index 7 is missing


def _ev(ref: str) -> dict:
    return {"method": "venue-field", "ref": f"E2E fixture: {ref}", "checked_at": "2026-11-20"}


def _ref_row(source_id: str, market: str, quote: str) -> dict:
    return {"source_id": source_id, "market": market, "kind": "spot", "quote": quote, "multiplier": 1,
            "status": "verified", "evidence": _ev("conversion market"),
            "listing_start": {"date": None, "at": None, "basis": "unknown"}, "valid_from": None, "valid_to": None}


def _registries() -> None:
    doc = json.loads(sources.path().read_text(encoding="utf-8"))
    for r in doc["sources"]:
        if r["id"] == "kraken-spot":
            r["approval"] = {"status": "approved", "date": "2026-11-20",
                             "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False},
                             "record_ref": "E2E fixture only (never the committed file)"}
    cache._atomic_write_json(doc, sources.path())
    reg = json.loads(identity.path().read_text(encoding="utf-8"))
    reg["references"] = {
        "usdt-usd": {"symbol": "USDT", "alt_ids": [], "lineage": [], "markets": [_ref_row("kraken-spot", "USDTUSD", "USD")]},
        "usdc-usd": {"symbol": "USDC", "alt_ids": [], "lineage": [], "markets": [_ref_row("kraken-spot", "USDCUSD", "USD")]},
        "btc-reference": {"symbol": "BTC", "alt_ids": [], "lineage": [],
                          "markets": [_ref_row("binance-spot", "BTCUSDT", "USDT")]},
    }
    cache._atomic_write_json(reg, identity.path())
    sources.load()
    identity.load_registry(overlay=False)


def _rows(cid: str, interval: str, now: datetime) -> list[dict]:
    sid, market, quote, base, inc = SERIES[cid]
    step = STEP[interval]
    end = int(now.timestamp()) // step * step                 # the newest completed bar opens at end - step
    out = []
    for i in range(BARS):
        if cid == GAP_COIN and interval == "1m" and i in GAP_SKIP:
            continue
        if (cid, i) == MISSING_FX and interval == "1m":
            continue
        o = base + inc * i
        out.append({"ts_open": datetime.fromtimestamp(end - (BARS - i) * step, timezone.utc), "open": o,
                    "high": max(o, o + inc), "low": min(o, o + inc), "close": o + inc, "volume_base": 1000.0 + i,
                    "volume_quote": (1000.0 + i) * o, "trade_count": 10 + i, "taker_buy_base": 400.0,
                    "source_id": sid, "market": market, "quote": quote, "fetched_at": now})
    return out


def seed(today: date) -> dict:
    now = datetime.combine(today, time(12, 0), tzinfo=timezone.utc)
    _registries()
    for cid, (sid, market, _q, _b, _i) in SERIES.items():
        for interval in bar_store.FETCHED:
            bar_store.write_bars(cid, sid, market, interval, _rows(cid, interval, now), now=now)
    at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    # No `sources.record_status` here: the Phase 01 fixture's source states ("not collected yet") stay as designed.
    seed_clock = lambda: now.timestamp() - 30                                      # noqa: E731 - the seed's own clock
    budget.acquire("api.binance.com", 24, caller="e2e-seed", timeout_s=0, clock=seed_clock)
    budget.report("api.bybit.com", used_weight_header=None, status=403, clock=seed_clock)   # a halted host
    collector_heartbeat.beat(now - timedelta(seconds=30), started_at=now - timedelta(hours=1),
                             sweep={"1m": at})
    collector_heartbeat.mark_stopped(now)
    resp = collection_analytics.build_collection(now)
    usd = {}
    for cid in ("mantle", "shiba-inu", "pepe"):
        s = bar_store.read_usd_bars(cid, "1m", now - timedelta(hours=1), now, now=now)
        usd[cid] = {"quote": s.market.quote if s.market else None, "bars": len(s.frame),
                    "states": sorted(set(s.frame["usd_state"])) if len(s.frame) else [],
                    "fx_source_id": s.prov.fx_source_id if s.prov else None, "gaps": len(s.gaps)}
    return {
        "now": at,
        "sources": {s.source_id: {iv.interval: {"covered": iv.covered, "last_bar": iv.last_bar.state,
                                                "gaps": iv.gap_count.value} for iv in s.intervals}
                    for s in resp.bar_sources},
        "conversion": {c.quote: {"source_id": c.source_id,
                                 "intervals": {iv.interval: iv.gap_count.value for iv in c.intervals}}
                       for c in resp.conversion},
        "budget": {h.host: {"used": h.used, "halted": h.halted_until is not None} for h in resp.budget},
        "collector": resp.collector.state,
        "usd": usd,
        "no_bars_coin": bar_store.read_bars(NO_BARS_COIN, "1m", now - timedelta(hours=1), now, now=now).state,
        "btc_reference": len(bar_store.read_bars("btc-reference", "1h", now - timedelta(days=1), now, now=now).frame),
    }


def check(facts: dict) -> list[str]:
    usd = facts.get("usd", {})
    src = facts.get("sources", {})
    conv = facts.get("conversion", {})
    want = {
        "USD-quoted coin read with factor 1": usd.get("mantle", {}).get("quote") == "USD"
                                              and usd["mantle"].get("fx_source_id") is None,
        "USDT-quoted coin converted": usd.get("shiba-inu", {}).get("fx_source_id") == "kraken-spot",
        "USDC-quoted coin converted": usd.get("pepe", {}).get("fx_source_id") == "kraken-spot"
                                      and usd["pepe"].get("states") == ["ok"],
        "missing conversion bar": "conversion-unavailable" in usd.get("shiba-inu", {}).get("states", []),
        "two-bar gap": (src.get("binance-usdm", {}).get("1m", {}).get("gaps") or 0) >= 1
                       and usd.get("shiba-inu", {}).get("gaps") == 1,
        "verified coin without bars": facts.get("no_bars_coin") == "not-collected-yet",
        "conversion series for USDT and USDC": all(conv.get(q, {}).get("source_id") == "kraken-spot"
                                                   for q in ("USDT", "USDC")),
        "BTC reference series": facts.get("btc_reference", 0) > 0,
        "ledger use": facts.get("budget", {}).get("api.binance.com", {}).get("used", 0) > 0,
        "halted host": facts.get("budget", {}).get("api.bybit.com", {}).get("halted") is True,
        "collector heartbeat": facts.get("collector") == "not-running",
        "all four intervals": all(src.get("binance-usdm", {}).get(iv, {}).get("covered") == 1
                                  for iv in bar_store.FETCHED),
    }
    return [name for name, ok in want.items() if not ok]
