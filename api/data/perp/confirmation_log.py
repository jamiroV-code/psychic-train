"""Append-only owner decisions. Damaged history is preserved for manual recovery.

Run ``python -m api.data.perp.confirmation_log --verify`` for a locked,
read-only inspection; this module never repairs or replaces history.
"""
from __future__ import annotations

import argparse
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import threading

from api.data.perp import textlog

_ZERO = "0" * 64
_EVENTS = {"confirm", "reject", "approve", "withdraw"}
_BASE = {"event", "model_id", "model_name", "model_version"}
_META = {"seq", "ts_utc", "prev", "hash"}
_IN_LINE = threading.Lock()                                          # the lock file is looked at in turns without an order: who has bad luck for two seconds is refused
_IN_LINE_SECONDS = 30


@dataclass(frozen=True)
class LogState:
    status: str
    records: tuple[dict, ...] = ()
    torn_tail: int = 0
    reason: str | None = None
    bad_line: int | None = None
    last_hash: str = _ZERO


class LogLockError(RuntimeError):
    def __init__(self, reason: str, problems=()):
        super().__init__(reason)
        self.reason = reason
        self.problems = tuple(problems)


class LogUnreadableError(RuntimeError):
    def __init__(self, state: LogState):
        super().__init__(state.reason or "history unreadable")
        self.state = state


class LogWriteError(RuntimeError):
    def __init__(self, reason: str, problems=()):
        super().__init__(reason)
        self.reason = reason
        self.problems = tuple(problems)


@dataclass(frozen=True)
class AppendResult:
    state: LogState
    record: dict | None
    appended: bool


def log_path() -> Path:
    configured = os.environ.get("SCREENER_PERP_LOG_PATH")
    return Path(configured) if configured else Path(__file__).resolve().parents[1] / "local" / "perp" / "confirmations.jsonl"


