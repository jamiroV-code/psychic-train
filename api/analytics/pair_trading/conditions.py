"""Market-condition numbers for the strip on Screen and Pair (Phase 08 Step A; contracts REF 4, 8.6, 10; AC-18).

Store reads only (`bar_store.read_usd_bars_many`, one batched read per request, plus one `btc-reference` read per
other interval). Every input is a US-dollar bar of a coin's primary series (REF 8.6); a coin whose inputs are
incomplete is left out of a cross-coin number and counted by its state, never treated as zero or as "below". No bar
is filled. Each number is returned with its window, its counts and its source; the response holds no state name, no
good or bad wording and no timeframe suggestion.

Window: the cross-coin numbers at `tf` end at the close of the newest completed bar most coins hold (never later than
`now` floored to `tf`); the BTC average per interval ends at the close of the newest completed `btc-reference` bar.
Definitions (owner Q6, 08-12-26; parameters echoed in every response):

- average distance: mean of the newest `LENGTH` closes, `distance_pct = (close / average - 1) * 100`;
- share above: coins with `close > average` over coins whose average is computable;
- dispersion: population standard deviation across coins of `close_usd(last) / open_usd(first) - 1` over `WINDOW`
  bars, in percentage points;
- co-movement: mean Pearson correlation over every coin pair of the simple close-to-close returns inside the window;
- relative volume / trade count: newest bar over the mean of the `LOOKBACK` bars before it;
- volatility: sample standard deviation (`n - 1`) of simple bar returns over the window, per bar, not annualised.
"""
from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

from api.analytics.pair_trading import anchors
from api.analytics.pair_trading.distribution import distribution
from api.analytics.pair_trading.screen import BTC_SERIES, cached
from api.data import cache
from api.data.pair_trading import bar_store, identity, sources
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import CARRIES_VALUE, Provenance, Sourced
from api.models.pair_trading.conditions import (BtcAverage, CoinCounts, ConditionsCrossSection, ConditionsParameters,
                                                ConditionsResponse, ConditionsWindow, CrossCoinNumber,
                                                ShareAboveAverage, WithMedianNumber)

LENGTH = 200
WINDOW = 30
LOOKBACK = 20
MIN_BARS = WINDOW
BTC_INTERVALS = ("1h", "4h", "1d")
TFS = tuple(bar_store.STEP_S)
READ_SLACK = 48                                     # extra bars read so a lagging newest bar still fills the window

GAP = "a bar or its conversion is missing inside the window"
NO_TRADE_COUNT = "the source of this series has no trade count"


class ConditionsInputError(ValueError):
    """A refused parameter; the message is plain text."""


# --- pure numbers ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Measure:
    value: float | None
    state: str                                      # ok | not-enough-history | unavailable-input | missing
    reason: str = ""
    count: int = 0                                  # bars or coins used
    pairs: int = 0


@dataclass(frozen=True)
class Average:
    state: str
    reason: str = ""
    length: int = 0
    bars: int = 0                                   # bars of the window present with a US-dollar close
    close: float | None = None
    average: float | None = None
    distance_pct: float | None = None
    window_start: pd.Timestamp | None = None
    window_end: pd.Timestamp | None = None


def _num(v) -> float | None:
    if v is None:
        return None
    f = float(v)
    return None if math.isnan(f) else f


def average_distance(closes: Sequence[float | None], length: int, *, stored: int | None = None) -> Average:
    """Mean of the newest `length` closes and the newest close against it. Fewer than `length` bars stored is
    `not-enough-history` (never a shorter average); a missing close inside the window is `unavailable-input`."""
    vals = [_num(c) for c in closes]
    have = len(vals) if stored is None else stored
    if have < length:
        return Average(state="not-enough-history", reason=f"{have} of {length} bars stored", length=length,
                       bars=sum(v is not None for v in vals[-length:]))
    window = vals[-length:]
    present = [v for v in window if v is not None]
    if len(present) < length:
        return Average(state="unavailable-input", reason=GAP, length=length, bars=len(present))
    avg = math.fsum(present) / length
    if avg <= 0:
        return Average(state="unavailable-input", reason="average is not positive", length=length, bars=length)
    close = present[-1]
    return Average(state="ok", length=length, bars=length, close=close, average=avg,
                   distance_pct=(close / avg - 1) * 100)


