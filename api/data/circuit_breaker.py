"""Persistent SQLite-backed circuit breaker with monotonic cooldowns.

States: `closed` | `open` | `half_open`.
- Trips after `consecutive_failures >= failure_threshold` (hysteresis).
- Persists `cooldown_until_utc` across process restarts.
- Uses `time.monotonic()` for cooldown progression inside a running process so
  wall-clock / DST jumps never prematurely close or hang a breaker.
- Permits strictly one `half_open` probe (`probe_in_flight = 1`).
- Persists closed error codes only — never raw `str(exc)`, tokens, or URLs.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Any

from api.data.supervisor_store import SupervisorStore, iso_z, parse_utc, utc_now

CLOSED_ERROR_CODES: frozenset[str] = frozenset({
    "rate_limited",
    "timeout",
    "http_5xx",
    "http_4xx",
    "network_error",
    "auth_error",
    "malformed_payload",
    "schema_drift",
    "partial_zero",
    "unknown_error",
})


def normalize_error_code(error_code: str | BaseException | None) -> str:
    """Map arbitrary inputs or exceptions onto the closed error-code set."""
    if isinstance(error_code, str) and error_code in CLOSED_ERROR_CODES:
        return error_code
    return "unknown_error"


class CircuitBreaker:
    """Persistent circuit breaker backed by `SupervisorStore.circuit_breakers`."""

    def __init__(
        self,
        store: SupervisorStore,
        *,
        failure_threshold: int = 3,
        cooldown_seconds: float = 900.0,
    ) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must be non-negative")
        self.store = store
        self.default_failure_threshold = int(failure_threshold)
        self.default_cooldown_seconds = float(cooldown_seconds)
        # Tracks providers opened or re-anchored inside this process instance:
        # provider -> (anchor_mono, remaining_cooldown_seconds)
        self._mono_anchors: dict[str, tuple[float, float]] = {}

    def get_state(self, provider: str) -> dict[str, Any] | None:
        with self.store.read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM circuit_breakers WHERE provider = ?",
                (provider,),
            ).fetchone()
            return dict(row) if row is not None else None

    def list_states(self) -> list[dict[str, Any]]:
        with self.store.read_conn() as conn:
            rows = conn.execute("SELECT * FROM circuit_breakers ORDER BY provider").fetchall()
            return [dict(r) for r in rows]

    def allow_request(
        self,
        provider: str,
        *,
        now_utc: datetime | None = None,
        now_mono: float | None = None,
    ) -> bool:
        now = utc_now(now_utc)
        mono = time.monotonic() if now_mono is None else float(now_mono)
        now_str = iso_z(now)

        with self.store.write_tx() as conn:
            row = conn.execute(
                "SELECT * FROM circuit_breakers WHERE provider = ?",
                (provider,),
            ).fetchone()
            if row is None:
                return True

            state = str(row["state"])
            if state == "closed":
                return True

            if state == "half_open":
                if int(row["probe_in_flight"]) == 0:
                    conn.execute(
                        "UPDATE circuit_breakers SET probe_in_flight = 1, updated_at_utc = ? WHERE provider = ?",
                        (now_str, provider),
                    )
                    return True
                return False

            # state == "open"
            cooldown_secs = float(row["cooldown_seconds"])
            cooldown_until_str = row["cooldown_until_utc"]

            if provider in self._mono_anchors:
                anchor_mono, remaining_secs = self._mono_anchors[provider]
                if mono >= anchor_mono:
                    cooldown_elapsed = (mono - anchor_mono) >= remaining_secs
                else:
                    cooldown_elapsed = cooldown_until_str is not None and now >= parse_utc(cooldown_until_str)
            else:
                # Fresh process restart: rely on persisted cooldown_until_utc, then anchor monotonically.
                if cooldown_until_str is None:
                    cooldown_elapsed = True
                else:
                    cooldown_until = parse_utc(cooldown_until_str)
                    remaining = (cooldown_until - now).total_seconds()
                    if remaining <= 0:
                        cooldown_elapsed = True
                    else:
                        cooldown_elapsed = False
                        self._mono_anchors[provider] = (mono, remaining)

            if not cooldown_elapsed:
                return False

            conn.execute(
                "UPDATE circuit_breakers SET state = 'half_open', probe_in_flight = 1, updated_at_utc = ? "
                "WHERE provider = ?",
                (now_str, provider),
            )
            self._mono_anchors.pop(provider, None)
            return True

    def record_failure(
        self,
        provider: str,
        error_code: str | BaseException | None = None,
        *,
        now_utc: datetime | None = None,
        now_mono: float | None = None,
        failure_threshold: int | None = None,
        cooldown_seconds: float | None = None,
    ) -> dict[str, Any]:
        now = utc_now(now_utc)
        mono = time.monotonic() if now_mono is None else float(now_mono)
        now_str = iso_z(now)
        code = normalize_error_code(error_code)

        with self.store.write_tx() as conn:
            row = conn.execute(
                "SELECT * FROM circuit_breakers WHERE provider = ?",
                (provider,),
            ).fetchone()
            threshold = int(
                failure_threshold
                if failure_threshold is not None
                else (row["failure_threshold"] if row is not None else self.default_failure_threshold)
            )
            cooldown = float(
                cooldown_seconds
                if cooldown_seconds is not None
                else (row["cooldown_seconds"] if row is not None else self.default_cooldown_seconds)
            )

            prev_state = str(row["state"]) if row is not None else "closed"
            failures = (int(row["consecutive_failures"]) if row is not None else 0) + 1

            if prev_state == "half_open" or failures >= threshold:
                new_state = "open"
                opened_at = now_str
                cooldown_until = iso_z(now + timedelta(seconds=cooldown))
                opened_mono = mono
                self._mono_anchors[provider] = (mono, cooldown)
            else:
                new_state = "closed"
                opened_at = None
                cooldown_until = None
                opened_mono = None

            conn.execute(
                """
                INSERT OR REPLACE INTO circuit_breakers (
                  provider, state, consecutive_failures, failure_threshold, cooldown_seconds,
                  opened_at_utc, cooldown_until_utc, opened_mono, last_error_code,
                  probe_in_flight, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    provider, new_state, failures, threshold, cooldown,
                    opened_at, cooldown_until, opened_mono, code, now_str,
                ),
            )
            saved = conn.execute(
                "SELECT * FROM circuit_breakers WHERE provider = ?",
                (provider,),
            ).fetchone()
            return dict(saved)

    def record_success(
        self,
        provider: str,
        *,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        now_str = iso_z(now_utc)
        self._mono_anchors.pop(provider, None)
        with self.store.write_tx() as conn:
            row = conn.execute(
                "SELECT failure_threshold, cooldown_seconds FROM circuit_breakers WHERE provider = ?",
                (provider,),
            ).fetchone()
            threshold = int(row["failure_threshold"]) if row is not None else self.default_failure_threshold
            cooldown = float(row["cooldown_seconds"]) if row is not None else self.default_cooldown_seconds
            conn.execute(
                """
                INSERT OR REPLACE INTO circuit_breakers (
                  provider, state, consecutive_failures, failure_threshold, cooldown_seconds,
                  opened_at_utc, cooldown_until_utc, opened_mono, last_error_code,
                  probe_in_flight, updated_at_utc
                ) VALUES (?, 'closed', 0, ?, ?, NULL, NULL, NULL, NULL, 0, ?)
                """,
                (provider, threshold, cooldown, now_str),
            )
            saved = conn.execute(
                "SELECT * FROM circuit_breakers WHERE provider = ?",
                (provider,),
            ).fetchone()
            return dict(saved)

    def release_orphaned_probes(self, *, now_utc: datetime | None = None) -> int:
        """Clear `probe_in_flight` on startup if a previous process crashed mid-probe."""
        now_str = iso_z(now_utc)
        with self.store.write_tx() as conn:
            cur = conn.execute(
                "UPDATE circuit_breakers SET probe_in_flight = 0, updated_at_utc = ? "
                "WHERE state = 'half_open' AND probe_in_flight != 0",
                (now_str,),
            )
            return int(cur.rowcount)
