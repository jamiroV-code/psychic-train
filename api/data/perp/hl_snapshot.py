"""Hyperliquid `metaAndAssetCtxs` snapshot adapter (RFC-001 Stage 2).

Forward-only: the endpoint is a rolling "now" snapshot. Each context is stored
verbatim (AD-2). `prevDayPx`, `dayNtlVlm` and `dayBaseVlm` are rolling 24-hour
values and are never treated as closed UTC days. Shape is pinned by the Stage 0
report (VA-55): a top-level list of 2, `[0]` holds `universe`, `[1]` the contexts
by position; coins are found by `universe[i].name`, never by a fixed index.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from api.data.perp import securefs, textlog
from api.data.perp.paths import hl_snapshot_path, perp_root
_LOG = logging.getLogger(__name__)


INFO_URL = "https://api.hyperliquid.xyz/info"
COINS = ("BTC", "ETH")
# Bounded retry schedule within the 180-second hard deadline.
MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 1.0
TIMEOUT_SECONDS = 10.0
RUN_DEADLINE_SECONDS = 180.0
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_PHYSICAL_ROW_BYTES = 131_072
EXPECTED_KEYS = (
    "funding", "openInterest", "prevDayPx", "dayNtlVlm", "premium",
    "oraclePx", "markPx", "midPx", "impactPxs", "dayBaseVlm",
)
_STAMP = "%Y-%m-%dT%H:%M:%S.%fZ"
_LEGACY_STAMP = "%Y-%m-%dT%H:%M:%SZ"
_UTC = dt.timezone.utc


@dataclass
class SnapshotResult:
    status: str  # "ok" | "unavailable"
    collected_at_utc: str
    coins: dict[str, dict] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    server_date: str | None = None


def _as_utc(now: dt.datetime | None) -> dt.datetime:
    if now is None:
        return dt.datetime.now(_UTC)
    if now.tzinfo is None:
        return now.replace(tzinfo=_UTC)
    return now.astimezone(_UTC)


def _parse_body(body: object) -> tuple[dict[str, dict], list[str]] | None:
    """Return (coins, problems), or None when the shape is not the pinned one."""
    if not isinstance(body, list) or len(body) != 2:
        return None
    meta, contexts = body
    if not isinstance(meta, dict) or not isinstance(meta.get("universe"), list):
        return None
    if not isinstance(contexts, list) or len(contexts) != len(meta["universe"]):
        return None
    names = [u.get("name") if isinstance(u, dict) else None for u in meta["universe"]]
    coins: dict[str, dict] = {}
    problems: list[str] = []
    for coin in COINS:
        if coin not in names:
            problems.append(f"coin-missing:{coin}")
            continue
        ctx = contexts[names.index(coin)]
        if not isinstance(ctx, dict):
            return None
        for key in EXPECTED_KEYS:
            if key not in ctx:
                problems.append(f"key-absent:{coin}:{key}")
        for key, value in ctx.items():
            if value is None:
                problems.append(f"null-value:{coin}:{key}")  # preserved as null and flagged (exit 2 via the run)
        coins[coin] = dict(ctx)  # verbatim: strings stay strings, null stays null
    return coins, problems



async def _post_with_retry_async(
    client: httpx.AsyncClient, started: float
) -> tuple[bytes | None, int | None, str | None, list[str]]:
    """Async stream path so the whole request/stream can be canceled at the run deadline."""
    problems: list[str] = []
    for attempt in range(MAX_RETRIES):
        retry = False
        try:
            async with client.stream(
                "POST", INFO_URL, json={"type": "metaAndAssetCtxs"}, timeout=TIMEOUT_SECONDS,
            ) as resp:
                status = resp.status_code
                server_date = resp.headers.get("Date")
                if status == 429 or 500 <= status <= 599:
                    problems.append(f"http-{status}")
                    retry = True
                elif status != 200:
                    return None, status, server_date, [f"http-{status}"]
                else:
                    body = bytearray()
                    async for chunk in resp.aiter_bytes():
                        if time.monotonic() - started >= RUN_DEADLINE_SECONDS:
                            return None, status, server_date, ["run-deadline-exceeded"]
                        if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                            return None, status, server_date, ["body-too-large"]
                        body.extend(chunk)
                    if time.monotonic() - started >= RUN_DEADLINE_SECONDS:
                        return None, status, server_date, ["run-deadline-exceeded"]
                    return bytes(body), status, server_date, []
        except httpx.TransportError:
            problems.append("transport-error")
            retry = True
        except httpx.HTTPError:
            problems.append("http-client-error")
            retry = True
        if not retry:
            return None, None, None, problems or ["no-response"]
        if attempt == MAX_RETRIES - 1 or time.monotonic() - started >= RUN_DEADLINE_SECONDS:
            return None, None, None, problems
        await asyncio.sleep(min(
            BACKOFF_BASE_SECONDS * (2**attempt),
            max(0.0, RUN_DEADLINE_SECONDS - (time.monotonic() - started)),
        ))
    return None, None, None, problems or ["no-response"]


async def _fetch_with_deadline_async(
    started: float, client: httpx.AsyncClient | None, transport: httpx.AsyncBaseTransport | None,
) -> tuple[bytes | None, int | None, str | None, list[str]]:
    remaining = RUN_DEADLINE_SECONDS - (time.monotonic() - started)
    if remaining <= 0:
        return None, None, None, ["run-deadline-exceeded"]
    loop_deadline = asyncio.get_running_loop().time() + remaining
    try:
        async with asyncio.timeout_at(loop_deadline):
            if client is None:
                async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS, transport=transport) as owned_client:
                    return await _post_with_retry_async(owned_client, started)
            return await _post_with_retry_async(client, started)
    except TimeoutError:
        return None, None, None, ["run-deadline-exceeded"]


def fetch_snapshot(
    client: httpx.AsyncClient | None = None, now: dt.datetime | None = None, *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> SnapshotResult:
    """Synchronously return a snapshot; client and transport reads share one absolute async deadline."""
    if client is not None and transport is not None:
        raise ValueError("pass either client or transport, not both")
    started = time.monotonic()
    body_bytes, status_code, server_date, problems = asyncio.run(
        _fetch_with_deadline_async(started, client, transport)
    )
    # Stamp at response receipt, not job start; `now` is a test seam only.
    stamp = _as_utc(now).strftime(_STAMP) if now is not None else dt.datetime.now(_UTC).strftime(_STAMP)
    if body_bytes is None:
        return SnapshotResult("unavailable", stamp, problems=problems or ["no-response"])
    if status_code != 200:
        return SnapshotResult(
            "unavailable", stamp, problems=problems or [f"http-{status_code}"],
            server_date=server_date,
        )
    try:
        body = json.loads(body_bytes)
    except ValueError:
        problems.append("bad-json")
        return SnapshotResult("unavailable", stamp, problems=problems, server_date=server_date)
    parsed = _parse_body(body)
    if parsed is None:
        problems.append("shape-drift")
        return SnapshotResult("unavailable", stamp, problems=problems, server_date=server_date)
    coins, shape_problems = parsed
    problems.extend(shape_problems)
    status = "ok" if coins else "unavailable"
    return SnapshotResult(status, stamp, coins=coins, problems=problems, server_date=server_date)

def write_snapshot(result: SnapshotResult, handle: textlog.Handle,
                   problems: list[str]) -> tuple[int, dict[str, textlog.AppendResult]]:
    """Write each coin only while the run lock still carries our token.

    Appends never wait (VA-30). A coin whose directory cannot be created is recorded
    as `not-written:<COIN>` and the other coins still write. Nothing is written for
    an unavailable result; a physical row over the cap is refused without truncation.
    """
    writes: dict[str, textlog.AppendResult] = {}
    if result.status != "ok":
        return 0, writes
    try:
        stamp = _parse_stamp(result.collected_at_utc).strftime(_STAMP)
    except (TypeError, ValueError):
        problems.append("invalid-collected-at")
        return 0, writes
    month = stamp[:7]
    written = 0
    for coin, context in result.coins.items():
        if not handle.owns():
            problems.append("run-lock-token-lost")
            break
        path = hl_snapshot_path(coin, month)
        line = json.dumps({"v": 1, "collected_at_utc": stamp, "coin": coin,
                           "source": "hyperliquid:metaAndAssetCtxs", "ctx": context,
                           **({"server_date": result.server_date} if result.server_date is not None else {})},
                          separators=(",", ":"))
        if len(line.encode("utf-8")) + 1 > MAX_PHYSICAL_ROW_BYTES:
            problems.append(f"row-too-large:{coin}")
            continue
        root = perp_root()
        try:
            securefs.mkdirs(path.parent, root=root)
            for target in (path, textlog.lock_path(path), textlog.guard_path(path)):
                securefs.ensure_path(target, root)
            result_write = textlog.append_line(path, line, wait_seconds=0.0, safe_root=root)
            for target in (path, textlog.lock_path(path), textlog.guard_path(path)):
                securefs.ensure_path(target, root)
        except (OSError, securefs.PathIntegrityError):
            problems.append(f"not-written:{coin}")
            continue
        writes[coin] = result_write
        if result_write.written:
            written += 1
        else:
            problems.append(f"not-written:{coin}")
        problems.extend(result_write.problems)
    return written, writes


def _parse_stamp(s: object) -> dt.datetime:
    if not isinstance(s, str):
        raise ValueError("invalid snapshot timestamp")
    fmt = _LEGACY_STAMP if len(s) == 20 else _STAMP if len(s) == 27 else None
    if fmt is None:
        raise ValueError("invalid snapshot timestamp")
    parsed = dt.datetime.strptime(s, fmt)
    if parsed.strftime(fmt) != s:
        raise ValueError("noncanonical snapshot timestamp")
    return parsed.replace(tzinfo=_UTC)


def _months(start: dt.date, end: dt.date) -> list[str]:
    months: list[str] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        months.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return months


def read_snapshots(coin: str, start: dt.date, end: dt.date) -> list[dict]:
    """Rows with `start <= collected_at < end` (UTC midnights), in time order."""
    lo = dt.datetime.combine(start, dt.time(0), tzinfo=_UTC)
    hi = dt.datetime.combine(end, dt.time(0), tzinfo=_UTC)
    rows: list[dict] = []
    seen_lines: set[str] = set()
    for month in _months(start, end):
        path = hl_snapshot_path(coin, month)
        try:
            with securefs.open_file(path, "rb", root=perp_root()) as source:
                content = source.read().decode("utf-8", errors="replace")
        except FileNotFoundError:
            continue
        raw_lines = content.split("\n")
        if raw_lines[-1]:
            _LOG.warning("skipping unterminated final snapshot line")
            raw_lines.pop()
        for raw in raw_lines:
            if not raw:
                continue
            try:
                row = json.loads(raw)
                when = _parse_stamp(row["collected_at_utc"])
            except (ValueError, KeyError, TypeError):
                continue  # the tolerant S1 reader never raises on row content
            if raw in seen_lines:
                continue
            seen_lines.add(raw)
            if lo <= when < hi:
                rows.append(row)
    rows.sort(key=lambda row: _parse_stamp(row["collected_at_utc"]))
    return rows


CLOSE_WINDOW_MINUTES = 60  # AD-2; shown in the series provenance


def _close_window(day: dt.date) -> tuple[dt.datetime, dt.datetime]:
    """AD-2 close window: open on the left at 23:00 UTC, closed on the right at next 00:00."""
    hi = dt.datetime.combine(day + dt.timedelta(days=1), dt.time(0), tzinfo=_UTC)
    return hi - dt.timedelta(minutes=CLOSE_WINDOW_MINUTES), hi


def close_value(coin: str, day: dt.date, field_name: str) -> object | None:
    """Latest snapshot inside the close window of `day`, or None (gap or null field)."""
    lo, hi = _close_window(day)
    rows = read_snapshots(coin, day, day + dt.timedelta(days=2))
    inside = [r for r in rows if lo < _parse_stamp(r["collected_at_utc"]) <= hi]
    if not inside:
        return None
    return inside[-1]["ctx"].get(field_name)


def close_rows(coin: str, start: dt.date, end: dt.date) -> dict[dt.date, dict]:
    """Per UTC day in [start, end] that has one: the latest close-window snapshot row.

    Same AD-2 rule as `close_value`, read once for a whole range (RFC-002 series reader).
    """
    out: dict[dt.date, dict] = {}
    day_span = dt.timedelta(days=1)
    for row in read_snapshots(coin, start, end + 2 * day_span):
        stamp = _parse_stamp(row["collected_at_utc"])
        midnight = stamp.replace(hour=0, minute=0, second=0, microsecond=0)
        hi = midnight if stamp == midnight else midnight + day_span
        day = hi.date() - day_span
        lo, _ = _close_window(day)
        if lo < stamp <= hi and start <= day <= end and isinstance(row.get("ctx"), dict):
            out[day] = row  # rows are in time order, so the latest one wins
    return out


def coverage(coin: str, start: dt.date, end: dt.date) -> list[tuple[dt.date, bool]]:
    """Per UTC day in [start, end]: True when a close-window snapshot exists."""
    rows = read_snapshots(coin, start, end + dt.timedelta(days=2))
    stamps = [_parse_stamp(r["collected_at_utc"]) for r in rows]
    out: list[tuple[dt.date, bool]] = []
    day = start
    while day <= end:
        lo, hi = _close_window(day)
        out.append((day, any(lo < s <= hi for s in stamps)))
        day += dt.timedelta(days=1)
    return out