@dataclass(frozen=True)
class Share:
    above: int
    computable: int
    left_out: int
    share_pct: float | None


def share_above(items: Sequence[Average]) -> Share:
    ok = [a for a in items if a.state == "ok"]
    above = sum(1 for a in ok if a.close > a.average)
    return Share(above=above, computable=len(ok), left_out=len(items) - len(ok),
                 share_pct=above / len(ok) * 100 if ok else None)


def window_return_pct(open_first: float, close_last: float) -> float:
    return (close_last / open_first - 1) * 100


def dispersion(returns_pct: Sequence[float]) -> Measure:
    """Population standard deviation across coins, in percentage points."""
    if len(returns_pct) < 2:
        return Measure(None, "unavailable-input", "fewer than two coins", count=len(returns_pct))
    return Measure(float(np.std(np.asarray(returns_pct, dtype="float64"), ddof=0)), "ok", count=len(returns_pct))


def bar_returns_pct(closes: Sequence[float]) -> list[float]:
    c = np.asarray(closes, dtype="float64")
    return list((c[1:] / c[:-1] - 1) * 100)


def mean_pair_correlation(returns: Sequence[Sequence[float]]) -> Measure:
    """Mean of the pairwise Pearson correlations of equal-length return rows (each row one coin)."""
    if len(returns) < 2:
        return Measure(None, "unavailable-input", "fewer than two coins", count=len(returns))
    m = np.asarray(returns, dtype="float64")
    c = np.corrcoef(m)
    iu = np.triu_indices(len(returns), k=1)
    vals = c[iu]
    return Measure(float(vals.mean()), "ok", count=len(returns), pairs=len(vals))


def relative_to_lookback(values: Sequence[float | None], lookback: int) -> Measure:
    """`values` oldest to newest: the newest over the mean of the `lookback` values before it."""
    vals = [_num(v) for v in values]
    if len(vals) < lookback + 1:
        return Measure(None, "not-enough-history", f"{len(vals)} of {lookback + 1} bars stored")
    window = vals[-(lookback + 1):]
    if any(v is None for v in window):
        return Measure(None, "unavailable-input", GAP)
    base = math.fsum(window[:-1]) / lookback
    if base <= 0:
        return Measure(None, "unavailable-input", "no activity in the earlier bars")
    return Measure(window[-1] / base, "ok", count=lookback + 1)


def relative_trade_count(values: Sequence[float | None], lookback: int) -> Measure:
    """As `relative_to_lookback`; a series with no trade count at all is `missing` (its source has none)."""
    if all(_num(v) is None for v in values):
        return Measure(None, "missing", NO_TRADE_COUNT)
    return relative_to_lookback(values, lookback)


def median_of(items: Sequence[Measure]) -> Measure:
    vals = [m.value for m in items if m.state == "ok" and m.value is not None]
    if not vals:
        return Measure(None, "unavailable-input", "no coin with this number", count=0)
    return Measure(float(statistics.median(vals)), "ok", count=len(vals))


def volatility(returns_pct: Sequence[float]) -> Measure:
    """Sample standard deviation (`n - 1`) of simple bar returns, per bar, not annualised."""
    if len(returns_pct) < 2:
        return Measure(None, "unavailable-input", "fewer than two returns", count=len(returns_pct))
    return Measure(float(np.std(np.asarray(returns_pct, dtype="float64"), ddof=1)), "ok", count=len(returns_pct))


# --- series windows -----------------------------------------------------------------------------------------------

def _step(interval: str) -> pd.Timedelta:
    return pd.Timedelta(seconds=bar_store.STEP_S[interval])


def _window(s: bar_store.UsdBarSeries, end: pd.Timestamp, n: int) -> pd.DataFrame:
    """The `n` grid slots opening `end - n * step` .. `end - step`; absent bars are NaN rows (never filled)."""
    step = _step(s.interval)
    grid = pd.date_range(end - n * step, periods=n, freq=f"{int(step.total_seconds())}s")
    f = s.frame
    if f.empty:
        return pd.DataFrame(index=grid, columns=["close", "open_usd", "close_usd", "volume_usd", "trade_count"],
                            dtype="float64")
    f = f.drop_duplicates("ts_open").set_index("ts_open")
    cols = [c for c in ("close", "open_usd", "close_usd", "volume_usd", "trade_count") if c in f.columns]
    return f[cols].reindex(grid).apply(pd.to_numeric, errors="coerce").astype("float64")


