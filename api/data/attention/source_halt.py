"""Per-source UTC-day halt markers stored under `<cache_root>/_state/halt/<source>.json` (FR-13, AC-6)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from api.data import cache

_SOURCE_RE = re.compile(r"^[a-z0-9_]{1,40}$")


def marker_path(source: str) -> Path:
    if not isinstance(source, str) or not _SOURCE_RE.fullmatch(source):
        raise ValueError(f"invalid halt source name: {source!r}")
    return cache.cache_root() / "_state" / "halt" / f"{source}.json"


def _next_utc_midnight(now: datetime) -> datetime:
    u = now.astimezone(timezone.utc)
    return datetime(u.year, u.month, u.day, tzinfo=timezone.utc) + timedelta(days=1)


def halt(source: str, now: datetime, reason: str = "halted") -> datetime:
    """Persist a halt marker until the next 00:00 UTC and return that expiry."""
    until = _next_utc_midnight(now)
    path = marker_path(source)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": source,
        "reason": str(reason or "halted")[:80],
        "halted_at": now.astimezone(timezone.utc).isoformat(),
        "until": until.isoformat(),
    }
    cache._atomic_write_json(payload, path)
    return until


def is_halted(source: str, now: datetime) -> tuple[bool, str]:
    """Return `(True, reason)` if `source` is halted at `now`, else `(False, '')`."""
    path = marker_path(source)
    if not path.exists():
        return False, ""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        until = datetime.fromisoformat(str(doc["until"]))
        reason = str(doc.get("reason") or "halted")
    except (OSError, ValueError, KeyError, TypeError):
        return False, ""
    if now.astimezone(timezone.utc) < until.astimezone(timezone.utc):
        return True, reason
    return False, ""
