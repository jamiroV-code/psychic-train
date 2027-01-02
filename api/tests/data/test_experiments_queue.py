"""The research queue: a job is done exactly once, also when a worker dies (gate G7)."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import stat
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from api.data import cache, experiments_queue as q


@pytest.fixture
def clock(isolated_cache, monkeypatch):
    """An empty queue and a clock the test moves."""
    now = {"t": datetime(2026, 12, 27, 12, tzinfo=timezone.utc)}
    monkeypatch.setattr(q, "_now", lambda: now["t"])

    def later(**kw):
        now["t"] += timedelta(**kw)

    return later


def test_jobs_are_taken_oldest_first_and_keep_what_was_asked(clock):
    first = q.enqueue("lake_probe", {"b": 2, "a": [1]}, ingest_cutoff=7)
    clock(seconds=1)
    second = q.enqueue("canary_selftest")
    job = q.claim("w1")
    assert (job.job_id, job.kind, job.params, job.ingest_cutoff, job.attempts) == (first, "lake_probe", {"a": [1], "b": 2}, 7, 1)
    assert q.claim("w2").job_id == second and q.claim("w3") is None
    assert q.finish(first, "w1", result={"rows": 3})
    assert (q.get(first).status, q.get(first).result, q.get(first).lease_owner) == ("done", {"rows": 3}, None)
    assert q.finish(second, "w2", error_code="lake_missing") and q.get(second).error_code == "lake_missing"
    assert q.counts() == {"pending_input": 0, "queued": 0, "claimed": 0, "done": 1, "failed": 1, "cancelled": 0, "interrupted": 0}


def test_the_connection_that_stays_can_write(clock, monkeypatch):
    """One that came in while the other user made the files anew reads only, for as long as it lives: it may not be the one that stays."""
    real, opened = q._patiently, []

    def first_reads_only(con, sql):
        if sql == "BEGIN IMMEDIATE" and con not in opened:
            opened.append(con)
            if len(opened) < 3:
                raise sqlite3.OperationalError("attempt to write a readonly database")
        real(con, sql)

    q.enqueue("canary_selftest")
    monkeypatch.setattr(q, "_patiently", first_reads_only)
    with q.kept_open():
        assert len(opened) == 3
        for con in opened[:2]:
            with pytest.raises(sqlite3.ProgrammingError, match="closed"):
                con.execute("SELECT 1")
        assert not opened[2].in_transaction
    monkeypatch.setattr(q, "_patiently", lambda *_: (_ for _ in ()).throw(sqlite3.OperationalError("disk I/O error")))
    with pytest.raises(sqlite3.OperationalError, match="disk"), q.kept_open():
        pass


def test_a_write_that_came_in_at_that_moment_opens_another_connection(clock, monkeypatch):
    q.enqueue("canary_selftest")                                                             # the file has today's version
    real, failed = q._patiently, []

    def once(con, sql):
        if sql == "BEGIN IMMEDIATE" and not failed:
            failed.append(con)
            raise sqlite3.OperationalError("attempt to write a readonly database")
        real(con, sql)

    monkeypatch.setattr(q, "_patiently", once)
    assert q.enqueue("lake_probe") and len(failed) == 1


@pytest.mark.parametrize("kind, params", [("something_else", {}), ("lake_probe", {"x": float("nan")}), (q.DIAGNOSTIC, {})])
def test_a_job_that_cannot_be_stored_is_refused(clock, kind, params):
    with pytest.raises(ValueError):
        q.enqueue(kind, params)
    assert sum(q.counts().values()) == 0


def test_a_dead_workers_job_goes_to_the_next_one_and_the_first_can_change_nothing(clock):
    job_id = q.enqueue("lake_probe")
    q.claim("dead")
    clock(minutes=9, seconds=59)
    assert q.claim("next") is None                      # the lease still holds
    clock(seconds=1)
    assert not q.renew(job_id, "dead") and not q.finish(job_id, "dead", result="late")
    taken = q.claim("next")
    assert (taken.job_id, taken.attempts) == (job_id, 2)
    assert not q.renew(job_id, "dead") and not q.finish(job_id, "dead", error_code="late")
    assert q.get(job_id).status == "claimed" and q.finish(job_id, "next", result="good") and q.get(job_id).result == "good"


def test_a_long_job_keeps_its_lease_while_it_is_renewed(clock):
    job_id = q.enqueue("lake_probe")
    q.claim("w")
    for _ in range(20):
        clock(minutes=9)
        assert q.renew(job_id, "w") and q.claim("other") is None
    assert q.finish(job_id, "w", result=1)


def test_after_three_lost_leases_the_job_has_failed(clock):
    job_id = q.enqueue("lake_probe")
    for n in (1, 2, 3):
        assert q.claim(f"w{n}").attempts == n
        clock(minutes=10)
    assert q.claim("w4") is None
    assert (q.get(job_id).status, q.get(job_id).error_code) == ("failed", "lease_lost")


def test_a_waiting_job_ends_at_once_and_a_running_one_is_asked_to_stop(clock):
    a, b = q.enqueue("lake_probe"), q.enqueue("lake_probe")
    taken = q.claim("w").job_id
    waiting = b if taken == a else a
    assert q.cancel(waiting) and q.cancel(taken) and not q.cancel("nothing")
    assert [(q.get(j).status, q.asked_to_stop(j)) for j in (waiting, taken)] == [("cancelled", False), ("claimed", True)]
    assert q.claim("w2") is None


def test_the_heartbeat_keeps_one_row_per_worker(clock):
    start = datetime(2026, 12, 27, 11, tzinfo=timezone.utc)
    q.beat("research-worker", pid=1, started=start, code_version="abc")
    clock(seconds=15)
    q.beat("research-worker", pid=1, started=start, code_version="abc")
    got = q.last_beat("research-worker")
    assert got["beat_utc"] == "2026-12-27T12:00:15.000000Z" and got["started_utc"] == "2026-12-27T11:00:00.000000Z"
    assert q.last_beat("nobody") is None


def test_many_hands_at_once_take_every_job_exactly_once(isolated_cache):
    ids = [q.enqueue("lake_probe") for _ in range(24)]

    def hand(n):
        mine = []
        while (job := q.claim(f"w{n}")) is not None:
            assert q.finish(job.job_id, f"w{n}", result=n)
            mine.append(job.job_id)
        return mine

    with ThreadPoolExecutor(6) as pool:
        done = [j for part in pool.map(hand, range(6)) for j in part]
    assert sorted(done) == sorted(ids) and q.counts()["done"] == 24


def test_a_newer_schema_is_refused_and_left_alone(isolated_cache):
    q.enqueue("lake_probe")
    db = sqlite3.connect(q.db_path())
    db.execute("PRAGMA user_version = 99")
    db.close()
    with pytest.raises(RuntimeError, match="queue_schema:99"):
        q.claim("w")
    db = sqlite3.connect(q.db_path())
    assert db.execute("PRAGMA user_version").fetchone() == (99,)
    db.close()


# --- jobs with files (S2-G11) -------------------------------------------------------------------------------------------

def folders() -> list[str]:
    return sorted(p.name for p in q.blobs_root().iterdir()) if q.blobs_root().is_dir() else []


def rows(sql: str) -> list[tuple]:
    db = sqlite3.connect(q.db_path())
    try:
        return db.execute(sql).fetchall()
    finally:
        db.close()


def test_the_same_question_is_one_job_with_one_file_until_it_is_forgotten(clock):
    a = q.submit({"op": "x"}, "A", b"numbers", ingest_cutoff=4)
    path = q.blobs_root() / a.job_id / "in.arrow"
    assert (a.status, a.kind, a.params, a.ingest_cutoff) == ("queued", q.DIAGNOSTIC, {"op": "x"}, 4) and path.read_bytes() == b"numbers"
    before = path.stat().st_mtime_ns
    assert q.submit({"op": "x"}, "A", b"numbers").job_id == a.job_id                        # it waits
    assert q.claim("w").job_id == a.job_id and q.submit({"op": "x"}, "A", b"numbers").status == "claimed"
    assert q.finish(a.job_id, "w", data=b"answer") and q.submit({"op": "x"}, "A", b"numbers").status == "done"
    assert (folders(), path.stat().st_mtime_ns) == ([a.job_id], before) and q.read_file(a.job_id, "out") == b"answer"
    assert rows("SELECT role, rel_path, bytes, sha256 FROM job_files ORDER BY role") == [
        (r, f"{a.job_id}/{r}.arrow", len(d), hashlib.sha256(d).hexdigest()) for r, d in (("in", b"numbers"), ("out", b"answer"))]
    assert q.submit({"op": "x"}, "B", b"numbers").job_id != a.job_id
    clock(days=7, seconds=1)
    q.tidy()
    assert q.get(a.job_id) is None


def test_many_asking_at_once_get_one_job(isolated_cache):
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda _: q.submit({}, "A", b"numbers").job_id, range(16)))
    assert len(set(got)) == 1 and folders() == [got[0]] and q.get(got[0]).status == "queued"


def test_a_failed_question_is_asked_again_after_an_hour(clock):
    first = q.submit({}, "A", b"1").job_id
    q.claim("w")
    q.finish(first, "w", error_code="flat-series")
    clock(minutes=59)
    assert q.submit({}, "A", b"1").job_id == first
    clock(minutes=2)
    again = q.submit({}, "A", b"1")
    assert again.job_id != first and again.status == "queued"


@pytest.mark.parametrize("breaks", ["the write", "the check", "the second step"])
def test_a_failed_write_leaves_no_job_and_no_file(clock, monkeypatch, breaks):
    def fails(*_, **__):
        raise OSError("disk full")

    with monkeypatch.context() as m:
        if breaks == "the write":
            m.setattr(cache, "_atomic_write_bytes", fails)
        elif breaks == "the check":
            m.setattr(cache, "_atomic_write_bytes", lambda data, path: path.write_bytes(b"something else"))
        else:
            m.setattr(q, "_ADD_FILE", "INSERT INTO no_such_table VALUES (?, ?, ?, ?, ?)")
        with pytest.raises((OSError, q.FileDamaged, sqlite3.OperationalError)):
            q.submit({}, "A", b"1")
    assert folders() == [] and sum(q.counts().values()) == 0 and rows("SELECT * FROM job_files") == []
    assert q.submit({}, "A", b"1").status == "queued"


def test_a_writer_that_died_halfway_blocks_nobody(clock, monkeypatch):
    class Killed(BaseException):
        pass

    with monkeypatch.context() as m:                         # killed: nothing of the clean-up runs either
        m.setattr(q, "_write_file", lambda *_: (_ for _ in ()).throw(Killed))
        m.setattr(q, "_drop_folder", lambda _: None)
        write, calls = q._write, []

        def once():
            calls.append(1)
            if len(calls) > 1:
                raise Killed
            return write()
        m.setattr(q, "_write", once)
        with pytest.raises(Killed):
            q.submit({}, "A", b"1")
    dead = folders()[0]
    assert q.claim("w") is None and q.submit({}, "A", b"1").job_id == dead                  # perhaps it still writes
    clock(minutes=3)
    new = q.submit({}, "A", b"1")
    assert new.job_id != dead and new.status == "queued" and folders() == [new.job_id]


def test_only_the_holder_of_the_lease_writes_an_answer(clock):
    job_id = q.submit({}, "A", b"1").job_id
    q.claim("slow")
    clock(minutes=11)
    q.claim("next")
    assert not q.finish(job_id, "slow", data=b"late")
    assert not (q.blobs_root() / job_id / "out.arrow").exists()
    assert q.finish(job_id, "next", data=b"good") and not q.finish(job_id, "slow", data=b"late") and q.read_file(job_id, "out") == b"good"


def test_sizes_are_limited(clock, monkeypatch):
    monkeypatch.setattr(q, "MAX_FILE_BYTES", 10)
    monkeypatch.setattr(q, "MAX_STORED_BYTES", 25)
    with pytest.raises(ValueError):
        q.submit({}, "A", b"x" * 11)
    a = q.submit({}, "A", b"x" * 10).job_id
    q.claim("w")
    assert q.finish(a, "w", data=b"y" * 11) and (q.get(a).status, q.get(a).error_code) == ("failed", "answer_too_large")
    q.submit({}, "B", b"x" * 10)
    with pytest.raises(q.StorageFull):
        q.submit({}, "C", b"x" * 10)
    assert len(folders()) == 2 and q.submit({}, "B", b"x" * 10).status == "queued"          # what is there stays available


def test_a_changed_or_missing_file_is_not_an_answer(clock):
    job_id = q.submit({}, "A", b"1").job_id
    with pytest.raises(q.FileDamaged):
        q.read_file(job_id, "out")
    (q.blobs_root() / job_id / "in.arrow").write_bytes(b"2")
    with pytest.raises(q.FileDamaged):
        q.read_file(job_id, "in")


def test_tidying_removes_what_is_old_or_belongs_to_nobody(clock):
    kept = q.submit({}, "A", b"1").job_id
    failed = q.submit({}, "B", b"1").job_id
    assert q.claim("w").job_id in (kept, failed)
    q.finish(failed, "w", error_code="x") or (q.claim("w"), q.finish(failed, "w", error_code="x"))
    nobody = str(uuid.uuid4())
    (q.blobs_root() / nobody).mkdir()
    at = q._now().timestamp()
    for name in (kept, failed, nobody):
        os.utime(q.blobs_root() / name, (at, at))
    assert q.tidy() == 0 and len(folders()) == 3                                           # not yet an hour old
    clock(minutes=61)
    assert q.tidy() == 2 and folders() == [kept]
    assert q.get(failed) is not None and rows("SELECT job_id FROM job_files") == [(kept,)]


@pytest.mark.skipif(os.name != "posix", reason="another user in the same group exists on the Linux server only")
def test_the_worker_may_write_in_the_folder(clock):
    job_id = q.submit({}, "A", b"1").job_id
    assert stat.S_IMODE((q.blobs_root() / job_id).stat().st_mode) == 0o2770


def test_a_queue_of_the_first_kind_is_taken_over_with_its_jobs(clock):
    done = q.enqueue("lake_probe", {"a": 1})
    q.claim("w")
    q.finish(done, "w", result=5)
    waiting = q.enqueue("canary_selftest")
    db = sqlite3.connect(q.db_path())
    old = db.execute("SELECT sql FROM sqlite_master WHERE name = 'jobs'").fetchone()[0].replace("'pending_input', ", "")
    db.executescript(f"DROP INDEX jobs_open; DROP INDEX jobs_same_question; ALTER TABLE jobs RENAME TO x; {old}; "
                     "INSERT INTO jobs SELECT * FROM x; DROP TABLE x; DROP TABLE job_files; "
                     "CREATE INDEX jobs_open ON jobs (status, created_utc); PRAGMA user_version = 1;")
    db.close()
    assert (q.get(done).result, q.get(waiting).status) == (5, "queued")
    assert rows("PRAGMA user_version") == [(q.SCHEMA_VERSION,)] and rows("SELECT name FROM sqlite_master WHERE name = 'jobs_before'") == []
    clock(seconds=1)
    assert q.submit({}, "A", b"1").status == "queued" and q.claim("w").job_id == waiting


def test_the_way_back_an_empty_queue_starts_after_the_rename(clock):
    q.submit({}, "A", b"1")
    for suffix in ("", "-wal", "-shm"):
        path = q.db_path().with_name(q.db_path().name + suffix)
        if path.exists():
            path.rename(path.with_name("before-" + path.name))
    assert sum(q.counts().values()) == 0 and q.enqueue("lake_probe")


def test_asking_makes_no_queue(isolated_cache):
    assert q.last_beat("research-worker") is None and q.get(str(uuid.uuid4())) is None and not q.db_path().exists()
