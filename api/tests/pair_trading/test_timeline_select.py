"""Timetable v2 Slice 1a selection core (TT-2, TT-6 core, TT-1 CI smoke): index slices equal brute-force filtering
for 1,000 random windows and `asof` values over points, short spans, five two-year spans, open ends and revisions with
ties and tombstones (boundaries as explicit examples); facet counts and paging partition the selection; the 731-day
query over the 20,000-event fixture is timed (recorded, not a gate on CI hardware)."""
from __future__ import annotations

import random
import time

import numpy as np
from hypothesis import example, given, settings
from hypothesis import strategies as st

from api.analytics.pair_trading import timeline_select as sel
from api.analytics.pair_trading import timeline_wire as wire
from api.analytics.pair_trading.timeline_index import INT64_MAX, KINDS
from api.models.pair_trading.timeline import EVENT_KINDS
from api.tests.pair_trading import timeline_v2_world as w

DAY = 86_400_000


def _fixture() -> tuple[list[dict], object]:
    rnd = random.Random(7)
    rows = []
    for i in range(300):                                                    # points and short spans
        s = rnd.randrange(0, 800) * DAY // 4
        rows.append({"id": f"p{i}", "start": s, "end": s + rnd.choice((0, 0, 3_600_000, 5 * DAY)),
                     "known": s - rnd.randrange(-5, 30) * DAY, "kind": rnd.choice(KINDS[:5]),
                     "coin": rnd.choice(("a", "b", "c", "market-wide:x"))})
    for i in range(5):                                                      # two-year spans
        s = rnd.randrange(0, 100) * DAY
        rows.append({"id": f"long{i}", "start": s, "end": s + 730 * DAY, "known": s, "kind": "governance-vote"})
    for i in range(4):                                                      # open ends
        rows.append({"id": f"open{i}", "start": rnd.randrange(0, 150) * DAY, "end": INT64_MAX, "known": 0,
                     "kind": "service-incident"})
    for e in range(40):                                                     # revisions, ties and tombstones
        known, s = rnd.randrange(0, 60) * DAY, rnd.randrange(0, 200) * DAY
        for rev in range(rnd.randrange(1, 5)):
            known += rnd.choice((0, DAY, 3 * DAY))
            tomb = rev > 0 and rnd.random() < 0.2
            rows.append({"id": f"u{e}", "start": s + rev * DAY * rnd.choice((0, 1, -1)), "known": known, "rev": rev,
                         "tomb": tomb, "kind": "unlock", "coin": "a", "part": rev % 2})
    return rows, w.snapshot(rows)


ROWS, SNAP = _fixture()


def _brute(rows, q0, q1, kinds, coins, asof):
    best = {}
    for r in rows:
        if asof is not None and r["known"] > asof:
            continue
        cur = best.get(r["id"])
        if cur is None or (r["known"], r.get("rev", 0)) > (cur["known"], cur.get("rev", 0)):
            best[r["id"]] = r
    out = set()
    for r in best.values():
        end = r.get("end", r["start"])
        if (not r.get("tomb") and r["start"] <= q1 and end >= q0 and r.get("kind", "listing") in kinds
                and (coins is None or r.get("coin", "coin-a") in coins)):
            out.add((r["id"], r.get("rev", 0)))
    return out


def _got(q0, q1, kinds, coins, asof):
    codes = None if coins is None else frozenset(SNAP.coins.index(c) for c in coins if c in SNAP.coins)
    q = sel.TimelineQuery(lo_ms=q0, hi_ms=q1, kinds=frozenset(KINDS.index(k) for k in kinds), coins=codes,
                          asof_ms=asof)
    pos = sel.select(SNAP, q)
    assert np.all(np.diff(pos) > 0)                                         # snapshot (date) order, no repeats
    return {(SNAP.id[k], int(SNAP.rev_seq[k])) for k in pos}


_kinds = st.sets(st.sampled_from(KINDS), min_size=1)
_coins = st.one_of(st.none(), st.sets(st.sampled_from(("a", "b", "c", "market-wide:x", "coin-a"))))


@settings(max_examples=1000)
@given(q0=st.integers(-10, 900).map(lambda d: d * DAY // 4), width=st.integers(0, 731 * 4).map(lambda d: d * DAY // 4),
       kinds=_kinds, coins=_coins, asof=st.one_of(st.none(), st.integers(-10, 400).map(lambda d: d * DAY // 2)))
@example(q0=50 * DAY, width=0, kinds=set(KINDS), coins=None, asof=None)
def test_slices_equal_brute_force(q0, width, kinds, coins, asof):
    q1 = q0 + width
    assert _got(q0, q1, kinds, coins, asof) == _brute(ROWS, q0, q1, kinds, coins, asof)


def test_boundaries_start_equals_q1_and_end_equals_q0():
    for r in ROWS[:50]:
        end = r.get("end", r["start"])
        if end == INT64_MAX:
            continue
        for q0, q1 in ((r["start"] - DAY, r["start"]), (end, end + DAY)):    # start == q1, end == q0
            got = _got(q0, q1, set(KINDS), None, None)
            assert got == _brute(ROWS, q0, q1, set(KINDS), None, None)
            if not r.get("tomb") and "rev" not in r:
                assert (r["id"], 0) in got


def test_facets_count_the_whole_selection_and_pages_partition_it():
    q = sel.TimelineQuery(lo_ms=0, hi_ms=300 * DAY, kinds=frozenset(range(len(KINDS))))
    pos = sel.select(SNAP, q)
    counts = sel.facet_counts(SNAP, pos)
    assert sum(counts["kind"].values()) == sum(counts["coin"].values()) == len(pos)
    assert counts["known_after_event"].get("true", 0) + counts["known_after_event"].get("false", 0) == len(pos)
    for sort in ("date", "coin", "kind"):
        for direction in ("asc", "desc"):
            ordered = sel.order(SNAP, pos, sort, direction)
            n, seen = 1, []
            while True:
                rows, total_pages = sel.page(ordered, n)
                seen += rows.tolist()
                if n >= total_pages:
                    break
                n += 1
            assert sorted(seen) == sorted(pos.tolist()) and len(seen) == len(set(seen))
    kept = sel.facet_filter(SNAP, pos, {"kind": frozenset({"unlock"})})
    assert len(kept) == counts["kind"].get("unlock", 0)


def test_731_day_query_over_the_20000_event_fixture_is_timed(seeded, tmp_path, monkeypatch):
    now = w.utc(2026, 12, 12, 12)
    w.big_world(tmp_path, monkeypatch, now)
    m = w.manager(now)
    rnd = random.Random(1)
    times = []
    for _ in range(200):
        days = rnd.randrange(1, 732)
        end = now.date() - __import__("datetime").timedelta(days=rnd.randrange(0, 60))
        start = end - __import__("datetime").timedelta(days=days)
        p = wire.ViewParams(start=start.isoformat(), end=end.isoformat(), default=False, long=None, short=None,
                            narr=(), kinds=EVENT_KINDS)
        t = time.perf_counter()
        wire.timeline_payload(m.current, m.status, p, now)
        times.append((time.perf_counter() - t) * 1000)
    times.sort()
    print(f"\n[TT-1 CI smoke] 200 random windows (1-731 d), 20,000-event fixture: p50 {times[100]:.1f} ms, "
          f"p95 {times[189]:.1f} ms (budget 50 ms on owner data; recorded, not a gate here)")
