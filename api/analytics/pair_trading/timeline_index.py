"""Timetable v2 Slice 1a read model: partitions, the immutable `IndexSnapshot` and its single writer (slice spec 4.2
to 4.6, 4.8.2; frozen 10.2 as changed by CR-1a-1 to CR-1a-12).

A build reads and decodes each partition file once (PVL PV-1) and derives every row through the Phase 05 to 07 pure
mappers (`headlines.announcement_record`, `governance.vote_record`, `supply.unlock_record`, `unlock_revisions.diff`,
`unlock_revisions.newest_changes`, `timeline._basis`); it calls no per-coin loader, reads no bar and builds no
conditions. One background writer checks the files at most every 2 s (`poke`), rebuilds only what changed and
publishes a new snapshot with one reference assignment; readers take `manager.current` once and never wait.

Snapshot rules (A-8): every array is read-only before publish; mappings are `MappingProxyType` over dicts nobody
else holds, with immutable values; the snapshot references no manager, closure or lock.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import re
import threading
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import MappingProxyType

import numpy as np
import orjson

from api.analytics.pair_trading import governance, headlines, supply, timeline_supply, unlock_revisions
from api.analytics.pair_trading import timeline as v1
from api.analytics.pair_trading import unlock_measures as um
from api.data import cache
from api.data.attention import llm_onboarding_overlay as ov
from api.data.pair_trading import headline_store, identity, sources, supply_archive, unlock_schedules
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import Provenance
from api.models.pair_trading.events import EventRecord
from api.models.pair_trading.headlines import HeadlineItem
from api.models.pair_trading.timeline import EVENT_KINDS, EventDetail, TimelineEvent

log = logging.getLogger(__name__)

INT64_MAX = int(np.iinfo(np.int64).max)
INT64_MIN = int(np.iinfo(np.int64).min)
DAY_MS = timeline_supply.DAY_MS
SHORT_MS = 30 * DAY_MS                       # interval split (CR-1a-1)
CHECK_EVERY_S = 2.0      # discovery check interval (4.4 step 2): 1 s widened to 2 s by the PV-5 rule (check p95
                         # 6.2 ms > 5 ms on the owner's data copy, step 11)
HOT_DEBOUNCE_S = 15.0                        # hot-only changes wait this long after the last hot rebuild
RETRY_DELAYS_S = (0.01, 0.02, 0.04)          # Windows PermissionError (WinError 5, 32)

# Dictionaries. Every kind the view ships (`EVENT_KINDS`, the headline five exposed from Slice 4), in code order.
KINDS: tuple[str, ...] = EVENT_KINDS
FAMILIES: tuple[str, ...] = ("exchange", "official", "news", "protocol", "service-status", "supply")
PRECS: tuple[str, ...] = ("instant", "day", "month", "quarter")
BASIS = {"announced": 1, "scheduled": 2, "observed": 4}
F_REVISED, F_KNOWN_AFTER, F_OPEN_END = 1, 4, 16
UKIND = {"one-off": 1, "step-change": 2}      # curated unlock kinds the view shapes apart (TT-44, TT-43)
_KIND = {k: i for i, k in enumerate(KINDS)}
_FAMILY = {f: i for i, f in enumerate(FAMILIES)}
_PREC = {p: i for i, p in enumerate(PRECS)}
_LANE_KIND = {"official": ("official-notice", "official"), "publisher": ("news", "news"),
              "service-status": ("service-incident", "service-status")}
MONTH_FILE = re.compile(r"^items-(\d{4}-\d{2})\.json$")

# Splice markers: the request writes the size, the archive day used and the draw scale in their place (4.8.2).
_SIZE, _REC, _SCALE = "\x00SIZE\x00", "\x00REC\x00", "\x00SCALE\x00"
SPLIT = (orjson.dumps(_SIZE), orjson.dumps(_REC)[1:-1], orjson.dumps(_SCALE))


def iso_ms(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ms(ts: str | None) -> int | None:
    """ISO date or date-time to epoch ms (a date is its 00:00 UTC); None when absent or unparseable."""
    if not ts or not isinstance(ts, str):
        return None
    try:
        t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return int(t.timestamp() * 1000)


def _ro(a) -> np.ndarray:
    a = np.ascontiguousarray(a)
    a.flags.writeable = False
    return a


def _frozen(v):
    if isinstance(v, dict):
        return MappingProxyType({k: _frozen(x) for k, x in v.items()})
    if isinstance(v, list):
        return tuple(_frozen(x) for x in v)
    return v


# --- files ----------------------------------------------------------------------------------------------------------

def fingerprint(p: Path, rel: str) -> tuple:
    """(rel_path, st_size, st_mtime_ns, st_ino) from `os.stat` (never `DirEntry.stat`: `st_ino` is 0 there on
    Windows); `st_ino` omitted when 0. Compared with `!=` only; `st_ctime` is never used."""
    st = os.stat(p)
    return (rel, st.st_size, st.st_mtime_ns) + ((st.st_ino,) if st.st_ino else ())


def read_bytes(p: Path, sleep: Callable[[float], None] = time.sleep) -> bytes:
    """One read; a Windows sharing or access error is retried at 10, 20 and 40 ms."""
    for delay in (*RETRY_DELAYS_S, None):
        try:
            with open(p, "rb") as fh:
                return fh.read()
        except PermissionError:
            if delay is None:
                raise
            sleep(delay)
    raise AssertionError("unreachable")


@dataclass(frozen=True)
class Source:
    """A partition's input as discovered by the check: its files, fingerprint and whether it is hot."""
    key: str
    kind: str                                   # headlines | runs | gov | unlocks | supply | registry | identity | universe
    files: tuple[tuple[str, Path], ...]         # (rel_path, path)
    fp: tuple
    hot: bool
    day: date | None = None


# --- partitions -----------------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True, eq=False)
class PartitionColumns:
    """One partition's rows (possibly none) and whatever the snapshot needs from it (`extra`). Frozen; cold ones are
    shared by reference between snapshots, detail bytes included."""
    key: str
    fp: tuple
    deps: tuple
    n: int
    id: tuple[str, ...]
    start_ms: np.ndarray
    end_ms: np.ndarray
    known_ms: np.ndarray
    ann_ms: np.ndarray
    kind: np.ndarray
    family: np.ndarray
    coin: np.ndarray
    prec: np.ndarray
    basis: np.ndarray
    iflags: np.ndarray
    tokens: np.ndarray
    rev_seq: np.ndarray
    tombstone: np.ndarray
    ukind: np.ndarray                           # uint8: the curated unlock kind (UKIND codes), 0 for other rows
    tag_ptr: np.ndarray                         # int32[n + 1]: row i tags tag_coin[tag_ptr[i]:tag_ptr[i + 1]]
    tag_coin: np.ndarray
    amount: tuple[str | None, ...]              # unlock amount as stated (exact size in the detail)
    detail_segs: tuple[tuple[bytes, ...], ...]  # per row; empty for rows the view never details
    rev_frag: tuple[bytes, ...]                 # per row: one pre-encoded `revisions[]` entry
    anomalies: int
    extra: Mapping = field(default_factory=lambda: MappingProxyType({}))


