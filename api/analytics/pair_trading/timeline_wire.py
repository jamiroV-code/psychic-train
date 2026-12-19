"""Timetable v2 Slice 1a wire layer (slice spec 4.8, 4.9): the per-request projection of the stub columns, the v1
rows and coverage notes without their events, event detail assembled from the pre-encoded segments, and the
`orjson` encoder. Everything reads one pinned `IndexSnapshot` and the `StatusOverlay`; nothing reads a file, parses
JSON or builds a model per event.
"""
from __future__ import annotations

import contextlib
import operator
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import numpy as np
import orjson

from api.analytics.chart_health import chart_health_for_status
from api.analytics.pair_trading import (governance, headlines, timeline_footprint, timeline_select, timeline_study,
                                        timeline_supply)
from api.analytics.pair_trading import timeline as v1
from api.analytics.pair_trading.screen import narrative_filter
from api.analytics.pair_trading.timeline_index import (INT64_MAX, KINDS, PRECS, UKIND, IndexSnapshot, StatusOverlay,
                                                       iso_ms)
from api.data.pair_trading import headline_store, sources
from api.models.pair_trading.headlines import CoverageGap, LaneCoverage
from api.models.pair_trading.timeline import EVENT_KINDS, FAMILY_KINDS, LANE_KINDS, KindCoverage, STUB_FLAGS

OPTIONS = orjson.OPT_SERIALIZE_NUMPY | orjson.OPT_NON_STR_KEYS
BAR_MS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
_ITEMS = "\x00ITEMS\x00"
_ITEMS_JSON = orjson.dumps(_ITEMS)
_KIND = {k: i for i, k in enumerate(KINDS)}
_UNLOCK = _KIND["unlock"]
MARKET_PREFIX = "market-wide:"


def _refuse(obj):
    raise TypeError(f"timeline wire: refusing to encode {type(obj).__name__}")


def encode(payload) -> bytes:
    """`orjson` with NumPy columns and integer dictionary keys; any type it does not know raises (4.9)."""
    return orjson.dumps(payload, option=OPTIONS, default=_refuse)


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


Phase = Callable[[str], contextlib.AbstractContextManager]


def _no_phase(_name: str) -> contextlib.AbstractContextManager:
    return contextlib.nullcontext()


@dataclass(frozen=True, slots=True)
class ViewParams:
    """The validated `/timeline?v=2` and `/timeline/ledger` parameters."""
    start: str
    end: str
    default: bool
    long: str | None                            # coin ids (resolved from symbols by the route)
    short: str | None
    narr: tuple[str, ...]
    kinds: tuple[str, ...]                      # wanted kinds, `EVENT_KINDS` order
    scope: str = "all"
    asof: str | None = None
    asof_ms: int | None = None
    tf: str = "1d"
    span_h: int | None = None
    news: str = "legs"                          # `legs`: news only on the pinned legs' rows (TT-41); `all`
    span_market: bool = False                   # market-wide items count toward coin rows' spans (5.5)

    @property
    def lo_ms(self) -> int:
        return int(v1._t(self.start).timestamp() * 1000)

    @property
    def hi_ms(self) -> int:
        return int(v1._t(self.end, end=True).timestamp() * 1000)


@dataclass(frozen=True, slots=True)
class Scope:
    legs: list[tuple[str, str]]                 # (coin id, side) inside the scope, long first
    visible: list[str]                          # universe coins inside the scope (legs included), universe order
    hidden: int
    ids: list[str]                              # legs then visible, deduplicated
    symbol: dict[str, str]
    total: int


def scope_of(snap: IndexSnapshot, p: ViewParams) -> Scope:
    """Legs, narrative filter and scope (frozen 7.1): `all` = legs plus the coins the narrative filter shows;
    `legs`, `long`, `short` = those legs only. Raises `AnchorError` for an unknown narrative id."""
    pu = snap.universe
    shown = narrative_filter(pu, list(p.narr))
    legs = [(c, side) for c, side in ((p.long, "long"), (p.short, "short")) if c]
    if p.scope in ("long", "short"):
        legs = [(c, side) for c, side in legs if side == p.scope]
    leg_ids = {c for c, _ in legs}
    coins = [(r.coin_id, r.symbol) for r in pu.coins if r.coin_id]
    if p.scope == "all":
        visible = [c for c, s in coins if c in leg_ids or shown(s)]
    else:
        visible = [c for c, _ in coins if c in leg_ids]
    return Scope(legs=legs, visible=visible, hidden=len(coins) - len(visible),
                 ids=list(dict.fromkeys([c for c, _ in legs] + visible)), symbol=dict(coins), total=len(coins))


