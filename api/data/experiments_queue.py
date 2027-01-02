"""The research queue (Step 1 spec (c), D-39): `<data_root>/state/research/experiments.sqlite3`.

Jobs for `mysite-research-worker`, and the worker's heartbeat. Anyone may add a job; only the worker takes one. A job is
taken with a lease: a worker that dies loses it, and another run takes the job over. After MAX_ATTEMPTS lost leases the job
counts as failed. Only the holder of the lease can finish a job, so a worker that was away too long changes nothing.

A `diagnostic_transform` has its input and its answer in files, `<data_root>/state/research/job_blobs/<job_id>/`; the
database only knows their length and SHA-256. The same question is asked once: while its job waits, runs or is done,
everyone gets that job.

Every operation opens and closes its own connection, and nothing stays open while a job computes.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import sqlite3
import time
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from api.data import cache, trial_ledger

SCHEMA_VERSION = 3
WORKER_ID, WORKER_NAME = "mysite_research_worker", "research-worker"     # its switch, and its heartbeat
DIAGNOSTIC = "diagnostic_transform"
REPLAY = "direction_replay"
BACKTEST = "backtest_run"
VALIDATION = "validation_run"
KINDS = ("lake_probe", "canary_selftest", DIAGNOSTIC, REPLAY, BACKTEST, VALIDATION)
STATUSES = ("pending_input", "queued", "claimed", "done", "failed", "cancelled", "interrupted")
LEASE = timedelta(minutes=10)
MAX_ATTEMPTS = 3
STOPPED = "stopped"                                         # the error code of a job that was asked to stop
BUSY_TRIES = 8
READONLY_TRIES = 50                                         # five seconds, see `kept_open`
MAX_FILE_BYTES = 8 * 1024 ** 2
MAX_STORED_BYTES = 2 * 1024 ** 3
INPUT_GRACE = timedelta(minutes=2)                          # writing an input takes a second; after this its writer is gone
RETRY_AFTER = timedelta(hours=1)
KEEP = timedelta(days=7)
ORPHAN_AFTER = timedelta(hours=1)

_SCHEMA = (
    f"""CREATE TABLE IF NOT EXISTS jobs (
      job_id TEXT PRIMARY KEY,
      kind TEXT NOT NULL,
      params_json TEXT NOT NULL,
      params_sha256 TEXT NOT NULL,
      ingest_cutoff INTEGER,
      status TEXT NOT NULL CHECK (status IN {STATUSES}),
      lease_owner TEXT,
      lease_expires_utc TEXT,
      attempts INTEGER NOT NULL DEFAULT 0,
      created_utc TEXT NOT NULL,
      started_utc TEXT,
      finished_utc TEXT,
      result_json TEXT,
      error_code TEXT,
      cancel_asked_utc TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS jobs_open ON jobs (status, created_utc)",
    """CREATE TABLE IF NOT EXISTS worker_heartbeat (
      worker_name TEXT PRIMARY KEY,
      pid INTEGER NOT NULL,
      started_utc TEXT NOT NULL,
      beat_utc TEXT NOT NULL,
      code_version TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS job_files (
      job_id TEXT NOT NULL,
      role TEXT NOT NULL CHECK (role IN ('in', 'out')),
      rel_path TEXT NOT NULL,
      bytes INTEGER NOT NULL,
      sha256 TEXT NOT NULL,
      PRIMARY KEY (job_id, role)
    )""",
    f"""CREATE UNIQUE INDEX IF NOT EXISTS jobs_same_question ON jobs (params_sha256)
      WHERE kind = '{DIAGNOSTIC}' AND status IN ('pending_input', 'queued', 'claimed', 'done')""",
    *trial_ledger.SCHEMA,
)


class StorageFull(RuntimeError):
    """The job files take all the room they may have."""


class FileDamaged(RuntimeError):
    """A job file is absent or is not what was stored."""


@dataclass(frozen=True)
class Job:
    job_id: str
    kind: str
    params: dict[str, Any]
    ingest_cutoff: int | None
    status: str
    attempts: int
    lease_owner: str | None
    result: Any
    error_code: str | None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(t: datetime) -> str:
    """Fixed width, so that text order is time order."""
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def stamp() -> str:
    return _stamp(_now())


