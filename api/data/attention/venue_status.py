"""Venue status file contract, atomic writer/reader, and reason builder (AC-A10)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from api.data import cache
from api.data.attention import http_retry

SCHEMA = 1
SAMPLE_LIMIT = 5
STALE_HOURS = 36
VENUE_WIDE_MIN_ATTEMPTED = 2
STATUS_FILENAME = "spot_volume_last_run.json"

CAUSES = (
    "rate limited",
    "blocked",
    "network errors",
    "server errors",
    "all coins failed",
)


@dataclass
class VenueRunDetails:
    attempted: int = 0
    stopped: bool = False
    stop_cause: str | None = None
    samples: list[dict[str, str]] = field(default_factory=list)

    def add_sample(self, coin: str, reason: str) -> None:
        if len(self.samples) < SAMPLE_LIMIT:
            self.samples.append({"coin": str(coin)[:24], "reason": http_retry.redact(reason)})


@dataclass
class VenueReport:
    """Side channel passed into `refresh_once` so the counts dict keeps its exact five keys."""

    venues: dict[str, VenueRunDetails] = field(default_factory=dict)

    def for_venue(self, venue: str) -> VenueRunDetails:
        if venue not in self.venues:
            self.venues[venue] = VenueRunDetails()
        return self.venues[venue]

    def merge_counts(self, counts: dict[str, dict[str, int]]) -> dict[str, dict[str, Any]]:
        merged: dict[str, dict[str, Any]] = {}
        for venue, c in counts.items():
            det = self.venues.get(venue) or VenueRunDetails()
            merged[venue] = {
                "written": int(c.get("written", 0)),
                "ok": int(c.get("ok", 0)),
                "skipped": int(c.get("skipped", 0)),
                "fact": int(c.get("fact", 0)),
                "failed": int(c.get("failed", 0)),
                "attempted": int(det.attempted),
                "stopped": bool(det.stopped),
                "stop_cause": det.stop_cause if det.stop_cause in CAUSES else None,
                "samples": list(det.samples[:SAMPLE_LIMIT]),
            }
        return merged


def status_dir() -> Path:
    return cache.cache_root() / "attention" / "_status"


def status_path() -> Path:
    return status_dir() / STATUS_FILENAME


def facts_path(venue: str) -> Path:
    return status_dir() / f"spot_volume_facts_{venue}.json"


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(raw: Any) -> datetime | None:
    if not isinstance(raw, str) or not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def is_venue_wide(entry: dict[str, Any]) -> bool:
    """True when a venue was stopped for the run or failed on all attempted coins (>= VENUE_WIDE_MIN_ATTEMPTED)."""
    if bool(entry.get("stopped")):
        return True
    attempted = int(entry.get("attempted") or 0)
    failed = int(entry.get("failed") or 0)
    return attempted >= VENUE_WIDE_MIN_ATTEMPTED and failed == attempted


def venue_wide_cause(entry: dict[str, Any]) -> str:
    cause = entry.get("stop_cause")
    if isinstance(cause, str) and cause in CAUSES:
        return cause
    return "all coins failed"


def build_reason(
    venues: dict[str, dict[str, Any]],
    *,
    prefix: str | None = None,
    include_cause_for_wide: bool = True,
) -> str:
    """Build the closed-vocabulary supervisor reason naming each failing venue with its failed count."""
    parts: list[str] = []
    for name in sorted(venues):
        info = venues[name] if isinstance(venues[name], dict) else {}
        failed = int(info.get("failed") or 0)
        stopped = bool(info.get("stopped"))
        if failed <= 0 and not stopped:
            continue
        unit = "coin" if failed == 1 else "coins"
        if include_cause_for_wide and is_venue_wide(info):
            parts.append(f"{name}: {failed} {unit}, {venue_wide_cause(info)}")
        else:
            parts.append(f"{name}: {failed} {unit}")
    joined = ", ".join(parts)
    if prefix:
        return f"{prefix} ({joined})" if joined else prefix
    return joined


def _sanitize_samples(samples: Any) -> list[dict[str, str]]:
    if not isinstance(samples, list):
        return []
    out: list[dict[str, str]] = []
    for item in samples[:SAMPLE_LIMIT]:
        if isinstance(item, dict):
            out.append({
                "coin": str(item.get("coin") or "")[:24],
                "reason": http_retry.redact(item.get("reason") or ""),
            })
    return out


def write_status(venues: dict[str, dict[str, Any]], *, now: datetime | None = None) -> dict[str, Any]:
    """Atomically persist `attention/_status/spot_volume_last_run.json`."""
    ts = now or datetime.now(timezone.utc)
    clean_venues: dict[str, dict[str, Any]] = {}
    for name, info in venues.items():
        if not isinstance(info, dict):
            continue
        clean_venues[str(name)] = {
            "written": int(info.get("written") or 0),
            "ok": int(info.get("ok") or 0),
            "skipped": int(info.get("skipped") or 0),
            "fact": int(info.get("fact") or 0),
            "failed": int(info.get("failed") or 0),
            "attempted": int(info.get("attempted") or 0),
            "stopped": bool(info.get("stopped", False)),
            "stop_cause": info.get("stop_cause") if info.get("stop_cause") in CAUSES else None,
            "samples": _sanitize_samples(info.get("samples")),
        }
    doc = {
        "schema": SCHEMA,
        "written_at": _iso_utc(ts),
        "venues": clean_venues,
    }
    path = status_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(doc, path)
    return doc


def read_status() -> dict[str, Any] | None:
    """Read `attention/_status/spot_volume_last_run.json`, tolerating extra fields."""
    path = status_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    venues = raw.get("venues")
    if not isinstance(venues, dict):
        return None
    return {
        "schema": raw.get("schema", SCHEMA),
        "written_at": raw.get("written_at"),
        "venues": venues,
    }


def is_stale(doc: dict[str, Any] | None, now: datetime) -> bool:
    if not isinstance(doc, dict):
        return True
    written = _parse_iso(doc.get("written_at"))
    if written is None:
        return True
    return (now - written) > timedelta(hours=STALE_HOURS)
