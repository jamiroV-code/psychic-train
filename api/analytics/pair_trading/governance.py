"""Governance votes for the Timeline (Phase 07; contracts REF 11.2, 11.4; CR-P07-3, owner Q8 09-12-26).

No adapter, store or provider call of its own: votes are read from the Phase 05b stored Snapshot items
(`headline_store`, lane `protocol`, source `snapshot-governance`, metadata only) through the reviewed coin-to-space
map `governance_spaces.json`. A coin with no verified map row has "no governance source for this coin", a stated
condition; its items are never turned into votes. The proposal title and the source's state word are shown
verbatim; no outcome is derived from them.
"""
from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import api.data.pair_trading as pair_trading_data
from api.data.pair_trading import headline_store, sources
from api.models.pair_trading.common import Provenance
from api.models.pair_trading.events import EventRecord
from api.models.pair_trading.headlines import CoverageGap, LaneCoverage

ENV = "PAIR_TRADING_GOVERNANCE_SPACES_PATH"
DEFAULT_PATH = Path(pair_trading_data.__file__).resolve().parent / "governance_spaces.json"
SOURCE_ID = "snapshot-governance"
NO_SOURCE = "no governance source for this coin"
ROW_STATUS = ("verified", "unverified", "none")
METHODS = ("project-docs", "project-site", "governance-forum", "owner-check")


class SpaceMapError(ValueError):
    """The map file is malformed; the message names the coin."""


@dataclass(frozen=True)
class Space:
    coin_id: str
    space_id: str
    status: str
    evidence: dict
    valid_from: str | None
    valid_to: str | None
    note: str


@dataclass(frozen=True)
class SpaceMap:
    as_of: str | None
    status: str
    rows: dict[str, tuple[Space, ...]]


def path() -> Path:
    raw = os.environ.get(ENV)
    return Path(raw) if raw else DEFAULT_PATH


def _space(coin_id: str, raw) -> Space:
    if not isinstance(raw, dict):
        raise SpaceMapError(f"governance space map row for {coin_id} is not an object")
    sid, status, ev = raw.get("space_id"), raw.get("status"), raw.get("evidence")
    if not isinstance(sid, str) or not sid.strip():
        raise SpaceMapError(f"governance space map row for {coin_id} has no space_id")
    if status not in ROW_STATUS:
        raise SpaceMapError(f"governance space map row for {coin_id} has status {status!r}")
    if (not isinstance(ev, dict) or ev.get("method") not in METHODS or not ev.get("ref")
            or not ev.get("checked_at")):
        raise SpaceMapError(f"governance space map row for {coin_id} has no complete evidence")
    return Space(coin_id=coin_id, space_id=sid.strip().lower(), status=status, evidence=dict(ev),
                 valid_from=raw.get("valid_from"), valid_to=raw.get("valid_to"), note=str(raw.get("note") or ""))


def load_spaces(p: Path | None = None) -> SpaceMap:
    return spaces_from(json.loads((p or path()).read_text(encoding="utf-8")))


def spaces_from(doc) -> SpaceMap:
    """Pure parser (PVL PV-1): the parsed map file to a `SpaceMap`; `SpaceMapError` names the defect."""
    if not isinstance(doc, dict) or doc.get("status") not in ("proposed", "reviewed") \
            or not isinstance(doc.get("spaces"), dict):
        raise SpaceMapError("governance space map needs status proposed|reviewed and a spaces object")
    rows: dict[str, tuple[Space, ...]] = {}
    owner: dict[str, str] = {}
    for coin_id, raw_rows in doc["spaces"].items():
        if not isinstance(raw_rows, list):
            raise SpaceMapError(f"governance space map entry for {coin_id} is not a list")
        spaces = tuple(_space(coin_id, r) for r in raw_rows)
        for s in spaces:
            if owner.get(s.space_id, coin_id) != coin_id:
                raise SpaceMapError(f"space {s.space_id} is mapped to both {owner[s.space_id]} and {coin_id}")
            owner[s.space_id] = coin_id
        rows[coin_id] = spaces
    return SpaceMap(as_of=doc.get("as_of"), status=doc["status"], rows=rows)


def space_for(coin_id: str, m: SpaceMap | None = None) -> list[Space]:
    """Verified spaces only; an unverified or missing row yields none."""
    m = m or load_spaces()
    return [s for s in m.rows.get(coin_id, ()) if s.status == "verified"]


def governance_state(coin_id: str, m: SpaceMap | None = None) -> str:
    """A `ValueState`: `ok` with a verified space, `identity-unverified` with unverified rows only, `not-covered`
    otherwise (no governance source for this coin)."""
    m = m or load_spaces()
    rows = m.rows.get(coin_id, ())
    if any(s.status == "verified" for s in rows):
        return "ok"
    if any(s.status == "unverified" for s in rows):
        return "identity-unverified"
    return "not-covered"


