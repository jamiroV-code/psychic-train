"""Daily perp open interest from Bybit (linear) and OKX (swap) for coins without a Binance USD-M perp (21-12-26).

Owner approval 21-12-26 ("Yes, Bybit and OKX", collect only): every coin with a futures market gets OI history.
A coin is read here only when Binance does not list it. It is read from Bybit when a fresh Bybit list names it,
else from OKX when a fresh Bybit list does not (a stale or missing Bybit list skips the coin: one coin's history
never mixes venues). One code path does both jobs: a coin with no stored history is paged back up to `MAX_DAYS`,
later runs fetch only the gap since the newest stored day. A fetch that ends early (an error on any page) commits
nothing, so the next run retries the same window and no gap is left behind.

- Bybit: `GET /v5/market/open-interest?category=linear&intervalTime=1d` (base-unit OI stamped 00:00 UTC, 200 a
  page, cursor) valued at the open of the same UTC day from `GET /v5/market/kline?category=linear&interval=D`.
  The contract is the venue's own symbol from the Bybit list (`1000FLOKI` for FLOKI), never a guessed name.
- OKX: `GET /api/v5/rubik/stat/contracts/open-interest-history?instId=<SYM>-USDT-SWAP&period=1Dutc` (rows
  `[ts, oi, oiCcy, oiUsd]` stamped 00:00 UTC, 100 a page, older pages with `end`). Its instrument list is written
  as the `okx` venue list.

Rows go to the `perp_oi_cex` store (provider `bybit` or `okx`), which the `perp_oi` source reads after the
Binance and Hyperliquid stores. Each venue halts on its own (403/418/429) until 00:00 UTC; a run stops at its
time budget and the rest continues the next day.
"""

from __future__ import annotations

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
HALT_BYBIT = "perp_oi_bybit"
HALT_OKX = "perp_oi_okx"
MAX_DAYS = 365
BYBIT_PAGE = 200
OKX_PAGE = 100
MAX_PAGES = 4
REQUEST_TIMEOUT_S = 20.0
BUDGET_WAIT_S = 30.0
TIME_BUDGET_S = 600.0
USER_AGENT = "my-site-narrative/1.0 (+https://github.com/jamiroV-code/psychic-train)"


