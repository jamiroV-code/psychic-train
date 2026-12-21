"""Step 12A collector: archive the owner's Hyperliquid account(s) from the public info API (spec section (c)).

Read-only by construction: one host per network, `POST /info` only, request types from a closed list, no key, no
signature, no WebSocket. Addresses come from the owner file `<DataRoot>/portfolio/accounts.json` and never reach a
log line unmasked (a filter on this package's loggers masks any `0x` + 40 hex string).

Each supervisor run (dataset `portfolio_hl`, every 5 minutes) does bounded work under one token bucket (capacity 150
weight, refill 60 a minute: 5 % of the venue's 1,200 per IP) and a wall-clock deadline, so a first-run back-fill of
10,000 fills spreads over a few runs without holding a supervisor worker. Progress is the archive itself: every
run resumes from the newest stored row minus a 10-minute overlap that the table keys de-duplicate.
"""
from __future__ import annotations

import json
import logging
import math
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

import httpx

from api.data.portfolio import store

ALLOWED_TYPES: frozenset[str] = frozenset({
    "userRole", "perpDexs", "clearinghouseState", "spotClearinghouseState", "userFillsByTime", "userFunding",
    "userNonFundingLedgerUpdates", "candleSnapshot", "portfolio",
})
INFO_URLS: dict[str, str] = {
    "mainnet": "https://api.hyperliquid.xyz/info",
    "testnet": "https://api.hyperliquid-testnet.xyz/info",
}
# Venue weights (docs read 18-12-26): 2 for the state reads, 60 for userRole, 20 for every other info request, plus
# a per-item charge on the answer (per 20 fills or funding/ledger rows, per 60 candles).
BASE_WEIGHT: dict[str, int] = {"clearinghouseState": 2, "spotClearinghouseState": 2, "userRole": 60}
DEFAULT_BASE_WEIGHT = 20
ITEMS_PER_WEIGHT: dict[str, int] = {
    "userFillsByTime": 20, "userFunding": 20, "userNonFundingLedgerUpdates": 20, "candleSnapshot": 60,
}
BUCKET_CAPACITY = 150.0
BUCKET_REFILL_PER_MIN = 60.0

FILLS_PAGE = 2000
TIME_PAGE = 500
CANDLES_PAGE = 5000
OVERLAP_MS = 10 * 60 * 1000
ROLE_RECHECK_S = 7 * 86400
DEXES_RECHECK_S = 86400
SNAPSHOT_EVERY_S = 3600
CANDLES_1M_EVERY_S = 6 * 3600
CANDLES_DAILY_EVERY_S = 86400
INTEGRITY_EVERY_S = 86400
ACTIVE_COINS_WINDOW_MS = 72 * 3600 * 1000
DEX_WINDOW_MS = 30 * 86400 * 1000
RUN_DEADLINE_S = 240.0
BACKOFF_BASE_S = 30.0
BACKOFF_MAX_S = 1800.0
ALLOWED_ROLES = frozenset({"user", "subAccount"})
INTERVAL_MS = {"1m": 60_000, "1h": 3_600_000, "1d": 86_400_000}

ADDRESS_RE = re.compile(r"0x[0-9a-fA-F]{40}")
_ADDRESS_FULL_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")


def mask(address: str) -> str:
    return f"{address[:6]}…{address[-4:]}" if len(address) >= 10 else "0x…"


def redact(text: str) -> str:
    return ADDRESS_RE.sub(lambda m: mask(m.group(0)), text)


class RedactAddresses(logging.Filter):
    """Masks every address in a record of the portfolio loggers before any handler formats it (guard 2)."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = None
        return True


logger = logging.getLogger("api.data.portfolio")
if not any(isinstance(f, RedactAddresses) for f in logger.filters):
    logger.addFilter(RedactAddresses())
_LOG = logging.getLogger(__name__)
if not any(isinstance(f, RedactAddresses) for f in _LOG.filters):
    _LOG.addFilter(RedactAddresses())


class ForbiddenRequest(ValueError):
    """A request type outside the closed list (guard 1)."""


class RateLimited(RuntimeError):
    pass


class OutOfTime(RuntimeError):
    """The run's deadline would pass before the bucket refills; the next run resumes from the archive."""


