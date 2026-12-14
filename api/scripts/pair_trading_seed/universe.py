"""Universe and identity fixture for the Pair Trading E2E (Phase 01, decision D-4).

Writes, through the real writers, a universe snapshot into the (guarded) cache root and a fixture identity and
source registry at the `PAIR_TRADING_*_PATH` overrides, then runs the real `/universe` analytics. `check(facts)`
returns every designed state that did not come out; the runner exits non-zero on any.

Fixture coins are chosen so the real `discovery.json` class rules keep them (volume > 0, no stablecoin) and the
real `attention_narratives.json` gives two visible narratives plus one Unassigned coin. None collides with the
screener watchlist, the narrative perps or the pairs fixture symbols. Names and labels follow the wording rule
(no verdict word as a substring).
"""
from __future__ import annotations

import json
from datetime import date, datetime, time, timezone

from api.analytics.pair_trading import universe as universe_analytics
from api.data import cache
from api.data.attention import universe_store
from api.data.pair_trading import identity, sources

APPROVED_BAR_SOURCES = ("binance-usdm", "binance-spot", "bybit-linear", "hyperliquid-perp")

ROWS = [
    {"id": "shiba-inu", "symbol": "SHIB", "name": "Shiba Inu", "market_cap": 9e9, "volume_24h": 3e8, "rank": 11},
    {"id": "pepe", "symbol": "PEPE", "name": "Pepe", "market_cap": 7e9, "volume_24h": 2e8, "rank": 14},
    {"id": "mantle", "symbol": "MNT", "name": "Mantle", "market_cap": 6e9, "volume_24h": 1e8, "rank": 15},
    {"id": "polygon-ecosystem-token", "symbol": "POL", "name": "POL (ex-MATIC)", "market_cap": 5e9,
     "volume_24h": 1e8, "rank": 17},
    {"id": "pump-fun", "symbol": "PUMP", "name": "Pump.fun", "market_cap": 4e9, "volume_24h": 1e8, "rank": 19},
    {"id": "blockstack", "symbol": "STX", "name": "Stacks", "market_cap": 3e9, "volume_24h": 5e7, "rank": 21},
    {"id": "sky", "symbol": "SKY", "name": "Sky", "market_cap": 2.5e9, "volume_24h": 5e7, "rank": 22},
    {"id": "quartzine-fixture", "symbol": "QZX", "name": "Quartzine", "market_cap": 2e9, "volume_24h": 4e7,
     "rank": 25},
]
DESIGNED = {"verified": "SHIB", "unverified": "PUMP", "legacy": "POL", "thousand_unit": "SHIB", "no_market": "QZX",
            "unassigned": "QZX", "redenomination": "SKY", "quote_usd": "MNT", "quote_usdt": "SHIB",
            "quote_usdc": "PEPE"}
NARRATIVE = "memecoins"


def _ev(method: str, ref: str) -> dict:
    return {"method": method, "ref": f"E2E fixture: {ref}", "checked_at": "2026-11-17"}


def _mk(source_id, market, kind, quote, status, *, mult=1, ev=None, valid_to=None, listing=None) -> dict:
    return {"source_id": source_id, "market": market, "kind": kind, "quote": quote, "multiplier": mult,
            "status": status, "evidence": ev or _ev("venue-field", "venue instrument list"),
            "listing_start": listing or {"date": None, "at": None, "basis": "unknown"},
            "valid_from": None, "valid_to": valid_to}


def registry() -> dict:
    return {"as_of": "2026-11-17", "status": "proposed", "references": {}, "coins": {
        "shiba-inu": {"symbol": "SHIB", "alt_ids": [], "lineage": [], "markets": [
            _mk("binance-usdm", "1000SHIBUSDT", "perp", "USDT", "verified", mult=1000,
                ev=_ev("venue-field", "contract size 1000"))]},
        "pepe": {"symbol": "PEPE", "alt_ids": [], "lineage": [], "markets": [
            _mk("hyperliquid-perp", "kPEPE", "perp", "USDC", "verified", mult=1000,
                ev=_ev("venue-field", "thousand-unit market"))]},
        "mantle": {"symbol": "MNT", "alt_ids": [], "lineage": [], "markets": [
            _mk("bybit-linear", "MNTUSD", "perp", "USD", "verified")]},
        "polygon-ecosystem-token": {"symbol": "POL", "alt_ids": ["matic-network"], "markets": [
            _mk("binance-spot", "POLUSDT", "spot", "USDT", "verified",
                ev=_ev("venue-announcement", "swap notice"),
                listing={"date": "2024-09-13", "at": "2024-09-13T10:00:00Z", "basis": "venue-announcement"}),
            _mk("binance-usdm", "MATICUSDT", "perp", "USDT", "legacy", valid_to="2024-09-10",
                ev=_ev("venue-announcement", "swap notice"))],
            "lineage": [{"prior_symbol": "MATIC", "change": "rename", "ratio": None, "effective_date": "2024-09-10",
                         "evidence": {"ref": "E2E fixture: swap notice"}}]},
        "pump-fun": {"symbol": "PUMP", "alt_ids": [], "lineage": [], "markets": [
            _mk("bybit-linear", "PUMPFUNUSDT", "perp", "USDT", "verified",
                ev=_ev("third-party-mapping", "mapping names pump-fun")),
            _mk("binance-usdm", "PUMPUSDT", "perp", "USDT", "unverified",
                ev=_ev("venue-field", "same ticker, mapping disputed"))]},
        "sky": {"symbol": "SKY", "alt_ids": [], "markets": [], "lineage": [
            {"prior_symbol": "MKR", "change": "redenomination", "ratio": None, "effective_date": None,
             "evidence": {"ref": "E2E fixture: redenomination notice"}}]},
    }}


