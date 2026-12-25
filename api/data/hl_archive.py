"""Archive-only Hyperliquid capture shared by the MF-1a adapters (momentum spec 4.1-4.3, 4.6, 15).

Hyperliquid serves only the last 5,000 candles per interval and keeps no history of
`metaAndAssetCtxs`, so every day without capture loses data for good. MF-1a records
the raw `/info` responses before the lake (Step 1) exists; MF-1b later ingests these
archives. Nothing here feeds a page.

- One token bucket for every MF call: 300 weight/min of the 1,200/min IP limit. A 429
  halves it for 10 minutes and ends the run (never a retry loop).
- Archives are write-once gzip JSON Lines, one line per response:
  `<data_root>/archive/<dataset>/<YYYY>/<YYYY-MM-DD>/<HH>[.<n>].jsonl.gz` plus a
  `.sha256.json` sidecar, both through `cache._atomic_write_bytes`.
- Cursors (`<data_root>/state/hl_archive/<dataset>.json`) only move after the file
  holding the responses is on disk, so a crash re-fetches and never leaves a hole.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import logging
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

from api.data import cache

logger = logging.getLogger(__name__)

INFO_URL = "https://api.hyperliquid.xyz/info"
WEIGHT_PER_MINUTE = 300
BUCKET_BURST = 60
BASE_WEIGHT = 20
PENALTY_SECONDS = 600
RUN_BUDGET_SECONDS = 20 * 60
HEAVY_LOCK_TIMEOUT_SECONDS = 25 * 60
# Spec 15 says 1.5 GB, but the owner PC sits near 1.1 GB free, so that gate kept the backfill from ever
# starting while the 1h window slid away. These jobs stream small responses (peak well under 50 MB),
# so 512 MB still protects the 8 GB PC from a freeze without blocking capture (21-12-26).
MIN_AVAILABLE_BYTES = 512 * 1024**2
TIMEOUT_SECONDS = 20.0
MAX_RESPONSE_BYTES = 16 * 1024 * 1024
MAX_ATTEMPTS = 3
ROLL_BYTES = 4 * 1024 * 1024
SCHEMA = "hl_archive_v1"
HIP3_DEX = "xyz"

_UTC = timezone.utc


class RateLimited(Exception):
    """Hyperliquid answered 429; the bucket is halved and the run ends."""


class StopRequested(Exception):
    """The supervisor is stopping; flush what we have and return."""


class InfoError(Exception):
    """A request failed after bounded retries (transport error or 5xx)."""


class InfoRejected(Exception):
    """A 4xx other than 429: this request will not succeed by retrying."""


def utc_ms(value: datetime) -> int:
    return int(value.astimezone(_UTC).timestamp() * 1000)


def iso_ms(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, _UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_now(now: datetime) -> str:
    return now.astimezone(_UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def next_slot(now: datetime, period: timedelta, offset: timedelta) -> datetime:
    """First instant `k * period + offset` (UTC, from midnight) strictly after `now`."""
    now = now.astimezone(_UTC)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    k = (now - midnight - offset) // period + 1
    return midnight + k * period + offset


class WeightBucket:
    """Thread-safe token bucket in Hyperliquid request weight."""

    def __init__(
        self,
        per_minute: int = WEIGHT_PER_MINUTE,
        burst: int = BUCKET_BURST,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.per_minute = per_minute
        self.burst = float(burst)
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._tokens = float(burst)
        self._last = clock()
        self._penalty_until = float("-inf")

    def rate_per_second(self) -> float:
        rate = self.per_minute / 60.0
        return rate / 2.0 if self._clock() < self._penalty_until else rate

    def _refill_locked(self) -> None:
        now = self._clock()
        self._tokens = min(self.burst, self._tokens + (now - self._last) * self.rate_per_second())
        self._last = now

    def acquire(self, weight: int, should_stop: Callable[[], bool] = lambda: False) -> None:
        while True:
            with self._lock:
                self._refill_locked()
                if self._tokens >= weight:
                    self._tokens -= weight
                    return
                wait = (weight - self._tokens) / self.rate_per_second()
            if should_stop():
                raise StopRequested()
            self._sleep(min(1.0, max(0.01, wait)))

    def charge(self, weight: int) -> None:
        """Book weight learned after the response (per-item surcharge); may go negative."""
        with self._lock:
            self._refill_locked()
            self._tokens -= weight

    def penalize(self) -> None:
        with self._lock:
            self._refill_locked()
            self._penalty_until = self._clock() + PENALTY_SECONDS


BUCKET = WeightBucket()
# One heavy MF fetch job at a time (spec section 15); the hourly context call skips it.
HEAVY_LOCK = threading.Lock()


def supervisor_stopping() -> bool:
    from api.data import freshness_supervisor

    sup = freshness_supervisor.current_supervisor()
    return sup is not None and not sup.running


@dataclass
class Response:
    request: dict
    received_at_utc: str
    body: Any


class InfoClient:
    """POSTs to `/info` through the shared bucket. Bounded retries on transport errors and 5xx."""

    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        bucket: WeightBucket = BUCKET,
        should_stop: Callable[[], bool] = supervisor_stopping,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], datetime] = lambda: datetime.now(_UTC),
    ) -> None:
        self._http = httpx.Client(timeout=TIMEOUT_SECONDS, transport=transport, follow_redirects=False)
        self.bucket = bucket
        self.should_stop = should_stop
        self._sleep = sleep
        self._now = now
        self.weight_used = 0
        self.requests = 0

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "InfoClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _read(self, request: dict) -> bytes:
        with self._http.stream("POST", INFO_URL, json=request) as resp:
            status = resp.status_code
            if status == 429:
                self.bucket.penalize()
                logger.warning("hl_archive: 429 from Hyperliquid; bucket halved for %ss", PENALTY_SECONDS)
                raise RateLimited()
            if 500 <= status <= 599:
                raise InfoError(f"http-{status}")
            if status != 200:
                raise InfoRejected(f"http-{status}")
            body = bytearray()
            for chunk in resp.iter_bytes():
                body.extend(chunk)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise InfoRejected("body-too-large")
            return bytes(body)

    def post(self, request: dict, *, items_per_weight: int | None = None) -> Response:
        if self.should_stop():
            raise StopRequested()
        last_error = "no-response"
        for attempt in range(MAX_ATTEMPTS):
            self.bucket.acquire(BASE_WEIGHT, self.should_stop)
            self.requests += 1
            self.weight_used += BASE_WEIGHT
            try:
                raw = self._read(request)
            except (InfoError, httpx.TransportError, httpx.HTTPError) as exc:
                last_error = str(exc) or type(exc).__name__
                if attempt < MAX_ATTEMPTS - 1:
                    self._sleep(2.0 * (2**attempt))
                continue
            received = iso_now(self._now())
            try:
                body = json.loads(raw)
            except ValueError as exc:
                raise InfoRejected("bad-json") from exc
            if items_per_weight and isinstance(body, list):
                extra = len(body) // items_per_weight
                if extra:
                    self.bucket.charge(extra)
                    self.weight_used += extra
            return Response(request=request, received_at_utc=received, body=body)
        raise InfoError(last_error)


def archive_root() -> Path:
    return cache.data_root() / "archive"


def state_path(dataset: str) -> Path:
    return cache.data_root() / "state" / "hl_archive" / f"{dataset}.json"


class Cursors:
    """Per-key progress for one dataset. Saved only after an archive flush."""

    def __init__(self, dataset: str) -> None:
        self.dataset = dataset
        self.path = state_path(dataset)
        self.values: dict[str, int] = {}
        if self.path.is_file():
            try:
                doc = json.loads(self.path.read_text(encoding="utf-8"))
                raw = doc.get("cursors") if isinstance(doc, dict) else None
                if isinstance(raw, dict):
                    self.values = {str(k): int(v) for k, v in raw.items() if isinstance(v, int)}
            except (OSError, ValueError):
                logger.warning("hl_archive: unreadable cursor file %s; starting over", self.path)

    def get(self, key: str) -> int | None:
        return self.values.get(key)

    def save(self, updates: dict[str, int], now: datetime) -> None:
        if not updates:
            return
        self.values.update(updates)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        cache._atomic_write_json(
            {"schema": SCHEMA, "dataset": self.dataset, "updated_utc": iso_now(now), "cursors": self.values},
            self.path,
        )


class ArchiveWriter:
    """Write-once gzip JSON Lines archive with sha256 sidecars; commits cursors after each file."""

    def __init__(self, dataset: str, started: datetime, cursors: Cursors | None = None, *, schema: str = SCHEMA) -> None:
        self.dataset = dataset
        self.schema = schema
        self.started = started.astimezone(_UTC)
        self.cursors = cursors
        self.files: list[Path] = []
        self.records_written = 0
        self._reset()

    def _reset(self) -> None:
        self._buf = io.BytesIO()
        self._gz = gzip.GzipFile(fileobj=self._buf, mode="wb", mtime=0)
        self._records = 0
        self._pending: dict[str, int] = {}
        self._first: str | None = None
        self._last: str | None = None

    def add(self, resp: Response, cursor_updates: dict[str, int] | None = None) -> None:
        line = {
            "schema": self.schema,
            "dataset": self.dataset,
            "received_at_utc": resp.received_at_utc,
            "request": resp.request,
            "body": resp.body,
        }
        self._gz.write(json.dumps(line, separators=(",", ":")).encode("utf-8") + b"\n")
        self._records += 1
        self._first = self._first or resp.received_at_utc
        self._last = resp.received_at_utc
        if cursor_updates:
            self._pending.update(cursor_updates)
        if self._buf.tell() >= ROLL_BYTES:
            self.flush()

    def _free_path(self) -> Path:
        day = self.started.strftime("%Y-%m-%d")
        folder = archive_root() / self.dataset / self.started.strftime("%Y") / day
        folder.mkdir(parents=True, exist_ok=True)
        hour = self.started.strftime("%H")
        n = 0
        while True:
            name = f"{hour}.jsonl.gz" if n == 0 else f"{hour}.{n}.jsonl.gz"
            path = folder / name
            if not path.exists() and not path.with_name(name + ".sha256.json").exists():
                return path
            n += 1

    def flush(self) -> Path | None:
        if self._records == 0:
            self._gz.close()
            self._reset()
            return None
        self._gz.close()
        data = self._buf.getvalue()
        path = self._free_path()
        cache._atomic_write_bytes(data, path)
        cache._atomic_write_json(
            {
                "schema": self.schema,
                "dataset": self.dataset,
                "file": path.name,
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "records": self._records,
                "first_received_at_utc": self._first,
                "last_received_at_utc": self._last,
            },
            path.with_name(path.name + ".sha256.json"),
        )
        self.files.append(path)
        self.records_written += self._records
        if self.cursors is not None:
            self.cursors.save(self._pending, datetime.now(_UTC))
        self._reset()
        return path


def available_memory_bytes() -> int | None:
    """MemAvailable on Linux, ullAvailPhys on Windows; None when unknown (never blocks)."""
    try:
        if sys.platform.startswith("linux"):
            with open("/proc/meminfo", encoding="ascii") as fh:
                for line in fh:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1]) * 1024
            return None
        if os.name == "nt":
            import ctypes

            class _MemStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemStatus()
            stat.dwLength = ctypes.sizeof(_MemStatus)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):  # type: ignore[attr-defined]
                return int(stat.ullAvailPhys)
    except (OSError, ValueError, AttributeError):
        return None
    return None


@dataclass
class Perp:
    name: str
    delisted: bool


def universe(client: InfoClient, writer: ArchiveWriter, hip3_tickers: set[str]) -> list[Perp]:
    """Every default-DEX perp (delisted included) plus HIP-3 `xyz` perps on the equities list.

    Both `meta` responses are archived too, so the listing record is kept with the data.
    A failure of the `xyz` call keeps the default-DEX names (logged, not fatal).
    """
    perps: list[Perp] = []
    for dex in ("", HIP3_DEX):
        request: dict[str, Any] = {"type": "meta"}
        if dex:
            request["dex"] = dex
        try:
            resp = client.post(request)
        except (InfoError, InfoRejected):
            if not dex:
                raise
            logger.warning("hl_archive: xyz meta failed; HIP-3 names skipped this run")
            continue
        writer.add(resp)
        rows = resp.body.get("universe") if isinstance(resp.body, dict) else None
        if not isinstance(rows, list):
            if not dex:
                raise InfoRejected("shape-drift:meta")
            continue
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("name"), str):
                continue
            name = row["name"]
            if dex:
                name = name if ":" in name else f"{dex}:{name}"
                if name.split(":", 1)[1].upper() not in hip3_tickers:
                    continue
            perps.append(Perp(name=name, delisted=row.get("isDelisted") is True))
    return perps


def hip3_tickers() -> set[str]:
    try:
        from api.data import equities_store

        return {t.upper() for t in equities_store.load_tickers()}
    except Exception:  # noqa: BLE001 - the equities list is optional for capture
        logger.warning("hl_archive: equities list unreadable; HIP-3 names skipped")
        return set()


@dataclass
class RunSummary:
    status: str = "current"  # current | warning | unavailable
    reason: str | None = None
    more_pending: bool = False
    last_bar_utc: str | None = None
    requests: int = 0
    weight: int = 0
    records: int = 0
    files: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    ok_calls: int = 0
    next_attempt_utc: datetime | None = None
    expiry_utc: datetime | None = None


def finish(summary: RunSummary, client: InfoClient, writer: ArchiveWriter) -> RunSummary:
    writer.flush()
    summary.requests = client.requests
    summary.weight = client.weight_used
    summary.records = writer.records_written
    summary.files = [p.name for p in writer.files]
    return summary


class _BudgetSpent(Exception):
    pass


@dataclass
class HeavyRun:
    """What a per-perp loop needs: the client, the writer, cursors, the universe and the clock."""

    client: InfoClient
    writer: ArchiveWriter
    cursors: Cursors
    perps: list[Perp]
    now: datetime
    summary: RunSummary
    deadline: float
    mono: Callable[[], float]

    @property
    def now_ms(self) -> int:
        return utc_ms(self.now)

    def check_budget(self) -> None:
        if self.mono() >= self.deadline:
            self.summary.more_pending = True
            raise _BudgetSpent()


def run_heavy(
    dataset: str,
    now: datetime | None,
    work: Callable[[HeavyRun], None],
    slot: tuple[timedelta, timedelta],
    *,
    transport: httpx.BaseTransport | None = None,
    bucket: WeightBucket = BUCKET,
    should_stop: Callable[[], bool] = supervisor_stopping,
    sleep: Callable[[float], None] = time.sleep,
    mono: Callable[[], float] = time.monotonic,
    tickers: set[str] | None = None,
    memory: Callable[[], int | None] = available_memory_bytes,
    lock_timeout: float = HEAVY_LOCK_TIMEOUT_SECONDS,
) -> RunSummary:
    """Shared frame for the bars and funding jobs: memory gate, one-heavy-job lock, 20-minute budget."""
    now = (now or datetime.now(_UTC)).astimezone(_UTC)
    summary = RunSummary()
    avail = memory()
    if avail is not None and avail < MIN_AVAILABLE_BYTES:
        summary.status, summary.reason = "warning", "low-memory-deferred"
        summary.next_attempt_utc = now + timedelta(minutes=10)
        return summary
    if not HEAVY_LOCK.acquire(timeout=lock_timeout):
        summary.status, summary.reason = "warning", "heavy_job_busy"
        summary.next_attempt_utc = now + timedelta(minutes=5)
        return summary
    try:
        cursors = Cursors(dataset)
        writer = ArchiveWriter(dataset, now, cursors)
        with InfoClient(transport=transport, bucket=bucket, should_stop=should_stop, sleep=sleep) as client:
            try:
                perps = universe(client, writer, hip3_tickers() if tickers is None else tickers)
                run = HeavyRun(client, writer, cursors, perps, now, summary, mono() + RUN_BUDGET_SECONDS, mono)
                work(run)
            except _BudgetSpent:
                pass
            except StopRequested:
                summary.more_pending = True
            except RateLimited:
                summary.status, summary.reason = "warning", "rate_limited"
                summary.next_attempt_utc = now + timedelta(seconds=PENALTY_SECONDS)
            except (InfoError, InfoRejected, httpx.HTTPError) as exc:
                summary.status, summary.reason = "unavailable", "network_error"
                summary.failures.append(f"meta:{exc}")
            finish(summary, client, writer)
    finally:
        HEAVY_LOCK.release()
    if summary.status == "current" and summary.failures:
        if summary.ok_calls == 0:
            summary.status, summary.reason = "unavailable", "network_error"
        else:
            summary.status, summary.reason = "warning", "partial_fetch_failure"
    if summary.next_attempt_utc is None:
        summary.expiry_utc = now + timedelta(seconds=60) if summary.more_pending else next_slot(now, *slot)
    return summary