class AccountsError(ValueError):
    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason


class RoleRefused(RuntimeError):
    def __init__(self, role: str) -> None:
        super().__init__(role)
        self.role = role


@dataclass(frozen=True)
class Account:
    label: str
    venue: str
    network: str
    address: str
    include_dexes: str | tuple[str, ...]
    active_from_ms: int

    @property
    def key(self) -> str:
        return self.address.lower()


def load_accounts(path=None) -> list[Account]:
    """Parse the owner file. Any problem refuses the whole file (collector `off`), with a reason, never a guess."""
    target = path or store.accounts_path()
    if not target.is_file():
        raise AccountsError("accounts_file_missing", "portfolio/accounts.json is missing under the data root")
    try:
        doc = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AccountsError("accounts_file_invalid", f"accounts.json is not valid JSON: {type(exc).__name__}")
    if not isinstance(doc, list) or not doc:
        raise AccountsError("accounts_file_invalid", "accounts.json must be a non-empty list")
    out: list[Account] = []
    seen: set[tuple[str, str]] = set()
    for i, item in enumerate(doc):
        if not isinstance(item, dict):
            raise AccountsError("accounts_file_invalid", f"entry {i} is not an object")
        address = str(item.get("address") or "")
        network = str(item.get("network") or "mainnet")
        venue = str(item.get("venue") or "hyperliquid")
        label = str(item.get("label") or "").strip()
        if not _ADDRESS_FULL_RE.match(address):
            raise AccountsError("accounts_file_invalid", f"entry {i}: address must be 0x + 40 hex characters")
        if venue != "hyperliquid" or network not in INFO_URLS or not label:
            raise AccountsError("accounts_file_invalid", f"entry {i}: needs label, venue hyperliquid, mainnet|testnet")
        dexes = item.get("include_dexes", "auto")
        if dexes != "auto" and not (isinstance(dexes, list) and all(isinstance(d, str) for d in dexes)):
            raise AccountsError("accounts_file_invalid", f"entry {i}: include_dexes must be \"auto\" or a list")
        raw_from = item.get("active_from_utc") or "2023-01-01T00:00:00Z"
        try:
            active_from = datetime.fromisoformat(str(raw_from).replace("Z", "+00:00"))
        except ValueError:
            raise AccountsError("accounts_file_invalid", f"entry {i}: active_from_utc is not an ISO time")
        if active_from.tzinfo is None:
            active_from = active_from.replace(tzinfo=timezone.utc)
        if (network, address.lower()) in seen:
            raise AccountsError("accounts_file_invalid", f"entry {i}: duplicate address")
        seen.add((network, address.lower()))
        out.append(Account(label, venue, network, address,
                           "auto" if dexes == "auto" else tuple(dexes), int(active_from.timestamp() * 1000)))
    return out


class Bucket:
    """One token bucket for the whole collector, persisted so restarts cannot reset it to full."""

    def __init__(self, conn, *, now_fn: Callable[[], float], sleep_fn: Callable[[float], None], deadline: float):
        self.conn, self.now_fn, self.sleep_fn, self.deadline = conn, now_fn, sleep_fn, deadline
        st = store.get_state(conn, "bucket") or {}
        now = now_fn()
        self.level = float(st.get("level", BUCKET_CAPACITY))
        self.at = float(st.get("at", now))
        self._refill()

    def _refill(self) -> None:
        now = self.now_fn()
        if now > self.at:
            self.level = min(BUCKET_CAPACITY, self.level + (now - self.at) * BUCKET_REFILL_PER_MIN / 60.0)
        self.at = max(self.at, now)

    def _save(self) -> None:
        store.set_state(self.conn, "bucket", {"level": self.level, "at": self.at})

    def acquire(self, base: int) -> None:
        self._refill()
        if self.level < base:
            wait = (base - self.level) * 60.0 / BUCKET_REFILL_PER_MIN
            if self.now_fn() + wait > self.deadline:
                self._save()
                raise OutOfTime()
            self.sleep_fn(wait)
            self._refill()
        self.level -= base
        self._save()

    def debit(self, weight: int) -> None:
        self.level -= weight
        self._save()