def _history_short(s: bar_store.UsdBarSeries, end: pd.Timestamp, n: int) -> bool:
    return s.first_bar is None or s.first_bar > end - n * _step(s.interval)


def _gap_state(w: pd.DataFrame, col: str) -> str:
    """A missing US-dollar value with the native bar present is a conversion gap; otherwise a bar gap."""
    miss = w[col].isna()
    if "close" in w.columns and (miss & w["close"].notna()).any():
        return "conversion-unavailable"
    return "unavailable-input"


def series_average(s: bar_store.UsdBarSeries, end: pd.Timestamp, length: int) -> Average:
    step = _step(s.interval)
    start = end - length * step
    if s.market is None or s.state not in CARRIES_VALUE:
        return Average(state=s.state if s.state not in CARRIES_VALUE else "unavailable-input", reason=s.reason,
                       length=length, window_start=start, window_end=end)
    w = _window(s, end, length)
    if _history_short(s, end, length):
        stored = int(s.frame["ts_open"].lt(end).sum()) if not s.frame.empty else 0
        return Average(state="not-enough-history", reason=f"{stored} of {length} bars stored", length=length,
                       bars=int(w["close_usd"].notna().sum()), window_start=start, window_end=end)
    r = average_distance(w["close_usd"].tolist(), length)
    if r.state == "unavailable-input" and r.reason == GAP:
        st = _gap_state(w, "close_usd")
        return Average(state=st, reason=GAP, length=length, bars=r.bars, window_start=start, window_end=end)
    return Average(**{**r.__dict__, "window_start": start, "window_end": end})


@dataclass
class _CoinWindow:
    """One coin at `tf` over the cross-coin window: why it is left out, or its window rows."""
    cid: str
    series: bar_store.UsdBarSeries
    state: str                                      # "ok" when usable, else the left-out state
    rows: pd.DataFrame | None


def _coin_window(cid: str, s: bar_store.UsdBarSeries, end: pd.Timestamp, n: int, cols: tuple[str, ...]
                 ) -> _CoinWindow:
    if s.market is None or s.state not in CARRIES_VALUE:
        return _CoinWindow(cid, s, s.state if s.state not in CARRIES_VALUE else "unavailable-input", None)
    if _history_short(s, end, n):
        return _CoinWindow(cid, s, "not-enough-history", None)
    w = _window(s, end, n)
    for c in cols:
        if w[c].isna().any():
            return _CoinWindow(cid, s, _gap_state(w, c), None)
    return _CoinWindow(cid, s, "ok", w)


# --- response -------------------------------------------------------------------------------------------------------

def _iso(t) -> str | None:
    return None if t is None else pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _common_end(read: dict[str, bar_store.UsdBarSeries], tf: str, cap: pd.Timestamp) -> pd.Timestamp:
    """The close of the newest bar most coins hold (later on a tie), never after `cap`."""
    step = _step(tf)
    ends = [min(cap, s.frame["ts_open"].iloc[-1] + step) for s in read.values()
            if s.market is not None and s.state in CARRIES_VALUE and not s.frame.empty]
    if not ends:
        return cap
    counts = Counter(ends)
    return max(counts, key=lambda t: (counts[t], t))


def _source_state(used: list[bar_store.UsdBarSeries]) -> tuple[str, str | None]:
    states = [s.state for s in used]
    if "source-unavailable" in states:
        return "source-unavailable", min(s.unavailable_since for s in used if s.unavailable_since) \
            if any(s.unavailable_since for s in used) else None
    return ("stale", None) if "stale" in states else ("ok", None)


def _prov(used: list[bar_store.UsdBarSeries], end: pd.Timestamp, rows, unit: str) -> Provenance:
    sids = Counter(s.source_id for s in used if s.source_id)
    sid = max(sids, key=lambda k: (sids[k], k))
    labels = ", ".join(rows[k].label if k in rows else k for k in sorted(sids))
    fx = sorted({s.prov.fx_source_id for s in used if s.prov and s.prov.fx_source_id})
    one = used[0] if len(used) == 1 else None
    return Provenance(source_id=sid, source_label=labels, venue=labels if one else None, observed_at=_iso(end),
                      fetched_at=None, unit=unit, quote=one.market.quote if one and one.market else None,
                      fx_source_id=", ".join(fx) or None,
                      fx_observed_at=one.prov.fx_observed_at if one and one.prov else None)


