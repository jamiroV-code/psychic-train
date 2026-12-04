"""Bounded HTTP transport and window paging shared by the perp history sources.

Assistant-selected policy (RFC-002 Stage 2), not measured limits:
* 15 seconds elapsed per attempt (also the HTTPX timeout), at most 5 attempts for
  network errors, HTTP 429 and 5xx; waits of 1, 2, 4 and 8 seconds; numeric
  `Retry-After` is honored up to 10 seconds.
* One absolute 60-second request budget covers retries, backoff and streamed body;
  asynchronous timeouts cancel response streams even during body reads.
* Every body is streamed and cut off above 8 MiB. The sleeper and monotonic clock
  are injected for deterministic retry/backoff tests.

`walk_windows` pages a time range in bounded, non-overlapping windows. A window
that comes back at the row cap is split and asked again; a window that is still at
the cap at the smallest width, a repeated window and a row outside its window are
problems, never "complete". Rows are returned only when every window succeeded.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import inspect
import json
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx

TIMEOUT_SECONDS = 15.0
REQUEST_DEADLINE_SECONDS = 60.0
MAX_ATTEMPTS = 5
RETRY_DELAYS_SECONDS = (1.0, 2.0, 4.0, 8.0)
RETRY_AFTER_MAX_SECONDS = 10.0
MAX_BODY_BYTES = 8 * 1024 * 1024
MAX_WINDOW_REQUESTS = 10_000
MIN_WINDOW_MS = 1  # Implementation choice: source timestamps have millisecond precision.
DAY_MS = 24 * 60 * 60 * 1000
_CHUNK_BYTES = 64 * 1024
_EPOCH = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)

STATUS_OK = "ok"
STATUS_UNAVAILABLE = "unavailable"
PROBLEM_LOCK_LOST = "run-lock-token-lost"

Sleeper = Callable[[float], object]
PageHook = Callable[[], bool]
ReceiptClock = Callable[[], dt.datetime]


@dataclass
class Fetched:
    status: str  # "ok" | "not-found" | "failed"
    body: bytes = b""
    problems: list[str] = field(default_factory=list)
    received_at_utc: dt.datetime | None = None


@dataclass
class SourceResult:
    status: str  # "ok" | "unavailable"
    rows: list = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    pages: int = 0
    page_receipts: list[dt.datetime] = field(default_factory=list)
    row_receipts: list[dt.datetime | None] = field(default_factory=list)


def unavailable(problems: list[str], pages: int = 0) -> SourceResult:
    """A failed source carries no rows at all, so nothing partial can be committed."""
    return SourceResult(STATUS_UNAVAILABLE, [], list(problems) or ["no-response"], pages)


def _now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _utc_receipt(clock: Callable[[], dt.datetime]) -> dt.datetime:
    receipt = clock()
    if (
        not isinstance(receipt, dt.datetime) or receipt.tzinfo is None
        or receipt.utcoffset() is None
    ):
        raise ValueError("receipt clock must return an aware datetime")
    return receipt.astimezone(dt.timezone.utc)


def to_ms(when: dt.datetime) -> int:
    if not isinstance(when, dt.datetime) or when.tzinfo is None:
        raise ValueError("timestamp must be timezone-aware")
    delta = when.astimezone(dt.timezone.utc) - _EPOCH
    return delta.days * DAY_MS + delta.seconds * 1000 + delta.microseconds // 1000


def from_ms(ms: int) -> dt.datetime:
    return _EPOCH + dt.timedelta(milliseconds=ms)


def midnight(day: dt.date) -> dt.datetime:
    return dt.datetime.combine(day, dt.time(0), tzinfo=dt.timezone.utc)


def parse_json(body: bytes) -> object | None:
    try:
        return json.loads(body.decode("utf-8"))
    except ValueError:
        return None


def int_ms(value: object) -> int | None:
    """A millisecond timestamp given as a number or a string of digits; else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 16:
        return int(value)
    return None