def _sources_doc() -> dict:
    doc = json.loads(sources.DEFAULT_PATH.read_text(encoding="utf-8"))
    for r in doc["sources"]:
        if r["id"] in APPROVED_BAR_SOURCES:
            r["approval"] = {"status": "approved", "date": "2026-11-17",
                             "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False},
                             "record_ref": "E2E fixture only (never the committed file)"}
    return doc


def seed(today: date) -> dict:
    """Write the fixture and return the manifest facts read back through the real analytics."""
    universe_store.write_snapshot(today.isoformat(), ROWS)
    for doc, p in ((_sources_doc(), sources.path()), (registry(), identity.path())):
        p.parent.mkdir(parents=True, exist_ok=True)
        cache._atomic_write_json(doc, p)
    sources.load()
    identity.load_registry(overlay=False)
    now = datetime.combine(today, time(12, 0), tzinfo=timezone.utc)
    resp = universe_analytics.build_universe(today, now)
    return {"as_of": resp.as_of.value, "count": resp.count, "parity_match": resp.parity.match,
            "narrative": NARRATIVE,
            "narrative_count": next((n.count for n in resp.narratives if n.id == NARRATIVE), 0),
            "unassigned_count": sum(c.unassigned for c in resp.coins),
            "designed": DESIGNED,
            "sources": [s.source_id for s in resp.sources],
            "coins": {c.symbol: {"unassigned": c.unassigned, "narratives": c.narratives,
                                 "price_source": c.price_source.state, "lineage": [r.change for r in c.lineage],
                                 "cells": {m.source_id: {"state": m.state, "registry_status": m.registry_status,
                                                         "market": m.market, "quote": m.quote,
                                                         "multiplier": m.multiplier}
                                           for m in c.markets}}
                      for c in resp.coins}}


def check(facts: dict) -> list[str]:
    """Every designed state that is missing, by name. Empty = the fixture came out as designed."""
    coins = facts.get("coins", {})
    missing = [f"{sym} not eligible" for sym in {r["symbol"] for r in ROWS} if sym not in coins]
    if missing:
        return sorted(missing)
    cells = [(sym, sid, c) for sym, coin in coins.items() for sid, c in coin["cells"].items()]
    d = facts["designed"]
    want = {
        "verified": any(s == d["verified"] and c["state"] == "ok" for s, _, c in cells),
        "unverified (same ticker)": any(s == d["unverified"] and c["state"] == "identity-unverified"
                                        and c["registry_status"] == "unverified" and c["market"] is None
                                        for s, _, c in cells),
        "legacy with lineage": any(s == d["legacy"] and c["registry_status"] == "legacy" for s, _, c in cells)
                               and "rename" in coins[d["legacy"]]["lineage"],
        "thousand-unit": any(s == d["thousand_unit"] and c["state"] == "ok" and c["multiplier"] == 1000
                             for s, _, c in cells),
        "no-market coin": coins[d["no_market"]]["price_source"] == "no-market-data-source",
        "Unassigned coin": coins[d["unassigned"]]["unassigned"] is True,
        "redenomination lineage": "redenomination" in coins[d["redenomination"]]["lineage"],
        "parity": facts.get("parity_match") is True,
        "list date": bool(facts.get("as_of")),
        "narrative visible": facts.get("narrative_count", 0) >= 2,
    }
    for q in ("USD", "USDT", "USDC"):
        want[f"quoted in {q}"] = any(s == d[f"quote_{q.lower()}"] and c["state"] == "ok" and c["quote"] == q
                                     for s, _, c in cells)
    return [name for name, ok in want.items() if not ok]
