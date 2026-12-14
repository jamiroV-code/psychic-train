"""Owner-PC identity probe v2 (Phase 02 Step 0.10; contracts REF section 5 rules 2, 9-12). Read-only metadata.

Reads, for the registry coins plus the eligible list of the universe snapshot (rule 12.3):
  - Binance spot and USD-M `exchangeInfo`, Bybit `instruments-info` (spot and linear), Hyperliquid `meta`;
  - the independent mapping: CoinGecko `GET /coins/{id}/tickers`, one exchange per request (`binance`,
    `bybit_spot`), paged until a page holds fewer than `COINGECKO_PAGE_SIZE` tickers, with a pause between requests;
  - for the perp rules: Binance `GET /fapi/v1/constituents` and Bybit `GET /v5/market/index-price-components` per
    candidate perp, then one burst of all-symbol price reads (Binance `premiumIndex` and spot `ticker/price`, Bybit
    spot `tickers`, Hyperliquid `metaAndAssetCtxs`), each with its read time. A burst that crosses a UTC minute is
    read again once; a pair of reads that still crosses one is a flag on the row.

Every host is checked against `sources.json` before a client exists (`sources.gated_client`): a source that is not
approved for `collect`, or a host not listed on its row, is refused and nothing is requested. The run stops at the
first HTTP 429 and writes what it has, marked as stopped.

Output (never anything else): `cache/pair_trading/identity_probe/<UTC date>/<HHMMSS>/proposal.json`
(registry-shaped proposed rows) and `report.md` (counts, requests per host and the difference list against the
reviewed registry). It never edits `identity.json`: `apply_approved()` turns the owner's approved difference keys
into the new registry document, and only the executor writes that, once, after the owner's review (Step 0.10f).

Proposal rules:
  - Spot (REF 5 rule 2): `verified` only when the venue lists the market as trading AND the CoinGecko tickers of that
    exchange name the same coin id with the same base and quote; otherwise `unverified`. A market under a lineage
    prior symbol is `legacy`.
  - Binance USD-M and Bybit linear perps (rule 9, method `venue-field`): active perpetual; the venue's own index
    constituents name a spot market verified for the coin (reviewed, or proposed in this run: then the perp carries
    `depends_on`); the multiplier from the venue (Bybit `multiplier` field; Binance the one power of ten within 0.5%
    of `indexPrice / spot price`, both read in the same UTC minute). Any disagreement is a flag and `unverified`.
  - Hyperliquid (rule 10, method `price-consistency`): only as a second venue of a coin with a rule-9 perp; the one
    power of ten within 1% of `oraclePx / spot price` must be 1,000 for a `k` name and 1 otherwise.
  - Hyperliquid quote (rule 11): USDT, except the names `HL_USDC_PERPS` (contract specifications page).
  - A multiplier other than 1 that only the base-asset spelling gives (`1000SHIB`, `SHIB1000`, `kPEPE`) leaves the
    row `unverified` with `MULTIPLIER_FLAG`.

Each run writes a new `<UTC date>/<HHMMSS>` directory and never overwrites an earlier run.

    uv run --project api python api/scripts/pair_trading_identity_probe.py [--sleep 15] [--limit N]
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from api.data import cache  # noqa: E402
from api.data.pair_trading import budget, identity, sources  # noqa: E402
from api.data.pair_trading import universe as pair_universe  # noqa: E402

QUOTES = ("USDT", "USDC", "USD")
# probe source id -> (bar source id the rows are proposed for, URL, unused); the probe source row gates the host
VENUE_LISTS = {
    "binance-spot-instruments": ("binance-spot", "https://api.binance.com/api/v3/exchangeInfo", set()),
    "binance-usdm-instruments": ("binance-usdm", "https://fapi.binance.com/fapi/v1/exchangeInfo", set()),
    "bybit-instruments": (None, "https://api.bybit.com/v5/market/instruments-info", set()),
    "hyperliquid-meta": ("hyperliquid-perp", "https://api.hyperliquid.xyz/info", set()),
}
COINGECKO = "coingecko-coin-detail"
COINGECKO_TICKERS_URL = "https://api.coingecko.com/api/v3/coins/{id}/tickers"
# Read 2026-11-19: "Tickers are paginated to 100 items per page"; `exchange_ids` is one "Exchange ID" (no list form
# documented), so one exchange per request.
COINGECKO_TICKERS_DOC = "https://docs.coingecko.com/v3.0.1/reference/coins-id-tickers"
COINGECKO_PAGE_SIZE = 100
# Owner approval 2026-11-19 (Phase 02 O-10): the free Demo-plan key, sent only as this header (never in the query
# string, never logged or written to a report), with a 1.5 s pause; keyless runs keep 15 s.
COINGECKO_KEY_ENV = "PAIR_TRADING_COINGECKO_DEMO_KEY"
COINGECKO_KEY_HEADER = "x-cg-demo-api-key"
KEYED_PAUSE = 1.5
KEYLESS_PAUSE = 15.0
SPOT_CG_EXCHANGE = {"binance-spot": "binance", "bybit-spot": "bybit_spot"}
# Rule 11, contract specifications read 2026-11-19: "the oracle price is denominated in USDT ... Currently, the only
# USDC-denominated perpetual contracts are PURR-USD and HYPE-USD".
HL_CONTRACT_SPEC_URL = "https://hyperliquid.gitbook.io/hyperliquid-docs/trading/contract-specifications"
HL_CONTRACT_SPEC_READ = "2026-11-19"
HL_USDC_PERPS = frozenset({"PURR", "HYPE"})
# Rule 9 and 10 reads. Documented weights re-read 2026-11-19: constituents 2; premiumIndex 10 without `symbol`;
# Binance spot ticker/price 4 without `symbol`; Hyperliquid info 20.
CONSTITUENTS_URL = "https://fapi.binance.com/fapi/v1/constituents"
PREMIUM_INDEX_URL = "https://fapi.binance.com/fapi/v1/premiumIndex"
SPOT_TICKER_URL = "https://api.binance.com/api/v3/ticker/price"
BYBIT_COMPONENTS_URL = "https://api.bybit.com/v5/market/index-price-components"
BYBIT_TICKERS_URL = "https://api.bybit.com/v5/market/tickers"
HL_INFO_URL = "https://api.hyperliquid.xyz/info"
# Exchange names in index constituents / components (case-insensitive) -> the spot source they can verify against.
# Any other exchange name never verifies a row.
INDEX_EXCHANGES = {"binance": "binance-spot", "bybit": "bybit-spot"}
PRICE_TICKER_REF = {"binance-spot": SPOT_TICKER_URL, "bybit-spot": f"{BYBIT_TICKERS_URL}?category=spot"}
RULE9_BOUND = 0.005
RULE10_BOUND = 0.01
POWERS = tuple(10 ** k for k in range(7))
RULE9_SOURCES = ("binance-usdm", "bybit-linear")
SPOT_ORDER = ("binance-spot", "bybit-spot")
MARKET_KEYS = ("source_id", "market", "kind", "quote", "multiplier", "status", "evidence", "listing_start",
               "valid_from", "valid_to", "flags")
COIN_KEYS = ("symbol", "alt_ids", "markets", "lineage")
MULTIPLIER_FLAG = "multiplier read from base-asset spelling; needs announcement"
_MULT = [(re.compile(r"^(1000000|10000|1000)([A-Z0-9]+)$"), 1, 2), (re.compile(r"^([A-Z0-9]+?)(1000000|10000|1000)$"), 2, 1),
         (re.compile(r"^k([A-Z0-9]+)$"), None, 1)]

Key = tuple  # (coin_id, source_id, market); a new coin entry is (coin_id, None, None)


class RateLimited(Exception):
    """HTTP 429: the run stops here."""


class Refused(Exception):
    """The source is not approved for collect, or the host is not on its row."""


@dataclass
class VenueMarket:
    source_id: str          # bar source id the row is proposed for
    market: str
    kind: str
    base: str               # venue base asset as given
    quote: str
    multiplier: int         # from the base-asset spelling
    coin_symbol: str        # base with the multiplier removed
    listing_ms: int | None
    evidence_ref: str
    active: bool = True     # rule 9.1 beyond the listing filter (Binance underlyingType COIN, Bybit not pre-listing)


@dataclass
class ProbeResult:
    started_at: str
    venues: dict[str, list[VenueMarket]] = field(default_factory=dict)
    venues_read: set[str] = field(default_factory=set)               # bar source ids whose venue list was read
    mapping: dict[str, list[dict]] = field(default_factory=dict)      # coin id -> CoinGecko tickers (projected)
    mapping_read: set[str] = field(default_factory=set)               # coin ids with every page of both exchanges
    constituents: dict[tuple[str, str], dict] = field(default_factory=dict)   # (source, perp) -> {ref, entries}
    prices: dict[str, dict[str, float]] = field(default_factory=dict)         # source -> market -> price
    price_read_at: dict[str, str] = field(default_factory=dict)
    price_attempts: int = 0
    calls: Counter = field(default_factory=Counter)
    refused: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    stopped: str | None = None
    keyed: bool = False                                               # the CoinGecko Demo key was used
    acquire_timeout_s: Callable[[], float] | None = None              # optional run-wide deadline hook (Slice B)


def split_multiplier(base: str) -> tuple[str, int]:
    """Venue base-asset field -> (coin symbol, units per contract)."""
    for rx, mult_group, sym_group in _MULT:
        m = rx.match(base)
        if m:
            return m.group(sym_group), 1000 if mult_group is None else int(m.group(mult_group))
    return base, 1


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Every probe host goes through the ledger (owner O-19, 2026-11-21: fapi.binance.com and api.hyperliquid.xyz rows for
# these verification calls). Weight per (host, path) as documented, re-read 2026-11-21: Binance spot exchangeInfo 20
# and ticker/price without symbol 4; USD-M exchangeInfo 1, constituents 2, premiumIndex without symbol 10; Hyperliquid
# `info` 20; Bybit and CoinGecko one request each.
LEDGER_HOSTS = ("api.coingecko.com", "api.binance.com", "fapi.binance.com", "api.bybit.com", "api.hyperliquid.xyz")
WEIGHTS = {("api.binance.com", "/api/v3/exchangeInfo"): 20, ("api.binance.com", "/api/v3/ticker/price"): 4,
           ("fapi.binance.com", "/fapi/v1/exchangeInfo"): 1, ("fapi.binance.com", "/fapi/v1/constituents"): 2,
           ("fapi.binance.com", "/fapi/v1/premiumIndex"): 10, ("api.hyperliquid.xyz", "/info"): 20}
USED_WEIGHT_HEADER = "X-MBX-USED-WEIGHT-1M"
KEY_REJECTED = "Demo key rejected"


def _get(res: ProbeResult, client: httpx.Client, method: str, url: str, **kw) -> dict | list:
    parts = urlsplit(url)
    host = parts.hostname
    weight = WEIGHTS.get((host, parts.path), 1)
    if host in LEDGER_HOSTS:
        timeout_s = 120.0 if res.acquire_timeout_s is None else min(120.0, max(0.0, res.acquire_timeout_s()))
        g = budget.acquire(host, weight, caller="identity-probe", timeout_s=timeout_s)
        if isinstance(g, budget.Refused):
            raise RateLimited(f"ledger refused {host}: {g.reason}")
    res.calls[host] += 1
    status, header = 0, None
    try:
        r = client.request(method, url, **kw)
        status = r.status_code
        h = r.headers.get(USED_WEIGHT_HEADER)
        header = int(h) if h and h.isdigit() and host in ("api.binance.com", "fapi.binance.com") else None
        if status == 429:
            raise RateLimited(f"{host} answered 429")
        if host == "api.coingecko.com" and status in (401, 403):   # REF 16.3: the run stops either way
            keyed = bool((kw.get("headers") or {}).get(COINGECKO_KEY_HEADER))
            raise RateLimited(KEY_REJECTED if keyed else f"{host} answered {status}")
        r.raise_for_status()
        return r.json()
    finally:
        if host in LEDGER_HOSTS:
            budget.report(host, used_weight_header=header, status=status)


def _client(source_id: str, url: str, factory: Callable[[], httpx.Client]) -> httpx.Client:
    host = urlsplit(url).hostname
    row = sources.load().get(source_id)
    if row is None or host not in row.hosts:
        raise Refused(f"{source_id}: host {host} is not on its approved row")
    client = sources.gated_client(source_id, "collect", factory)
    if client is None:
        raise Refused(f"{source_id}: not approved for collect")
    return client


class _Clients:
    """One gated client per probe source row and host, opened on first use; a refusal is recorded once."""

    def __init__(self, factory: Callable[[], httpx.Client], res: ProbeResult):
        self.factory, self.res = factory, res
        self.open: dict[tuple[str, str], httpx.Client] = {}
        self.refused: dict[tuple[str, str], str] = {}

    def get(self, sid: str, url: str) -> httpx.Client:
        key = (sid, urlsplit(url).hostname)
        if key in self.refused:
            raise Refused(self.refused[key])
        if key not in self.open:
            try:
                self.open[key] = _client(sid, url, self.factory)
            except Refused as exc:
                self.refused[key] = str(exc)
                self.res.refused.append(str(exc))
                raise
        return self.open[key]

    def close(self) -> None:
        for c in self.open.values():
            c.close()


def _binance(data: dict, source_id: str, kind: str, ref: str) -> list[VenueMarket]:
    out = []
    for s in data.get("symbols", []):
        if s.get("status") != "TRADING" or s.get("quoteAsset") not in QUOTES:
            continue
        if kind == "perp" and s.get("contractType") != "PERPETUAL":
            continue
        sym, mult = split_multiplier(s["baseAsset"])
        out.append(VenueMarket(source_id, s["symbol"], kind, s["baseAsset"], s["quoteAsset"], mult, sym,
                               s.get("onboardDate"), ref, kind == "spot" or s.get("underlyingType") == "COIN"))
    return out


def _bybit(data: dict, category: str, ref: str) -> list[VenueMarket]:
    out = []
    for s in (data.get("result") or {}).get("list", []):
        if s.get("status") != "Trading" or s.get("quoteCoin") not in QUOTES:
            continue
        if category == "linear" and s.get("contractType") != "LinearPerpetual":
            continue
        sym, mult = split_multiplier(s["baseCoin"])
        launch = s.get("launchTime")
        out.append(VenueMarket("bybit-linear" if category == "linear" else "bybit-spot", s["symbol"],
                               "perp" if category == "linear" else "spot", s["baseCoin"], s["quoteCoin"], mult, sym,
                               int(launch) if launch else None, ref, s.get("isPreListing") in (False, "false", None)
                               if category == "linear" else True))
    return out


def _hyperliquid(data: dict, ref: str) -> list[VenueMarket]:
    out = []
    for a in data.get("universe", []):
        if a.get("isDelisted"):
            continue
        sym, mult = split_multiplier(a["name"])
        quote = "USDC" if a["name"] in HL_USDC_PERPS else "USDT"
        out.append(VenueMarket("hyperliquid-perp", a["name"], "perp", a["name"], quote, mult, sym, None, ref))
    return out


def _venue_lists(res: ProbeResult, cl: _Clients) -> None:
    for sid, (_, url, _) in VENUE_LISTS.items():
        try:
            client = cl.get(sid, url)
        except Refused:
            continue
        try:
            if sid == "binance-spot-instruments":
                res.venues[sid] = _binance(_get(res, client, "GET", url), "binance-spot", "spot", url)
                res.venues_read.add("binance-spot")
            elif sid == "binance-usdm-instruments":
                res.venues[sid] = _binance(_get(res, client, "GET", url), "binance-usdm", "perp", url)
                res.venues_read.add("binance-usdm")
            elif sid == "bybit-instruments":
                rows = []
                for cat in ("spot", "linear"):
                    rows += _bybit(_get(res, client, "GET", url, params={"category": cat, "limit": 1000}), cat,
                                   f"{url}?category={cat}")
                res.venues[sid] = rows
                res.venues_read |= {"bybit-spot", "bybit-linear"}
            else:
                res.venues[sid] = _hyperliquid(_get(res, client, "POST", url, json={"type": "meta"}), url)
                res.venues_read.add("hyperliquid-perp")
        except httpx.HTTPError as exc:
            res.errors.append(f"{sid}: {type(exc).__name__}: {exc}")


STOPPED = "stopped by the collector"


def _coingecko(res: ProbeResult, cl: _Clients, coin_ids: list[str], sleep: Callable[[float], None],
               pause: float, key: str | None, stop=None, pulse: Callable[[], None] | None = None) -> None:
    headers = {COINGECKO_KEY_HEADER: key} if key else {}
    try:
        client = cl.get(COINGECKO, COINGECKO_TICKERS_URL.format(id="x"))
    except Refused:
        return
    n = 0
    for cid in coin_ids:
        if stop is not None and stop.is_set():
            raise RateLimited(STOPPED)
        if pulse is not None:
            pulse()
        pulse_stopped = stop is not None and stop.is_set()
        tickers, complete = [], True
        for exchange in SPOT_CG_EXCHANGE.values():
            page = 1
            while True:
                if n:
                    wait_s = pause if res.acquire_timeout_s is None else min(pause, max(0.0, res.acquire_timeout_s()))
                    sleep(wait_s)
                if not pulse_stopped and stop is not None and stop.is_set():
                    raise RateLimited(STOPPED)
                n += 1
                try:
                    doc = _get(res, client, "GET", COINGECKO_TICKERS_URL.format(id=cid),
                               params={"exchange_ids": exchange, "page": page}, headers=headers)
                except httpx.HTTPError as exc:
                    res.errors.append(f"{COINGECKO} {cid} {exchange} page {page}: {type(exc).__name__}: {exc}")
                    complete = False
                    break
                rows = doc.get("tickers") or []
                tickers += [{"base": str(t.get("base", "")).upper(), "target": str(t.get("target", "")).upper(),
                             "venue": (t.get("market") or {}).get("identifier"), "coin_id": t.get("coin_id")}
                            for t in rows]
                if len(rows) < COINGECKO_PAGE_SIZE:
                    break
                page += 1
        res.mapping[cid] = tickers
        if complete:
            res.mapping_read.add(cid)


def _index_lists(res: ProbeResult, cl: _Clients, symbols: set[str]) -> None:
    for sid, url in (("binance-usdm-instruments", CONSTITUENTS_URL), ("bybit-instruments", BYBIT_COMPONENTS_URL)):
        perps = [m for m in res.venues.get(sid, []) if m.source_id in RULE9_SOURCES and m.active
                 and m.coin_symbol in symbols]
        if not perps:
            continue
        try:
            client = cl.get(sid, url)
        except Refused:
            continue
        for m in perps:
            try:
                if m.source_id == "binance-usdm":
                    doc = _get(res, client, "GET", url, params={"symbol": m.market})
                    entries = [{"exchange": e.get("exchange"), "symbol": sym, "factor": factor}
                               for e in doc.get("constituents") or []
                               for sym, factor in [binance_constituent(str(e.get("symbol") or ""))]]
                    ref = f"{url}?symbol={m.market}"
                else:
                    doc = _get(res, client, "GET", url, params={"indexName": m.market})
                    entries = [{"exchange": e.get("exchange"), "symbol": e.get("spotPair"),
                                "multiplier": e.get("multiplier")}
                               for e in (doc.get("result") or {}).get("components") or []]
                    ref = f"{url}?indexName={m.market}"
            except httpx.HTTPError as exc:
                res.errors.append(f"{sid} {m.market}: {type(exc).__name__}: {exc}")
                continue
            res.constituents[(m.source_id, m.market)] = {"ref": ref, "entries": entries}


def _num(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x > 0 else None


def _parse_prices(key: str, doc) -> dict[str, float]:
    if key == "binance-usdm":
        pairs = ((r.get("symbol"), r.get("indexPrice")) for r in doc if isinstance(r, dict))
    elif key == "binance-spot":
        pairs = ((r.get("symbol"), r.get("price")) for r in doc if isinstance(r, dict))
    elif key == "bybit-spot":
        pairs = ((r.get("symbol"), r.get("lastPrice")) for r in (doc.get("result") or {}).get("list") or [])
    else:
        meta, ctxs = doc
        pairs = ((a.get("name"), c.get("oraclePx")) for a, c in zip(meta.get("universe", []), ctxs))
    return {s: p for s, v in pairs if s and (p := _num(v)) is not None}


_BURST = (("binance-usdm", "binance-usdm-instruments", PREMIUM_INDEX_URL, "GET", {}),
          ("binance-spot", "binance-spot-instruments", SPOT_TICKER_URL, "GET", {}),
          ("bybit-spot", "bybit-instruments", BYBIT_TICKERS_URL, "GET", {"params": {"category": "spot"}}),
          ("hyperliquid-perp", "hyperliquid-meta", HL_INFO_URL, "POST", {"json": {"type": "metaAndAssetCtxs"}}))


def _price_burst(res: ProbeResult, cl: _Clients, clock: Callable[[], datetime]) -> None:
    """All-symbol price reads in one burst; read once more when the burst crossed a UTC minute (E3)."""
    for attempt in (1, 2):
        prices, read_at = {}, {}
        for key, sid, url, method, kw in _BURST:
            try:
                client = cl.get(sid, url)
            except Refused:
                continue
            try:
                doc = _get(res, client, method, url, **kw)
                read_at[key] = _iso(clock())
                prices[key] = _parse_prices(key, doc)
            except (httpx.HTTPError, ValueError, TypeError, AttributeError) as exc:
                res.errors.append(f"price read {key}: {type(exc).__name__}: {exc}")
        res.prices, res.price_read_at, res.price_attempts = prices, read_at, attempt
        if len({t[:16] for t in read_at.values()}) <= 1:
            return


def probe(coins: dict[str, str], *, factory: Callable[[], httpx.Client], sleep: Callable[[float], None] = time.sleep,
          pause: float | None = None, clock: Callable[[], datetime] = _utcnow, stop=None,
          pulse: Callable[[], None] | None = None,
          acquire_timeout_s: Callable[[], float] | None = None) -> ProbeResult:
    """`coins`: CoinGecko id -> symbol, in request order. `pause` defaults by whether the Demo key is set. `stop` (an
    event) ends the run between coins and steps with `STOPPED`; `pulse` runs once per coin (the collector heartbeat)."""
    key = os.environ.get(COINGECKO_KEY_ENV) or None
    pause = pause if pause is not None else (KEYED_PAUSE if key else KEYLESS_PAUSE)
    res = ProbeResult(started_at=_iso(clock()), keyed=bool(key), acquire_timeout_s=acquire_timeout_s)
    cl = _Clients(factory, res)
    try:
        _venue_lists(res, cl)
        _coingecko(res, cl, list(coins), sleep, pause, key, stop, pulse)
        for step in (lambda: _index_lists(res, cl, set(coins.values())), lambda: _price_burst(res, cl, clock)):
            if stop is not None and stop.is_set():
                raise RateLimited(STOPPED)
            step()
    except RateLimited as exc:
        res.stopped = str(exc)
    finally:
        cl.close()
    return res


# --- proposal ----------------------------------------------------------------------------------------------------

def _iso_ms(ms: int | None) -> tuple[str | None, str | None]:
    if not ms:
        return None, None
    at = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
    return at.date().isoformat(), at.strftime("%Y-%m-%dT%H:%M:%SZ")


def _row(m: VenueMarket, status: str, method: str, ref: str, today: str, multiplier: float, flags: list[str],
         depends_on: Iterable[Key] = ()) -> dict:
    d, at = _iso_ms(m.listing_ms)
    return {"source_id": m.source_id, "market": m.market, "kind": m.kind, "quote": m.quote,
            "multiplier": multiplier, "status": status,
            "evidence": {"method": method, "ref": ref, "checked_at": today},
            "listing_start": {"date": d, "at": at, "basis": "venue-onboard-field" if at else "unknown"},
            "valid_from": None, "valid_to": None, "flags": flags, "depends_on": [list(k) for k in depends_on]}


def _unverified(m: VenueMarket, today: str, flags: list[str]) -> dict:
    return _row(m, "unverified", "venue-field", m.evidence_ref, today, m.multiplier,
                flags + ([MULTIPLIER_FLAG] if m.multiplier != 1 else []))


def _candidates(a: float, p: float, bound: float) -> list[int]:
    return [k for k in POWERS if abs(a / (k * p) - 1) <= bound]


def _power_of_ten(v) -> int | None:
    x = _num(v)
    return next((k for k in POWERS if x == k), None)


def binance_constituent(raw: str) -> tuple[str, int | None]:
    """Binance constituent symbol -> (spot symbol, factor). Real shape 2026-11-19: `SHIBUSDT*1000` for a
    thousand-unit contract; a non-numeric tail (`BNBFDUSD*FDUSDUSDT`, a cross) is left whole and matches no row."""
    head, _, tail = raw.partition("*")
    return (head, int(tail)) if tail.isdigit() else (raw, None)


def _same_minute(res: ProbeResult, a: str, b: str) -> bool:
    ta, tb = res.price_read_at.get(a), res.price_read_at.get(b)
    return bool(ta and tb and ta[:16] == tb[:16])


def _rule9(cid: str, m: VenueMarket, res: ProbeResult, spot_ok: dict, today: str) -> dict:
    flags: list[str] = []
    if not m.active:
        flags.append("not an active perpetual (rule 9.1)")
    c = res.constituents.get((m.source_id, m.market))
    matched, others = [], set()
    if c is None:
        flags.append("index constituents not read")
    elif not c["entries"]:
        flags.append("index constituent list is empty")
    else:
        for e in c["entries"]:
            src = INDEX_EXCHANGES.get(str(e.get("exchange") or "").lower())
            owner = spot_ok.get((src, e.get("symbol"))) if src else None
            if owner is None:
                continue
            if owner[0] == cid:
                matched.append(((cid, src, e["symbol"]), owner[1], e))
            else:
                others.add(owner[0])
        if others:
            flags.append(f"index constituents name another coin: {', '.join(sorted(others))}")
        if not matched:
            flags.append("no index constituent is a verified spot market of this coin")
    mult = None
    if matched and not others:
        ms: set[int] = set()
        if m.source_id == "bybit-linear":
            for _, _, e in matched:
                v = _power_of_ten(e.get("multiplier"))
                if v is None:
                    flags.append(f"Bybit multiplier {e.get('multiplier')!r} is not a power of ten")
                else:
                    ms.add(v)
        else:
            idx = res.prices.get("binance-usdm", {}).get(m.market)
            if idx is None:
                flags.append("premiumIndex indexPrice not read")
            for key, _, e in matched:
                p = res.prices.get(key[1], {}).get(key[2])
                if idx is None or p is None:
                    if p is None:
                        flags.append(f"no ticker price for {key[1]} {key[2]}")
                    continue
                if not _same_minute(res, "binance-usdm", key[1]):
                    flags.append(f"index price and {key[1]} price not read in the same UTC minute")
                    continue
                found = _candidates(idx, p, RULE9_BOUND)
                if len(found) != 1:
                    flags.append(f"no single power of ten within 0.5% for {key[2]} ({found or 'none'})")
                else:
                    ms.add(found[0])
                    if e.get("factor") is not None and e["factor"] != found[0]:
                        flags.append(f"constituent factor {e['factor']} disagrees with the ratio multiplier "
                                     f"{found[0]} for {key[2]}")
        if len(ms) > 1:
            flags.append(f"multiplier candidates disagree: {sorted(ms)}")
        elif len(ms) == 1 and not flags:
            mult = ms.pop()
    if mult is not None and m.multiplier != mult:
        flags.append(f"base-asset spelling {m.base} disagrees with venue multiplier {mult}")
    if flags or mult is None:
        return _unverified(m, today, flags)
    deps = [] if any(reviewed for _, reviewed, _ in matched) else [k for k, _, _ in matched]
    return _row(m, "verified", "venue-field", c["ref"], today, mult, [], deps)


def _rule10(cid: str, m: VenueMarket, res: ProbeResult, perps9: list[tuple[Key, bool]],
            spots: list[tuple[Key, bool, str]], today: str) -> dict:
    flags: list[str] = []
    if not perps9:
        flags.append("no Binance USD-M or Bybit linear perp verified under rule 9")
    oracle = res.prices.get("hyperliquid-perp", {}).get(m.market)
    ranked = sorted(spots, key=lambda s: (s[2] != "USDT", SPOT_ORDER.index(s[0][1])))
    spot = next((s for s in ranked if res.prices.get(s[0][1], {}).get(s[0][2]) is not None), None)
    expected = 1000 if m.market.startswith("k") else 1
    mult = None
    if oracle is None:
        flags.append("oraclePx not read")
    if spot is None:
        flags.append("no verified spot market with a ticker price")
    if oracle is not None and spot is not None:
        p = res.prices[spot[0][1]][spot[0][2]]
        if not _same_minute(res, "hyperliquid-perp", spot[0][1]):
            flags.append(f"oraclePx and {spot[0][1]} price not read in the same UTC minute")
        else:
            found = _candidates(oracle, p, RULE10_BOUND)
            if len(found) != 1:
                flags.append(f"no single power of ten within 1% ({found or 'none'})")
            elif found[0] != expected:
                flags.append(f"multiplier {found[0]} does not fit the name {m.market} (expected {expected})")
            else:
                mult = found[0]
    if flags or mult is None:
        return _unverified(m, today, flags)
    deps = [] if any(rev for _, rev in perps9) else [k for k, _ in perps9]
    if not spot[1]:
        deps.append(spot[0])
    ref = (f"{HL_INFO_URL} metaAndAssetCtxs read {res.price_read_at['hyperliquid-perp']}; "
           f"{PRICE_TICKER_REF[spot[0][1]]} {spot[0][2]} read {res.price_read_at[spot[0][1]]}")
    return _row(m, "verified", "price-consistency", ref, today, mult, [], deps)


def propose(reg: identity.Registry, res: ProbeResult, today: str, *, new_coins: dict[str, str] | None = None,
            universe_info: dict | None = None) -> dict:
    """Registry-shaped proposal for every registry coin plus `new_coins` (id -> symbol, eligible coins with no
    registry entry): every venue market whose coin symbol (or a lineage prior symbol) is the coin's symbol."""
    entries = {cid: (c.symbol, list(c.alt_ids), {r.prior_symbol for r in c.lineage},
                     [r.model_dump() for r in c.lineage]) for cid, c in reg.coins.items()}
    for cid, sym in (new_coins or {}).items():
        entries[cid] = (sym, [], set(), [])
    venue_rows = [m for rows in res.venues.values() for m in rows]
    id_owner = {i: cid for cid, (_, alt, _, _) in entries.items() for i in (cid, *alt)}
    new_alt: dict[str, list[str]] = {}
    coin_flags: dict[str, list[str]] = {}
    spot_ok: dict[tuple[str, str], tuple[str, bool]] = {}
    perp9_reviewed: dict[str, list[Key]] = {}
    for cid, c in reg.coins.items():
        for r in c.markets:
            if r.status == "verified" and r.valid_to is None:
                if r.kind == "spot":
                    spot_ok.setdefault((r.source_id, r.market), (cid, True))
                elif r.source_id in RULE9_SOURCES:
                    perp9_reviewed.setdefault(cid, []).append((cid, r.source_id, r.market))

    rows: dict[str, dict[tuple[str, str], dict | VenueMarket]] = {}
    for cid, (sym, alt_ids, priors, _) in entries.items():
        mapped = res.mapping.get(cid, [])
        own = {cid, *alt_ids}
        new_alt[cid], coin_flags[cid] = [], []
        for other in sorted({t["coin_id"] for t in mapped if t["base"] == sym and t["coin_id"]} - own):
            if id_owner.get(other, cid) != cid:
                coin_flags[cid].append(f"CoinGecko names this coin {other}, already used by {id_owner[other]}")
            else:
                new_alt[cid].append(other)              # a second id form: proposed as an alt_id
        out = rows[cid] = {}
        for m in venue_rows:
            if m.coin_symbol != sym and m.coin_symbol not in priors:
                continue
            if m.coin_symbol in priors:
                out[(m.source_id, m.market)] = _row(m, "legacy", "venue-field", m.evidence_ref, today, m.multiplier,
                                                    [MULTIPLIER_FLAG] if m.multiplier != 1 else [])
            elif m.kind == "spot":
                ids = {t["coin_id"] for t in mapped if t["venue"] == SPOT_CG_EXCHANGE.get(m.source_id)
                       and t["base"] == m.base and t["target"] == m.quote}
                via_alt = sorted(ids & set(new_alt[cid]))
                if (ids & own or via_alt) and m.multiplier == 1:
                    deps = [] if ids & own else [(cid, "alt_id", via_alt[0])]
                    out[(m.source_id, m.market)] = _row(m, "verified", "third-party-mapping", m.evidence_ref, today,
                                                        1, [], deps)
                    spot_ok.setdefault((m.source_id, m.market), (cid, False))
                else:
                    out[(m.source_id, m.market)] = _unverified(m, today, [])
            else:
                out[(m.source_id, m.market)] = m           # perp: decided below

    for cid, out in rows.items():                          # rule 9
        for k, m in out.items():
            if isinstance(m, VenueMarket) and m.source_id in RULE9_SOURCES:
                out[k] = _rule9(cid, m, res, spot_ok, today)
    quote = {(r.source_id, r.market): r.quote for c in reg.coins.values() for r in c.markets}
    quote.update({k: r["quote"] for out in rows.values() for k, r in out.items() if isinstance(r, dict)})
    for cid, out in rows.items():                          # rule 10
        perps9 = [((cid, *k), False) for k, r in out.items() if isinstance(r, dict)
                  and k[0] in RULE9_SOURCES and r["status"] == "verified"
                  and (cid, *k) not in perp9_reviewed.get(cid, [])]
        perps9 += [(k, True) for k in perp9_reviewed.get(cid, [])]
        spots = [((cid, s, mk), reviewed, quote.get((s, mk), "")) for (s, mk), (owner, reviewed) in spot_ok.items()
                 if owner == cid]
        for k, m in out.items():
            if isinstance(m, VenueMarket):
                out[k] = _rule10(cid, m, res, perps9, spots, today) if m.source_id == "hyperliquid-perp" \
                    else _unverified(m, today, [])

    coins = {}
    for cid, (sym, alt_ids, _, lineage) in entries.items():
        new = cid not in reg.coins
        coins[cid] = {"symbol": sym, "alt_ids": alt_ids + new_alt.get(cid, []), "markets": list(rows[cid].values()),
                      "lineage": lineage,
                      "flags": (["new entry from the universe row"] if new else []) + coin_flags.get(cid, []),
                      "mapping_read": cid in res.mapping_read, "proposed_new": new}
    return {"as_of": today, "status": "proposed", "probe_started_at": res.started_at, "stopped": res.stopped,
            "refused": res.refused, "errors": res.errors, "calls": dict(sorted(res.calls.items())),
            "venues_read": sorted(res.venues_read),
            "price_reads": {"attempts": res.price_attempts, "read_at": res.price_read_at},
            "hyperliquid_quote": {"url": HL_CONTRACT_SPEC_URL, "read": HL_CONTRACT_SPEC_READ,
                                  "usdc": sorted(HL_USDC_PERPS)},
            "coingecko_tickers": {"url": COINGECKO_TICKERS_DOC, "page_size": COINGECKO_PAGE_SIZE,
                                  "exchanges": list(SPOT_CG_EXCHANGE.values()), "keyed": res.keyed},
            "universe": universe_info or {"reason": None, "as_of": None, "eligible": 0, "new_coins": [],
                                          "without_id": []},
            "coins": coins}