def _retry_delay(headers: httpx.Headers, attempt: int) -> float:
    raw = headers.get("Retry-After")
    if raw is not None:
        try:
            seconds = float(raw)
        except ValueError:
            seconds = math.nan
        if math.isfinite(seconds) and seconds >= 0:
            return min(seconds, RETRY_AFTER_MAX_SECONDS)
    return RETRY_DELAYS_SECONDS[attempt]


async def _await_if_needed(value: object) -> object:
    if inspect.isawaitable(value):
        return await value
    return value


async def _default_sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


async def _sleep(sleeper: Sleeper, seconds: float) -> None:
    await _await_if_needed(sleeper(seconds))


async def request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    params: dict | None = None,
    json_body: object | None = None,
    sleep: Sleeper | None = None,
    clock: Callable[[], float] | None = None,
    utc_clock: Callable[[], dt.datetime] | None = None,
) -> Fetched:
    sleep = _default_sleep if sleep is None else sleep
    clock = time.monotonic if clock is None else clock
    utc_clock = _now_utc if utc_clock is None else utc_clock
    request_started = clock()
    loop = asyncio.get_running_loop()
    deadline = loop.time() + REQUEST_DEADLINE_SECONDS
    overall_timeout = asyncio.timeout_at(deadline)
    problems: list[str] = []
    try:
        async with overall_timeout:
            for attempt in range(MAX_ATTEMPTS):
                remaining = min(
                    REQUEST_DEADLINE_SECONDS - (clock() - request_started),
                    deadline - loop.time(),
                )
                if remaining <= 0:
                    return Fetched("failed", problems=["request-deadline-exceeded"])
                last = attempt == MAX_ATTEMPTS - 1
                delay = 0.0
                attempt_started = clock()
                attempt_timeout = min(TIMEOUT_SECONDS, remaining)
                try:
                    async with asyncio.timeout(attempt_timeout):
                        async with client.stream(
                            method, url, params=params, json=json_body,
                            timeout=attempt_timeout,
                        ) as response:
                            _check_attempt_deadline(attempt_started, clock)
                            code = response.status_code
                            if code == 429 or 500 <= code <= 599:
                                problems.append(f"http-{code}")
                                delay = 0.0 if last else _retry_delay(response.headers, attempt)
                            elif code == 404:
                                return Fetched("not-found")
                            elif code != 200:
                                return Fetched("failed", problems=[*problems, f"http-{code}"])
                            else:
                                chunks: list[bytes] = []
                                size = 0
                                async for chunk in response.aiter_bytes(_CHUNK_BYTES):
                                    _check_attempt_deadline(attempt_started, clock)
                                    if clock() - request_started >= REQUEST_DEADLINE_SECONDS:
                                        raise httpx.ReadTimeout("request deadline exceeded")
                                    size += len(chunk)
                                    if size > MAX_BODY_BYTES:
                                        return Fetched("failed", problems=[*problems, "body-too-large"])
                                    chunks.append(chunk)
                                _check_attempt_deadline(attempt_started, clock)
                                if clock() - request_started >= REQUEST_DEADLINE_SECONDS:
                                    raise httpx.ReadTimeout("request deadline exceeded")
                                body = b"".join(chunks)
                                try:
                                    received_at = _utc_receipt(utc_clock)
                                except (TypeError, ValueError, OverflowError):
                                    return Fetched("failed", problems=[*problems, "invalid-receipt-clock"])
                                return Fetched("ok", body, received_at_utc=received_at)
                except TimeoutError:
                    if overall_timeout.expired():
                        raise
                    if clock() - request_started >= REQUEST_DEADLINE_SECONDS:
                        return Fetched("failed", problems=["request-deadline-exceeded"])
                    problems.append("transport-error")
                    delay = 0.0 if last else RETRY_DELAYS_SECONDS[attempt]
                except httpx.TransportError:
                    if clock() - request_started >= REQUEST_DEADLINE_SECONDS:
                        return Fetched("failed", problems=["request-deadline-exceeded"])
                    problems.append("transport-error")
                    delay = 0.0 if last else RETRY_DELAYS_SECONDS[attempt]
                except httpx.HTTPError:
                    return Fetched("failed", problems=[*problems, "http-client-error"])
                if last:
                    break
                remaining = min(
                    REQUEST_DEADLINE_SECONDS - (clock() - request_started),
                    deadline - loop.time(),
                )
                if remaining <= 0:
                    return Fetched("failed", problems=["request-deadline-exceeded"])
                await _sleep(sleep, min(delay, remaining))
                if (
                    clock() - request_started >= REQUEST_DEADLINE_SECONDS
                    or loop.time() >= deadline
                ):
                    return Fetched("failed", problems=["request-deadline-exceeded"])
    except TimeoutError:
        return Fetched("failed", problems=["request-deadline-exceeded"])
    return Fetched("failed", problems=problems)

