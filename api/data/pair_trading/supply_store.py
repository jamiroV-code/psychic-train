"""Forward-only daily supply samples (Phase 06 Stage 2b, S2-E1; contracts REF 12.4).

    <CACHE_ROOT>/pair_trading/supply/samples/<source_id>/<YYYY-MM-DD>.json

One plain JSON file per source and sample date (non-CoinGecko data only; CoinGecko values go to `coingecko_store`),
written through `cache._atomic_write_json`. A sample date is written once (the first write wins) and never before the
newest stored date, so history is never invented or rewritten. A sibling of `archive/`, never inside it. A source with
no readable file reads as `not-collected-yet`; an unreadable file is skipped, never read as 0.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

from api.data import cache

NOT_COLLECTED = "not-collected-yet"
_SID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")


def root(source_id: str) -> Path:
    if not _SID.fullmatch(source_id or ""):
        raise ValueError(f"unsafe source id {source_id!r}")
    return cache.cache_root() / "pair_trading" / "supply" / "samples" / source_id


def _dates(source_id: str) -> list[date]:
    folder = root(source_id)
    if not folder.is_dir():
        return []
    out = []
    for p in folder.iterdir():
        m = _NAME.fullmatch(p.name)
        if m and p.is_file():
            try:
                out.append(date.fromisoformat(m.group(1)))
            except ValueError:
                continue
    return sorted(out)


def _read(source_id: str, day: date) -> dict | None:
    try:
        doc = json.loads((root(source_id) / f"{day.isoformat()}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def append_sample(source_id: str, sample_date: date, doc: dict, *, fetched_at: datetime) -> str:
    """`written`, `already-present` (first write kept) or `older-than-newest` (forward-only, nothing written)."""
    folder = root(source_id)
    days = _dates(source_id)
    if sample_date in days:
        return "already-present"
    if days and sample_date < days[-1]:
        return "older-than-newest"
    folder.mkdir(parents=True, exist_ok=True)
    at = fetched_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cache._atomic_write_json({**doc, "sample_date": sample_date.isoformat(), "fetched_at": at},
                             folder / f"{sample_date.isoformat()}.json")
    return "written"


def series(source_id: str) -> list[tuple[date, dict]]:
    """Every readable sample, oldest first."""
    out = []
    for d in _dates(source_id):
        doc = _read(source_id, d)
        if doc is not None:
            out.append((d, doc))
    return out


def latest(source_id: str) -> tuple[date, dict] | None:
    for d in reversed(_dates(source_id)):
        doc = _read(source_id, d)
        if doc is not None:
            return d, doc
    return None


def coverage(source_id: str) -> dict:
    days = [d for d, _ in series(source_id)]
    if not days:
        return {"state": NOT_COLLECTED, "first": None, "last": None, "days": 0}
    return {"state": "ok", "first": days[0].isoformat(), "last": days[-1].isoformat(), "days": len(days)}