# --- differences and the owner-approved apply ----------------------------------------------------------------------

def _doc(reg) -> dict:
    return reg.model_dump() if isinstance(reg, BaseModel) else reg


# Keys the owner rejected by a recorded decision. A later run that proposes the same change lists it as previously
# rejected (still visible, never a new difference, never applied without a new approval).
_USD_ROWS = "Phase 02 0.10f owner decision 2026-11-19: USD-quoted spot rows stay unverified (thin fiat markets)"
OWNER_REJECTED: dict[tuple, dict] = {
    (cid, sid, mkt): {"date": "2026-11-19", "decision": _USD_ROWS, "to": "verified"}
    for cid, sid, mkt in (("bitcoin", "binance-spot", "BTCUSD"), ("ethereum", "binance-spot", "ETHUSD"),
                          ("binancecoin", "binance-spot", "BNBUSD"), ("solana", "binance-spot", "SOLUSD"),
                          ("bitcoin", "bybit-spot", "BTCUSD"), ("ethereum", "bybit-spot", "ETHUSD"))}


def differences(reg, proposal: dict) -> list[dict]:
    """Rows added, status, quote and multiplier changes, rows removed (only for a source whose venue list was read)
    and new coin entries, against the reviewed registry, each keyed by (coin_id, source_id, market)."""
    doc = _doc(reg)
    read = set(proposal.get("venues_read", []))
    out = []
    for cid, p in proposal["coins"].items():
        old = doc["coins"].get(cid)
        if old is None:
            out.append({"key": (cid, None, None), "kind": "coin-added", "from": None, "to": p["symbol"]})
        for alt in p.get("alt_ids", []):
            if alt not in (old or {}).get("alt_ids", []):
                out.append({"key": (cid, "alt_id", alt), "kind": "alt-id-added", "from": None, "to": alt})
        old_rows = {(r["source_id"], r["market"]): r for r in (old or {}).get("markets", [])}
        new_rows = {(r["source_id"], r["market"]): r for r in p["markets"]}
        for k, r in new_rows.items():
            o = old_rows.get(k)
            if o is None:
                out.append({"key": (cid, *k), "kind": "row-added", "from": None, "to": r["status"]})
                continue
            for f in ("status", "quote", "multiplier"):
                if o[f] != r[f]:
                    d = {"key": (cid, *k), "kind": f"{f}-change", "from": o[f], "to": r[f]}
                    rej = OWNER_REJECTED.get((cid, *k))
                    if f == "status" and rej and rej["to"] == r[f]:
                        d["previously_rejected"] = {"date": rej["date"], "decision": rej["decision"]}
                    out.append(d)
        for k, o in old_rows.items():
            if k not in new_rows and o["source_id"] in read:
                out.append({"key": (cid, *k), "kind": "row-removed", "from": o["status"], "to": None})
    return out


