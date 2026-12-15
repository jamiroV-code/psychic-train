"""WP6 Step 59: Rolling spacing state machine, re-anchor, and DST tests (AC-4, FR-12, Pin 1)."""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _utc(y: int, m: int, d: int, hh: int, mm: int = 0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=timezone.utc)


def _gap_and_dev(a: datetime, b: datetime) -> tuple[float, float]:
    gap_min = (b - a).total_seconds() / 60.0
    k = round(gap_min / (24 * 60))
    dev_min = abs(gap_min - k * 24 * 60)
    return gap_min, dev_min


def test_first_late_run_costs_two_days_once():
    from api.data.attention.spacing import counted_points

    pts = [
        (_utc(2026, 12, 1, 10, 30), 1.0),
        (_utc(2026, 12, 2, 6, 40), 2.0),
        (_utc(2026, 12, 3, 6, 40), 3.0),
        (_utc(2026, 12, 4, 6, 40), 4.0),
        (_utc(2026, 12, 5, 6, 40), 5.0),
    ]
    out = counted_points(pts)
    assert [p.counted for p in out] == [True, False, False, True, True]


def test_normal_runs_after_reanchor_are_counted():
    from api.data.attention.spacing import counted_points

    pts = [
        (_utc(2026, 12, 1, 10, 30), 1.0),
        (_utc(2026, 12, 2, 6, 40), 2.0),
        (_utc(2026, 12, 3, 6, 40), 3.0),
        (_utc(2026, 12, 4, 6, 40), 4.0),
        (_utc(2026, 12, 5, 6, 40), 5.0),
        (_utc(2026, 12, 6, 6, 40), 6.0),
    ]
    out = counted_points(pts)
    assert [p.counted for p in out] == [True, False, False, True, True, True]


def test_reanchor_keeps_the_segment_and_the_earlier_counted_points():
    from api.data.attention.spacing import counted_points, latest_segment

    base = _utc(2026, 9, 1, 10, 30)
    pts = [(base, 1.0)]
    for i in range(1, 92):
        pts.append((_utc(2026, 9, 1, 6, 40) + timedelta(days=i), float(i + 1)))
    out = counted_points(pts)
    assert all(p.segment == 1 for p in out)
    seg = latest_segment(out)
    assert len(seg) == 90
    assert seg[0].window_end == base


def test_reanchor_does_not_restart_the_history_gate_via_rolling_points(isolated_cache, monkeypatch):
    from api.data.attention import registry, web_evidence

    pts: list[tuple] = []
    ev_rows: dict = {}
    d0 = _utc(2026, 9, 1, 6, 40)
    for i in range(89):
        t = d0 + timedelta(days=i)
        pts.append((t.date(), float(i + 1)))
        ev_rows[t.date()] = web_evidence.EvidenceRow(
            date=t.date(),
            value=float(i + 1),
            n=1,
            span_hours=24.0,
            capped=False,
            pagecap=False,
            spike=False,
            method="m",
            collected_at=t,
            backfilled=False,
            extra={"window_end_utc": t.isoformat(), "counted": True},
        )
    # Shift schedule by -3h for 3 consecutive days (re-anchor on the 3rd, still segment 1)
    for j in range(3):
        t = d0 + timedelta(days=89 + j, hours=-3)
        pts.append((t.date(), 100.0 + j))
        ev_rows[t.date()] = web_evidence.EvidenceRow(
            date=t.date(),
            value=100.0 + j,
            n=1,
            span_hours=24.0,
            capped=False,
            pagecap=False,
            spike=False,
            method="m",
            collected_at=t,
            backfilled=False,
            extra={"window_end_utc": t.isoformat(), "counted": j == 2},
        )

    monkeypatch.setattr(registry, "read_series", lambda source, sym, today, min_days=None: type(
        "_S", (), {"points": pts, "state": "ok", "as_of": pts[-1][0], "source": source, "counts_from": None}
    )())
    monkeypatch.setattr(web_evidence, "read_rows", lambda source, sym: ev_rows)

    counted = registry.rolling_points("test_rolling", "BTC", (d0 + timedelta(days=91)).date())
    assert len(counted) == 90


