"""Revisions of curated unlock schedules across archived days (Phase 06 Stage 2a, S2-D; decision 5; REF 12.2).

Consecutive archived snapshots in which a coin's entry was effective are compared by `event_id`, exact, no tolerance:
`moved` (date, precision or end), `resized` (tokens or yearly rate; for a rate row the rate, its base, a stated-rule
number or the stated base amount), `added`, `removed`. A shape change under one id is `removed` plus `added`. The
date first seen is the later archive date. Days the comparison could not use are stated: a missing archive day is an
`archive_gap`, a day with the entry not effective is `not_effective`. Nothing is filled or interpolated; a change
found across a gap is dated on the later archive day, never on a day inside the gap. Read only.
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from types import MappingProxyType

from api.data.pair_trading import supply_archive, unlock_schedules
from api.models.pair_trading.supply import ArchiveGap, RevisionValue, UnlockRevision

CURATED = "curated-unlock-schedules"
RATE_KIND = unlock_schedules.RATE_KIND
_RULE_NUMBERS = ("initial_rate_percent", "yearly_change_percent", "floor_rate_percent")


@dataclass(frozen=True)
class Snapshot:
    day: date
    row: Mapping                   # the manifest row of the coin that day ({} when the coin is not listed); read-only
    entry: dict | None             # parsed schedule member, None without a member


def archive_days(until: date) -> list[date]:
    return [d for d in supply_archive.dates(CURATED) if d <= until]


_PARSED: dict[bytes, Mapping] = {}     # archived member bytes -> parsed coins map; members never change once written
_EMPTY: Mapping = MappingProxyType({})


def _frozen(v):
    """A read-only view of parsed JSON (mappings as `MappingProxyType`, lists as tuples): the cached manifest is
    shared by every caller, so none can change it."""
    if isinstance(v, dict):
        return MappingProxyType({k: _frozen(x) for k, x in v.items()})
    if isinstance(v, list):
        return tuple(_frozen(x) for x in v)
    return v


def _coins(raw: bytes) -> Mapping:
    hit = _PARSED.get(raw)
    if hit is None:
        try:
            hit = _frozen(json.loads(raw).get("coins") or {})
        except ValueError:
            hit = _EMPTY
        if len(_PARSED) > 256:
            _PARSED.clear()
        _PARSED[raw] = hit
    return hit


def snapshot(coin_id: str, d: date) -> Snapshot:
    day = supply_archive.read_day(CURATED, d)
    row = _coins(day.members.get("manifest.json", b"{}")).get(coin_id) or _EMPTY
    raw = day.members.get(f"schedules/{coin_id}.json")
    entry = unlock_schedules.parse_bytes(raw)[0] if raw is not None else None
    return Snapshot(d, row, entry)


def manifest(d: date) -> Mapping[str, Mapping]:
    """The coins map of the day's manifest, read-only."""
    return _coins(supply_archive.read_day(CURATED, d).members.get("manifest.json", b"{}"))


def effective(s: Snapshot) -> bool:
    return bool(s.row.get("effective")) and s.entry is not None


def snapshots(coin_id: str, until: date) -> list[Snapshot]:
    return [snapshot(coin_id, d) for d in archive_days(until)]


def _value(ev: dict) -> RevisionValue:
    if ev.get("kind") == RATE_KIND:
        base = ev.get("stated_base") or {}
        return RevisionValue(rate_percent=ev.get("rate_percent"), rate_base=ev.get("rate_base"),
                             stated_base_amount=base.get("amount"))
    return RevisionValue(date=ev.get("date"), date_precision=ev.get("date_precision"), end=ev.get("end"),
                         tokens=ev.get("tokens"), tokens_per_year=ev.get("tokens_per_year"))


def _rate_key(ev: dict) -> tuple:
    rule = ev.get("stated_rule") or {}
    base = ev.get("stated_base")
    return (ev.get("rate_percent"), ev.get("rate_base"), *(rule.get(k) for k in _RULE_NUMBERS),
            None if base is None else base.get("amount"), base is None)