def apply_approved(doc, proposal: dict, approved_keys: Iterable) -> dict:
    """The new registry document: approved differences applied, nothing else. A perp whose `depends_on` row is not
    written is not written either; a new coin's rows need the coin key too. `status` is kept; proposal-only keys
    (`depends_on`, `mapping_read`, coin-level `flags`, `proposed_new`) are dropped. Writes nothing."""
    doc = _doc(doc)
    approved = {tuple(k) for k in approved_keys}
    diffs = differences(doc, proposal)
    coins_added = {d["key"][0] for d in diffs if d["kind"] == "coin-added" and d["key"] in approved}
    take = {d["key"] for d in diffs if d["kind"] != "coin-added" and d["key"] in approved
            and (d["key"][0] in doc["coins"] or d["key"][0] in coins_added)}
    proposed = {(cid, r["source_id"], r["market"]): r for cid, p in proposal["coins"].items() for r in p["markets"]}
    while True:
        drop = {k for k in take if k in proposed
                and any(tuple(d) not in take for d in proposed[k].get("depends_on", []))}
        if not drop:
            break
        take -= drop
    out = copy.deepcopy(doc)
    for cid in coins_added:
        p = proposal["coins"][cid]
        out["coins"][cid] = {"symbol": p["symbol"], "alt_ids": list(p["alt_ids"]), "markets": [],
                             "lineage": copy.deepcopy(p["lineage"])}
    for cid, coin in out["coins"].items():
        markets, seen = [], set()
        for r in coin["markets"]:
            k = (cid, r["source_id"], r["market"])
            if k not in take:
                markets.append(r)
                continue
            seen.add(k)
            if k in proposed:                               # changed; a removed row is simply not kept
                markets.append({f: copy.deepcopy(proposed[k][f]) for f in MARKET_KEYS if f in proposed[k]})
        for k, r in proposed.items():
            if k[0] == cid and k in take and k not in seen:
                markets.append({f: copy.deepcopy(r[f]) for f in MARKET_KEYS if f in r})
        alt_ids = list(coin.get("alt_ids", [])) + [k[2] for k in sorted(take) if k[0] == cid and k[1] == "alt_id"
                                                   and k[2] not in coin.get("alt_ids", [])]
        out["coins"][cid] = {f: coin[f] for f in COIN_KEYS if f in coin} | {"markets": markets, "alt_ids": alt_ids}
    return out