def _check_attempt_deadline(started: float, clock: Callable[[], float]) -> None:
    if clock() - started >= TIMEOUT_SECONDS:
        raise httpx.ReadTimeout("total request deadline exceeded")




async def walk_windows(
    start_ms: int,
    end_ms: int,
    *,
    window_ms: int,
    row_cap: int,
    fetch_window: Callable[[int, int], object],
    on_page: PageHook | None = None,
    between: Callable[[], object] | None = None,
    min_window_ms: int = MIN_WINDOW_MS,
) -> SourceResult:
    """Page `[start_ms, end_ms]` in ordered, non-overlapping bounded windows.

    A capped window is split and asked again. A failed or non-progressing page returns
    no rows, so callers can commit only after the complete requested range succeeds.
    """
    rows: dict[tuple, None] = {}
    row_receipts: dict[tuple, dt.datetime | None] = {}
    page_receipts: list[dt.datetime] = []
    asked: set[tuple[int, int]] = set()
    cursor, span, pages = start_ms, window_ms, 0
    while cursor <= end_ms:
        if pages >= MAX_WINDOW_REQUESTS:
            return unavailable(["window-request-limit"], pages)
        hi = min(cursor + span - 1, end_ms)
        if (cursor, hi) in asked:
            return unavailable(["non-progress"], pages)
        asked.add((cursor, hi))
        if pages and between is not None:
            await _await_if_needed(between())
        fetched = await _await_if_needed(fetch_window(cursor, hi))
        if len(fetched) == 2:
            got, problems = fetched
            receipt = None
        else:
            got, problems, receipt = fetched
        pages += 1
        if on_page is not None and not on_page():
            return unavailable([PROBLEM_LOCK_LOST], pages)
        if got is None:
            return unavailable(problems, pages)
        if receipt is not None:
            page_receipts.append(receipt)
        if len(got) >= row_cap:
            width = hi - cursor + 1
            if width <= min_window_ms:
                return unavailable(["row-cap-at-minimum-window"], pages)
            span = max(min_window_ms, width // 2)
            continue
        for row in got:
            if not isinstance(row, tuple) or len(row) < 2:
                return unavailable(["bad-row"], pages)
            time_ms = row[0]
            if isinstance(time_ms, bool) or not isinstance(time_ms, int) or not cursor <= time_ms <= hi:
                return unavailable(["row-outside-window"], pages)
            rows[row] = None
            row_receipts.setdefault(row, receipt)
        cursor = hi + 1
        span = window_ms
    sort_key = lambda row: (row[0], tuple("" if value is None else str(value) for value in row[1:]))
    ordered_rows = sorted(rows, key=sort_key)
    return SourceResult(
        STATUS_OK, ordered_rows, [], pages, page_receipts,
        [row_receipts[row] for row in ordered_rows],
    )


def as_events(result: SourceResult) -> SourceResult:
    """Convert `(time_ms, rate[, source_premium])` rows to UTC event tuples."""
    if result.status == STATUS_OK:
        result.rows = [
            (from_ms(row[0]), *row[1:]) if len(row) > 2 else (from_ms(row[0]), row[1], None)
            for row in result.rows
        ]
    return result
