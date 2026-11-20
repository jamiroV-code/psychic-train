"""Pair Trading collector heartbeat and single-instance lock (Phase 02 Step E3; D-PT-2 option B).

Files under `<cache root>/pair_trading/_collector/` (cache root read at call time):
  - `heartbeat.json`: process id, placement (`process`; the in-API placement is not built), start time, last tick,
    last sweep per interval, last error, and `stopped_at` after a clean stop;
  - `collector.lock`: created exclusively with the holder's pid and start time. A lock whose pid is gone is taken
    over, so two collectors on one cache root never run together. A collector started from another checkout with
    another cache root is not seen (REF 9 coordination scope).

`state()` is what `/collection` shows: no heartbeat file -> `not-started`; a clean stop, a beat older than
`FRESH_S` or a dead pid -> `not-running` with the last tick; otherwise `running`.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from api.data import cache
from api.data.pair_trading.budget import _pid_alive, write_json_retrying

PLACEMENT = "process"
FRESH_S = 300           # five 60 s ticks


def _dir() -> Path:
    return cache.CACHE_ROOT / "pair_trading" / "_collector"


def heartbeat_path() -> Path:
    return _dir() / "heartbeat.json"


def lock_path() -> Path:
    return _dir() / "collector.lock"


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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
                alive = _pid_alive(int(held["pid"]))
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
            f.write(json.dumps({"pid": os.getpid(), "started_at": _iso(now or datetime.now(timezone.utc))}))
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


def read() -> dict | None:
    try:
        doc = json.loads(heartbeat_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def beat(now: datetime, *, started_at: datetime | None = None, sweep: dict[str, str] | None = None,
         error: str | None = None) -> None:
    doc = read() or {}
    if started_at is not None or doc.get("pid") != os.getpid():
        doc = {"pid": os.getpid(), "placement": PLACEMENT, "started_at": _iso(started_at or now),
               "last_tick": None, "last_sweep": {}, "last_error": None, "stopped_at": None}
    doc["last_tick"] = _iso(now)
    doc["last_sweep"].update(sweep or {})
    if error:
        doc["last_error"] = {"at": _iso(now), "message": error[:300]}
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
        return {"state": "not-started", "placement": None, "last_tick": None, "last_sweep": {}, "last_error": None}
    out = {"placement": doc.get("placement"), "last_tick": doc.get("last_tick"), "last_sweep": doc.get("last_sweep", {}),
           "last_error": doc.get("last_error")}
    tick = doc.get("last_tick")
    age = (now - datetime.fromisoformat(tick.replace("Z", "+00:00"))).total_seconds() if tick else None
    if doc.get("stopped_at") or age is None or age > fresh_s or not _pid_alive(int(doc.get("pid", -1))):
        return {"state": "not-running", **out}
    return {"state": "running", **out}