def _t(ts: str) -> datetime:
    t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _bound(ts: str, *, end: bool) -> datetime:
    """A date bound covers its whole day; a date-time bound is exact."""
    t = _t(ts)
    return t + timedelta(days=1) - timedelta(seconds=1) if end and len(ts) == 10 else t


def _space_owner(coin_ids, m: SpaceMap) -> dict[str, str]:
    return {s.space_id: cid for cid in coin_ids for s in space_for(cid, m)}


def vote_space(it: Mapping) -> str | None:
    """Pure mapper: the Snapshot space of a stored proposal item (its source tag), None when it is not a dated
    Snapshot proposal (another source, or no period)."""
    if it.get("publisher_id") != SOURCE_ID or not it.get("starts_at") or not it.get("ends_at"):
        return None
    return next((str(t.get("matched_text") or "").strip().lower() for t in it.get("coins") or []
                 if t.get("rule") == "source-tag"), None)


def vote_record(it: Mapping, coin: str) -> EventRecord:
    """Pure mapper (PVL PV-1): a stored Snapshot proposal of `coin`'s verified space to its Timeline record.
    `vote_events` and the Timetable v2 read model both build their records here."""
    return EventRecord(
        id=it["id"], kind="governance-vote", coin_id=coin, date_precision="instant", start=it["starts_at"],
        end=it["ends_at"], announced_at=it["published_at"], scheduled_for=it["starts_at"],
        observed_at=it["ends_at"] if it.get("source_state") == "closed" else None, size=None,
        size_measure=None, revision=None,
        prov=Provenance(source_id=SOURCE_ID, source_label=it.get("publisher_label") or "Snapshot",
                        observed_at=it["published_at"], fetched_at=it.get("first_seen_at")))


def vote_events(coin_ids, start: str, end: str, *, m: SpaceMap | None = None) -> list[EventRecord]:
    """One record per stored Snapshot proposal of a verified space whose open period overlaps `[start, end]` by any
    part. `id` == the stored item id (title and link are looked up by it). `observed_at` = period end once the
    source states the vote `closed`. The store keeps the first-seen period of a proposal (Phase 05b), so a period
    that moved later is shown as stored, never twice."""
    owner = _space_owner(coin_ids, m or load_spaces())
    lo, hi = _bound(start, end=False), _bound(end, end=True)
    out = []
    for it in headline_store.read(lane="protocol"):
        space = vote_space(it)
        coin = owner.get(space or "") if space is not None else None
        if coin is None or _t(it["starts_at"]) > hi or _t(it["ends_at"]) < lo:
            continue
        out.append(vote_record(it, coin))
    return sorted(out, key=lambda r: (r.start, r.id))


def _runs() -> tuple[list[dict], list[dict]]:
    runs = sorted(headline_store.runs(SOURCE_ID), key=lambda r: _t(r["at"]))
    return runs, [r for r in runs if r.get("ok")]


def unavailable_since() -> str | None:
    """Time of the first failed run after the last successful one (None while the last run succeeded)."""
    runs, oks = _runs()
    after = [r for r in runs if not r.get("ok") and (not oks or _t(r["at"]) > _t(oks[-1]["at"]))]
    return after[0]["at"] if after else None


def vote_coverage(coin_ids, *, now: datetime | None = None, m: SpaceMap | None = None) -> dict[str, LaneCoverage]:
    """REF 11.4 shape per coin with a verified space. Covered span: from the later of the first successful run and
    the 05b retention start (90 days) to the last successful run; gaps between successful runs longer than the
    source's staleness threshold. A coin with no verified space is absent: "no governance source for this coin"."""
    now = now or datetime.now(timezone.utc)
    m = m or load_spaces()
    runs, oks = _runs()
    limit = getattr(sources.load().get(SOURCE_ID), "stale_after_seconds", None)
    gaps = [CoverageGap(start=a["at"], end=b["at"]) for a, b in zip(oks, oks[1:])
            if limit is not None and (_t(b["at"]) - _t(a["at"])).total_seconds() > limit]
    if not oks:
        state, first = "not-collected-yet", None
    else:
        state = "unavailable" if not runs[-1].get("ok") else "ok"
        first = _iso(max(_t(oks[0]["at"]), now - timedelta(days=headline_store.KEEP_DAYS)))
    return {cid: LaneCoverage(source_id=SOURCE_ID, state=state, first_collected_at=first,
                              last_collected_at=oks[-1]["at"] if oks else None, gaps=gaps,
                              span="covered" if oks else "not-covered")
            for cid in coin_ids if space_for(cid, m)}