def query(snap: IndexSnapshot, p: ViewParams, sc: Scope, **kw) -> timeline_select.TimelineQuery:
    index = _coin_index(snap)
    codes = {index[c] for c in sc.ids if c in index}
    codes |= {i for i, c in enumerate(snap.coins) if c.startswith(MARKET_PREFIX)}   # the kind mask keeps the right ones
    news = None if p.news == "all" else frozenset(index[c] for c, _ in sc.legs if c in index)
    return timeline_select.TimelineQuery(lo_ms=p.lo_ms, hi_ms=p.hi_ms, kinds=frozenset(_KIND[k] for k in p.kinds),
                                         coins=frozenset(codes), news_coins=news, asof_ms=p.asof_ms, **kw)


def _coin_index(snap: IndexSnapshot) -> dict[str, int]:
    return {c: i for i, c in enumerate(snap.coins)}


def _market_lut(snap: IndexSnapshot) -> np.ndarray:
    """Per snapshot coin code: True for a market-wide row key (`market-wide:<source id>`)."""
    return np.fromiter((c.startswith(MARKET_PREFIX) for c in snap.coins), dtype=bool, count=len(snap.coins))


_FAMILY_SOURCES: dict[str, tuple[str, ...]] = {
    "exchange": headlines.LANE_SOURCES["exchange-announcement"], "official": headlines.LANE_SOURCES["official"],
    "news": headlines.LANE_SOURCES["publisher"], "protocol": headlines.LANE_SOURCES["protocol"],
    "service-status": headlines.LANE_SOURCES["service-status"], "supply": tuple(v1.supply.SUPPLY_SOURCES)}
_STATE_RANK = ("ok", "stale", "not-collected-yet", "source-not-approved", "source-unavailable")


def emission(snap: IndexSnapshot, p: ViewParams, sc: Scope, now: datetime) -> list[dict]:
    """`emission_segments` for the coins in scope from the newest schedule known at `asof` (live: now); none when
    `unlock` is not asked for (TT-43)."""
    if "unlock" not in p.kinds:
        return []
    at = p.asof_ms if p.asof_ms is not None else int(now.timestamp() * 1000)
    known = [per for known_ms, per in snap.steps if known_ms <= at]
    if not known:
        return []
    per = known[-1]
    coins = [c for c in sc.ids if c in per]
    return timeline_supply.emission_segments({c: per[c][1] for c in coins}, {c: per[c][0] for c in coins},
                                             p.start, p.end)


_PLANNED = {"unlock": v1.supply.CURATED, "governance-vote": governance.SOURCE_ID}


def planned(snap: IndexSnapshot, p: ViewParams, sc: Scope, now: datetime) -> list[dict]:
    """`planned` (frozen 3.9, TT-45, D-C-4): the pinned legs' unlocks and governance vote ends after the present
    (`asof`, else now), known at `asof`, inside the range, in date order (ties by id). Uncapped; no legs, none."""
    kinds = [k for k in _PLANNED if k in p.kinds]
    index = _coin_index(snap)
    side = {index[c]: s for c, s in sc.legs if c in index}
    if not kinds or not side:
        return []
    at = p.asof_ms if p.asof_ms is not None else int(now.timestamp() * 1000)
    pos = timeline_select.select(snap, timeline_select.TimelineQuery(
        lo_ms=p.lo_ms, hi_ms=p.hi_ms, kinds=frozenset(_KIND[k] for k in kinds), coins=frozenset(side),
        asof_ms=p.asof_ms))
    when = np.where(snap.kind[pos] == _KIND["governance-vote"], snap.end_ms[pos], snap.start_ms[pos])
    keep = (when > at) & (when >= p.lo_ms) & (when <= p.hi_ms)
    rows = sorted(zip(when[keep].tolist(), pos[keep].tolist()), key=lambda t: (t[0], snap.id[t[1]]))
    out = []
    for ms, k in rows:
        kind, code = KINDS[snap.kind[k]], int(snap.coin[k])
        cid = snap.coins[code]
        out.append({"id": snap.id[k], "kind": kind, "coin_id": cid, "symbol": sc.symbol.get(cid), "side": side[code],
                    "at": iso_ms(ms), "prec": PRECS[snap.prec[k]], "source_id": _PLANNED[kind]})
    return out


def families(p: ViewParams, sc: Scope, srcs: list[dict]) -> list[dict]:
    """`families` (frozen 7.1): per family with a kind asked for, the best state among its sources (named in
    `sources`, so a source's state change is attributable, AC-20) and which coins it is drawn for. News without legs
    under `news=legs` is drawn for none, reason `legs_not_chosen` (TT-41)."""
    states = {r["source_id"]: v1.SOURCE_STATE.get(r["state"], "source-unavailable") for r in srcs}
    out = []
    for fam, kinds in FAMILY_KINDS.items():
        asked = [k for k in kinds if k in p.kinds]
        if not asked:
            continue
        named = [s for s in _FAMILY_SOURCES[fam] if s in states]
        got = [states[s] for s in named]
        state = min(got, key=_STATE_RANK.index) if got else "source-not-approved"
        drawn, reason = "all", None
        if fam == "news" and p.news == "legs":
            drawn, reason = ("legs", None) if sc.legs else ("none", "legs_not_chosen")
        out.append({"family": fam, "kinds": asked, "state": state, "drawn": drawn, "reason": reason, "sources": named})
    return out


