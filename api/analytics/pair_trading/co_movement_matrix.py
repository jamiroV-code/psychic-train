"""Co-movement matrix (UI spec 7.3, 5.2; PT-UI-3; Bundle B D-B-6, UI-25 to UI-27, UI-49).

The coin × coin table of r for one `cm` window (`1h|4h|1d` × `7d|30d|90d`), next to the per-coin grid against BTC,
which stays as it is. Each cell is Phase 03 co-movement: `co_movement.co_movement_stats` on the two coins' paired log
returns of the window (pairwise deletion) with the coverage rule (`coverage_ok`); a pair below it is missing with
`window_coverage_below_80pct`. Difference mode: Δr = r(window ending now) − r(the same window ending 90 days
earlier); both windows must pass the rule.

Orders, computed here: `aoe` (default), the angular order of the first two eigenvectors of the r matrix with missing
pairs set to 0 for ordering only; `cluster`, average linkage on 1 − r with optimal leaf ordering
(`scipy.cluster.hierarchy`); `symbol`, A to Z. Every order starts from the symbols sorted A to Z, so the same input
gives the same order and ties go by symbol. With `asof`, the read ends at the last bar closed at or before it.
"""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
from scipy.cluster import hierarchy
from scipy.spatial.distance import squareform

from api.analytics.pair_trading import anchors, coin_list
from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import screen as screen_analytics
from api.analytics.pair_trading import timeline_context as tc
from api.analytics.pair_trading.pair_scan import log_returns_on_grid
from api.data import cache
from api.data.pair_trading import bar_store, sources
from api.data.pair_trading import universe as universe_data
from api.middleware import server_timing
from api.models.pair_trading.screen import CoMoveMatrixResponse

ORDERS = ("aoe", "cluster", "symbol")
DIFF_DAYS = 90
MAX_COINS = 80
PHRASES = {tc.COVERAGE: tc.PHRASES[tc.COVERAGE], tc.ZERO_VARIANCE: tc.PHRASES[tc.ZERO_VARIANCE]}


class MatrixInputError(ValueError):
    """A bad parameter (422 with this message)."""


def parse_cm(raw: str | None) -> tuple[str, str]:
    tf, _, window = (raw or "1h-30d").partition("-")
    if tf not in cm.CM_TFS or window not in cm.CM_WINDOWS:
        raise MatrixInputError(f"cm {raw!r} is not one of {', '.join(f'{t}-{w}' for t in cm.CM_TFS for w in cm.CM_WINDOWS)}.")
    if (tf, window) == ("1d", "7d"):
        raise MatrixInputError("cm 1d-7d is not offered: daily returns over 7 days.")
    return tf, window


# --- pure parts --------------------------------------------------------------------------------------------------------

def pair_r(ra: np.ndarray, rb: np.ndarray, expected: int, bars_per_day: int
           ) -> tuple[float | None, float | None, float | None, int, str | None]:
    """r, its 95 % range, the paired returns used and the code of one cell over the last `expected` grid returns."""
    x, y = ra[-expected:], rb[-expected:]
    m = np.isfinite(x) & np.isfinite(y)
    n = int(m.sum())
    if not cm.coverage_ok(n, expected):
        return None, None, None, n, tc.COVERAGE
    st = cm.co_movement_stats(x[m], y[m], bars_per_day)
    if st.r is None:
        return None, None, None, n, tc.ZERO_VARIANCE
    return st.r, st.low, st.high, n, None


def matrix(rets: list[np.ndarray], expected: int, bars_per_day: int):
    """Every cell of the r matrix (symmetric; the diagonal computed like any cell)."""
    k = len(rets)
    r: list[list[float | None]] = [[None] * k for _ in range(k)]
    low: list[list[float | None]] = [[None] * k for _ in range(k)]
    high: list[list[float | None]] = [[None] * k for _ in range(k)]
    used = [[0] * k for _ in range(k)]
    code: list[list[str | None]] = [[None] * k for _ in range(k)]
    for i in range(k):
        for j in range(i, k):
            v = pair_r(rets[i], rets[j], expected, bars_per_day)
            for a, b in ((i, j), (j, i)):
                r[a][b], low[a][b], high[a][b], used[a][b], code[a][b] = v
    return r, low, high, used, code


def order_aoe(r: list[list[float | None]], symbols: list[str]) -> list[int]:
    """Angular order of the first two eigenvectors (missing cells 0 for ordering only); ties by symbol. Each
    eigenvector's sign is fixed so its entries sum to a non-negative value (the decomposition's sign is arbitrary)."""
    k = len(symbols)
    base = sorted(range(k), key=lambda i: symbols[i])
    if k < 3:
        return base
    m = np.array([[0.0 if v is None else float(v) for v in row] for row in r])
    m = m[np.ix_(base, base)]
    vals, vecs = np.linalg.eigh(m)
    top = np.argsort(-vals, kind="stable")[:2]
    e1, e2 = vecs[:, top[0]], vecs[:, top[1]]
    e1 = e1 if e1.sum() >= 0 else -e1
    e2 = e2 if e2.sum() >= 0 else -e2
    angle = np.round(np.arctan2(e2, e1), 12)
    pos = sorted(range(k), key=lambda p: (angle[p], symbols[base[p]]))
    return [base[p] for p in pos]


