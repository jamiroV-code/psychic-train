"""Timetable v2 Slice 2 numerics (`timeline_context.py`): golden tests against the naive per-window `ols_fit` +
`std(ddof=1)` and against the Phase 08 point functions; causality, coverage, flat windows and short history
(TT-20 to TT-23, TT-28, TT-69 to TT-71; PLAN step 1). Port of `references/prototypes/zcheck.py`'s checks."""
from __future__ import annotations

import math
import warnings
from decimal import Decimal, getcontext

import numpy as np
import pytest
from numpy.lib.stride_tricks import sliding_window_view as swv

from api.analytics.cointegration.stats import ols_fit
from api.analytics.pair_trading import conditions
from api.analytics.pair_trading import timeline_context as tc

FLAT = tc.FLAT


def naive_spread(a, b, n_bars, hedge, z_fit):
    """z and β per bar from `ols_fit` and `std(ddof=1)` on each window's paired values (frozen 5.1)."""
    T = len(a)
    z, beta = np.full(T, np.nan), np.full(T, np.nan)
    ok = np.nonzero(~(np.isnan(a) | np.isnan(b)))[0]
    first = int(ok[0]) if len(ok) else T
    for t in range(T):
        p = t if z_fit == "same" else t - 1
        lo = p - n_bars + 1
        if lo < 0 or lo < first or np.isnan(a[t]) or np.isnan(b[t]):
            continue
        wa, wb = a[lo:p + 1], b[lo:p + 1]
        m = ~(np.isnan(wa) | np.isnan(wb))
        if m.sum() < tc.need(n_bars):
            continue
        wa, wb = wa[m], wb[m]
        if hedge == "ols" and wb.std(ddof=1) <= FLAT * max(1.0, np.abs(wb).max()):
            continue
        bt = 1.0 if hedge == "unit" else ols_fit(wa, wb)[1]
        s = wa - bt * wb
        sd = s.std(ddof=1)
        if sd <= FLAT * max(1.0, np.abs(s).max()):
            continue
        z[t] = (a[t] - bt * b[t] - s.mean()) / sd
        beta[t] = bt
    return z, beta


def walks(rng, T, holes=True):
    b = np.cumsum(rng.normal(0, 0.01, T)) + 3
    a = 0.8 * b + np.cumsum(rng.normal(0, 0.004, T)) + 1
    if holes:
        a[rng.random(T) < 0.05] = np.nan
        b[rng.random(T) < 0.03] = np.nan
    return a, b


@pytest.mark.parametrize("bpd,days", [(24, 120), (6, 400), (1, 900)])
def test_spread_equals_naive_ols_and_std_for_every_window_hedge_and_fit(bpd, days):
    rng = np.random.default_rng(7 + bpd)
    a, b = walks(rng, bpd * days)
    for L in (20, 60, 90):
        n = L * bpd
        if n >= len(a):
            continue
        for hedge in ("unit", "ols"):
            for fit in ("same", "prior"):
                z, beta, _, code = tc.rolling_spread(a, b, n, hedge, fit)
                rz, rb = naive_spread(a, b, n, hedge, fit)
                assert np.array_equal(np.isnan(z), np.isnan(rz)), (L, hedge, fit)
                assert np.nanmax(np.abs(z - rz)) <= 1e-9
                assert np.nanmax(np.abs(beta - rb)) <= 1e-9
                assert all((c is None) == np.isfinite(v) for c, v in zip(code, z))


def test_hedge_ratio_is_the_ols_slope_of_the_window_ending_at_t():
    rng = np.random.default_rng(3)
    a, b = walks(rng, 24 * 30, holes=False)
    n = 24 * 20
    _, beta, _, _ = tc.rolling_spread(a, b, n, "ols", "same")
    for t in (n - 1, n + 40, len(a) - 1):
        assert beta[t] == pytest.approx(ols_fit(a[t - n + 1:t + 1], b[t - n + 1:t + 1])[1], abs=1e-12)


