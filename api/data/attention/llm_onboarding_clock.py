"""Pure daily-pass clock and bot_day.json state helpers (AC-A14)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, time as dtime, timedelta, timezone
from pathlib import Path
from typing import Any

from api.data import cache
from api.data.attention import llm_onboarding_store as st
from api.data.telegram_notifier import BRUSSELS_TZ

SCHEMA = 2
EARLIEST_TIME = "07:50"
DEFAULT_FALLBACK_TIME = "09:00"
RETRY_DELAY_SECONDS = 3600
STATES = ("started", "done", "error", "closed")


@dataclass(frozen=True)
class ClockDecision:
    should_run: bool
    reason: str
    attempt: int = 1
    ledger_day: str | None = None
    ledger_stale: bool = False
    ledger_not_ready: bool = False


def _parse_hhmm(value: str) -> dtime:
    hh, mm = value.split(":")
    return dtime(int(hh), int(mm))


def brussels_day(now: datetime) -> str:
    return now.astimezone(BRUSSELS_TZ).date().isoformat()


def utc_day(now: datetime) -> str:
    return now.astimezone(timezone.utc).date().isoformat()


def mark_started(
    day: str,
    started_at: datetime,
    *,
    attempt: int = 1,
    ledger_day: str | None = None,
    ledger_stale: bool = False,
) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "day": day,
        "state": "started",
        "attempt": int(attempt),
        "started_at": st.now_iso(started_at),
        "ledger_day": ledger_day,
        "ledger_stale": bool(ledger_stale),
    }


def mark_done(state: dict[str, Any]) -> dict[str, Any]:
    return {**state, "schema": SCHEMA, "state": "done"}


def mark_error(state: dict[str, Any]) -> dict[str, Any]:
    next_state = "closed" if int(state.get("attempt") or 1) >= 2 else "error"
    return {**state, "schema": SCHEMA, "state": next_state}


def mark_closed(state: dict[str, Any]) -> dict[str, Any]:
    return {**state, "schema": SCHEMA, "state": "closed"}


def retry_due_at(state: dict[str, Any]) -> datetime | None:
    started = st.parse_iso(state.get("started_at"))
    if started is None:
        return None
    return started + timedelta(seconds=RETRY_DELAY_SECONDS)


def read_day(path: Path) -> dict[str, Any] | None:
    """Read `bot_day.json`, interpreting legacy `{"day": D}` as `done` for D."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    day = raw.get("day")
    if not isinstance(day, str) or not day:
        return None
    state = raw.get("state")
    if state is None:
        return {
            "schema": SCHEMA,
            "day": day,
            "state": "done",
            "attempt": 1,
            "started_at": None,
            "ledger_day": None,
            "ledger_stale": False,
        }
    if state not in STATES:
        return None
    attempt = raw.get("attempt")
    attempt_int = attempt if isinstance(attempt, int) and not isinstance(attempt, bool) and attempt >= 1 else 1
    started_at = raw.get("started_at") if isinstance(raw.get("started_at"), str) else None
    ledger_day = raw.get("ledger_day") if isinstance(raw.get("ledger_day"), str) else None
    ledger_stale = bool(raw.get("ledger_stale", False))
    return {
        "schema": SCHEMA,
        "day": day,
        "state": state,
        "attempt": attempt_int,
        "started_at": started_at,
        "ledger_day": ledger_day,
        "ledger_stale": ledger_stale,
    }


def write_day(path: Path, state: dict[str, Any]) -> dict[str, Any]:
    """Persist `bot_day.json` atomically, creating parent directories first."""
    if state.get("state") not in STATES:
        raise ValueError(f"invalid bot_day state: {state.get('state')!r}")
    payload = {
        "schema": SCHEMA,
        "day": state["day"],
        "state": state["state"],
        "attempt": int(state.get("attempt") or 1),
        "started_at": state.get("started_at"),
        "ledger_day": state.get("ledger_day"),
        "ledger_stale": bool(state.get("ledger_stale", False)),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(payload, path)
    return payload


def due(
    now: datetime,
    day_state: dict[str, Any] | None,
    ledger_day: str | None,
    fallback: str = DEFAULT_FALLBACK_TIME,
) -> ClockDecision:
    """Pure decision: whether the daily pass should run at `now`."""
    local = now.astimezone(BRUSSELS_TZ)
    today_bxl = local.date().isoformat()
    today_utc = utc_day(now)

    if day_state is not None and day_state.get("day") == today_bxl:
        state = day_state.get("state")
        attempt = int(day_state.get("attempt") or 1)
        if state == "done":
            return ClockDecision(False, "done", attempt=attempt, ledger_day=ledger_day)
        if state == "closed":
            return ClockDecision(False, "closed", attempt=attempt, ledger_day=ledger_day)
        if state in ("started", "error"):
            if attempt >= 2:
                return ClockDecision(False, "closed", attempt=attempt, ledger_day=ledger_day)
            due_time = retry_due_at(day_state)
            if due_time is not None and now < due_time:
                return ClockDecision(False, "wait_retry", attempt=1, ledger_day=ledger_day)
            is_stale = ledger_day is not None and ledger_day < today_utc
            is_not_ready = ledger_day is None
            return ClockDecision(
                True,
                "retry",
                attempt=2,
                ledger_day=ledger_day,
                ledger_stale=is_stale,
                ledger_not_ready=is_not_ready,
            )

    local_t = local.time()
    if local_t < _parse_hhmm(EARLIEST_TIME):
        return ClockDecision(False, "wait_earliest", attempt=1, ledger_day=ledger_day)

    if ledger_day is not None and ledger_day >= today_utc:
        return ClockDecision(True, "ready", attempt=1, ledger_day=ledger_day, ledger_stale=False, ledger_not_ready=False)

    if local_t < _parse_hhmm(fallback):
        return ClockDecision(False, "wait_ledger", attempt=1, ledger_day=ledger_day)

    if ledger_day is None:
        return ClockDecision(True, "fallback_not_ready", attempt=1, ledger_day=None, ledger_stale=False, ledger_not_ready=True)
    return ClockDecision(True, "fallback_stale", attempt=1, ledger_day=ledger_day, ledger_stale=True, ledger_not_ready=False)


class LedgerDayReader:
    """Stat-prechecked reader for `coin_ledger.json`'s `last_advanced_date`."""

    def __init__(self) -> None:
        self._key: tuple[str, int, int] | None = None
        self._day: str | None = None

    def read(self, path: Path) -> str | None:
        try:
            st_info = path.stat()
        except OSError:
            self._key = None
            self._day = None
            return None
        key = (str(path), st_info.st_mtime_ns, st_info.st_size)
        if self._key == key:
            return self._day
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._key = key
            self._day = None
            return None
        val = raw.get("last_advanced_date") if isinstance(raw, dict) else None
        self._key = key
        self._day = val if isinstance(val, str) and val.strip() else None
        return self._day
