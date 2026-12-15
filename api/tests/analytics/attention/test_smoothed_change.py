"""WP3 Steps 34-35: smoothed_change (AC-2, FR-1, V-01..V-07)."""
from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from api.analytics.attention import discovery
from api.data.attention import scoring_settings as ss
from api.tests.network_guard import deny_network

END = date(2026, 12, 13)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _series(base_val: float, now_val: float, window: int = 30, recent: int = 7) -> list[tuple[date, float]]:
    pts = []
    for i in range(window):
        d = END - timedelta(days=recent + window - 1 - i)
        pts.append((d, base_val))
    for i in range(recent):
        d = END - timedelta(days=recent - 1 - i)
        pts.append((d, now_val))
    return pts


def test_v01_breakout_plus_168_62():
    got = ss.smoothed_change(_series(8.00, 29.92), END, 7, 30, 3, 5.0)
    assert got is not None and round(got, 2) == 168.62


def test_v02_quiet_coin_plus_4_00():
    got = ss.smoothed_change(_series(0.0, 0.2), END, 7, 30, 3, 5.0)
    assert got is not None and round(got, 2) == 4.00


def test_v03_bot_raid_minus_47_17():
    got = ss.smoothed_change(_series(5.6, 0.6), END, 7, 30, 3, 5.0)
    assert got is not None and round(got, 2) == -47.17


def test_v04_small_numbers_k0_plus_300_k5_plus_27_27():
    pts = _series(0.5, 2.0)
    assert round(ss.smoothed_change(pts, END, 7, 30, 3, 0.0), 2) == 300.00
    assert round(ss.smoothed_change(pts, END, 7, 30, 3, 5.0), 2) == 27.27


def test_v06_k_on_existing_sources():
    assert round(ss.smoothed_change(_series(2.0, 10.0), END, 7, 30, 3, 0.0), 2) == 400.00
    assert round(ss.smoothed_change(_series(2.0, 10.0), END, 7, 30, 3, 5.0), 2) == 114.29
    assert round(ss.smoothed_change(_series(1200.0, 1500.0), END, 7, 30, 3, 0.0), 2) == 25.00
    assert round(ss.smoothed_change(_series(1200.0, 1500.0), END, 7, 30, 3, 5.0), 2) == 24.90
    assert round(ss.smoothed_change(_series(5e7, 6e7), END, 7, 30, 3, 0.0), 2) == 20.00
    assert round(ss.smoothed_change(_series(5e7, 6e7), END, 7, 30, 3, 5.0), 2) == 20.00


def test_v07_threshold_crossings():
    assert round(ss.smoothed_change(_series(0.0, 1.75), END, 7, 30, 3, 5.0), 2) == 35.00
    assert round(ss.smoothed_change(_series(0.0, 0.50), END, 7, 30, 3, 5.0), 2) == 10.00


def test_base_plus_k_not_positive_is_none():
    assert ss.smoothed_change(_series(0.0, 1.0), END, 7, 30, 3, 0.0) is None
    assert ss.smoothed_change(_series(-5.0, 1.0), END, 7, 30, 3, 5.0) is None


def test_k0_path_is_the_original_expression_bit_for_bit():
    rng = random.Random(123)
    for _ in range(200):
        lag = rng.randint(0, 4)
        pts = [(END - timedelta(days=50 - i + lag), rng.uniform(0.0, 100.0)) for i in range(50) if rng.random() > 0.1]
        w = rng.choice((7, 30))
        assert ss.smoothed_change(pts, END, 7, w, 3, 0.0) == discovery._source_change(pts, END, 7, w, 3)


def test_same_point_count_rules_as_source_change():
    # Fewer than 7 recent or fewer than window // 2 base -> None
    short_now = _series(10.0, 20.0, window=30, recent=7)
    del short_now[-7]
    assert ss.smoothed_change(short_now, END, 7, 30, 3, 5.0) is None
    short_base = _series(10.0, 20.0, window=14, recent=7)
    assert ss.smoothed_change(short_base, END, 7, 30, 3, 5.0) is None