def diff(coin_id: str, earlier: dict, later: dict, earlier_on: date, later_on: date,
         gap_days: int | None = None) -> list[UnlockRevision]:
    """Revision records between two effective snapshots of one coin's entry, `event_id` order. `gap_days` is the
    number of days without archive between them; None counts every calendar day between as missing."""
    a = {e["event_id"]: e for e in earlier.get("events") or [] if isinstance(e, dict) and "event_id" in e}
    b = {e["event_id"]: e for e in later.get("events") or [] if isinstance(e, dict) and "event_id" in e}
    gap = (later_on - earlier_on).days - 1 if gap_days is None else gap_days
    out: list[UnlockRevision] = []

    def rec(eid, change, ea, eb):
        out.append(UnlockRevision(id=f"{coin_id}:{eid}", event_id=eid, change=change,
                                  first_seen_on=later_on.isoformat(), earlier_on=earlier_on.isoformat(),
                                  earlier=_value(ea) if ea is not None else None,
                                  later=_value(eb) if eb is not None else None,
                                  later_checked_at=eb.get("checked_at") if eb is not None else None, gap_days=gap))

    for eid in sorted(set(a) | set(b)):
        ea, eb = a.get(eid), b.get(eid)
        if eb is None:
            rec(eid, "removed", ea, None)
        elif ea is None:
            rec(eid, "added", None, eb)
        elif (ea.get("kind") == RATE_KIND) != (eb.get("kind") == RATE_KIND):
            rec(eid, "removed", ea, None)
            rec(eid, "added", None, eb)
        elif eb.get("kind") == RATE_KIND:
            if _rate_key(ea) != _rate_key(eb):
                rec(eid, "resized", ea, eb)
        else:
            if any(ea.get(k) != eb.get(k) for k in ("date", "date_precision", "end")):
                rec(eid, "moved", ea, eb)
            if any(ea.get(k) != eb.get(k) for k in ("tokens", "tokens_per_year")):
                rec(eid, "resized", ea, eb)
    return out


def newest_changes(revisions: Iterable[UnlockRevision]) -> dict[str, str]:
    """Pure mapper (PVL PV-1): event id -> the change of its newest revision, in `history`'s order (newest archive
    day first; on one day the change that sorts last). `supply.unlock_events` and the Timetable v2 read model both
    take an event's `revision` from here."""
    out: dict[str, str] = {}
    for r in sorted(revisions, key=lambda r: (r.first_seen_on, r.event_id, r.change), reverse=True):
        out.setdefault(r.id, r.change)
    return out


def _span(kind: str, start: date, end: date) -> ArchiveGap:
    return ArchiveGap(kind=kind, start=start.isoformat(), end=end.isoformat(), days=(end - start).days + 1)


@dataclass(frozen=True)
class History:
    first_effective_on: date | None
    last_archive_on: date | None
    revisions: list[UnlockRevision]
    gaps: list[ArchiveGap]


def history(coin_id: str, now: datetime) -> History:
    """Every revision of a coin over its archived effective days, newest first, and the days not compared."""
    snaps = snapshots(coin_id, now.astimezone(timezone.utc).date())
    eff = [s for s in snaps if effective(s)]
    if not eff:
        return History(None, snaps[-1].day if snaps else None, [], [])
    first = eff[0].day
    archived_days = {s.day for s in snaps}
    revs: list[UnlockRevision] = []
    for x, y in zip(eff, eff[1:]):
        missing = sum(1 for i in range(1, (y.day - x.day).days) if x.day + timedelta(days=i) not in archived_days)
        revs.extend(diff(coin_id, x.entry, y.entry, x.day, y.day, missing))
    gaps: list[ArchiveGap] = []
    archived = {s.day: s for s in snaps if s.day >= first}
    d, last = first, snaps[-1].day
    while d <= last:                                   # group runs of missing or not-effective days
        kind = "archive_gap" if d not in archived else (None if effective(archived[d]) else "not_effective")
        if kind is None:
            d += timedelta(days=1)
            continue
        start = d
        while d + timedelta(days=1) <= last and (
                ("archive_gap" if d + timedelta(days=1) not in archived else
                 (None if effective(archived[d + timedelta(days=1)]) else "not_effective")) == kind):
            d += timedelta(days=1)
        gaps.append(_span(kind, start, d))
        d += timedelta(days=1)
    revs.sort(key=lambda r: (r.first_seen_on, r.event_id, r.change), reverse=True)
    return History(first, last, revs, gaps)