def test_prior_fit_uses_the_window_ending_at_the_previous_bar():
    rng = np.random.default_rng(4)
    a, b = walks(rng, 24 * 30, holes=False)
    n = 24 * 20
    z_same, beta_same, _, _ = tc.rolling_spread(a, b, n, "ols", "same")
    z_prior, beta_prior, _, _ = tc.rolling_spread(a, b, n, "ols", "prior")
    t = len(a) - 1
    assert beta_prior[t] == beta_same[t - 1]
    wa, wb = a[t - n:t], b[t - n:t]
    bt = ols_fit(wa, wb)[1]
    s = wa - bt * wb
    assert z_prior[t] == pytest.approx((a[t] - bt * b[t] - s.mean()) / s.std(ddof=1), abs=1e-9)
    assert z_prior[t] != z_same[t]


@pytest.mark.parametrize("fit", ["same", "prior"])
def test_spread_is_causal(fit):
    rng = np.random.default_rng(11)
    T, n = 24 * 100, 24 * 20
    b = np.cumsum(rng.normal(0, 0.01, T))
    a = b + np.cumsum(rng.normal(0, 0.003, T))
    z0, beta0, _, _ = tc.rolling_spread(a, b, n, "ols", fit)
    a2, b2 = a.copy(), b.copy()
    a2[1500:] += rng.normal(0, 1, T - 1500)
    b2[1700:] -= 0.5
    z1, beta1, _, _ = tc.rolling_spread(a2, b2, n, "ols", fit)
    assert np.array_equal(z0[:1500], z1[:1500], equal_nan=True)
    assert np.array_equal(beta0[:1500], beta1[:1500], equal_nan=True)


def test_one_missing_bar_gives_one_null_and_no_zeroed_window():
    rng = np.random.default_rng(12)
    T, n = 24 * 60, 24 * 20
    a, b = walks(rng, T, holes=False)
    a[1000] = np.nan
    z, _, valid, code = tc.rolling_spread(a, b, n, "unit", "same")
    assert int(np.isnan(z[n:]).sum()) == 1
    assert code[1000] == tc.UNPRICED
    assert valid[1001] == n - 1 and np.isfinite(z[1001])


@pytest.mark.parametrize("c", [2.0, math.log(1800.0), 0.3])
def test_flat_short_leg_is_zero_variance_in_ols_mode(c):
    rng = np.random.default_rng(13)
    T, n = 24 * 40, 24 * 20
    a = np.cumsum(rng.normal(0, 0.01, T))
    z, beta, _, code = tc.rolling_spread(a, np.full(T, c), n, "ols", "same")
    assert all(x == tc.ZERO_VARIANCE for x in code[n:])
    assert np.isnan(z[n:]).all() and np.isnan(beta[n:]).all()


def test_flat_spread_is_zero_variance_in_unit_mode():
    T, n = 24 * 30, 24 * 20
    b = np.cumsum(np.random.default_rng(14).normal(0, 0.01, T))
    z, _, _, code = tc.rolling_spread(b + math.log(1800.0), b, n, "unit", "same")
    assert all(x == tc.ZERO_VARIANCE for x in code[n:])
    assert np.isnan(z).all()


def test_leading_gap_of_a_recent_listing_is_short_history_not_coverage():
    rng = np.random.default_rng(15)
    T, n = 24 * 100, 24 * 20
    a, b = walks(rng, T, holes=False)
    a[:700] = np.nan
    code = tc.rolling_spread(a, b, n, "ols", "same")[3]
    assert all(x == tc.SHORT for x in code[:700 + n - 1])
    assert code[700 + n - 1] is None


