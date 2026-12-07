"""Pair Trading collector heartbeat and single-instance lock (Phase 02 Step E3; D-PT-2 option B).

Files under `<cache root>/pair_trading/_collector/` (cache root read at call time):
  - `heartbeat.json`: process id, placement (`process`; the in-API placement is not built), start time, last tick,
    last sweep per interval, last error, last notice (a condition such as a missing Demo key, kept apart from the
    errors) and `stopped_at` after a clean stop;
  - `collector.lock`: created exclusively with the holder's pid, process creation time and start time. A lock whose
    pid is gone, or whose pid now names another process (pid reuse: other creation time), is taken over, so two
    collectors on one cache root never run together. A collector started from another checkout with another cache
    root is not seen (REF 9 coordination scope);
  - `job_runs.json`: last-run times of jobs with a cadence of a day or more, so a restart does not rerun them.

`state()` is what `/collection` shows: no heartbeat file -> `not-started`; a clean stop, a beat older than
`FRESH_S` or a dead pid -> `not-running` with the last tick; otherwise `running`.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from api.data import cache
from api.data.pair_trading.budget import _pid_alive, write_json_retrying

PLACEMENT = "process"
FRESH_S = 300           # five 60 s ticks


def _dir() -> Path:
    return cache.cache_root() / "pair_trading" / "_collector"


def heartbeat_path() -> Path:
    return _dir() / "heartbeat.json"


def lock_path() -> Path:
    return _dir() / "collector.lock"


def job_runs_path() -> Path:
    return _dir() / "job_runs.json"


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def process_created(pid: int) -> float | None:
    """Creation time of a live process (seconds, platform clock), or None when unknown. Together with the pid it names
    one process, so a pid reused by another process does not look like the lock holder."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None
        try:
            c, e, kt, ut = (wintypes.FILETIME() for _ in range(4))
            if not k.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut)):
                return None
            return ((c.dwHighDateTime << 32) | c.dwLowDateTime) / 1e7
        finally:
            k.CloseHandle(h)
    try:
        return float(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
    except (OSError, IndexError, ValueError):
        return None


def _holder_alive(held: dict) -> bool:
    pid = int(held["pid"])
    if not _pid_alive(pid):
        return False
    created, now_created = held.get("created"), process_created(pid)
    return created is None or now_created is None or abs(float(created) - now_created) < 1.0


def acquire_lock(now: datetime | None = None) -> bool:
    """True when this process now holds the lock (taking over a lock whose pid is gone)."""
    p = lock_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except (FileExistsError, PermissionError):
            try:
                held = json.loads(p.read_text(encoding="utf-8"))
                alive = _holder_alive(held)
            except (OSError, ValueError, KeyError, TypeError):
                alive = False
            if alive:
                return False
            try:
                p.unlink()
            except FileNotFoundError:
                pass
            continue
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps({"pid": os.getpid(), "created": process_created(os.getpid()),
                                "started_at": _iso(now or datetime.now(timezone.utc))}))
        return True
    return False


def release_lock() -> None:
    p = lock_path()
    try:
        held = json.loads(p.read_text(encoding="utf-8"))
        if int(held.get("pid", -1)) != os.getpid():
            return
        p.unlink()
    except (OSError, ValueError):
        pass


def load_job_runs() -> dict[str, float]:
    """Last-run times (epoch seconds) of the jobs saved by `save_job_run`; empty when none were saved."""
    try:
        doc = json.loads(job_runs_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: float(v) for k, v in doc.items() if isinstance(v, (int, float))} if isinstance(doc, dict) else {}


def save_job_run(name: str, at: float) -> None:
    doc = load_job_runs()
    doc[name] = at
    p = job_runs_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    write_json_retrying(doc, p)


def read() -> dict | None:
    try:
        doc = json.loads(heartbeat_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def beat(now: datetime, *, started_at: datetime | None = None, sweep: dict[str, str] | None = None,
         error: str | None = None, notice: str | None = None) -> None:
    doc = read() or {}
    if started_at is not None or doc.get("pid") != os.getpid():
        doc = {"pid": os.getpid(), "placement": PLACEMENT, "started_at": _iso(started_at or now),
               "last_tick": None, "last_sweep": {}, "last_error": None, "last_notice": None, "stopped_at": None}
    doc["last_tick"] = _iso(now)
    doc["last_sweep"].update(sweep or {})
    if error:
        doc["last_error"] = {"at": _iso(now), "message": error[:300]}
    if notice:
        doc["last_notice"] = {"at": _iso(now), "message": notice[:300]}
    p = heartbeat_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    write_json_retrying(doc, p)


def mark_stopped(now: datetime) -> None:
    doc = read()
    if doc is None or doc.get("pid") != os.getpid():
        return
    doc["stopped_at"] = _iso(now)
    write_json_retrying(doc, heartbeat_path())


def state(now: datetime | None = None, *, fresh_s: int = FRESH_S) -> dict:
    now = now or datetime.now(timezone.utc)
    doc = read()
    if doc is None:
        return {"state": "not-started", "placement": None, "last_tick": None, "last_sweep": {}, "last_error": None,
                "last_notice": None}
    out = {"placement": doc.get("placement"), "last_tick": doc.get("last_tick"), "last_sweep": doc.get("last_sweep", {}),
           "last_error": doc.get("last_error"), "last_notice": doc.get("last_notice")}
    tick = doc.get("last_tick")
    age = (now - datetime.fromisoformat(tick.replace("Z", "+00:00"))).total_seconds() if tick else None
    if doc.get("stopped_at") or age is None or age > fresh_s or not _pid_alive(int(doc.get("pid", -1))):
        return {"state": "not-running", **out}
    return {"state": "running", **out}
