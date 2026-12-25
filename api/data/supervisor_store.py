"""SQLite WAL telemetry store (`<data_root>/state/supervisor.sqlite3`).

Owns schema v1 across all 11 supervisor tables (`dataset_state`, `job_checkpoints`,
`circuit_breakers`, `rolling_budgets`, `first_seen_audit`, `alert_state`,
`quarantine_log`, `supervisor_heartbeat`, `supervisor_events`, and Step R's additive
`audit_results` and `dataset_subsources`), atomic `BEGIN IMMEDIATE` rolling budget
reservations, and idempotent migration of legacy `budget.sqlite3`.

The Step R tables are created with `CREATE TABLE IF NOT EXISTS` and `SCHEMA_VERSION` stays 1 (P15): a version 1
file gains them on open, and a revert leaves two harmless tables behind.
"""
from __future__ import annotations

import json
import math
import os
import random
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

from api.data import cache

SCHEMA_VERSION = 1

EXPECTED_TABLES: tuple[str, ...] = (
    "alert_state",
    "audit_results",
    "circuit_breakers",
    "dataset_state",
    "dataset_subsources",
    "first_seen_audit",
    "job_checkpoints",
    "quarantine_log",
    "rolling_budgets",
    "supervisor_events",
    "supervisor_heartbeat",
)

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS dataset_state (
  dataset_id TEXT PRIMARY KEY,
  domain TEXT NOT NULL,
  recovery_mode TEXT NOT NULL,
  status TEXT NOT NULL,
  reason TEXT,
  upstream_dataset_id TEXT,
  last_success_utc TEXT,
  last_attempt_utc TEXT,
  last_bar_utc TEXT,
  next_refresh_utc TEXT,
  next_attempt_utc TEXT,
  budget_unlock_utc TEXT,
  action_required TEXT,
  auto_healed_count_24h INTEGER NOT NULL DEFAULT 0,
  consecutive_failures INTEGER NOT NULL DEFAULT 0,
  internal_gaps_json TEXT NOT NULL DEFAULT '[]',
  permanent_gaps_json TEXT NOT NULL DEFAULT '[]',
  schema_version TEXT,
  updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS job_checkpoints (
  job_id TEXT PRIMARY KEY,
  dataset_id TEXT NOT NULL,
  run_id TEXT NOT NULL,
  step_index INTEGER NOT NULL,
  total_steps INTEGER NOT NULL,
  cursor_json TEXT NOT NULL,
  status TEXT NOT NULL,
  started_at_utc TEXT NOT NULL,
  updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS circuit_breakers (
  provider TEXT PRIMARY KEY,
  state TEXT NOT NULL,
  consecutive_failures INTEGER NOT NULL DEFAULT 0,
  failure_threshold INTEGER NOT NULL DEFAULT 3,
  cooldown_seconds REAL NOT NULL DEFAULT 900.0,
  opened_at_utc TEXT,
  cooldown_until_utc TEXT,
  opened_mono REAL,
  last_error_code TEXT,
  probe_in_flight INTEGER NOT NULL DEFAULT 0,
  updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rolling_budgets (
  budget_key TEXT PRIMARY KEY,
  window_seconds INTEGER NOT NULL,
  max_units INTEGER NOT NULL,
  used_units INTEGER NOT NULL DEFAULT 0,
  window_started_utc TEXT NOT NULL,
  unlock_at_utc TEXT NOT NULL,
  last_attempt_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS first_seen_audit (
  dataset_id TEXT NOT NULL,
  observation_key TEXT NOT NULL,
  first_seen_utc TEXT NOT NULL,
  last_revised_utc TEXT NOT NULL,
  revision_count INTEGER NOT NULL DEFAULT 0,
  value_hash TEXT NOT NULL,
  PRIMARY KEY (dataset_id, observation_key)
);

CREATE TABLE IF NOT EXISTS alert_state (
  alert_key TEXT PRIMARY KEY,
  severity TEXT NOT NULL,
  state TEXT NOT NULL,
  first_seen_utc TEXT NOT NULL,
  last_sent_utc TEXT,
  occurrence_count INTEGER NOT NULL DEFAULT 1,
  resolved_utc TEXT,
  last_payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quarantine_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dataset_id TEXT NOT NULL,
  provider TEXT NOT NULL,
  reason TEXT NOT NULL,
  quarantine_path TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL,
  created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS supervisor_heartbeat (
  worker_name TEXT PRIMARY KEY,
  pid INTEGER NOT NULL,
  started_at_utc TEXT NOT NULL,
  last_tick_utc TEXT NOT NULL,
  last_tick_mono REAL NOT NULL,
  bootstrapping INTEGER NOT NULL DEFAULT 0,
  active_jobs_json TEXT NOT NULL DEFAULT '[]',
  revision INTEGER NOT NULL DEFAULT 1,
  last_digest_date_brussels TEXT
);

CREATE TABLE IF NOT EXISTS supervisor_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  event_type TEXT NOT NULL,
  dataset_id TEXT,
  status TEXT,
  reason TEXT,
  duration_ms INTEGER,
  detail TEXT
);

CREATE INDEX IF NOT EXISTS idx_supervisor_events_ts_id
  ON supervisor_events (ts_utc DESC, id DESC);

CREATE TABLE IF NOT EXISTS audit_results (
  dataset_id TEXT NOT NULL,
  subsource_id TEXT NOT NULL,
  day_utc TEXT NOT NULL,
  check_id TEXT NOT NULL,
  verdict TEXT NOT NULL,
  hits INTEGER NOT NULL DEFAULT 0,
  first_utc TEXT NOT NULL,
  last_utc TEXT NOT NULL,
  last_run_id TEXT,
  PRIMARY KEY (dataset_id, subsource_id, day_utc, check_id, verdict)
);

CREATE TABLE IF NOT EXISTS dataset_subsources (
  dataset_id TEXT NOT NULL,
  subsource_id TEXT NOT NULL,
  status TEXT NOT NULL,
  reason TEXT,
  last_bar_utc TEXT,
  detail_json TEXT NOT NULL DEFAULT '{}',
  updated_at_utc TEXT NOT NULL,
  PRIMARY KEY (dataset_id, subsource_id)
);
"""

AUDIT_REASON_PREFIX = "audit:"


def utc_now(dt: datetime | None = None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def iso_z(dt: datetime | str | None = None) -> str:
    if isinstance(dt, str):
        parsed = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        return iso_z(parsed)
    resolved = utc_now(dt)
    return resolved.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def default_store_path() -> Path:
    return cache.data_root() / "state" / "supervisor.sqlite3"


@dataclass(frozen=True)
class BudgetReservation:
    allowed: bool
    budget_key: str
    used_units: int
    max_units: int
    remaining_units: int
    window_started_utc: str
    unlock_at_utc: str

    def __bool__(self) -> bool:
        return self.allowed


class SupervisorStore:
    """Thread- and multi-process-safe SQLite WAL telemetry store."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_store_path()
        self.ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=15000;")
        return conn

    @contextmanager
    def read_conn(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def write_tx(self) -> Iterator[sqlite3.Connection]:
        """Execute a serialized write transaction using `BEGIN IMMEDIATE`."""
        conn = self._connect()
        try:
            for attempt in range(8):
                try:
                    conn.execute("BEGIN IMMEDIATE")
                    break
                except sqlite3.OperationalError as exc:
                    msg = str(exc).lower()
                    if ("locked" in msg or "busy" in msg) and attempt < 7:
                        time.sleep(0.01 * (attempt + 1) + random.uniform(0.0, 0.02))
                        continue
                    raise
            yield conn
            if conn.in_transaction:
                conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
            raise
        finally:
            conn.close()

    def ensure_schema(self) -> None:
        conn = self._connect()
        try:
            for attempt in range(8):
                try:
                    conn.execute("PRAGMA journal_mode=WAL;")
                    conn.execute("PRAGMA synchronous=NORMAL;")
                    break
                except sqlite3.OperationalError as exc:
                    msg = str(exc).lower()
                    if ("locked" in msg or "busy" in msg) and attempt < 7:
                        time.sleep(0.01 * (attempt + 1) + random.uniform(0.0, 0.02))
                        continue
                    raise
        finally:
            conn.close()
        with self.write_tx() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(f"Unsupported supervisor_store schema version: {version}")
            for stmt in _SCHEMA_SQL.split(";"):
                sql = stmt.strip()
                if sql:
                    conn.execute(sql)
            if version == 0:
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    # ------------------------------------------------------------------ Budgets

    def reserve_budget(
        self,
        budget_key: str,
        window_seconds: int,
        max_units: int,
        now_utc: datetime | None = None,
        *,
        units: int = 1,
    ) -> BudgetReservation:
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        if max_units < 0 or units <= 0:
            raise ValueError("max_units must be >= 0 and units must be > 0")
        now = utc_now(now_utc)
        now_str = iso_z(now)
        with self.write_tx() as conn:
            row = conn.execute(
                "SELECT window_seconds, max_units, used_units, window_started_utc, unlock_at_utc "
                "FROM rolling_budgets WHERE budget_key = ?",
                (budget_key,),
            ).fetchone()

            if row is None or (now - parse_utc(row["window_started_utc"])).total_seconds() >= window_seconds:
                unlock_str = iso_z(now + timedelta(seconds=window_seconds))
                if units > max_units:
                    conn.execute(
                        "INSERT OR REPLACE INTO rolling_budgets "
                        "(budget_key, window_seconds, max_units, used_units, window_started_utc, unlock_at_utc, last_attempt_utc) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (budget_key, window_seconds, max_units, 0, now_str, unlock_str, now_str),
                    )
                    return BudgetReservation(False, budget_key, 0, max_units, max_units, now_str, unlock_str)
                conn.execute(
                    "INSERT OR REPLACE INTO rolling_budgets "
                    "(budget_key, window_seconds, max_units, used_units, window_started_utc, unlock_at_utc, last_attempt_utc) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (budget_key, window_seconds, max_units, units, now_str, unlock_str, now_str),
                )
                return BudgetReservation(
                    True, budget_key, units, max_units, max_units - units, now_str, unlock_str
                )

            used = int(row["used_units"])
            win_started = str(row["window_started_utc"])
            unlock_str = str(row["unlock_at_utc"])
            if used + units <= max_units:
                new_used = used + units
                conn.execute(
                    "UPDATE rolling_budgets SET used_units = ?, max_units = ?, window_seconds = ?, last_attempt_utc = ? "
                    "WHERE budget_key = ?",
                    (new_used, max_units, window_seconds, now_str, budget_key),
                )
                return BudgetReservation(
                    True, budget_key, new_used, max_units, max_units - new_used, win_started, unlock_str
                )

            conn.execute(
                "UPDATE rolling_budgets SET last_attempt_utc = ? WHERE budget_key = ?",
                (now_str, budget_key),
            )
            return BudgetReservation(
                False, budget_key, used, max_units, max(0, max_units - used), win_started, unlock_str
            )

    def get_budget(self, budget_key: str) -> dict[str, Any] | None:
        with self.read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM rolling_budgets WHERE budget_key = ?",
                (budget_key,),
            ).fetchone()
            return dict(row) if row is not None else None

    def list_budgets(self) -> list[dict[str, Any]]:
        with self.read_conn() as conn:
            rows = conn.execute("SELECT * FROM rolling_budgets ORDER BY budget_key").fetchall()
            return [dict(r) for r in rows]

    def upsert_budget_snapshot(
        self,
        *,
        budget_key: str,
        window_seconds: int,
        max_units: int,
        used_units: int,
        window_started_utc: str,
        unlock_at_utc: str,
        last_attempt_utc: str,
    ) -> None:
        """Passively mirror an external budget snapshot (e.g. Pair Trading `_budget/`) into SQLite."""
        with self.write_tx() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO rolling_budgets "
                "(budget_key, window_seconds, max_units, used_units, window_started_utc, unlock_at_utc, last_attempt_utc) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    budget_key,
                    max(1, int(window_seconds)),
                    max(0, int(max_units)),
                    max(0, int(used_units)),
                    str(window_started_utc),
                    str(unlock_at_utc),
                    str(last_attempt_utc),
                ),
            )

    def migrate_legacy_etf_budget(self, legacy_db_path: Path | None = None) -> bool:
        """Idempotently import `bg-etf` lock timestamp from `budget.sqlite3`.

        Never resets or loosens an existing equal or newer lock.
        """
        if legacy_db_path is None:
            base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
            legacy_db_path = base / "my_site" / "htf-budget" / "budget.sqlite3"
        path = Path(legacy_db_path)
        if not path.exists() or path.stat().st_size == 0:
            return False

        legacy_conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=3.0)
        try:
            has_table = legacy_conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='attempts'"
            ).fetchone()
            if has_table is None:
                return False
            row = legacy_conn.execute(
                "SELECT attempted FROM attempts WHERE provider='bg-etf'"
            ).fetchone()
            if row is None:
                return False
            raw_ts = row[0]
        finally:
            legacy_conn.close()

        if raw_ts is None or isinstance(raw_ts, bool) or not isinstance(raw_ts, (int, float)):
            raise ValueError("Invalid legacy ETF budget timestamp")
        ts_val = float(raw_ts)
        if not math.isfinite(ts_val) or ts_val <= 0:
            raise ValueError("Non-finite or non-positive legacy ETF budget timestamp")

        attempted_dt = datetime.fromtimestamp(ts_val, tz=timezone.utc)
        attempted_str = iso_z(attempted_dt)
        unlock_str = iso_z(attempted_dt + timedelta(seconds=86400))

        with self.write_tx() as conn:
            existing = conn.execute(
                "SELECT window_started_utc, used_units FROM rolling_budgets WHERE budget_key = 'bg-etf'"
            ).fetchone()
            if existing is not None:
                existing_dt = parse_utc(existing["window_started_utc"])
                if attempted_dt <= existing_dt:
                    return False
            conn.execute(
                "INSERT OR REPLACE INTO rolling_budgets "
                "(budget_key, window_seconds, max_units, used_units, window_started_utc, unlock_at_utc, last_attempt_utc) "
                "VALUES ('bg-etf', 86400, 1, 1, ?, ?, ?)",
                (attempted_str, unlock_str, attempted_str),
            )
            return True

    # -------------------------------------------------------------- Checkpoints

    def save_checkpoint(
        self,
        *,
        job_id: str,
        dataset_id: str,
        run_id: str,
        step_index: int,
        total_steps: int,
        cursor: dict[str, Any],
        status: str = "in_progress",
        now_utc: datetime | None = None,
    ) -> None:
        if status not in ("in_progress", "completed", "failed"):
            raise ValueError(f"Invalid checkpoint status: {status}")
        now_str = iso_z(now_utc)
        cursor_json = json.dumps(cursor, sort_keys=True, separators=(",", ":"), allow_nan=False)
        with self.write_tx() as conn:
            existing = conn.execute(
                "SELECT started_at_utc FROM job_checkpoints WHERE job_id = ?",
                (job_id,),
            ).fetchone()
            started = existing["started_at_utc"] if existing is not None else now_str
            conn.execute(
                "INSERT OR REPLACE INTO job_checkpoints "
                "(job_id, dataset_id, run_id, step_index, total_steps, cursor_json, status, started_at_utc, updated_at_utc) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (job_id, dataset_id, run_id, int(step_index), int(total_steps), cursor_json, status, started, now_str),
            )

    def load_checkpoint(self, job_id: str) -> dict[str, Any] | None:
        with self.read_conn() as conn:
            row = conn.execute("SELECT * FROM job_checkpoints WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                return None
            out = dict(row)
            out["cursor"] = json.loads(out["cursor_json"])
            return out

    def complete_checkpoint(self, job_id: str, *, now_utc: datetime | None = None) -> None:
        self._set_checkpoint_status(job_id, "completed", now_utc=now_utc)

    def fail_checkpoint(self, job_id: str, *, now_utc: datetime | None = None) -> None:
        self._set_checkpoint_status(job_id, "failed", now_utc=now_utc)

    def _set_checkpoint_status(self, job_id: str, status: str, *, now_utc: datetime | None = None) -> None:
        now_str = iso_z(now_utc)
        with self.write_tx() as conn:
            conn.execute(
                "UPDATE job_checkpoints SET status = ?, updated_at_utc = ? WHERE job_id = ?",
                (status, now_str, job_id),
            )

    def list_checkpoints(self, dataset_id: str | None = None) -> list[dict[str, Any]]:
        with self.read_conn() as conn:
            if dataset_id is None:
                rows = conn.execute("SELECT * FROM job_checkpoints ORDER BY updated_at_utc DESC").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM job_checkpoints WHERE dataset_id = ? ORDER BY updated_at_utc DESC",
                    (dataset_id,),
                ).fetchall()
            result = []
            for r in rows:
                item = dict(r)
                item["cursor"] = json.loads(item["cursor_json"])
                result.append(item)
            return result

    # ------------------------------------------------------------ Dataset State

    def upsert_dataset_state(
        self,
        *,
        dataset_id: str,
        domain: str,
        recovery_mode: str,
        status: str,
        reason: str | None = None,
        upstream_dataset_id: str | None = None,
        last_success_utc: str | None = None,
        last_attempt_utc: str | None = None,
        last_bar_utc: str | None = None,
        next_refresh_utc: str | None = None,
        next_attempt_utc: str | None = None,
        budget_unlock_utc: str | None = None,
        action_required: str | None = None,
        auto_healed_count_24h: int = 0,
        consecutive_failures: int = 0,
        internal_gaps: list[str] | None = None,
        permanent_gaps: list[str] | None = None,
        schema_version: str | None = None,
        now_utc: datetime | None = None,
    ) -> None:
        updated = iso_z(now_utc)
        internal_json = json.dumps(internal_gaps or [], separators=(",", ":"))
        permanent_json = json.dumps(permanent_gaps or [], separators=(",", ":"))
        with self.write_tx() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO dataset_state (
                  dataset_id, domain, recovery_mode, status, reason, upstream_dataset_id,
                  last_success_utc, last_attempt_utc, last_bar_utc, next_refresh_utc,
                  next_attempt_utc, budget_unlock_utc, action_required,
                  auto_healed_count_24h, consecutive_failures,
                  internal_gaps_json, permanent_gaps_json, schema_version, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_id, domain, recovery_mode, status, reason, upstream_dataset_id,
                    last_success_utc, last_attempt_utc, last_bar_utc, next_refresh_utc,
                    next_attempt_utc, budget_unlock_utc, action_required,
                    int(auto_healed_count_24h), int(consecutive_failures),
                    internal_json, permanent_json, schema_version, updated,
                ),
            )

    def get_dataset_state(self, dataset_id: str) -> dict[str, Any] | None:
        with self.read_conn() as conn:
            row = conn.execute("SELECT * FROM dataset_state WHERE dataset_id = ?", (dataset_id,)).fetchone()
            if row is None:
                return None
            out = dict(row)
            out["internal_gaps"] = json.loads(out["internal_gaps_json"])
            out["permanent_gaps"] = json.loads(out["permanent_gaps_json"])
            return out

    def list_dataset_states(self) -> list[dict[str, Any]]:
        with self.read_conn() as conn:
            rows = conn.execute("SELECT * FROM dataset_state ORDER BY dataset_id").fetchall()
            out = []
            for row in rows:
                d = dict(row)
                d["internal_gaps"] = json.loads(d["internal_gaps_json"])
                d["permanent_gaps"] = json.loads(d["permanent_gaps_json"])
                out.append(d)
            return out

    # --------------------------------------------------------------- First Seen

    def get_first_seen(self, dataset_id: str, observation_key: str) -> dict[str, Any] | None:
        with self.read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM first_seen_audit WHERE dataset_id = ? AND observation_key = ?",
                (dataset_id, observation_key),
            ).fetchone()
            return dict(row) if row is not None else None

    # --------------------------------------------------------------- Quarantine

    def record_quarantine_entry(
        self,
        *,
        dataset_id: str,
        provider: str,
        reason: str,
        quarantine_path: str,
        payload_sha256: str,
        created_at_utc: str,
    ) -> int:
        with self.write_tx() as conn:
            cur = conn.execute(
                "INSERT INTO quarantine_log "
                "(dataset_id, provider, reason, quarantine_path, payload_sha256, created_at_utc) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (dataset_id, provider, reason, quarantine_path, payload_sha256, created_at_utc),
            )
            return int(cur.lastrowid)

    def list_quarantine_entries(self, dataset_id: str | None = None) -> list[dict[str, Any]]:
        with self.read_conn() as conn:
            if dataset_id is None:
                rows = conn.execute("SELECT * FROM quarantine_log ORDER BY id DESC").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM quarantine_log WHERE dataset_id = ? ORDER BY id DESC",
                    (dataset_id,),
                ).fetchall()
            return [dict(r) for r in rows]

    def delete_quarantine_entries(self, entry_ids: list[int]) -> None:
        if not entry_ids:
            return
        placeholders = ",".join("?" for _ in entry_ids)
        with self.write_tx() as conn:
            conn.execute(f"DELETE FROM quarantine_log WHERE id IN ({placeholders})", tuple(entry_ids))

    # --------------------------------------------------------------- Heartbeats

    def upsert_heartbeat(
        self,
        *,
        worker_name: str,
        pid: int,
        started_at_utc: str,
        last_tick_utc: str,
        last_tick_mono: float,
        bootstrapping: bool = False,
        active_jobs: list[str] | None = None,
        revision: int | None = None,
        last_digest_date_brussels: str | None = None,
    ) -> int:
        active_json = json.dumps(active_jobs or [], separators=(",", ":"))
        with self.write_tx() as conn:
            existing = conn.execute(
                "SELECT revision, last_digest_date_brussels FROM supervisor_heartbeat WHERE worker_name = ?",
                (worker_name,),
            ).fetchone()
            eff_rev = int(revision) if revision is not None else (int(existing["revision"]) if existing else 1)
            eff_digest = (
                last_digest_date_brussels
                if last_digest_date_brussels is not None
                else (existing["last_digest_date_brussels"] if existing else None)
            )
            conn.execute(
                "INSERT OR REPLACE INTO supervisor_heartbeat "
                "(worker_name, pid, started_at_utc, last_tick_utc, last_tick_mono, "
                "bootstrapping, active_jobs_json, revision, last_digest_date_brussels) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    worker_name, int(pid), started_at_utc, last_tick_utc, float(last_tick_mono),
                    1 if bootstrapping else 0, active_json, eff_rev, eff_digest,
                ),
            )
            return eff_rev

    def bump_revision(self, worker_name: str = "freshness-supervisor", *, now_utc: datetime | None = None) -> int:
        now_str = iso_z(now_utc)
        now_mono = time.monotonic()
        with self.write_tx() as conn:
            row = conn.execute(
                "SELECT revision FROM supervisor_heartbeat WHERE worker_name = ?",
                (worker_name,),
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO supervisor_heartbeat "
                    "(worker_name, pid, started_at_utc, last_tick_utc, last_tick_mono, bootstrapping, active_jobs_json, revision) "
                    "VALUES (?, ?, ?, ?, ?, 0, '[]', 2)",
                    (worker_name, os.getpid(), now_str, now_str, now_mono),
                )
                return 2
            new_rev = int(row["revision"]) + 1
            conn.execute(
                "UPDATE supervisor_heartbeat SET revision = ? WHERE worker_name = ?",
                (new_rev, worker_name),
            )
            return new_rev

    def get_heartbeat(self, worker_name: str = "freshness-supervisor") -> dict[str, Any] | None:
        with self.read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM supervisor_heartbeat WHERE worker_name = ?",
                (worker_name,),
            ).fetchone()
            if row is None:
                return None
            out = dict(row)
            out["active_jobs"] = json.loads(out["active_jobs_json"])
            return out

    def list_heartbeats(self) -> list[dict[str, Any]]:
        with self.read_conn() as conn:
            rows = conn.execute("SELECT * FROM supervisor_heartbeat ORDER BY worker_name").fetchall()
            out = []
            for row in rows:
                d = dict(row)
                d["active_jobs"] = json.loads(d["active_jobs_json"])
                out.append(d)
            return out

    # ------------------------------------------------------------------- Events

    def record_event(
        self,
        event_type: str,
        *,
        dataset_id: str | None = None,
        status: str | None = None,
        reason: str | None = None,
        duration_ms: int | None = None,
        detail: str | None = None,
        now_utc: datetime | None = None,
    ) -> int:
        """Persist a secret-redacted supervisor or notifier event row."""
        from api.data.telegram_notifier import redact_secrets

        ts_str = iso_z(now_utc)
        safe_reason = redact_secrets(reason)[:256] if reason is not None else None
        safe_detail = redact_secrets(detail)[:512] if detail is not None else None
        dur = int(duration_ms) if duration_ms is not None else None
        with self.write_tx() as conn:
            cur = conn.execute(
                "INSERT INTO supervisor_events "
                "(ts_utc, event_type, dataset_id, status, reason, duration_ms, detail) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (ts_str, str(event_type), dataset_id, status, safe_reason, dur, safe_detail),
            )
            return int(cur.lastrowid)

    def list_events(
        self,
        *,
        limit: int = 100,
        dataset_id: str | None = None,
        event_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """List recent supervisor events newest first with optional filters."""
        bounded_limit = max(1, min(int(limit), 1000))
        clauses: list[str] = []
        params: list[Any] = []
        if dataset_id is not None and dataset_id.strip():
            clauses.append("dataset_id = ?")
            params.append(dataset_id.strip())
        if event_type is not None and event_type.strip():
            clauses.append("event_type = ?")
            params.append(event_type.strip())
        where_sql = f"WHERE {' AND '.join(clauses)} " if clauses else ""
        sql = (
            "SELECT id, ts_utc, event_type, dataset_id, status, reason, duration_ms, detail "
            f"FROM supervisor_events {where_sql}"
            "ORDER BY ts_utc DESC, id DESC LIMIT ?"
        )
        params.append(bounded_limit)
        with self.read_conn() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------- Step R audit

    def add_audit_counts(self, rows: list[dict[str, Any]]) -> None:
        """UPSERT daily counters in one transaction; `hits` adds up, first/last time widen (P11)."""
        if not rows:
            return
        with self.write_tx() as conn:
            conn.executemany(
                """
                INSERT INTO audit_results (
                  dataset_id, subsource_id, day_utc, check_id, verdict, hits, first_utc, last_utc, last_run_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (dataset_id, subsource_id, day_utc, check_id, verdict) DO UPDATE SET
                  hits = hits + excluded.hits,
                  first_utc = MIN(first_utc, excluded.first_utc),
                  last_utc = MAX(last_utc, excluded.last_utc),
                  last_run_id = excluded.last_run_id
                """,
                [
                    (
                        r["dataset_id"], r["subsource_id"], r["day_utc"], r["check_id"], r["verdict"],
                        int(r["hits"]), r["first_utc"], r["last_utc"], r.get("last_run_id"),
                    )
                    for r in rows
                ],
            )

    def list_audit_results(
        self, dataset_id: str | None = None, *, day_utc: str | None = None
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if dataset_id is not None:
            clauses.append("dataset_id = ?")
            params.append(dataset_id)
        if day_utc is not None:
            clauses.append("day_utc = ?")
            params.append(day_utc)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.read_conn() as conn:
            rows = conn.execute(
                f"SELECT * FROM audit_results{where} ORDER BY dataset_id, subsource_id, day_utc, check_id, verdict",
                tuple(params),
            ).fetchall()
            return [dict(r) for r in rows]

    def audit_result_exists(
        self, *, dataset_id: str, subsource_id: str, day_utc: str, check_id: str, verdict: str
    ) -> bool:
        with self.read_conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM audit_results WHERE dataset_id = ? AND subsource_id = ? AND day_utc = ? "
                "AND check_id = ? AND verdict = ?",
                (dataset_id, subsource_id, day_utc, check_id, verdict),
            ).fetchone()
            return row is not None

    def prune_audit_results(self, *, now_utc: datetime | None = None, retention_days: int = 90) -> int:
        cutoff = (utc_now(now_utc) - timedelta(days=max(0, int(retention_days)))).strftime("%Y-%m-%d")
        with self.write_tx() as conn:
            cur = conn.execute("DELETE FROM audit_results WHERE day_utc < ?", (cutoff,))
            return max(0, cur.rowcount or 0)

    def write_subsources(
        self,
        dataset_id: str,
        rows: list[dict[str, Any]],
        *,
        known_ids: Iterable[str] | None = None,
        now_utc: datetime | None = None,
    ) -> None:
        """Update the sub-source rows given; with `known_ids` (a full run) delete only ids outside it.

        A row that was not audited in this run (`audited` false) never clears a stored `audit:` reason: that reason
        goes away only when the sub-source is audited again and passes, not when a run served it from its cache.
        """
        updated = iso_z(now_utc)
        with self.write_tx() as conn:
            existing = {
                r["subsource_id"]: dict(r)
                for r in conn.execute(
                    "SELECT * FROM dataset_subsources WHERE dataset_id = ?", (dataset_id,)
                ).fetchall()
            }
            for row in rows:
                sid = str(row["subsource_id"])
                status = str(row["status"])
                reason = row.get("reason")
                last_bar = row.get("last_bar_utc") or (existing.get(sid) or {}).get("last_bar_utc")
                prev = existing.get(sid)
                if (
                    prev is not None
                    and not row.get("audited")
                    and str(prev.get("reason") or "").startswith(AUDIT_REASON_PREFIX)
                ):
                    reason = prev["reason"]
                    if status == "current":
                        status = prev["status"]
                detail = json.dumps(row.get("detail") or {}, separators=(",", ":"), sort_keys=True)
                conn.execute(
                    """
                    INSERT OR REPLACE INTO dataset_subsources (
                      dataset_id, subsource_id, status, reason, last_bar_utc, detail_json, updated_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (dataset_id, sid, status, reason, last_bar, detail, updated),
                )
            if known_ids is not None:
                keep = set(known_ids) | {str(r["subsource_id"]) for r in rows}
                stale = [sid for sid in existing if sid not in keep]
                for sid in stale:
                    conn.execute(
                        "DELETE FROM dataset_subsources WHERE dataset_id = ? AND subsource_id = ?",
                        (dataset_id, sid),
                    )

    def list_subsources(self, dataset_id: str) -> list[dict[str, Any]]:
        with self.read_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM dataset_subsources WHERE dataset_id = ? ORDER BY subsource_id", (dataset_id,)
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["detail"] = json.loads(d.pop("detail_json") or "{}")
                out.append(d)
            return out

    def prune_events(
        self,
        *,
        now_utc: datetime | None = None,
        max_rows: int = 5000,
        retention_days: int = 14,
    ) -> int:
        """Delete events older than `retention_days` and keep at most newest `max_rows`."""
        now = utc_now(now_utc)
        cutoff_str = iso_z(now - timedelta(days=max(0, int(retention_days))))
        keep_limit = max(0, int(max_rows))
        deleted = 0
        with self.write_tx() as conn:
            cur1 = conn.execute(
                "DELETE FROM supervisor_events WHERE ts_utc < ?",
                (cutoff_str,),
            )
            deleted += max(0, cur1.rowcount or 0)
            if keep_limit == 0:
                cur2 = conn.execute("DELETE FROM supervisor_events")
            else:
                cur2 = conn.execute(
                    "DELETE FROM supervisor_events WHERE id NOT IN ("
                    "SELECT id FROM supervisor_events ORDER BY ts_utc DESC, id DESC LIMIT ?"
                    ")",
                    (keep_limit,),
                )
            deleted += max(0, cur2.rowcount or 0)
        return deleted