def _canonical(value: dict) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _digest(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _event(value: Mapping) -> dict:
    result = dict(value)
    kind = result.get("event")
    if not isinstance(kind, str) or kind not in _EVENTS:
        raise ValueError("invalid event")
    fields = _BASE | ({"reading", "data_day"} if kind in {"confirm", "reject"} else set())
    if set(result) != fields or any(not isinstance(v, str) or not v.strip() for v in result.values()):
        raise ValueError("invalid event fields")
    if "data_day" in result:
        day = date.fromisoformat(result["data_day"])
        if day.isoformat() != result["data_day"]:
            raise ValueError("invalid data day")
    return result


def _record(value, previous: str, sequence: int) -> None:
    if not isinstance(value, dict) or not _META <= value.keys():
        raise ValueError("invalid record fields")
    _event({key: item for key, item in value.items() if key not in _META})
    seq = value["seq"]
    if type(seq) is not int or seq <= sequence or seq <= 0:
        raise ValueError("non-increasing sequence")
    timestamp = value["ts_utc"]
    if not isinstance(timestamp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", timestamp):
        raise ValueError("invalid UTC timestamp")
    datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
    for key in ("prev", "hash"):
        if not isinstance(value[key], str) or not re.fullmatch(r"[0-9a-f]{64}", value[key]):
            raise ValueError("invalid digest")
    if value["prev"] != previous:
        raise ValueError("broken previous-line link")
    if value["hash"] != _digest(_canonical({key: item for key, item in value.items() if key != "hash"})):
        raise ValueError("wrong record hash")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def _read(handle) -> LogState:
    lines = handle.read_lines(preserve_empty=True, decode_errors="surrogateescape")
    if textlog.PROBLEM_READ_DENIED in handle.problems:
        return LogState("unreadable", reason="data-read-denied")
    records = []
    previous = _ZERO
    torn = int(textlog.PROBLEM_TORN_LINE in handle.problems)
    fragments: list[int] = []
    for number, raw in enumerate(lines, 1):
        try:
            value = json.loads(raw, object_pairs_hook=_pairs)
        except json.JSONDecodeError:
            torn += 1
            fragments.append(number)
            continue
        except ValueError as exc:
            return LogState("unreadable", tuple(records), torn, str(exc), number, previous)
        if any(0xDC80 <= ord(char) <= 0xDCFF for char in raw):
            torn += 1
            fragments.append(number)
            continue
        try:
            _record(value, previous, records[-1]["seq"] if records else 0)
            previous = _digest(raw)
        except (ValueError, TypeError, UnicodeError, OverflowError) as exc:
            return LogState("unreadable", tuple(records), torn, str(exc), number, previous)
        records.append(value)
        fragments.clear()
    if len(fragments) + int(textlog.PROBLEM_TORN_LINE in handle.problems) > 1:
        return LogState("unreadable", tuple(records), torn, "unlinked trailing fragments", fragments[0], previous)
    return LogState("ok" if records else "empty", tuple(records), torn, last_hash=previous)


def _check_problems(handle) -> None:
    problems = tuple(handle.problems)
    failures = [item for item in problems if item != textlog.PROBLEM_TORN_LINE]
    if failures:
        reason = failures[-1]
        if reason.startswith("lock-") or reason == textlog.PROBLEM_GUARD_LEFT:
            raise LogLockError(reason, problems)
        raise LogWriteError(reason, problems)


def _locked_operation(operation):
    """The requests of this program wait in line; the lock file is for the other programs."""
    if not _IN_LINE.acquire(timeout=_IN_LINE_SECONDS):
        raise LogLockError("lock-held")
    try:
        return _with_lock_file(operation)
    finally:
        _IN_LINE.release()


def _with_lock_file(operation):
    handle = None
    try:
        log_path().parent.mkdir(parents=True, exist_ok=True)
        with textlog.locked(log_path(), wait_seconds=2, takeover=False, torn_suffix=" !TORN") as handle:
            result = operation(handle)
    except textlog.LockHeld as exc:
        raise LogLockError(exc.reason, exc.problems) from exc
    except OSError as exc:
        raise LogWriteError("data-operation-denied", getattr(handle, "problems", ())) from exc
    finally:
        # Release can fail after a successful read or write. Never report success
        # while a lock has been left behind (even if the append reached disk).
        if handle is not None:
            lock_problems = [p for p in handle.problems if p.startswith("lock-") or p == textlog.PROBLEM_GUARD_LEFT]
            if lock_problems:
                raise LogLockError(lock_problems[-1], handle.problems)
    return result


def read() -> LogState:
    return _locked_operation(_read)


def append(event: Mapping[str, str], *, check_current: Callable[[LogState], None]) -> AppendResult:
    payload = _event(event)
    def operation(handle):
        state = _read(handle)
        if state.status == "unreadable":
            raise LogUnreadableError(state)
        check_current(state)
        family = {"confirm", "reject"} if payload["event"] in {"confirm", "reject"} else {"approve", "withdraw"}
        keys = ("event", "model_version", "reading", "data_day") if "confirm" in family else ("event", "model_version")
        latest = next((r for r in reversed(state.records) if r["model_id"] == payload["model_id"] and r["event"] in family), None)
        if latest is not None and all(latest.get(key) == payload.get(key) for key in keys):
            return AppendResult(state, latest, False)
        record = dict(payload, seq=state.records[-1]["seq"] + 1 if state.records else 1,
                      ts_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), prev=state.last_hash)
        record["hash"] = _digest(_canonical(record))
        raw = _canonical(record)
        if not handle.append(raw):
            _check_problems(handle)
            raise LogWriteError("append-refused", handle.problems)
        _check_problems(handle)
        updated = LogState("ok", state.records + (record,), state.torn_tail, last_hash=_digest(raw))
        return AppendResult(updated, record, True)
    return _locked_operation(operation)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", required=True)
    parser.parse_args(argv)
    try:
        state = read()
    except (LogLockError, LogWriteError) as exc:
        print(f"status=unreadable count=unknown first_bad_line=unknown lock={exc.reason}")
        print("Manual recovery only: stop the API, inspect and preserve history and lock artifacts; never discard history.")
        return 1
    print(f"status={state.status} count={len(state.records)} first_bad_line={state.bad_line} lock=released torn_tail={state.torn_tail}")
    if state.status == "unreadable":
        print("Manual recovery only: stop the API; preserve the original history by hand under a dated name in the same directory before restarting with an empty log. Confirmations and approvals must be repeated. No automatic repair is performed.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
