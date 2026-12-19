"""Timetable v2 Slice 1a selection core (slice spec 4.5, 4.6, 4.7): one function selects the events of a query from
one pinned snapshot, so `/timeline` and `/timeline/ledger` see the same id set by construction (TT-6). Facet counts,
ordering and paging work on that selection. No I/O; every step is a vectorised NumPy expression on the snapshot.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from api.analytics.pair_trading.timeline_index import (BASIS, F_KNOWN_AFTER, FAMILIES, INT64_MAX, KINDS,
                                                       IndexSnapshot)
from api.models.pair_trading.timeline import LANE_KINDS

PAGE_SIZE = 100
FACETS = ("kind", "family", "coin", "layer", "basis", "known_after_event", "in_span")
_LAYER = {k: lane for lane, ks in LANE_KINDS.items() for k in ks}


@dataclass(frozen=True, slots=True)
class TimelineQuery:
    """The validated parameters of one request (codes are the snapshot's dictionary codes)."""
    lo_ms: int                                  # window start, inclusive
    hi_ms: int                                  # window end, inclusive
    kinds: frozenset[int]                       # kind codes the view asks for
    coins: frozenset[int] | None = None         # coin codes allowed (rows of the scope plus market-wide); None: all
    news_coins: frozenset[int] | None = None    # `news` rows only on these coin codes (the legs, TT-41); None: any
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


def _news_on(snap: IndexSnapshot, pos: np.ndarray, coins: frozenset[int]) -> np.ndarray:
    """Per position: tagged with one of `coins` (TT-41). Tags, not the drawn row: a story about both legs sits on a
    market-wide row (more than one coin) and is still news for the legs (frozen 3.5, double ring)."""
    hit = _lut(coins, len(snap.coins))[snap.tag_coin].astype(np.int64)
    cs = np.concatenate(([0], np.cumsum(hit)))
    ptr = snap.tag_ptr
    return (cs[ptr[pos + 1]] - cs[ptr[pos]]) > 0


def select(snap: IndexSnapshot, q: TimelineQuery) -> np.ndarray:
    """The query's events, as sorted snapshot positions: window, kinds, rows of the scope, `asof`."""
    pos = window(snap, q.lo_ms, q.hi_ms)
    if not len(pos):
        return pos
    m = _lut(q.kinds, len(KINDS))[snap.kind[pos]]
    if q.coins is not None:
        m &= _lut(q.coins, len(snap.coins))[snap.coin[pos]]
    if q.news_coins is not None:
        m &= (snap.kind[pos] != _NEWS) | _news_on(snap, pos, q.news_coins)
    m &= known_mask(snap, pos, q.asof_ms)
    return pos[m]


def _values(snap: IndexSnapshot, name: str, pos: np.ndarray,
            extra: Mapping[str, np.ndarray] | None = None) -> list[tuple[str, np.ndarray]]:
    """(value, row mask) per facet value present; `extra` holds per-request masks aligned to `pos` (`in_span`)."""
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
    elif name == "in_span":
        on = np.asarray(extra["in_span"], dtype=bool) if extra and "in_span" in extra \
            else np.zeros(len(pos), dtype=bool)
        return [("true", on), ("false", ~on)]
    else:
        raise KeyError(name)
    counts = np.bincount(col.astype(np.int64), minlength=len(names)) if len(col) else np.zeros(len(names), int)
    return [(names[i], col == i) for i in np.flatnonzero(counts)]


def facet_counts(snap: IndexSnapshot, pos: np.ndarray,
                 extra: Mapping[str, np.ndarray] | None = None) -> dict[str, dict[str, int]]:
    """Per facet, the count of each value over the whole selection, before paging (`np.bincount`)."""
    out: dict[str, dict[str, int]] = {}
    for name in FACETS:
        if name in ("basis", "known_after_event", "in_span"):
            out[name] = {v: int(m.sum()) for v, m in _values(snap, name, pos, extra) if m.any()}
            continue
        col = {"kind": snap.kind, "family": snap.family, "coin": snap.coin}.get(name)
        if col is not None:
            names = {"kind": KINDS, "family": FAMILIES, "coin": snap.coins}[name]
            c = np.bincount(col[pos].astype(np.int64), minlength=len(names)) if len(pos) else np.zeros(0, int)
            out[name] = {names[i]: int(c[i]) for i in np.flatnonzero(c)}
        else:
            out[name] = {v: int(m.sum()) for v, m in _values(snap, name, pos)}
    return out


def facet_filter(snap: IndexSnapshot, pos: np.ndarray, facets: Mapping[str, frozenset[str]],
                 extra: Mapping[str, np.ndarray] | None = None) -> np.ndarray:
    """Keep rows matching every named facet (any of its values)."""
    keep = np.ones(len(pos), dtype=bool)
    for name, wanted in facets.items():
        hit = np.zeros(len(pos), dtype=bool)
        for v, m in _values(snap, name, pos, extra):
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


# --- multi-family spans (Slice 6, frozen 5.5; TT-59) ----------------------------------------------------------------

SPAN_FAMILIES: tuple[str, ...] = ("exchange", "official", "news", "protocol", "service-status", "governance",
                                  "supply")
SPAN_H_DEFAULT, SPAN_H_MIN, SPAN_H_MAX = 48, 6, 168
H_MS = 3_600_000
_GOV = KINDS.index("governance-vote")


def span_family(snap: IndexSnapshot, pos: np.ndarray) -> np.ndarray:
    """Per row, its span family code (`SPAN_FAMILIES`): the index family, with governance votes apart."""
    lut = np.array([SPAN_FAMILIES.index(f) for f in FAMILIES], dtype=np.int64)
    fam = lut[snap.family[pos].astype(np.int64)]
    return np.where(snap.kind[pos] == _GOV, SPAN_FAMILIES.index("governance"), fam)


def row_spans(times_ms: np.ndarray, fam: np.ndarray, h: int) -> list[tuple[int, int]]:
    """Index ranges [first, last] of one row's spans, events sorted by time: the sliding window of width 2H that
    starts at each event marks the events it holds when they are of at least two families; overlapping marked
    windows merge. The two-pointer scan written with numpy: the window's right end by `searchsorted`, and "two
    families inside" as "the next event of another family falls inside", from the family runs. O(n log n)."""
    if not SPAN_H_MIN <= h <= SPAN_H_MAX:
        raise ValueError(f"H is {SPAN_H_MIN} to {SPAN_H_MAX} hours")
    n = len(times_ms)
    if n < 2:
        return []
    t = np.asarray(times_ms, dtype=np.int64)
    f = np.asarray(fam, dtype=np.int64)
    right = np.searchsorted(t, t + 2 * h * H_MS, "right") - 1
    starts = np.r_[0, np.flatnonzero(f[1:] != f[:-1]) + 1]           # first index of each family run
    run_end = np.r_[starts[1:], n] - 1
    other = run_end[np.searchsorted(starts, np.arange(n), "right") - 1] + 1   # next event of another family
    q = np.flatnonzero(other <= right)
    if not len(q):
        return []
    ends = np.maximum.accumulate(right[q])
    new = np.r_[True, q[1:] > ends[:-1]]
    first = np.flatnonzero(new)
    last = np.r_[first[1:], len(q)] - 1
    return [(int(q[a]), int(ends[b])) for a, b in zip(first, last)]


def spans(snap: IndexSnapshot, pos: np.ndarray, *, h: int = SPAN_H_DEFAULT, market_lut: np.ndarray,
          include_market: bool = False) -> tuple[list[dict], np.ndarray]:
    """Spans per coin row and for the market-wide band (`row_id` "market-wide"), and the in-span mask over `pos`.
    Market-wide items count toward a coin row only with `include_market`. The family count is the only number."""
    in_span = np.zeros(len(pos), dtype=bool)
    if not len(pos):
        return [], in_span
    fam = span_family(snap, pos)
    start = snap.start_ms[pos]
    is_mkt = market_lut[snap.coin[pos]]
    groups: dict[str, np.ndarray] = {}
    mkt_idx = np.flatnonzero(is_mkt)
    if len(mkt_idx):
        groups["market-wide"] = mkt_idx
    coin_codes = np.unique(snap.coin[pos][~is_mkt])
    for c in coin_codes.tolist():
        own = np.flatnonzero((snap.coin[pos] == c) & ~is_mkt)
        groups[snap.coins[c]] = np.union1d(own, mkt_idx) if include_market else own
    out = []
    for row_id, idx in groups.items():
        idx = idx[np.lexsort((snap.id_ord[pos[idx]], start[idx]))]
        for a, b in row_spans(start[idx], fam[idx], h):
            members = idx[a:b + 1]
            in_span[members] = True
            out.append({"row_id": row_id, "start": int(start[members[0]]), "end": int(start[members[-1]]),
                        "families": [SPAN_FAMILIES[f] for f in sorted(set(fam[members].tolist()))],
                        "event_ids": [snap.id[k] for k in pos[members].tolist()]})
    out.sort(key=lambda s: (s["start"], s["row_id"]))
    return out, in_span


def page(pos: np.ndarray, number: int, size: int = PAGE_SIZE) -> tuple[np.ndarray, int]:
    """(rows of page `number` (1-based), page count)."""
    pages = max(1, math.ceil(len(pos) / size))
    return pos[(number - 1) * size:number * size], pages


# --- Screen events group (PT-UI-2b1 D-P2b-6; UI spec 7.1 group 4) ---------------------------------------------------

_UNLOCK = KINDS.index("unlock")
_NEWS = KINDS.index("news")
DAY_MS = 86_400_000


def _coin_lut(snap: IndexSnapshot, coins: Sequence[str]) -> np.ndarray:
    """Snapshot coin code -> index in `coins` (-1: not asked)."""
    lut = np.full(max(len(snap.coins), 1), -1, dtype=np.int64)
    index = {c: i for i, c in enumerate(snap.coins)}
    for j, cid in enumerate(coins):
        if cid in index:
            lut[index[cid]] = j
    return lut


def coin_family_counts(snap: IndexSnapshot, pos: np.ndarray, coins: Sequence[str],
                       families: Sequence[str]) -> np.ndarray:
    """Rows of `pos` (already windowed and `known_mask`ed) per (coin, family), int64 `[len(coins), len(families)]`.
    A row counts once for each coin in its tags (the timetable's membership, `tag_ptr`/`tag_coin`); a row whose
    tags name no asked coin (a market-wide row without coin tags) counts for none. One `bincount`."""
    out_shape = (len(coins), len(families))
    if not len(pos) or not len(coins) or not len(families):
        return np.zeros(out_shape, dtype=np.int64)
    fam_lut = np.full(len(FAMILIES), -1, dtype=np.int64)
    for j, f in enumerate(families):
        fam_lut[FAMILIES.index(f)] = j
    fam = fam_lut[snap.family[pos]]
    keep = fam >= 0
    pos, fam = pos[keep], fam[keep]
    lo, hi = snap.tag_ptr[pos].astype(np.int64), snap.tag_ptr[pos + 1].astype(np.int64)
    n = hi - lo
    if not n.sum():
        return np.zeros(out_shape, dtype=np.int64)
    row = np.repeat(np.arange(len(pos), dtype=np.int64), n)
    off = np.arange(int(n.sum()), dtype=np.int64) - np.repeat(np.cumsum(n) - n, n)
    coin = _coin_lut(snap, coins)[snap.tag_coin[np.repeat(lo, n) + off].astype(np.int64)]
    hit = coin >= 0
    pair = np.unique(row[hit] * len(coins) + coin[hit])               # a coin tagged twice on one row counts once
    cell = (pair % len(coins)) * len(families) + fam[pair // len(coins)]
    return np.bincount(cell, minlength=len(coins) * len(families)).reshape(out_shape)


def next_unlocks(snap: IndexSnapshot, coins: Sequence[str], at_ms: int, asof_ms: int | None) -> np.ndarray:
    """Per coin, the position of its next scheduled unlock, -1 for none: the coin's `unlock` rows kept by
    `known_mask` at `asof` with `end_ms` on or after the UTC day start of `at` (Pair evidence's `(end or date) >=
    today`: a month or quarter unlock still open counts, so does one dated today); earliest start, ties by `id_ord`."""
    out = np.full(len(coins), -1, dtype=np.int64)
    pos = np.flatnonzero(snap.kind == _UNLOCK).astype(np.int64)
    if not len(pos) or not len(coins):
        return out
    day0 = at_ms - at_ms % DAY_MS
    pos = pos[known_mask(snap, pos, asof_ms) & (snap.end_ms[pos] >= day0)]
    coin = _coin_lut(snap, coins)[snap.coin[pos].astype(np.int64)]
    pos, coin = pos[coin >= 0], coin[coin >= 0]
    if not len(pos):
        return out
    o = np.lexsort((snap.id_ord[pos], snap.start_ms[pos], coin))
    pos, coin = pos[o], coin[o]
    first = np.r_[True, coin[1:] != coin[:-1]]
    out[coin[first]] = pos[first]
    return out
