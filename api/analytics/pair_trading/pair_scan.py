"""Pairs tab scan (UI spec 7.2; PT-UI-3; Bundle B D-B-6, UI-21 to UI-24, UI-48).

Every unordered pair of a set of at most 30 coins once (the long leg is the one the set lists first), described only:
no rank, no "top" wording. Each figure reuses the function that already defines it, never a second implementation:

- `corr_legs` 20 / 60 / 90 d: Phase 04 `corr_legs` logic, `co_movement.co_movement_stats` on the legs' paired log
  returns of the window's bars (pairwise deletion, `coverage_ok`); `corr_change_20d_vs_90d` is r(20 d) − r(90 d).
- `spread_vol_per_day`: Phase 04 `pair_context.spread_vol` over `pair_context.SPREAD_WINDOW` with the same rule.
- `spread_standardized`, `hedge_ratio`: Timetable 5.1 / 5.2 `timeline_context.rolling_spread` on ln US-dollar closes,
  the latest bar's z and β.
- `share_below` (daily at every `tf`): the share of the pair's own daily z values (`rolling_spread` on 1d closes, same
  L, hedge and fit timing) with closes in the trailing 365 days that are below the latest daily z, ties half; null
  with `distribution_short_history` when fewer than 180 of those days have a z value.
- `ratio_change_since_anchor` and the ratio sparkline: Phase 04 `pair._prices` / `pair._ratio_on` from the anchor
  bar's opens (native prices when both legs share a quote).

`rolling_spread` is called on the window it needs with one earlier paired bar in front (`_with_history`), so its
`context_short_history` test reads the same history as over the whole series and the latest value is exactly the
whole-series one (checked in `test_pair_scan.py`). With `asof`, every read ends at the last bar closed at or before it.

Cache (UI-24): the whole scan through `screen.cached`, keyed by every parameter, the bar closes read and the bar-store
fingerprints of both intervals; the daily part (`share_below`) separately by the daily fingerprints alone, so it is
computed at most once per new daily bar. Paging and sorting run on the cached scan.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

from api.analytics.pair_trading import anchors, coin_list
from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import pair as pair_analytics
from api.analytics.pair_trading import pair_context
from api.analytics.pair_trading import screen as screen_analytics
from api.analytics.pair_trading import timeline_context as tc
from api.analytics.pair_trading.anchors import AnchorError
from api.analytics.pair_trading.distribution import distribution
from api.data import cache
from api.data.pair_trading import bar_store, sources
from api.data.pair_trading import universe as universe_data
from api.middleware import server_timing
from api.models.pair_trading.screen import (AnchorOut, PairScanResponse, PairScanRow, ScanCorr, ScanShare,
                                            ScanValue)

SCAN_TFS = ("1d", "4h")
CORR_DAYS = (20, 60, 90)
SPREAD_DAYS = cm.WINDOW_DAYS[pair_context.SPREAD_WINDOW]
SHARE_DAYS = 365
SHARE_MIN = 180
MAX_COINS = 30                                       # 435 pairs (UI spec 7.2)
PAGE_SIZE = 100
SPARK_POINTS = 60
DIST_SHORT = "distribution_short_history"
MARGIN_DAYS = 60                                     # read before each window: the earlier paired bar `_with_history`
PHRASES: dict[str, str] = {
    DIST_SHORT: "fewer than 180 days of z values in the past 365 days",
    tc.SHORT: tc.PHRASES[tc.SHORT],
    tc.UNPRICED: "a leg has no US-dollar close here",
    tc.COVERAGE: tc.PHRASES[tc.COVERAGE],
    tc.ZERO_VARIANCE: tc.PHRASES[tc.ZERO_VARIANCE],
}
SORTS = ("pair", "corr_20d", "corr_60d", "corr_90d", "corr_change_20d_vs_90d", "spread_vol_per_day",
         "spread_standardized", "share_below", "hedge_ratio", "ratio_change_since_anchor", "coverage")


class ScanInputError(ValueError):
    """A bad parameter (422 with this message)."""


@dataclass(frozen=True)
class ScanQuery:
    symbols: tuple[str, ...]
    tf: str = "1d"
    z_l: int = tc.Z_DEFAULT_DAYS
    hedge: str = "unit"
    z_fit: str = "same"
    anchor: str | None = None
    asof: pd.Timestamp | None = None


def check(q: ScanQuery) -> None:
    if q.tf not in SCAN_TFS:
        raise ScanInputError(f"tf {q.tf!r} is not one of {', '.join(SCAN_TFS)}.")
    if q.z_l not in tc.Z_WINDOW_DAYS:
        raise ScanInputError(f"z_l {q.z_l} is not one of {', '.join(map(str, tc.Z_WINDOW_DAYS))}.")
    if q.hedge not in tc.HEDGES or q.z_fit not in tc.Z_FITS:
        raise ScanInputError("hedge is unit or ols; z_fit is same or prior.")
    if len(q.symbols) < 2:
        raise ScanInputError("The set needs at least two coins.")
    if len(q.symbols) > MAX_COINS:
        raise ScanInputError(f"The set holds at most {MAX_COINS} coins ({MAX_COINS * (MAX_COINS - 1) // 2} pairs).")


# --- pure parts (golden and property tests) --------------------------------------------------------------------------

def share_below(z_daily: np.ndarray, latest_code: str | None = None) -> tuple[float | None, str | None, int]:
    """UI spec 7.2 on the trailing daily z values (last = latest): (share, code, days with a z value). The latest
    value counts among them as a tie with itself (ties count half). A latest day without a z value reads its own
    code (`latest_code`, the Timetable 5.1 reason)."""
    z = np.asarray(z_daily, dtype="float64")
    ok = z[np.isfinite(z)]
    if len(ok) < SHARE_MIN:
        return None, DIST_SHORT, int(len(ok))
    latest = z[-1]
    if not np.isfinite(latest):
        return None, latest_code or tc.ZERO_VARIANCE, int(len(ok))
    below = int((ok < latest).sum())
    ties = int((ok == latest).sum())
    return (below + 0.5 * ties) / len(ok), None, int(len(ok))


def _with_history(a: np.ndarray, b: np.ndarray, keep: int) -> tuple[np.ndarray, np.ndarray]:
    """The last `keep` values with the newest earlier bar where both legs are priced put in front (NaN when there is
    none). `rolling_spread`'s windows of the kept bars never reach index 0, and its `context_short_history` test sees
    the same first paired bar it would see over the whole series."""
    head = len(a) - keep
    both = np.nonzero(np.isfinite(a[:head]) & np.isfinite(b[:head]))[0] if head > 0 else np.array([], dtype=int)
    if len(both):
        i = int(both[-1])
        return np.concatenate([[a[i]], a[head:]]), np.concatenate([[b[i]], b[head:]])
    return np.concatenate([[np.nan], a[max(head, 0):]]), np.concatenate([[np.nan], b[max(head, 0):]])


def latest_spread(la: np.ndarray, lb: np.ndarray, n_bars: int, hedge: str, z_fit: str
                  ) -> tuple[float | None, float | None, str | None]:
    """Timetable 5.1 / 5.2 z and β at the last bar of ln closes `la`, `lb` (the whole series' values)."""
    lag = 1 if z_fit == "prior" else 0
    a, b = _with_history(la, lb, n_bars + lag)
    z, beta, _valid, code = tc.rolling_spread(a, b, n_bars, hedge, z_fit)
    zz, bb = z[-1], beta[-1]
    return (float(zz) if np.isfinite(zz) else None, float(bb) if np.isfinite(bb) else None,
            None if np.isfinite(zz) else (code[-1] or tc.ZERO_VARIANCE))


def daily_z(la: np.ndarray, lb: np.ndarray, n_days: int, hedge: str, z_fit: str, days: int = SHARE_DAYS
            ) -> tuple[np.ndarray, str | None]:
    """Daily z at each of the last `days` daily bars (whole-series values) and the latest day's code."""
    lag = 1 if z_fit == "prior" else 0
    a, b = _with_history(la, lb, days + n_days + lag)
    z, _beta, _valid, code = tc.rolling_spread(a, b, n_days, hedge, z_fit)
    return z[-days:], code[-1]


def window_corr(ra: np.ndarray, rb: np.ndarray, expected: int, bars_per_day: int) -> ScanCorr:
    """Phase 04 `corr_legs` over the last `expected` grid returns: pairwise deletion, `coverage_ok`, then
    `co_movement_stats` (r and its 95 % range)."""
    x, y = ra[-expected:], rb[-expected:]
    m = np.isfinite(x) & np.isfinite(y)
    n = int(m.sum())
    if not cm.coverage_ok(n, expected):
        return ScanCorr(r=None, low=None, high=None, bars_used=n, bars_expected=expected, code=tc.COVERAGE)
    st = cm.co_movement_stats(x[m], y[m], bars_per_day)
    if st.r is None:
        return ScanCorr(r=None, low=None, high=None, bars_used=n, bars_expected=expected, code=tc.ZERO_VARIANCE)
    return ScanCorr(r=st.r, low=st.low, high=st.high, bars_used=n, bars_expected=expected, code=None)


def window_spread_vol(ra: np.ndarray, rb: np.ndarray, expected: int, bars_per_day: int) -> ScanValue:
    x, y = ra[-expected:], rb[-expected:]
    m = np.isfinite(x) & np.isfinite(y)
    if not cm.coverage_ok(int(m.sum()), expected):
        return ScanValue(value=None, code=tc.COVERAGE)
    v = pair_context.spread_vol(x[m], y[m], bars_per_day)
    return ScanValue(value=v, code=None) if v is not None else ScanValue(value=None, code=tc.COVERAGE)


def log_returns_on_grid(close: np.ndarray) -> np.ndarray:
    """`co_movement.log_returns` on a grid: ln(close_t / close_{t-1}) for consecutive bars, NaN elsewhere."""
    c = np.asarray(close, dtype="float64")
    out = np.full(len(c), np.nan)
    if len(c) > 1:
        with np.errstate(invalid="ignore", divide="ignore"):
            out[1:] = np.log(c[1:] / c[:-1])
    return out


def _spark(values: list[float | None]) -> list[float | None]:
    if len(values) <= SPARK_POINTS:
        return values
    idx = np.unique(np.linspace(0, len(values) - 1, SPARK_POINTS).round().astype(int))
    return [values[i] for i in idx]


# --- the scan ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Scan:
    rows: list[PairScanRow]
    fields: dict


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _grid(cap: pd.Timestamp, step: pd.Timedelta, n: int) -> pd.DatetimeIndex:
    return pd.date_range(cap - n * step, cap - step, freq=step)


def build_scan(q: ScanQuery, sort: str, direction: str, page: int, now: datetime, *,
               universe: universe_data.PairUniverse | None = None) -> PairScanResponse:
    """Raises `ScanInputError` and `AnchorError` (422)."""
    check(q)
    if sort not in SORTS or direction not in ("asc", "desc"):
        raise ScanInputError(f"sort is one of {', '.join(SORTS)}; dir is asc or desc.")
    if page < 1:
        raise ScanInputError("page starts at 1.")
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    by_symbol = {c.symbol: c for c in pu.coins} if not coin_list.missing(pu) else {}
    known = [s for s in q.symbols if s in by_symbol and by_symbol[s].coin_id]
    unknown = [s for s in q.symbols if s not in known]
    clock = q.asof if q.asof is not None else pd.Timestamp(now).tz_convert("UTC")
    resolved = anchors.resolve_anchor(q.anchor, q.tf, clock.to_pydatetime())
    cap, dcap = anchors.newest_close(q.tf, clock), anchors.newest_close("1d", clock)
    ids = [by_symbol[s].coin_id for s in known]
    key = ("pair-scan", tuple(known), q.tf, q.z_l, q.hedge, q.z_fit, resolved.instant.value, cap.value, dcap.value,
           str(cache.cache_root()), tc.fingerprints(ids, (q.tf, "1d")))
    with server_timing.phase("compute"):
        scan: _Scan = screen_analytics.cached(key, (q.tf, "1d"),
                                              lambda: _compute(q, known, ids, resolved, cap, dcap, now))
    rows = order_rows(scan.rows, sort, direction)
    pages = max(1, math.ceil(len(rows) / PAGE_SIZE))
    page_rows = rows[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
    used = {c for r in page_rows for c in _codes_of(r)}
    return PairScanResponse(
        **scan.fields, unknown=unknown, sort=sort, dir=direction, page=page, pages=pages, total=len(rows),
        rows=page_rows, codes={c: PHRASES[c].format(days=q.z_l) for c in sorted(used)},
        sources=sources.status_rows(total=len(known), covered={}, now=now))


def _codes_of(r: PairScanRow) -> list[str]:
    cells = [r.corr_20d, r.corr_60d, r.corr_90d, r.corr_change_20d_vs_90d, r.spread_vol_per_day,
             r.spread_standardized, r.share_below, r.hedge_ratio, r.ratio_change_since_anchor, r.coverage]
    return [c.code for c in cells if c.code]


def _sort_value(r: PairScanRow, sort: str):
    if sort == "pair":
        return (r.long, r.short)
    cell = getattr(r, sort)
    return cell.r if sort.startswith("corr_") and sort != "corr_change_20d_vs_90d" else (
        cell.bars_used / cell.bars_expected if sort == "coverage" and cell.bars_expected else cell.value)


def order_rows(rows: list[PairScanRow], sort: str, direction: str) -> list[PairScanRow]:
    """Python orders (as the ledger): by the column, nulls last in both directions, ties by the pair's symbols."""
    if sort == "pair":
        return sorted(rows, key=lambda r: (r.long, r.short), reverse=direction == "desc")
    have = [r for r in rows if _sort_value(r, sort) is not None]
    none = sorted((r for r in rows if _sort_value(r, sort) is None), key=lambda r: (r.long, r.short))
    have.sort(key=lambda r: (r.long, r.short))
    have.sort(key=lambda r: _sort_value(r, sort), reverse=direction == "desc")    # stable: ties keep symbol order
    return have + none


def _daily_part(known: list[str], ids: list[str], q: ScanQuery, dcap: pd.Timestamp, now) -> dict:
    """`share_below` for every pair, keyed by (long, short): the daily z history only."""
    key = ("pair-scan-share", tuple(known), q.z_l, q.hedge, q.z_fit, dcap.value, str(cache.cache_root()),
           tc.fingerprints(ids, ("1d",)))
    return screen_analytics.cached(key, ("1d",), lambda: _share_all(known, ids, q, dcap, now))


def _share_all(known: list[str], ids: list[str], q: ScanQuery, dcap: pd.Timestamp, now) -> dict:
    day = pd.Timedelta(days=1)
    lag = 1 if q.z_fit == "prior" else 0
    grid = _grid(dcap, day, SHARE_DAYS + q.z_l + lag + MARGIN_DAYS)
    read = bar_store.read_usd_bars_many(ids, "1d", grid[0], dcap, now=now)
    rows = sources.load()
    logs = {}
    for sym, cid in zip(known, ids):
        s = tc._on_grid(read.get(cid), grid, rows)
        with np.errstate(invalid="ignore", divide="ignore"):
            logs[sym] = np.log(s.close)
    out = {}
    for i, a in enumerate(known):
        for b in known[i + 1:]:
            z, last_code = daily_z(logs[a], logs[b], q.z_l, q.hedge, q.z_fit)
            share, code, n = share_below(z, last_code)
            out[(a, b)] = ScanShare(value=share, code=code, z_latest=float(z[-1]) if np.isfinite(z[-1]) else None,
                                    days_with_z=n, days=SHARE_DAYS, dist=distribution(z.tolist()))
    return out


def _compute(q: ScanQuery, known: list[str], ids: list[str], resolved: anchors.AnchorResolved, cap: pd.Timestamp,
             dcap: pd.Timestamp, now) -> _Scan:
    step = pd.Timedelta(seconds=bar_store.STEP_S[q.tf])
    bpd = tc.BARS_PER_DAY[q.tf]
    lag = 1 if q.z_fit == "prior" else 0
    n_z = q.z_l * bpd
    n_bars = max(max(CORR_DAYS) * bpd + 1, n_z + lag, SPREAD_DAYS * bpd + 1) + MARGIN_DAYS * bpd
    a0 = resolved.instant
    start = min(cap - n_bars * step, a0)
    grid = pd.date_range(start, cap - step, freq=step)
    read = bar_store.read_usd_bars_many(ids, q.tf, grid[0], cap, now=now)
    rows = sources.load()
    ser = {sym: tc._on_grid(read.get(cid), grid, rows) for sym, cid in zip(known, ids)}
    raw = {sym: read.get(cid) for sym, cid in zip(known, ids)}
    with np.errstate(invalid="ignore", divide="ignore"):
        logs = {sym: np.log(s.close) for sym, s in ser.items()}
    rets = {sym: log_returns_on_grid(s.close) for sym, s in ser.items()}
    shares = _daily_part(known, ids, q, dcap, now)
    in_anchor = grid >= a0
    anchor_grid = grid[in_anchor]
    out: list[PairScanRow] = []
    for i, a in enumerate(known):
        for b in known[i + 1:]:
            corrs = [window_corr(rets[a], rets[b], d * bpd, bpd) for d in CORR_DAYS]
            change = (ScanValue(value=corrs[0].r - corrs[2].r, code=None) if corrs[0].r is not None
                      and corrs[2].r is not None else ScanValue(value=None, code=corrs[0].code or corrs[2].code))
            z, beta, zcode = latest_spread(logs[a], logs[b], n_z, q.hedge, q.z_fit)
            ratio, spark = _ratio(raw[a], raw[b], anchor_grid, a0)
            out.append(PairScanRow(
                long=a, short=b, sources=list(dict.fromkeys(ser[a].sids + ser[b].sids)),
                corr_20d=corrs[0], corr_60d=corrs[1], corr_90d=corrs[2], corr_change_20d_vs_90d=change,
                spread_vol_per_day=window_spread_vol(rets[a], rets[b], SPREAD_DAYS * bpd, bpd),
                spread_standardized=ScanValue(value=z, code=zcode),
                share_below=shares[(a, b)],
                hedge_ratio=ScanValue(value=beta, code=None if beta is not None else zcode),
                ratio_change_since_anchor=ratio, coverage=corrs[2], ratio_spark=spark))
    fields = dict(
        generated_at=_iso(now), tf=q.tf, z_l=q.z_l, hedge=q.hedge, z_fit=q.z_fit,
        asof=None if q.asof is None else _iso(q.asof), newest_close=_iso(cap), newest_daily_close=_iso(dcap),
        anchor_resolved=AnchorOut(instant=_iso(a0), kind=resolved.kind, requested=resolved.requested,
                                  rounded=resolved.rounded, tf=resolved.tf),
        symbols=list(known))
    return _Scan(out, fields)


def _ratio(sa, sb, grid: pd.DatetimeIndex, a0: pd.Timestamp) -> tuple[ScanValue, list[float | None]]:
    """Phase 04 ratio since the anchor: r0 from the anchor bar's opens, the change at the last bar both legs close."""
    native = pair_analytics._same_quote(sa, sb)
    (cl, ol, _, _), (cs, os_, _, _) = pair_analytics._prices(sa, native), pair_analytics._prices(sb, native)
    if a0 not in ol.index or a0 not in os_.index or os_[a0] == 0:
        return ScanValue(value=None, code=tc.UNPRICED), []
    r0 = float(ol[a0] / os_[a0])
    closes = pair_analytics._ratio_on(grid, cl, cs)
    k = max((i for i, v in enumerate(closes) if v is not None), default=None)
    if k is None:
        return ScanValue(value=None, code=tc.UNPRICED), []
    spark = [1.0, *(None if v is None else v / r0 for v in closes)]
    return ScanValue(value=float(closes[k] / r0 - 1), code=None), _spark(spark)


__all__ = ["AnchorError", "ScanInputError", "ScanQuery", "build_scan", "share_below", "order_rows", "PHRASES",
           "DIST_SHORT"]