# --- status rows (no I/O: the overlay and the registry the snapshot holds) ----------------------------------------------

def status_rows(snap: IndexSnapshot, status: StatusOverlay | None, now: datetime, *, total: int,
                wanted: Iterable[str]) -> list[dict]:
    """`sources.status_rows` over the snapshot's registry and the status overlay, as dicts (`SourceStatus`)."""
    want = set(wanted)
    docs = status.docs if status is not None else {}
    internal = snap.universe.internal_success
    out = []
    for sid, row in snap.registry.items():
        if sid not in want:
            continue
        last, since, reason = docs.get(sid, (None, None, None))
        if sid in internal:
            last = internal[sid] or last
        if sid == sources.INTERNAL_SOURCES[0] and not since and snap.universe.list_failure:
            since, reason = snap.universe.list_failure
        out.append({"source_id": sid, "label": row.label, "family": row.family,
                    "state": sources._state(row, last, since, now), "last_success_at": last,
                    "unavailable_since": since, "covered": 0, "total": total, "reason": reason})
    return out


def _timeline_sources() -> set[str]:
    return (set(headlines.HEADLINE_SOURCES) | {governance.SOURCE_ID} | set(v1.supply.SUPPLY_SOURCES)
            | set(sources.INTERNAL_SOURCES))


# --- coverage (v1 `compose` rules, from the snapshot's run records and schedules) ------------------------------------------