def order_cluster(r: list[list[float | None]], symbols: list[str]) -> list[int]:
    """Average linkage on 1 − r (missing cells as r = 0, the diagonal 0) with optimal leaf ordering."""
    k = len(symbols)
    base = sorted(range(k), key=lambda i: symbols[i])
    if k < 3:
        return base
    m = np.array([[0.0 if v is None else float(v) for v in row] for row in r])[np.ix_(base, base)]
    d = np.clip(1.0 - m, 0.0, 2.0)
    d = (d + d.T) / 2
    np.fill_diagonal(d, 0.0)
    z = hierarchy.linkage(squareform(d, checks=False), method="average", optimal_ordering=True)
    return [base[p] for p in hierarchy.leaves_list(z).tolist()]


def order_of(name: str, r, symbols: list[str]) -> list[int]:
    if name == "aoe":
        return order_aoe(r, symbols)
    if name == "cluster":
        return order_cluster(r, symbols)
    return sorted(range(len(symbols)), key=lambda i: symbols[i])


# --- the route ---------------------------------------------------------------------------------------------------------

def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def build_matrix(cm_key: str | None, symbols: list[str], order: str, diff: bool, asof: pd.Timestamp | None,
                 now: datetime, *, universe: universe_data.PairUniverse | None = None) -> CoMoveMatrixResponse:
    tf, window = parse_cm(cm_key)
    if order not in ORDERS:
        raise MatrixInputError(f"order is one of {', '.join(ORDERS)}.")
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    rows_by = {c.symbol: c for c in pu.coins} if not coin_list.missing(pu) else {}
    asked = symbols or [c.symbol for c in pu.coins]
    if len(asked) > MAX_COINS:
        raise MatrixInputError(f"The matrix holds at most {MAX_COINS} coins.")
    known = [s for s in dict.fromkeys(asked) if s in rows_by and rows_by[s].coin_id]
    unknown = [s for s in dict.fromkeys(asked) if s not in known]
    ids = [str(rows_by[s].coin_id) for s in known]
    clock = asof if asof is not None else pd.Timestamp(now).tz_convert("UTC")
    cap = anchors.newest_close(tf, clock)
    key = ("co-movement-matrix", tuple(known), tf, window, order, diff, cap.value, str(cache.cache_root()),
           tc.fingerprints(ids, (tf,)))
    with server_timing.phase("compute"):
        fields = screen_analytics.cached(key, (tf,), lambda: _compute(known, ids, tf, window, order, diff, cap, now))
    return CoMoveMatrixResponse(**fields, generated_at=_iso(now), asof=None if asof is None else _iso(asof),
                                unknown=unknown, sources=sources.status_rows(total=len(known), covered={}, now=now))


def _compute(known: list[str], ids: list[str], tf: str, window: str, order: str, diff: bool, cap: pd.Timestamp,
             now) -> dict:
    step = pd.Timedelta(seconds=bar_store.STEP_S[tf])
    bpd = cm.BARS_PER_DAY[tf]
    exp = cm.bars_expected(tf, window)
    back = exp + 1 + (DIFF_DAYS * bpd if diff else 0)
    grid = pd.date_range(cap - back * step, cap - step, freq=step)
    read = bar_store.read_usd_bars_many(ids, tf, grid[0], cap, now=now)
    rows = sources.load()
    rets = [log_returns_on_grid(tc._on_grid(read.get(cid), grid, rows).close) for cid in ids]
    r, low, high, used, code = matrix(rets, exp, bpd)
    out_order = order_of(order, r, known)
    end_earlier = None
    if diff:
        shift = DIFF_DAYS * bpd
        r0, _, _, _, code0 = matrix([x[:-shift] for x in rets], exp, bpd)
        k = len(known)
        dr: list[list[float | None]] = [[None] * k for _ in range(k)]
        for i in range(k):
            for j in range(k):
                a, b = r[i][j], r0[i][j]
                if a is not None and b is not None:
                    dr[i][j] = a - b
                else:
                    code[i][j] = code[i][j] or code0[i][j]
        r = dr
        low = [[None] * k for _ in range(k)]
        high = [[None] * k for _ in range(k)]
        end_earlier = _iso(cap - shift * step)
    present = {c for row in code for c in row if c}
    return dict(tf=tf, window=window, diff=diff, order_name=order, end=_iso(cap), end_earlier=end_earlier,
                coverage_rule=cm.COVERAGE_RULE, symbols=known, order=out_order, r=r, low=low, high=high,
                bars_used=used, bars_expected=exp, states=code, codes={c: PHRASES[c] for c in sorted(present)})


__all__ = ["MatrixInputError", "build_matrix", "matrix", "order_aoe", "order_cluster", "order_of", "parse_cm",
           "pair_r"]