class Stop(Exception):
    """A venue refused us (403/418/429) or its budget is gone: that venue stops for the run."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Incomplete(Exception):
    """A page failed or answered an error: nothing of this coin is committed this run."""


def _day(ms: object) -> date | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _get(client: httpx.Client, host: str, url: str, params: dict, clock, sleep) -> dict:
    grant = budget.acquire(host, 1, caller="perp_oi_cex", timeout_s=BUDGET_WAIT_S, clock=clock, sleep=sleep)
    if isinstance(grant, budget.Refused):
        raise Stop("budget")
    try:
        resp = client.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT_S)
    except httpx.HTTPError as exc:
        raise Incomplete(type(exc).__name__) from exc
    budget.report(host, used_weight_header=None, status=resp.status_code, clock=clock)
    if resp.status_code in (403, 418, 429):
        raise Stop(f"http-{resp.status_code}")
    if resp.status_code != 200:
        raise Incomplete(f"http-{resp.status_code}")
    try:
        doc = resp.json()
    except ValueError as exc:
        raise Incomplete("bad-json") from exc
    if not isinstance(doc, dict):
        raise Incomplete("bad-json")
    return doc


def _start_day(sym: str, today: date) -> date | None:
    """First day to fetch: the day after the newest stored one, else MAX_DAYS back; None when up to date."""
    existing = store.read_points(STORE_NAME, sym)
    yesterday = today - timedelta(days=1)
    start = max(d for d, _ in existing) + timedelta(days=1) if existing else today - timedelta(days=MAX_DAYS)
    return start if start <= yesterday else None


def bybit_series(client, market: str, start: date, today: date, clock, sleep) -> dict[date, float]:
    """USD OI per day in [start, today) for a Bybit linear `market` (e.g. CROUSDT, 1000FLOKIUSDT).

    Raises Incomplete when a page fails; an empty dict means the venue has no data in the window."""
    oi: dict[date, float] = {}
    cursor = None
    for _ in range(MAX_PAGES):
        params = {"category": "linear", "symbol": market, "intervalTime": "1d", "limit": BYBIT_PAGE}
        if cursor:
            params["cursor"] = cursor
        doc = _get(client, BYBIT_HOST, f"{BYBIT_BASE}/v5/market/open-interest", params, clock, sleep)
        if doc.get("retCode") != 0:
            raise Incomplete(f"retCode-{doc.get('retCode')}")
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
    if doc.get("retCode") != 0:
        raise Incomplete(f"retCode-{doc.get('retCode')}")
    opens: dict[date, float] = {}
    for k in (doc.get("result") or {}).get("list") or []:
        try:
            d = _day(k[0])
            if d is not None:
                opens[d] = float(k[1])
        except (TypeError, ValueError, IndexError):
            continue
    # OI is stamped 00:00 UTC of day d: value it at the same moment, the open of day d.
    return {d: v * opens[d] for d, v in oi.items() if opens.get(d)}


def okx_series(client, inst: str, start: date, today: date, clock, sleep) -> dict[date, float]:
    """USD OI per day in [start, today) for an OKX swap `inst` (e.g. PI-USDT-SWAP), UTC daily bars.

    Raises Incomplete when a page fails."""
    out: dict[date, float] = {}
    end = None
    for _ in range(MAX_PAGES):
        params = {"instId": inst, "period": "1Dutc", "limit": OKX_PAGE}
        if end:
            params["end"] = end
        doc = _get(client, OKX_HOST, f"{OKX_BASE}/api/v5/rubik/stat/contracts/open-interest-history", params,
                   clock, sleep)
        if str(doc.get("code")) != "0":
            raise Incomplete(f"code-{doc.get('code')}")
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
        end = str(oldest_ms - 1)
    return out


def okx_swaps(client, clock, sleep) -> list[str]:
    doc = _get(client, OKX_HOST, f"{OKX_BASE}/api/v5/public/instruments", {"instType": "SWAP"}, clock, sleep)
    if str(doc.get("code")) != "0":
        raise Incomplete(f"code-{doc.get('code')}")
    return sorted({str(i.get("instId")) for i in doc.get("data") or []
                   if i.get("settleCcy") == "USDT" and i.get("state") == "live" and i.get("instId")})


def write_okx_venue_list(insts: list[str], today: date) -> None:
    """The OKX perp list in the shared venue-list format (`attention/markets/okx/<day>.json`)."""
    path = cache.cache_root().joinpath(*tm.MARKETS_DIR, "okx", f"{today.isoformat()}.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    markets = [{"symbol": i.split("-")[0], "native": i, "kind": "perp"} for i in insts]
    cache._atomic_write_json({"status": "ok", "as_of": today.isoformat(), "venue": "okx", "markets": markets}, path)


def _one(raws: list[str] | None) -> str | None:
    return raws[0] if raws and len(raws) == 1 else None


def run(symbols: Iterable[str], client: httpx.Client, today: date, sleep: Callable[[float], None] = time.sleep, *,
        now: datetime | None = None, clock: Callable[[], float] | None = None,
        universe_counts: Mapping[str, int] | None = None, budget_s: float = TIME_BUDGET_S) -> str:
    """Fill `perp_oi_cex` for coins that Binance does not list. Returns one fixed-token line."""
    now_utc = (now or datetime(today.year, today.month, today.day, 7, 30, tzinfo=timezone.utc)).astimezone(timezone.utc)
    clk = clock or time.time
    deadline = clk() + float(budget_s)
    venue_on = {"bybit": pt_sources.permits(BYBIT_SOURCE_ID, "collect"),
                "okx": pt_sources.permits(OKX_SOURCE_ID, "collect")}
    if not any(venue_on.values()):
        return "skipped unapproved"
    halt_of = {"bybit": HALT_BYBIT, "okx": HALT_OKX}
    stopped: dict[str, str] = {}
    for v, h in halt_of.items():
        halted, reason = source_halt.is_halted(h, now_utc)
        if halted:
            stopped[v] = f"halted-{reason or 'rate-limit'}"
    binance = perp_symbols.perp_names("binance", today)
    if binance is None:
        return "skipped no-venue-list"
    bybit = perp_symbols.perp_markets("bybit", today)          # None: stale or missing list
    counts = universe_counts or {}
    syms = [s for s in dict.fromkeys(str(x).strip().upper() for x in symbols if str(x).strip())
            if counts.get(s, 1) <= 1 and tm.canonical(s) not in binance]
    yesterday = today - timedelta(days=1)
    written = coins = incomplete = 0
    used = {"bybit": 0, "okx": 0}
    okx_list: list[str] | None = None
    timed_out = False
    for sym in syms:
        if clk() >= deadline:
            timed_out = True
            break
        start = _start_day(sym, today)
        if start is None or bybit is None:
            continue                                   # up to date, or no fresh Bybit list to choose a venue
        canon = tm.canonical(sym)
        venue = "bybit" if canon in bybit else "okx"
        if not venue_on[venue] or venue in stopped:
            continue
        try:
            if venue == "bybit":
                raw = _one(bybit.get(canon))
                if raw is None:
                    continue                           # two Bybit contracts for one coin: never guess
                series = bybit_series(client, f"{raw}USDT", start, today, clk, sleep)
            else:
                if okx_list is None:
                    okx_list = okx_swaps(client, clk, sleep)
                    if okx_list:
                        write_okx_venue_list(okx_list, today)
                insts = [i for i in okx_list if tm.canonical(i.split("-")[0]) == canon]
                if len(insts) != 1:
                    continue
                series = okx_series(client, insts[0], start, today, clk, sleep)
        except Stop as exc:
            stopped[venue] = exc.reason
            if exc.reason.startswith("http-"):
                source_halt.halt(halt_of[venue], now_utc, reason=exc.reason)
            continue
        except Incomplete:
            incomplete += 1
            if venue == "okx" and okx_list is None:
                okx_list = []                          # the OKX list failed: no OKX coin this run
            continue
        used[venue] += 1
        if not series:
            continue
        rows = [(d, v, d < yesterday, venue, {"window_end_utc": now_utc.isoformat()})
                for d, v in sorted(series.items())]
        w = web_evidence.commit_points(STORE_NAME, sym, rows, now=now_utc, method=f"{venue}-oi-1d", positive=True)
        written += w
        coins += 1 if w else 0
    stop_tok = ",".join(f"{v}:{r}" for v, r in sorted(stopped.items())) or ("time" if timed_out else "none")
    status = "ok" if not stopped and not timed_out and not incomplete else "partial"
    return (f"{status} bybit={used['bybit']} okx={used['okx']} coins={coins} written={written} "
            f"incomplete={incomplete} stopped={stop_tok}")
