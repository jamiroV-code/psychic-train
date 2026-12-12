"""Timetable v2 Slice 1a selection core (slice spec 4.5, 4.6, 4.7): one function selects the events of a query from
one pinned snapshot, so `/timeline` and `/timeline/ledger` see the same id set by construction (TT-6). Facet counts,
ordering and paging work on that selection. No I/O; every step is a vectorised NumPy expression on the snapshot.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np

from api.analytics.pair_trading.timeline_index import (BASIS, F_KNOWN_AFTER, FAMILIES, INT64_MAX, KINDS,
                                                       IndexSnapshot)
from api.models.pair_trading.timeline import LANE_KINDS

PAGE_SIZE = 100
FACETS = ("kind", "family", "coin", "layer", "basis", "known_after_event")
_LAYER = {k: lane for lane, ks in LANE_KINDS.items() for k in ks}


@dataclass(frozen=True, slots=True)
class TimelineQuery:
    """The validated parameters of one request (codes are the snapshot's dictionary codes)."""
    lo_ms: int                                  # window start, inclusive
    hi_ms: int                                  # window end, inclusive
    kinds: frozenset[int]                       # kind codes the view asks for
    coins: frozenset[int] | None = None         # coin codes allowed (rows of the scope plus market-wide); None: all
    asof_ms: int | None = None                  # None: live
    facets: Mapping[str, frozenset[str]] = field(default_factory=dict)
    sort: str = "date"
    dir: str = "asc"
    page: int = 1


def window(snap: IndexSnapshot, q0: int, q1: int) -> np.ndarray:
    """Positions of every row overlapping [q0, q1] (start <= q1 and end >= q0), in snapshot order (CR-1a-1): the
    short set through the prefix-max bound, the long set masked in full."""
    hi = int(np.searchsorted(snap.short_start_ms, q1, "right"))
    lo = int(np.searchsorted(snap.short_prefix_max_end, q0, "left"))
    cand = snap.short_pos[lo:hi] if lo < hi else snap.short_pos[:0]
    short = cand[snap.end_ms[cand] >= q0]
    lp = snap.long_pos
    longs = lp[(snap.start_ms[lp] <= q1) & (snap.end_ms[lp] >= q0)]
    if not len(longs):
        return short.astype(np.int64)
    return np.sort(np.concatenate([short, longs])).astype(np.int64)


def known_mask(snap: IndexSnapshot, pos: np.ndarray, asof_ms: int | None) -> np.ndarray:
    """The version of each event known at `asof` (4.6): known by then, not yet superseded, not a tombstone. Live
    (`asof` None) keeps each event's newest version."""
    if asof_ms is None:
        return (snap.superseded_ms[pos] == INT64_MAX) & ~snap.tombstone[pos]
    return (snap.known_ms[pos] <= asof_ms) & (asof_ms < snap.superseded_ms[pos]) & ~snap.tombstone[pos]


def _lut(codes, size: int) -> np.ndarray:
    lut = np.zeros(max(size, 1), dtype=bool)
    idx = [c for c in codes if c < size]
    lut[idx] = True
    return lut


def select(snap: IndexSnapshot, q: TimelineQuery) -> np.ndarray:
    """The query's events, as sorted snapshot positions: window, kinds, rows of the scope, `asof`."""
    pos = window(snap, q.lo_ms, q.hi_ms)
    if not len(pos):
        return pos
    m = _lut(q.kinds, len(KINDS))[snap.kind[pos]]
    if q.coins is not None:
        m &= _lut(q.coins, len(snap.coins))[snap.coin[pos]]
    m &= known_mask(snap, pos, q.asof_ms)
    return pos[m]


def _values(snap: IndexSnapshot, name: str, pos: np.ndarray) -> list[tuple[str, np.ndarray]]:
    """(value, row mask) per facet value present."""
    if name == "kind":
        col, names = snap.kind[pos], KINDS
    elif name == "family":
        col, names = snap.family[pos], FAMILIES
    elif name == "coin":
        col, names = snap.coin[pos], snap.coins
    elif name == "layer":
        lanes = tuple(dict.fromkeys(_LAYER.values()))
        code = np.array([lanes.index(_LAYER[k]) if k in _LAYER else len(lanes) for k in KINDS], dtype=np.int64)
        col, names = code[snap.kind[pos]], (*lanes, "other")
    elif name == "basis":
        return [(b, (snap.basis[pos] & bit) != 0) for b, bit in BASIS.items()]
    elif name == "known_after_event":
        on = (snap.iflags[pos] & F_KNOWN_AFTER) != 0
        return [("true", on), ("false", ~on)]
    else:
        raise KeyError(name)
    counts = np.bincount(col.astype(np.int64), minlength=len(names)) if len(col) else np.zeros(len(names), int)
    return [(names[i], col == i) for i in np.flatnonzero(counts)]


def facet_counts(snap: IndexSnapshot, pos: np.ndarray) -> dict[str, dict[str, int]]:
    """Per facet, the count of each value over the whole selection, before paging (`np.bincount`)."""
    out: dict[str, dict[str, int]] = {}
    for name in FACETS:
        if name in ("basis", "known_after_event"):
            out[name] = {v: int(m.sum()) for v, m in _values(snap, name, pos) if m.any()}
            continue
        col = {"kind": snap.kind, "family": snap.family, "coin": snap.coin}.get(name)
        if col is not None:
            names = {"kind": KINDS, "family": FAMILIES, "coin": snap.coins}[name]
            c = np.bincount(col[pos].astype(np.int64), minlength=len(names)) if len(pos) else np.zeros(0, int)
            out[name] = {names[i]: int(c[i]) for i in np.flatnonzero(c)}
        else:
            out[name] = {v: int(m.sum()) for v, m in _values(snap, name, pos)}
    return out


def facet_filter(snap: IndexSnapshot, pos: np.ndarray, facets: Mapping[str, frozenset[str]]) -> np.ndarray:
    """Keep rows matching every named facet (any of its values)."""
    keep = np.ones(len(pos), dtype=bool)
    for name, wanted in facets.items():
        hit = np.zeros(len(pos), dtype=bool)
        for v, m in _values(snap, name, pos):
            if v in wanted:
                hit |= m
        keep &= hit
    return pos[keep]


def order(snap: IndexSnapshot, pos: np.ndarray, sort: str = "date", direction: str = "asc") -> np.ndarray:
    """Date ascending is the snapshot order itself; coin and kind sort by their name with the id as tie-break;
    descending reverses (made contiguous)."""
    if sort == "date":
        out = pos
    elif sort == "coin":
        out = pos[np.lexsort((snap.id_ord[pos], snap.start_ms[pos], snap.coin_order[snap.coin[pos]]))]
    elif sort == "kind":
        kind_rank = np.argsort(np.argsort(np.array(KINDS, dtype=object))).astype(np.int64)
        out = pos[np.lexsort((snap.id_ord[pos], snap.start_ms[pos], kind_rank[snap.kind[pos]]))]
    else:
        raise KeyError(sort)
    return np.ascontiguousarray(out[::-1]) if direction == "desc" else out


def page(pos: np.ndarray, number: int, size: int = PAGE_SIZE) -> tuple[np.ndarray, int]:
    """(rows of page `number` (1-based), page count)."""
    pages = max(1, math.ceil(len(pos) / size))
    return pos[(number - 1) * size:number * size], pages