def _sourced(value: float | None, state: str, reason: str, used: list[bar_store.UsdBarSeries], end, rows,
             unit: str) -> Sourced[float]:
    if value is None or state not in ("ok",) or not used:
        st = state if state not in CARRIES_VALUE else "unavailable-input"
        return Sourced(value=None, state=st, reason=reason)
    src_state, since = _source_state(used)
    if src_state == "source-unavailable" and since is None:
        src_state = "stale"
    return Sourced(value=value, state=src_state, reason=reason, prov=_prov(used, end, rows, unit),
                   unavailable_since=since if src_state == "source-unavailable" else None)


def _counts(wins: list[_CoinWindow]) -> CoinCounts:
    left = Counter(w.state for w in wins if w.state != "ok")
    used = sum(1 for w in wins if w.state == "ok")
    return CoinCounts(used=used, left_out=len(wins) - used, left_out_states=dict(sorted(left.items())),
                      total=len(wins))


def _win(tf: str, n: int, end: pd.Timestamp) -> ConditionsWindow:
    return ConditionsWindow(interval=tf, bars=n, start=_iso(end - n * _step(tf)), end=_iso(end))


def _btc_average(btc: bar_store.UsdBarSeries, interval: str, now, rows) -> BtcAverage:
    cap = anchors.newest_close(interval, now)
    end = cap if btc.frame.empty else min(cap, btc.frame["ts_open"].iloc[-1] + _step(interval))
    a = series_average(btc, end, LENGTH)
    used = [btc] if a.state == "ok" else []
    if a.state == "ok":
        reason = ""
    elif btc.market is None:
        reason = f"BTC series ({BTC_SERIES}): {a.state}"
    else:
        reason = a.reason
    return BtcAverage(
        interval=interval, length=LENGTH, bars_used=a.bars,
        close=_sourced(a.close, a.state, reason, used, end, rows, "USD"),
        average=_sourced(a.average, a.state, reason, used, end, rows, "USD"),
        distance_pct=_sourced(a.distance_pct, a.state, reason, used, end, rows, "percent"),
        bar_time=_iso(end) if a.state == "ok" else None, window=_win(interval, LENGTH, end))


def _cross_state(wins: list[_CoinWindow], minimum: int = 2) -> tuple[str, str]:
    used = sum(1 for w in wins if w.state == "ok")
    if used >= minimum:
        return "ok", ""
    left = {w.state for w in wins if w.state != "ok"}
    if left == {"not-enough-history"}:
        return "not-enough-history", f"fewer than {MIN_BARS} bars stored for every coin"
    return "unavailable-input", f"{used} coin(s) with every bar of the window"


def _read(ids: list[str], tf: str, now) -> dict[str, bar_store.UsdBarSeries]:
    cap = anchors.newest_close(tf, now)
    n = max(LENGTH, WINDOW, LOOKBACK + 1) + READ_SLACK
    return bar_store.read_usd_bars_many(ids, tf, cap - n * _step(tf), cap, now=now)


def build_conditions(tf: str | None, now: datetime, *,
                     universe: universe_data.PairUniverse | None = None,
                     stand_in: bool = True) -> ConditionsResponse:
    """`stand_in=False` for a caller that embeds the answer and cannot ask again (the Timeline)."""
    tf = anchors.DEFAULT_TF if tf is None else tf
    if tf not in TFS:
        raise ConditionsInputError(f"Interval {tf!r} is not one of {', '.join(TFS)}.")
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    key = ("conditions", tf, anchors.newest_close(tf, now), anchors.newest_close("1d", now), pu.as_of,
           tuple(c.coin_id for c in pu.coins), str(cache.cache_root()), identity.registry_stamp(), str(sources.path()))
    return cached(key, tuple(dict.fromkeys((tf, *BTC_INTERVALS))), lambda: _compute(tf, pu, now), now=now,
                  stand_in=stand_in)


