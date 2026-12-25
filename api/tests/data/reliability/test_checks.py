"""Step R R1: the pure b3 checks (A1, A3, A5). Each check has a pass and a fail case; fixtures only."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from api.data.reliability import checks
from api.tests.data.reliability._frames import walk

HOUR = 3600 * 10**9
T0 = pd.Timestamp("2026-11-01T00:00Z").value


def _hours(n: int, start: int = T0) -> np.ndarray:
    return start + np.arange(n, dtype="int64") * HOUR


# ------------------------------------------------------------------ soft-403


@pytest.mark.parametrize(
    "body",
    [
        "<html><title>Just a moment...</title></html>",
        "<h1>Attention Required! | Cloudflare</h1>",
        "Please verify you are human",
    ],
)
def test_soft_403_flags_challenge_pages(body):
    assert checks.soft_403(body)


def test_soft_403_passes_normal_bodies_and_checks_anchor_keys():
    assert not checks.soft_403(None)
    assert not checks.soft_403("DATE,WALCL\n2026-11-25,6600000\n")
    assert not checks.soft_403('{"date": 1, "totalCirculatingUSD": 2}', ("totalCirculatingUSD",))
    assert checks.soft_403('{"error": "rate limited"}', ("totalCirculatingUSD",))


# ------------------------------------------------------------------ unit shift (P4, P5)


@pytest.mark.parametrize("factor,k", [(100.0, 2), (1e-3, -3), (1e6, 6), (1e-9, -9)])
def test_unit_shift_newest_values_hit(factor, k):
    stored = walk(40, seed=1)
    t = _hours(40)
    new_t = _hours(3, start=t[-1] + HOUR)
    res = checks.unit_shift(t, stored, new_t, stored[-3:] * factor)
    assert res.judged and res.hit and res.k == k and res.test == "newest"


def test_unit_shift_whole_history_changed_at_once_hits_on_overlap():
    stored = walk(40, seed=2)
    t = _hours(40)
    res = checks.unit_shift(t, stored, t, stored * 100.0)
    assert res.hit and res.k == 2 and res.test == "overlap"


def test_unit_shift_normal_moves_and_short_history_pass():
    stored = walk(40, seed=3)
    t = _hours(40)
    new_t = _hours(2, start=t[-1] + HOUR)
    # A -45 % move is a real move, not a unit.
    assert not checks.unit_shift(t, stored, new_t, stored[-2:] * 0.55).hit
    # Fewer than 24 stored rows: not judged.
    short = checks.unit_shift(t[:20], stored[:20], new_t, stored[-2:] * 100.0)
    assert not short.judged and not short.hit


def test_unit_shift_ignores_zeros():
    stored = walk(40, seed=4)
    stored[::3] = 0.0
    t = _hours(40)
    new_t = _hours(1, start=t[-1] + HOUR)
    assert not checks.unit_shift(t, stored, new_t, np.array([0.0])).judged


def test_rrp_quarter_end_peak_passes_with_overlap_only():
    """RRPONTSYD sits near 0 and peaks at quarter ends (P5): only the overlap test judges it."""
    stored = np.full(60, 0.5)
    t = _hours(60)
    new_t = np.concatenate([t, _hours(1, start=t[-1] + HOUR)])
    new_v = np.concatenate([stored, [500.0]])  # 1000x the quiet level, inside the 0..10,000 range
    assert checks.unit_shift(t, stored, new_t, new_v).hit  # the median rule would flag the peak
    res = checks.unit_shift(t, stored, new_t, new_v, overlap_only=True)
    assert res.judged and not res.hit
    # A real change of unit of the whole history is still seen.
    assert checks.unit_shift(t, stored + 0.1, t, (stored + 0.1) * 1000.0, overlap_only=True).hit


# ------------------------------------------------------------------ jump (P7)


def _jump_case(closes: np.ndarray, n_stored: int):
    t = _hours(len(closes))
    now = int(t[-1] + 2 * HOUR)
    return t[:n_stored], closes[:n_stored], t[n_stored:], closes[n_stored:], now


def test_jump_hits_a_large_move_and_passes_a_normal_one():
    closes = walk(201, seed=5)
    jumped = closes.copy()
    jumped[-1] = jumped[-2] * 1.25
    assert checks.jump_hits(*_jump_case(jumped, 200)) == 1
    assert checks.jump_hits(*_jump_case(closes, 200)) == 0


def test_jump_not_judged_with_too_few_traded_hours():
    closes = walk(201, seed=6, flat_share=0.8)
    closes[-1] = closes[-2] * 1.25
    assert checks.jump_hits(*_jump_case(closes, 200)) == 0


def test_jump_re_read_of_a_judged_bar_counts_nothing():
    closes = walk(201, seed=7)
    closes[-1] = closes[-2] * 1.25
    t = _hours(201)
    now = int(t[-1] + 2 * HOUR)
    assert checks.jump_hits(t[:200], closes[:200], t[198:], closes[198:], now) == 1
    # Once stored, the same closed bar is never judged again.
    assert checks.jump_hits(t, closes, t[198:], closes[198:], now) == 0


def test_jump_quiet_coin_gives_no_more_hits_than_a_coin_that_always_trades():
    """A3: 40 % of hours without a trade must not shrink the MAD to 0 (P7)."""
    trading = quiet = 0
    for seed in range(5):
        rng = np.random.default_rng(seed)
        rets = rng.standard_t(3, 1000) * 0.005
        flat = rets.copy()
        flat[rng.random(1000) < 0.4] = 0.0
        trading += checks.jump_hits(*_jump_case(100 * np.exp(np.cumsum(rets)), 200))
        quiet += checks.jump_hits(*_jump_case(100 * np.exp(np.cumsum(flat)), 200))
    assert quiet <= trading


def test_jump_ignores_a_bar_still_forming():
    closes = walk(201, seed=8)
    closes[-1] = closes[-2] * 1.25
    t = _hours(201)
    now = int(t[-1] + HOUR // 2)  # the last bar has not closed
    assert checks.jump_hits(t[:200], closes[:200], t[200:], closes[200:], now) == 0


# ------------------------------------------------------------------ shrunk (P9)


def test_shrunk():
    assert checks.shrunk(100, 89)
    assert not checks.shrunk(100, 90)
    assert not checks.shrunk(0, 0)


# ------------------------------------------------------------------ too old (P8, A5)


def test_weekly_bar_on_friday_is_not_too_old_and_is_after_seven_days():
    monday = pd.Timestamp("2026-11-23T00:00Z")
    assert not checks.too_old(monday, "1w", pd.Timestamp("2026-11-27T15:00Z"))
    assert not checks.too_old(monday, "1w", monday + pd.Timedelta(days=7, seconds=899))
    assert checks.too_old(monday, "1w", monday + pd.Timedelta(days=7, seconds=900))


def test_daily_crypto_bar_of_today_is_not_too_old_on_a_sunday():
    sunday = pd.Timestamp("2026-11-29T00:00Z")
    assert not checks.too_old(sunday, "1d", sunday + pd.Timedelta(hours=12))
    assert checks.too_old(sunday - pd.Timedelta(days=3), "1d", sunday + pd.Timedelta(hours=12))


def test_unknown_timeframe_is_never_too_old():
    assert not checks.too_old(pd.Timestamp("2020-01-01T00:00Z"), "3d", pd.Timestamp("2026-11-29T00:00Z"))
