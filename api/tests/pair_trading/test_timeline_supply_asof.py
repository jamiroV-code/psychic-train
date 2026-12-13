"""Timetable v2 Slice 1a unlock size "as known on" (T1a-15; slice spec 4.6.1, CR-1a-12): for every (unlock row,
supply day) pair of a fake-codec archive the snapshot's size equals Phase 06 `pct_circulating` on
`load_supply(coin, now = start of asof's UTC day - 1 ms)` (value to 1e-12 relative, same state and reason) and Phase
07 `draw_scale`; live sizes equal `load_supply(coin, now)`; and no supply day after `asof` changes any value at
`asof`. The archive holds a coin present from its first day, a coin first archived later, a coin never returned, a
day with an unreadable member and a stale figure."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import MappingProxyType

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from api.analytics.pair_trading import timeline as v1
from api.analytics.pair_trading import timeline_supply as ts
from api.analytics.pair_trading import unlock_measures as um
from api.data.pair_trading import supply_archive as sa
from api.tests.pair_trading import timeline_v2_world as w

NOW = w.utc(2026, 12, 12, 15)
D = [date(2026, 11, 25), date(2026, 11, 26), date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 2)]


@pytest.fixture
def world(seeded, monkeypatch):
    w.setup(monkeypatch)
    w.curated_day(date(2026, 11, 24), {
        "early-fixture": [w.unlock_ev("e1", "2026-12-20", tokens="2500000"),
                          w.unlock_ev("e2", "2027-02", precision="month", end="2027-02-28", tokens="125.5")],
        "late-fixture": [w.unlock_ev("l1", "2027-01-10", tokens="7000000")],
        "never-fixture": [w.unlock_ev("n1", "2027-01-10", tokens="10")]})
    w.supply_day(D[0], {"early-fixture": "400000000"})
    w.supply_day(D[1], {"early-fixture": "410000000"}, observed="2026-11-20T10:00:00Z")      # stale figure
    sa.write_member(um.SUPPLY_SOURCE, D[2], "supply_inputs.json", b"not-the-codec", {}, run_date=D[2])   # unreadable
    w.supply_day(D[3], {"early-fixture": "420000000", "late-fixture": "0"})
    w.supply_day(D[4], {"early-fixture": "430000000.5", "late-fixture": "90000000"})
    sa.clear_cache()
    return w.manager(NOW).current


def _unlocks(snap):
    return [(snap.coins[snap.coin[k]], snap.partitions[snap.seg_part[k]].amount[snap.seg_idx[k]], int(k))
            for k in range(snap.n) if snap.kind[k] == 0 and not snap.tombstone[k]]


def _asofs():
    """Day starts: the reference `now` (1 ms before) then dates staleness as `asof` does, to the millisecond."""
    out = [w.ms("2026-11-24T00:00:00Z")]                         # before the archive's first day is known
    for d in D:
        start = w.ms(f"{d.isoformat()}T00:00:00Z")
        out += [start, start + ts.DAY_MS]                        # day D itself is not known yet; D+1 00:00 it is
    return out


def _rel(a: float, b: float) -> float:
    return abs(a - b) / abs(b)


def test_size_at_asof_equals_phase_06_for_every_unlock_row_and_supply_day(world):
    snap = world
    rows = _unlocks(snap)
    assert {r[0] for r in rows} == {"early-fixture", "late-fixture", "never-fixture"}
    seen = set()
    for asof in _asofs():
        coins = np.array([snap.coin[k] for _, _, k in rows], dtype=np.uint16)
        toks = np.array([snap.tokens[k] for _, _, k in rows])
        vec, vscale = ts.sizes(snap.supply_archive, snap.supply, coins, toks, asof, live=False)
        for i, (cid, amount, k) in enumerate(rows):
            day_start = asof - asof % ts.DAY_MS
            ref_in = um.load_supply(cid, datetime.fromtimestamp((day_start - 1) / 1000, tz=timezone.utc))
            ref = um.pct_circulating(amount, ref_in)
            got = ts.sourced(snap.supply_archive, snap.supply[int(snap.coin[k])], amount, asof, live=False)
            assert (got["state"], got["reason"]) == (ref.state, ref.reason), (cid, asof, got, ref)
            seen.add((ref.state, ref.reason.split(" on ")[0]))
            if ref.value is None:
                assert got["value"] is None and np.isnan(vec[i]) and np.isnan(vscale[i])
            else:
                assert _rel(got["value"], ref.value) <= 1e-12 and _rel(vec[i], ref.value) <= 1e-12
                assert ts.draw_scale(got) == pytest.approx(v1.draw_scale(ref), rel=1e-12)
                assert vscale[i] == pytest.approx(v1.draw_scale(ref), rel=1e-12)
    assert {("unavailable-input", um.NO_SNAPSHOT), ("missing", um.NOT_RETURNED),
            ("source-unavailable", "stored CoinGecko file unreadable"), ("unavailable-input", um.NO_CIRC),
            ("ok", "")} <= seen


def test_before_a_coins_first_day_the_size_is_null_with_phase_06s_state_and_reason(world):
    snap = world
    late = snap.supply[snap.coins.index("late-fixture")]
    before_archive = ts.sourced(snap.supply_archive, late, "7000000", w.ms("2026-11-25T23:00:00Z"), live=False)
    assert (before_archive["value"], before_archive["state"], before_archive["reason"]) == (
        None, "unavailable-input", um.NO_SNAPSHOT)
    after = ts.sourced(snap.supply_archive, late, "7000000", w.ms("2026-11-27T00:00:00Z"), live=False)
    assert (after["value"], after["state"], after["reason"]) == (
        None, "missing", f"{um.NOT_RETURNED} on 2026-11-26")   # the newest day known at asof; never another figure


def test_stale_against_asof_as_phase_06_against_now(world):
    snap = world
    early = snap.supply[snap.coins.index("early-fixture")]
    got = ts.sourced(snap.supply_archive, early, "2500000", w.ms("2026-11-27T00:00:00Z"), live=False)
    assert (got["state"], got["reason"]) == ("stale", "supply snapshot of 2026-11-26")


def test_live_sizes_equal_load_supply_at_now_exactly(world):
    snap = world
    for cid, amount, k in _unlocks(snap):
        ref = um.pct_circulating(amount, um.load_supply(cid, NOW))
        got = ts.sourced(snap.supply_archive, snap.supply[int(snap.coin[k])], amount, ts.now_ms(NOW), live=True)
        assert got == ref.model_dump(mode="json"), cid
        if ref.value is None:
            assert np.isnan(snap.live_size_pct[k]) and np.isnan(snap.live_scale[k])
        else:
            assert _rel(snap.live_size_pct[k], ref.value) <= 1e-12
            assert snap.live_scale[k] == pytest.approx(v1.draw_scale(ref), rel=1e-12)


# --- no look-ahead (property) ------------------------------------------------------------------------------------

def _day(i: int, recs: dict[str, str | None], bad: bool = False) -> ts.SupplyDay:
    d = date(2026, 1, 1) + timedelta(days=i)
    if bad:
        return ts.SupplyDay(d, ts.UNREADABLE, "stored CoinGecko file unreadable", MappingProxyType({}))
    return ts.SupplyDay(d, ts.OK, "", MappingProxyType({c: (v, f"{d.isoformat()}T10:00:00Z", None)
                                                        for c, v in recs.items()}))


_supply = st.one_of(st.none(), st.integers(1, 10**12).map(str))
_days = st.lists(st.tuples(st.integers(0, 60), st.dictionaries(st.sampled_from(["a", "b"]), _supply, max_size=2),
                           st.booleans()), min_size=1, max_size=8, unique_by=lambda t: t[0])


@given(days=_days, asof_day=st.integers(-1, 62), offset_h=st.integers(0, 23),
       change=st.tuples(st.integers(0, 70), st.dictionaries(st.sampled_from(["a", "b"]), _supply, max_size=2),
                        st.booleans()))
def test_no_supply_day_after_asof_changes_a_value_at_asof(days, asof_day, offset_h, change):
    coins = {0: "a", 1: "b"}
    asof = ts.day_ms(date(2026, 1, 1) + timedelta(days=asof_day)) + offset_h * 3_600_000
    base = [_day(i, r, bad) for i, r, bad in days]
    later_day = _day(*change[:2], bad=change[2])
    if ts.day_ms(later_day.day) + ts.DAY_MS <= asof:
        return                                                    # only days not yet known at asof may change
    changed = [d for d in base if d.day != later_day.day] + [later_day]
    coin = np.array([0, 1, 0], dtype=np.uint16)
    tokens = np.array([1e6, 5e5, 3.0])
    out = []
    for ds in (base, changed):
        arch, hist = ts.build(ds, coins, {}, 172800)
        size, scale = ts.sizes(arch, hist, coin, tokens, asof, live=False)
        exact = [ts.sourced(arch, hist[c], t, asof, live=False) for c, t in ((0, "1000000"), (1, "500000"))]
        out.append((size.tolist(), scale.tolist(), exact))
    assert repr(out[0]) == repr(out[1])
