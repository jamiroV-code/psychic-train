"""Venue budget ledger (Phase 02 Step A; contracts REF 9 and 16.2; C-10).

Every caller in this program that requests a venue host calls `acquire(host, weight, ...)` before the request and
`report(host, ...)` after it. The count per host is file-backed under `<cache root>/pair_trading/_budget/<host>.json`
(cache root read at call time) behind a lock file, so separate processes on this PC that import this module share
one count per host.

Coordination scope, stated honestly (REF 9): the ledger counts only callers that import it. It does not see the
screener's `ccxt_adapter` (Hyperliquid), `spot_volume` and `exchange_volume` (Binance), the perp lane's hourly job,
the attention collector, API instances started from another checkout or cache root, GitHub runners, or any other
machine. Per-IP limits are shared with all of them; that is why each host gets only an owner-approved share of its
documented limit, read from `budget_shares.json` (one reviewed data file; a host with no row is refused).

A row has one rolling window (`window_seconds`, `share`) and may list further windows: another rolling window, or a
calendar window `"window": "utc-month"` (CoinGecko Demo key: 9,500 calls per UTC month, owner 2026-11-19). A grant
must fit every window. A monthly window that is full refuses at once with reason `monthly-budget-reached` and
`retry_at` 00:00 UTC on the 1st; it never waits.

`report()` takes the IP-wide used-weight header (`X-MBX-USED-WEIGHT-1M`, Binance only; other hosts pass None): when it
is above the ledger's own count, the ledger counts the header instead until its window has passed. Error statuses
halt the host for every ledger caller (back-off constants below; status rules, not a host table).

The lock is standard library only (`os.open` with `O_CREAT | O_EXCL`, holder pid and time inside): a lock whose
holder process is gone, or that is older than `LOCK_STALE_S`, is taken over.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from api.data import cache

DEFAULT_SHARES_PATH = Path(__file__).resolve().parent / "budget_shares.json"
SHARES_PATH = DEFAULT_SHARES_PATH

# Back-off per status (contracts REF 9, R-3 18-11-26).
# 429: https://developers.binance.com/docs/binance-spot-api-docs/rest-api/limits ("back off" on 429)
# 403: https://bybit-exchange.github.io/docs/v5/rate-limit ("403 access too frequent": stop for at least 10 minutes)
# 418: https://developers.binance.com/docs/binance-spot-api-docs/rest-api/limits (IP ban "from 2 minutes to 3 days")
BACKOFF_S = {429: 60.0, 403: 600.0, 418: 3600.0}
BAN_MAX_S = 3 * 86400.0
LOCK_STALE_S = 15.0                                         # above REPLACE_RETRY_S: a holder still retrying its write is live
LOCK_SPIN_S = 0.005
LOCK_WAIT_S = 30.0
MONTHLY_REASON = "monthly-budget-reached"
DAILY_REASON = "daily-budget-reached"
REMOTE_REASON = "remote-exhausted"
KEY_RE = re.compile(r"^[a-z0-9_.-]{1,64}$")


def validate_key_name(key: str) -> str:
    if (
        not isinstance(key, str)
        or not KEY_RE.fullmatch(key)
        or ".." in key
        or key.startswith(".")
        or "/" in key
        or "\\" in key
    ):
        raise ValueError(f"budget: invalid key name {key!r}")
    return key


class BudgetConfigError(ValueError):
    """`budget_shares.json` is invalid; the message names the host."""


@dataclass(frozen=True)
class Window:
    share: int
    documented_limit: int
    window_seconds: int | None = None      # rolling window
    calendar: str | None = None            # "utc-month"


@dataclass(frozen=True)
class ShareRow:
    host: str
    unit: str
    windows: tuple[Window, ...]            # windows[0] is the row's main rolling window
    limit_ref: str
    added_by: str
    approval_ref: str
    approved_on: str
    halt: str | None = None


@dataclass(frozen=True)
class Grant:
    host: str
    weight: int
    caller: str
    granted_at: float


@dataclass(frozen=True)
class Refused:
    host: str
    reason: str                            # no-share | halted | share-exhausted | monthly-budget-reached
    retry_at: float | None


@dataclass(frozen=True)
class HostBudget:
    host: str
    unit: str
    share: int
    window_seconds: int
    used: int                              # inside the main window, header counted when higher
    halted_until: float | None
    last_status: int | None
    last_header: int | None
    month_share: int | None
    month_used: int | None


def _int(v, host: str, field: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
        raise BudgetConfigError(f"budget: host {host!r}: {field} must be a positive integer")
    return v


def _window(raw, host: str) -> Window:
    if not isinstance(raw, dict):
        raise BudgetConfigError(f"budget: host {host!r}: a window must be an object")
    share, limit = _int(raw.get("share"), host, "share"), _int(raw.get("documented_limit"), host, "documented_limit")
    if share > limit:
        raise BudgetConfigError(f"budget: host {host!r}: share above the documented limit")
    if raw.get("window") in ("utc-month", "utc-day"):
        return Window(share, limit, calendar=raw["window"])
    if "window" in raw:
        raise BudgetConfigError(f"budget: host {host!r}: unsupported window {raw['window']!r}")
    return Window(share, limit, window_seconds=_int(raw.get("window_seconds"), host, "window_seconds"))


def load_shares(path: Path | None = None) -> dict[str, ShareRow]:
    p = path or SHARES_PATH
    try:
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BudgetConfigError(f"budget: cannot read {p}: {exc}") from exc
    hosts = doc.get("hosts") if isinstance(doc, dict) else None
    if not isinstance(hosts, dict):
        raise BudgetConfigError("budget: `hosts` must be an object keyed by host")
    out = {}
    for host, raw in hosts.items():
        validate_key_name(host)
        if not isinstance(raw, dict):
            raise BudgetConfigError(f"budget: host {host!r}: row must be an object")
        if raw.get("unit") not in ("weight", "requests"):
            raise BudgetConfigError(f"budget: host {host!r}: unit must be weight or requests")
        for f in ("limit_ref", "added_by", "approval_ref", "approved_on"):
            if not isinstance(raw.get(f), str) or not raw[f]:
                raise BudgetConfigError(f"budget: host {host!r}: {f} is required")
        if "window" in raw or "window_seconds" not in raw:
            raise BudgetConfigError(f"budget: host {host!r}: windows[0] must be a rolling window")
        halt = raw.get("halt")
        if halt is not None and halt != "utc-day":
            raise BudgetConfigError(f"budget: host {host!r}: unsupported halt {halt!r}")
        extra = raw.get("windows", [])
        if not isinstance(extra, list):
            raise BudgetConfigError(f"budget: host {host!r}: windows must be a list")
        windows = (_window(raw, host), *(_window(w, host) for w in extra))
        out[host] = ShareRow(host, raw["unit"], windows, raw["limit_ref"], raw["added_by"], raw["approval_ref"],
                             raw["approved_on"], halt=halt)
    return out


# --- file state and lock -----------------------------------------------------------------------------------------

def _dir() -> Path:
    return cache.cache_root() / "pair_trading" / "_budget"


def _pid_alive(pid: int) -> bool:
    if pid == os.getpid():
        return True
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return bool(ok) and code.value == 259              # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class _Lock:
    """Exclusive lock file: per host here; `path` names another (the bar store's per-series write lock). A holder
    that died or held it past `LOCK_STALE_S` is taken over."""

    def __init__(self, host: str | None = None, *, path: Path | None = None):
        if path is not None:
            self.path = path
        else:
            validate_key_name(host or "")
            self.path = _dir() / f"{host}.lock"

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.time() + LOCK_WAIT_S
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except (FileExistsError, PermissionError):      # Windows: PermissionError while another unlinks
                if self._stale():
                    try:
                        self.path.unlink()
                    except (FileNotFoundError, PermissionError):
                        pass
                    continue
                if time.time() > deadline:
                    raise TimeoutError(f"budget: lock {self.path} held for over {LOCK_WAIT_S} s")
                time.sleep(LOCK_SPIN_S)
                continue
            with os.fdopen(fd, "w") as f:
                f.write(json.dumps({"pid": os.getpid(), "at": time.time()}))
            return self

    def _stale(self) -> bool:
        try:
            held = json.loads(self.path.read_text())
            return not _pid_alive(int(held["pid"])) or time.time() - float(held["at"]) > LOCK_STALE_S
        except (FileNotFoundError, PermissionError):
            return False
        except (OSError, ValueError, KeyError, TypeError):
            try:                                            # half-written by a holder that died: judge by age
                return time.time() - self.path.stat().st_mtime > LOCK_STALE_S
            except FileNotFoundError:
                return False

    def __exit__(self, *exc):
        for _ in range(200):                                # Windows: a reader may hold the file for a moment
            try:
                self.path.unlink()
                return
            except FileNotFoundError:
                return
            except PermissionError:
                time.sleep(LOCK_SPIN_S)
        raise TimeoutError(f"budget: cannot release lock {self.path}")


def _read(host: str) -> dict:
    validate_key_name(host)
    try:
        return json.loads((_dir() / f"{host}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(host: str, state: dict) -> None:
    validate_key_name(host)
    p = _dir() / f"{host}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    write_json_retrying(state, p)


REPLACE_RETRY_S = 10.0
REPLACE_PAUSE_MAX_S = 0.5


def write_json_retrying(obj: dict, path: Path) -> None:
    """`cache._atomic_write_json`, retried with growing backoff for up to `REPLACE_RETRY_S`: on Windows `os.replace`
    fails with `PermissionError` while any other handle on the target lacks FILE_SHARE_DELETE (a lockless reader's
    Python `open()`, a scanner). Past the window the error is raised: the caller, holding the host lock, then grants
    nothing, so no call goes out without its count on disk."""
    deadline = time.monotonic() + REPLACE_RETRY_S
    pause = LOCK_SPIN_S
    while True:
        try:
            cache._atomic_write_json(obj, path)
            return
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(pause)
            pause = min(pause * 2, REPLACE_PAUSE_MAX_S)


def _month(t: float) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m")


def _next_month(t: float) -> float:
    d = datetime.fromtimestamp(t, tz=timezone.utc)
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return datetime(y, m, 1, tzinfo=timezone.utc).timestamp()


def _day_start(now: float) -> float:
    dt = datetime.fromtimestamp(now, tz=timezone.utc)
    return datetime(dt.year, dt.month, dt.day, tzinfo=timezone.utc).timestamp()


def _next_day(now: float) -> float:
    return _day_start(now) + 86400.0


def _longest(row: ShareRow) -> int:
    return max(w.window_seconds for w in row.windows if w.window_seconds)


def _norm(state: dict, row: ShareRow, now: float) -> dict:
    keep = now - _longest(row)
    if any(w.calendar == "utc-day" for w in row.windows):
        keep = min(keep, _day_start(now))
    state["events"] = [e for e in state.get("events", []) if e[0] > keep]
    if state.get("month") != _month(now):
        state["month"], state["month_used"] = _month(now), 0
    return state


def _day_used(state: dict, now: float) -> int:
    start = _day_start(now)
    return sum(e[1] for e in state["events"] if e[0] >= start)


def _used(state: dict, w: Window, now: float, main: bool) -> tuple[int, float | None]:
    """Weight counted in a rolling window, and the earliest time a header-based count expires."""
    own = sum(e[1] for e in state["events"] if e[0] > now - w.window_seconds)
    h = state.get("header")
    if main and h and now - h["at"] < w.window_seconds:
        since = sum(e[1] for e in state["events"] if e[0] > h["at"])
        if h["value"] + since > own:
            return h["value"] + since, h["at"] + w.window_seconds
    return own, None


def _wait(state: dict, w: Window, weight: int, now: float, main: bool) -> float:
    """Seconds until `weight` fits the rolling window (0 when it fits now)."""
    used, header_expiry = _used(state, w, now, main)
    if used + weight <= w.share:
        return 0.0
    if header_expiry is not None:
        return max(header_expiry - now, 0.0) + 1e-6
    need = used + weight - w.share
    freed = 0
    for e in sorted((ev for ev in state["events"] if ev[0] > now - w.window_seconds), key=lambda ev: ev[0]):
        t, wt = e[0], e[1]
        freed += wt
        if freed >= need:
            return t + w.window_seconds - now + 1e-6
    return float(w.window_seconds)


QUEUE_POLL_S = 0.01                         # a waiter behind another re-checks this often once its slot is free


def _queue(state: dict, now: float) -> list[dict]:
    """Waiters in arrival order; one whose deadline passed or whose process is gone is dropped."""
    q = [e for e in state.get("queue", []) if e["until"] >= now and _pid_alive(int(e["pid"]))]
    state["queue"] = q
    return q


def acquire(host: str, weight: int, *, caller: str, timeout_s: float,
            clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep) -> Grant | Refused:
    """Grant `weight` on `host`, waiting up to `timeout_s`. Waiting callers queue in the ledger in arrival order and
    a freed slot goes to the earliest live waiter, so a caller that re-acquires right after its grant cannot take
    every slot from another process that is waiting (lock wins alone are not fair)."""
    rows = load_shares()
    row = rows.get(host)
    if row is None:
        return Refused(host, "no-share", None)
    if any(weight > w.share for w in row.windows):
        return Refused(host, "share-exhausted", None)
    deadline = clock() + timeout_s
    me = f"{os.getpid()}-{id(object())}-{time.monotonic_ns()}"
    try:
        while True:
            with _Lock(host):
                now = clock()
                state = _norm(_read(host), row, now)
                q = _queue(state, now)
                mine = next((i for i, e in enumerate(q) if e["id"] == me), len(q))
                halted = state.get("halt_until")
                remote = state.get("remote")
                if halted and halted > now:
                    wait, reason, retry = halted - now, "halted", halted
                elif remote and remote.get("reset_at", 0.0) > now and remote.get("remaining", 0) < weight:
                    wait, reason, retry = remote["reset_at"] - now, REMOTE_REASON, remote["reset_at"]
                else:
                    wait, reason, retry = 0.0, "share-exhausted", None
                    for i, w in enumerate(row.windows):
                        if w.calendar == "utc-month":
                            if state["month_used"] + weight > w.share:
                                state["queue"] = [e for e in q if e["id"] != me]
                                _write(host, state)
                                return Refused(host, MONTHLY_REASON, _next_month(now))
                        elif w.calendar == "utc-day":
                            if _day_used(state, now) + weight > w.share:
                                state["queue"] = [e for e in q if e["id"] != me]
                                _write(host, state)
                                return Refused(host, DAILY_REASON, _next_day(now))
                        else:
                            wait = max(wait, _wait(state, w, weight, now, i == 0))
                    if not wait and mine:                         # earlier waiters must fit first
                        ahead = {**state, "events": state["events"] + [[now, e["weight"]] for e in q[:mine]]}
                        if any(w.window_seconds and _wait(ahead, w, weight, now, i == 0)
                               for i, w in enumerate(row.windows)):
                            wait = QUEUE_POLL_S
                    retry = now + wait if wait else None
                if not wait:
                    state["events"].append([now, weight, caller])
                    state["month_used"] += weight
                    state["queue"] = [e for e in q if e["id"] != me]
                    _write(host, state)
                    return Grant(host, weight, caller, now)
                if now + wait > deadline:             # the wait cannot end before the deadline: refuse at once
                    if mine < len(q):
                        state["queue"] = [e for e in q if e["id"] != me]
                        _write(host, state)
                    return Refused(host, reason, retry)
                if mine == len(q):
                    # kept past the deadline: a live waiter removes its own entry on return, and its sleep often ends a
                    # moment after the deadline (it queued for a slot freeing right then); expiring the entry at the
                    # deadline gave that slot to a process re-acquiring in a tight loop, every window (Linux CI)
                    q.append({"id": me, "pid": os.getpid(), "weight": weight, "until": deadline + LOCK_WAIT_S})
                    _write(host, state)
            sleep(wait)
    except TimeoutError:                          # the lock is out of reach: a cleanup would only wait it out again
        raise
    except BaseException:
        _dequeue(host, row, me, clock)
        raise


def _dequeue(host: str, row: ShareRow, me: str, clock: Callable[[], float]) -> None:
    """Best effort after `acquire` raised: drop the caller's own queue entry so it does not hold others up until it
    expires. A lock or write failure here leaves it to expiry; the original exception is what propagates."""
    try:
        with _Lock(host):
            state = _norm(_read(host), row, clock())
            q = state.get("queue", [])
            if any(e["id"] == me for e in q):
                state["queue"] = [e for e in q if e["id"] != me]
                _write(host, state)
    except Exception:
        pass


def report(host: str, *, used_weight_header: int | None, status: int | None = None,
           clock: Callable[[], float] = time.time,
           remaining: int | None = None, reset_at: float | None = None) -> None:
    row = load_shares().get(host)
    if row is None:
        return
    with _Lock(host):
        now = clock()
        state = _norm(_read(host), row, now)
        if status is not None:
            state["last_status"] = status
        if used_weight_header is not None:
            state["header"] = {"value": int(used_weight_header), "at": now}
        if remaining is not None and reset_at is not None:
            state["remote"] = {"remaining": int(remaining), "reset_at": float(reset_at), "at": now}
        if status is not None and status in BACKOFF_S:
            if row.halt == "utc-day" and status in (418, 429):
                state["halt_until"] = max(state.get("halt_until") or 0.0, _next_day(now))
                state["last_halt_status"] = status
            else:
                length = BACKOFF_S[status]
                if status == 418 and state.get("last_halt_status") == 418:
                    length = min(state.get("last_halt_s", length) * 2, BAN_MAX_S)
                state["halt_until"] = max(state.get("halt_until") or 0.0, now + length)
                state["last_halt_status"], state["last_halt_s"] = status, length
        elif status is not None and status < 400:
            state["last_halt_status"] = None              # a success after a ban ends the 418 doubling
        _write(host, state)


def snapshot(*, clock: Callable[[], float] = time.time) -> dict[str, HostBudget]:
    """Read-only view per host in the share file (for `/collection`). Reads without the lock."""
    now = clock()
    out = {}
    for host, row in load_shares().items():
        state = _norm(_read(host), row, now)
        main = row.windows[0]
        used, _ = _used(state, main, now, True)
        monthly = next((w for w in row.windows if w.calendar == "utc-month"), None)
        halted = state.get("halt_until")
        h = state.get("header")
        out[host] = HostBudget(host, row.unit, main.share, main.window_seconds, used,
                               halted if halted and halted > now else None, state.get("last_status"),
                               h["value"] if h else None, monthly.share if monthly else None,
                               state["month_used"] if monthly else None)
    return out


def usage(host: str, *, clock: Callable[[], float] = time.time) -> dict:
    """Read-only per-window and per-caller usage summary."""
    validate_key_name(host)
    now = clock()
    row = load_shares().get(host)
    state = _norm(_read(host), row, now) if row is not None else _read(host)
    events = state.get("events", [])
    cutoff = now - row.windows[0].window_seconds if row is not None else float("-inf")
    used = 0
    by_caller: dict[str, int] = {}
    for e in events:
        if e[0] > cutoff:
            wt = int(e[1])
            used += wt
            if len(e) > 2 and isinstance(e[2], str):
                by_caller[e[2]] = by_caller.get(e[2], 0) + wt
    windows_out: list[dict] = []
    if row is not None:
        day_start = _day_start(now)
        for w in row.windows:
            if w.calendar == "utc-day":
                w_used = 0
                w_callers: dict[str, int] = {}
                for e in events:
                    if e[0] >= day_start:
                        wt = int(e[1])
                        w_used += wt
                        if len(e) > 2 and isinstance(e[2], str):
                            w_callers[e[2]] = w_callers.get(e[2], 0) + wt
                windows_out.append({"window": "utc-day", "share": w.share, "used": w_used, "by_caller": w_callers})
            elif w.calendar == "utc-month":
                windows_out.append({
                    "window": "utc-month",
                    "share": w.share,
                    "used": int(state.get("month_used", 0)),
                    "by_caller": {},
                })
            else:
                w_cut = now - (w.window_seconds or 0)
                w_used = 0
                w_callers = {}
                for e in events:
                    if e[0] > w_cut:
                        wt = int(e[1])
                        w_used += wt
                        if len(e) > 2 and isinstance(e[2], str):
                            w_callers[e[2]] = w_callers.get(e[2], 0) + wt
                windows_out.append({
                    "window": f"{w.window_seconds}s",
                    "share": w.share,
                    "used": w_used,
                    "by_caller": w_callers,
                })
    return {"host": host, "used": used, "by_caller": by_caller, "windows": windows_out}
