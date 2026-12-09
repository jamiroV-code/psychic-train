"""Bybit announcements and instruments diff (Phase 05a Step I1; contracts REF 6, 9, 11.1; CR-P05-1, CR-P05-5).

`bybit-announcements`: `GET /v5/announcements/index` (`locale=en-US`, one page). `bybit-instrument-changes`: one
`GET /v5/market/instruments-info` page per category (`spot`, `linear`, `limit=1000`), diffed against the stored
snapshot; the first snapshot is a baseline only (no listing items). Order for every call (`gated_get`, shared with
`status_incidents`): `ctx.permits` -> `sources.gated_client` -> `ctx.ledger.acquire` (a refusal sends nothing) ->
one request -> `ctx.ledger.report` in a `finally` (403/429 halt the host for every ledger caller). Allow-list
projection only: title, link, times, the venue's category key and tags; `description` and anything else is dropped
before a record exists. Reasons are `PAIR_TRADING_CLOSED_CODES`.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx

from api.data.pair_trading import budget, sources

SOURCE_ID = "bybit-announcements"
DIFF_SOURCE_ID = "bybit-instrument-changes"
HOST = "api.bybit.com"
ANNOUNCEMENTS_URL = "https://api.bybit.com/v5/announcements/index"
INSTRUMENTS_URL = "https://api.bybit.com/v5/market/instruments-info"
CATEGORIES = ("spot", "linear")
PAGE_LIMIT = 20
INSTRUMENTS_LIMIT = 1000
INSTRUMENTS_MAX_PAGES = 3                           # 3 x 1000 symbols per category; probe 2026-12-09: linear 955
TIMEOUT_S = 20.0
ACQUIRE_TIMEOUT_S = 30.0
RATE_CODES = (10006,)
TRADING = "Trading"

NOT_APPROVED = "source_not_approved"
BUDGET_EXHAUSTED = "budget_exhausted"
HALTED = "halted"
RATE_LIMITED = "rate_limited"
HTTP_4XX = "http_4xx"
HTTP_5XX = "http_5xx"
TIMED_OUT = "timeout"
NETWORK_ERROR = "network_error"
FORMAT = "source_unavailable"                    # body does not have the recorded shape
REASONS = (NOT_APPROVED, BUDGET_EXHAUSTED, HALTED, RATE_LIMITED, HTTP_4XX, HTTP_5XX, TIMED_OUT, NETWORK_ERROR,
           FORMAT)

# Venue category key -> neutral event type (design decision 8); an unmapped key is `other`.
EVENT_TYPES = {"new_crypto": "listing", "delistings": "delisting"}
VENUE_WIDE_KEYS = frozenset({"maintenance_updates"})
RECORD_FIELDS = ("title", "url", "published_at", "category", "source_tags", "starts_at", "ends_at",
                 "scheduled_for", "event_key")


@dataclass(frozen=True)
class Fetched:
    ok: bool
    reason: str
    requests: int
    status: int = 0
    body: dict | None = None


@dataclass
class AnnouncementsResult:
    ok: bool
    reason: str
    requests: int
    records: list[dict] = field(default_factory=list)
    format_failed: bool = False
    status: int = 0                              # HTTP status (probe print)
    body_keys: tuple[str, ...] = ()              # top-level keys of the body (probe shape print)


@dataclass
class InstrumentsResult:
    ok: bool
    reason: str
    requests: int
    snapshot: dict[str, dict] = field(default_factory=dict)
    complete: bool = True
    format_failed: bool = False
    status: int = 0
    body_keys: tuple[str, ...] = ()


def body_keys(body: dict | None) -> tuple[str, ...]:
    return tuple(sorted(body)) if isinstance(body, dict) else ()


def _new_client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_S, follow_redirects=False)


def gated_get(ctx, source_id: str, host: str, url: str, params: dict | None = None, *,
              client_factory: Callable[[], httpx.Client] | None = None,
              rate_limited: Callable[[dict], bool] | None = None) -> Fetched:
    """One gated, budgeted GET returning a JSON object. `rate_limited(body)` marks an in-body rate-limit answer,
    reported to the ledger as 429."""
    if not ctx.permits(source_id, "collect"):
        return Fetched(False, NOT_APPROVED, 0)
    client = sources.gated_client(source_id, "collect", client_factory or _new_client)
    if client is None:
        return Fetched(False, NOT_APPROVED, 0)
    with client:
        grant = ctx.ledger.acquire(host, 1, caller=source_id, timeout_s=ACQUIRE_TIMEOUT_S, clock=ctx.clock,
                                   sleep=ctx.sleep)
        if isinstance(grant, budget.Refused):
            return Fetched(False, HALTED if grant.reason == "halted" else BUDGET_EXHAUSTED, 0)
        status = 0
        try:
            r = client.get(url, params=params or {}, headers={"Accept": "application/json"})
            status = r.status_code
            if status == 403:
                return Fetched(False, HALTED, 1, status)
            if status == 429:
                return Fetched(False, RATE_LIMITED, 1, status)
            if status >= 400:
                return Fetched(False, HTTP_5XX if status >= 500 else HTTP_4XX, 1, status)
            try:
                body = r.json()
            except ValueError:
                return Fetched(False, FORMAT, 1, status)
            if not isinstance(body, dict):
                return Fetched(False, FORMAT, 1, status)
            if rate_limited is not None and rate_limited(body):
                status = 429
                return Fetched(False, RATE_LIMITED, 1, status)
            return Fetched(True, "", 1, status, body)
        except httpx.TimeoutException:
            return Fetched(False, TIMED_OUT, 1)
        except httpx.HTTPError:
            return Fetched(False, NETWORK_ERROR, 1)
        finally:
            ctx.ledger.report(host, used_weight_header=None, status=status, clock=ctx.clock)


def iso_ms(ms) -> str | None:
    """Epoch milliseconds (int or digit string) -> ISO-8601 Z; 0, empty or unreadable -> None."""
    try:
        v = int(ms)
    except (TypeError, ValueError):
        return None
    if v <= 0:
        return None
    return datetime.fromtimestamp(v / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def event_type(category: str | None) -> str:
    return EVENT_TYPES.get(category or "", "other")


def venue_wide(category: str | None) -> bool:
    return (category or "") in VENUE_WIDE_KEYS


def _bybit_rate(body: dict) -> bool:
    return body.get("retCode") in RATE_CODES


def _result_list(body: dict) -> tuple[list | None, dict]:
    if body.get("retCode") != 0 or not isinstance(body.get("result"), dict):
        return None, {}
    res = body["result"]
    lst = res.get("list")
    return (lst if isinstance(lst, list) else None), res


def _record(**kw) -> dict:
    return {k: kw.get(k) for k in RECORD_FIELDS}


def _announcement(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    title, url = raw.get("title"), raw.get("url")
    published = iso_ms(raw.get("publishTime")) or iso_ms(raw.get("dateTimestamp"))
    kind = raw.get("type")
    if not (isinstance(title, str) and title.strip() and isinstance(url, str) and url and published):
        return None
    tags = raw.get("tags")
    return _record(title=title, url=url, published_at=published,
                   category=kind.get("key") if isinstance(kind, dict) and isinstance(kind.get("key"), str) else None,
                   source_tags=[t for t in tags if isinstance(t, str)] if isinstance(tags, list) else [],
                   starts_at=iso_ms(raw.get("startDateTimestamp")), ends_at=iso_ms(raw.get("endDateTimestamp")),
                   scheduled_for=None, event_key="")


def fetch_announcements(ctx, *, client_factory: Callable[[], httpx.Client] | None = None) -> AnnouncementsResult:
    got = gated_get(ctx, SOURCE_ID, HOST, ANNOUNCEMENTS_URL, {"locale": "en-US", "page": 1, "limit": PAGE_LIMIT},
                    client_factory=client_factory, rate_limited=_bybit_rate)
    if not got.ok:
        return AnnouncementsResult(False, got.reason, got.requests, format_failed=got.reason == FORMAT,
                                   status=got.status)
    meta = {"status": got.status, "body_keys": body_keys(got.body)}
    lst, _ = _result_list(got.body)
    records = [_announcement(r) for r in lst] if lst is not None else None
    if records is None or any(r is None for r in records):
        return AnnouncementsResult(False, FORMAT, got.requests, format_failed=True, **meta)
    return AnnouncementsResult(True, "", got.requests, records, **meta)


def _instrument(raw) -> tuple[str, dict] | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("symbol"), str) or not isinstance(raw.get("status"), str):
        return None
    try:
        launch, delivery = int(raw.get("launchTime") or 0), int(raw.get("deliveryTime") or 0)
    except (TypeError, ValueError):
        return None
    return raw["symbol"], {"status": raw["status"], "base": raw.get("baseCoin"), "quote": raw.get("quoteCoin"),
                           "launch_ms": launch, "delivery_ms": delivery}


def fetch_instruments(ctx, category: str, *,
                      client_factory: Callable[[], httpx.Client] | None = None) -> InstrumentsResult:
    """Follows `nextPageCursor` up to INSTRUMENTS_MAX_PAGES pages; a cursor left after the cap is `complete=False`."""
    params, rows, requests, meta = {"category": category, "limit": INSTRUMENTS_LIMIT}, [], 0, {}
    for _ in range(INSTRUMENTS_MAX_PAGES):
        got = gated_get(ctx, DIFF_SOURCE_ID, HOST, INSTRUMENTS_URL, params, client_factory=client_factory,
                        rate_limited=_bybit_rate)
        requests += got.requests
        if not got.ok:
            return InstrumentsResult(False, got.reason, requests, format_failed=got.reason == FORMAT,
                                     status=got.status)
        meta = {"status": got.status, "body_keys": body_keys(got.body)}
        lst, res = _result_list(got.body)
        page = [_instrument(r) for r in lst] if lst is not None else None
        if page is None or any(r is None for r in page):
            return InstrumentsResult(False, FORMAT, requests, format_failed=True, **meta)
        rows += page
        cursor = res.get("nextPageCursor")
        if not cursor:
            return InstrumentsResult(True, "", requests, dict(rows), complete=True, **meta)
        params = {**params, "cursor": cursor}
    return InstrumentsResult(True, "", requests, dict(rows), complete=False, **meta)


def _trade_url(category: str, symbol: str, row: dict) -> str:
    if category == "spot":
        return f"https://www.bybit.com/en/trade/spot/{row.get('base')}/{row.get('quote')}"
    return f"https://www.bybit.com/trade/usdt/{symbol}"


def diff(prev: dict | None, cur: dict, category: str, now_iso: str, *, complete: bool) -> list[dict]:
    """Listing/delisting records between two snapshots. `prev is None` (first snapshot) is a baseline: nothing.
    An incomplete page never reads a missing symbol as delisted."""
    if prev is None:
        return []
    out = []
    for sym, row in cur.items():
        if row["status"] == TRADING and prev.get(sym, {}).get("status") != TRADING:
            at = iso_ms(row.get("launch_ms")) or now_iso
            out.append(_record(title=sym, url=_trade_url(category, sym, row), published_at=at, category="listing",
                               source_tags=[], starts_at=None, ends_at=None, scheduled_for=None,
                               event_key=f"{category}:listing:{at}"))
    for sym, row in prev.items():
        if row.get("status") != TRADING:
            continue
        now_row = cur.get(sym)
        if now_row is None and not complete:
            continue
        if now_row is None or now_row["status"] != TRADING:
            when = iso_ms((now_row or row).get("delivery_ms"))
            out.append(_record(title=sym, url=_trade_url(category, sym, now_row or row), published_at=now_iso,
                               category="delisting", source_tags=[], starts_at=None, ends_at=None,
                               scheduled_for=when, event_key=f"{category}:delisting:{now_iso}"))
    return out


def merge_snapshot(prev: dict | None, cur: dict, *, complete: bool) -> dict:
    """The snapshot to store: the page as read; an incomplete page keeps the earlier rows it did not show."""
    if complete or prev is None:
        return dict(cur)
    return {**prev, **cur}
