"""Reference for Timetable v2 Slice 2: `spread-standardized` and `hedge-ratio` with centred window moments (frozen 5.1,
FZ-3). Not production code; the builder ports `rolling_spread` into `timeline_context.py` and keeps these checks as
golden tests.

Window W_t = the N bars ending at bar t (N = L days x bars per day at the tier). Paired: a bar counts only when both
legs have a value. A window needs valid >= ceil(0.8 * N) paired bars (co_movement.coverage_ok, integer form),
else `window_coverage_below_80pct`. NaN-aware: one missing bar neither zeroes a window nor spreads NaN.
z_fit `same` fits on W_t, `prior` on W_{t-1}. ddof = 1 on the valid count.
Run: python -I zcheck.py
"""
import math
import time
from decimal import Decimal, getcontext
import warnings

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

FLAT = 1e-12


def need(n_bars: int) -> int:
    return -(-4 * n_bars // 5)                       # ceil(0.8 * N) in integers


def rolling_spread(a, b, n_bars, hedge="unit", z_fit="same"):
    """a, b: ln prices (float64, NaN where missing). Returns (z, beta, valid, code) per bar; code None when z exists."""
    a = np.asarray(a, dtype="float64").copy()
    b = np.asarray(b, dtype="float64").copy()
    bad = np.isnan(a) | np.isnan(b)
    a[bad] = np.nan
    b[bad] = np.nan
    T = len(a)
    z = np.full(T, np.nan)
    beta = np.full(T, np.nan)
    valid = np.zeros(T, dtype=np.int64)
    code = np.full(T, None, dtype=object)
    if T < n_bars + (z_fit == "prior"):
        code[:] = "context_short_history"
        return z, beta, valid, code
    A = sliding_window_view(a, n_bars)               # row j = bars j .. j + N - 1, window ending at bar j + N - 1
    B = sliding_window_view(b, n_bars)
    n = np.sum(~np.isnan(A), axis=1)
    with np.errstate(invalid="ignore", divide="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        ma = np.nanmean(A, axis=1)
        mb = np.nanmean(B, axis=1)
        dy = A - ma[:, None]
        dx = B - mb[:, None]
        sxx = np.nansum(dx * dx, axis=1)
        if hedge == "unit":
            bt = np.ones(len(A))
        else:
            bt = np.nansum(dx * dy, axis=1) / sxx
        r = dy - bt[:, None] * dx                     # centred spread residuals inside the window
        ss = np.nansum(r * r, axis=1)
        sd = np.sqrt(ss / (n - 1))
        smax = np.nanmax(np.abs(A - bt[:, None] * B), axis=1)
        bmax = np.nanmax(np.abs(B), axis=1)
        sd_b = np.sqrt(sxx / (n - 1))
    ends = np.arange(n_bars - 1, T)                  # bar index each window ends at
    fit_for = ends if z_fit == "same" else ends + 1  # bar t uses the window ending at t (same) or t - 1 (prior)
    keep = fit_for < T
    w = np.nonzero(keep)[0]
    t = fit_for[keep]
    ok_cov = n[w] >= need(n_bars)
    # Scale-invariant flat test: a constant that is not exact in binary (ln 1800, 0.3) leaves sxx ~ 1e-30, not 0.
    flat_b = (hedge == "ols") & (sd_b[w] <= FLAT * np.maximum(1.0, bmax[w]))
    flat_s = sd[w] <= FLAT * np.maximum(1.0, smax[w])
    s_t = a[t] - bt[w] * b[t]
    mean_s = ma[w] - bt[w] * mb[w]
    zz = (s_t - mean_s) / sd[w]
    for i, ti in enumerate(t):
        valid[ti] = n[w[i]]
        if np.isnan(a[ti]):
            code[ti] = "context_leg_unpriced"
        elif not ok_cov[i]:
            code[ti] = "window_coverage_below_80pct"
        elif flat_b[i] or flat_s[i] or not np.isfinite(zz[i]):
            code[ti] = "zero_variance"
        else:
            z[ti] = zz[i]
            beta[ti] = bt[w[i]]
    code[: fit_for[0]] = "context_short_history"
    # Before a full window of history exists since the first paired bar (a recent listing on a padded tile), the
    # code is context_short_history, not window_coverage_below_80pct.
    paired = np.nonzero(~bad)[0]
    first = int(paired[0]) if len(paired) else T
    lag = 1 if z_fit == "prior" else 0
    short = np.arange(T) - lag - first + 1 < n_bars
    code[short & ((code != "context_leg_unpriced") | (np.arange(T) < first))] = "context_short_history"
    z[short] = np.nan
    beta[short] = np.nan
    return z, beta, valid, code


def ols_fit(y, x):                                    # api/analytics/cointegration/stats.py, copied for the check
    xm, ym = x.mean(), y.mean()
    dx = x - xm
    beta = float((dx * (y - ym)).sum() / (dx * dx).sum())
    return float(ym - beta * xm), beta


def naive(a, b, n_bars, hedge, z_fit):
    T = len(a)
    out = np.full(T, np.nan)
    ok = np.nonzero(~(np.isnan(a) | np.isnan(b)))[0]
    first = int(ok[0]) if len(ok) else T
    for t in range(T):
        p = t if z_fit == "same" else t - 1
        lo = p - n_bars + 1
        if lo < 0 or lo < first or np.isnan(a[t]) or np.isnan(b[t]):
            continue
        wa, wb = a[lo:p + 1], b[lo:p + 1]
        m = ~(np.isnan(wa) | np.isnan(wb))
        if m.sum() < need(n_bars):
            continue
        wa, wb = wa[m], wb[m]
        if hedge == "ols" and wb.std(ddof=1) <= FLAT * max(1.0, np.abs(wb).max()):
            continue
        bt = 1.0 if hedge == "unit" else ols_fit(wa, wb)[1]
        s = wa - bt * wb
        sd = s.std(ddof=1)
        if sd <= FLAT * max(1.0, np.abs(s).max()):
            continue
        out[t] = (a[t] - bt * b[t] - s.mean()) / sd
    return out


def decimal_ref(a, b, n_bars, hedge, z_fit, at):
    """50-digit decimal reference, used where numpy's longdouble is plain float64 (Windows x64, macOS arm64)."""
    getcontext().prec = 50
    out = {}
    for t in at:
        p = t if z_fit == "same" else t - 1
        wa = [Decimal(float(x)) for x in a[p - n_bars + 1:p + 1]]
        wb = [Decimal(float(x)) for x in b[p - n_bars + 1:p + 1]]
        n = Decimal(len(wa))
        ma, mb = sum(wa) / n, sum(wb) / n
        if hedge == "unit":
            bt = Decimal(1)
        else:
            bt = sum((x - mb) * (y - ma) for x, y in zip(wb, wa)) / sum((x - mb) ** 2 for x in wb)
        s = [y - bt * x for x, y in zip(wb, wa)]
        ms = sum(s) / n
        sd = (sum((v - ms) ** 2 for v in s) / (n - 1)).sqrt()
        out[t] = float((Decimal(float(a[t])) - bt * Decimal(float(b[t])) - ms) / sd)
    return out


def extended_ref(a, b, n_bars, hedge, z_fit, at, force_decimal=False):
    if force_decimal or np.finfo(np.longdouble).bits <= 64:
        return "decimal-50", decimal_ref(a, b, n_bars, hedge, z_fit, at)
    return "longdouble", longdouble_ref(a, b, n_bars, hedge, z_fit, at)


def longdouble_ref(a, b, n_bars, hedge, z_fit, at):
    """Extended precision where numpy's longdouble is wider than float64 (Linux x86-64: 80-bit)."""
    A, B = a.astype(np.longdouble), b.astype(np.longdouble)
    out = {}
    for t in at:
        p = t if z_fit == "same" else t - 1
        wa, wb = A[p - n_bars + 1:p + 1], B[p - n_bars + 1:p + 1]
        if hedge == "unit":
            bt = np.longdouble(1)
        else:
            dx = wb - wb.mean()
            bt = (dx * (wa - wa.mean())).sum() / (dx * dx).sum()
        s = wa - bt * wb
        sd = np.sqrt(((s - s.mean()) ** 2).sum() / (len(s) - 1))
        out[t] = float((A[t] - bt * B[t] - s.mean()) / sd)
    return out


def main():
    rng = np.random.default_rng(7)
    fails = 0
    # 1. Random walks with holes, every L, hedge and fit timing, against the naive ols_fit + std(ddof=1).
    for bpd, days in ((24, 120), (6, 400), (1, 900)):
        T = bpd * days
        b = np.cumsum(rng.normal(0, 0.01, T)) + 3
        a = 0.8 * b + np.cumsum(rng.normal(0, 0.004, T)) + 1
        hole = rng.random(T) < 0.05
        a[hole] = np.nan
        b[rng.random(T) < 0.03] = np.nan
        for L in (20, 60, 90):
            N = L * bpd
            if N >= T:
                continue
            for hedge in ("unit", "ols"):
                for fit in ("same", "prior"):
                    z = rolling_spread(a, b, N, hedge, fit)[0]
                    ref = naive(a, b, N, hedge, fit)
                    same_nan = np.array_equal(np.isnan(z), np.isnan(ref))
                    err = np.nanmax(np.abs(z - ref)) if np.isfinite(ref).any() else 0.0
                    ok = same_nan and err <= 1e-9
                    fails += not ok
                    print(f"bpd={bpd:2d} L={L:2d} {hedge:4s} {fit:5s} max|dz|={err:.1e} nan-match={same_nan}"
                          + ("" if ok else "  FAIL"))
    # 2. Causality: perturbing bars after t leaves z_t unchanged.
    T, N = 24 * 100, 24 * 20
    b = np.cumsum(rng.normal(0, 0.01, T))
    a = b + np.cumsum(rng.normal(0, 0.003, T))
    z0 = rolling_spread(a, b, N, "ols", "same")[0]
    a2, b2 = a.copy(), b.copy()
    a2[1500:] += rng.normal(0, 1, T - 1500)
    z1 = rolling_spread(a2, b2, N, "ols", "same")[0]
    causal = np.array_equal(z0[:1500], z1[:1500], equal_nan=True)
    fails += not causal
    print(f"causal (perturb after bar 1499): {causal}")
    # 3. One missing bar: no zeroed window, NaN only at that bar.
    a3 = a.copy()
    a3[1000] = np.nan
    z3 = rolling_spread(a3, b, N, "unit", "same")[0]
    spread = int(np.isnan(z3[N:]).sum())
    fails += spread != 1
    print(f"one missing bar -> NaN bars after warm-up: {spread} (expected 1)")
    # 4. Flat short leg: zero_variance in ols mode, also for constants that are not exact in binary.
    for c in (2.0, math.log(1800.0), 0.3):
        codes = rolling_spread(a, np.full(T, c), N, "ols", "same")[3]
        flat_ok = all(x == "zero_variance" for x in codes[N:])
        fails += not flat_ok
        print(f"flat short leg {c:.6g} -> zero_variance: {flat_ok}")
    # 4b. A recent listing: leading NaNs give context_short_history until a full window exists, never coverage.
    a4, b4 = a.copy(), b.copy()
    a4[:700] = np.nan
    codes = rolling_spread(a4, b4, N, "ols", "same")[3]
    lead_ok = all(x == "context_short_history" for x in codes[:700 + N - 1]) and codes[700 + N - 1] is None
    fails += not lead_ok
    print(f"leading NaNs -> context_short_history until a full window: {lead_ok}")
    # 5. Stress fixture: 2 years of 1h bars, spread sd 1e-4, 90-day window, against extended precision.
    T, N = 24 * 730, 24 * 90
    b = np.cumsum(rng.normal(0, 0.01, T)) + 10
    a = b + rng.normal(0, 1e-4, T) + 5
    at = rng.integers(N, T, 40)
    for hedge in ("unit", "ols"):
        t0 = time.perf_counter()
        z = rolling_spread(a, b, N, hedge, "same")[0]
        ms = (time.perf_counter() - t0) * 1000
        for force in (False, True):
            kind, ref = extended_ref(a, b, N, hedge, "same", at[:10] if force else at, force_decimal=force)
            err = max(abs(z[t] - ref[t]) for t in ref)
            fails += err > 1e-9
            print(f"stress {hedge}: max|dz| vs {kind} = {err:.1e}; full 2-year series {ms:.0f} ms")
    # 6. Tile cost: 168 output points with a 2,160-bar window.
    a6, b6 = a[: 168 + N - 1], b[: 168 + N - 1]
    t0 = time.perf_counter()
    rolling_spread(a6, b6, N, "ols", "same")
    print(f"largest 1h tile (168 points, 2,160-bar window): {(time.perf_counter() - t0) * 1000:.1f} ms")
    print("FAILURES:", fails)
    return int(fails)


if __name__ == "__main__":
    raise SystemExit(main())
