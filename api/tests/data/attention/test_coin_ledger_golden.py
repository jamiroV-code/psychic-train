"""Golden vectors GV-1 to GV-7 and rolling-probation edge cases (AC-B1, AC-B2, OT-16)."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from api.data.attention import coin_ledger as cl
from api.data.attention.onboarding_settings import Settings
from api.tests.network_guard import deny_network

S = Settings()
D0 = date(2026, 11, 1)


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def snap(day: int, placed: dict[str, int | None] | None = None, n: int = 120) -> dict:
    """120 filler coins at their ranks; `placed` moves the named ids to the given rank (None = absent)."""
    placed = placed or {}
    order = [f"fill-{i}" for i in range(1, n + 1)]
    for cid, rank in placed.items():
        if rank is not None:
            order.insert(rank - 1, cid)
    order = order[:max(n, 0)]
    return {"date": (D0 + timedelta(days=day)).isoformat(),
            "coins": [{"id": cid, "symbol": cid.upper().replace("-", "_"), "rank": i + 1}
                      for i, cid in enumerate(order)]}


def run(days: list[dict], ledger=None, settings=S) -> dict:
    led = ledger or cl.empty()
    for s in days:
        led = cl.advance(led, s, settings).ledger
    return led


# Each vector is (id, list of (1-indexed calendar day, rank_or_None), expected_join_day_or_None).
# Missing calendar days represent "no snapshot taken that day" (e.g. GV-7 days 7-8).
GOLDEN_VECTORS = [
    ("GV-1", list(enumerate([99, 101, 98, 103, 100, 97, 102, 99, 104, 98, 101, 96, 99, 97], 1)), 12),
    ("GV-2", [(d, 90) for d in range(1, 14)] + [(14, 101), (15, 90)], 12),
    ("GV-3", [(1, 80), (2, 70), (3, 65), (4, 72), (5, 90), (6, 110), (7, 130), (8, None), (9, None)], None),
    ("GV-4", list(enumerate([100, 106, 99, 108, 98, 97, 112, 96, 95, 94, 93, 92, 91, 90], 1)), 14),
    ("GV-5", [(1, 90), (2, 90), (3, 121)] + [(d, 90) for d in range(4, 20)], 17),
    ("GV-6", [(d, 90) for d in range(1, 5)] + [(5, None)] + [(d, 90) for d in range(6, 22)], 19),
    ("GV-7", [(d, 95) for d in range(1, 7)] + [(d, 95) for d in range(9, 15)], 13),
]


@pytest.mark.parametrize("vid, schedule, join_day", GOLDEN_VECTORS, ids=[v[0] for v in GOLDEN_VECTORS])
def test_golden_vectors(vid, schedule, join_day):
    led = cl.empty()
    joined_on: int | None = None
    prev_state: str | None = None
    for cal_day, rank in schedule:
        res = cl.advance(led, snap(cal_day - 1, {"coin": rank}), S)
        led = res.ledger
        e = led["coins"].get("coin")
        state = e["state"] if e else None
        if join_day is not None and cal_day == join_day:
            assert prev_state == "watching", f"{vid}: expected watching before day {join_day}, got {prev_state}"
            assert state == "member", f"{vid}: expected member on day {join_day}, got {state}"
            assert ("joined", "coin") in res.events
            joined_on = cal_day
            break
        if join_day is not None and cal_day < join_day:
            assert state == "watching", f"{vid}: expected watching on day {cal_day}, got {state}"
        if join_day is None:
            assert state != "member", f"{vid}: should never join, joined on day {cal_day}"
        prev_state = state
    assert joined_on == join_day


def test_boundary_climbers_and_an_eight_day_hype_that_fades_never_join():
    # Hovering at 106..115 after day-1 entry at 100 never reaches 11 hits <= 105
    climber = [snap(0, {"c": 100})] + [snap(d, {"c": 106 + (d % 5)}) for d in range(1, 25)]
    assert run(climber)["coins"]["c"]["state"] == "watching"
    # 8-day hype at rank 50 then fading to 115..119 never joins
    hype = [snap(d, {"h": 50}) for d in range(8)] + [snap(d, {"h": 115}) for d in range(8, 25)]
    assert run(hype)["coins"]["h"]["state"] == "watching"


def test_span_is_inclusive_so_eleven_hits_in_eleven_days_waits_one_more_day():
    led = run([snap(d, {"x": 50}) for d in range(11)])
    assert led["coins"]["x"]["state"] == "watching"
    led = run([snap(11, {"x": 50})], led)
    assert led["coins"]["x"]["state"] == "member"


def test_a_null_rank_disqualifies_and_a_missing_snapshot_day_is_neutral():
    # A null rank (absent from snapshot) disqualifies until it leaves the 14-snapshot window
    led = run([snap(d, {"x": 50}) for d in range(4)] + [snap(4, {"x": None})]
              + [snap(d, {"x": 50}) for d in range(5, 18)])
    assert led["coins"]["x"]["state"] == "watching"
    led = run([snap(18, {"x": 50})], led)
    assert led["coins"]["x"]["state"] == "member"

    # A missing snapshot day (no call for day 5) is neutral: joins on 11th snapshot (day 12, cal_day 12 -> span 12)
    days = [snap(d, {"y": 50}) for d in range(12) if d != 5]
    assert len(days) == 11
    assert run(days)["coins"]["y"]["state"] == "member"


def test_today_above_105_blocks_the_join_even_with_eleven_hits():
    # 11 hits at rank 50 (days 0..10), day 11 is rank 108 -> span is 12 and hits == 11, but today > 105 blocks join
    days = [snap(d, {"x": 50}) for d in range(11)] + [snap(11, {"x": 108})]
    led = run(days)
    assert led["coins"]["x"]["state"] == "watching"
    # Day 12 back at 105 -> joins
    led = run([snap(12, {"x": 105})], led)
    assert led["coins"]["x"]["state"] == "member"


def test_advancing_twice_for_the_same_snapshot_day_changes_nothing():
    led = run([snap(0, {"x": 50})])
    first_recent = list(led["coins"]["x"]["recent"])
    res = cl.advance(led, snap(0, {"x": 50}), S)
    assert res.status == "same-date"
    assert res.ledger is led
    assert res.ledger["coins"]["x"]["recent"] == first_recent


def test_recent_never_exceeds_14_entries():
    # Stay watching for 20 days (rank 108 after initial entry at 50)
    days = [snap(0, {"x": 50})] + [snap(d, {"x": 108}) for d in range(1, 25)]
    led = run(days)
    assert led["coins"]["x"]["state"] == "watching"
    assert len(led["coins"]["x"]["recent"]) == 14


def test_exit_cases_member_inactive_after_7_outside_120_and_inactive_since_is_set():
    led = run([snap(d, {"m": 40}) for d in range(12)])
    assert led["coins"]["m"]["state"] == "member"
    for d in range(12, 18):
        led = cl.advance(led, snap(d, {"m": None}), S).ledger
    assert led["coins"]["m"]["state"] == "member"
    res = cl.advance(led, snap(18, {"m": None}), S, stamp="2026-11-19T07:40:00Z")
    assert ("inactive", "m") in res.events
    assert res.ledger["coins"]["m"]["state"] == "inactive"
    assert res.ledger["coins"]["m"]["inactive_since"] == "2026-11-19T07:40:00Z"


def test_returning_inactive_coin_restarts_probation_and_clears_recent():
    led = run([snap(d, {"m": 40}) for d in range(12)])
    for d in range(12, 19):
        led = cl.advance(led, snap(d, {"m": None}), S, stamp="2026-11-19T07:40:00Z").ledger
    assert led["coins"]["m"]["state"] == "inactive"
    res = cl.advance(led, snap(25, {"m": 80}), S)
    assert ("returned", "m") in res.events
    e = res.ledger["coins"]["m"]
    assert e["state"] == "watching"
    assert "inactive_since" not in e
    assert len(e["recent"]) == 1


def test_returning_coin_day_one_is_hit_one():
    led = run([snap(d, {"m": 40}) for d in range(12)])
    for d in range(12, 19):
        led = cl.advance(led, snap(d, {"m": None}), S).ledger
    assert led["coins"]["m"]["state"] == "inactive"
    day1 = (D0 + timedelta(days=25)).isoformat()
    led = cl.advance(led, snap(25, {"m": 80}), S).ledger
    e = led["coins"]["m"]
    assert e["recent"] == [{"d": day1, "r": 80}]
    assert "inactive_since" not in e
    assert e["consecutive_top100"] == 1
    # Day 2 of return -> 2 hits
    led = cl.advance(led, snap(26, {"m": 85}), S).ledger
    assert len(led["coins"]["m"]["recent"]) == 2
    # Days 3..11 -> still watching; day 12 -> member
    for d in range(27, 36):
        led = cl.advance(led, snap(d, {"m": 85}), S).ledger
    assert led["coins"]["m"]["state"] == "watching"
    led = cl.advance(led, snap(36, {"m": 85}), S).ledger
    assert led["coins"]["m"]["state"] == "member"


def test_watching_coin_outside_120_for_7_snapshots_emits_dropped_and_is_deleted():
    led = run([snap(0, {"w": 50})] + [snap(d, {"w": None}) for d in range(1, 7)])
    assert "w" in led["coins"]
    res = cl.advance(led, snap(7, {"w": None}), S)
    assert "w" not in res.ledger["coins"]
    assert ("dropped", "w") in res.events
    assert len(res.dropped) == 1
    assert res.dropped[0]["coin_id"] == "w"
    assert res.dropped[0]["symbol"] == "W"


def test_settings_drive_the_numbers_for_the_rule():
    custom = Settings(probation_days=5, probation_hits=4, probation_rank=108, probation_span_days=4, exit_days=2)
    # 3 hits at 107 -> watching; 4th hit on day 4 -> member
    led = run([snap(0, {"x": 90}), snap(1, {"x": 107}), snap(2, {"x": 107})], settings=custom)
    assert led["coins"]["x"]["state"] == "watching"
    led = run([snap(3, {"x": 107})], led, settings=custom)
    assert led["coins"]["x"]["state"] == "member"
