"""Pair: the ratio of two legs' US-dollar prices and three separately named figures since the anchor (Phase 04 Step A;
contracts REF 8.5 frozen formulas, 10 row 04).

Store reads only: one `bar_store.read_usd_bars_many` for both legs at `tf` over `[anchor, newest close)` and one at
15m for the 48-hour inset. Grid bar `i` opens at `anchor + i * step`; `times[0]` is the anchor (value `R_0` from the
anchor opens when both legs' baseline is `ok`), `times[i]` the close of grid bar `i - 1`. A ratio value exists only
where both legs have a US-dollar close (inner join on `ts_open`); same native quote: the native prices (the
conversion cancels), otherwise both converted. `gaps` are the maximal runs of grid bars without that joined close,
half-open `[open of the first, close of the last)`: inner, leading and trailing holes and conversion gaps alike.

Figures use the last grid bar where both legs are priced: `ratio_change = R_k / R_0 - 1`, `r_L`, `r_S` from
US-dollar prices, and the fixed-amount result `wl * r_L - (1 - wl) * r_S` (fraction, and dollars for `n`), computed
per request from the cached leg changes so the split and the amount never enter the shared cache key. A leg that is
not usable, or whose baseline is not `ok`, makes every figure a named state with the leg named. The ratio is a price
relation; nothing here names it a result of a position.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from api.analytics.pair_trading import anchors, coin_list
from api.analytics.pair_trading.anchors import AnchorError
from api.analytics.pair_trading.co_movement import LegNotFound
from api.analytics.pair_trading.screen import cached
from api.data import cache
from api.data.pair_trading import bar_store, identity, sources
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import CARRIES_VALUE, Provenance, Sourced
from api.models.pair_trading.pair import GapSpan, InsetSeries, PairLeg, PairLegs, PairResponse, RatioSeries
from api.models.pair_trading.screen import AnchorOut

__all__ = ["LegNotFound", "build_pair", "check_split", "INSET_BARS"]

INSET_TF = "15m"
INSET_BARS = 192                                   # 48 hours of 15m bars
LABEL_KEY = "before-costs"


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def check_split(wl: float, n: float | None = None) -> None:
    if not (isinstance(wl, (int, float)) and math.isfinite(wl) and 0 < wl < 1):
        raise AnchorError("bad", f"Split {wl!r} is not a number between 0 and 1.")
    if n is not None and not (isinstance(n, (int, float)) and math.isfinite(n) and n > 0):
        raise AnchorError("bad", f"Amount {n!r} is not a positive number.")


def resolve_legs(long: str, short: str, pu: universe_data.PairUniverse):
    """The two list rows; placeholders without a CoinGecko id when the list itself is missing (`coin_list`)."""
    if long == short:
        raise AnchorError("bad", "The long and the short leg must differ.")
    if coin_list.missing(pu):
        return [coin_list.placeholder(long), coin_list.placeholder(short)]
    out = []
    for sym in (long, short):
        row = next((c for c in pu.coins if c.symbol == sym), None)
        if row is None:
            raise LegNotFound(f"{sym} is not in the Pair Trading list")
        out.append(row)
    return out


@dataclass(frozen=True)
class _Leg:
    role: str                                      # long | short
    symbol: str
    s: bar_store.UsdBarSeries | None
    base: anchors.Baseline | None
    problem: tuple[str, str] | None                # (state, reason) when the leg gives no figure


@dataclass(frozen=True)
class _Core:
    """Everything of the response that does not depend on `wl` and `n` (the cached part)."""
    fields: dict
    r_long: float | None
    r_short: float | None
    state: str
    reason: str
    since: str | None
    prov: Provenance | None


def build_pair(long: str, short: str, anchor: str | None, tf: str | None, wl: float, n: float, now: datetime, *,
               universe: universe_data.PairUniverse | None = None) -> PairResponse:
    """Raises `AnchorError` (kinds `bad`, `retention`, `span`, `zero`) and `LegNotFound`."""
    check_split(wl, n)
    resolved = anchors.resolve_anchor(anchor, tf, now)
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    lrow, srow = resolve_legs(long, short, pu)
    nbars = anchors.check(resolved, now)
    key = ("pair", long, short, lrow.coin_id, srow.coin_id, resolved.requested, resolved.instant, resolved.tf,
           anchors.newest_close(resolved.tf, now), anchors.newest_close(INSET_TF, now), str(cache.cache_root()),
           identity.registry_stamp(), str(sources.path()))
    core: _Core = cached(key, (resolved.tf, INSET_TF), lambda: _compute(resolved, nbars, lrow, srow, now))
    if core.r_long is None or core.r_short is None:
        frac = usd = Sourced[float](value=None, state=core.state, reason=core.reason)
    else:
        f = wl * core.r_long - (1 - wl) * core.r_short
        frac = Sourced[float](value=f, state=core.state, reason=core.reason, unavailable_since=core.since,
                              prov=core.prov.model_copy(update={"unit": "fraction of the amount"}))
        usd = Sourced[float](value=n * f, state=core.state, reason=core.reason, unavailable_since=core.since,
                             prov=core.prov.model_copy(update={"unit": "US dollars"}))
    out = PairResponse(**core.fields, wl=wl, n=n, fixed_amount_result_fraction=frac, fixed_amount_result_usd=usd,
                       fixed_amount_label_key=LABEL_KEY)
    return coin_list.relabel(out, now) if coin_list.missing(pu) else out


def _leg(role: str, row, s: bar_store.UsdBarSeries | None, resolved) -> _Leg:
    name = f"{role} leg {row.symbol}"
    if s is None:
        return _Leg(role, row.symbol, None, None, ("no-market-data-source", f"{name}: no CoinGecko id for this coin"))
    if s.market is None or s.state not in CARRIES_VALUE:
        why = f"{name}: {s.state}" + (f" ({s.reason})" if s.reason else "")
        return _Leg(role, row.symbol, s, None, (s.state, why))
    b = anchors.baseline(s, resolved, s.market)
    first = _iso(s.first_bar) if s.first_bar is not None else None
    if b.state == "own_start":
        return _Leg(role, row.symbol, s, b, ("anchor-not-covered", f"{name} started after the anchor (listed "
                                                                   f"{b.own_start_date}); first collected bar {first}"))
    if b.state == "anchor-not-covered":
        tail = f"; first collected bar {first}" if first else ""
        return _Leg(role, row.symbol, s, b, ("anchor-not-covered", f"{name}: no bar at the anchor{tail}"))
    if b.state == "conversion-unavailable":
        return _Leg(role, row.symbol, s, b, ("conversion-unavailable", f"{name}: no conversion bar at the anchor"))
    return _Leg(role, row.symbol, s, b, None)


def _prices(s: bar_store.UsdBarSeries | None, native: bool) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
    """(ratio close, ratio open, US-dollar close, US-dollar open) indexed by `ts_open`; ratio prices are native when
    both legs share a quote, and exist only where the US-dollar close exists (a missing conversion bar is a gap)."""
    if s is None or s.market is None or s.state not in CARRIES_VALUE or s.frame.empty:
        e = pd.Series(dtype="float64")
        return e, e, e, e
    f = s.frame
    idx = pd.DatetimeIndex(f["ts_open"])
    cu = pd.Series(f["close_usd"].to_numpy(dtype="float64"), index=idx)
    ou = pd.Series(f["open_usd"].to_numpy(dtype="float64"), index=idx)
    if native:
        c = pd.Series(f["close"].to_numpy(dtype="float64"), index=idx).where(cu.notna())
        o = pd.Series(f["open"].to_numpy(dtype="float64"), index=idx).where(ou.notna())
    else:
        c, o = cu, ou
    return c.dropna(), o.dropna(), cu.dropna(), ou.dropna()


def _same_quote(a: bar_store.UsdBarSeries | None, b: bar_store.UsdBarSeries | None) -> bool:
    return (a is not None and b is not None and a.market is not None and b.market is not None
            and a.market.quote == b.market.quote)


def _ratio_on(grid: pd.DatetimeIndex, cl: pd.Series, cs: pd.Series) -> list[float | None]:
    out: list[float | None] = []
    for t in grid:
        a, b = cl.get(t), cs.get(t)
        out.append(float(a / b) if a is not None and b is not None and b != 0 else None)
    return out


def _gap_runs(grid: pd.DatetimeIndex, present: list[bool], step: pd.Timedelta) -> list[GapSpan]:
    out, start = [], None
    for t, ok in zip(grid, present):
        if not ok and start is None:
            start = t
        if ok and start is not None:
            out.append(GapSpan(start=_iso(start), end=_iso(t)))
            start = None
    if start is not None:
        out.append(GapSpan(start=_iso(start), end=_iso(grid[-1] + step)))
    return out


def _inset(lrow, srow, now) -> InsetSeries:
    step = pd.Timedelta(seconds=bar_store.STEP_S[INSET_TF])
    end = anchors.newest_close(INSET_TF, now)
    lo = end - INSET_BARS * step
    ids = [c for c in (lrow.coin_id, srow.coin_id) if c]
    read = bar_store.read_usd_bars_many(ids, INSET_TF, lo, end, now=now) if ids else {}
    sl, ss = read.get(lrow.coin_id), read.get(srow.coin_id)
    native = _same_quote(sl, ss)
    cl, cs = _prices(sl, native)[0], _prices(ss, native)[0]
    grid = pd.date_range(lo, end - step, freq=step)
    values = _ratio_on(grid, cl, cs)
    return InsetSeries(tf=INSET_TF, times=[_iso(t + step) for t in grid], values=values,
                       gaps=_gap_runs(grid, [v is not None for v in values], step))


def _compute(resolved: anchors.AnchorResolved, nbars: int, lrow, srow, now: datetime) -> _Core:
    step = pd.Timedelta(seconds=bar_store.STEP_S[resolved.tf])
    a = resolved.instant
    grid = pd.date_range(a, a + (nbars - 1) * step, freq=step)
    ids = [c for c in (lrow.coin_id, srow.coin_id) if c]
    read = bar_store.read_usd_bars_many(ids, resolved.tf, a, a + nbars * step, now=now) if ids else {}
    rows = sources.load()
    sl, ss = read.get(lrow.coin_id) if lrow.coin_id else None, read.get(srow.coin_id) if srow.coin_id else None
    legs = [_leg("long", lrow, sl, resolved), _leg("short", srow, ss, resolved)]
    native = _same_quote(sl, ss)
    (cl, ol, ul, _), (cs, os_, us, _) = _prices(sl, native), _prices(ss, native)
    closes = _ratio_on(grid, cl, cs)
    both_ok = all(x.base is not None and x.base.state == "ok" for x in legs)
    r0 = None
    if both_ok and a in ol.index and a in os_.index and os_[a] != 0:
        r0 = float(ol[a] / os_[a])
    values = [r0, *closes]
    times = [_iso(a), *(_iso(t + step) for t in grid)]
    gaps = _gap_runs(grid, [v is not None for v in closes], step)
    k = max((i for i, v in enumerate(closes) if v is not None), default=None)
    tk = grid[k] if k is not None else None
    last_at = _iso(tk + step) if tk is not None else None

    def leg_out(x: _Leg, usd_close: pd.Series) -> PairLeg:
        s = x.s
        p0 = x.base.p0 if x.base is not None and x.base.state == "ok" else None
        changes: list[float | None] = [None] * (nbars + 1)
        if p0 is not None and x.problem is None:
            changes[0] = 0.0
            for i, t in enumerate(grid):
                v = usd_close.get(t)
                if v is not None and not pd.isna(v):
                    changes[i + 1] = float(v / p0 - 1)
        label = rows[s.source_id].label if s is not None and s.source_id in rows else None
        return PairLeg(
            symbol=x.symbol, coin_id=(lrow if x.role == "long" else srow).coin_id,
            state=s.state if s is not None else "no-market-data-source",
            reason=x.problem[1] if x.problem else (s.reason if s is not None else ""),
            source_id=s.source_id if s is not None else None, source_label=label,
            market=s.market.market if s is not None and s.market else None,
            quote=s.market.quote if s is not None and s.market else None,
            fx_source_id=s.prov.fx_source_id if s is not None and s.prov else None,
            fx_observed_at=s.prov.fx_observed_at if s is not None and s.prov else None,
            first_bar=_iso(s.first_bar) if s is not None and s.first_bar is not None else None,
            observed_at=s.prov.observed_at if s is not None and s.prov else None,
            unavailable_since=s.unavailable_since if s is not None else None,
            baseline_state=x.base.state if x.base is not None else "none", p0_usd=p0,
            last_usd=float(usd_close[tk]) if tk is not None and tk in usd_close.index else None,
            last_at=last_at if tk is not None else None, changes=changes)

    out_legs = PairLegs(long=leg_out(legs[0], ul), short=leg_out(legs[1], us))
    sources_rows = sources.status_rows(total=2, covered=_covered(legs), now=now, rows=rows)
    fields = dict(
        generated_at=_iso(now), sources=sources_rows,
        anchor_resolved=AnchorOut(instant=_iso(a), kind=resolved.kind, requested=resolved.requested,
                                  rounded=resolved.rounded, tf=resolved.tf),
        tf=resolved.tf, ratio=RatioSeries(times=times, values=values, gaps=gaps), inset=_inset(lrow, srow, now),
        legs=out_legs)
    problem = next((x.problem for x in legs if x.problem is not None), None)
    if problem is None and (r0 is None or k is None):
        problem = ("unavailable-input", "no bar where both legs are priced since the anchor")
    if problem is not None:
        none = Sourced[float](value=None, state=problem[0], reason=problem[1])
        fields.update(ratio_change=none, long_change=none, short_change=none)
        return _Core(fields, None, None, problem[0], problem[1], None, None)
    state, reason, since, limiting = _pair_state(legs)
    r_long = float(ul[tk] / legs[0].base.p0 - 1)
    r_short = float(us[tk] / legs[1].base.p0 - 1)
    pair_prov = _prov(limiting.s, rows, last_at, "fraction since the anchor",
                      label=f"{_series_name(legs[0].s, rows)} / {_series_name(legs[1].s, rows)}")
    fields.update(
        ratio_change=Sourced[float](value=float(closes[k] / r0 - 1), state=state, reason=reason,
                                    unavailable_since=since, prov=pair_prov),
        long_change=_own(legs[0], r_long, rows, last_at),
        short_change=_own(legs[1], r_short, rows, last_at))
    return _Core(fields, r_long, r_short, state, reason, since, pair_prov)


def _covered(legs: list[_Leg]) -> dict[str, int]:
    out: dict[str, int] = {}
    for x in legs:
        if x.s is not None and x.s.market is not None and x.s.state in CARRIES_VALUE:
            out[x.s.source_id] = out.get(x.s.source_id, 0) + 1
    return out


def _series_name(s: bar_store.UsdBarSeries, rows) -> str:
    label = rows[s.source_id].label if s.source_id in rows else s.source_id
    return f"{label} {s.market.market}"


def _prov(s: bar_store.UsdBarSeries, rows, observed: str, unit: str, *, label: str | None = None) -> Provenance:
    own = rows[s.source_id].label if s.source_id in rows else s.source_id
    return Provenance(source_id=s.source_id, source_label=label or own, venue=own, observed_at=observed,
                      fetched_at=s.prov.fetched_at if s.prov else None, unit=unit, quote=s.market.quote,
                      fx_source_id=s.prov.fx_source_id if s.prov else None,
                      fx_observed_at=s.prov.fx_observed_at if s.prov else None)


def _pair_state(legs: list[_Leg]) -> tuple[str, str, str | None, _Leg]:
    """State of the pair figures and the limiting leg: the one leg whose state is not `ok`; otherwise the leg whose
    own newest bar is older; on a tie the long leg."""
    bad = [x for x in legs if x.s.state != "ok"]
    if len(bad) == 1:
        limiting = bad[0]
    else:
        tl = legs[0].s.frame["ts_open"].iloc[-1] if not legs[0].s.frame.empty else None
        ts = legs[1].s.frame["ts_open"].iloc[-1] if not legs[1].s.frame.empty else None
        limiting = legs[1] if tl is not None and ts is not None and ts < tl else legs[0]
    order = {"source-unavailable": 0, "stale": 1, "ok": 2}
    worst = min(legs, key=lambda x: order[x.s.state])
    state = worst.s.state
    reason = "; ".join(f"{x.role} leg {x.symbol}: {x.s.state}" for x in legs if x.s.state != "ok")
    since = worst.s.unavailable_since if state == "source-unavailable" else None
    return state, reason, since, limiting


def _own(x: _Leg, r: float, rows, observed: str) -> Sourced[float]:
    s = x.s
    reason = f"{x.role} leg {x.symbol}: {s.state}" if s.state != "ok" else ""
    return Sourced[float](value=r, state=s.state, reason=reason, prov=_prov(s, rows, observed,
                                                                            "fraction since the anchor"),
                          unavailable_since=s.unavailable_since if s.state == "source-unavailable" else None)