def test_window_below_eighty_percent_is_the_coverage_code_never_zero():
    rng = np.random.default_rng(16)
    T, n = 24 * 60, 24 * 20
    a, b = walks(rng, T, holes=False)
    a[900:900 + n // 4] = np.nan                        # 25 % of one window missing
    z, _, _, code = tc.rolling_spread(a, b, n, "unit", "same")
    t = 900 + n // 4 + 5
    assert code[t] == tc.COVERAGE and np.isnan(z[t])
    assert not np.any(z[np.isfinite(z)] == 0.0)


def _decimal_z(a, b, n, hedge, t):
    getcontext().prec = 50
    wa = [Decimal(float(x)) for x in a[t - n + 1:t + 1]]
    wb = [Decimal(float(x)) for x in b[t - n + 1:t + 1]]
    k = Decimal(len(wa))
    ma, mb = sum(wa) / k, sum(wb) / k
    bt = Decimal(1) if hedge == "unit" else (sum((x - mb) * (y - ma) for x, y in zip(wb, wa))
                                             / sum((x - mb) ** 2 for x in wb))
    s = [y - bt * x for x, y in zip(wb, wa)]
    ms = sum(s) / k
    sd = (sum((v - ms) ** 2 for v in s) / (k - 1)).sqrt()
    return float((Decimal(float(a[t])) - bt * Decimal(float(b[t])) - ms) / sd)


@pytest.mark.parametrize("hedge", ["unit", "ols"])
def test_stress_fixture_within_1e9_of_a_50_digit_reference(hedge):
    """2 years of 1h bars, a tightly linked pair (spread sd 1e-4), a 90-day window (frozen 5.1). z_t depends only on
    its window, so the trailing part of the series is computed and sampled."""
    rng = np.random.default_rng(17)
    T, n = 24 * 730, 24 * 90
    b = np.cumsum(rng.normal(0, 0.01, T)) + 10
    a = b + rng.normal(0, 1e-4, T) + 5
    tail = n + 300
    z = tc.rolling_spread(a[-tail:], b[-tail:], n, hedge, "same")[0]
    for k in rng.integers(n, tail, 6):
        assert abs(z[k] - _decimal_z(a[-tail:], b[-tail:], n, hedge, int(k))) <= 1e-9


# --- L1b on returns (D2-5 b, D2-6) ---------------------------------------------------------------------------------

def closes_pair(rng, T, holes=True):
    cl = 50 * np.exp(np.cumsum(rng.normal(0, 0.01, T)))
    cs = 20 * np.exp(np.cumsum(rng.normal(0, 0.012, T)) + 0.3 * np.log(cl / 50))
    if holes:
        cl[rng.random(T) < 0.03] = np.nan
        cs[rng.random(T) < 0.02] = np.nan
    return cl, cs


def _window_returns(cl, cs, n, t):
    rl, rs = tc.simple_returns_pct(cl), tc.simple_returns_pct(cs)
    wl, ws = rl[t - n + 1:t + 1], rs[t - n + 1:t + 1]
    m = ~(np.isnan(wl) | np.isnan(ws))
    return wl[m], ws[m]


def test_simple_returns_equal_phase_08_and_a_hole_removes_the_two_returns_touching_it():
    c = np.array([10.0, 11.0, 12.1, np.nan, 13.0, 12.0])
    r = tc.simple_returns_pct(c)
    assert np.isnan(r[0]) and np.isnan(r[3]) and np.isnan(r[4])
    assert r[1:3].tolist() == conditions.bar_returns_pct([10.0, 11.0, 12.1])
    assert r[5] == conditions.bar_returns_pct([13.0, 12.0])[0]


@pytest.mark.parametrize("holes", [False, True])
def test_corr_and_vol_ratio_equal_the_phase_08_point_functions_at_sampled_ends(holes):
    rng = np.random.default_rng(21 + holes)
    T, n = 24 * 40, 24 * 20
    cl, cs = closes_pair(rng, T, holes)
    rl, rs = tc.simple_returns_pct(cl), tc.simple_returns_pct(cs)
    corr, valid, code = tc.rolling_corr(rl, rs, n)
    vr, _, vcode = tc.rolling_vol_ratio(rl, rs, n)
    checked = 0
    for t in rng.integers(n + 30, T, 25):
        if code[t] is not None:
            continue
        wl, ws = _window_returns(cl, cs, n, int(t))
        assert valid[t] == len(wl)
        pf = conditions.mean_pair_correlation([wl.tolist(), ws.tolist()]).value
        assert corr[t] == pytest.approx(pf, abs=1e-12)
        ratio = conditions.volatility(wl.tolist()).value / conditions.volatility(ws.tolist()).value
        assert vcode[t] is None and vr[t] == pytest.approx(ratio, rel=1e-12)
        checked += 1
    assert checked >= 10


def test_flat_leg_gives_zero_variance_for_corr_and_vol_ratio():
    T, n = 24 * 30, 24 * 20
    cl = 50 * np.exp(np.cumsum(np.random.default_rng(23).normal(0, 0.01, T)))
    flat = np.full(T, 0.3)
    rl, rs = tc.simple_returns_pct(cl), tc.simple_returns_pct(flat)
    for fn in (tc.rolling_corr, tc.rolling_vol_ratio):
        out, _, code = fn(rl, rs, n)
        assert all(x == tc.ZERO_VARIANCE for x in code[n:]), fn.__name__
        assert np.isnan(out).all()
    out, _, code = tc.rolling_vol_ratio(rs, rl, n)                 # flat long leg too
    assert all(x == tc.ZERO_VARIANCE for x in code[n:])


def test_corr_window_under_eighty_percent_and_leading_gap_codes():
    rng = np.random.default_rng(24)
    T, n = 24 * 60, 24 * 20
    cl, cs = closes_pair(rng, T, holes=False)
    cl[:300] = np.nan
    cl[900:900 + n // 3] = np.nan
    rl, rs = tc.simple_returns_pct(cl), tc.simple_returns_pct(cs)
    corr, _, code = tc.rolling_corr(rl, rs, n)
    first = 301                                                    # first paired return
    assert all(x == tc.SHORT for x in code[:first + n - 1])
    assert code[first + n - 1] is None
    t = 900 + n // 3 + 3
    assert code[t] == tc.COVERAGE and np.isnan(corr[t])


# --- Phase 08 strict family (D2-5 a) -------------------------------------------------------------------------------

def test_average_distance_equals_phase_08_at_every_end_and_maps_its_states():
    rng = np.random.default_rng(31)
    T = 480
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, T)))
    c[250] = np.nan
    dist, bars, code, reasons, above = tc.rolling_average_distance(c, first=0, length=200)
    for t in range(T):
        lo = t - 199
        if lo < 0:
            assert code[t] == tc.SHORT and reasons[t] == f"{t + 1} of 200 bars stored"
            continue
        r = conditions.average_distance(c[lo:t + 1].tolist(), 200)
        if r.state == "ok":
            assert code[t] is None and dist[t] == r.distance_pct and above[t] == float(r.close > r.average)
        else:
            assert code[t] == tc.NOT_COLLECTED and reasons[t] == conditions.GAP and np.isnan(dist[t])
    assert code[250] == tc.NOT_COLLECTED and code[250 + 199] == tc.NOT_COLLECTED
    assert code[250 + 200] is None