class _Rows:
    """Column builder for one partition."""

    def __init__(self) -> None:
        self.cols: dict[str, list] = {k: [] for k in ("id", "start_ms", "end_ms", "known_ms", "ann_ms", "kind",
                                                       "family", "coin", "prec", "basis", "iflags", "tokens",
                                                       "rev_seq", "tombstone", "amount", "detail_segs",
                                                       "rev_frag", "ukind")}
        self.tags: list[tuple[int, ...]] = []
        self.anomalies = 0

    def add(self, *, id: str, start: int, end: int, known: int, ann: int | None, kind: str, family: str,
            coin: int, prec: str, basis: int, revised: bool, tokens: float, rev_seq: int, tomb: bool,
            tags: tuple[int, ...], amount: str | None, detail: tuple[bytes, ...], frag: bytes,
            ukind: int = 0) -> None:
        if end < start:                                    # ingest validation (4.4 step 6): stored as a point
            end = start
            self.anomalies += 1
        flags = (F_REVISED if revised else 0) | (F_KNOWN_AFTER if known > start else 0) | (
            F_OPEN_END if end == INT64_MAX else 0)
        c = self.cols
        for k, v in (("id", id), ("start_ms", start), ("end_ms", end), ("known_ms", known),
                     ("ann_ms", INT64_MIN if ann is None else ann), ("kind", _KIND[kind]),
                     ("family", _FAMILY[family]), ("coin", coin), ("prec", _PREC[prec]), ("basis", basis),
                     ("iflags", flags), ("tokens", tokens), ("rev_seq", rev_seq), ("tombstone", tomb),
                     ("amount", amount), ("detail_segs", detail), ("rev_frag", frag), ("ukind", ukind)):
            c[k].append(v)
        self.tags.append(tags)

    def freeze(self, src_key: str, fp: tuple, deps: tuple, extra: Mapping | None = None) -> PartitionColumns:
        c = self.cols
        ptr = np.zeros(len(self.tags) + 1, dtype=np.int32)
        ptr[1:] = np.cumsum([len(t) for t in self.tags], dtype=np.int64)
        flat = [x for t in self.tags for x in t]
        arr = lambda k, dt: _ro(np.array(c[k], dtype=dt))     # noqa: E731
        return PartitionColumns(
            key=src_key, fp=fp, deps=deps, n=len(c["id"]), id=tuple(c["id"]), start_ms=arr("start_ms", np.int64),
            end_ms=arr("end_ms", np.int64), known_ms=arr("known_ms", np.int64), ann_ms=arr("ann_ms", np.int64),
            kind=arr("kind", np.uint8), family=arr("family", np.uint8), coin=arr("coin", np.uint16),
            prec=arr("prec", np.uint8), basis=arr("basis", np.uint8), iflags=arr("iflags", np.uint8),
            tokens=arr("tokens", np.float64), rev_seq=arr("rev_seq", np.uint16),
            tombstone=arr("tombstone", bool), ukind=arr("ukind", np.uint8), tag_ptr=_ro(ptr),
            tag_coin=_ro(np.array(flat, dtype=np.uint16)),
            amount=tuple(c["amount"]), detail_segs=tuple(c["detail_segs"]), rev_frag=tuple(c["rev_frag"]),
            anomalies=self.anomalies, extra=MappingProxyType(dict(extra or {})))


