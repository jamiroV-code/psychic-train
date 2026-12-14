"""Market-cap snapshots for the D-3 reference universe (top 100) and the onboarding exit band (T223).

One JSON file under the cache root: {"snapshots": [{date, coins}]}, newest last,
at most KEEP_SNAPSHOTS kept. The path is resolved at call time so tests redirect it.
Each coin is {id, symbol, market_cap, volume_24h} plus, since T223, optional `rank` (1-based cap position) and
`name`; snapshots written before T223 have neither and still load unchanged.
"""
from __future__ import annotations

import json
from pathlib import Path

from api.data import cache

KEEP_SNAPSHOTS = 14


def _path() -> Path:
    return cache.CACHE_ROOT / "attention" / "universe.json"


def _read_snapshots() -> list[dict]:
    try:
        snaps = json.loads(_path().read_text(encoding="utf-8"))["snapshots"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [s for s in snaps if isinstance(s, dict) and "date" in s] if isinstance(snaps, list) else []


def write_snapshot(date: str, rows: list[dict]) -> None:
    snaps = [s for s in _read_snapshots() if s["date"] != date]
    snaps.append({"date": date, "coins": rows})
    snaps.sort(key=lambda s: s["date"])
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json({"snapshots": snaps[-KEEP_SNAPSHOTS:]}, path)


def read_all() -> list[dict]:
    """All stored snapshots, oldest first."""
    return sorted(_read_snapshots(), key=lambda s: s["date"])


def read_latest() -> dict | None:
    snaps = _read_snapshots()
    return snaps[-1] if snaps else None
