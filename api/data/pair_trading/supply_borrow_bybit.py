"""Bybit borrow sampling `bybit-margin` (Phase 06 Stage 2b, S2-E2; contracts REF 6, 9, 12.4 family B-3).

`GET https://api.bybit.com/v5/spot-margin-trade/data?vipLevel=No VIP` ("Get VIP Margin Data", keyless), documented at
https://bybit-exchange.github.io/docs/v5/spot-margin-uta/vip-margin . One call returns every coin; it is made once a
run by the daily archive task, never by the collector. The endpoint has no history: samples are our own forward-only
daily snapshots (`supply_store`), never back-filled.

Order: `sources.gated_client("bybit-margin", "collect")`, `budget.acquire("api.bybit.com", 1)` (a refusal sends
nothing), the request, `budget.report(...)` in a `finally`. HTTP 403 ("access too frequent") halts the host through
the ledger and is not retried. Allow-list per coin: `vipLevel, currency, borrowable, hourlyBorrowRate,
maxBorrowingAmount` (`collateralRatio`, `marginCollateral`, `liquidationOrder` dropped). `maxBorrowingAmount` is a
per-account cap at that VIP level, not a pool size; `borrowable=false` is kept as stated. A universe coin that Bybit
does not list is `not-covered`, never 0. Failure reasons are closed codes (`REASONS`).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

import httpx

from api.data.pair_trading import budget, sources, supply_store

SOURCE_ID = "bybit-margin"
HOST = "api.bybit.com"
URL = "https://api.bybit.com/v5/spot-margin-trade/data"
VIP_LEVEL = "No VIP"
FIELDS = ("vipLevel", "currency", "borrowable", "hourlyBorrowRate", "maxBorrowingAmount")
TIMEOUT_S = 20.0
ACQUIRE_TIMEOUT_S = 30.0

NOT_APPROVED = "source-not-approved"
BUDGET_REFUSED = "budget-refused"
ACCESS_DENIED = "http-403"                       # "access too frequent": stop, the ledger halts the host for 10 min
RATE_LIMITED = "rate-limited"
HTTP_4XX = "http_4xx"
HTTP_5XX = "http_5xx"
UNREADABLE = "unreadable-body"
API_ERROR = "api-error"                          # a non-zero retCode: unknown_error on display
TIMED_OUT = "timeout"
NETWORK_ERROR = "network_error"
REASONS = (NOT_APPROVED, BUDGET_REFUSED, ACCESS_DENIED, RATE_LIMITED, HTTP_4XX, HTTP_5XX, UNREADABLE, API_ERROR,
           TIMED_OUT, NETWORK_ERROR)
RATE_CODES = (10006,)


@dataclass(frozen=True)
class BorrowResult:
    ok: bool
    reason: str                                  # "" when ok, else one of REASONS
    requests: int
    rows: list[dict] = field(default_factory=list)
    not_covered: list[str] = field(default_factory=list)

    @property
    def state(self) -> str:
        return "ok" if self.ok else "source-unavailable"


def _fail(reason: str, requests: int) -> BorrowResult:
    return BorrowResult(False, reason, requests)


def _project(body: dict, coins: list[tuple[str, str]]) -> tuple[list[dict], list[str]]:
    listed: dict[str, dict] = {}
    for group in (body.get("result") or {}).get("vipCoinList") or []:
        if not isinstance(group, dict) or group.get("vipLevel") != VIP_LEVEL:
            continue
        for row in group.get("list") or []:
            if isinstance(row, dict) and isinstance(row.get("currency"), str):
                listed[row["currency"].upper()] = {"vipLevel": VIP_LEVEL,
                                                   **{k: row[k] for k in FIELDS[1:] if k in row}}
    rows, missing = [], []
    for coin_id, symbol in coins:
        got = listed.get(symbol.upper())
        if got is None:
            missing.append(coin_id)
        else:
            rows.append({"coin_id": coin_id, "symbol": symbol, **got})
    return rows, missing


def fetch(coins: list[tuple[str, str]], *, client_factory: Callable[[], httpx.Client] | None = None,
          timeout_s: float = ACQUIRE_TIMEOUT_S) -> BorrowResult:
    """One request for every coin; `coins` is `(coin_id, symbol)` of the universe."""
    client = sources.gated_client(SOURCE_ID, "collect", client_factory or (lambda: httpx.Client(timeout=TIMEOUT_S)))
    if client is None:
        return _fail(NOT_APPROVED, 0)
    with client:
        grant = budget.acquire(HOST, 1, caller=SOURCE_ID, timeout_s=timeout_s)
        if isinstance(grant, budget.Refused):
            return _fail(BUDGET_REFUSED, 0)
        status = 0
        try:
            r = client.get(URL, params={"vipLevel": VIP_LEVEL})
            status = r.status_code
            if status == 403:
                return _fail(ACCESS_DENIED, 1)
            if status == 429:
                return _fail(RATE_LIMITED, 1)
            if status >= 400:
                return _fail(HTTP_5XX if status >= 500 else HTTP_4XX, 1)
            try:
                body = r.json()
            except ValueError:
                return _fail(UNREADABLE, 1)
            if not isinstance(body, dict):
                return _fail(UNREADABLE, 1)
            if body.get("retCode") in RATE_CODES:
                status = 429
                return _fail(RATE_LIMITED, 1)
            if body.get("retCode") != 0:
                return _fail(API_ERROR, 1)
        except httpx.TimeoutException:
            return _fail(TIMED_OUT, 1)
        except httpx.HTTPError:
            return _fail(NETWORK_ERROR, 1)
        finally:
            budget.report(HOST, used_weight_header=None, status=status)
    rows, missing = _project(body, coins)
    return BorrowResult(True, "", 1, rows, missing)


def collect(coins: list[tuple[str, str]], *, now: datetime,
            client_factory: Callable[[], httpx.Client] | None = None,
            timeout_s: float = ACQUIRE_TIMEOUT_S) -> BorrowResult:
    """`fetch`, then one forward-only sample for `now`'s UTC date (nothing stored on a failure)."""
    res = fetch(coins, client_factory=client_factory, timeout_s=timeout_s)
    if res.ok:
        supply_store.append_sample(SOURCE_ID, now.astimezone(timezone.utc).date(),
                                   {"rows": res.rows, "not_covered": res.not_covered}, fetched_at=now)
    return res
