"""Kraken conversion source `kraken-spot` (Phase 02 Step D3; owner O-12, O-13 2026-11-20; contracts REF 8.6).

The D0 fill probe (2026-11-20, 37.74% USDT and 15.64% USDC traded minutes on Bitstamp) sent both quotes here:
Kraken `USDTUSD` and `USDCUSD`, stored as the reference series `usdt-usd` and `usdc-usd`. Host `api.kraken.com`,
share 10 requests per 60 s (`budget_shares.json`). Documentation read 2026-11-20:
  - OHLC  https://docs.kraken.com/api-reference/market-data/get-ohlc-data  (up to 720 newest entries; the last entry
    is the current, not-yet-committed bar; `[time, open, high, low, close, vwap, volume, count]`)
  - Trades https://docs.kraken.com/api-reference/market-data/get-recent-trades  (up to 1,000 trades per call,
    `since` paging with `last` in nanoseconds; `[price, volume, time, buy/sell, market/limit, misc, trade_id]`)
  - Rate limits https://support.kraken.com/articles/206548367-what-are-the-api-rate-limits- (public: 1 per second
    or less stays within the limits; a rate-limited answer may be an `error` list rather than HTTP 429)

Order inside every request: `sources.gated_client("kraken-spot", "collect")` (refused: no client), `budget.acquire`,
the request, `budget.report`. A rate-limited answer is reported as 429 (the ledger halts the host for every caller)
and returned as `source-unavailable`, never raised into a sweep.

Bars: OHLC bars with `count == 0` are not stored (a minute without a trade reads `conversion-unavailable`), and the
open bar is dropped. Trades are aggregated into bars per fetched interval by `trades_to_bars`: a bar exists only for
a slot that the fetched trades cover completely and that holds at least one trade; a slot without trades is a gap,
never filled. A 15m or 1h bar from trades equals the aggregate of the 1m bars inside it (empty minutes contribute
nothing). `backfill` (O-13) builds the retention window from the public Trades history: resumable (cursor in a
manifest), idempotent (`write_bars` replaces by `ts_open`), every span recorded under the label
`kraken-spot trades`. Kraken does not report taker buy volume in OHLC, so OHLC bars carry `taker_buy_base` null.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import httpx
import pandas as pd

from api.data import cache
from api.data.pair_trading import bar_store, budget, sources

SOURCE = "kraken-spot"
HOST = "api.kraken.com"
BASE_URL = "https://api.kraken.com/0/public"
MARKETS = {"USDT": "USDTUSD", "USDC": "USDCUSD"}
REFERENCE = {"USDTUSD": "usdt-usd", "USDCUSD": "usdc-usd"}
INTERVAL_MIN = {"1m": 1, "15m": 15, "1h": 60, "1d": 1440}
STEP_S = {k: v * 60 for k, v in INTERVAL_MIN.items()}
TRADES_LABEL = "kraken-spot trades"
TRADES_PAGE = 1000
BACKFILL_INTERVALS = ("1m", "15m", "1h")           # 1d comes from OHLC (720 days)
ESTIMATE_DAYS = 730
ESTIMATE_LIMIT = 15_000
RATE_ERRORS = ("EAPI:Rate limit exceeded", "EGeneral:Too many requests", "EService:Throttled")


class RateLimited(Exception):
    pass


class Unavailable(Exception):
    pass


@dataclass
class FetchResult:
    rows: list[dict]
    state: str                          # ok | source-not-approved | source-unavailable
    reason: str = ""
    requests: int = 0


@dataclass
class _Session:
    client: httpx.Client
    caller: str
    timeout_s: float = 120.0
    requests: int = 0
    errors: list[str] = field(default_factory=list)

    def get(self, path: str, params: dict) -> dict:
        g = budget.acquire(HOST, 1, caller=self.caller, timeout_s=self.timeout_s)
        if isinstance(g, budget.Refused):
            raise Unavailable(f"ledger refused {HOST}: {g.reason}")
        status = 0
        self.requests += 1
        try:
            r = self.client.get(f"{BASE_URL}/{path}", params=params)
            status = r.status_code
            if status == 429:
                raise RateLimited("rate-limited")
            if status >= 400:
                raise Unavailable(f"HTTP {status}")
            try:
                body = r.json()
            except ValueError as exc:
                raise Unavailable("reply is not JSON") from exc
            if not isinstance(body, dict):
                raise Unavailable("reply is not a JSON object")
            errs = body.get("error") or []
            if any(e.startswith(RATE_ERRORS) for e in errs):
                status = 429
                raise RateLimited("rate-limited")
            if errs:
                raise Unavailable("; ".join(errs))
            return body.get("result") or {}
        except httpx.HTTPError as exc:
            raise Unavailable(f"{type(exc).__name__}") from exc
        finally:
            budget.report(HOST, used_weight_header=None, status=status)


def _session(client_factory: Callable[[], httpx.Client] | None, caller: str) -> _Session | None:
    row = sources.load().get(SOURCE)
    if row is None or HOST not in row.hosts:
        return None
    client = sources.gated_client(SOURCE, "collect", client_factory or (lambda: httpx.Client(timeout=20.0)))
    return _Session(client, caller) if client is not None else None


def _pair_rows(result: dict) -> list:
    return next((v for k, v in result.items() if k != "last" and isinstance(v, list)), [])


def _utc(t: float) -> datetime:
    return datetime.fromtimestamp(t, tz=timezone.utc)


def fetch_bars(market: str, interval: str, *, now: datetime, since: int | None = None,
               client_factory: Callable[[], httpx.Client] | None = None, caller: str = "fx-kraken",
               timeout_s: float = 120.0) -> FetchResult:
    """Completed OHLC bars with at least one trade, projected to the store row (quote USD per one unit)."""
    s = _session(client_factory, caller)
    if s is None:
        return FetchResult([], "source-not-approved", f"{SOURCE} not approved for collect")
    s.timeout_s = timeout_s
    step = STEP_S[interval]
    params = {"pair": market, "interval": INTERVAL_MIN[interval]}
    if since is not None:
        params["since"] = since
    try:
        with s.client:
            raw = _pair_rows(s.get("OHLC", params))
    except RateLimited:
        return FetchResult([], "source-unavailable", "rate-limited", s.requests)
    except Unavailable as exc:
        return FetchResult([], "source-unavailable", str(exc), s.requests)
    rows = []
    for t, o, h, lo, c, vwap, vol, count in raw:
        if int(t) + step > now.timestamp() or int(count) == 0:
            continue
        rows.append({"ts_open": _utc(int(t)), "open": float(o), "high": float(h), "low": float(lo),
                     "close": float(c), "volume_base": float(vol), "volume_quote": float(vol) * float(vwap),
                     "trade_count": int(count), "taker_buy_base": None, "source_id": SOURCE, "market": market,
                     "quote": "USD", "fetched_at": now})
    return FetchResult(rows, "ok", "", s.requests)


def trades_to_bars(trades: list, interval: str, *, covered_from: float, covered_until: float, market: str,
                   fetched_at: datetime) -> list[dict]:
    """Bars of `interval` from Kraken trade entries. Only slots inside `[covered_from, covered_until)` are
    emitted, and only those holding a trade; a trade at an exact slot boundary opens the next slot."""
    step = STEP_S[interval]
    slots: dict[int, list] = {}
    for tr in trades:
        t = float(tr[2])
        k = int(math.floor(t / step)) * step
        if k >= covered_from and k + step <= covered_until:
            slots.setdefault(k, []).append(tr)
    out = []
    for k in sorted(slots):
        rows = sorted(slots[k], key=lambda x: float(x[2]))
        px = [float(r[0]) for r in rows]
        vol = [float(r[1]) for r in rows]
        out.append({"ts_open": _utc(k), "open": px[0], "high": max(px), "low": min(px), "close": px[-1],
                    "volume_base": sum(vol), "volume_quote": sum(p * v for p, v in zip(px, vol)),
                    "trade_count": len(rows), "taker_buy_base": sum(v for r, v in zip(rows, vol) if r[3] == "b"),
                    "source_id": SOURCE, "market": market, "quote": "USD", "fetched_at": fetched_at})
    return out


def manifest_path(market: str) -> Path:
    return cache.cache_root() / "pair_trading" / "_backfill" / "kraken-spot-trades" / f"{market}.json"


def _retention_from(interval: str, end: datetime) -> float:
    keep = bar_store.RETENTION[interval]
    return (end - keep).timestamp() if keep else float("-inf")


def backfill(market: str, *, start: datetime, end: datetime, now: datetime, page: int = TRADES_PAGE,
             client_factory: Callable[[], httpx.Client] | None = None, max_requests: int | None = None) -> dict:
    """Build `usdt-usd` / `usdc-usd` bars for `[start, end)` from Kraken's public trades (owner O-13).

    Resumable: the manifest holds the resume cursor, the start of the newest 1h slot not yet complete, so a resumed
    run re-reads at most that hour (writes are idempotent). A finished manifest for the same span is a no-op."""
    mp = manifest_path(market)
    try:
        man = json.loads(mp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        man = {}
    span = {"start": start.isoformat(), "end": end.isoformat()}
    if man.get("span") != span:
        man = {"label": TRADES_LABEL, "source_id": SOURCE, "market": market, "reference": REFERENCE[market],
               "span": span, "cursor_ns": int(start.timestamp() * 1e9), "requests": 0, "done": False,
               "written": {i: 0 for i in BACKFILL_INTERVALS}, "errors": []}
    if man["done"]:
        return man
    s = _session(client_factory, "fx-kraken-backfill")
    if s is None:
        man["errors"].append(f"{SOURCE} not approved for collect")
        return man
    ref, end_s, hour = REFERENCE[market], end.timestamp(), STEP_S["1h"]
    since = man["cursor_ns"]
    buffer: list = []
    covered_from = since / 1e9

    def flush(until: float) -> None:
        for iv in BACKFILL_INTERVALS:
            lo = max(covered_from, _retention_from(iv, end))
            rows = trades_to_bars(buffer, iv, covered_from=lo, covered_until=until, market=market, fetched_at=now)
            if rows:
                bar_store.write_bars(ref, SOURCE, market, iv, rows, now=now)
                man["written"][iv] += len(rows)

    try:
        with s.client:
            while True:
                if max_requests is not None and s.requests >= max_requests:
                    break
                res = s.get("Trades", {"pair": market, "since": since, "count": page})
                trades = [t for t in _pair_rows(res) if float(t[2]) < end_s]
                last = int(res.get("last") or since)
                buffer.extend(trades)
                reached_end = not trades or last <= since or len(trades) < len(_pair_rows(res)) or \
                    float(_pair_rows(res)[-1][2]) >= end_s
                t_last = end_s if reached_end else float(trades[-1][2])
                flush(math.floor(t_last / hour) * hour if not reached_end else end_s)
                resume = math.floor(t_last / hour) * hour
                buffer = [t for t in buffer if float(t[2]) >= resume]
                covered_from = max(covered_from, resume) if not reached_end else covered_from
                man["cursor_ns"] = int(resume * 1e9)
                man["requests"] += 1
                if reached_end:
                    man["done"] = True
                    break
                cache._atomic_write_json(man, _ensure(mp))
                since = last
    except (RateLimited, Unavailable) as exc:
        man["errors"].append(f"{datetime.now(timezone.utc).isoformat()}: {exc}")
    cache._atomic_write_json(man, _ensure(mp))
    return man


def _ensure(p: Path) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def estimate_backfill(*, now: datetime, client_factory: Callable[[], httpx.Client] | None = None) -> dict:
    """Requests needed to read `ESTIMATE_DAYS` of trades per pair, from the daily OHLC trade `count` (one call per
    pair) plus one AssetPairs call for the pairs' base and quote. Days older than the 720 served are taken at the
    mean of the counted days."""
    s = _session(client_factory, "fx-kraken-estimate")
    if s is None:
        return {"refused": f"{SOURCE} not approved for collect"}
    out = {"run_at": now.isoformat(), "days": ESTIMATE_DAYS, "page": TRADES_PAGE, "markets": {}, "pairs": {},
           "limit": ESTIMATE_LIMIT}
    with s.client:
        pairs = s.get("AssetPairs", {"pair": ",".join(MARKETS.values())})
        for info in pairs.values():
            if info.get("altname") in MARKETS.values():
                out["pairs"][info["altname"]] = {k: info.get(k) for k in ("base", "quote", "status")}
        for market in MARKETS.values():
            raw = _pair_rows(s.get("OHLC", {"pair": market, "interval": 1440}))
            lo = now.timestamp() - ESTIMATE_DAYS * 86400
            counts = [int(c) for t, *_, c in raw if int(t) >= lo and int(t) + 86400 <= now.timestamp()]
            mean = sum(counts) / len(counts) if counts else 0.0
            trades = sum(counts) + mean * max(ESTIMATE_DAYS - len(counts), 0)
            out["markets"][market] = {
                "days_counted": len(counts), "trades_counted": sum(counts), "trades_per_day_mean": round(mean, 1),
                "trades_estimated": round(trades), "requests": math.ceil(trades / TRADES_PAGE),
                "trades_last_31d": sum(counts[-31:]), "trades_last_90d": sum(counts[-90:])}
    out["requests_total"] = sum(m["requests"] for m in out["markets"].values())
    out["requests_used"] = s.requests
    out["over_limit"] = out["requests_total"] > ESTIMATE_LIMIT
    out["hours_at_share"] = round(out["requests_total"] * 6 / 3600, 1)        # 10 per 60 s
    return out