class InfoClient:
    def __init__(self, network: str, bucket: Bucket, http: httpx.Client) -> None:
        self.url = INFO_URLS[network]
        self.bucket = bucket
        self.http = http

    def post(self, body: dict[str, Any]) -> Any:
        req_type = body.get("type")
        if req_type not in ALLOWED_TYPES:
            raise ForbiddenRequest(f"request type {req_type!r} is not on the closed list")
        self.bucket.acquire(BASE_WEIGHT.get(req_type, DEFAULT_BASE_WEIGHT))
        resp = self.http.post(self.url, json=body)
        if resp.status_code == 429:
            raise RateLimited()
        resp.raise_for_status()
        data = resp.json()
        per = ITEMS_PER_WEIGHT.get(req_type)
        if per and isinstance(data, list) and data:
            self.bucket.debit(math.ceil(len(data) / per))
        return data


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class RunReport:
    accounts_done: int = 0
    in_progress: bool = False
    new_gaps: int = 0
    new_overflows: int = 0
    errors: list[str] | None = None


class Collector:
    def __init__(self, conn, accounts: list[Account], http: httpx.Client, *, now_fn, sleep_fn, deadline: float):
        self.conn, self.accounts, self.http, self.now_fn = conn, accounts, http, now_fn
        self.bucket = Bucket(conn, now_fn=now_fn, sleep_fn=sleep_fn, deadline=deadline)
        self.clients = {net: InfoClient(net, self.bucket, http) for net in INFO_URLS}
        self.report = RunReport(errors=[])

    # --- helpers ------------------------------------------------------------------------------------------------
    def _now_ms(self) -> int:
        return int(self.now_fn() * 1000)

    def _collected(self) -> str:
        return _iso(self.now_fn())

    def _due(self, key: str, every_s: float) -> bool:
        last = store.get_state(self.conn, key)
        return last is None or self.now_fn() - float(last) >= every_s

    def _mark(self, key: str) -> None:
        store.set_state(self.conn, key, self.now_fn())

    def _event(self, acct: Account, kind: str, time_ms: int, detail: str) -> None:
        added = store.add_event(self.conn, account=acct.key, kind=kind, time_ms=time_ms, detail=detail,
                                collected_at_utc=self._collected())
        if added and kind == "fill-gap":
            self.report.new_gaps += 1
        if added and kind == "page-ms-overflow":
            self.report.new_overflows += 1
        if added:
            _LOG.warning("portfolio %s: %s at %s (%s)", acct.label, kind, time_ms, detail)

    # --- per account --------------------------------------------------------------------------------------------
    def _check_role(self, acct: Account, client: InfoClient) -> None:
        key = f"role:{acct.network}:{acct.key}"
        cached = store.get_state(self.conn, key)
        if cached and cached.get("role") in ALLOWED_ROLES and self.now_fn() - float(cached["at"]) < ROLE_RECHECK_S:
            return
        ans = client.post({"type": "userRole", "user": acct.address})
        role = str((ans or {}).get("role") if isinstance(ans, dict) else "missing")
        store.set_state(self.conn, key, {"role": role, "at": self.now_fn()})
        if role not in ALLOWED_ROLES:
            raise RoleRefused(role)

    def _dexes(self, acct: Account, client: InfoClient) -> list[str]:
        if acct.include_dexes != "auto":
            return [""] + [d for d in acct.include_dexes if d]
        key = f"perp_dexs:{acct.network}"
        if self._due(f"{key}:at", DEXES_RECHECK_S):
            ans = client.post({"type": "perpDexs"})
            names = [str(d["name"]) for d in (ans or []) if isinstance(d, dict) and d.get("name")]
            store.set_state(self.conn, key, names)
            self._mark(f"{key}:at")
        known = set(store.get_state(self.conn, key) or [])
        traded = store.traded_dexes_since(self.conn, acct.key, self._now_ms() - DEX_WINDOW_MS)
        held = set(store.get_state(self.conn, f"open_dexes:{acct.key}") or [])
        return [""] + sorted((traded | held) & known)

    def _fills(self, acct: Account, client: InfoClient) -> None:
        last = store.last_time(self.conn, "fills", acct.key)
        start = acct.active_from_ms if last is None else max(acct.active_from_ms, last - OVERLAP_MS)
        expected = store.tids_at_or_after(self.conn, acct.key, start) if last is not None else set()
        backfilled = last is None
        first_page = True
        while True:
            end = self._now_ms()
            data = client.post({"type": "userFillsByTime", "user": acct.address, "startTime": start,
                                "endTime": end, "aggregateByTime": False})
            data = sorted((d for d in data or [] if isinstance(d, dict)), key=lambda d: int(d["time"]))
            if first_page and expected and data:
                returned = {int(d["tid"]) for d in data}
                first_t = int(data[0]["time"])
                if not (expected & returned) and last is not None and first_t > last:
                    self._event(acct, "fill-gap", last, f"{last}-{first_t}")
                    backfilled = True
            first_page = False
            collected = self._collected()
            added = store.add_fills(self.conn, (store.fill_row(acct.key, d, collected_at_utc=collected,
                                                               backfilled=backfilled) for d in data))
            if len(data) < FILLS_PAGE:
                return
            start = self._advance(acct, data, start, added, "fills")
            if start is None or start > end:
                return

    def _advance(self, acct: Account, data: list[dict], start: int, added: int, what: str) -> int | None:
        lo, hi = int(data[0]["time"]), int(data[-1]["time"])
        if lo == hi:
            self._event(acct, "page-ms-overflow", hi, what)
            return hi + 1
        if hi <= start and added == 0:
            return None
        return hi

    def _time_ranged(self, acct: Account, client: InfoClient, table: str, req_type: str) -> None:
        last = store.last_time(self.conn, table, acct.key)
        start = acct.active_from_ms if last is None else max(acct.active_from_ms, last - OVERLAP_MS)
        while True:
            end = self._now_ms()
            data = client.post({"type": req_type, "user": acct.address, "startTime": start, "endTime": end})
            data = sorted((d for d in data or [] if isinstance(d, dict)), key=lambda d: int(d["time"]))
            collected = self._collected()
            if table == "funding":
                rows = [store.funding_row(acct.key, d, collected_at_utc=collected) for d in data
                        if (d.get("delta") or {}).get("type", "funding") == "funding"]
                added = store.add_funding(self.conn, rows)
            else:
                added = store.add_ledger(self.conn, (store.ledger_row(acct.key, d, collected_at_utc=collected)
                                                     for d in data))
            if len(data) < TIME_PAGE:
                return
            start = self._advance(acct, data, start, added, table)
            if start is None or start > end:
                return

    def _snapshot(self, acct: Account, client: InfoClient, *, force: bool = False) -> None:
        key = f"snapshot_at:{acct.network}:{acct.key}"
        if not force and not self._due(key, SNAPSHOT_EVERY_S):
            return
        collected = self._collected()
        open_coins: set[str] = set()
        open_dexes: set[str] = set()
        for dex in self._dexes(acct, client):
            body: dict[str, Any] = {"type": "clearinghouseState", "user": acct.address}
            if dex:
                body["dex"] = dex
            ans = client.post(body)
            t = int((ans or {}).get("time") or self._now_ms()) if isinstance(ans, dict) else self._now_ms()
            store.add_snapshot(self.conn, account=acct.key, dex=dex, time_ms=t, request_type="clearinghouseState",
                               raw=ans, collected_at_utc=collected)
            for ap in (ans or {}).get("assetPositions") or [] if isinstance(ans, dict) else []:
                pos = (ap or {}).get("position") or {}
                try:
                    if pos.get("coin") and store.dec(pos.get("szi", "0")) != 0:
                        open_coins.add(str(pos["coin"]))
                        if dex:
                            open_dexes.add(dex)
                except ValueError:
                    continue
        ans = client.post({"type": "spotClearinghouseState", "user": acct.address})
        t = int((ans or {}).get("time") or self._now_ms()) if isinstance(ans, dict) else self._now_ms()
        store.add_snapshot(self.conn, account=acct.key, dex="spot", time_ms=t,
                           request_type="spotClearinghouseState", raw=ans, collected_at_utc=collected)
        store.set_state(self.conn, f"open_coins:{acct.key}", sorted(open_coins))
        store.set_state(self.conn, f"open_dexes:{acct.key}", sorted(open_dexes))
        self._mark(key)

    def _portfolio_once(self, acct: Account, client: InfoClient) -> None:
        key = f"portfolio_series:{acct.network}:{acct.key}"
        if store.get_state(self.conn, key):
            return
        ans = client.post({"type": "portfolio", "user": acct.address})
        store.add_snapshot(self.conn, account=acct.key, dex="portfolio", time_ms=self._now_ms(),
                           request_type="portfolio", raw=ans, collected_at_utc=self._collected())
        store.set_state(self.conn, key, True)

    def collect_account(self, acct: Account) -> None:
        client = self.clients[acct.network]
        self._check_role(acct, client)
        self._fills(acct, client)
        self._time_ranged(acct, client, "funding", "userFunding")
        self._time_ranged(acct, client, "ledger_updates", "userNonFundingLedgerUpdates")
        self._snapshot(acct, client)
        self._portfolio_once(acct, client)
        store.set_state(self.conn, f"last_ok:{acct.network}:{acct.key}", self.now_fn())

    # --- candles (mainnet coins only) ---------------------------------------------------------------------------
    def _candles(self, coin: str, interval: str) -> None:
        now = self._now_ms()
        step = INTERVAL_MS[interval]
        last_open = store.candle_last_open(self.conn, coin, interval)
        start = now - CANDLES_PAGE * step if last_open is None else max(last_open + step, now - CANDLES_PAGE * step)
        if start >= now:
            return
        data = self.clients["mainnet"].post({"type": "candleSnapshot", "req": {
            "coin": coin, "interval": interval, "startTime": start, "endTime": now}})
        collected = self._collected()
        closed = [c for c in data or [] if isinstance(c, dict) and int(c.get("T", now)) < now]
        store.add_candles(self.conn, (store.candle_row(c, collected_at_utc=collected) for c in closed))

    def collect_candles(self) -> None:
        mainnet = [a for a in self.accounts if a.network == "mainnet"]
        if not mainnet:
            return
        if self._due("candles_1m_at", CANDLES_1M_EVERY_S):
            coins = {"BTC"}
            for a in mainnet:
                coins |= store.traded_coins_since(self.conn, a.key, self._now_ms() - ACTIVE_COINS_WINDOW_MS)
                coins |= set(store.get_state(self.conn, f"open_coins:{a.key}") or [])
            for coin in sorted(coins):
                self._candles(coin, "1m")
            self._mark("candles_1m_at")
        if self._due("candles_daily_at", CANDLES_DAILY_EVERY_S):
            coins = {"BTC"} | store.all_traded_coins(self.conn)
            for coin in sorted(coins):
                for interval in ("1h", "1d"):
                    self._candles(coin, interval)
            self._mark("candles_daily_at")


