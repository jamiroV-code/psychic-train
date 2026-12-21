"""Daily perp open interest from Bybit (linear) and OKX (swap) for coins without a Binance USD-M perp (21-12-26).

Owner approval 21-12-26 ("Yes, Bybit and OKX", collect only): every coin with a futures market gets OI history.
A coin is read here only when Binance does not list it (Binance stays the first `perp_oi` store); it is read from
Bybit when Bybit lists it, else from OKX. One code path does both jobs: a coin with no stored history is paged back
up to `MAX_DAYS`, later runs fetch only the gap since the newest stored day.

- Bybit: `GET /v5/market/open-interest?category=linear&intervalTime=1d` (base-coin OI, 200 a page, cursor) times
  the daily close from `GET /v5/market/kline?category=linear&interval=D` gives USD OI.
- OKX: `GET /api/v5/rubik/stat/contracts/open-interest-history?instId=<SYM>-USDT-SWAP&period=1D` (rows
  `[ts, oi, oiCcy, oiUsd]`, 100 a page, older pages with `after`). Its instrument list is written as the `okx`
  venue list so `perp_symbols.not_applicable` knows the coin has a perp.

Rows go to the `perp_oi_cex` store (provider `bybit` or `okx`), which `perp_oi` reads after the Binance store.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timedelta, timezone
import time

import httpx

from api.data import cache
from api.data.attention import perp_symbols, source_halt, store, tradeable_markets as tm, web_evidence
from api.data.pair_trading import budget, sources as pt_sources

STORE_NAME = "perp_oi_cex"
BYBIT_SOURCE_ID = "bybit-activity"
OKX_SOURCE_ID = "okx-activity"
BYBIT_HOST = "api.bybit.com"
OKX_HOST = "www.okx.com"
BYBIT_BASE = "https://api.bybit.com"
OKX_BASE = "https://www.okx.com"
HALT_SOURCE = "perp_oi_cex"
MAX_DAYS = 365
BYBIT_PAGE = 200
OKX_PAGE = 100
MAX_PAGES = 4
REQUEST_TIMEOUT_S = 20.0
BUDGET_WAIT_S = 30.0
USER_AGENT = "my-site-narrative/1.0 (+https://github.com/jamiroV-code/psychic-train)"


class Stop(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _day(ms: object) -> date | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _get(client: httpx.Client, host: str, url: str, params: dict, clock, sleep) -> dict | None:
    grant = budget.acquire(host, 1, caller="perp_oi_cex", timeout_s=BUDGET_WAIT_S, clock=clock, sleep=sleep)
    if isinstance(grant, budget.Refused):
        raise Stop("budget")
    try:
        resp = client.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT_S)
    except httpx.HTTPError:
        return None
    budget.report(host, used_weight_header=None, status=resp.status_code, clock=clock)
    if resp.status_code in (403, 418, 429):
        raise Stop(f"http-{resp.status_code}")
    if resp.status_code != 200:
        return None
    try:
        doc = resp.json()
    except ValueError:
        return None
    return doc if isinstance(doc, dict) else None


def _start_day(sym: str, today: date) -> date | None:
    """First day to fetch: the day after the newest stored one, else MAX_DAYS back; None when up to date."""
    existing = store.read_points(STORE_NAME, sym)
    yesterday = today - timedelta(days=1)
    start = max(d for d, _ in existing) + timedelta(days=1) if existing else today - timedelta(days=MAX_DAYS)
    return start if start <= yesterday else None


def bybit_series(client, market: str, start: date, today: date, clock, sleep) -> dict[date, float]:
    """USD OI per day in [start, today) for a Bybit linear `market` (e.g. CROUSDT)."""
    oi: dict[date, float] = {}
    cursor = None
    for _ in range(MAX_PAGES):
        params = {"category": "linear", "symbol": market, "intervalTime": "1d", "limit": BYBIT_PAGE}
        if cursor:
            params["cursor"] = cursor
        doc = _get(client, BYBIT_HOST, f"{BYBIT_BASE}/v5/market/open-interest", params, clock, sleep)
        if not doc or doc.get("retCode") != 0:
            break
        res = doc.get("result") or {}
        rows = res.get("list") or []
        oldest = None
        for r in rows:
            d = _day(r.get("timestamp"))
            try:
                v = float(r.get("openInterest"))
            except (TypeError, ValueError):
                continue
            if d is None or v <= 0:
                continue
            oldest = d if oldest is None or d < oldest else oldest
            if start <= d < today:
                oi[d] = v
        cursor = res.get("nextPageCursor")
        if not cursor or not rows or (oldest is not None and oldest <= start):
            break
    if not oi:
        return {}
    days = (today - min(oi)).days + 1
    doc = _get(client, BYBIT_HOST, f"{BYBIT_BASE}/v5/market/kline",
               {"category": "linear", "symbol": market, "interval": "D", "limit": min(1000, max(days, 2))},
               clock, sleep)
    closes: dict[date, float] = {}
    for k in ((doc or {}).get("result") or {}).get("list") or []:
        try:
            closes[_day(k[0])] = float(k[4])
        except (TypeError, ValueError, IndexError):
            continue
    # Bybit stamps a day's OI at 00:00 UTC (the open of that day); value it at that day's close.
    return {d: v * closes[d] for d, v in oi.items() if closes.get(d)}


def okx_series(client, inst: str, start: date, today: date, clock, sleep) -> dict[date, float]:
    """USD OI per day in [start, today) for an OKX swap `inst` (e.g. PI-USDT-SWAP)."""
    out: dict[date, float] = {}
    after = None
    for _ in range(MAX_PAGES):
        params = {"instId": inst, "period": "1D", "limit": OKX_PAGE}
        if after:
            params["end"] = after
        doc = _get(client, OKX_HOST, f"{OKX_BASE}/api/v5/rubik/stat/contracts/open-interest-history", params,
                   clock, sleep)
        if not doc or str(doc.get("code")) != "0":
            break
        rows = doc.get("data") or []
        oldest_ms = None
        for r in rows:
            try:
                ms, usd = int(r[0]), float(r[3])
            except (TypeError, ValueError, IndexError):
                continue
            oldest_ms = ms if oldest_ms is None or ms < oldest_ms else oldest_ms
            d = _day(ms)
            if d is not None and usd > 0 and start <= d < today:
                out[d] = usd
        if not rows or oldest_ms is None or _day(oldest_ms) <= start or len(rows) < OKX_PAGE:
            break
        after = str(oldest_ms - 1)
    return out


def okx_swaps(client, clock, sleep) -> list[str] | None:
    doc = _get(client, OKX_HOST, f"{OKX_BASE}/api/v5/public/instruments", {"instType": "SWAP"}, clock, sleep)
    if not doc or str(doc.get("code")) != "0":
        return None
    return sorted({str(i.get("instId")) for i in doc.get("data") or []
                   if i.get("settleCcy") == "USDT" and i.get("state") == "live" and i.get("instId")})


def write_okx_venue_list(insts: list[str], today: date) -> None:
    """The OKX perp list in the shared venue-list format (`attention/markets/okx/<day>.json`)."""
    path = cache.cache_root().joinpath(*tm.MARKETS_DIR, "okx", f"{today.isoformat()}.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    markets = [{"symbol": i.split("-")[0], "native": i, "kind": "perp"} for i in insts]
    cache._atomic_write_json({"status": "ok", "as_of": today.isoformat(), "venue": "okx", "markets": markets}, path)


def _native(sym: str, names: Iterable[str]) -> str | None:
    target = tm.canonical(sym)
    hits = sorted({n for n in names if tm.canonical(n) == target})
    return hits[0] if len(hits) == 1 else None


def run(symbols: Iterable[str], client: httpx.Client, today: date, sleep: Callable[[float], None] = time.sleep, *,
        now: datetime | None = None, clock: Callable[[], float] | None = None,
        universe_counts: Mapping[str, int] | None = None) -> str:
    """Fill `perp_oi_cex` for coins that Binance does not list. Returns one fixed-token line."""
    now_utc = (now or datetime(today.year, today.month, today.day, 7, 30, tzinfo=timezone.utc)).astimezone(timezone.utc)
    clk = clock or time.time
    bybit_ok = pt_sources.permits(BYBIT_SOURCE_ID, "collect")
    okx_ok = pt_sources.permits(OKX_SOURCE_ID, "collect")
    if not bybit_ok and not okx_ok:
        return "skipped unapproved"
    halted, reason = source_halt.is_halted(HALT_SOURCE, now_utc)
    if halted:
        return f"halted {reason or 'rate-limit'}"
    binance = perp_symbols.perp_names("binance", today)
    if binance is None:
        return "skipped no-venue-list"
    bybit = perp_symbols.perp_names("bybit", today) if bybit_ok else frozenset()
    counts = universe_counts or {}
    syms = [s for s in dict.fromkeys(str(x).strip().upper() for x in symbols if str(x).strip())
            if counts.get(s, 1) <= 1 and tm.canonical(s) not in binance]
    yesterday = today - timedelta(days=1)
    written = coins = 0
    by_n = ok_n = 0
    stopped = "none"
    okx_list: list[str] | None = None
    try:
        for sym in syms:
            start = _start_day(sym, today)
            if start is None:
                continue
            series: dict[date, float] = {}
            provider = ""
            if bybit and tm.canonical(sym) in bybit:
                native = _native(sym, bybit)
                if native:
                    series, provider = bybit_series(client, f"{native}USDT", start, today, clk, sleep), "bybit"
                    by_n += 1
            elif okx_ok:
                if okx_list is None:
                    okx_list = okx_swaps(client, clk, sleep) or []
                    if okx_list:
                        write_okx_venue_list(okx_list, today)
                inst = next((i for i in okx_list if tm.canonical(i.split("-")[0]) == tm.canonical(sym)), None)
                if inst:
                    series, provider = okx_series(client, inst, start, today, clk, sleep), "okx"
                    ok_n += 1
            if not series:
                continue
            rows = [(d, v, d < yesterday, provider, {"window_end_utc": now_utc.isoformat()})
                    for d, v in sorted(series.items())]
            w = web_evidence.commit_points(STORE_NAME, sym, rows, now=now_utc, method=f"{provider}-oi-1d",
                                           positive=True)
            written += w
            coins += 1 if w else 0
    except Stop as exc:
        stopped = exc.reason
        if exc.reason.startswith("http-"):
            source_halt.halt(HALT_SOURCE, now_utc, reason=exc.reason)
    status = "ok" if stopped == "none" else "partial"
    return f"{status} bybit={by_n} okx={ok_n} coins={coins} written={written} stopped={stopped}"