def _compute(tf: str, pu: universe_data.PairUniverse, now: datetime) -> ConditionsResponse:
    rows = sources.load()
    ids = list(dict.fromkeys(c.coin_id for c in pu.coins if c.coin_id))
    read = _read(list(dict.fromkeys([*ids, BTC_SERIES])), tf, now)
    btc_tf = read[BTC_SERIES]
    coins = {cid: read[cid] for cid in ids}
    end = _common_end(coins, tf, anchors.newest_close(tf, now))

    btc_avgs = []
    for interval in BTC_INTERVALS:
        s = btc_tf if interval == tf else _read([BTC_SERIES], interval, now)[BTC_SERIES]
        btc_avgs.append(_btc_average(s, interval, now, rows))

    # share above own average (LENGTH bars at tf)
    avgs = {cid: series_average(s, end, LENGTH) for cid, s in coins.items()}
    share = share_above(list(avgs.values()))
    avg_wins = [_CoinWindow(cid, coins[cid], a.state if a.state != "ok" else "ok", None) for cid, a in avgs.items()]
    used_avg = [coins[cid] for cid, a in avgs.items() if a.state == "ok"]
    share_state = "ok" if share.computable else ("not-enough-history" if {
        w.state for w in avg_wins} == {"not-enough-history"} else "unavailable-input")
    share_block = ShareAboveAverage(
        share=_sourced(share.share_pct, share_state, "" if share.computable else "no coin with a computable average",
                       used_avg, end, rows, "percent"),
        above=share.above, computable=share.computable, left_out=share.left_out, length=LENGTH,
        coins=_counts(avg_wins), window=_win(tf, LENGTH, end))

    # dispersion, co-movement, volatility (WINDOW bars at tf)
    wins = [_coin_window(cid, s, end, WINDOW, ("open_usd", "close_usd")) for cid, s in coins.items()]
    ok = [w for w in wins if w.state == "ok"]
    st, reason = _cross_state(wins)
    ret_pct = {w.cid: window_return_pct(w.rows["open_usd"].iloc[0], w.rows["close_usd"].iloc[-1]) for w in ok}
    disp = dispersion(list(ret_pct.values()))
    rets = {w.cid: bar_returns_pct(w.rows["close_usd"].tolist()) for w in ok}
    flat = [cid for cid, r in rets.items() if np.std(r) == 0]
    co_wins = [_CoinWindow(w.cid, w.series, "unavailable-input", None) if w.cid in flat else w for w in wins]
    co_st, co_reason = _cross_state(co_wins)
    co = mean_pair_correlation([r for cid, r in rets.items() if cid not in flat])
    used = [w.series for w in ok]
    used_co = [w.series for w in co_wins if w.state == "ok"]
    disp_block = CrossCoinNumber(value=_sourced(disp.value, st if disp.state == "ok" else disp.state,
                                                reason or disp.reason, used, end, rows, "percentage points"),
                                 coins=_counts(wins), window=_win(tf, WINDOW, end))
    co_block = CrossCoinNumber(value=_sourced(co.value, co_st, co_reason or co.reason,
                                              used_co, end, rows, "mean correlation"),
                               coins=_counts(co_wins), window=_win(tf, WINDOW, end), pair_count=co.pairs)
    vols = {w.cid: volatility(rets[w.cid]) for w in ok}
    btc_win = _coin_window(BTC_SERIES, btc_tf, end, WINDOW, ("open_usd", "close_usd"))
    btc_vol = volatility(bar_returns_pct(btc_win.rows["close_usd"].tolist())) if btc_win.state == "ok" else Measure(
        None, btc_win.state, f"BTC series ({BTC_SERIES}): {btc_win.state}")
    vol_med = median_of(list(vols.values()))
    vol_block = WithMedianNumber(
        btc=_sourced(btc_vol.value, btc_vol.state, btc_vol.reason, [btc_tf], end, rows, "percent per bar"),
        universe_median=_sourced(vol_med.value, st if vol_med.state == "ok" else vol_med.state, reason or vol_med.reason,
                                 used, end, rows, "percent per bar"),
        coins=_counts(wins), window=_win(tf, WINDOW, end))

    # relative volume and trade count (LOOKBACK bars before the newest, at tf)
    n_rel = LOOKBACK + 1
    rv_wins = [_coin_window(cid, s, end, n_rel, ("volume_usd",)) for cid, s in coins.items()]
    rv = {w.cid: relative_to_lookback(w.rows["volume_usd"].tolist(), LOOKBACK) for w in rv_wins if w.state == "ok"}
    rv_med = median_of(list(rv.values()))
    rv_st, rv_reason = _cross_state(rv_wins, 1)
    btc_rv_w = _coin_window(BTC_SERIES, btc_tf, end, n_rel, ("volume_usd",))
    btc_rv = relative_to_lookback(btc_rv_w.rows["volume_usd"].tolist(), LOOKBACK) if btc_rv_w.state == "ok" else \
        Measure(None, btc_rv_w.state, f"BTC series ({BTC_SERIES}): {btc_rv_w.state}")
    rv_block = WithMedianNumber(
        btc=_sourced(btc_rv.value, btc_rv.state, btc_rv.reason, [btc_tf], end, rows, "ratio"),
        universe_median=_sourced(rv_med.value, rv_st if rv_med.state == "ok" else rv_med.state,
                                 rv_reason or rv_med.reason, [w.series for w in rv_wins if w.state == "ok"], end,
                                 rows, "ratio"),
        coins=_counts(rv_wins), window=_win(tf, n_rel, end))

    tc_wins, tc, without = [], {}, 0
    for cid, s in coins.items():
        w = _coin_window(cid, s, end, n_rel, ("close",))
        if w.state == "ok":
            m = relative_trade_count(w.rows["trade_count"].tolist(), LOOKBACK)
            if m.state == "missing":
                without += 1
                w = _CoinWindow(cid, s, "missing", None)
            elif m.state != "ok":
                w = _CoinWindow(cid, s, m.state, None)
            else:
                tc[cid] = m
        tc_wins.append(w)
    tc_med = median_of(list(tc.values()))
    tc_st, tc_reason = _cross_state(tc_wins, 1)
    btc_tc_w = _coin_window(BTC_SERIES, btc_tf, end, n_rel, ("close",))
    btc_tc = relative_trade_count(btc_tc_w.rows["trade_count"].tolist(), LOOKBACK) if btc_tc_w.state == "ok" else \
        Measure(None, btc_tc_w.state, f"BTC series ({BTC_SERIES}): {btc_tc_w.state}")
    tc_block = WithMedianNumber(
        btc=_sourced(btc_tc.value, btc_tc.state, btc_tc.reason, [btc_tf], end, rows, "ratio"),
        universe_median=_sourced(tc_med.value, tc_st if tc_med.state == "ok" else tc_med.state,
                                 tc_reason or tc_med.reason, [coins[c] for c in tc], end, rows, "ratio"),
        coins=_counts(tc_wins), window=_win(tf, n_rel, end), without_trade_count=without)

    covered = Counter(s.source_id for s in coins.values() if s.market is not None and s.source_id)
    return ConditionsResponse(
        tf=tf, btc_vs_average=btc_avgs, share_above_average=share_block, return_dispersion=disp_block,
        co_movement=co_block, relative_volume=rv_block, relative_trade_count=tc_block, volatility=vol_block,
        parameters=ConditionsParameters(length=LENGTH, window=WINDOW, lookback=LOOKBACK, min_bars=MIN_BARS,
                                        btc_intervals=list(BTC_INTERVALS)),
        universe_as_of=pu.as_of, generated_at=_iso(pd.Timestamp(now)),
        sources=sources.status_rows(total=len(pu.coins), covered=dict(covered), now=now, rows=rows),
        cross_section=_cross_section(ids, ret_pct, rv, vols, _win(tf, WINDOW, end)))


def _cross_section(ids: list[str], ret_pct: dict[str, float], rv: dict[str, Measure], vols: dict[str, Measure],
                   window: ConditionsWindow) -> ConditionsCrossSection:
    """PT-UI-2b1 D-P2b-4: the exact per-coin inputs of the served dispersion and medians, `None` where not `ok`."""
    def col(d: dict[str, Measure]) -> list[float | None]:
        return [d[c].value if c in d and d[c].state == "ok" else None for c in ids]
    cols = {"return_pct": [ret_pct.get(c) for c in ids], "relative_volume": col(rv), "volatility": col(vols)}
    cols = {k: [None if v is None else float(v) for v in vs] for k, vs in cols.items()}
    return ConditionsCrossSection(window=window, coin_ids=ids, **cols,
                                  distribution={k: distribution(vs) for k, vs in cols.items()})
