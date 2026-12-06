"""Collector heartbeat, single-instance lock and `main()` (Phase 02 Steps E3, F-B; P02-9)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone

from api.data.pair_trading import collector, collector_heartbeat as hb
from api.tests.pair_trading.fixtures.bars.helpers import install

NOW = datetime(2026, 11, 21, 12, 0, tzinfo=timezone.utc)


def test_no_heartbeat_reads_not_started(isolated_cache):
    assert hb.state(NOW)["state"] == "not-started"


def test_fresh_beat_reads_running_and_a_stale_or_stopped_one_not_running(isolated_cache):
    hb.beat(NOW, started_at=NOW, sweep={"1m": "2026-11-21T12:00:00Z"})
    s = hb.state(NOW + timedelta(seconds=30))
    assert (s["state"], s["placement"], s["last_tick"]) == ("running", "process", "2026-11-21T12:00:00Z")
    assert s["last_sweep"] == {"1m": "2026-11-21T12:00:00Z"}
    assert hb.state(NOW + timedelta(seconds=hb.FRESH_S + 1))["state"] == "not-running"
    hb.mark_stopped(NOW + timedelta(seconds=40))
    s = hb.state(NOW + timedelta(seconds=41))
    assert s["state"] == "not-running" and s["last_tick"] == "2026-11-21T12:00:00Z"


def test_a_dead_pid_reads_not_running(isolated_cache):
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    p = isolated_cache / "pair_trading" / "_collector" / "heartbeat.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"pid": dead.pid, "placement": "process", "last_tick": "2026-11-21T12:00:00Z",
                             "last_sweep": {}, "last_error": None, "stopped_at": None}))
    assert hb.state(NOW + timedelta(seconds=5))["state"] == "not-running"


def test_lock_is_exclusive_and_a_dead_holder_is_taken_over(isolated_cache):
    assert hb.acquire_lock(NOW)
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        hb.lock_path().write_text(json.dumps({"pid": holder.pid, "started_at": "x"}))
        assert not hb.acquire_lock(NOW)                      # a live holder: refused
    finally:
        holder.kill()
        holder.wait()
    assert hb.acquire_lock(NOW)                              # the holder is gone: taken over
    assert json.loads(hb.lock_path().read_text())["pid"] == os.getpid()
    hb.release_lock()
    assert not hb.lock_path().exists()


def test_flag_off_and_lock_held_start_nothing(isolated_cache):
    assert collector.main({"PAIR_TRADING_COLLECTOR": "0"}) == collector.EXIT_FLAG_OFF
    assert not hb.heartbeat_path().exists()
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        hb.lock_path().parent.mkdir(parents=True, exist_ok=True)
        hb.lock_path().write_text(json.dumps({"pid": holder.pid, "started_at": "x"}))
        assert collector.main({"PAIR_TRADING_COLLECTOR": "1"}) == collector.EXIT_REFUSED
    finally:
        holder.kill()
        holder.wait()


def test_main_runs_one_tick_and_exits_cleanly(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    from api.data.pair_trading import collector_jobs
    ran = []
    monkeypatch.setattr(collector_jobs, "JOB_FACTORIES", [lambda: [collector.Job(
        "probe-tick", None, 60, 0, lambda ctx: ran.append(1) or collector.JobResult(ok=True))]])
    t = {"now": NOW.timestamp()}
    ctx = collector.Context(clock=lambda: t["now"], sleep=lambda s: t.update(now=t["now"] + s))
    code = collector.main({"PAIR_TRADING_COLLECTOR": "1"}, stop=threading.Event(), ctx=ctx, max_ticks=1,
                          install_signals=False)
    assert code == collector.EXIT_OK and ran == [1]
    doc = hb.read()
    assert doc["stopped_at"] and doc["placement"] == "process" and doc["pid"] == os.getpid()
    assert not hb.lock_path().exists()                        # the lock is released on a clean stop


def test_a_lock_whose_pid_was_reused_by_another_process_is_taken_over(isolated_cache):
    """M2: the lock records the holder's process creation time; a live pid with another creation time is a
    different process (pid reuse), so the lock is abandoned."""
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        hb.lock_path().parent.mkdir(parents=True, exist_ok=True)
        hb.lock_path().write_text(json.dumps({"pid": other.pid, "created": 1.0, "started_at": "x"}))
        assert hb.acquire_lock(NOW)
        held = json.loads(hb.lock_path().read_text())
        assert held["pid"] == os.getpid() and held["created"] is not None
        hb.lock_path().write_text(json.dumps({"pid": other.pid, "created": hb.process_created(other.pid),
                                              "started_at": "x"}))
        assert not hb.acquire_lock(NOW)                       # the same live process still holds it
    finally:
        other.kill()
        other.wait()


def test_state_returns_the_last_notice_apart_from_the_last_error(isolated_cache):
    """Review re-check: the missing-key notice reaches /collection."""
    hb.beat(NOW, started_at=NOW, error="bars-1m: sweep failed")
    hb.beat(NOW, notice="identity-probe-weekly: Demo key missing")
    s = hb.state(NOW + timedelta(seconds=5))
    assert s["last_notice"] == {"at": "2026-11-21T12:00:00Z", "message": "identity-probe-weekly: Demo key missing"}
    assert s["last_error"]["message"] == "bars-1m: sweep failed"