def test_average_distance_short_history_follows_the_series_first_bar():
    c = np.linspace(10, 20, 260)
    _, _, code, _, _ = tc.rolling_average_distance(c, first=30, length=200)
    assert code[228] == tc.SHORT and code[229] is None
    _, _, code, _, _ = tc.rolling_average_distance(c, first=-500, length=200)
    assert code[198] == tc.SHORT and code[199] is None              # the grid starts the data here


def test_share_counts_equal_phase_08_share_above():
    rng = np.random.default_rng(32)
    cols, avgs_at = [], {}
    for k in range(6):
        c = 10 * np.exp(np.cumsum(rng.normal(0, 0.02, 260)))
        if k == 2:
            c[240] = np.nan
        _, _, _, _, above = tc.rolling_average_distance(c, first=0 if k != 4 else 100, length=200)
        cols.append(above)
        avgs_at[k] = c
    share, above, computable, left_out = tc.share_series(cols)
    t = 250
    items = []
    for k, c in avgs_at.items():
        first = 0 if k != 4 else 100
        if t - 199 < first:
            items.append(conditions.Average(state="not-enough-history"))
        else:
            items.append(conditions.average_distance(c[t - 199:t + 1].tolist(), 200))
    ref = conditions.share_above(items)
    assert (above[t], computable[t], left_out[t]) == (ref.above, ref.computable, ref.left_out)
    assert share[t] == ref.share_pct


