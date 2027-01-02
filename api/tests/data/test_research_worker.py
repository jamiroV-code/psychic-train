"""The research worker: what it does, that it stays by itself, and a short run with real processes (gate G7)."""
from __future__ import annotations

import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import pandas as pd
import pytest

from api.data import catalog_store as cs, dataset_registry, experiments_queue as q
from api.scripts import lake_soak, research_worker as rw
from api.tests.tooling_guards._common import API_DIR, REPO_ROOT


@pytest.fixture
def heart(isolated_cache):
    return rw.Heart("w1")


@pytest.fixture
def switched(monkeypatch):
    state = {"on": True}
    monkeypatch.setattr(rw, "switched_on", lambda: state["on"])
    return state


def _some_rows():
    idx = pd.date_range("2026-12-01", periods=3, freq="1h", tz="UTC")
    cs.append_batch("raw_exchange", pd.DataFrame({
        "series_id": "ohlcv:x:BTC:1h:close", "event_ts_utc": idx, "value": [1.0, 2.0, 3.0], "quality_flag": "ok"}),
        knowledge_ts_utc=None, source_version_base="test@1#0123456789abcdef", run_meta={"dataset_id": "lake_test"})


def test_the_probe_counts_what_the_lake_holds(heart):
    _some_rows()
    job_id = q.enqueue("lake_probe")
    assert rw.work_once(heart) and not rw.work_once(heart)
    got = q.get(job_id)
    assert got.status == "done"
    raw = got.result["raw_exchange"]
    assert (raw["rows"], raw["series"], raw["first_known"] == raw["last_known"]) == (3, 1, True)
    assert got.result["bitemporal_alfred"]["rows"] == 0 and got.result["bitemporal_alfred"]["first_known"] is None


def test_without_a_lake_the_job_fails_with_the_reason_and_makes_none(heart):
    job_id = q.enqueue("lake_probe")
    assert rw.work_once(heart)
    assert (q.get(job_id).status, q.get(job_id).error_code) == ("failed", "lake_missing")
    assert not (cs.lake_root() / "catalog.sqlite3").exists()


def test_the_selftest_passes_and_leaves_the_real_root_alone(heart):
    job_id = q.enqueue("canary_selftest")
    assert rw.work_once(heart)
    assert q.get(job_id).result == {"rows_compared": 106, "same": True}
    assert not cs.lake_root().exists()


def test_the_selftest_notices_a_reader_that_sees_the_future(isolated_cache, monkeypatch):
    honest = cs.as_of
    monkeypatch.setattr(cs, "as_of", lambda ids, t0, **kw: honest(ids, pd.Timestamp.now("UTC"), **kw))
    with pytest.raises(AssertionError):
        rw.selftest()


def test_the_selftest_never_runs_in_a_root_that_holds_a_lake(isolated_cache):
    _some_rows()
    with pytest.raises(rw.JobError, match="empty_root"):
        rw.selftest()


def test_an_unexpected_error_fails_the_job_and_the_worker_goes_on(heart, monkeypatch):
    def broken(job):
        raise ZeroDivisionError

    monkeypatch.setitem(rw.HANDLERS, "lake_probe", broken)
    a, b = q.enqueue("lake_probe"), q.enqueue("lake_probe")
    assert rw.work_once(heart) and rw.work_once(heart)
    assert {q.get(j).error_code for j in (a, b)} == {"ZeroDivisionError"}


def test_a_long_job_is_kept_alive_by_the_heart(isolated_cache, monkeypatch, switched):
    monkeypatch.setattr(q, "LEASE", pd.Timedelta(seconds=1).to_pytimedelta())
    stop = threading.Event()

    def slow(job):
        time.sleep(2.5)
        stop.set()
        return "kept"

    monkeypatch.setitem(rw.HANDLERS, "lake_probe", slow)
    job_id = q.enqueue("lake_probe")
    rw.run(stop=stop, poll=0.05, beat=0.2)
    assert (q.get(job_id).status, q.get(job_id).result, q.get(job_id).attempts) == ("done", "kept", 1)