def _default_http() -> httpx.Client:
    return httpx.Client(timeout=20.0, follow_redirects=False, headers={"Content-Type": "application/json"})


def collect(*, client_factory: Callable[[], httpx.Client] | None = None, now_fn: Callable[[], float] = time.time,
            sleep_fn: Callable[[float], None] = time.sleep, deadline_s: float = RUN_DEADLINE_S,
            accounts_file=None, conn=None):
    """One bounded collector run. Returns a `DatasetRunResult` for the supervisor."""
    from api.data.freshness_supervisor import DatasetRunResult

    try:
        accounts = load_accounts(accounts_file)
    except AccountsError as exc:
        return DatasetRunResult(status="unavailable", reason=exc.reason, error_code=exc.reason,
                                action_required=f"portfolio: {exc} (owner file, see the Step 12 spec section (a))",
                                updated=False, skip_breaker=True)

    own_conn = conn is None
    conn = conn or store.connect()
    try:
        now = now_fn()
        backoff = store.get_state(conn, "backoff") or {}
        if float(backoff.get("until", 0)) > now:
            return DatasetRunResult(status="warning", reason="rate_limited", updated=False, skip_breaker=True,
                                    next_attempt_utc=_iso(float(backoff["until"])),
                                    last_bar_utc=_last_ok(conn, accounts))
        http = (client_factory or _default_http)()
        col = Collector(conn, accounts, http, now_fn=now_fn, sleep_fn=sleep_fn, deadline=now + deadline_s)
        refused: list[str] = []
        rate_limited = False
        try:
            for acct in accounts:
                try:
                    col.collect_account(acct)
                    col.report.accounts_done += 1
                except RoleRefused as exc:
                    refused.append(f"{acct.label}: role {exc.role}")
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                    col.report.errors.append(f"{acct.label}: {type(exc).__name__}")
                    _LOG.warning("portfolio %s failed: %s", acct.label, redact(str(exc))[:200])
            col.collect_candles()
            if col._due("integrity_at", INTEGRITY_EVERY_S):
                if not store.integrity_ok(conn):
                    col.report.errors.append("integrity_check")
                col._mark("integrity_at")
            store.set_state(conn, "backoff", {"n": 0, "until": 0})
        except OutOfTime:
            col.report.in_progress = True
        except RateLimited:
            rate_limited = True
            n = int(backoff.get("n", 0)) + 1
            wait = min(BACKOFF_MAX_S, BACKOFF_BASE_S * (2 ** (n - 1)))
            store.set_state(conn, "backoff", {"n": n, "until": now_fn() + wait})
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            col.report.errors.append(f"candles: {type(exc).__name__}")
        finally:
            http.close()

        last_ok = _last_ok(conn, accounts)
        if refused:
            return DatasetRunResult(status="unavailable", reason="account_role_refused",
                                    error_code="account_role_refused",
                                    action_required="portfolio: use the master or sub-account address, not an "
                                                    "agent or vault: " + "; ".join(refused),
                                    last_bar_utc=last_ok, updated=True, skip_breaker=True)
        if rate_limited:
            return DatasetRunResult(status="warning", reason="rate_limited", last_bar_utc=last_ok, updated=True,
                                    skip_breaker=True)
        if col.report.errors:
            status = "warning" if col.report.accounts_done else "unavailable"
            return DatasetRunResult(status=status, reason="collection_failed", error_code="network_error",
                                    last_bar_utc=last_ok, updated=True)
        if col.report.in_progress:
            return DatasetRunResult(status="current" if last_ok else "warning", reason="backfill_in_progress",
                                    last_bar_utc=last_ok, updated=True)
        if col.report.new_gaps:
            return DatasetRunResult(status="warning", reason="fill_gap", last_bar_utc=last_ok, updated=True)
        return DatasetRunResult(status="current", last_bar_utc=last_ok, updated=True)
    finally:
        if own_conn:
            conn.close()


def _last_ok(conn, accounts: list[Account]) -> str | None:
    stamps = [store.get_state(conn, f"last_ok:{a.network}:{a.key}") for a in accounts]
    stamps = [float(s) for s in stamps if s is not None]
    return _iso(min(stamps)) if stamps and len(stamps) == len(accounts) else None