# --- report and run ----------------------------------------------------------------------------------------------

def _k(key) -> str:
    return " / ".join(str(x) for x in key if x is not None)


def report(reg: identity.Registry, proposal: dict) -> str:
    uni = proposal.get("universe") or {}
    hq = proposal.get("hyperliquid_quote") or {}
    cg = proposal.get("coingecko_tickers") or {}
    pr = proposal.get("price_reads") or {}
    lines = [f"# Identity probe v2 {proposal['as_of']}", "",
             f"- started: {proposal['probe_started_at']}",
             f"- stopped early: {proposal['stopped'] or 'no'}",
             f"- refused sources: {', '.join(proposal['refused']) or 'none'}",
             f"- errors: {len(proposal['errors'])}",
             f"- requests per host: {', '.join(f'{h} {n}' for h, n in proposal.get('calls', {}).items()) or 'none'}",
             f"- universe: {uni.get('reason')} snapshot {uni.get('as_of')}, {uni.get('eligible', 0)} eligible; "
             f"new registry entries proposed: {', '.join(uni.get('new_coins', [])) or 'none'}; "
             f"eligible without a CoinGecko id (no entry proposed): {', '.join(uni.get('without_id', [])) or 'none'}",
             f"- CoinGecko tickers: {cg.get('url')}, page size {cg.get('page_size')}, one exchange per request "
             f"({', '.join(cg.get('exchanges', []))})",
             f"- Hyperliquid quote: {hq.get('url')} read {hq.get('read')}: USDC for {', '.join(hq.get('usdc', []))}, "
             "USDT otherwise",
             f"- price reads (attempts {pr.get('attempts')}): "
             f"{', '.join(f'{k} {t}' for k, t in (pr.get('read_at') or {}).items()) or 'none'}", ""]
    counts: dict[str, Counter] = {}
    for p in proposal["coins"].values():
        for m in p["markets"]:
            counts.setdefault(m["source_id"], Counter())[m["status"]] += 1
    lines += ["## Proposed rows per source", "", "| source | verified | unverified | legacy |", "|---|---|---|---|"]
    lines += [f"| {s} | {c['verified']} | {c['unverified']} | {c['legacy']} |" for s, c in sorted(counts.items())]
    diffs = differences(reg, proposal)
    new = [d for d in diffs if "previously_rejected" not in d]
    old = [d for d in diffs if "previously_rejected" in d]
    lines += ["", f"## Differences against the reviewed registry ({len(new)} new, {len(old)} previously rejected)", "",
              "The owner approves by key; `apply_approved()` writes only approved keys.", "",
              "| key | kind | from | to |", "|---|---|---|---|"]
    lines += [f"| {_k(d['key'])} | {d['kind']} | {d['from']} | {d['to']} |" for d in new]
    if old:
        lines += ["", "### Previously rejected (shown again, not new; applied only with a new approval)", "",
                  "| key | kind | from | to | rejected on | decision |", "|---|---|---|---|---|---|"]
        lines += [f"| {_k(d['key'])} | {d['kind']} | {d['from']} | {d['to']} | {d['previously_rejected']['date']} | "
                  f"{d['previously_rejected']['decision']} |" for d in old]
    lines += ["", "## Perps verified by rules 9 and 10", "",
              "| coin | source | market | multiplier | method | depends on |", "|---|---|---|---|---|---|"]
    for cid, p in proposal["coins"].items():
        for m in p["markets"]:
            if m["kind"] == "perp" and m["status"] == "verified":
                lines.append(f"| {cid} | {m['source_id']} | {m['market']} | {m['multiplier']:g} | "
                             f"{m['evidence']['method']} | {'; '.join(_k(d) for d in m['depends_on']) or '-'} |")
    lines += ["", "## Coins", "", "| coin | symbol | committed rows | proposed rows | flags |", "|---|---|---|---|---|"]
    for cid, p in proposal["coins"].items():
        committed = ("new entry" if cid not in reg.coins else
                     ", ".join(f"{m.source_id}:{m.market}:{m.status}" for m in reg.coins[cid].markets) or "none")
        proposed = ", ".join(f"{m['source_id']}:{m['market']}:{m['status']}{'*' if m['flags'] else ''}"
                             for m in p["markets"]) or "none"
        mapping = "" if p["mapping_read"] else "mapping not read; "
        lines.append(f"| {cid} | {p['symbol']} | {committed} | {proposed} | {mapping}{'; '.join(p['flags'])} |")
    lines += ["", "`*` = the row carries flags (see proposal.json).",
              "", "This file and proposal.json are a proposal only. identity.json is changed only by the owner's "
                  "approval of the differences above (Phase 02 Step 0.10f)."]
    if proposal["errors"]:
        lines += ["", "## Errors", *[f"- {e}" for e in proposal["errors"]]]
    return "\n".join(lines) + "\n"