def test_while_it_lives_the_files_beside_the_queue_are_never_made_anew(isolated_cache, switched):
    """A new `-wal` or `-shm` is for a moment not writable for the other user on the server (01-01-27, one stop in 667 jobs)."""
    beside = [q.db_path().with_name(q.db_path().name + end) for end in ("-wal", "-shm")]
    q.enqueue("canary_selftest")
    assert not any(f.exists() for f in beside), "without a worker every question makes them and throws them away"
    switched["on"], stop = False, threading.Event()
    worker = threading.Thread(target=rw.run, kwargs={"stop": stop, "poll": 0.01, "beat": 0.01})
    worker.start()
    try:
        until = time.monotonic() + 10
        while not all(f.exists() for f in beside) and time.monotonic() < until:
            time.sleep(0.01)
        first = [f.stat().st_ino for f in beside]
        for _ in range(20):
            q.enqueue("canary_selftest")
            assert [f.stat().st_ino for f in beside] == first
    finally:
        stop.set()
        worker.join(timeout=10)
    assert not worker.is_alive()


def test_while_it_is_off_it_beats_but_takes_no_job(isolated_cache, switched):
    switched["on"] = False
    job_id = q.enqueue("canary_selftest")
    stop = threading.Event()
    worker = threading.Thread(target=rw.run, kwargs={"stop": stop, "poll": 0.05, "beat": 0.05})
    worker.start()
    time.sleep(0.6)
    stop.set()
    worker.join(timeout=10)
    assert q.get(job_id).status == "queued" and q.last_beat(rw.WORKER_NAME) is not None


def test_it_is_registered_and_off_until_the_owner_turns_it_on():
    spec = next(w for w in dataset_registry.DEFAULT_WORKERS if w.worker_id == rw.WORKER_ID)
    assert spec.enabled is False and spec.serves_sections == ("/system",)
    assert set(rw.HANDLERS) == set(q.KINDS)


# --- by itself --------------------------------------------------------------------------------------------------------

MODULES = ("data/experiments_queue.py", "scripts/research_worker.py")
NOT_ITS_BUSINESS = re.compile(
    r"supervisor\.sqlite3|SupervisorStore|supervisor_store|supervisor_adapters|direction_store|history\.sqlite3|cache_root\("
    r"|\bcache\.(?:read|write)_|\bCACHE_ROOT\b(?!\")|\bINSTALL\b"
    r"|^\s*(?:import|from)\s+(?:httpx|requests|aiohttp|urllib3?|http|socket|websockets|ccxt|yfinance)\b", re.M)


def strays(root: Path, modules=MODULES) -> list[str]:
    return [f"{rel}: {m.group(0).strip()}" for rel in modules
            for m in NOT_ITS_BUSINESS.finditer((root / rel).read_text(encoding="utf-8"))]


def test_the_worker_touches_no_other_store_no_network_and_no_download(tmp_path):
    assert strays(API_DIR) == []
    planted = ("from api.data.supervisor_store import SupervisorStore", "x = cache.read_ohlcv('BTC', '1d')", "import httpx",
               "    from urllib import request", "con.execute('INSTALL ducklake')", "p = 'history.sqlite3'")
    for line in planted:
        (tmp_path / "bad.py").write_text(line + "\n", encoding="utf-8")
        assert strays(tmp_path, ("bad.py",)), line


def test_starting_it_loads_no_network_library_and_no_other_store():
    code = ("import sys, api.scripts.research_worker; print([m for m in ('httpx', 'requests', 'aiohttp', 'ccxt', 'fastapi', "
            "'api.data.supervisor_store', 'api.data.direction_store') if m in sys.modules])")
    got = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, timeout=120)
    assert got.stdout.strip() == "[]", got.stderr[-500:]


# --- together ---------------------------------------------------------------------------------------------------------

@pytest.mark.timing
def test_a_writer_readers_and_two_workers_get_along(tmp_path):
    got = lake_soak.soak(tmp_path / "root", seconds=6, readers=2, workers=2, jobs=12, kill_one=True)
    assert got["errors"] == []
    assert got["commits"] >= 3 and got["reads"] >= 3
    assert got["jobs"] == {"pending_input": 0, "queued": 0, "claimed": 0, "done": 12, "failed": 0, "cancelled": 0, "interrupted": 0}
    assert got["rows"] == got["rows_written"]