def db_path() -> Path:
    return cache.data_root() / "state" / "research" / "experiments.sqlite3"


def _patiently(con: sqlite3.Connection, sql: str) -> None:
    for attempt in range(BUSY_TRIES):
        try:
            con.execute(sql)
            return
        except sqlite3.OperationalError as e:
            if attempt == BUSY_TRIES - 1 or not any(w in str(e).lower() for w in ("locked", "busy")):
                raise
            time.sleep(0.01 * (attempt + 1) + random.uniform(0.0, 0.02))


def _opened(synchronous: str, writable: bool) -> sqlite3.Connection:
    """A connection to the queue of today's version. `writable`: tried, see `kept_open`."""
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=15.0, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA busy_timeout=15000")
        if con.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
            _patiently(con, "PRAGMA journal_mode=WAL")
            _patiently(con, "BEGIN IMMEDIATE")
            version = con.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(f"queue_schema:{version}")
            if version in (1, 2):                           # other statuses: SQLite cannot change a CHECK in place
                con.execute("ALTER TABLE jobs RENAME TO jobs_before")
                con.execute("DROP INDEX jobs_open")
                con.execute("DROP INDEX IF EXISTS jobs_same_question")
            for statement in _SCHEMA if version != SCHEMA_VERSION else ():       # the other program may have been first
                con.execute(statement)
            if version in (1, 2):
                same = ", ".join(r["name"] for r in con.execute("PRAGMA table_info(jobs_before)"))
                con.execute(f"INSERT INTO jobs ({same}) SELECT {same} FROM jobs_before")
                con.execute("DROP TABLE jobs_before")
            con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            con.execute("COMMIT")
        if writable:
            _patiently(con, "BEGIN IMMEDIATE")              # makes the files, or shows that those of the other are writable
            con.execute("ROLLBACK")
        con.execute(f"PRAGMA synchronous={synchronous}")
        return con
    except BaseException:
        con.close()                                         # an open transaction is rolled back
        raise


@contextmanager
def _connection(synchronous: str = "NORMAL", *, writable: bool = False) -> Iterator[sqlite3.Connection]:
    for attempt in range(READONLY_TRIES):
        try:
            con = _opened(synchronous, writable)
            break
        except sqlite3.OperationalError as e:               # never keep a connection that came in at that moment: open another
            if attempt == READONLY_TRIES - 1 or "readonly" not in str(e):
                raise
            time.sleep(0.1)
    try:
        yield con
    finally:
        con.close()


@contextmanager
def kept_open() -> Iterator[None]:
    """For as long as the worker lives. SQLite throws its `-wal` and `-shm` files away when the last connection closes, and the next one
    makes them anew. On the server the API and the worker are two users, and for a moment such a new file is not yet writable for the other:
    on 01-01-27 the worker came in just then and stopped with "attempt to write a readonly database". With one connection that stays, they stay."""
    with _connection(writable=True):
        yield


@contextmanager
def _write(synchronous: str = "NORMAL") -> Iterator[sqlite3.Connection]:
    with _connection(synchronous, writable=True) as con:
        _patiently(con, "BEGIN IMMEDIATE")
        yield con
        con.execute("COMMIT")


def _job(row: sqlite3.Row) -> Job:
    return Job(job_id=row["job_id"], kind=row["kind"], params=json.loads(row["params_json"]),
               ingest_cutoff=row["ingest_cutoff"], status=row["status"], attempts=row["attempts"],
               lease_owner=row["lease_owner"], error_code=row["error_code"],
               result=None if row["result_json"] is None else json.loads(row["result_json"]))


# --- anyone -----------------------------------------------------------------------------------------------------------

def add(con: sqlite3.Connection, kind: str, params: Mapping[str, Any], ingest_cutoff: int | None = None) -> str:
    """A new job inside a transaction that is open already, for who must look first and then ask."""
    text, job_id = json.dumps(dict(params), sort_keys=True, separators=(",", ":"), allow_nan=False), str(uuid.uuid4())
    con.execute("INSERT INTO jobs (job_id, kind, params_json, params_sha256, ingest_cutoff, status, created_utc) VALUES (?, ?, ?, ?, ?, 'queued', ?)",
                (job_id, kind, text, hashlib.sha256(f"{kind}\n{text}".encode()).hexdigest(), ingest_cutoff, stamp()))
    return job_id


