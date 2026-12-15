"""Completeness documents, trailing median, bad streak, row builder, and forward tally (P1b WP3, FR-11)."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import date, timedelta
import json
import math
from pathlib import Path
import re
import statistics

from api.data import cache
from api.data.attention import store, voice_day, web_evidence

COMPLETENESS_KEYS: frozenset[str] = frozenset({
    "listed_total",
    "listed_effective",
    "suspended",
    "reached",
    "states",
    "moved_to",
    "canary",
    "reason",
    "day_written",
    "late",
    "retry",
})
BAD_STATES: frozenset[str] = frozenset({"gone", "moved", "shallow", "failed", "capped", "drift", "empty", "blocked"})
MAX_FORWARD_HANDLES = 200
FORWARD_RETENTION_DAYS = 14
_HANDLE_RE = re.compile(r"^[a-z][a-z0-9_]{3,31}$")
_DATE_STEM_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def completeness_path(store_name: str, day: date) -> Path:
    return cache.cache_root() / "attention" / store_name / "_meta" / "_completeness" / f"{day.isoformat()}.json"


def forwards_dir(store_name: str) -> Path:
    return cache.cache_root() / "attention" / store_name / "_meta" / "_forwarded"


def write_completeness(store_name: str, day: date, doc: Mapping[str, object]) -> Path:
    """Validate fixed schema and atomically write a day's completeness document."""
    unknown = set(doc.keys()) - COMPLETENESS_KEYS
    if unknown:
        raise ValueError(f"unknown completeness keys: {sorted(unknown)}")
    missing = COMPLETENESS_KEYS - set(doc.keys())
    if missing:
        raise ValueError(f"missing completeness keys: {sorted(missing)}")
    payload = {k: doc[k] for k in sorted(COMPLETENESS_KEYS)}
    path = completeness_path(store_name, day)
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(payload, path)
    return path


def read_completeness(store_name: str, day: date) -> dict | None:
    path = completeness_path(store_name, day)
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def day_is_written(store_name: str, day: date) -> bool:
    doc = read_completeness(store_name, day)
    return bool(doc and doc.get("day_written") is True)


def trailing_median(store_name: str, symbol: str, day: date, *, window_days: int = 28) -> voice_day.Median:
    """Compute the trailing 28-day median strictly before `day`; never turns unreadable into 0."""
    try:
        points = store.read_points(store_name, symbol)
    except store.StoreReadError:
        return voice_day.Median(None, "unreadable")

    start = day - timedelta(days=window_days)
    vals = [
        float(v)
        for d, v in points
        if start <= d < day and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    ]
    if not vals:
        return voice_day.Median(None, "no-history")
    return voice_day.Median(float(statistics.median(vals)), "ok")


def build_row(
    day: date,
    day_value: voice_day.DayValue | None,
    provider: str,
    coverage: tuple[int, int],
) -> tuple[date, float, bool, str, dict[str, object]]:
    """Build a `(day, value, backfilled, provider, extra)` row tuple for `web_evidence.commit_points`."""
    reached, listed_effective = int(coverage[0]), int(coverage[1])
    if day_value is None:
        extra: dict[str, object] = {
            "voices": 0,
            "mentions": 0,
            "listed": listed_effective,
            "reached": reached,
        }
        web_evidence.validate_extra(extra)
        return (day, 0.0, False, provider, extra)

    extra = {
        "voices": day_value.voices,
        "top3_share": round(float(day_value.top3_share), 6),
        "mentions": day_value.mentions,
        "listed": listed_effective,
        "reached": reached,
        "voice_sketch": list(day_value.sketch),
    }
    if day_value.views is not None:
        extra["views"] = day_value.views
    if day_value.reactions is not None:
        extra["reactions"] = day_value.reactions
    web_evidence.validate_extra(extra)
    return (day, float(day_value.value), False, provider, extra)


def bad_streak(store_name: str, ident: str, day: date, *, max_lookback: int = 30) -> int:
    """Count consecutive bad days for `ident` ending on `day`, skipping `late: true` documents."""
    streak = 0
    for offset in range(max_lookback):
        d = day - timedelta(days=offset)
        doc = read_completeness(store_name, d)
        if doc is None:
            break
        if doc.get("late") is True:
            continue
        states = doc.get("states")
        if not isinstance(states, dict):
            break
        if states.get(ident) in BAD_STATES:
            streak += 1
        else:
            break
    return streak


def record_forwards(
    store_name: str,
    day: date,
    forwards_by_source: Mapping[str, Iterable[str]],
) -> Path:
    """Record daily forwarded-from public handles -> sorted source ids, pruning files > 14 days old."""
    by_handle: dict[str, set[str]] = defaultdict(set)
    for src_id, handles in forwards_by_source.items():
        sid = str(src_id).strip().lower()
        if not sid:
            continue
        for raw_h in handles:
            h = str(raw_h).strip().lower()
            if _HANDLE_RE.fullmatch(h):
                by_handle[h].add(sid)

    ranked = sorted(by_handle.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:MAX_FORWARD_HANDLES]
    payload = {h: sorted(srcs) for h, srcs in ranked}

    fdir = forwards_dir(store_name)
    fdir.mkdir(parents=True, exist_ok=True)
    path = fdir / f"{day.isoformat()}.json"
    cache._atomic_write_json(payload, path)

    cutoff = day - timedelta(days=FORWARD_RETENTION_DAYS)
    for child in fdir.iterdir():
        if child.suffix != ".json" or not _DATE_STEM_RE.fullmatch(child.stem):
            continue
        try:
            file_day = date.fromisoformat(child.stem)
        except ValueError:
            continue
        if file_day < cutoff:
            try:
                child.unlink()
            except OSError:
                pass

    return path


def forward_candidates(
    store_name: str,
    day: date,
    *,
    window_days: int = 7,
    min_sources: int = 3,
) -> dict[str, tuple[str, ...]]:
    """Return forwarded-from handles seen across at least `min_sources` distinct channels in `window_days`."""
    fdir = forwards_dir(store_name)
    if not fdir.exists():
        return {}
    by_handle: dict[str, set[str]] = defaultdict(set)
    for offset in range(window_days):
        d = day - timedelta(days=offset)
        p = fdir / f"{d.isoformat()}.json"
        if not p.exists():
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict):
            continue
        for h, srcs in doc.items():
            if isinstance(h, str) and _HANDLE_RE.fullmatch(h) and isinstance(srcs, list):
                by_handle[h].update(str(s) for s in srcs if isinstance(s, str))
    return {
        h: tuple(sorted(srcs))
        for h, srcs in sorted(by_handle.items())
        if len(srcs) >= min_sources
    }
