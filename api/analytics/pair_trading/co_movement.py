"""Co-movement with BTC (Phase 03 Step CM2/CM6; owner decision 2026-11-20, CR-CM-1; contracts REF 17).

Inputs are US-dollar bars from the store (`bar_store.read_usd_bars_many`, one batched read). Per bar the log return
`ln(close_usd_t / close_usd_{t-1})` exists only when both bars and both conversion bars exist (no return spans a
gap); coin and `btc-reference` returns are paired on `ts_open` (pairwise deletion); nothing is filled. Standard
deviations use `n - 1`. Correlation, beta and residual volatility use converted returns; the ratio volatility uses the
same converted returns (the same-quote shortcut is exactly equal there and not needed).

Window: it ends at the close of the newest completed `btc-reference` bar at `tf` (never later than `now` floored to
`tf`) and holds `bars_expected` returns (one lead-in bar). A value needs `bars_used * 5 >= bars_expected * 4` (80%);
otherwise `not-enough-history` with the counts and the coin's first bar. Read by Phase 04 for the Pair view.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

from api.analytics.pair_trading import anchors, coin_list
from api.analytics.pair_trading.anchors import AnchorError
from api.analytics.pair_trading.distribution import distribution
from api.analytics.pair_trading.screen import BTC_SERIES, cached, narrative_filter
from api.data import cache
from api.data.pair_trading import bar_store, identity, sources
from api.data.pair_trading import universe as universe_data
from api.middleware import server_timing
from api.models.pair_trading.common import CARRIES_VALUE, Coverage, Provenance, Sourced
from api.models.pair_trading.screen import (CoMoveGridCell, CoMoveGridResponse, CoMoveReference, CoMoveResponse,
                                            CoMoveRow, CorrValue, WindowSpan)

BARS_PER_DAY = {"1h": 24, "4h": 6, "1d": 1}
WINDOW_DAYS = {"7d": 7, "30d": 30, "90d": 90}
CM_TFS = tuple(BARS_PER_DAY)
CM_WINDOWS = tuple(WINDOW_DAYS)
HISTORY_DAYS = 90                                  # rolling 30-day line: one point per day over the last 90 days
READ_DAYS = HISTORY_DAYS + 30                      # 120 days back covers the earliest rolling window
COVERAGE_RULE = "80% of expected returns"
Z95 = 1.96


@dataclass(frozen=True)
class CoMoveStats:
    n: int
    state: str                                     # ok | unavailable-input
    reason: str = ""
    r: float | None = None
    low: float | None = None
    high: float | None = None
    beta: float | None = None
    residual_vol_per_day: float | None = None
    ratio_vol_per_day: float | None = None
    btc_vol_per_day: float | None = None


def bars_expected(tf: str, window: str) -> int:
    return WINDOW_DAYS[window] * BARS_PER_DAY[tf]


def coverage_ok(bars_used: int, bars_expected_: int) -> bool:
    """REF 17.2: `bars_used >= ceil(0.8 * bars_expected)`, in integers."""
    return bars_used * 5 >= bars_expected_ * 4


def co_movement_stats(r_coin, r_ref, bars_per_day: int) -> CoMoveStats:
    """REF 17.1 on paired returns (same length, already aligned)."""
    x = np.asarray(r_coin, dtype="float64")
    b = np.asarray(r_ref, dtype="float64")
    n = len(x)
    if n < 2 or len(b) != n:
        return CoMoveStats(n=n, state="unavailable-input", reason="fewer than two paired returns")
    dx, db = x - x.mean(), b - b.mean()
    s_xx, s_bb, s_xb = float(dx @ dx), float(db @ db), float(dx @ db)
    scale = math.sqrt(bars_per_day)
    btc_vol = math.sqrt(s_bb / (n - 1)) * scale
    if s_xx == 0 or s_bb == 0:
        return CoMoveStats(n=n, state="unavailable-input", reason="a series has zero variance in this window",
                           btc_vol_per_day=btc_vol if s_bb else None)
    r = max(-1.0, min(1.0, s_xb / math.sqrt(s_xx * s_bb)))
    if abs(r) == 1.0:
        low = high = r
    elif n > 3:
        z, half = math.atanh(r), Z95 / math.sqrt(n - 3)
        low, high = math.tanh(z - half), math.tanh(z + half)
    else:
        low = high = None
    d = x - b
    return CoMoveStats(n=n, state="ok", r=r, low=low, high=high, beta=s_xb / s_bb,
                       residual_vol_per_day=math.sqrt(max(0.0, s_xx * (1 - r * r)) / (n - 1)) * scale,
                       ratio_vol_per_day=float(np.std(d, ddof=1)) * scale, btc_vol_per_day=btc_vol)


def log_returns(series: bar_store.UsdBarSeries) -> pd.Series:
    """`ln(close_usd_t / close_usd_{t-1})` indexed by bar `ts_open`, only for consecutive bars with US-dollar closes."""
    f = series.frame
    if f.empty:
        return pd.Series(dtype="float64")
    step = pd.Timedelta(seconds=bar_store.STEP_S[series.interval])
    c = pd.Series(f["close_usd"].to_numpy(dtype="float64"), index=pd.DatetimeIndex(f["ts_open"])).dropna()
    prev = c.shift(1)
    consecutive = (c.index.to_series().diff() == step).to_numpy()
    out = np.log(c / prev)[consecutive]
    return out.dropna()


def paired_log_returns(series_a, series_b) -> tuple[pd.Series, pd.Series, int]:
    """Returns of both series on the bars where both exist (pairwise deletion), and their count."""
    ra, rb = log_returns(series_a), log_returns(series_b)
    idx = ra.index.intersection(rb.index)
    return ra.loc[idx], rb.loc[idx], len(idx)


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _window_end(btc: bar_store.UsdBarSeries, tf: str, now) -> pd.Timestamp:
    cap = anchors.newest_close(tf, now)
    if btc.frame.empty:
        return cap
    step = pd.Timedelta(seconds=bar_store.STEP_S[tf])
    return min(cap, btc.frame["ts_open"].iloc[-1] + step)


def _slice(r: pd.Series, end: pd.Timestamp, expected: int, step: pd.Timedelta) -> pd.Series:
    if r.empty:
        return r
    lo = end - expected * step                     # returns of bars opening lo .. end - step
    return r[(r.index >= lo) & (r.index < end)]


@dataclass
class _Coin:
    series: bar_store.UsdBarSeries | None
    state: str
    reason: str


def _prov(s: bar_store.UsdBarSeries, end: pd.Timestamp, rows, unit: str) -> Provenance:
    label = rows[s.source_id].label if s.source_id in rows else s.source_id
    return Provenance(source_id=s.source_id, source_label=label, venue=label, observed_at=_iso(end), fetched_at=None,
                      unit=unit, quote=s.market.quote if s.market else None,
                      fx_source_id=s.prov.fx_source_id if s.prov else None,
                      fx_observed_at=s.prov.fx_observed_at if s.prov else None)


def _value(state, reason, value, s, end, rows, unit, since=None):
    if value is None:
        return Sourced(value=None, state=state if state not in CARRIES_VALUE else "unavailable-input", reason=reason)
    return Sourced(value=value, state=state, reason=reason, prov=_prov(s, end, rows, unit), unavailable_since=since)


class _Ctx:
    """One coin against BTC at one `tf`: returns on the read span, window end, states."""

    def __init__(self, s: bar_store.UsdBarSeries | None, btc: bar_store.UsdBarSeries, tf: str, now, rows,
                 missing_reason: str = ""):
        self.s, self.btc, self.tf, self.rows = s, btc, tf, rows
        self.step = pd.Timedelta(seconds=bar_store.STEP_S[tf])
        self.end = _window_end(btc, tf, now)
        self.state, self.reason = "ok", ""
        # The coin's own state (for the leg column, which matches coin and leg only, REF 17.1).
        self.coin_state, self.coin_reason = "ok", ""
        if s is None:
            self.coin_state, self.coin_reason = "no-market-data-source", missing_reason or "no CoinGecko id for this coin"
        elif s.market is None or s.state not in CARRIES_VALUE:
            self.coin_state, self.coin_reason = s.state, s.reason
        elif s.market.quote != "USD" and not s.frame.empty and s.frame["close_usd"].notna().sum() == 0:
            self.coin_state, self.coin_reason = "conversion-unavailable", s.reason or f"no {s.market.quote} to USD bars"
        else:
            self.coin_state = s.state
        self.rc = log_returns(s) if self.coin_state in CARRIES_VALUE else pd.Series(dtype="float64")
        if s is None:
            self.state, self.reason = "no-market-data-source", missing_reason or "no CoinGecko id for this coin"
        elif s.market is None or s.state not in CARRIES_VALUE:
            self.state, self.reason = s.state, s.reason
        elif btc.market is None or btc.state not in CARRIES_VALUE or btc.frame.empty:
            self.state, self.reason = "unavailable-input", f"BTC series ({BTC_SERIES}): {btc.state}"
        elif s.market.quote != "USD" and not s.frame.empty and s.frame["close_usd"].notna().sum() == 0:
            self.state, self.reason = "conversion-unavailable", s.reason or f"no {s.market.quote} to USD bars"
        else:
            self.state = s.state
        if self.state in CARRIES_VALUE:
            self.rx, self.rb, _ = paired_log_returns(s, btc)
            self.rbtc = log_returns(btc)
        else:
            self.rx = self.rb = self.rbtc = pd.Series(dtype="float64")

    def span(self, window: str, used: int | None = None) -> WindowSpan:
        exp = bars_expected(self.tf, window)
        n = len(_slice(self.rx, self.end, exp, self.step)) if used is None else used
        first = self.s.first_bar if self.s is not None else None
        return WindowSpan(start=_iso(self.end - (exp + 1) * self.step), end=_iso(self.end), bars_expected=exp,
                          bars_used=n, first_bar=_iso(first) if first is not None else None)

    def stats(self, window: str, other: pd.Series | None = None) -> tuple[CoMoveStats | None, WindowSpan, str, str]:
        """Stats over `window` against BTC (or against `other` returns); (stats, span, state, reason)."""
        exp = bars_expected(self.tf, window)
        state, reason = (self.state, self.reason) if other is None else (self.coin_state, self.coin_reason)
        if state not in CARRIES_VALUE:
            return None, self.span(window, 0), state, reason
        if other is None:
            rx, rb = _slice(self.rx, self.end, exp, self.step), _slice(self.rb, self.end, exp, self.step)
        else:                                      # coin and leg matched on their own bars (REF 17.1)
            idx = self.rc.index.intersection(other.index)
            rx, rb = _slice(self.rc.loc[idx], self.end, exp, self.step), _slice(other.loc[idx], self.end, exp,
                                                                                self.step)
        span = self.span(window, len(rx))
        if not coverage_ok(len(rx), exp):
            need = math.ceil(exp * 4 / 5)
            first = f"; first stored {self.tf} bar {span.first_bar}" if span.first_bar else ""
            return None, span, "not-enough-history", (
                f"{len(rx)}/{exp} returns (needs {need:,} = 80%){first}")
        st = co_movement_stats(rx.to_numpy(), rb.to_numpy(), BARS_PER_DAY[self.tf])
        if st.state != "ok":
            return st, span, st.state, st.reason
        return st, span, state, ""

    def corr(self, window: str, other: pd.Series | None = None) -> tuple[Sourced[CorrValue], CoMoveStats | None,
                                                                         WindowSpan]:
        st, span, state, reason = self.stats(window, other)
        val = CorrValue(r=st.r, low=st.low, high=st.high) if st is not None and st.r is not None else None
        since = self.s.unavailable_since if self.s is not None else None
        return _value(state, reason, val, self.s, self.end, self.rows, "correlation of returns", since), st, span

    def history(self, times: list[pd.Timestamp]) -> list[float | None]:
        """Rolling 30-day `r` at each day point; null where that window fails the coverage rule."""
        if self.state not in CARRIES_VALUE or self.rx.empty:
            return [None] * len(times)
        exp = bars_expected(self.tf, "30d")
        ts = self.rx.index
        x, b = self.rx.to_numpy(), self.rb.to_numpy()
        cs = [np.concatenate([[0.0], np.cumsum(v)]) for v in (x, b, x * x, b * b, x * b)]
        out: list[float | None] = []
        for t in times:                            # window of returns opening in [t - exp * step, t)
            i0 = int(ts.searchsorted(t - exp * self.step, side="left"))
            i1 = int(ts.searchsorted(t, side="left"))
            n = i1 - i0
            if not coverage_ok(n, exp) or n < 2:
                out.append(None)
                continue
            sx, sb, sxx, sbb, sxb = (c[i1] - c[i0] for c in cs)
            vxx, vbb, vxb = sxx - sx * sx / n, sbb - sb * sb / n, sxb - sx * sb / n
            out.append(max(-1.0, min(1.0, vxb / math.sqrt(vxx * vbb))) if vxx > 0 and vbb > 0 else None)
        return out

    def btc_vol(self, window: str) -> Sourced[float]:
        exp = bars_expected(self.tf, window)
        if self.btc.market is None or self.btc.state not in CARRIES_VALUE or self.btc.frame.empty:
            return Sourced(value=None, state="unavailable-input", reason=f"BTC series ({BTC_SERIES}): {self.btc.state}")
        rb = _slice(self.rbtc if len(self.rbtc) else log_returns(self.btc), self.end, exp, self.step)
        if not coverage_ok(len(rb), exp):
            return Sourced(value=None, state="not-enough-history",
                           reason=f"{len(rb)}/{exp} BTC returns (needs {math.ceil(exp * 4 / 5):,} = 80%)")
        v = float(np.std(rb.to_numpy(), ddof=1)) * math.sqrt(BARS_PER_DAY[self.tf])
        return Sourced(value=v, state=self.btc.state, prov=_prov(self.btc, self.end, self.rows, "per day"),
                       unavailable_since=self.btc.unavailable_since)


def _history_times(end: pd.Timestamp) -> list[pd.Timestamp]:
    return [end - pd.Timedelta(days=k) for k in range(HISTORY_DAYS - 1, -1, -1)]


def _btc_key(btc: bar_store.UsdBarSeries):
    return (btc.source_id, btc.market.market) if btc.market is not None else None


def _validate(tf: str, window: str) -> None:
    if tf not in CM_TFS:
        raise AnchorError("bad", f"Bar size {tf!r} is not 1h, 4h or 1d.")
    if window not in CM_WINDOWS:
        raise AnchorError("bad", f"Window {window!r} is not 7d, 30d or 90d.")
    if (tf, window) == ("1d", "7d"):
        raise AnchorError("bad", "Not shown: daily returns over 7 days (1d bars need at least 30 days).")


def _read(ids: list[str], tf: str, now) -> dict[str, bar_store.UsdBarSeries]:
    cap = anchors.newest_close(tf, now)
    step = pd.Timedelta(seconds=bar_store.STEP_S[tf])
    return bar_store.read_usd_bars_many(ids, tf, cap - pd.Timedelta(days=READ_DAYS + 1) - step, cap, now=now)


class LegNotFound(LookupError):
    pass


def build_co_movement(tf: str | None, window: str | None, narr: list[str], with_symbol: str | None, now: datetime,
                      *, universe: universe_data.PairUniverse | None = None) -> CoMoveResponse:
    tf, window = tf or "1h", window or "30d"
    _validate(tf, window)
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    shown = narrative_filter(pu, narr)
    if with_symbol is not None and not coin_list.missing(pu) and not any(c.symbol == with_symbol for c in pu.coins):
        raise LegNotFound(f"{with_symbol} is not in the Pair Trading list")
    key = ("co-movement", tf, window, tuple(sorted(narr)), with_symbol, anchors.newest_close(tf, now),
           tuple((c.symbol, c.coin_id) for c in pu.coins), str(cache.cache_root()), identity.registry_stamp(),
           str(sources.path()))
    return cached(key, (tf,), lambda: _compute(tf, window, pu, shown, with_symbol, now), now=now)


def _compute(tf, window, pu, shown, with_symbol, now) -> CoMoveResponse:
    visible = [c for c in pu.coins if shown(c.symbol)]
    leg = next((c for c in pu.coins if c.symbol == with_symbol), None) if with_symbol else None
    ids = list(dict.fromkeys([c.coin_id for c in visible if c.coin_id]
                             + ([leg.coin_id] if leg is not None and leg.coin_id else []) + [BTC_SERIES]))
    with server_timing.phase("read"):                       # PT-UI-2b1 D-P2b-7: a miss only
        read = _read(ids, tf, now)
    rows = sources.load()
    btc = read[BTC_SERIES]
    bkey = _btc_key(btc)
    ref = _Ctx(btc if btc.market is not None else None, btc, tf, now, rows,
               missing_reason=f"BTC series ({BTC_SERIES}): {btc.state}")
    leg_returns = None
    if leg is not None and leg.coin_id and read[leg.coin_id].state in CARRIES_VALUE:
        leg_returns = log_returns(read[leg.coin_id])
    hist_times = _history_times(ref.end)
    out_rows, covered, drawn = [], {}, 0
    for c in visible:
        s = read.get(c.coin_id) if c.coin_id else None
        ctx = _Ctx(s, btc, tf, now, rows)
        corr, st, span = ctx.corr(window)
        c7, _, _ = ctx.corr("7d") if (tf, "7d") != ("1d", "7d") else (
            Sourced(value=None, state="not-covered", reason="not shown: daily returns over 7 days"), None, None)
        c90, _, _ = ctx.corr("90d")
        since = s.unavailable_since if s is not None else None
        change = (_value(corr.state, "", corr.value.r - c90.value.r, s, ctx.end, rows, "difference in correlation",
                         since) if corr.value is not None and c90.value is not None else
                  Sourced(value=None, state=corr.state if corr.value is None else c90.state,
                          reason=corr.reason or c90.reason))

        def num(v, unit):
            return _value(corr.state, corr.reason, v, s, ctx.end, rows, unit, since)

        with_leg = None
        if leg is not None:
            if leg_returns is None:
                with_leg = Sourced(value=None, state="unavailable-input", reason=f"leg {with_symbol}: no returns")
            else:
                with_leg, _, _ = ctx.corr(window, leg_returns)
        is_ref = bkey is not None and s is not None and s.market is not None and (s.source_id, s.market.market) == bkey
        if corr.value is not None:
            drawn += 1
            covered[s.source_id] = covered.get(s.source_id, 0) + 1
        out_rows.append(CoMoveRow(
            coin_id=c.coin_id, symbol=c.symbol, state=corr.state, reason=corr.reason, corr_btc=corr,
            corr_btc_7d=c7, corr_btc_90d=c90, corr_btc_change_vs_90d=change,
            beta_btc=num(st.beta if st is not None and st.state == "ok" else None, "beta to BTC"),
            residual_vol_per_day=num(st.residual_vol_per_day if st is not None and st.state == "ok" else None,
                                     "per day"),
            ratio_vol_per_day=num(st.ratio_vol_per_day if st is not None and st.state == "ok" else None, "per day"),
            corr_btc_history=ctx.history(hist_times), corr_with_leg=with_leg, span=span,
            quote=s.market.quote if s is not None and s.market else None, source_id=s.source_id if s else None,
            market=s.market.market if s is not None and s.market else None,
            fx_source_id=s.prov.fx_source_id if s is not None and s.prov else None, is_btc_reference=is_ref))
    total = len(pu.coins)
    cov = Coverage(shown=drawn, hidden=total - len(visible), unavailable=len(visible) - drawn, total=total)
    assert cov.shown + cov.hidden + cov.unavailable == cov.total
    ref_span = ref.span(window, len(_slice(log_returns(btc), ref.end, bars_expected(tf, window), ref.step))
                        if btc.market is not None else 0)
    ref_state = btc.state if btc.market is not None and not btc.frame.empty else (
        btc.state if btc.state != "ok" else "not-collected-yet")
    reference = CoMoveReference(
        span=(Sourced(value=ref_span, state=btc.state, prov=_prov(btc, ref.end, rows, "window"),
                      unavailable_since=btc.unavailable_since)
              if btc.market is not None and btc.state in CARRIES_VALUE and not btc.frame.empty else
              Sourced(value=None, state=ref_state if ref_state not in CARRIES_VALUE else "unavailable-input",
                      reason=f"BTC series ({BTC_SERIES}): {btc.state}")),
        btc_vol_per_day={"7d": ref.btc_vol("7d") if (tf, "7d") != ("1d", "7d") else Sourced(
            value=None, state="not-covered", reason="not shown: daily returns over 7 days"), "90d": ref.btc_vol("90d")})
    return CoMoveResponse(
        generated_at=_iso(now), sources=sources.status_rows(total=total, covered=covered, now=now, rows=rows),
        tf=tf, window=window, coverage_rule=COVERAGE_RULE, reference=reference, with_leg=with_symbol,
        rows=out_rows, coverage=cov, history_times=[_iso(t) for t in hist_times], universe_as_of=pu.as_of,
        distribution=_distributions(out_rows, with_symbol))


DIST_CORR = ("corr_btc", "corr_btc_7d", "corr_btc_90d")
DIST_NUM = ("corr_btc_change_vs_90d", "beta_btc", "residual_vol_per_day", "ratio_vol_per_day")


def _distributions(out_rows: list[CoMoveRow], with_symbol: str | None) -> dict:
    """PT-UI-2b1 D-P2b-2/3: one cross-section per numeric column over the response's rows, `ok` values only, never the
    BTC reference row; `corr_with_leg` (only with a leg) never the leg's own row. Correlations over `r`."""
    rows = [r for r in out_rows if not r.is_btc_reference]

    def ok(v):
        return v is not None and v.state == "ok"
    out = {k: distribution(getattr(r, k).value.r for r in rows if ok(getattr(r, k))) for k in DIST_CORR}
    out |= {k: distribution(getattr(r, k).value for r in rows if ok(getattr(r, k))) for k in DIST_NUM}
    if with_symbol is not None:
        out["corr_with_leg"] = distribution(r.corr_with_leg.value.r for r in rows
                                            if r.symbol != with_symbol and ok(r.corr_with_leg))
    return out


