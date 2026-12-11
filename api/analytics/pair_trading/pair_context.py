"""Pair context: how the two legs have moved together (Phase 04 Step B; owner decision 2026-11-20, CR-CM-1; REF 17).

Per leg the Screen's own row numbers for the same `cm` (`co_movement.leg_rows`, one code path). For the pair: the
correlation of the legs' returns (the long row's `corr_with_leg`), the spread volatility `std(r_L - r_S) * sqrt(bars
per day)` over the trailing 30 days at the `cm` bar size (window ending where the per-leg rows end, 80% of the
expected returns needed) and the BTC exposure at the split `wl * beta_L - (1 - wl) * beta_S`, with its three inputs
returned. Rows are cached by legs, `cm` and bar boundary; `wl` is applied after the cache. Past data only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import anchors, coin_list, pair
from api.analytics.pair_trading.anchors import AnchorError
from api.analytics.pair_trading.screen import BTC_SERIES, cached
from api.data import cache
from api.data.pair_trading import bar_store, identity, sources
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import CARRIES_VALUE, Provenance, Sourced
from api.models.pair_trading.pair import ContextLeg, PairContextLegs, PairContextResponse
from api.models.pair_trading.screen import CoMoveRow, WindowSpan

__all__ = ["PairContextResponse", "btc_exposure", "build_context", "spread_vol"]

SPREAD_WINDOW = "30d"
ORDER = {"source-unavailable": 0, "stale": 1, "ok": 2}


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _window(r: pd.Series, end: pd.Timestamp, expected: int, step: pd.Timedelta) -> pd.Series:
    """Returns of bars opening in [end - expected * step, end): the co-movement window (REF 17.2)."""
    return r[(r.index >= end - expected * step) & (r.index < end)] if len(r) else r


def _prov(s: bar_store.UsdBarSeries, end: pd.Timestamp, rows, unit: str) -> Provenance:
    label = rows[s.source_id].label if s.source_id in rows else s.source_id
    return Provenance(source_id=s.source_id, source_label=label, venue=label, observed_at=_iso(end), fetched_at=None,
                      unit=unit, quote=s.market.quote if s.market else None,
                      fx_source_id=s.prov.fx_source_id if s.prov else None,
                      fx_observed_at=s.prov.fx_observed_at if s.prov else None)


def spread_vol(r_long, r_short, bars_per_day: int) -> float | None:
    """`std(r_L - r_S, n - 1) * sqrt(bars per day)` on paired returns; None under two returns."""
    d = np.asarray(r_long, dtype="float64") - np.asarray(r_short, dtype="float64")
    if len(d) < 2:
        return None
    return float(np.std(d, ddof=1)) * math.sqrt(bars_per_day)


def btc_exposure(wl: float, beta_long: float, beta_short: float) -> float:
    return wl * beta_long - (1 - wl) * beta_short


@dataclass(frozen=True)
class _Core:
    fields: dict
    rows: tuple[CoMoveRow, CoMoveRow]
    symbols: tuple[str, str]


def build_context(long: str, short: str, tf: str | None, window: str | None, wl: float, now: datetime, *,
                  universe: universe_data.PairUniverse | None = None) -> PairContextResponse:
    """Raises `AnchorError` (kind `bad`) and `LegNotFound`."""
    tf, window = tf or "1h", window or "30d"
    cm._validate(tf, window)
    pair.check_split(wl)
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    lrow, srow = pair.resolve_legs(long, short, pu)
    if coin_list.missing(pu):
        return _list_missing(lrow, srow, tf, window, wl, now)
    for row in (lrow, srow):
        if not row.coin_id:
            raise AnchorError("bad", f"{row.symbol} has no CoinGecko id, so it has no stored bars.")
    key = ("pair-context", tf, window, lrow.coin_id, srow.coin_id, anchors.newest_close(tf, now),
           str(cache.cache_root()), str(identity.path()), str(sources.path()))
    core: _Core = cached(key, (tf,), lambda: _compute(lrow, srow, tf, window, now, pu))
    return PairContextResponse(**core.fields, wl=wl, btc_exposure_at_split=_exposure(wl, core))


def _exposure(wl: float, core: _Core) -> Sourced[float]:
    betas = [r.beta_btc for r in core.rows]
    for role, sym, b in zip(("long", "short"), core.symbols, betas):
        if b.value is None:
            return Sourced[float](value=None, state="unavailable-input",
                                  reason=f"{role} leg {sym}: beta to BTC {b.state}" + (f" ({b.reason})" if b.reason
                                                                                        else ""))
    worst = min(betas, key=lambda b: ORDER.get(b.state, 2))
    # REF 4 has one `prov`: the limiting leg (older observation; on a tie the long leg), both legs named, as `/pair`.
    older = betas[1] if (betas[1].prov.observed_at or "") < (betas[0].prov.observed_at or "") else betas[0]
    label = " / ".join(f"{sym} {b.prov.source_label}" for sym, b in zip(core.symbols, betas))
    return Sourced[float](value=btc_exposure(wl, betas[0].value, betas[1].value), state=worst.state,
                          prov=older.prov.model_copy(update={"unit": "beta to BTC", "source_label": label}),
                          unavailable_since=worst.unavailable_since)


def _leg(row: CoMoveRow) -> ContextLeg:
    return ContextLeg(symbol=row.symbol, coin_id=row.coin_id, state=row.state, reason=row.reason,
                      corr_btc=row.corr_btc, corr_btc_7d=row.corr_btc_7d, corr_btc_90d=row.corr_btc_90d,
                      beta_btc=row.beta_btc, residual_vol_per_day=row.residual_vol_per_day, span=row.span,
                      quote=row.quote, source_id=row.source_id, market=row.market, fx_source_id=row.fx_source_id)


def _compute(lrow, srow, tf: str, window: str, now: datetime, pu) -> _Core:
    cap = anchors.newest_close(tf, now)                 # the window `co_movement` reads, read once and shared
    start = cap - pd.Timedelta(days=cm.READ_DAYS + 1) - pd.Timedelta(seconds=bar_store.STEP_S[tf])
    read = bar_store.read_usd_bars_many([lrow.coin_id, srow.coin_id, BTC_SERIES], tf, start, cap, now=now)
    lr, sr = cm.leg_rows([lrow.coin_id, srow.coin_id], srow.coin_id, tf, window, now, universe=pu, read=read)
    rows = sources.load()
    sl, ss, btc = read[lrow.coin_id], read[srow.coin_id], read[BTC_SERIES]
    lctx = cm._Ctx(sl, btc, tf, now, rows)
    step, end = lctx.step, lctx.end
    if ss.state in CARRIES_VALUE:
        corr_legs, _, corr_span = lctx.corr(window, cm.log_returns(ss))
    else:
        corr_legs = Sourced(value=None, state="unavailable-input", reason=f"leg {srow.symbol}: no returns")
        corr_span = lctx.span(window, 0)
    spread, spread_span = _spread(lrow.symbol, srow.symbol, sl, ss, tf, end, step, rows)
    reference = _reference(btc, tf, window, now, rows)
    fields = dict(
        generated_at=_iso(now), sources=sources.status_rows(total=2, covered={}, now=now, rows=rows), tf=tf,
        window=window, coverage_rule=cm.COVERAGE_RULE, reference=reference,
        legs=PairContextLegs(long=_leg(lr), short=_leg(sr)), corr_legs=corr_legs, corr_legs_span=corr_span,
        pair_spread_vol_per_day=spread, spread_span=spread_span, beta_long=lr.beta_btc.value,
        beta_short=sr.beta_btc.value)
    return _Core(fields, (lr, sr), (lrow.symbol, srow.symbol))


def _reference(btc: bar_store.UsdBarSeries, tf: str, window: str, now: datetime, rows) -> Sourced[WindowSpan]:
    ref = cm._Ctx(btc if btc.market is not None else None, btc, tf, now, rows,
                  missing_reason=f"BTC series ({BTC_SERIES}): {btc.state}")
    if btc.market is not None and btc.state in CARRIES_VALUE and not btc.frame.empty:
        n = len(_window(cm.log_returns(btc), ref.end, cm.bars_expected(tf, window), ref.step))
        return Sourced(value=ref.span(window, n), state=btc.state, prov=_prov(btc, ref.end, rows, "window"),
                       unavailable_since=btc.unavailable_since)
    return Sourced(value=None, state="unavailable-input", reason=f"BTC series ({BTC_SERIES}): {btc.state}")


def _list_missing(lrow, srow, tf: str, window: str, wl: float, now: datetime) -> PairContextResponse:
    """The coin list itself is missing (`coin_list`): the BTC reference as usual, every leg and pair figure in the
    named state. Only the BTC series is read."""
    cap = anchors.newest_close(tf, now)
    start = cap - pd.Timedelta(days=cm.READ_DAYS + 1) - pd.Timedelta(seconds=bar_store.STEP_S[tf])
    btc = bar_store.read_usd_bars_many([BTC_SERIES], tf, start, cap, now=now)[BTC_SERIES]
    rows = sources.load()
    ctx = cm._Ctx(None, btc, tf, now, rows)
    st, since = coin_list.state(now)

    def none() -> Sourced:
        return Sourced(value=None, state=st, reason=coin_list.REASON, unavailable_since=since)

    def leg(row) -> ContextLeg:
        return ContextLeg(symbol=row.symbol, coin_id=None, state=st, reason=coin_list.REASON, corr_btc=none(),
                          corr_btc_7d=none(), corr_btc_90d=none(), beta_btc=none(), residual_vol_per_day=none(),
                          span=ctx.span(window, 0), quote=None, source_id=None, market=None, fx_source_id=None)

    return PairContextResponse(
        generated_at=_iso(now), sources=sources.status_rows(total=2, covered={}, now=now, rows=rows), tf=tf,
        window=window, coverage_rule=cm.COVERAGE_RULE, reference=_reference(btc, tf, window, now, rows),
        legs=PairContextLegs(long=leg(lrow), short=leg(srow)), corr_legs=none(), corr_legs_span=ctx.span(window, 0),
        pair_spread_vol_per_day=none(), spread_span=ctx.span(SPREAD_WINDOW, 0), btc_exposure_at_split=none(), wl=wl,
        beta_long=None, beta_short=None)


def _spread(lsym: str, ssym: str, sl: bar_store.UsdBarSeries, ss: bar_store.UsdBarSeries, tf: str,
            end: pd.Timestamp, step: pd.Timedelta, rows) -> tuple[Sourced[float], WindowSpan]:
    exp = cm.bars_expected(tf, SPREAD_WINDOW)
    firsts = [s.first_bar for s in (sl, ss) if s.first_bar is not None]
    first = _iso(max(firsts)) if firsts else None

    def span(n: int) -> WindowSpan:
        return WindowSpan(start=_iso(end - (exp + 1) * step), end=_iso(end), bars_expected=exp, bars_used=n,
                          first_bar=first)

    for role, sym, s in (("long", lsym, sl), ("short", ssym, ss)):
        if s.market is None or s.state not in CARRIES_VALUE:
            return Sourced(value=None, state="unavailable-input", reason=f"{role} leg {sym}: {s.state}"), span(0)
    a, b, _ = cm.paired_log_returns(sl, ss)
    a, b = _window(a, end, exp, step), _window(b, end, exp, step)
    n = len(a)
    if not cm.coverage_ok(n, exp):
        need = math.ceil(exp * 4 / 5)
        return Sourced(value=None, state="not-enough-history",
                       reason=f"{n}/{exp} returns (needs {need:,} = 80%)"), span(n)
    v = spread_vol(a.to_numpy(), b.to_numpy(), cm.BARS_PER_DAY[tf])
    worst = min((sl, ss), key=lambda s: ORDER[s.state])
    label = f"{rows[sl.source_id].label} {sl.market.market} / {rows[ss.source_id].label} {ss.market.market}"
    prov = _prov(sl, end, rows, "per day").model_copy(update={"source_label": label})
    return Sourced(value=v, state=worst.state, prov=prov, unavailable_since=worst.unavailable_since
                   if worst.state == "source-unavailable" else None), span(n)
