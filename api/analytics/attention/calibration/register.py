"""Append-only hash-chained calibration trial register (D5-6, R9.6, AC-13, T-21).

Stored at `<DataRoot>/attention/calibration/trials.jsonl`. Never pruned.
Uses `daily_facts` append pattern: thread lock + OS lock, `O_APPEND` + `fsync`, torn-tail tolerant,
allowlisted keys only, and SHA-256 `prev_hash` -> `record_hash` chain.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from api.data import cache

GENESIS_HASH = "0" * 64
LOCK_TIMEOUT_S = 5.0
ALLOWED_KEYS = frozenset({
    "seq",
    "ts_utc",
    "run_id",
    "horizon",
    "cell_id",
    "params",
    "mean_ic",
    "t_stat",
    "p_value",
    "t_eff",
    "status",
    "prev_hash",
    "record_hash",
})

_thread_lock = threading.Lock()


def calibration_dir() -> Path:
    return cache.data_root() / "attention" / "calibration"


def register_path(base_dir: Path | None = None) -> Path:
    return (base_dir or calibration_dir()) / "trials.jsonl"


@contextlib.contextmanager
def _os_lock(path: Path):
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + LOCK_TIMEOUT_S
    fd: int | None = None
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise TimeoutError(f"timed out acquiring register lock {lock_path}") from None
            time.sleep(0.02)
    try:
        yield
    finally:
        if fd is not None:
            os.close(fd)
        try:
            os.unlink(lock_path)
        except OSError:
            pass


def _record_hash(payload_without_hash: dict) -> str:
    canonical = json.dumps(payload_without_hash, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    records: int
    torn_tail: bool
    issues: tuple[str, ...]


def read_records(path: Path | None = None) -> tuple[list[dict], bool]:
    """Read all complete JSONL records; returns `(records, had_torn_tail)`."""
    p = path or register_path()
    if not p.exists():
        return [], False
    raw = p.read_bytes()
    if not raw:
        return [], False
    lines = raw.split(b"\n")
    records: list[dict] = []
    torn_tail = False
    for idx, line in enumerate(lines):
        if not line:
            continue
        is_last = idx == len(lines) - 1 or all(not rest for rest in lines[idx + 1 :])
        try:
            obj = json.loads(line.decode("utf-8"))
            if not isinstance(obj, dict):
                raise ValueError("not a JSON object")
            records.append(obj)
        except (UnicodeDecodeError, ValueError):
            if is_last:
                torn_tail = True
                break
            records.append({"_corrupt_midline": idx})
    return records, torn_tail


def verify_register(path: Path | None = None) -> VerifyResult:
    """Verify hash chain, sequence continuity, allowlisted keys, and torn tail (T-21)."""
    records, torn_tail = read_records(path)
    issues: list[str] = []
    if torn_tail:
        issues.append("torn-tail")
    expected_prev = GENESIS_HASH
    expected_seq = 1
    for i, rec in enumerate(records):
        if "_corrupt_midline" in rec:
            issues.append(f"corrupt-line:{i}")
            continue
        extra = set(rec) - ALLOWED_KEYS
        if extra:
            issues.append(f"disallowed-keys:{i}:{','.join(sorted(extra))}")
        if rec.get("seq") != expected_seq:
            issues.append(f"seq-mismatch:{i}:expected={expected_seq}:got={rec.get('seq')}")
        if rec.get("prev_hash") != expected_prev:
            issues.append(f"prev-hash-mismatch:{i}")
        body = {k: v for k, v in rec.items() if k != "record_hash"}
        want_hash = _record_hash(body)
        if rec.get("record_hash") != want_hash:
            issues.append(f"hash-mismatch:{i}")
        expected_prev = str(rec.get("record_hash") or "")
        expected_seq += 1
    return VerifyResult(ok=(not issues), records=len(records), torn_tail=torn_tail, issues=tuple(issues))


def count_records(path: Path | None = None) -> int:
    records, _ = read_records(path)
    return sum(1 for r in records if "_corrupt_midline" not in r)


def _truncate_torn_tail(p: Path) -> None:
    """Under the lock, cut the file back to the end of the last complete line (S-1, `daily_facts` pattern)."""
    if not p.exists():
        return
    raw = p.read_bytes()
    if not raw:
        return

    def _parses(chunk: bytes) -> bool:
        try:
            return isinstance(json.loads(chunk.decode("utf-8")), dict)
        except (UnicodeDecodeError, ValueError):
            return False

    keep = len(raw)
    if raw.endswith(b"\n"):
        body = raw[:-1]
        cut = body.rfind(b"\n") + 1
        tail = body[cut:]
        if tail.strip() and not _parses(tail):
            keep = cut
    else:
        cut = raw.rfind(b"\n") + 1
        if not _parses(raw[cut:]):
            keep = cut
    if keep != len(raw):
        with open(p, "r+b") as f:
            f.truncate(keep)
            f.flush()
            os.fsync(f.fileno())


def append_trial(
    *,
    run_id: str,
    horizon: int,
    cell_id: str,
    params: dict,
    mean_ic: float | None,
    t_stat: float | None,
    p_value: float | None,
    t_eff: float,
    status: str,
    now_utc: datetime | None = None,
    path: Path | None = None,
) -> dict:
    """Append one hash-chained trial record with OS lock + O_APPEND + fsync. Never prunes."""
    p = path or register_path()
    ts = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    with _thread_lock, _os_lock(p):
        p.parent.mkdir(parents=True, exist_ok=True)
        _truncate_torn_tail(p)
        existing, had_torn = read_records(p)
        valid_existing = [r for r in existing if "_corrupt_midline" not in r]
        seq = len(valid_existing) + 1
        prev_hash = str(valid_existing[-1]["record_hash"]) if valid_existing else GENESIS_HASH
        body = {
            "seq": seq,
            "ts_utc": ts,
            "run_id": str(run_id),
            "horizon": int(horizon),
            "cell_id": str(cell_id),
            "params": dict(params),
            "mean_ic": mean_ic,
            "t_stat": t_stat,
            "p_value": p_value,
            "t_eff": round(float(t_eff), 4),
            "status": str(status),
            "prev_hash": prev_hash,
        }
        rec = {**body, "record_hash": _record_hash(body)}
        line = (json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        # If the file ended without a newline (e.g. torn tail), prefix a newline so the new record starts clean
        prefix = b""
        if p.exists() and p.stat().st_size > 0:
            with open(p, "rb") as rf:
                rf.seek(-1, os.SEEK_END)
                if rf.read(1) != b"\n":
                    prefix = b"\n"
        flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY
        if hasattr(os, "O_BINARY"):
            flags |= os.O_BINARY
        fd = os.open(str(p), flags)
        try:
            os.write(fd, prefix + line)
            os.fsync(fd)
        finally:
            os.close(fd)
        return rec