def build_co_movement_grid(symbol: str, now: datetime, *,
                           universe: universe_data.PairUniverse | None = None) -> CoMoveGridResponse:
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    if coin_list.missing(pu):
        coin = coin_list.placeholder(symbol)
        return coin_list.relabel(_grid(coin, pu, now), now, skip=("btc_vol_per_day",))
    coin = next((c for c in pu.coins if c.symbol == symbol), None)
    if coin is None:
        raise LegNotFound(f"{symbol} is not in the Pair Trading list")
    key = ("co-movement-grid", symbol, anchors.newest_close("1h", now), coin.coin_id, str(cache.cache_root()),
           identity.registry_stamp(), str(sources.path()))
    return cached(key, ("1h", "1d"), lambda: _grid(coin, pu, now))


def _grid(coin, pu, now) -> CoMoveGridResponse:
    rows = sources.load()
    ids = list(dict.fromkeys(([coin.coin_id] if coin.coin_id else []) + [BTC_SERIES]))
    cells, ctx1h, bkey = [], None, None
    for tf in CM_TFS:
        read = _read(ids, tf, now)
        btc = read[BTC_SERIES]
        s = read.get(coin.coin_id) if coin.coin_id else None
        ctx = _Ctx(s, btc, tf, now, rows)
        if tf == "1h":
            ctx1h, bkey = ctx, _btc_key(btc)
        for window in CM_WINDOWS:
            if (tf, window) == ("1d", "7d"):
                cells.append(CoMoveGridCell(tf=tf, window=window, corr=Sourced(
                    value=None, state="not-covered", reason="not shown: daily returns over 7 days"), span=None))
                continue
            corr, _, span = ctx.corr(window)
            cells.append(CoMoveGridCell(tf=tf, window=window, corr=corr, span=span))
    s = ctx1h.s
    corr30, st, _ = ctx1h.corr("30d")
    c90, _, _ = ctx1h.corr("90d")
    since = s.unavailable_since if s is not None else None
    ok = st is not None and st.state == "ok"
    change = (_value(corr30.state, "", corr30.value.r - c90.value.r, s, ctx1h.end, rows, "difference in correlation",
                     since) if corr30.value is not None and c90.value is not None else
              Sourced(value=None, state=corr30.state if corr30.value is None else c90.state,
                      reason=corr30.reason or c90.reason))
    hist_times = _history_times(ctx1h.end)
    total = len(pu.coins)
    return CoMoveGridResponse(
        generated_at=_iso(now), sources=sources.status_rows(total=total, covered={}, now=now, rows=rows),
        symbol=coin.symbol, coin_id=coin.coin_id, cells=cells, history_tf="1h",
        history_times=[_iso(t) for t in hist_times], corr_btc_history=ctx1h.history(hist_times),
        corr_btc_change_vs_90d=change,
        residual_vol_per_day=_value(corr30.state, corr30.reason, st.residual_vol_per_day if ok else None, s,
                                    ctx1h.end, rows, "per day", since),
        ratio_vol_per_day=_value(corr30.state, corr30.reason, st.ratio_vol_per_day if ok else None, s, ctx1h.end,
                                 rows, "per day", since),
        btc_vol_per_day={"7d": ctx1h.btc_vol("7d"), "90d": ctx1h.btc_vol("90d")},
        quote=s.market.quote if s is not None and s.market else None, source_id=s.source_id if s else None,
        market=s.market.market if s is not None and s.market else None,
        fx_source_id=s.prov.fx_source_id if s is not None and s.prov else None,
        is_btc_reference=bkey is not None and s is not None and s.market is not None
        and (s.source_id, s.market.market) == bkey)