def enqueue(kind: str, params: Mapping[str, Any] | None = None, *, ingest_cutoff: int | None = None,
            unless_open: tuple[str, str] | None = None) -> str | None:
    """A new job. With `unless_open=(name, value)` there is none, and the answer is None, while a job of this kind with
    that parameter waits or runs."""
    if kind not in KINDS or kind == DIAGNOSTIC:
        raise ValueError(f"unknown job kind {kind!r}, or one that needs an input: use submit()")
    with _write() as con:
        if unless_open and con.execute("SELECT 1 FROM jobs WHERE kind = ? AND status IN ('queued', 'claimed') AND json_extract(params_json, ?) = ?",
                                       (kind, f"$.{unless_open[0]}", unless_open[1])).fetchone():
            return None
        return add(con, kind, params or {}, ingest_cutoff)


def blobs_root() -> Path:
    return db_path().parent / "job_blobs"


def _blob_folder(job_id: str) -> Path:
    if str(uuid.UUID(job_id)) != job_id:
        raise ValueError("not a job id")
    return blobs_root() / job_id


def _drop_folder(job_id: str) -> None:
    shutil.rmtree(_blob_folder(job_id), ignore_errors=True)


def _write_file(job_id: str, role: str, data: bytes) -> tuple[str, str, str, int, str]:
    """Writes one file whole, reads it back, and gives its row for `job_files`."""
    path = _blob_folder(job_id) / f"{role}.arrow"
    digest = hashlib.sha256(data).hexdigest()
    cache._atomic_write_bytes(data, path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise FileDamaged(f"{role} of {job_id}")
    return job_id, role, path.relative_to(blobs_root()).as_posix(), len(data), digest


_ADD_FILE = "INSERT OR REPLACE INTO job_files (job_id, role, rel_path, bytes, sha256) VALUES (?, ?, ?, ?, ?)"


def submit(params: Mapping[str, Any], question_sha256: str, data: bytes, *, ingest_cutoff: int | None = None) -> Job:
    """The job of this question: the one that is there already, else a new one with `data` as its input.

    A question that failed is asked again after an hour. The row is `pending_input` until its file is on disk and checked, so
    a worker never sees half a job; a row whose writer died is replaced.
    """
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("the input is larger than a job file may be")
    text = json.dumps(dict(params), sort_keys=True, separators=(",", ":"), allow_nan=False)
    now, job_id = _now(), str(uuid.uuid4())
    with _write() as con:
        dead = _drop_dead_inputs(con, now)
        known = con.execute("SELECT * FROM jobs WHERE kind = ? AND params_sha256 = ? AND (status IN ('pending_input', 'queued', "
                            "'claimed', 'done') OR (status = 'failed' AND finished_utc > ?)) ORDER BY created_utc DESC LIMIT 1",
                            (DIAGNOSTIC, question_sha256, _stamp(now - RETRY_AFTER))).fetchone()
        full = known is None and con.execute("SELECT coalesce(sum(bytes), 0) FROM job_files").fetchone()[0] + len(data) > MAX_STORED_BYTES
        if known is None and not full:
            con.execute("INSERT INTO jobs (job_id, kind, params_json, params_sha256, ingest_cutoff, status, created_utc) "
                        "VALUES (?, ?, ?, ?, ?, 'pending_input', ?)",
                        (job_id, DIAGNOSTIC, text, question_sha256, ingest_cutoff, _stamp(now)))
    for gone in dead:
        _drop_folder(gone)
    if known is not None:
        return _job(known)
    if full:
        raise StorageFull
    try:
        folder = _blob_folder(job_id)
        folder.mkdir(parents=True)
        if os.name == "posix":
            folder.chmod(0o2770)                            # the worker is another user there, in the same group
        row = _write_file(job_id, "in", data)
        with _write() as con:
            if con.execute("UPDATE jobs SET status = 'queued' WHERE job_id = ? AND status = 'pending_input'", (job_id,)).rowcount != 1:
                raise RuntimeError("the job was given up while its input was written")
            con.execute(_ADD_FILE, row)
    except BaseException:
        with _write() as con:
            con.execute("DELETE FROM jobs WHERE job_id = ? AND status = 'pending_input'", (job_id,))
        _drop_folder(job_id)
        raise
    job = get(job_id)
    assert job is not None
    return job


def _drop_dead_inputs(con: sqlite3.Connection, now: datetime) -> list[str]:
    return [r["job_id"] for r in con.execute("DELETE FROM jobs WHERE status = 'pending_input' AND created_utc <= ? RETURNING job_id",
                                             (_stamp(now - INPUT_GRACE),)).fetchall()]


def read_file(job_id: str, role: str) -> bytes:
    with _connection() as con:
        row = con.execute("SELECT * FROM job_files WHERE job_id = ? AND role = ?", (job_id, role)).fetchone()
    try:
        data = b"" if row is None else (_blob_folder(job_id) / f"{role}.arrow").read_bytes()
    except OSError as e:
        raise FileDamaged(f"{role} of {job_id}") from e
    if row is None or hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise FileDamaged(f"{role} of {job_id}")
    return data


def get(job_id: str) -> Job | None:
    if not db_path().exists():
        return None
    with _connection() as con:
        row = con.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
    return None if row is None else _job(row)


def newest(kind: str, name: str, value: str) -> Job | None:
    """The job of this kind with this parameter that was asked last."""
    if not db_path().exists():
        return None
    with _connection() as con:
        row = con.execute("SELECT * FROM jobs WHERE kind = ? AND json_extract(params_json, ?) = ? ORDER BY created_utc DESC, job_id LIMIT 1",
                          (kind, f"$.{name}", value)).fetchone()
    return None if row is None else _job(row)


def cancel(job_id: str) -> bool:
    """A job that nobody has taken yet ends at once. One that runs is asked to stop, and does so between two parts of its work."""
    now = _stamp(_now())
    with _write() as con:
        return con.execute("UPDATE jobs SET status = 'cancelled', finished_utc = ? WHERE job_id = ? AND status = 'queued'", (now, job_id)).rowcount == 1 \
            or con.execute("UPDATE jobs SET cancel_asked_utc = coalesce(cancel_asked_utc, ?) WHERE job_id = ? AND status = 'claimed'", (now, job_id)).rowcount == 1


def of_campaign(con: sqlite3.Connection, campaign_id: str) -> list[Job]:
    """The jobs of a campaign that are still here (a week), oldest first. Without their answer: what they found stands in the ledger."""
    return [_job(r) for r in con.execute(
        "SELECT job_id, kind, params_json, ingest_cutoff, status, attempts, lease_owner, NULL AS result_json, error_code FROM jobs "
        "WHERE kind IN (?, ?) AND json_extract(params_json, '$.campaign_id') = ? ORDER BY created_utc, rowid", (BACKTEST, VALIDATION, campaign_id))]


def asked_to_stop(job_id: str) -> bool:
    with _connection() as con:
        return con.execute("SELECT 1 FROM jobs WHERE job_id = ? AND cancel_asked_utc IS NOT NULL", (job_id,)).fetchone() is not None


def counts() -> dict[str, int]:
    with _connection() as con:
        found = dict(con.execute("SELECT status, count(*) FROM jobs GROUP BY status").fetchall())
    return {s: found.get(s, 0) for s in STATUSES}


def last_beat(worker_name: str) -> dict[str, Any] | None:
    if not db_path().exists():                              # asking makes no queue
        return None
    with _connection() as con:
        row = con.execute("SELECT * FROM worker_heartbeat WHERE worker_name = ?", (worker_name,)).fetchone()
    return None if row is None else dict(row)


# --- the worker -------------------------------------------------------------------------------------------------------

def claim(owner: str) -> Job | None:
    """The oldest job that waits or whose lease ran out. One that had begun to look is never done again: that look is lost, and counts."""
    now = _now()
    with _write("FULL") as con:
        for row in con.execute("SELECT j.job_id, l.look_id, t.status FROM jobs j JOIN looks l USING (job_id) LEFT JOIN trials t USING (look_id) "
                               "WHERE j.status = 'claimed' AND j.lease_expires_utc <= ?", (_stamp(now),)).fetchall():
            if row["status"] is None:
                _lost(con, row["look_id"], "interrupted", "lease_lost")
            con.execute("UPDATE jobs SET status = 'interrupted', error_code = 'lease_lost', finished_utc = ?, lease_owner = NULL, lease_expires_utc = NULL "
                        "WHERE job_id = ?", (_stamp(now), row["job_id"]))
        con.execute("UPDATE jobs SET status = 'failed', error_code = 'lease_lost', finished_utc = ?, lease_owner = NULL, "
                    "lease_expires_utc = NULL WHERE status = 'claimed' AND lease_expires_utc <= ? AND attempts >= ?",
                    (_stamp(now), _stamp(now), MAX_ATTEMPTS))
        row = con.execute(
            "UPDATE jobs SET status = 'claimed', lease_owner = ?, lease_expires_utc = ?, attempts = attempts + 1, "
            "started_utc = ? WHERE job_id = (SELECT job_id FROM jobs WHERE status = 'queued' "
            "OR (status = 'claimed' AND lease_expires_utc <= ?) ORDER BY created_utc, rowid LIMIT 1) RETURNING *",
            (owner, _stamp(now + LEASE), _stamp(now), _stamp(now))).fetchone()
    return None if row is None else _job(row)


def renew(job_id: str, owner: str) -> bool:
    """False when the lease is gone: the job then belongs to someone else, or has failed."""
    now = _now()
    with _write() as con:
        return con.execute("UPDATE jobs SET lease_expires_utc = ? WHERE job_id = ? AND lease_owner = ? AND status = 'claimed' "
                           "AND lease_expires_utc > ?", (_stamp(now + LEASE), job_id, owner, _stamp(now))).rowcount == 1


def finish(job_id: str, owner: str, *, result: Any = None, data: bytes | None = None, error_code: str | None = None) -> bool:
    """Done, or failed with `error_code`. False, and nothing changes, when the lease is no longer this owner's.

    `data` is the answer as a file. It is written while the queue is held, so a worker that lost its lease can never
    write over the answer of the next one. A job that looked at real prices has its trial in the ledger before its answer can be read: one that
    failed or was stopped gets it here, in the same transaction.
    """
    if data is not None and len(data) > MAX_FILE_BYTES:
        data, error_code = None, "answer_too_large"
    text = None if error_code else json.dumps(result, sort_keys=True, allow_nan=False)
    now = _stamp(_now())
    with _write("FULL") as con:
        if not _holds(con, job_id, owner, now):
            return False
        look = trial_ledger.look_of(con, job_id)
        if look is not None and look[1] is None:
            if error_code is None:
                raise RuntimeError("a result without its trial")
            _lost(con, look[0], "cancelled" if error_code == STOPPED else "failed", error_code)
        if data is not None and error_code is None:
            con.execute(_ADD_FILE, _write_file(job_id, "out", data))
        return con.execute(
            "UPDATE jobs SET status = ?, result_json = ?, error_code = ?, finished_utc = ?, lease_owner = NULL, "
            "lease_expires_utc = NULL WHERE job_id = ? AND lease_owner = ? AND status = 'claimed' AND lease_expires_utc > ?",
            ("cancelled" if error_code == STOPPED else "failed" if error_code else "done", text, error_code, now, job_id, owner, now)).rowcount == 1


def _lost(con: sqlite3.Connection, look_id: str, status: str, error_code: str) -> None:
    """A look that gave nothing. Into a broken ledger nothing is written: a look without a trial counts as lost there too."""
    try:
        trial_ledger.verify(con)
    except trial_ledger.LedgerBroken:
        return
    trial_ledger.record(con, now=_stamp(_now()), look_id=look_id, status=status, error_code=error_code)


def _holds(con: sqlite3.Connection, job_id: str, owner: str, now: str) -> bool:
    return con.execute("SELECT 1 FROM jobs WHERE job_id = ? AND lease_owner = ? AND status = 'claimed' AND lease_expires_utc > ?",
                       (job_id, owner, now)).fetchone() is not None


# --- the ledger -------------------------------------------------------------------------------------------------------

@contextmanager
def ledger() -> Iterator[sqlite3.Connection]:
    """One transaction in the ledger, for the functions of `trial_ledger`. Its chains are walked first: nothing is added to a broken one. It is on
    the disk itself when this ends, also when the power fails in the next second."""
    with _write("FULL") as con:
        trial_ledger.verify(con)
        yield con


@contextmanager
def read_ledger() -> Iterator[sqlite3.Connection]:
    with _connection() as con:
        con.execute("BEGIN")                                # one moment for all that is read
        yield con


def ledger_line() -> str | None:
    """For the daily message: the sign of the ledger leaves this machine every day, so nobody can write another history afterwards unseen."""
    if not db_path().exists():
        return None
    with read_ledger() as con:
        try:
            rows = trial_ledger.verify(con)
        except trial_ledger.LedgerBroken:
            return "⚠️ Ledger of the tests: it was changed or damaged. No test is taken until this is looked at."
        return f"Ledger of the tests: {rows['campaigns']} campaigns, {rows['looks']} looks, sign {trial_ledger.head(con)[:16]}" if rows["campaigns"] else None


@contextmanager
def looking(job: Job, campaign_id: str, spec_sha256: str) -> Iterator[str]:
    """The only way to look at real prices: the look is written and on the disk, and only then there is a token, for as long as this lasts."""
    now = _stamp(_now())
    with ledger() as con:
        if job.lease_owner is None or not _holds(con, job.job_id, job.lease_owner, now):
            raise trial_ledger.Refused("lease-lost")
        look_id = trial_ledger.begin(con, now=now, campaign_id=campaign_id, job_id=job.job_id, spec_sha256=spec_sha256)
    token = trial_ledger.admit(look_id, job.job_id, spec_sha256)
    try:
        yield token
    finally:
        trial_ledger.dismiss(token)


def completed(job: Job, token: str, *, run_digest: str, code_commit: str | None, numbers: Mapping[str, Any], series: Mapping[str, trial_ledger.Days]) -> str:
    """The trial of a look that gave a result. Before this, nobody can read that result."""
    now, look = _stamp(_now()), trial_ledger.look_behind(token)
    if look is None or look.job_id != job.job_id:
        raise trial_ledger.Refused("not-the-look-of-this-job")
    with ledger() as con:
        if job.lease_owner is None or not _holds(con, job.job_id, job.lease_owner, now):
            raise trial_ledger.Refused("lease-lost")
        return trial_ledger.record(con, now=now, look_id=look.look_id, status="completed", run_digest=run_digest, code_commit=code_commit, numbers=numbers, series=series)


def beat(worker_name: str, *, pid: int, started: datetime, code_version: str | None) -> None:
    with _write() as con:
        con.execute("INSERT INTO worker_heartbeat VALUES (?, ?, ?, ?, ?) ON CONFLICT (worker_name) DO UPDATE SET "
                    "pid = excluded.pid, started_utc = excluded.started_utc, beat_utc = excluded.beat_utc, "
                    "code_version = excluded.code_version",
                    (worker_name, pid, _stamp(started), _stamp(_now()), code_version))


def tidy() -> int:
    """Removes what is older than a week, and folders that belong to no job. Returns the number of folders removed."""
    now = _now()
    with _write() as con:
        _drop_dead_inputs(con, now)
        con.execute("DELETE FROM jobs WHERE status IN ('done', 'failed', 'cancelled', 'interrupted') AND finished_utc <= ?", (_stamp(now - KEEP),))
        con.execute("DELETE FROM job_files WHERE job_id NOT IN (SELECT job_id FROM jobs WHERE status IN ('queued', 'claimed', 'done'))")
        alive = {r["job_id"] for r in con.execute("SELECT job_id FROM jobs WHERE status IN ('pending_input', 'queued', 'claimed', 'done')")}
    removed = 0
    for folder in blobs_root().iterdir() if blobs_root().is_dir() else ():
        try:
            old = folder.stat().st_mtime <= (now - ORPHAN_AFTER).timestamp()
        except OSError:
            continue
        if folder.name not in alive and old:
            shutil.rmtree(folder, ignore_errors=True)
            removed += not folder.exists()
    return removed