def test_same_day_duplicate_is_context_only_and_does_not_advance_run():
    from api.data.attention.spacing import counted_points

    pts = [
        (_utc(2026, 12, 1, 6, 40), 1.0),
        (_utc(2026, 12, 1, 10, 0), 1.1),  # k=0 duplicate
        (_utc(2026, 12, 1, 14, 0), 1.2),  # k=0 duplicate
        (_utc(2026, 12, 1, 17, 0), 1.3),  # k=0 duplicate
        (_utc(2026, 12, 2, 6, 40), 2.0),  # still 24h from anchor -> counted
    ]
    out = counted_points(pts)
    assert [p.counted for p in out] == [True, False, False, False, True]


def test_cet_to_cest_shift_is_a_23h_gap_and_counted():
    from api.data.attention.spacing import counted_points

    a = _utc(2027, 3, 27, 6, 40)
    b = _utc(2027, 3, 28, 5, 40)
    gap_min, dev_min = _gap_and_dev(a, b)
    assert gap_min == 23 * 60
    assert dev_min == 60
    out = counted_points([(a, 1.0), (b, 2.0)])
    assert [p.counted for p in out] == [True, True]


def test_cest_to_cet_shift_is_a_25h_gap_and_counted():
    from api.data.attention.spacing import counted_points

    a = _utc(2027, 10, 30, 5, 40)
    b = _utc(2027, 10, 31, 6, 40)
    gap_min, dev_min = _gap_and_dev(a, b)
    assert gap_min == 25 * 60
    assert dev_min == 60
    out = counted_points([(a, 1.0), (b, 2.0)])
    assert [p.counted for p in out] == [True, True]


def test_cet_to_cest_run_40_minutes_early_deviates_100_minutes_and_is_context_only():
    from api.data.attention.spacing import counted_points

    a = _utc(2027, 3, 27, 6, 40)
    b = _utc(2027, 3, 28, 5, 0)
    gap_min, dev_min = _gap_and_dev(a, b)
    assert gap_min == 22 * 60 + 20
    assert dev_min == 100
    out = counted_points([(a, 1.0), (b, 2.0)])
    assert [p.counted for p in out] == [True, False]


def test_cest_to_cet_run_40_minutes_late_deviates_100_minutes_and_is_context_only():
    from api.data.attention.spacing import counted_points

    a = _utc(2027, 10, 30, 5, 40)
    b = _utc(2027, 10, 31, 7, 20)
    gap_min, dev_min = _gap_and_dev(a, b)
    assert gap_min == 25 * 60 + 40
    assert dev_min == 100
    out = counted_points([(a, 1.0), (b, 2.0)])
    assert [p.counted for p in out] == [True, False]


def test_next_day_after_a_dst_context_run_deviates_60_minutes_and_is_counted():
    from api.data.attention.spacing import counted_points

    # CET -> CEST
    a1 = _utc(2027, 3, 27, 6, 40)
    b1 = _utc(2027, 3, 28, 5, 0)
    c1 = _utc(2027, 3, 29, 5, 40)
    gap1, dev1 = _gap_and_dev(a1, c1)
    assert gap1 == 47 * 60 and dev1 == 60
    assert [p.counted for p in counted_points([(a1, 1.0), (b1, 2.0), (c1, 3.0)])] == [True, False, True]

    # CEST -> CET
    a2 = _utc(2027, 10, 30, 5, 40)
    b2 = _utc(2027, 10, 31, 7, 20)
    c2 = _utc(2027, 11, 1, 6, 40)
    gap2, dev2 = _gap_and_dev(a2, c2)
    assert gap2 == 49 * 60 and dev2 == 60
    assert [p.counted for p in counted_points([(a2, 1.0), (b2, 2.0), (c2, 3.0)])] == [True, False, True]


def test_dst_shift_does_not_accumulate():
    from api.data.attention.spacing import counted_points

    pts = [
        (_utc(2027, 3, 27, 6, 40), 1.0),
        (_utc(2027, 3, 28, 5, 40), 2.0),
        (_utc(2027, 3, 29, 5, 40), 3.0),
        (_utc(2027, 10, 30, 5, 40), 4.0),  # gap > 3d -> new segment
        (_utc(2027, 10, 31, 6, 40), 5.0),
        (_utc(2027, 11, 1, 6, 40), 6.0),
    ]
    out = counted_points(pts)
    assert all(p.counted for p in out)