def _revision_frag(*, rev_seq: int, change: str | None, removed: bool, start: int, end: int, known: int,
                   ann: int | None) -> bytes:
    lag = None if ann is None else (known - ann) // 1000
    return orjson.dumps({
        "rev_seq": rev_seq, "change": change, "removed": removed, "effective_at": iso_ms(start),
        "end_at": None if end in (start, INT64_MAX) else iso_ms(end), "known_at": iso_ms(known),
        "announced_at": None if ann is None else iso_ms(ann), "publish_lag_s": lag,
        "publish_lag_reason": "instant_not_stated" if ann is None else None, "notice_s": (start - known) // 1000})


def _segments(tev: TimelineEvent, *, start: int, known: int, ann: int | None, end: int,
              unlock: bool) -> tuple[bytes, ...]:
    """The `TimelineEventV2` JSON without its closing brace, cut around the values the request supplies (4.8.2):
    unlocks at `record.size`, `record.prov.observed_at`'s archive day and `draw_scale`; other kinds in one piece."""
    doc = tev.model_dump(mode="json")
    if unlock:
        doc["record"]["size"] = _SIZE
        doc["record"]["prov"]["observed_at"] = f"{_REC}T00:00:00Z"
        doc["draw_scale"] = _SCALE
    doc.update({"effective_at": iso_ms(start), "known_at": iso_ms(known),
                "announced_at": None if ann is None else iso_ms(ann),
                "publish_lag_s": None if ann is None else (known - ann) // 1000,
                "publish_lag_reason": "instant_not_stated" if ann is None else None,
                "notice_s": (start - known) // 1000, "known_after_event": known > start})
    raw = orjson.dumps(doc)[:-1]
    if not unlock:
        return (raw,)
    a, rest = raw.split(SPLIT[0], 1)
    b, rest = rest.split(SPLIT[1], 1)
    c, d = rest.split(SPLIT[2], 1)
    return (a, b, c, d)


@dataclass
class Context:
    """What builders share within one build: the coin dictionary (append-only for the manager's life), the verified
    space owners and the source registry."""
    coins: dict[str, int]
    coin_list: list[str]
    owner: Mapping[str, str] = field(default_factory=dict)
    rows: Mapping[str, sources.SourceRow] = field(default_factory=dict)

    def code(self, key: str) -> int:
        c = self.coins.get(key)
        if c is None:
            c = self.coins[key] = len(self.coin_list)
            self.coin_list.append(key)
        return c


def market_key(source_id: str) -> str:
    return f"market-wide:{source_id}"


def _headline_rows(items: Iterable[dict], ctx: Context, rows: _Rows) -> None:
    for it in items:
        try:
            _headline_row(it, ctx, rows)
        except (KeyError, TypeError, ValueError) as exc:         # a malformed stored item is counted, never fatal
            log.debug("timeline index: item skipped: %s", type(exc).__name__)
            rows.anomalies += 1


def _headline_row(it: dict, ctx: Context, rows: _Rows) -> None:
    lane, iid = it.get("lane"), it["id"]
    known = _ms(it.get("first_seen_at"))
    tags = tuple(ctx.code(t["coin_id"]) for t in it.get("coins") or [] if isinstance(t, dict) and t.get("coin_id"))
    detail: tuple[bytes, ...] = ()
    if lane == "exchange-announcement":
        rec = headlines.announcement_record(HeadlineItem(**it))
        if rec is None:
            return
        kind, family, end = rec.kind, "exchange", None
        coin = ctx.code(rec.coin_id or market_key(rec.prov.source_id))
        start = _ms(it.get("scheduled_for")) or _ms(it.get("published_at"))       # effective_at (frozen 4.3)
        tev = TimelineEvent(record=rec, date_basis=v1._basis(rec), draw_scale=None, title=it.get("title"),
                            url=it.get("url"), detail=None)
    elif lane == "protocol" and (space := governance.vote_space(it)) is not None:
        owner = ctx.owner.get(space)
        if owner is None:
            return                                   # no verified space: never a vote (Phase 07)
        rec = governance.vote_record(it, owner)
        kind, family, coin = "governance-vote", "protocol", ctx.code(owner)
        start, end = _ms(it["starts_at"]), _ms(it["ends_at"])
        tev = TimelineEvent(record=rec, date_basis=v1._basis(rec), draw_scale=None, title=it.get("title"),
                            url=it.get("url"), detail=EventDetail(source_state=it.get("source_state")))
    else:
        if lane == "protocol":
            if it.get("publisher_id") == governance.SOURCE_ID:
                return
            kind = "security-advisory" if it.get("publisher_id") == "github-advisories" else "protocol-release"
            family = "protocol"
        elif lane in _LANE_KIND:
            kind, family = _LANE_KIND[lane]
        else:
            return
        single = {t["coin_id"] for t in it.get("coins") or [] if isinstance(t, dict) and t.get("coin_id")}
        one = next(iter(single)) if len(single) == 1 else None
        coin = ctx.code(one or market_key(str(it.get("publisher_id"))))
        if kind == "service-incident" and _ms(it.get("starts_at")) is not None:
            start = _ms(it["starts_at"])
            end = _ms(it.get("ends_at")) or INT64_MAX                              # a running incident: open end
        else:
            start, end = _ms(it.get("scheduled_for")) or _ms(it.get("published_at")), None
        rec, tev = _headline_record(it, kind, one, start, end), None
        if rec is not None:
            tev = TimelineEvent(record=rec, date_basis=v1._basis(rec), draw_scale=None, title=it.get("title"),
                                url=it.get("url"), detail=EventDetail(source_state=it.get("source_state"))
                                if it.get("source_state") else None)
    if known is None or start is None:                  # a time the site cannot prove is never invented (4.4 step 6)
        rows.anomalies += 1
        return
    end = start if end is None else end
    ann = _ms(it.get("published_at"))
    basis = (BASIS["announced"] if it.get("published_at") else 0) | (
        BASIS["scheduled"] if (rec.scheduled_for if rec is not None else None) else 0) | (
        BASIS["observed"] if (rec.observed_at if rec is not None else it.get("first_seen_at")) else 0)
    if tev is not None:
        detail = _segments(tev, start=start, known=known, ann=ann, end=end, unlock=False)
    rows.add(id=iid, start=start, end=end, known=known, ann=ann, kind=kind, family=family, coin=coin,
             prec="instant", basis=basis, revised=False, tokens=math.nan, rev_seq=0, tomb=False, tags=tags or (coin,),
             amount=None, detail=detail,
             frag=_revision_frag(rev_seq=0, change=None, removed=False, start=start, end=end, known=known, ann=ann))


def _headline_record(it: dict, kind: str, coin_id: str | None, start: int | None,
                     end: int | None) -> EventRecord | None:
    """The Timeline record of a stored headline of the Slice 4 kinds (frozen 3.5): the item's own times, its
    publisher as provenance, `end` only for a closed incident (a running one stays open, flag `open_end`)."""
    if start is None:
        return None
    return EventRecord(
        id=it["id"], kind=kind, coin_id=coin_id, date_precision="instant", start=iso_ms(start),
        end=iso_ms(end) if end not in (None, INT64_MAX) else None, announced_at=it.get("published_at"),
        scheduled_for=it.get("scheduled_for"), observed_at=it.get("first_seen_at"), size=None, size_measure=None,
        revision=None,
        prov=Provenance(source_id=str(it.get("publisher_id")), source_label=str(it.get("publisher_label")),
                        observed_at=it.get("published_at"), fetched_at=it.get("first_seen_at")))


def build_headlines(src: Source, raw: bytes, ctx: Context, deps: tuple) -> PartitionColumns:
    doc = json.loads(raw)
    items = [i for i in (doc.get("items") or []) if isinstance(i, dict)] if isinstance(doc, dict) else []
    rows = _Rows()
    _headline_rows(items, ctx, rows)
    return rows.freeze(src.key, src.fp, deps)


@dataclass(frozen=True, slots=True)
class CoinChain:
    """A coin's curated schedule state after an archive day: the newest effective snapshot and what was emitted."""
    day: date
    entry: Mapping
    evs: Mapping[str, Mapping]                  # event_id -> the last emitted dated row's event
    content: Mapping[str, tuple]
    latest: Mapping[str, str]                   # event id -> newest revision change
    seq: Mapping[str, int]                      # event_id -> next rev_seq
    alive: frozenset


def _content(ev: Mapping, change: str | None) -> tuple:
    return (ev.get("date"), ev.get("date_precision"), ev.get("end"), ev.get("source_published_on"),
            ev.get("checked_at"), supply.unlock_amount(ev), ev.get("recipient_label"), ev.get("source_url"), change)


def _day_ms(d: date) -> int:
    return timeline_supply.day_ms(d)


def _unlock_row(rows: _Rows, ctx: Context, cid: str, ev: Mapping, *, day: date, seq: int, change: str | None,
                tomb: bool) -> bool:
    """One version (or tombstone) of a curated unlock; False when its date does not parse."""
    rec = supply.unlock_record(cid, ev, size=None, revision=change, recorded_on=_REC)
    if rec is None:
        return False
    start = _ms(rec.start)
    end_raw = _ms(ev.get("end")) if ev.get("end") else start
    end = end_raw if end_raw is not None else start
    known = _day_ms(day) + DAY_MS                   # the end of the archive day first seen (frozen 4.3, C-3)
    ann = _ms(ev.get("source_published_on"))
    amount = supply.unlock_amount(ev)
    tok = um._dec(amount)
    code = ctx.code(cid)
    basis = (BASIS["announced"] if rec.announced_at else 0) | BASIS["scheduled"] | (
        BASIS["observed"] if rec.observed_at else 0)
    detail: tuple[bytes, ...] = ()
    if not tomb:
        tev = TimelineEvent(record=rec, date_basis=v1._basis(rec), draw_scale=None, title=None,
                            url=ev.get("source_url"), detail=EventDetail(recipient_label=ev.get("recipient_label")))
        detail = _segments(tev, start=start, known=known, ann=ann, end=end, unlock=True)
    rows.add(id=rec.id, start=start, end=end, known=known, ann=ann, kind="unlock", family="supply", coin=code,
             prec=ev["date_precision"], basis=basis, revised=change is not None, tokens=float(tok) if tok else math.nan,
             rev_seq=seq, tomb=tomb, tags=(code,), amount=amount, detail=detail,
             frag=_revision_frag(rev_seq=seq, change=change, removed=tomb, start=start, end=end, known=known,
                                 ann=ann), ukind=UKIND.get(ev.get("kind") or "", 0))
    return True


def build_unlock_day(src: Source, members: Mapping[str, bytes], prev: Mapping[str, CoinChain],
                     archived: frozenset, ctx: Context, deps: tuple, curated_ok: bool) -> PartitionColumns:
    """The rows first seen on this archive day: new and changed versions of each coin's dated unlocks (against the
    coin's previous effective snapshot) and tombstones for events that left the schedule (4.6)."""
    day = src.day
    man = unlock_revisions._coins(members.get("manifest.json", b"{}"))
    chain = dict(prev)
    rows = _Rows()
    effective_coins = []
    for cid in sorted(man) if curated_ok else ():
        raw = members.get(f"schedules/{cid}.json")
        entry = unlock_schedules.parse_bytes(raw)[0] if raw is not None else None
        snap = unlock_revisions.Snapshot(day, man.get(cid) or {}, entry)
        if not unlock_revisions.effective(snap):
            continue
        effective_coins.append(cid)
        p = chain.get(cid)
        if p is not None:
            gap = sum(1 for i in range(1, (day - p.day).days) if p.day + timedelta(days=i) not in archived)
            changes = unlock_revisions.newest_changes(unlock_revisions.diff(cid, dict(p.entry), entry, p.day, day,
                                                                             gap))
            latest = {**p.latest, **changes}
        else:
            latest = {}
        evs, content, seq, alive = dict(p.evs if p else {}), dict(p.content if p else {}), dict(
            p.seq if p else {}), set()
        for ev in entry.get("events") or []:
            if not isinstance(ev, dict) or "event_id" not in ev or not supply.dated_unlock(ev):
                continue
            eid = ev["event_id"]
            change = latest.get(f"{cid}:{eid}")
            key = _content(ev, change)
            was_alive = p is not None and eid in p.alive
            if was_alive and content.get(eid) == key:
                alive.add(eid)
                continue
            if _unlock_row(rows, ctx, cid, ev, day=day, seq=seq.get(eid, 0), change=change, tomb=False):
                seq[eid] = seq.get(eid, 0) + 1
                evs[eid], content[eid] = ev, key
                alive.add(eid)
        for eid in sorted((p.alive if p else frozenset()) - alive):
            _unlock_row(rows, ctx, cid, evs[eid], day=day, seq=seq.get(eid, 0),
                        change=latest.get(f"{cid}:{eid}"), tomb=True)
            seq[eid] = seq.get(eid, 0) + 1
            content.pop(eid, None)
        chain[cid] = CoinChain(day, entry, MappingProxyType(evs), MappingProxyType(content),
                               MappingProxyType(latest), MappingProxyType(seq), frozenset(alive))
    return rows.freeze(src.key, src.fp, deps, {"chain": MappingProxyType(chain), "day": day,
                                                "manifest": tuple(sorted(man)),
                                                "effective": frozenset(effective_coins)})


def _empty(src: Source, deps: tuple, extra: Mapping | None = None) -> PartitionColumns:
    return _Rows().freeze(src.key, src.fp, deps, extra)


# --- snapshot -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class SchedCov:
    """The newest effective schedule's coverage of one coin (Phase 06 `_coverage`), as `timeline._unlock_cov` reads
    it."""
    state: str
    covered_from: str | None
    covered_to: str | None


@dataclass(frozen=True, slots=True)
class UniverseView:
    """The coin list the snapshot was built with: `coins` in universe order; `memberships` duck-types the Phase 03
    narrative filter's input."""
    reason: str
    as_of: str | None
    coins: tuple
    memberships: object | None
    internal_success: Mapping[str, str | None]
    list_failure: tuple[str, str] | None


@dataclass(frozen=True, slots=True)
class Members:
    visible: Mapping[str, frozenset]
    unassigned: frozenset
    as_of: str | None


@dataclass(frozen=True, slots=True)
class LaneRuns:
    """One source's collection runs reduced once per build (`headlines.announcement_coverage`, and for the governance
    source `governance.vote_coverage` on runs in time order): only the source's state at `now` is left per request."""
    first_ok: str | None
    last_ok: str | None
    gaps: tuple[tuple[str, str], ...]           # successive successful runs further apart than the source's limit
    baseline: str | None
    span: str
    last_run_ok: bool | None                    # None without runs
    unavailable_since: str | None               # first failed run after the last successful one


def lane_runs(runs: Iterable[Mapping], limit: int | None, *, by_time: bool) -> LaneRuns:
    def t(ts: str) -> datetime:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    runs = sorted(runs, key=lambda r: t(r["at"])) if by_time else list(runs)
    oks = [r for r in runs if r.get("ok")]
    stamps = [t(r["at"]) for r in oks]
    gaps = tuple((a["at"], b["at"]) for (a, b), (ta, tb) in zip(zip(oks, oks[1:]), zip(stamps, stamps[1:]))
                 if limit is not None and (tb - ta).total_seconds() > limit)
    after = [r for r in runs if not r.get("ok") and (not oks or t(r["at"]) > stamps[-1])]
    return LaneRuns(first_ok=oks[0]["at"] if oks else None, last_ok=oks[-1]["at"] if oks else None, gaps=gaps,
                    baseline=next((r["at"] for r in oks if r.get("baseline")), None),
                    span="not-covered" if not oks else "baseline-only" if all(r.get("baseline") for r in oks)
                    else "covered", last_run_ok=bool(runs[-1].get("ok")) if runs else None,
                    unavailable_since=after[0]["at"] if after else None)


@dataclass(frozen=True, slots=True)
class CoverageInputs:
    """What the per-request coverage notes, lane health and counts are computed from (no I/O at request time)."""
    lanes: Mapping[str, LaneRuns]               # announcement and governance sources -> their reduced runs
    spaces: object | None                       # governance.SpaceMap, None when the map is unreadable
    sched: Mapping[str, SchedCov]               # coin id -> newest effective schedule coverage (newest manifest)
    headlines_ok: bool
    governance_ok: bool
    supply_ok: bool
    stale_after: Mapping[str, int | None]       # source id -> its staleness limit, seconds


@dataclass(frozen=True, slots=True)
class IndexSnapshot:
    gen: int
    built_at_ms: int
    index_as_of: str
    fingerprints: Mapping[str, tuple]
    partition_state: Mapping[str, tuple[str, str]]   # key -> (ok | stale | unreadable, reason)
    partitions: tuple[PartitionColumns, ...]
    id: tuple[str, ...]
    id_ord: np.ndarray
    id_rows: Mapping[str, tuple[int, ...]]
    logical_id: np.ndarray
    start_ms: np.ndarray
    end_ms: np.ndarray
    known_ms: np.ndarray
    ann_ms: np.ndarray
    kind: np.ndarray
    family: np.ndarray
    coin: np.ndarray
    prec: np.ndarray
    basis: np.ndarray
    iflags: np.ndarray
    tokens: np.ndarray
    rev_seq: np.ndarray
    ukind: np.ndarray
    superseded_ms: np.ndarray
    tombstone: np.ndarray
    tag_ptr: np.ndarray
    tag_coin: np.ndarray
    seg_part: np.ndarray
    seg_idx: np.ndarray
    live_size_pct: np.ndarray
    live_scale: np.ndarray
    supply_archive: timeline_supply.SupplyArchive
    supply: Mapping[int, timeline_supply.SupplyHistory]
    recorded: Mapping[int, tuple[np.ndarray, tuple[str, ...]]]   # coin -> its effective schedule days (end ms, day)
    short_pos: np.ndarray
    short_start_ms: np.ndarray
    short_prefix_max_end: np.ndarray
    long_pos: np.ndarray
    coins: tuple[str, ...]                      # coin dictionary: code -> coin id or "market-wide:<source id>"
    coin_order: np.ndarray                      # code -> position in lexicographic order of `coins`
    universe: UniverseView
    registry: Mapping[str, sources.SourceRow]
    coverage: CoverageInputs
    retention_cutoff_ms: int
    dictionaries: Mapping[str, tuple[str, ...]]
    ingest_anomalies: int
    # Per curated archive day, in day order: (known from, ms; coin id -> (archive day, its step-change rows)), the
    # input of `emission_segments` "as known on" (TT-43).
    steps: tuple[tuple[int, Mapping[str, tuple[str, tuple[Mapping, ...]]]], ...] = ()

    @property
    def n(self) -> int:
        return len(self.id)


_EMPTY_I64 = _ro(np.zeros(0, dtype=np.int64))


def _concat(parts: list[PartitionColumns], name: str, dtype) -> np.ndarray:
    arrs = [getattr(p, name) for p in parts if p.n]
    return np.concatenate(arrs).astype(dtype, copy=False) if arrs else np.zeros(0, dtype=dtype)


def _steps(unlock_parts: list[PartitionColumns]) -> tuple[tuple[int, Mapping], ...]:
    """Each archive day's step-change rows per coin (the coin's newest effective schedule up to that day)."""
    out = []
    for p in unlock_parts:
        per = {cid: (c.day.isoformat(), timeline_supply.step_changes((c.entry or {}).get("events")))
               for cid, c in p.extra["chain"].items()}
        out.append((_day_ms(p.extra["day"]) + DAY_MS,
                    MappingProxyType({cid: v for cid, v in per.items() if v[1]})))
    return tuple(out)


def _recorded(unlock_parts: list[PartitionColumns], ctx: Context) -> Mapping[int, tuple[np.ndarray, tuple[str, ...]]]:
    days: dict[int, list[date]] = {}
    for p in unlock_parts:
        for cid in sorted(p.extra["effective"]):
            days.setdefault(ctx.coins[cid], []).append(p.extra["day"])
    return MappingProxyType({c: (_ro(np.array([_day_ms(d) + DAY_MS for d in ds], dtype=np.int64)),
                                 tuple(d.isoformat() for d in ds)) for c, ds in days.items()})


def assemble(parts: list[PartitionColumns], *, gen: int, now: datetime, ctx: Context,
             states: Mapping[str, tuple[str, str]], universe: UniverseView, coverage: CoverageInputs,
             supply_archive: timeline_supply.SupplyArchive, supply_hist: Mapping[int, timeline_supply.SupplyHistory],
             recorded: Mapping, fingerprints: Mapping[str, tuple], split_ms: int = SHORT_MS,
             steps: tuple = ()) -> IndexSnapshot:
    """Concatenate, sort, resolve revisions, size live unlocks and index intervals (4.3, 4.5, 4.6)."""
    rows = [p for p in parts if p.n]
    ids = tuple(i for p in rows for i in p.id)
    n = len(ids)
    start = _concat(rows, "start_ms", np.int64)
    rev_seq = _concat(rows, "rev_seq", np.uint16)
    uniq = sorted(set(ids))
    rank = {s: i for i, s in enumerate(uniq)}
    id_ord_raw = np.fromiter((rank[i] for i in ids), dtype=np.int32, count=n)
    order = np.lexsort((rev_seq, id_ord_raw, start)) if n else np.zeros(0, dtype=np.int64)
    seg_part = np.concatenate([np.full(p.n, i, dtype=np.uint16) for i, p in enumerate(parts) if p.n]) if n else \
        np.zeros(0, dtype=np.uint16)
    seg_idx = np.concatenate([np.arange(p.n, dtype=np.int32) for p in rows]) if n else np.zeros(0, dtype=np.int32)
    take = lambda a: _ro(a[order])     # noqa: E731
    cols = {name: take(_concat(rows, name, dt)) for name, dt in (
        ("end_ms", np.int64), ("known_ms", np.int64), ("ann_ms", np.int64), ("kind", np.uint8),
        ("family", np.uint8), ("coin", np.uint16), ("prec", np.uint8), ("basis", np.uint8), ("iflags", np.uint8),
        ("tokens", np.float64), ("tombstone", bool), ("ukind", np.uint8))}
    start, rev_seq, id_ord = take(start), take(rev_seq), take(id_ord_raw)
    sid = tuple(ids[i] for i in order)
    # tags: re-gather in the sorted order
    lens = np.concatenate([np.diff(p.tag_ptr) for p in rows]) if n else np.zeros(0, dtype=np.int64)
    flat = np.concatenate([p.tag_coin for p in rows]) if n else np.zeros(0, dtype=np.uint16)
    offs = np.concatenate([[0], np.cumsum(lens)]).astype(np.int64)
    so = lens[order]
    tag_ptr = np.zeros(n + 1, dtype=np.int32)
    tag_ptr[1:] = np.cumsum(so)
    idx = np.concatenate([np.arange(offs[i], offs[i] + lens[i]) for i in order]) if n else np.zeros(0, np.int64)
    tag_coin = flat[idx.astype(np.int64)] if len(idx) else np.zeros(0, dtype=np.uint16)

    logical = id_ord.astype(np.uint32)
    sup = np.full(n, INT64_MAX, dtype=np.int64)
    if n:
        o = np.lexsort((rev_seq, cols["known_ms"], logical))
        same = logical[o][1:] == logical[o][:-1]
        sup_sorted = np.full(n, INT64_MAX, dtype=np.int64)
        sup_sorted[:-1][same] = cols["known_ms"][o][1:][same]
        sup[o] = sup_sorted
    id_rows: dict[str, list[int]] = {}
    for pos in np.lexsort((rev_seq, id_ord)) if n else ():
        id_rows.setdefault(sid[pos], []).append(int(pos))

    span = cols["end_ms"].astype(np.float64) - start.astype(np.float64)
    short = np.flatnonzero(span <= split_ms).astype(np.int32)
    long_ = np.flatnonzero(span > split_ms).astype(np.int32)
    s_start = start[short]
    s_pmax = np.maximum.accumulate(cols["end_ms"][short]) if len(short) else _EMPTY_I64

    now_ms = timeline_supply.now_ms(now)
    live_size, live_scale = timeline_supply.sizes(supply_archive, supply_hist, cols["coin"], cols["tokens"], now_ms,
                                                  live=True)
    is_unlock = cols["kind"] == _KIND["unlock"]
    live_size[~is_unlock] = np.nan
    live_scale[~is_unlock] = np.nan
    coin_order = np.empty(len(ctx.coin_list), dtype=np.int32)
    coin_order[np.argsort(np.array(ctx.coin_list, dtype=object))] = np.arange(len(ctx.coin_list), dtype=np.int32)
    newest = max((fp[2] for fps in fingerprints.values() for fp in _flat_fps(fps)
                  if len(fp) >= 3 and isinstance(fp[2], int)), default=0)
    return IndexSnapshot(
        gen=gen, built_at_ms=now_ms, index_as_of=iso_ms(newest // 1_000_000) if newest else iso_ms(0),
        fingerprints=MappingProxyType(dict(fingerprints)), partition_state=MappingProxyType(dict(states)),
        partitions=tuple(parts), id=sid, id_ord=id_ord, id_rows=MappingProxyType({k: tuple(v) for k, v in
                                                                                    id_rows.items()}),
        logical_id=_ro(logical), start_ms=start, superseded_ms=_ro(sup), rev_seq=rev_seq,
        tag_ptr=_ro(tag_ptr), tag_coin=_ro(tag_coin), seg_part=take(seg_part), seg_idx=take(seg_idx),
        live_size_pct=_ro(live_size), live_scale=_ro(live_scale), supply_archive=supply_archive,
        supply=supply_hist, recorded=recorded, short_pos=_ro(short), short_start_ms=_ro(s_start),
        short_prefix_max_end=_ro(s_pmax), long_pos=_ro(long_), coins=tuple(ctx.coin_list),
        coin_order=_ro(coin_order), universe=universe, registry=MappingProxyType(dict(ctx.rows)), coverage=coverage,
        retention_cutoff_ms=now_ms - headline_store.KEEP_DAYS * DAY_MS,
        dictionaries=MappingProxyType({"kind": KINDS, "family": FAMILIES, "prec": PRECS}),
        ingest_anomalies=sum(p.anomalies for p in parts), steps=steps, **cols)


def _flat_fps(fp: tuple) -> Iterable[tuple]:
    """A partition's file fingerprints: one tuple, or a tuple of them (a folder)."""
    if fp and isinstance(fp[0], tuple):
        return fp
    return (fp,) if fp else ()


# --- status overlay ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class StatusOverlay:
    """The `_status/*.json` run records, read by the writer and replaced by one assignment when a file changes;
    never part of the index. Reasons are already reduced to closed codes."""
    fp: tuple
    docs: Mapping[str, tuple[str | None, str | None, str | None]]   # source id -> (last success, since, reason code)


def read_status(files: Iterable[tuple[str, Path]], fp: tuple) -> StatusOverlay:
    docs = {}
    for rel, p in files:
        try:
            doc = json.loads(read_bytes(p))
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict):
            docs[Path(rel).stem] = (doc.get("last_success_at"), doc.get("unavailable_since"),
                                    sources._reason_code(doc.get("reason")))
    return StatusOverlay(fp, MappingProxyType(docs))


# --- the manager ------------------------------------------------------------------------------------------------------

def _utc_today(now: datetime) -> date:
    return now.astimezone(timezone.utc).date()


def _scan(folder: Path, pattern: re.Pattern | None = None, dirs: bool = False) -> list[tuple[str, Path]]:
    try:
        with os.scandir(folder) as it:
            return sorted((e.name, Path(e.path)) for e in it
                          if (e.is_dir() if dirs else e.is_file()) and (pattern is None or pattern.fullmatch(e.name)))
    except (FileNotFoundError, NotADirectoryError):
        return []


def _day_members(folder: Path) -> list[tuple[str, Path]]:
    """A day folder's members (runs and staging excluded), relative posix paths."""
    out, todo = [], [(folder, "")]
    while todo:
        f, prefix = todo.pop()
        try:
            with os.scandir(f) as it:
                for e in it:
                    rel = prefix + e.name
                    if e.is_dir():
                        if rel not in (supply_archive.RUNS, supply_archive.STAGING):
                            todo.append((Path(e.path), rel + "/"))
                    elif e.is_file():
                        out.append((rel, Path(e.path)))
        except (FileNotFoundError, NotADirectoryError):
            continue
    return sorted(out)


class IndexManager:
    """The single writer. `current` and `status` are read by handlers with no lock; everything else is writer
    state. `refresh()` runs on the writer thread (or synchronously in tests)."""

    def __init__(self, *, now: Callable[[], datetime] | None = None,
                 monotonic: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        self.current: IndexSnapshot | None = None
        self.status: StatusOverlay | None = None
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._monotonic = monotonic
        self._sleep = sleep
        self._gen = 0
        self._ctx = Context(coins={}, coin_list=[])
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._start_lock = threading.Lock()
        self._waiters: list[tuple[asyncio.AbstractEventLoop, asyncio.Future]] = []
        self._waiters_lock = threading.Lock()
        self._last_check = -math.inf
        self._last_hot = -math.inf
        self._good: dict[str, PartitionColumns] = {}
        self._bad_since: dict[str, str] = {}
        self._read_at: dict[str, int] = {}
        self._files: dict[str, tuple[tuple[str, Path], ...]] = {}     # cold day folders: listed once
        self.builds = 0
        self.key: tuple[str, ...] = ()                                  # the data root this manager serves
        self._closed = False

    # -- readers' side --------------------------------------------------------------------------------------------

    def poke(self) -> None:
        """Schedule a check on the writer thread when `CHECK_EVERY_S` has passed since the last one; returns at
        once."""
        if self._monotonic() - self._last_check >= CHECK_EVERY_S:
            self._last_check = self._monotonic()
            self._wake.set()

    def prewarm(self) -> None:
        """Start the writer thread once; it builds snapshot 1, then checks every `CHECK_EVERY_S` and on pokes."""
        with self._start_lock:
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="timeline-index", daemon=True)
                self._thread.start()

    async def ready(self) -> IndexSnapshot:
        """The current snapshot; before snapshot 1 every caller awaits the one shared build (single flight)."""
        snap = self.current
        if snap is not None:
            return snap
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        with self._waiters_lock:
            if self.current is None:
                self._waiters.append((loop, fut))
            else:
                fut.set_result(None)
        self.prewarm()
        await fut
        return self.current

    def _publish(self, snap: IndexSnapshot) -> None:
        with self._waiters_lock:
            self.current = snap
            waiters, self._waiters = self._waiters, []
        for loop, fut in waiters:
            loop.call_soon_threadsafe(lambda f=fut: f.done() or f.set_result(None))

    # -- writer -----------------------------------------------------------------------------------------------------

    def _run(self) -> None:
        while not self._closed:
            try:
                self.refresh()
            except Exception:              # noqa: BLE001 - the writer never dies; readers keep the last snapshot
                log.exception("timeline index: refresh failed")
                if self.current is None:
                    self._sleep(1.0)
                    continue
            # Idle, the writer still checks every `CHECK_EVERY_S`; a reader's poke can start the check sooner. Without
            # the timeout the first request after an idle spell would be served from the check before it.
            self._wake.wait(timeout=CHECK_EVERY_S)
            self._wake.clear()

    def close(self) -> None:
        """Stop the writer thread after its current step (a replaced manager; process shutdown)."""
        self._closed = True
        self._wake.set()

    def discover(self) -> dict[str, Source]:
        """The check (4.4 step 2): list the watched folders, stat today's and the hot files and the fixed files.
        A cold day folder already fingerprinted is listed only."""
        now = self._now()
        today = _utc_today(now)
        month = today.strftime("%Y-%m")
        prev = self.current.fingerprints if self.current is not None else {}
        out: dict[str, Source] = {}

        def add(key: str, kind: str, files: list[tuple[str, Path]], hot: bool, day: date | None = None,
                reuse: bool = False) -> None:
            if not files:
                return
            fp = prev[key] if reuse and key in prev else tuple(fingerprint(p, rel) for rel, p in files)
            out[key] = Source(key, kind, tuple(files), fp, hot, day)

        for rel, p, kind in ((sources.path().name, sources.path(), "registry"),
                             (governance.path().name, governance.path(), "gov")):
            if p.exists():
                add({"registry": "registry", "gov": "gov-spaces"}[kind], kind, [(rel, p)], False)
        ident_files: list[tuple[str, Path]] = []
        if identity.path().exists():
            ident_files.append((identity.path().name, identity.path()))
        ov_ident = ov.approved_path(ov.PAIR_IDENTITY)
        if ov_ident.exists():
            ident_files.append((ov.PAIR_IDENTITY, ov_ident))
        if ident_files:
            add("identity", "identity", ident_files, False)
        uni = [(p.name, p) for p in universe_data_files() if p.exists()]
        out["universe"] = Source("universe", "universe", tuple(uni),
                                 tuple(fingerprint(p, rel) for rel, p in uni) + (("date", today.isoformat()),),
                                 False, today)
        hroot = headline_store.root()
        for name, p in _scan(hroot, MONTH_FILE):
            m = MONTH_FILE.fullmatch(name).group(1)
            add(f"headlines:{m}", "headlines", [(name, p)], m == month)
        runs = [(f"runs/{n}", p) for n, p in _scan(hroot / "runs") if n.endswith(".json")]
        if runs:
            add("headline-runs", "runs", runs, True)
        aroot = supply_archive.archive_root()
        for source, kind in ((unlock_revisions.CURATED, "unlocks"), (um.SUPPLY_SOURCE, "supply")):
            for name, folder in _scan(aroot / source, supply_archive.DATE_RE, dirs=True):
                d = date.fromisoformat(name)
                key = f"{kind}:{name}" if kind == "unlocks" else f"supply-inputs:{name}"
                cold_known = d < today and key in prev and key in self._files
                if cold_known:                       # a past day never changes (first write wins): listed only
                    out[key] = Source(key, kind, self._files[key], prev[key], False, d)
                    continue
                members = _day_members(folder)
                if kind == "supply":
                    members = [(r, p) for r, p in members if r == "supply_inputs.json"]
                if members:
                    self._files[key] = tuple(members)
                    add(key, kind, members, d >= today, d)
        return out

    def _status_files(self) -> list[tuple[str, Path]]:
        return [(n, p) for n, p in _scan(cache.cache_root() / "pair_trading" / "_status") if n.endswith(".json")]

    def check_status(self) -> None:
        files = self._status_files()
        fp = tuple(fingerprint(p, rel) for rel, p in files)
        if self.status is None or self.status.fp != fp:
            self.status = read_status(files, fp)

    def refresh(self, *, force: bool = False) -> bool:
        """One check; rebuild and publish when something changed (debounced when only hot inputs did). Returns True
        when a snapshot was published. Never blocks: a refresh already running makes this a no-op."""
        if not self._lock.acquire(blocking=False):
            return False
        try:
            self._last_check = self._monotonic()
            self.check_status()
            found = self.discover()
            snap = self.current
            if snap is not None and not force:
                old = snap.fingerprints
                moved = {k for k in found if old.get(k) != found[k].fp} | (set(old) - set(found))
                retry = {k for k, (st, _) in snap.partition_state.items() if st != "ok" and k in found}
                if not moved and not retry:
                    return False
                cold = any(k not in old or k not in found or not found[k].hot for k in moved)
                if not cold:                      # hot-only changes and retries of unreadable files are debounced
                    if self._monotonic() - self._last_hot < HOT_DEBOUNCE_S:
                        return False
                    self._last_hot = self._monotonic()
            self._build(found)
            return True
        finally:
            self._lock.release()

    def _read(self, src: Source) -> dict[str, bytes]:
        return {rel: read_bytes(p, self._sleep) for rel, p in src.files}

    def _build(self, found: dict[str, Source]) -> None:
        t0 = time.perf_counter()
        now = self._now()
        now_ms = timeline_supply.now_ms(now)
        ctx = self._ctx
        states: dict[str, tuple[str, str]] = {}
        parts: dict[str, PartitionColumns] = {}

        def build(src: Source, deps: tuple, fn: Callable[[], PartitionColumns]) -> PartitionColumns | None:
            """A partition from cache when its files and inputs are unchanged; else built. A failed read keeps the
            last good copy (`stale`, with its reason) or none (`unreadable`); it never fails the build."""
            hit = self._good.get(src.key)
            if hit is not None and hit.fp == src.fp and hit.deps == deps:
                states[src.key] = ("ok", "")
                parts[src.key] = hit
                return hit
            try:
                part = fn()
            except (OSError, ValueError, KeyError, TypeError) as exc:
                since = self._bad_since.setdefault(src.key, iso_ms(now_ms))
                log.warning("timeline index: %s unreadable (%s)", src.key, type(exc).__name__)
                if hit is not None:
                    states[src.key] = ("stale", f"file unreadable since {since}; showing the version read at "
                                                f"{iso_ms(self._read_at.get(src.key, 0))}")
                    parts[src.key] = hit
                    return hit
                states[src.key] = ("unreadable", f"file unreadable since {since}")
                return None
            self._bad_since.pop(src.key, None)
            self._read_at[src.key] = now_ms
            states[src.key] = ("ok", "")
            parts[src.key] = self._good[src.key] = part
            return part

        def one(src: Source) -> bytes:
            return read_bytes(src.files[0][1], self._sleep)

        reg_src = found.get("registry")
        reg = build(reg_src, (), lambda: _empty(reg_src, (), {"rows": MappingProxyType(
            _registry_rows(one(reg_src)))})) if reg_src else None
        rows: Mapping[str, sources.SourceRow] = reg.extra["rows"] if reg is not None else MappingProxyType({})
        ctx.rows = rows
        reg_fp = reg_src.fp if reg_src else ()
        id_src = found.get("identity")
        ident = build(id_src, (reg_fp,), lambda: _empty(id_src, (reg_fp,), {"reg": identity._validate(
            json.loads(one(id_src).decode("utf-8")), dict(rows))})) if id_src else None
        gov_src = found.get("gov-spaces")
        gov = build(gov_src, (), lambda: _empty(gov_src, (), {"spaces": governance.spaces_from(
            json.loads(one(gov_src).decode("utf-8")))})) if gov_src else None
        spaces = gov.extra["spaces"] if gov is not None else None
        ctx.owner = {s.space_id: cid for cid, rs in (spaces.rows.items() if spaces else ()) for s in rs
                     if s.status == "verified"}
        uni = found["universe"]
        uview = build(uni, (), lambda: _empty(uni, (), {"view": _universe_view(uni.day)}))
        gov_fp = gov_src.fp if gov_src else ()
        for key in sorted(k for k in found if k.startswith("headlines:")):
            src = found[key]
            build(src, (gov_fp,), lambda src=src: build_headlines(src, one(src), ctx, (gov_fp,)))
        runs_src = found.get("headline-runs")
        runs = build(runs_src, (), lambda: _empty(runs_src, (), {"runs": MappingProxyType({
            Path(rel).stem: _frozen(list((json.loads(raw) or {}).get("runs", [])))
            for rel, raw in self._read(runs_src).items()})})) if runs_src else None
        curated_ok = sources.permits(unlock_revisions.CURATED, "display", dict(rows))
        archived = frozenset(found[k].day for k in found if k.startswith("unlocks:"))
        chain: Mapping[str, CoinChain] = MappingProxyType({})
        prev_part: PartitionColumns | None = None
        unlock_parts: list[PartitionColumns] = []
        for key in sorted(k for k in found if k.startswith("unlocks:")):
            src = found[key]
            deps = (reg_fp, id(prev_part) if prev_part is not None else 0)
            part = build(src, deps, lambda src=src, chain=chain, deps=deps: build_unlock_day(
                src, self._read(src), chain, archived, ctx, deps, curated_ok))
            if part is not None:
                chain = part.extra["chain"]
                prev_part = part
                unlock_parts.append(part)
        supply_days = []
        for key in sorted(k for k in found if k.startswith("supply-inputs:")):
            src = found[key]
            part = build(src, (), lambda src=src: _empty(src, (), {"supply": timeline_supply.decode_day(
                src.day, one(src))}))
            if part is not None:
                supply_days.append(part.extra["supply"])
        for k in list(self._good):                          # partitions whose files are gone
            if k not in found:
                del self._good[k]
                self._bad_since.pop(k, None)
                self._read_at.pop(k, None)

        sup_ok = sources.permits(um.SUPPLY_SOURCE, "display", dict(rows))
        reg_obj = ident.extra["reg"] if ident is not None else None
        unlock_coins = sorted({cid for p in unlock_parts for cid in p.extra["chain"]})
        rules: dict[str, tuple[int, str]] = {}
        for cid in unlock_coins:
            if not sup_ok:
                rules[cid] = (timeline_supply.RULE_NOT_APPROVED,
                              f"supply input source {um.SUPPLY_SOURCE} not approved")
            elif reg_obj is not None and _redenominated(cid, reg_obj):
                rules[cid] = (timeline_supply.RULE_REDENOM, um.REDENOM)
        stale = rows[um.SUPPLY_SOURCE].stale_after_seconds if um.SUPPLY_SOURCE in rows else None
        archive, hist = timeline_supply.build(supply_days, {ctx.code(c): c for c in unlock_coins}, rules, stale)
        sched: dict[str, SchedCov] = {}
        if unlock_parts:
            newest = unlock_parts[-1]
            for cid in newest.extra["manifest"]:
                c = newest.extra["chain"].get(cid)
                used = unlock_revisions.Snapshot(c.day, MappingProxyType({}), dict(c.entry)) if c is not None else None
                cov = supply.coverage_of(used, curated_ok)
                sched[cid] = SchedCov(cov.state, cov.covered_from, cov.covered_to)
        bad = lambda prefix: any(states.get(k, ("ok",))[0] != "ok" for k in found if k.startswith(prefix))  # noqa: E731
        run_docs = runs.extra["runs"] if runs is not None else {}
        lanes = {sid: lane_runs(run_docs.get(sid, ()), rows[sid].stale_after_seconds if sid in rows else None,
                                by_time=sid == governance.SOURCE_ID)
                 for sid in dict.fromkeys((*headlines.HEADLINE_SOURCES, governance.SOURCE_ID))}
        coverage = CoverageInputs(
            lanes=MappingProxyType(lanes), spaces=spaces,
            sched=MappingProxyType(sched), headlines_ok=not bad("headlines"),
            governance_ok=not bad("headlines") and spaces is not None and not bad("gov-spaces"),
            supply_ok=not bad("unlocks") and not bad("identity"),
            stale_after=MappingProxyType({sid: r.stale_after_seconds for sid, r in rows.items()}))
        view = uview.extra["view"] if uview is not None else _EMPTY_VIEW
        order = sorted(parts, key=_part_order)
        self._gen += 1
        self.builds += 1
        snap = assemble([parts[k] for k in order], gen=self._gen, now=now, ctx=ctx, states=states, universe=view,
                        coverage=coverage, supply_archive=archive, supply_hist=hist,
                        recorded=_recorded(unlock_parts, ctx), fingerprints={k: s.fp for k, s in found.items()},
                        steps=_steps(unlock_parts))
        log.info("timeline index: generation %d published in %.3f s (%d rows, %d ingest anomalies)", snap.gen,
                 time.perf_counter() - t0, snap.n, snap.ingest_anomalies)
        self._publish(snap)


def _part_order(key: str) -> tuple[int, str]:
    for i, prefix in enumerate(("registry", "identity", "gov-spaces", "universe", "headline-runs", "headlines:",
                                "unlocks:", "supply-inputs:")):
        if key.startswith(prefix):
            return i, key
    return 99, key


def _registry_rows(raw: bytes) -> dict[str, sources.SourceRow]:
    """The source registry from bytes read once, checked row by row as `sources.load` does."""
    doc = json.loads(raw.decode("utf-8"))
    out: dict[str, sources.SourceRow] = {}
    for i, raw in enumerate(doc.get("sources") or []):
        row = sources._check(raw, i)
        if row.id in out:
            raise ValueError(f"sources: duplicate id {row.id!r}")
        out[row.id] = row
    return out


def _redenominated(coin_id: str, reg) -> bool:
    """Phase 06's redenomination rule (`unlock_measures._redenominated_without_ratio`) on a registry read once."""
    coin = identity.entry(coin_id, reg)
    return coin is not None and any(r.change == "redenomination" and r.ratio is None for r in coin.lineage)


def universe_data_files() -> tuple[Path, ...]:
    """The files the coin list is built from (`universe._marks`): snapshot store, list config, eligibility config,
    narratives file."""
    from api.analytics.attention import discovery, narratives
    from api.analytics.attention import universe as attention_universe
    from api.data.attention import universe_store
    return (universe_store._path(), attention_universe.UNIVERSE_PATH, discovery.CONFIG_PATH,
            narratives.NARRATIVES_PATH)


def _universe_view(today: date) -> UniverseView:
    pu = universe_data.load(today)
    nm = pu.memberships
    members = None if nm is None else Members(
        visible=MappingProxyType({k: frozenset(v) for k, v in nm.visible.items()}),
        unassigned=frozenset(nm.unassigned), as_of=nm.as_of)
    return UniverseView(reason=pu.reason, as_of=pu.as_of, coins=tuple(pu.coins), memberships=members,
                        internal_success=MappingProxyType(universe_data.internal_success(pu)),
                        list_failure=universe_data.list_failure(today))


_EMPTY_VIEW = UniverseView(reason="missing", as_of=None, coins=(), memberships=None,
                           internal_success=MappingProxyType({}), list_failure=None)

_MANAGER: IndexManager | None = None
_MANAGER_LOCK = threading.Lock()


def data_key() -> tuple[str, ...]:
    """Where the inputs live (string lookups only, no I/O): the cache root, registries and approved pair overlay."""
    return (str(cache.cache_root()), str(sources.path()), str(identity.path()),
            str(ov.approved_path(ov.PAIR_IDENTITY)), str(governance.path()))


def manager() -> IndexManager:
    """The process's one manager (one uvicorn worker, one snapshot per process). A manager serves one data root: when
    the root or a registry path changes (tests, a re-pointed process), a new manager starts from nothing."""
    global _MANAGER
    key = data_key()
    with _MANAGER_LOCK:
        if _MANAGER is None or _MANAGER.key != key:
            if _MANAGER is not None:
                _MANAGER.close()
            _MANAGER = IndexManager()
            _MANAGER.key = key
        return _MANAGER


def reset_manager(m: IndexManager | None = None) -> IndexManager | None:
    """Replace the process manager (tests and a changed data root); the old one's writer is stopped and the old
    manager returned."""
    global _MANAGER
    if m is not None and not m.key:
        m.key = data_key()
    with _MANAGER_LOCK:
        old, _MANAGER = _MANAGER, m
    if old is not None and old is not m:
        old.close()
    return old