# --- legs only (Phase 04 Step B1a, CR-P04-4; the functions above are unchanged) ----------------------------------

def leg_rows(coin_ids: list[str], with_id: str, tf: str, window: str, now: datetime, *,
             universe: universe_data.PairUniverse | None = None,
             read: dict[str, bar_store.UsdBarSeries] | None = None) -> list[CoMoveRow]:
    """The `build_co_movement(tf, window, [], with_symbol=<with_id's symbol>)` rows of `coin_ids` only, in the
    order given, from one read of those coins, `with_id` and `btc-reference`. The row code repeats `_compute`'s
    loop (the add-only grant forbids a shared helper); `test_co_movement_legs.py` holds the two equal. `read` lets a
    caller pass the same batched read (`read_window`) it uses itself, so the bars are read once."""
    _validate(tf, window)
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    by_id = {c.coin_id: c for c in pu.coins if c.coin_id}
    for cid in [*coin_ids, with_id]:
        if cid not in by_id:
            raise LegNotFound(f"{cid} is not in the Pair Trading list")
    leg = by_id[with_id]
    read = read if read is not None else _read(list(dict.fromkeys([*coin_ids, with_id, BTC_SERIES])), tf, now)
    rows = sources.load()
    btc = read[BTC_SERIES]
    bkey = _btc_key(btc)
    ref = _Ctx(btc if btc.market is not None else None, btc, tf, now, rows,
               missing_reason=f"BTC series ({BTC_SERIES}): {btc.state}")
    leg_returns = log_returns(read[with_id]) if read[with_id].state in CARRIES_VALUE else None
    hist_times = _history_times(ref.end)
    out: list[CoMoveRow] = []
    for cid in coin_ids:
        c, s = by_id[cid], read[cid]
        ctx = _Ctx(s, btc, tf, now, rows)
        corr, st, span = ctx.corr(window)
        c7, _, _ = ctx.corr("7d") if (tf, "7d") != ("1d", "7d") else (
            Sourced(value=None, state="not-covered", reason="not shown: daily returns over 7 days"), None, None)
        c90, _, _ = ctx.corr("90d")
        since = s.unavailable_since
        change = (_value(corr.state, "", corr.value.r - c90.value.r, s, ctx.end, rows, "difference in correlation",
                         since) if corr.value is not None and c90.value is not None else
                  Sourced(value=None, state=corr.state if corr.value is None else c90.state,
                          reason=corr.reason or c90.reason))
        ok = st is not None and st.state == "ok"

        def num(v, unit, corr=corr, s=s, ctx=ctx, since=since):
            return _value(corr.state, corr.reason, v, s, ctx.end, rows, unit, since)

        if leg_returns is None:
            with_leg = Sourced(value=None, state="unavailable-input", reason=f"leg {leg.symbol}: no returns")
        else:
            with_leg, _, _ = ctx.corr(window, leg_returns)
        is_ref = bkey is not None and s.market is not None and (s.source_id, s.market.market) == bkey
        out.append(CoMoveRow(
            coin_id=c.coin_id, symbol=c.symbol, state=corr.state, reason=corr.reason, corr_btc=corr,
            corr_btc_7d=c7, corr_btc_90d=c90, corr_btc_change_vs_90d=change,
            beta_btc=num(st.beta if ok else None, "beta to BTC"),
            residual_vol_per_day=num(st.residual_vol_per_day if ok else None, "per day"),
            ratio_vol_per_day=num(st.ratio_vol_per_day if ok else None, "per day"),
            corr_btc_history=ctx.history(hist_times), corr_with_leg=with_leg, span=span,
            quote=s.market.quote if s.market else None, source_id=s.source_id,
            market=s.market.market if s.market else None,
            fx_source_id=s.prov.fx_source_id if s.prov else None, is_btc_reference=is_ref))
    return out