def _t(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _gaps(lr) -> list[CoverageGap]:
    return [CoverageGap(start=a, end=b) for a, b in lr.gaps]


def _lane_coverage(snap: IndexSnapshot, states: Mapping[str, str]) -> dict[str, LaneCoverage]:
    """`headlines.announcement_coverage` from the runs the snapshot reduced at build."""
    out = {}
    for sid in headlines.ANNOUNCEMENT_SOURCES:
        lr = snap.coverage.lanes.get(sid)
        out[sid] = LaneCoverage(source_id=sid, state=states.get(sid, "not-approved"),
                                first_collected_at=lr.first_ok if lr else None,
                                last_collected_at=lr.last_ok if lr else None, gaps=_gaps(lr) if lr else [],
                                baseline_at=lr.baseline if lr else None, span=lr.span if lr else "not-covered")
    return out


def _source_coverage(snap: IndexSnapshot, sid: str, states: Mapping[str, str]) -> LaneCoverage:
    """`_lane_coverage` for one headline source outside the announcement lane (official, publisher, protocol)."""
    lr = snap.coverage.lanes.get(sid)
    return LaneCoverage(source_id=sid, state=states.get(sid, "not-approved"),
                        first_collected_at=lr.first_ok if lr else None, last_collected_at=lr.last_ok if lr else None,
                        gaps=_gaps(lr) if lr else [], baseline_at=lr.baseline if lr else None,
                        span=lr.span if lr else "not-covered")


def _vote_coverage(snap: IndexSnapshot, coin_ids: Iterable[str], now: datetime) -> dict[str, LaneCoverage]:
    """`governance.vote_coverage` from the snapshot's reduced runs and space map."""
    m = snap.coverage.spaces
    lr = snap.coverage.lanes.get(governance.SOURCE_ID)
    if lr is None or lr.last_ok is None:
        state, first = "not-collected-yet", None
    else:
        state = "unavailable" if not lr.last_run_ok else "ok"
        first = _iso(max(_t(lr.first_ok), now - timedelta(days=headline_store.KEEP_DAYS)))
    cov = LaneCoverage(source_id=governance.SOURCE_ID, state=state, first_collected_at=first,
                       last_collected_at=lr.last_ok if lr else None, gaps=_gaps(lr) if lr else [],
                       span="covered" if lr and lr.last_ok else "not-covered")
    return {cid: cov for cid in coin_ids if governance.space_for(cid, m)}


def _unavailable_since(snap: IndexSnapshot) -> str | None:
    lr = snap.coverage.lanes.get(governance.SOURCE_ID)
    return lr.unavailable_since if lr else None


class _Memo:
    """KindCoverage notes as dicts, computed once per distinct input within a request."""

    def __init__(self) -> None:
        self.hit: dict = {}

    def get(self, key, fn) -> dict:
        v = self.hit.get(key)
        if v is None:
            v = self.hit[key] = fn().model_dump(mode="json")
        return v


def rows_and_lanes(snap: IndexSnapshot, status: StatusOverlay | None, p: ViewParams, sc: Scope, pos: np.ndarray,
                   now: datetime) -> dict:
    """The v1 rows (without events), counts, lane health and chart health for the selected events, plus the
    coin code -> row index map the stub projection needs."""
    cov_in = snap.coverage
    lo, hi = v1._t(p.start), v1._t(p.end, end=True)
    wanted = list(p.kinds)
    code = _coin_index(snap)
    coin, kind = snap.coin[pos], snap.kind[pos]
    present = set((np.unique(coin.astype(np.int64) * 256 + kind)).tolist()) if len(pos) else set()
    has = lambda cid, k: cid in code and code[cid] * 256 + _KIND[k] in present   # noqa: E731
    on_market = _market_lut(snap)[coin] if len(pos) else np.zeros(0, dtype=bool)
    with_events = {snap.coins[c] for c in np.unique(coin[~on_market]).tolist()} if len(pos) else set()

    rows_st = status_rows(snap, status, now, total=0, wanted={sid for sid, r in snap.registry.items()
                                                               if r.family in headlines.FAMILIES})
    states = {r["source_id"]: r["state"] for r in rows_st}
    ann_lanes = _lane_coverage(snap, states)
    a_state, a_first, a_last, a_gaps = v1._merge_lanes([ann_lanes[s] for s in v1.ANNOUNCEMENT_SOURCES
                                                        if s in ann_lanes])
    m = cov_in.spaces
    gov_ok = cov_in.governance_ok
    votes_by = _vote_coverage(snap, sc.ids, now) if gov_ok else {}
    gov_since = _unavailable_since(snap) if any(c.state == "unavailable" for c in votes_by.values()) else None
    sched = cov_in.sched
    memo = _Memo()

    def coverage(cid: str) -> list[dict]:
        out = []
        for k in (k for k in v1.COIN_KINDS if k in wanted):
            h = has(cid, k)
            if k == "unlock":
                if not cov_in.supply_ok:
                    out.append(memo.get(("failed", k), lambda: v1._failed("unlock")))
                else:
                    sc_ = sched.get(cid)
                    out.append(memo.get(("unlock", sc_, h), lambda: v1._unlock_cov(sc_, h, lo, hi)))
            elif k in ("listing", "delisting"):
                out.append(memo.get((k, h), lambda: v1._span(k, a_state, a_first, a_last, a_gaps, h, lo, hi))
                           if cov_in.headlines_ok else memo.get(("failed", k), lambda: v1._failed(k)))
            elif not gov_ok:
                out.append(memo.get(("failed", k), lambda: v1._failed(k)))
            elif cid in votes_by:
                c = votes_by[cid]
                out.append(memo.get(("vote", h), lambda: v1._span(
                    k, v1.SOURCE_STATE[c.state], c.first_collected_at, c.last_collected_at, c.gaps, h, lo, hi,
                    unavailable_since=gov_since)))
            elif governance.governance_state(cid, m) == "identity-unverified":
                out.append(memo.get(("unverified", k), lambda: KindCoverage(
                    kind=k, state="identity-unverified", note="governance-space-unverified", covered_from=None,
                    covered_to=None)))
            else:
                out.append(memo.get(("none", k), lambda: KindCoverage(
                    kind=k, state="not-covered", note="no-governance-source", covered_from=None, covered_to=None)))
        return out

    leg_ids = {c for c, _ in sc.legs}
    pinned = dict(sc.legs)
    row_coins = [c for c, _ in sc.legs] + [c for c in sc.visible if c not in leg_ids and c in with_events]
    rows = [{"row_id": c, "coin_id": c, "symbol": sc.symbol.get(c), "source_id": None, "pinned": pinned.get(c),
             "coverage": coverage(c)} for c in row_coins]
    wide_rows = []
    if len(pos) and on_market.any():
        # One row per market-wide source with a selected event (official notices, status incidents, multi-coin
        # stories and the exchange's market-wide notices, frozen 3.5); a coverage note per kind drawn on it.
        wide_codes = np.unique(coin[on_market]).tolist()
        for c in sorted(wide_codes, key=lambda c: snap.coins[c]):
            key = snap.coins[c]
            sid = key.split(":", 1)[1]
            cv = ann_lanes.get(sid) or _source_coverage(snap, sid, states)
            notes = []
            for k in (k for k in wanted if code[key] * 256 + _KIND[k] in present):
                notes.append(memo.get(("wide", sid, k), lambda: v1._span(
                    k, v1.SOURCE_STATE[cv.state], cv.first_collected_at, cv.last_collected_at, cv.gaps, True,
                    lo, hi)) if cov_in.headlines_ok else memo.get(("failed", k), lambda: v1._failed(k)))
            wide_rows.append({"row_id": key, "coin_id": None, "symbol": None, "source_id": sid, "pinned": None,
                              "coverage": notes})

    rest = [c for c in sc.visible if c not in set(row_coins)]
    sched_ok = cov_in.supply_ok
    counts = {
        "coins_shown": sum(1 for c in row_coins if c in sc.symbol),
        "coins_with_schedule_nothing_in_range": sum(1 for c in rest if sched_ok and sched.get(c) is not None
                                                    and sched[c].state in v1.HAS_SCHEDULE),
        "coins_without_schedule_source": sum(1 for c in rest if sched_ok and (
            sched.get(c) is None or sched[c].state not in v1.HAS_SCHEDULE)),
        "coins_schedule_source_unavailable": 0 if sched_ok else len(rest),
        "hidden_by_filter": sc.hidden, "total": sc.total}

    ok = lambda flag: SimpleNamespace(ok=flag)     # noqa: E731
    gov_states = [v1.SOURCE_STATE[c.state] for c in votes_by.values()]
    lane_reads = {"headlines": ([ok(cov_in.headlines_ok)], a_state, a_last),
                  "governance": ([ok(gov_ok)], gov_states[0] if gov_states else None,
                                 next((c.last_collected_at for c in votes_by.values()), None)),
                  "supply": ([ok(cov_in.supply_ok)], None, max((c.covered_to for c in sched.values() if c.covered_to),
                                                               default=None))}
    lanes = []
    for lane, (reads, st, as_of) in lane_reads.items():
        if any(k in wanted for k in LANE_KINDS[lane]):
            state, reason, as_of = v1._lane_state(reads, st, as_of)
            lanes.append({"lane": lane, "kinds": [k for k in LANE_KINDS[lane] if k in wanted], "state": state,
                          "reason": reason, "as_of": as_of})
    failed = [ln for ln in lanes if ln["state"] == "source-unavailable"]
    not_ok = [ln for ln in lanes if ln["state"] != "ok"]
    status_word = "unavailable" if lanes and len(failed) == len(lanes) else "warning" if not_ok else "ok"
    health = chart_health_for_status(status_word, source="pair_trading_timeline", as_of=_iso(now),
                                     reasons=list(dict.fromkeys(ln["reason"] for ln in not_ok if ln["reason"])))
    row_lut = np.full(max(len(snap.coins), 1), -1, dtype=np.int64)
    for i, r in enumerate(rows):
        if r["coin_id"] in code:
            row_lut[code[r["coin_id"]]] = i
    for i, r in enumerate(wide_rows):
        row_lut[code[r["row_id"]]] = i
    return {"rows": rows, "market_wide_rows": wide_rows, "counts": counts, "lane_health": lanes,
            "chart_health": health.model_dump(mode="json"), "row_lut": row_lut}


# --- stub projection (4.8.1) -------------------------------------------------------------------------------------------

def _tagged(snap: IndexSnapshot, code: int | None) -> np.ndarray:
    """Positions whose tags include `code`."""
    if code is None:
        return np.zeros(0, dtype=np.int64)
    idx = np.flatnonzero(snap.tag_coin == code)
    return np.searchsorted(snap.tag_ptr, idx, "right") - 1


def span_data(snap: IndexSnapshot, p: ViewParams, pos: np.ndarray) -> tuple[list[dict], np.ndarray]:
    """Multi-family spans (Slice 6, frozen 5.5) over the selection, with the in-span mask aligned to `pos`."""
    out, mask = timeline_select.spans(snap, pos, h=p.span_h or timeline_select.SPAN_H_DEFAULT,
                                      market_lut=_market_lut(snap), include_market=p.span_market)
    for s in out:
        s["start"], s["end"] = _iso_ms(s["start"]), _iso_ms(s["end"])
    return out, mask


def _iso_ms(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def project(snap: IndexSnapshot, pos: np.ndarray, *, row_lut: np.ndarray, legs: tuple[int | None, int | None],
            tf: str, span_h: int | None, asof_ms: int | None, in_span: np.ndarray | None = None) -> dict:
    """The frozen stub columns for one response. Only `row`, `inside_bar`, `both_legs`, `in_span` and the sizes
    depend on the query; the snapshot's intrinsic bits pass through unchanged (T1a-16). `inside_1h`, `inside_4h` and
    `inside_1d` (Slice 2, D2-4) are set by the `inside_bar` rule for every tier, whatever `tf` the request names."""
    start, end, prec = snap.start_ms[pos], snap.end_ms[pos], snap.prec[pos]
    flags = snap.iflags[pos].astype(np.int64)
    flags |= np.where((prec == 0) & (start % BAR_MS[tf] != 0), STUB_FLAGS["inside_bar"], 0)
    for tier, ms in BAR_MS.items():
        flags |= np.where((prec == 0) & (start % ms != 0), STUB_FLAGS[f"inside_{tier}"], 0)
    if legs[0] is not None and legs[1] is not None:
        both = np.isin(pos, _tagged(snap, legs[0])) & np.isin(pos, _tagged(snap, legs[1]))
        flags |= np.where(both, STUB_FLAGS["both_legs"], 0)
    flags |= np.where(_market_lut(snap)[snap.coin[pos]], STUB_FLAGS["market_row"], 0)
    uk = snap.ukind[pos]
    flags |= np.where(uk == UKIND["one-off"], STUB_FLAGS["one_off"], 0)
    flags |= np.where(uk == UKIND["step-change"], STUB_FLAGS["step_change"], 0)
    if in_span is not None:                             # Slice 6: inside a multi-family span (5.5)
        flags |= np.where(in_span, STUB_FLAGS["in_span"], 0)
    if asof_ms is None:
        size, scale = snap.live_size_pct[pos], snap.live_scale[pos]
    else:
        unl = snap.kind[pos] == _UNLOCK
        size, scale = np.full(len(pos), np.nan), np.full(len(pos), np.nan)
        if unl.any():
            s, c = timeline_supply.sizes(snap.supply_archive, snap.supply, snap.coin[pos][unl], snap.tokens[pos][unl],
                                         asof_ms, live=False)
            size[unl], scale[unl] = s, c
    ends = end.astype(object)                           # a point or an open end is null on the wire
    ends[(end == start) | (end == INT64_MAX)] = None
    ids = operator.itemgetter(*pos.tolist())(snap.id) if len(pos) > 1 else tuple(snap.id[k] for k in pos.tolist())
    return {"id": ids, "kind": np.ascontiguousarray(snap.kind[pos]),
            "row": row_lut[snap.coin[pos]], "start_ms": np.ascontiguousarray(start), "end_ms": ends.tolist(),
            "known_ms": np.ascontiguousarray(snap.known_ms[pos]), "prec": np.ascontiguousarray(prec),
            "basis": np.ascontiguousarray(snap.basis[pos]), "scale": np.ascontiguousarray(scale),
            "size_pct": np.ascontiguousarray(size), "flags": flags}


def timeline_payload(snap: IndexSnapshot, status: StatusOverlay | None, p: ViewParams, now: datetime,
                     phase: Phase = _no_phase) -> bytes:
    """`TimelineResponseV2` bytes."""
    with phase("slice"):
        sc = scope_of(snap, p)
        pos = timeline_select.select(snap, query(snap, p, sc))
    with phase("facets"):
        rl = rows_and_lanes(snap, status, p, sc, pos, now)
        srcs = status_rows(snap, status, now, total=sc.total, wanted=_timeline_sources())
        fams = families(p, sc, srcs)
        segments = emission(snap, p, sc, now)
        lines = planned(snap, p, sc, now)
        spans, in_span = span_data(snap, p, pos)
    with phase("ser"):
        code = _coin_index(snap)
        legs = (code.get(p.long) if p.long else None, code.get(p.short) if p.short else None)
        stubs = project(snap, pos, row_lut=rl.pop("row_lut"), legs=legs, tf=p.tf, span_h=p.span_h,
                        asof_ms=p.asof_ms, in_span=in_span)
        body = encode({
            "range": {"start": p.start, "end": p.end, "default": p.default, "max_days": v1.MAX_DAYS},
            "kinds": list(p.kinds), "scope": p.scope, "news": p.news, "families": fams, "tf": p.tf, "asof": p.asof,
            "rows": rl["rows"],
            "market_wide_rows": rl["market_wide_rows"], "counts": rl["counts"], "lane_health": rl["lane_health"],
            "draw_scale_limits": {"measure": "pct_circulating", "lower_pct": v1.LOWER_PCT, "upper_pct": v1.UPPER_PCT},
            "kind_codes": {i: k for i, k in enumerate(EVENT_KINDS)}, "prec_codes": dict(enumerate(PRECS)),
            "stubs": stubs, "snapshot_gen": snap.gen, "index_as_of": snap.index_as_of, "generated_at": _iso(now),
            "sources": srcs, "chart_health": rl["chart_health"],
            "headlines_retained_from": _iso(now - timedelta(days=headline_store.KEEP_DAYS)),
            "emission_segments": segments, "planned": lines, "spans": spans,
            "span_h": p.span_h or timeline_select.SPAN_H_DEFAULT, "span_market": p.span_market})
    return body


# --- event detail (4.8.2) -----------------------------------------------------------------------------------------------

def _visible_row(snap: IndexSnapshot, rows: tuple[int, ...], asof_ms: int | None) -> int | None:
    arr = np.fromiter(rows, dtype=np.int64, count=len(rows))
    m = timeline_select.known_mask(snap, arr, asof_ms)
    hit = arr[m]
    return int(hit[-1]) if len(hit) else None


def event_item(snap: IndexSnapshot, iid: str, asof_ms: int | None, now_ms: int) -> bytes | None:
    """One `TimelineEventV2` from the detail store, or None when the id has no version known at `asof` (or is of
    a kind the view does not ship)."""
    rows = snap.id_rows.get(iid)
    if rows is None:
        return None
    return _item_at(snap, rows, _visible_row(snap, rows, asof_ms), asof_ms, now_ms)


def _item_at(snap: IndexSnapshot, rows: tuple[int, ...], k: int | None, asof_ms: int | None,
             now_ms: int) -> bytes | None:
    """`event_item` for the version `k` already chosen among the event's `rows`."""
    if k is None or snap.kind[k] >= len(EVENT_KINDS):
        return None
    part = snap.partitions[snap.seg_part[k]]
    i = int(snap.seg_idx[k])
    segs = part.detail_segs[i]
    if not segs:
        return None
    frags = [snap.partitions[snap.seg_part[r]].rev_frag[int(snap.seg_idx[r])] for r in rows
             if asof_ms is None or snap.known_ms[r] <= asof_ms]
    tail = b',"revisions":[' + b",".join(frags) + b"]}"
    if len(segs) == 1:
        return segs[0] + tail
    live = asof_ms is None
    at = now_ms if live else asof_ms
    coin = int(snap.coin[k])
    size = timeline_supply.sourced(snap.supply_archive, snap.supply.get(coin), part.amount[i], at, live=live)
    ends, days = snap.recorded[coin]
    j = len(days) - 1 if live else int(np.searchsorted(ends, asof_ms, "right")) - 1
    return (segs[0] + orjson.dumps(size) + segs[1] + days[j].encode() + segs[2]
            + orjson.dumps(timeline_supply.draw_scale(size)) + segs[3] + tail)


def events_payload(snap: IndexSnapshot, status: StatusOverlay | None, ids: list[str], asof: str | None,
                   asof_ms: int | None, now: datetime, phase: Phase = _no_phase, *,
                   legs: tuple[str, str] | None = None, align_by: str = "effective_at",
                   orient: str = "long_minus_short") -> bytes:
    """`TimelineEventsResponse` bytes: items in first-seen order of the deduplicated ids; ids without a version
    known at `asof` in `missing_ids`. With both legs each item carries its `footprint` (Slice 6, frozen 7.2)."""
    with phase("slice"):
        now_ms = timeline_supply.now_ms(now)
        items, missing, rows = [], [], []
        # The version of each id known at `asof`, for every id in one mask (the last of its rows that passes).
        uniq = list(dict.fromkeys(ids))
        versions = [snap.id_rows.get(iid) for iid in uniq]
        flat = [r for v in versions if v is not None for r in v]
        known = timeline_select.known_mask(snap, np.fromiter(flat, dtype=np.int64, count=len(flat)),
                                           asof_ms).tolist() if flat else []
        at = 0
        for iid, v in zip(uniq, versions):
            k = None
            if v is not None:
                for j in range(len(v) - 1, -1, -1):
                    if known[at + j]:
                        k = int(v[j])
                        break
                at += len(v)
            b = _item_at(snap, v, k, asof_ms, now_ms) if v is not None else None
            (items.append(b) if b is not None else missing.append(iid))
            if b is not None and legs:
                rows.append(k)
        if legs and items:
            fps = timeline_footprint.compute(snap, np.array(rows, dtype=np.int64), legs=legs, align_by=align_by,
                                             orient=orient, now=now, asof_ms=asof_ms, as_json=True)
            items = [b[:-1] + b',"footprint":' + fp + b"}" for b, fp in zip(items, fps)]
        else:
            items = [b[:-1] + b',"footprint":null}' for b in items]
    with phase("facets"):
        srcs = status_rows(snap, status, now, total=len(snap.universe.coins), wanted=_timeline_sources())
    with phase("ser"):
        head = encode({"snapshot_gen": snap.gen, "index_as_of": snap.index_as_of, "asof": asof, "items": _ITEMS,
                       "missing_ids": missing, "generated_at": _iso(now), "sources": srcs})
        a, b = head.split(_ITEMS_JSON, 1)
        return a + b"[" + b",".join(items) + b"]" + b


def study_payload(snap: IndexSnapshot, status: StatusOverlay | None, p: ViewParams, *,
                  facets: Mapping[str, frozenset[str]], subject: str, preset: str, align_by: str, orient: str,
                  include_day: bool, known_after: bool, now: datetime, phase: Phase = _no_phase) -> bytes:
    """`EventStudyResponse` bytes over the ledger's selection (the same facets and scope; frozen 5.4)."""
    with phase("slice"):
        sc = scope_of(snap, p)
        pos = timeline_select.select(snap, query(snap, p, sc))
        kept = timeline_select.facet_filter(snap, pos, facets) if facets else pos
        legs = (p.long, p.short) if p.long and p.short else None
        body = timeline_study.build(snap, kept, legs=legs, subject=subject, preset=preset, align_by=align_by,
                                    orient=orient, include_day=include_day, known_after=known_after, now=now,
                                    asof_ms=p.asof_ms)
        srcs = status_rows(snap, status, now, total=sc.total, wanted=_timeline_sources())
    with phase("ser"):
        # The headline store keeps KEEP_DAYS before the request's own clock (as every other time on this page),
        # not before the snapshot's build time: a snapshot built before midnight would name yesterday's date.
        cutoff = int((now - timedelta(days=headline_store.KEEP_DAYS)).timestamp() * 1000)
        stored_from = _iso(datetime.fromtimestamp(cutoff / 1000, tz=timezone.utc))[:10] \
            if p.lo_ms < cutoff else None
        return encode({"range": {"start": p.start, "end": p.end, "default": p.default, "max_days": v1.MAX_DAYS},
                       "asof": p.asof, **body, "headlines_stored_from": stored_from, "generated_at": _iso(now),
                       "sources": srcs})


def footprint_order(snap: IndexSnapshot, pos: np.ndarray, sort: str, direction: str, *, p: ViewParams,
                    now: datetime, align_by: str, orient: str) -> tuple[np.ndarray, dict[int, tuple]]:
    """Positions ordered by one footprint column (frozen 7.3, TT-48): values by `direction`, ties in date order;
    missing values last in date order whatever the direction. Returns the order and each row's (value, code)."""
    subject, field = sort.split(".", 1)
    legs = (p.long, p.short) if p.long and p.short else None
    fps = timeline_footprint.compute(snap, pos, legs=legs, align_by=align_by, orient=orient, now=now,
                                     asof_ms=p.asof_ms)
    vals: dict[int, tuple] = {}
    for k, fp in zip(pos.tolist(), fps):
        block = fp.get(subject) or {}
        m = block.get(field)
        vals[k] = (None, "event_market_wide") if m is None else (m["value"], m["reason"])
    has = np.array([vals[k][0] is not None for k in pos.tolist()], dtype=bool)
    with_v, without = pos[has], pos[~has]
    v = np.array([vals[k][0] for k in with_v.tolist()], dtype=np.float64)
    key = -v if direction == "desc" else v
    ordered = with_v[np.lexsort((np.arange(len(with_v)), key))]
    return np.concatenate([ordered, without]).astype(np.int64), vals


def ledger_payload(snap: IndexSnapshot, status: StatusOverlay | None, p: ViewParams, *, sort: str, direction: str,
                   number: int, facets: Mapping[str, frozenset[str]], now: datetime, phase: Phase = _no_phase,
                   align_by: str = "effective_at", orient: str = "long_minus_short") -> bytes:
    """`LedgerPage` bytes from the same selection as `/timeline` (TT-6). A footprint column (Slice 6) sorts in
    Python with `align_by` and `orient`; the page's values travel in `sort_values`, never a rank."""
    sort_values = None
    with phase("slice"):
        sc = scope_of(snap, p)
        pos = timeline_select.select(snap, query(snap, p, sc))
    with phase("facets"):
        extra = {"in_span": span_data(snap, p, pos)[1]}
        counts = timeline_select.facet_counts(snap, pos, extra)
        kept = timeline_select.facet_filter(snap, pos, facets, extra) if facets else pos
        if "." in sort:
            ordered, vals = footprint_order(snap, kept, sort, direction, p=p, now=now, align_by=align_by,
                                            orient=orient)
        else:
            ordered = timeline_select.order(snap, kept, sort, direction)
        rows, pages = timeline_select.page(ordered, number)
        if "." in sort:
            sort_values = [{"value": vals[k][0], "reason": vals[k][1]} for k in rows.tolist()]
        srcs = status_rows(snap, status, now, total=sc.total, wanted=_timeline_sources())
    with phase("ser"):
        return encode({
            "snapshot_gen": snap.gen, "index_as_of": snap.index_as_of,
            "range": {"start": p.start, "end": p.end, "default": p.default, "max_days": v1.MAX_DAYS},
            "kinds": list(p.kinds), "scope": p.scope, "asof": p.asof, "sort": sort, "dir": direction, "page": number,
            "align_by": align_by, "orient": orient, "sort_values": sort_values,
            "page_size": timeline_select.PAGE_SIZE, "pages": pages, "total": int(len(kept)),
            "in_window": int(len(pos)), "ids": [snap.id[k] for k in rows.tolist()], "facet_counts": counts,
            "generated_at": _iso(now), "sources": srcs})