def out_dir(started: datetime) -> Path:
    """`<date>/<HHMMSS>` of the run start: a re-run never replaces an earlier proposal."""
    return (cache.CACHE_ROOT / "pair_trading" / "identity_probe" / started.date().isoformat()
            / started.strftime("%H%M%S"))


def _eligible(reg: identity.Registry, loader: Callable[[date], pair_universe.PairUniverse], today: date
              ) -> tuple[dict[str, str], dict]:
    """Eligible coins with no registry entry (rule 12.3) and the report facts; a row without a CoinGecko id gets no
    entry and is named."""
    known = set(reg.coins) | {a for c in reg.coins.values() for a in c.alt_ids}
    try:
        u = loader(today)
    except Exception as exc:  # noqa: BLE001 - the universe failing is reported, the registry coins still run
        return {}, {"reason": f"error: {type(exc).__name__}: {exc}", "as_of": None, "eligible": 0,
                    "new_coins": [], "without_id": []}
    new = {r.coin_id: r.symbol for r in u.coins if r.coin_id and r.coin_id not in known}
    return new, {"reason": u.reason, "as_of": u.as_of, "eligible": len(u.coins), "new_coins": list(new),
                 "without_id": [r.symbol for r in u.coins if not r.coin_id]}


def run(*, factory: Callable[[], httpx.Client], sleep: Callable[[float], None] = time.sleep,
        pause: float | None = None,
        limit: int | None = None, started: datetime | None = None, clock: Callable[[], datetime] = _utcnow,
        universe_loader: Callable[[date], pair_universe.PairUniverse] = pair_universe.load, stop=None,
        pulse: Callable[[], None] | None = None) -> Path:
    reg = identity.load_registry(overlay=False)
    started = started or _utcnow()
    d = out_dir(started)
    d.mkdir(parents=True, exist_ok=False)
    today = started.date().isoformat()
    new, info = _eligible(reg, universe_loader, started.date())
    coins = {cid: c.symbol for cid, c in reg.coins.items()} | new
    if limit:
        coins = dict(list(coins.items())[:limit])
        new = {k: v for k, v in new.items() if k in coins}
    res = probe(coins, factory=factory, sleep=sleep, pause=pause, clock=clock, stop=stop, pulse=pulse)
    proposal = propose(reg, res, today, new_coins=new, universe_info=info)
    cache._atomic_write_json(proposal, d / "proposal.json")
    (d / "report.md").write_text(report(reg, proposal), encoding="utf-8")
    return d


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sleep", type=float, default=None,
                    help=f"seconds between CoinGecko requests (default {KEYED_PAUSE} with the Demo key, "
                         f"{KEYLESS_PAUSE} without)")
    ap.add_argument("--limit", type=int, default=None, help="probe only the first N coins")
    args = ap.parse_args()
    d = run(factory=lambda: httpx.Client(timeout=20.0, headers={"User-Agent": "my_site identity probe"}),
            pause=args.sleep, limit=args.limit)
    print(f"proposal and report written to {d}")
    print(json.dumps({k: v for k, v in json.loads((d / "proposal.json").read_text()).items()
                      if k in ("stopped", "refused", "calls")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
