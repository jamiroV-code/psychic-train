"""Rolling hedge ratio and standardised spread: raw prefix sums vs first-value de-meaned prefix sums (revision 2)
vs exact centred window moments (revision 2.1), against an extended-precision (longdouble) reference.
Stress case: two years of 1h bars, a tightly linked pair (spread sd ~1e-4) at ETH-like log levels."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

rng = np.random.default_rng(5)
n, L = 17520, 2160                                   # 2 years of 1h bars; 90-day window at 1h
b = np.log(1800.0) + np.cumsum(rng.normal(0, 0.006, n))   # ln price, ~7.5
a = 1.0 * b + 0.002 + rng.normal(0, 1e-4, n)          # tightly linked leg

def centred(a, b, L, lag=0):
    A, B = swv(a, L), swv(b, L)                       # rows: windows ending at t = L-1 .. n-1
    ma, mb = A.mean(1, keepdims=True), B.mean(1, keepdims=True)
    da, db = A - ma, B - mb
    beta = (da * db).sum(1) / (db * db).sum(1)
    S = A - beta[:, None] * B
    mu, sd = S.mean(1), S.std(1, ddof=1)
    if lag == 0:                                       # same-window: s_t and parameters from the window ending at t
        return beta, (S[:, -1] - mu) / sd
    # prior-window: s_t = a_t - beta_{t-1} b_t, standardised with the window ending at t-1
    st = a[L:] - beta[:-1] * b[L:]
    return beta[:-1], (st - mu[:-1]) / sd[:-1]

def prefix(a, b, L, shift):
    a, b = a - shift[0], b - shift[1]
    cs = lambda v: np.concatenate([[0.0], np.cumsum(v)])
    Sa, Sb, Saa, Sbb, Sab = cs(a), cs(b), cs(a * a), cs(b * b), cs(a * b)
    i, j = np.arange(0, len(a) - L + 1), np.arange(L, len(a) + 1)
    ma, mb = (Sa[j] - Sa[i]) / L, (Sb[j] - Sb[i]) / L
    vaa = ((Saa[j] - Saa[i]) - L * ma * ma) / (L - 1)
    vbb = ((Sbb[j] - Sbb[i]) - L * mb * mb) / (L - 1)
    vab = ((Sab[j] - Sab[i]) - L * ma * mb) / (L - 1)
    beta = vab / vbb
    vs = vaa - 2 * beta * vab + beta * beta * vbb
    s_t = a[L - 1:] - beta * b[L - 1:]
    return beta, (s_t - (ma - beta * mb)) / np.sqrt(np.where(vs > 0, vs, np.nan))

ref_beta, ref_z = centred(a.astype(np.longdouble), b.astype(np.longdouble), L)
for name, (bt, z) in {"raw prefix sums": prefix(a, b, L, (0.0, 0.0)),
                      "prefix sums, first value removed (rev 2)": prefix(a, b, L, (a[0], b[0])),
                      "exact centred windows (rev 2.1)": centred(a, b, L)}.items():
    ez = np.nanmax(np.abs(z - ref_z.astype(float))); eb = np.nanmax(np.abs(bt - ref_beta.astype(float)))
    print(f"{name:42s} max|z err|={ez:.1e} max|beta err|={eb:.1e} nan={int(np.isnan(z).sum())}")

# same-window vs prior-window: in-window z is bounded by (L-1)/sqrt(L); the prior-window value is not
_, z_same = centred(a, b, 480); _, z_prior = centred(a, b, 480, lag=1)
print(f"L=480: max|z| same-window={np.abs(z_same).max():.2f} (bound {(479) / np.sqrt(480):.2f}), prior-window={np.abs(z_prior).max():.2f}")

# cost of exact centred windows for the largest tile: 168 points (1h ISO week) x 2160-bar window
import time
t = time.perf_counter()
for _ in range(20): centred(a[:168 + L - 1], b[:168 + L - 1], L)
print(f"one 1h tile (168 points, 90-day window): {(time.perf_counter() - t) / 20 * 1000:.1f} ms")
