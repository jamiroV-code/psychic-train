"""Shared HTTP retry, pacing and safe diagnostics for the attention fetchers."""
from __future__ import annotations

import random
import re
import threading
import time

import httpx

REASON_LIMIT = 120

_REDACTIONS = (
    (re.compile(r"https?://\S+", re.I), "<url>"),
    (re.compile(r"\bBearer\s+\S+", re.I), "Bearer <redacted>"),
    (re.compile(r"(?i)\b([\w-]*(?:key|token|secret|auth|password|pwd)[\w-]*)\s*[=:]\s*\S+"), r"\1=<redacted>"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "<ip>"),
    (re.compile(r"\b(?:[0-9a-fA-F]{0,4}:){3,7}[0-9a-fA-F]{0,4}\b"), "<ip>"),
    (re.compile(r"\b[A-Za-z0-9_\-]{20,}\b"), "<redacted>"),
)


def redact(text: object, limit: int = REASON_LIMIT) -> str:
    """ASCII-only, secret/IP/URL-free, whitespace-collapsed text of at most `limit` characters."""
    out = str(text)
    for pat, repl in _REDACTIONS:
        out = pat.sub(repl, out)
    out = out.encode("ascii", "replace").decode("ascii")
    out = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", out)).strip()
    return out[:limit]


def describe_exc(exc: BaseException) -> str:
    """`Class [HTTP n]: redacted message`; never headers or request URLs."""
    resp = getattr(exc, "response", None)
    status = getattr(resp, "status_code", None)
    msg = redact(exc)
    head = type(exc).__name__ + (f" HTTP {status}" if status else "")
    return redact(f"{head}: {msg}" if msg else head)


class Pacer:
    """Keeps at least `min_interval` seconds between calls to one host."""

    def __init__(self, min_interval: float, clock=time.monotonic):
        self.min_interval = min_interval
        self.clock = clock
        self._last: float | None = None

    def wait(self, sleep) -> None:
        if self._last is not None:
            gap = self.min_interval - (self.clock() - self._last)
            if gap > 0:
                sleep(gap)
        self._last = self.clock()


class GateClosed(RuntimeError):
    """Raised by `WikimediaGate.wait` when the hourly cap or 429 cool-off is active."""


class WikimediaGate(Pacer):
    """Shared Wikimedia rate-limiter: minimum interval, lock, hourly cap, and 429 cool-off."""

    def __init__(
        self,
        min_interval: float = 0.5,
        hourly_cap: int = 300,
        *,
        retries: int = 3,
        retry_statuses: tuple[int, ...] = (429, 503),
        cooloff_after_429: int = 3,
        cooloff_seconds: float = 600.0,
        clock=time.monotonic,
    ):
        super().__init__(min_interval, clock=clock)
        self._lock = threading.Lock()
        self.hourly_cap = max(0, int(hourly_cap))
        self.retries = retries
        self.retry_statuses = retry_statuses
        self._cooloff_after_429 = cooloff_after_429
        self._cooloff_seconds = cooloff_seconds
        self._window_calls: list[float] = []
        self._consecutive_429 = 0
        self._cooloff_until = 0.0
        self.closed = False

    def set_cap(self, cap: int) -> None:
        with self._lock:
            self.hourly_cap = max(0, int(cap))

    def record_429(self) -> None:
        with self._lock:
            self._consecutive_429 += 1
            if self._consecutive_429 >= self._cooloff_after_429:
                self._cooloff_until = self.clock() + self._cooloff_seconds
                self.closed = True

    def record_ok(self) -> None:
        with self._lock:
            self._consecutive_429 = 0

    def wait(self, sleep) -> None:
        with self._lock:
            now = self.clock()
            if self._cooloff_until > now:
                self.closed = True
                raise GateClosed("wikimedia cool-off active")
            if self._cooloff_until > 0.0:
                self._cooloff_until = 0.0
                self._consecutive_429 = 0
                self.closed = False
            cutoff = now - 3600.0
            self._window_calls = [t for t in self._window_calls if t > cutoff]
            if len(self._window_calls) >= self.hourly_cap:
                self.closed = True
                raise GateClosed("wikimedia hourly cap reached")
            super().wait(sleep)
            self._window_calls.append(self.clock())
            self.closed = False


def retry_delay(resp: httpx.Response, attempt: int, base: float, *, cap: float, rng=random.random) -> float:
    """Retry-After (seconds) when sent, else base * 2**attempt; plus jitter; Retry-After capped."""
    raw = resp.headers.get("Retry-After", "")
    try:
        wait = min(float(raw), cap) if raw.strip() else None
    except ValueError:
        wait = None
    if wait is None:
        wait = base * (2 ** attempt)
        return wait + rng() * wait * 0.25
    return wait + rng()


def get_with_retry(client: httpx.Client, url: str, *, sleep, retries: int, base: float, timeout: float,
                   pacer: Pacer | None = None, params: dict | None = None, headers: dict | None = None,
                   retry_after_cap: float = 120.0, retry_statuses: tuple[int, ...] = (429,),
                   follow_redirects: bool | None = None, method: str = "GET", json=None) -> httpx.Response:
    """GET or POST, retrying `retry_statuses` (default HTTP 429 only) up to `retries` times."""
    kwargs: dict = {"timeout": timeout}
    if params is not None:
        kwargs["params"] = params
    if headers is not None:
        kwargs["headers"] = headers
    if follow_redirects is not None:
        kwargs["follow_redirects"] = follow_redirects
    is_post = method.upper() == "POST"
    if is_post and json is not None:
        kwargs["json"] = json
    for attempt in range(retries + 1):
        if pacer is not None:
            pacer.wait(sleep)
        resp = client.post(url, **kwargs) if is_post else client.get(url, **kwargs)
        rep = getattr(pacer, "report", None)
        if rep is not None:
            rep(resp)
        if resp.status_code == 429:
            rec_429 = getattr(pacer, "record_429", None)
            if rec_429 is not None:
                rec_429()
        elif resp.status_code < 400:
            rec_ok = getattr(pacer, "record_ok", None)
            if rec_ok is not None:
                rec_ok()
        if resp.status_code not in retry_statuses or attempt == retries:
            return resp
        sleep(retry_delay(resp, attempt, base, cap=retry_after_cap))
    raise AssertionError("unreachable")
