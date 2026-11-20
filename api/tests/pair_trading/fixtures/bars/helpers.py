"""Shared helpers for the Phase 02 bar-store tests: a small identity registry, approved bar sources, bar rows."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pandas as pd

from api.data.pair_trading import identity, sources

NOW = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)
STEP = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


def _m(source_id, market, quote, status="verified", kind="spot", mult=1):
    return {"source_id": source_id, "market": market, "kind": kind, "quote": quote, "multiplier": mult,
            "status": status, "evidence": {"method": "third-party-mapping", "ref": "fixture", "checked_at": "2026-11-19"},
            "listing_start": {"date": None, "at": None, "basis": "unknown"}, "valid_from": None, "valid_to": None,
            "flags": []}


REGISTRY = {"as_of": "2026-11-19", "status": "reviewed", "coins": {
    "bitcoin": {"symbol": "BTC", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "BTCUSDT", "USDT"), _m("binance-spot", "BTCUSDC", "USDC"),
        _m("bybit-spot", "BTCUSDT", "USDT")]},
    "usdc-coin-fixture": {"symbol": "UCX", "alt_ids": [], "lineage": [], "markets": [
        _m("bybit-spot", "UCXUSDC", "USDC")]},
    "usd-coin-fixture": {"symbol": "DLX", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "DLXUSD", "USD")]},
    "unverified-fixture": {"symbol": "UNV", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "UNVUSDT", "USDT", status="unverified")]},
    "nomarket-fixture": {"symbol": "NMX", "alt_ids": [], "lineage": [], "markets": []},
    "quiet-fixture": {"symbol": "QTX", "alt_ids": [], "lineage": [], "markets": [_m("binance-spot", "QTXUSDT", "USDT")]},
}, "references": {
    "usdt-usd": {"symbol": "USDT", "alt_ids": [], "lineage": [], "markets": [_m("bitstamp-spot", "usdtusd", "USD")]},
    "usdc-usd": {"symbol": "USDC", "alt_ids": [], "lineage": [], "markets": [_m("bitstamp-spot", "usdcusd", "USD")]},
    "btc-reference": {"symbol": "BTC", "alt_ids": [], "lineage": [], "markets": [_m("binance-spot", "BTCUSDT", "USDT")]},
}}

APPROVED = ("binance-spot", "bybit-spot", "bitstamp-spot")
BITSTAMP_ROW = {"id": "bitstamp-spot", "label": "Bitstamp (conversion)", "family": "conversion",
                "hosts": ["www.bitstamp.net"], "docs_url": "https://www.bitstamp.net/api/", "key_required": False,
                "phase": "02", "approval": {"status": "pending", "date": None,
                                            "scope": {"collect": False, "retain": False, "display": False,
                                                      "retain_raw": False}, "record_ref": None},
                "stale_after_seconds": 7200}


def install(tmp_path, monkeypatch, registry: dict | None = None, approved=APPROVED) -> None:
    """Fixture registry plus a sources copy where exactly the bar and conversion sources in `approved` are approved
    for collect, retain and display."""
    doc = json.loads(sources.DEFAULT_PATH.read_text())
    if not any(r["id"] == "bitstamp-spot" for r in doc["sources"]):
        doc["sources"].append(json.loads(json.dumps(BITSTAMP_ROW)))
    for r in doc["sources"]:
        if r["id"] in approved:
            r["approval"] = {"status": "approved", "date": "2026-11-17",
                             "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False},
                             "record_ref": "test fixture"}
        elif r["family"] in ("bars", "conversion"):              # only `approved` price and conversion sources
            r["approval"] = json.loads(json.dumps(BITSTAMP_ROW["approval"]))
    sp = tmp_path / "sources-bars.json"
    sp.write_text(json.dumps(doc))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(sp))
    ip = tmp_path / "identity-bars.json"
    ip.write_text(json.dumps(registry or REGISTRY))
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(ip))
    identity.load_registry()


def bars(start: datetime, n: int, interval: str = "1m", *, source_id="binance-spot", market="BTCUSDT",
         quote="USDT", price=100.0, skip=(), fetched_at: datetime = NOW, **override) -> list[dict]:
    """`n` consecutive bars from `start` (skipping indexes in `skip`), open = price + i, close = open + 0.5."""
    out = []
    for i in range(n):
        if i in skip:
            continue
        o = price + i
        row = {"ts_open": start + timedelta(seconds=STEP[interval] * i), "open": o, "high": o + 1, "low": o - 1,
               "close": o + 0.5, "volume_base": 10.0, "volume_quote": 10.0 * o, "trade_count": 5,
               "taker_buy_base": 4.0, "source_id": source_id, "market": market, "quote": quote,
               "fetched_at": fetched_at}
        row.update(override)
        out.append(row)
    return out


def ts(s: str) -> pd.Timestamp:
    return pd.Timestamp(s, tz="UTC")