def test_a_skipped_day_stays_missing_and_is_not_shifted():
    from api.data.attention.spacing import counted_points

    pts = [
        (_utc(2026, 12, 1, 6, 40), 1.0),
        (_utc(2026, 12, 3, 6, 40), 3.0),  # k=2, day 2 missing
        (_utc(2026, 12, 6, 6, 40), 6.0),  # k=3, days 4-5 missing
    ]
    out = counted_points(pts)
    assert len(out) == 3
    assert all(p.counted for p in out)
    assert [p.window_end for p in out] == [t for t, _ in pts]


def test_gap_over_three_days_opens_a_new_segment_without_bridging():
    from api.data.attention.spacing import counted_points, latest_segment

    pts = [
        (_utc(2026, 12, 1, 6, 40), 1.0),
        (_utc(2026, 12, 2, 6, 40), 2.0),
        (_utc(2026, 12, 5, 8, 11), 3.0),  # 3d 1h 31m > 3d + 90m
        (_utc(2026, 12, 6, 8, 11), 4.0),
    ]
    out = counted_points(pts)
    assert [p.segment for p in out] == [1, 1, 2, 2]
    assert [p.value for p in latest_segment(out)] == [3.0, 4.0]


def test_early_and_late_boundaries_at_89_90_91_minutes():
    from api.data.attention.spacing import counted_points

    anchor = _utc(2026, 12, 1, 6, 40)
    for delta_min, expected in [(-91, False), (-90, True), (-89, True), (89, True), (90, True), (91, False)]:
        t = anchor + timedelta(hours=24, minutes=delta_min)
        out = counted_points([(anchor, 1.0), (t, 2.0)])
        assert out[1].counted is expected, f"delta={delta_min}"


def test_flag_of_a_point_never_changes_when_later_points_arrive():
    from api.data.attention.spacing import counted_points

    rng = random.Random(42)
    t = _utc(2026, 1, 1, 6, 40)
    pts = [(t, 1.0)]
    for i in range(60):
        step_h = rng.choice([4, 23, 24, 25, 28, 48, 80])
        t = t + timedelta(hours=step_h)
        pts.append((t, float(i + 2)))

    full = counted_points(pts)
    for n in range(1, len(pts)):
        prefix = counted_points(pts[:n])
        assert [(p.counted, p.segment) for p in prefix] == [
            (p.counted, p.segment) for p in full[:n]
        ]


def test_no_clock_hour_logic():
    from api.data.attention.spacing import counted_points

    brussels = ZoneInfo("Europe/Brussels")
    utc_pts = [(_utc(2026, 12, 1, 6, 40) + timedelta(days=i), float(i)) for i in range(5)]
    bxl_pts = [(t.astimezone(brussels), v) for t, v in utc_pts]
    assert [p.counted for p in counted_points(utc_pts)] == [
        p.counted for p in counted_points(bxl_pts)
    ]


def test_spacing_module_has_no_hour_or_clock_logic():
    from pathlib import Path

    from api.data.attention import spacing
    from api.tests.tooling_guards.test_pc_collector_guards import fixed_hour_offenders

    src = Path(spacing.__file__).read_text(encoding="utf-8")
    assert fixed_hour_offenders(src) == []
    assert fixed_hour_offenders("def f(dt):\n    return dt.hour == 6\n") != []


def test_unsorted_points_are_sorted_and_exact_12h_is_not_a_duplicate():
    from api.data.attention.spacing import counted_points

    t0 = _utc(2026, 12, 1, 6, 40)
    t1 = t0 + timedelta(days=1)
    # Unsorted input still anchors chronologically
    out = counted_points([(t1, 2.0), (t0, 1.0)])
    assert [(p.window_end, p.counted) for p in out] == [(t0, True), (t1, True)]

    # Exactly 12h is NOT a duplicate (under 12h is duplicate); 3 consecutive out-of-band points re-anchor
    pts_12h = [
        (t0, 1.0),
        (t0 + timedelta(hours=12), 2.0),          # run=1 (not duplicate!)
        (t0 + timedelta(hours=24 + 4), 3.0),      # run=2
        (t0 + timedelta(hours=48 + 4), 4.0),      # run=3 -> re-anchor (counted=True)
    ]
    assert [p.counted for p in counted_points(pts_12h)] == [True, False, False, True]