def test_relative_volume_equals_phase_08_and_maps_its_states():
    rng = np.random.default_rng(33)
    v = rng.uniform(1e6, 5e6, 80)
    v[50] = np.nan
    out, code, reasons = tc.rolling_relative(v, first=0, lookback=20)
    for t in range(80):
        if t < 20:
            assert code[t] == tc.SHORT
            continue
        m = conditions.relative_to_lookback(v[t - 20:t + 1].tolist(), 20)
        if m.state == "ok":
            assert out[t] == m.value and code[t] is None
        else:
            assert code[t] == tc.NOT_COLLECTED and reasons[t] == m.reason
    assert code[50] == tc.NOT_COLLECTED and code[70] == tc.NOT_COLLECTED and code[71] is None


def test_index_and_change_series():
    r = np.array([2.0, np.nan, 2.2])
    assert tc.index_series(r, 2.0).tolist()[0] == 100.0
    assert np.isnan(tc.index_series(r, 2.0)[1])
    assert tc.index_series(r, 2.0)[2] == pytest.approx(110.0)
    assert tc.change_series(np.array([5.0, 5.5]), 5.0).tolist() == pytest.approx([0.0, 10.0])


def test_every_emitted_code_has_a_phrase():
    assert set(tc.CODES) == set(tc.PHRASES)


# --- the masked window sums equal the np.nan* form bit for bit -------------------------------------------------------

def _nan_moments(rl, rs, n_ret):
    """The `np.nan*` form the masked sums replace (PR 298 first version), kept here as the reference."""
    rl, rs = np.array(rl, dtype="float64"), np.array(rs, dtype="float64")
    bad = np.isnan(rl) | np.isnan(rs)
    rl[bad] = np.nan
    rs[bad] = np.nan
    X, Y = swv(rl, n_ret), swv(rs, n_ret)
    n = np.sum(~np.isnan(X), axis=1)
    with np.errstate(invalid="ignore", divide="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        dx, dy = X - np.nanmean(X, axis=1)[:, None], Y - np.nanmean(Y, axis=1)[:, None]
        return n, np.nansum(dx * dx, axis=1), np.nansum(dy * dy, axis=1), np.nansum(dx * dy, axis=1)


@pytest.mark.parametrize("seed", range(12))
def test_masked_window_sums_equal_the_nan_functions_bit_for_bit(seed):
    rng = np.random.default_rng(seed)
    T, N = int(rng.integers(60, 700)), int(rng.integers(5, 50))
    rl, rs = rng.normal(0, 0.8, T), rng.normal(0, 1.3, T)
    rl[rng.random(T) < 0.15] = np.nan
    rs[: int(T * 0.2)] = np.nan
    rs[int(T * 0.5): int(T * 0.6)] = 0.3
    _, n, sxx, syy, sxy, _ = tc._paired_moments(rl, rs, N)
    ref = _nan_moments(rl, rs, N)
    ok = n > 0                                           # an empty window is a coverage gap in both forms
    assert np.array_equal(n, ref[0])
    for got, want in zip((sxx, syy, sxy), ref[1:]):
        assert np.array_equal(got[ok], want[ok])
