"""Daily venue-list fetcher for Discovery tradeability (Slice B, AC-B11, OD-B6, OD-B14).

One ticker call per venue part using the shared IPv4 client (`venue_client.make_client`), host-gated through
`sources.gated_client(..., "collect", ...)` and metered through `budget.acquire` / `budget.report`.

Documented request weights (verified against venue docs 2026-12-14):
- Binance spot `GET /api/v3/ticker/24hr` (all symbols): weight 80
- Binance USD-M `GET /fapi/v1/ticker/24hr` (all symbols): weight 40
- Bybit spot & linear `GET /v5/market/tickers`: weight 1 (requests)
- Hyperliquid `POST /info` (`{"type": "metaAndAssetCtxs"}`): weight 20

A venue file (`attention/markets/{venue}/{YYYY-MM-DD}.json`) is written atomically only when every part of
that venue succeeds; on any error or HTTP 429 nothing is written and the previous day's file remains.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

import httpx

from api.data import cache
from api.data.attention import tradeable_markets as tm
from api.data.attention import venue_client
from api.data.pair_trading import budget, sources

USD_QUOTES = ("FDUSD", "USDT", "USDC", "BUSD", "TUSD", "USD")
USED_WEIGHT_HEADER = "X-MBX-USED-WEIGHT-1M"

WEIGHTS: dict[tuple[str, str], int] = {
    ("api.binance.com", "/api/v3/ticker/24hr"): 80,
    ("fapi.binance.com", "/fapi/v1/ticker/24hr"): 40,
    ("api.bybit.com", "/v5/market/tickers"): 1,
    ("api.hyperliquid.xyz", "/info"): 20,
}

# (source_id, method, url, request kwargs, kind, parser_name)
VENUE_PARTS: dict[str, tuple[tuple[str, str, str, dict, str, str], ...]] = {
    "binance": (
        ("binance-spot-instruments", "GET", "https://api.binance.com/api/v3/ticker/24hr", {}, "spot", "binance"),
        ("binance-usdm-instruments", "GET", "https://fapi.binance.com/fapi/v1/ticker/24hr", {}, "perp", "binance"),
    ),
    "bybit": (
        ("bybit-instruments", "GET", "https://api.bybit.com/v5/market/tickers", {"params": {"category": "spot"}},
         "spot", "bybit"),
        ("bybit-instruments", "GET", "https://api.bybit.com/v5/market/tickers", {"params": {"category": "linear"}},
         "perp", "bybit"),
    ),
    "hyperliquid": (
        ("hyperliquid-meta", "POST", "https://api.hyperliquid.xyz/info",
         {"json": {"type": "metaAndAssetCtxs"}}, "perp", "hyperliquid"),
    ),
}


@dataclass(frozen=True)
class VenueResult:
    venue: str
    ok: bool
    markets: int = 0
    reason: str = ""
    rate_limited: bool = False


class _Refused(Exception):
    pass


class _RateLimited(Exception):
    pass


def venue_path(venue: str, day: date) -> Path:
    return cache.cache_root().joinpath(*tm.MARKETS_DIR, venue, f"{day.isoformat()}.json")


def _strip_usd_quote(symbol: str) -> str | None:
    s = symbol.strip().upper()
    for q in USD_QUOTES:
        if s.endswith(q) and len(s) > len(q):
            return s[:-len(q)]
    return None


def _finite_nonneg(value) -> float | None:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v >= 0.0 else None


def parse_binance(payload, kind: str) -> list[dict]:
    if not isinstance(payload, list):
        raise ValueError("binance payload must be a list")
    out: list[dict] = []
    for row in payload:
        if not isinstance(row, dict):
            continue
        raw_sym = row.get("symbol")
        if not isinstance(raw_sym, str):
            continue
        base = _strip_usd_quote(raw_sym)
        if not base:
            continue
        vol = _finite_nonneg(row.get("quoteVolume"))
        if vol is None:
            continue
        out.append({"symbol": base, "kind": kind, "volume_24h": vol})
    return out


def parse_bybit(payload, kind: str) -> list[dict]:
    if not isinstance(payload, dict) or payload.get("retCode") not in (0, None):
        raise ValueError("bybit payload error")
    items = (payload.get("result") or {}).get("list")
    if not isinstance(items, list):
        raise ValueError("bybit result.list missing")
    out: list[dict] = []
    for row in items:
        if not isinstance(row, dict):
            continue
        raw_sym = row.get("symbol")
        if not isinstance(raw_sym, str):
            continue
        base = _strip_usd_quote(raw_sym)
        if not base:
            continue
        vol = _finite_nonneg(row.get("turnover24h"))
        if vol is None:
            continue
        out.append({"symbol": base, "kind": kind, "volume_24h": vol})
    return out


def parse_hyperliquid(payload) -> list[dict]:
    if not isinstance(payload, list) or len(payload) < 2:
        raise ValueError("hyperliquid payload must be [meta, ctxs]")
    meta, ctxs = payload[0], payload[1]
    uni = meta.get("universe") if isinstance(meta, dict) else None
    if not isinstance(uni, list) or not isinstance(ctxs, list):
        raise ValueError("hyperliquid universe/ctxs missing")
    out: list[dict] = []
    for item, ctx in zip(uni, ctxs):
        if not isinstance(item, dict) or not isinstance(ctx, dict):
            continue
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        vol = _finite_nonneg(ctx.get("dayNtlVlm"))
        if vol is None:
            continue
        out.append({"symbol": name.strip(), "kind": "perp", "volume_24h": vol})
    return out


def _gated_client(source_id: str, url: str, factory: Callable[[], httpx.Client]) -> httpx.Client:
    host = urlsplit(url).hostname
    row = sources.load().get(source_id)
    if row is None or host not in row.hosts:
        raise _Refused(f"{source_id}: host not on approved row")
    client = sources.gated_client(source_id, "collect", factory)
    if client is None:
        raise _Refused(f"{source_id}: not approved for collect")
    return client


def _fetch_part(source_id: str, method: str, url: str, req_kw: dict, factory: Callable[[], httpx.Client]):
    parts = urlsplit(url)
    host = parts.hostname or ""
    weight = WEIGHTS.get((host, parts.path), 1)
    client = _gated_client(source_id, url, factory)
    try:
        grant = budget.acquire(host, weight, caller="venue-lists", timeout_s=30.0)
        if isinstance(grant, budget.Refused):
            raise _RateLimited(f"budget refused {host}: {grant.reason}")
        status, header = 0, None
        try:
            resp = client.request(method, url, **req_kw)
            status = resp.status_code
            h = resp.headers.get(USED_WEIGHT_HEADER)
            header = int(h) if h and h.isdigit() and host in ("api.binance.com", "fapi.binance.com") else None
            if status == 429:
                raise _RateLimited(f"{host} answered 429")
            resp.raise_for_status()
            return resp.json()
        finally:
            budget.report(host, used_weight_header=header, status=status)
    finally:
        client.close()


def refresh_venue(venue: str, day: date, *, factory: Callable[[], httpx.Client] | None = None) -> VenueResult:
    parts = VENUE_PARTS.get(venue)
    if not parts:
        return VenueResult(venue, False, reason="unknown venue")
    mk = factory or venue_client.make_client
    markets: list[dict] = []
    for source_id, method, url, req_kw, kind, parser_name in parts:
        try:
            payload = _fetch_part(source_id, method, url, req_kw, mk)
            if parser_name == "binance":
                markets.extend(parse_binance(payload, kind))
            elif parser_name == "bybit":
                markets.extend(parse_bybit(payload, kind))
            elif parser_name == "hyperliquid":
                markets.extend(parse_hyperliquid(payload))
        except _RateLimited as exc:
            return VenueResult(venue, False, reason=str(exc), rate_limited=True)
        except (_Refused, httpx.HTTPError, ValueError) as exc:
            return VenueResult(venue, False, reason=f"{type(exc).__name__}: {exc}")
    doc = {"venue": venue, "as_of": day.isoformat(), "status": "ok", "markets": markets}
    path = venue_path(venue, day)
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(doc, path)
    return VenueResult(venue, True, markets=len(markets))


def refresh_all(day: date, *, factory: Callable[[], httpx.Client] | None = None) -> dict[str, VenueResult]:
    return {venue: refresh_venue(venue, day, factory=factory) for venue in VENUE_PARTS}
