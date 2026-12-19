"""Per-event footprint (Timetable v2 Slice 6, frozen 5.3, 5.3.1, 4.4; TT-52 to TT-54, TT-74, TT-77).

Measured past changes around one event's alignment instant `t0`, on 1h US-dollar closes, for two subjects:

- `pair`: x = a - b (log closes of the long and short leg; `long_minus_short`), or under `event_leg_minus_other`
  x = b - a for a short-leg event (5.4); events on both legs, market-wide or on neither leg are excluded by code;
- `coin`: x = the event coin's log close (absent for a market-wide event).

Every field is a `Measured` dict: `value` (None when missing, never 0, NaN or infinity), `unit`, `state` ("ok" or
"missing"), `reason` (one closed code when missing), `window {start, end}`, `bars_used`, `bars_expected`. No field
reaches past +14 d (Q10); longer windows live in the event-view presets (`timeline_study`).

The core (`alignment`, `pair_fields`, `coin_fields`) is pure: numpy arrays on a regular 1h grid in, dicts out. The
loader (`compute`) reads the bars once per request through `timeline_context`'s cached whole-history read and
caches finished footprints by (event, legs, `align_by`, `orient`, frame, bar fingerprints) (5.3 cost and caching).
`unlock_days_of_adv` calls Phase 06's `unlock_measures.compute()` unchanged with a point-in-time price input
(5.3.1): `load_price(coin, now = t0, price_date = D)`, D the last UTC day completed at or before t0, so every input
closed before t0. `now` only drives freshness states in `bar_store.read_usd_bars` (checked: `_source_state`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from datetime import date, datetime, timedelta, timezone
from typing import Mapping, Sequence

import numpy as np
import orjson
import pandas as pd

from api.analytics.pair_trading import conditions
from api.analytics.pair_trading import unlock_measures as um

H_MS = 3_600_000
DAY_MS = 86_400_000
INT64_MIN = np.iinfo(np.int64).min
FLAT = 1e-12
COVERAGE = 0.8

ALIGN_BY = ("effective_at", "known_at", "announced_at")
ORIENTS = ("long_minus_short", "event_leg_minus_other")
LEG_RELATIONS = ("long", "short", "both", "market", "none")

# Closed codes (frozen 7.4)
HORIZON = "horizon_not_reached"
COVERAGE_CODE = "window_coverage_below_80pct"
NOT_RETAINED = "bars_not_retained"
NOT_PRECISE = "date_not_precise_enough"
NO_INSTANT = "instant_not_stated"
NO_LEGS = "legs_not_chosen"
ZERO_VARIANCE = "zero_variance"
UNPRICED = "context_leg_unpriced"
NOT_COLLECTED = "context_not_collected"
BOTH_LEGS = "event_on_both_legs"
MARKET_WIDE = "event_market_wide"
NOT_A_LEG = "event_not_on_a_leg"
ORIENT_CODES = {"both": BOTH_LEGS, "market": MARKET_WIDE, "none": NOT_A_LEG}
KNOWN_AFTER = "known_after_alignment"
DAY_IN_HOURLY = "day_precision_in_hourly_view"
COHORT_TOO_LARGE = "cohort_too_large"
FEWER_PATHS = "fewer_than_min_paths"
EXPORT_TOO_LARGE = "export_too_large"
# Frozen 7.4 wording for the Slice 6 codes (the context codes keep `timeline_context.PHRASES`).
PHRASES: dict[str, str] = {
    HORIZON: "this window has not closed yet",
    NOT_PRECISE: "date known only to the month or quarter",
    NO_INSTANT: "the source states no {instant} for this event",
    KNOWN_AFTER: "first seen after the alignment time",
    DAY_IN_HOURLY: "date known only to the day; left out of hourly views",
    BOTH_LEGS: "concerns both legs; no single leg to measure from",
    MARKET_WIDE: "market-wide; no single leg to measure from",
    NOT_A_LEG: "not about either chosen leg",
    COHORT_TOO_LARGE: "more than 1,000 events; narrow the filters",
    FEWER_PATHS: "fewer than 5 paths here",
    EXPORT_TOO_LARGE: "the export would exceed 50 MB; narrow the range or use daily bars",
}

# (field, unit, window hours relative to t0: (from, to)); changes are x(to) - x(from) (Q10: no field past +14 d)
CHANGES: tuple[tuple[str, int, int], ...] = (
    ("change_pre_7d", -168, 0), ("change_pre_24h", -24, 0), ("change_post_24h", 0, 24),
    ("change_post_72h", 0, 72), ("change_post_7d", 0, 168), ("change_post_14d", 0, 336))
VOL_POST_H, VOL_PRE_H = 24, 480
CORR_POST_H, CORR_PRE_H = 168, 720
VOLUME_POST_H, VOLUME_DAYS = 24, 20
ADV_WINDOW_DAYS = um.WINDOW_DAYS
MAX_HORIZON_H = max(to for _, _, to in CHANGES)
PAIR_FIELDS: tuple[str, ...] = (*(c[0] for c in CHANGES), "vol_ratio_24h_vs_20d", "corr_change_7d_vs_30d",
                                "volume_relative_24h_long", "volume_relative_24h_short")
COIN_FIELDS: tuple[str, ...] = (*(c[0] for c in CHANGES), "vol_ratio_24h_vs_20d", "volume_relative_24h",
                                "unlock_days_of_adv")
UNITS = {**{c[0]: "log_return" for c in CHANGES}, "vol_ratio_24h_vs_20d": "ratio",
         "corr_change_7d_vs_30d": "correlation_diff", "volume_relative_24h_long": "ratio",
         "volume_relative_24h_short": "ratio", "volume_relative_24h": "ratio", "unlock_days_of_adv": "days"}


@lru_cache(maxsize=65536)
def iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def measured(field: str, value: float | None, lo_ms: int | None, hi_ms: int | None, used: int, expected: int,
             reason: str | None = None, **extra) -> dict:
    ok = value is not None and reason is None and math.isfinite(value)
    window = None if lo_ms is None or hi_ms is None else {"start": iso(lo_ms), "end": iso(hi_ms)}
    out = {"value": float(value) if ok and value is not None else None, "unit": UNITS[field],
           "state": "ok" if ok else "missing", "reason": None if ok else (reason or NOT_COLLECTED),
           "window": window, "bars_used": int(used), "bars_expected": int(expected)}
    out.update(extra)
    return out


EXPECTED = {**{c[0]: c[2] - c[1] + 1 for c in CHANGES}, "vol_ratio_24h_vs_20d": VOL_PRE_H + VOL_POST_H,
            "corr_change_7d_vs_30d": CORR_PRE_H + CORR_POST_H,
            "volume_relative_24h_long": VOLUME_DAYS * 24 + VOLUME_POST_H,
            "volume_relative_24h_short": VOLUME_DAYS * 24 + VOLUME_POST_H,
            "volume_relative_24h": VOLUME_DAYS * 24 + VOLUME_POST_H, "unlock_days_of_adv": um.WINDOW_DAYS + 1}


def blank(fields, code: str) -> dict:
    """Every field missing with one code and no window (no t0: month precision, no stated instant)."""
    return {f: measured(f, None, None, None, 0, EXPECTED[f], code) for f in fields}


# --- alignment (4.4) -------------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class Alignment:
    t0_ms: int | None
    alignment: str | None              # hour | day-open | day-end; None with a code
    code: str | None                   # date_not_precise_enough | instant_not_stated
    instant_ms: int | None
    known_after_alignment: bool
    inside_bar: bool


def alignment(*, align_by: str, start_ms: int, known_ms: int, ann_ms: int, prec: str, unlock: bool) -> Alignment:
    """t0 = the close of the last 1h bar closed at or before the chosen instant. An exact time aligns to the hour;
    a date at 00:00 UTC of its day (`day-open`); a day-precision `known_at` (a curated unlock's archive day) is
    already its day's end (`day-end`). Month and quarter get no t0; an absent instant is `instant_not_stated`."""
    if align_by == "effective_at":
        if prec in ("month", "quarter"):
            return Alignment(None, None, NOT_PRECISE, None, False, False)
        inst, how = int(start_ms), "hour" if prec == "instant" else "day-open"
    elif align_by == "known_at":
        inst, how = int(known_ms), "day-end" if unlock else "hour"
    elif align_by == "announced_at":
        if ann_ms == INT64_MIN:
            return Alignment(None, None, NO_INSTANT, None, False, False)
        inst, how = int(ann_ms), "day-open" if unlock else "hour"
    else:
        raise ValueError(f"align_by is one of {', '.join(ALIGN_BY)}")
    t0 = inst - inst % H_MS
    return Alignment(t0, how, None, inst, bool(known_ms > inst), bool(inst % H_MS != 0))


# --- bars on a 1h grid -----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Hourly:
    """One series on the shared 1h grid: `close[i]` and `volume[i]` belong to the bar closing at
    `first_close_ms + i * H_MS` (US dollars; NaN where absent). `priced` False: the series carries no US-dollar
    value at all (no market, unapproved source, no conversion)."""
    close: np.ndarray
    volume: np.ndarray
    priced: bool = True
    log_close: np.ndarray | None = None     # `_log(close)`, computed once per load instead of once per event
    day_memo: dict | None = None            # daily volume sums of one load (`_day_volume`)

    def logs(self) -> np.ndarray:
        return self.log_close if self.log_close is not None else _log(self.close)


@dataclass(frozen=True)
class Frame:
    """The grid and its limits: `newest_close_ms` the newest closed bar (live) or the last closed at or before
    `asof`; `retained_from_ms` the oldest 1h close kept (730 days)."""
    first_close_ms: int
    n: int
    newest_close_ms: int
    retained_from_ms: int

    def idx(self, t_ms: int) -> int:
        return (t_ms - self.first_close_ms) // H_MS


def _range_codes(frame: Frame, lo_ms: int, hi_ms: int) -> str | None:
    if hi_ms > frame.newest_close_ms:
        return HORIZON
    if lo_ms < frame.retained_from_ms:
        return NOT_RETAINED
    return None


def _slice(frame: Frame, arr: np.ndarray, lo_ms: int, hi_ms: int) -> np.ndarray:
    """Values of the closes in [lo, hi] (NaN outside the grid)."""
    i0, i1 = frame.idx(lo_ms), frame.idx(hi_ms)
    out = np.full(i1 - i0 + 1, np.nan)
    a, b = max(i0, 0), min(i1, frame.n - 1)
    if a <= b:
        out[a - i0:b - i0 + 1] = arr[a:b + 1]
    return out


def _change(field: str, frame: Frame, x: np.ndarray, t0: int, h0: int, h1: int, pre: str | None) -> dict:
    lo, hi = t0 + h0 * H_MS, t0 + h1 * H_MS
    exp = h1 - h0 + 1
    if pre:
        return measured(field, None, lo, hi, 0, exp, pre)
    code = _range_codes(frame, lo, hi)
    if code:
        return measured(field, None, lo, hi, 0, exp, code)
    w = _slice(frame, x, lo, hi)
    used = int(np.isfinite(w).sum())
    if used < COVERAGE * exp:
        return measured(field, None, lo, hi, used, exp, COVERAGE_CODE)
    if not (np.isfinite(w[0]) and np.isfinite(w[-1])):
        return measured(field, None, lo, hi, used, exp, NOT_COLLECTED)
    return measured(field, float(w[-1] - w[0]), lo, hi, used, exp)


def _returns(frame: Frame, x: np.ndarray, lo_ms: int, hi_ms: int, *, log: bool) -> np.ndarray:
    """Returns of the bars closing in (lo, hi]: x[i] - x[i-1] (log values) or c[i] / c[i-1] - 1 (prices)."""
    w = _slice(frame, x, lo_ms, hi_ms)
    return (w[1:] - w[:-1]) if log else (w[1:] / w[:-1] - 1.0)


def _flat(v: np.ndarray) -> bool:
    return bool(np.std(v) <= FLAT * max(1.0, float(np.max(np.abs(v))))) if len(v) else True


def _vol_ratio(frame: Frame, x: np.ndarray, t0: int, pre: str | None) -> dict:
    f = "vol_ratio_24h_vs_20d"
    lo, hi = t0 - VOL_PRE_H * H_MS, t0 + VOL_POST_H * H_MS
    exp = VOL_PRE_H + VOL_POST_H
    if pre:
        return measured(f, None, lo, hi, 0, exp, pre)
    code = _range_codes(frame, lo, hi)
    if code:
        return measured(f, None, lo, hi, 0, exp, code)
    r_pre = _returns(frame, x, lo, t0, log=True)
    r_post = _returns(frame, x, t0, hi, log=True)
    a, b = r_pre[np.isfinite(r_pre)], r_post[np.isfinite(r_post)]
    used = len(a) + len(b)
    if len(a) < COVERAGE * VOL_PRE_H or len(b) < COVERAGE * VOL_POST_H:
        return measured(f, None, lo, hi, used, exp, COVERAGE_CODE)
    if _flat(a):
        return measured(f, None, lo, hi, used, exp, ZERO_VARIANCE)
    return measured(f, float(np.std(b, ddof=1) / np.std(a, ddof=1)), lo, hi, used, exp)


def _corr_change(frame: Frame, ca: np.ndarray, cb: np.ndarray, t0: int, pre: str | None) -> dict:
    f = "corr_change_7d_vs_30d"
    lo, hi = t0 - CORR_PRE_H * H_MS, t0 + CORR_POST_H * H_MS
    exp = CORR_PRE_H + CORR_POST_H
    if pre:
        return measured(f, None, lo, hi, 0, exp, pre)
    code = _range_codes(frame, lo, hi)
    if code:
        return measured(f, None, lo, hi, 0, exp, code)
    rhos, used = [], 0
    for a0, a1, need in ((lo, t0, CORR_PRE_H), (t0, hi, CORR_POST_H)):
        ra, rb = _returns(frame, ca, a0, a1, log=False), _returns(frame, cb, a0, a1, log=False)
        ok = np.isfinite(ra) & np.isfinite(rb)
        used += int(ok.sum())
        if ok.sum() < COVERAGE * need:
            return measured(f, None, lo, hi, used, exp, COVERAGE_CODE)
        if _flat(ra[ok]) or _flat(rb[ok]):
            return measured(f, None, lo, hi, used, exp, ZERO_VARIANCE)
        # Pearson of the two rows: the value `conditions.mean_pair_correlation` returns for two coins, without the
        # list round trip.
        rhos.append(float(np.corrcoef(np.vstack([ra[ok], rb[ok]]))[0, 1]))
    return measured(f, float(rhos[1] - rhos[0]), lo, hi, used, exp)


def _volume_relative(field: str, frame: Frame, s: Hourly, t0: int, pre: str | None) -> dict:
    """USD volume over (t0, t0 + 24 h] over the mean daily USD volume of the 20 days before t0's day, through
    Phase 08 `relative_to_lookback`. A day or the post window with a missing bar has no measured sum."""
    day0 = t0 - t0 % DAY_MS
    lo, hi = day0 - VOLUME_DAYS * DAY_MS, t0 + VOLUME_POST_H * H_MS
    exp = VOLUME_DAYS * 24 + VOLUME_POST_H
    if pre:
        return measured(field, None, lo, hi, 0, exp, pre)
    code = _range_codes(frame, lo + H_MS, hi)
    if code:
        return measured(field, None, lo, hi, 0, exp, code)
    if not s.priced:
        return measured(field, None, lo, hi, 0, exp, UNPRICED)
    days = [_day_volume(frame, s, day0 - (VOLUME_DAYS - k) * DAY_MS) for k in range(VOLUME_DAYS)]
    post = _slice(frame, s.volume, t0 + H_MS, hi)
    used = sum(n for n, _ in days) + int(np.isfinite(post).sum())
    if used < COVERAGE * exp:
        return measured(field, None, lo, hi, used, exp, COVERAGE_CODE)
    vals = [*(total for _, total in days), math.fsum(post) if np.isfinite(post).all() else None]
    m = conditions.relative_to_lookback(vals, VOLUME_DAYS)
    if m.state != "ok":
        return measured(field, None, lo, hi, used, exp, NOT_COLLECTED)
    return measured(field, float(m.value), lo, hi, used, exp)


def _day_volume(frame: Frame, s: Hourly, start_ms: int) -> tuple[int, float | None]:
    """(closes present, exact sum or None when one is missing) of the day's 24 closes in (start, start + 1 d],
    kept on the series per grid and day: events in one load share their lookback days."""
    key = (frame.first_close_ms, frame.n, start_ms)
    memo = s.day_memo
    if memo is not None and key in memo:
        return memo[key]
    d = _slice(frame, s.volume, start_ms + H_MS, start_ms + DAY_MS)
    ok = np.isfinite(d)
    out = (int(ok.sum()), math.fsum(d) if ok.all() else None)
    if memo is not None:
        memo[key] = out
    return out


def _log(c: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.log(np.where(c > 0, c, np.nan))
    return out


def pair_fields(frame: Frame, a: Hourly, b: Hourly, al: Alignment, *, orient: str, relation: str) -> dict:
    """The pair subject's fields for one event (5.3). `relation`: the event's place against the legs (long, short,
    both, market, none); under `event_leg_minus_other` only long- and short-leg events are measured."""
    if al.t0_ms is None:
        return blank(PAIR_FIELDS, al.code or NO_INSTANT)
    pre = al.code
    sign = 1.0
    if pre is None and orient == "event_leg_minus_other":
        if relation in ORIENT_CODES:
            pre = ORIENT_CODES[relation]
        elif relation == "short":
            sign = -1.0
    if pre is None and not (a.priced and b.priced):
        pre = UNPRICED
    t0 = al.t0_ms if al.t0_ms is not None else 0
    x = a.logs() - b.logs()
    if sign != 1.0:
        x = sign * x
    out = {name: _change(name, frame, x, t0, h0, h1, pre) for name, h0, h1 in CHANGES}
    out["vol_ratio_24h_vs_20d"] = _vol_ratio(frame, x, t0, pre)
    out["corr_change_7d_vs_30d"] = _corr_change(frame, a.close, b.close, t0, pre)
    out["volume_relative_24h_long"] = _volume_relative("volume_relative_24h_long", frame, a, t0, al.code)
    out["volume_relative_24h_short"] = _volume_relative("volume_relative_24h_short", frame, b, t0, al.code)
    return out


def no_pair(al: Alignment, code: str = NO_LEGS) -> dict:
    """Every pair field missing with one code (no legs chosen), windows from t0 when it exists."""
    if al.t0_ms is None:
        return blank(PAIR_FIELDS, code)
    t0 = al.t0_ms
    out = {name: measured(name, None, t0 + h0 * H_MS, t0 + h1 * H_MS, 0, h1 - h0 + 1, code)
           for name, h0, h1 in CHANGES}
    out["vol_ratio_24h_vs_20d"] = measured("vol_ratio_24h_vs_20d", None, t0 - VOL_PRE_H * H_MS,
                                           t0 + VOL_POST_H * H_MS, 0, VOL_PRE_H + VOL_POST_H, code)
    out["corr_change_7d_vs_30d"] = measured("corr_change_7d_vs_30d", None, t0 - CORR_PRE_H * H_MS,
                                            t0 + CORR_POST_H * H_MS, 0, CORR_PRE_H + CORR_POST_H, code)
    day0 = t0 - t0 % DAY_MS
    for f in ("volume_relative_24h_long", "volume_relative_24h_short"):
        out[f] = measured(f, None, day0 - VOLUME_DAYS * DAY_MS, t0 + VOLUME_POST_H * H_MS, 0,
                          VOLUME_DAYS * 24 + VOLUME_POST_H, code)
    return out


def coin_fields(frame: Frame, c: Hourly, al: Alignment, *, adv: dict | None = None) -> dict:
    """The coin subject's fields (5.3); `adv` the precomputed `unlock_days_of_adv` for an unlock, else absent."""
    if al.t0_ms is None:
        out = blank(COIN_FIELDS[:-1], al.code or NO_INSTANT)
        if adv is not None:
            out["unlock_days_of_adv"] = adv
        return out
    pre = al.code or (None if c.priced else UNPRICED)
    t0 = al.t0_ms if al.t0_ms is not None else 0
    x = c.logs()
    out = {name: _change(name, frame, x, t0, h0, h1, pre) for name, h0, h1 in CHANGES}
    out["vol_ratio_24h_vs_20d"] = _vol_ratio(frame, x, t0, pre)
    out["volume_relative_24h"] = _volume_relative("volume_relative_24h", frame, c, t0, al.code)
    if adv is not None:
        out["unlock_days_of_adv"] = adv
    return out


# --- point-in-time days of volume (5.3.1) ---------------------------------------------------------------------------

def price_date(t0_ms: int, newest_close_ms: int) -> date:
    """The last UTC day completed at or before t0 (for a t0 after the newest closed bar: the last completed day)."""
    t = min(t0_ms, newest_close_ms)
    return (datetime.fromtimestamp((t - t % DAY_MS) / 1000, tz=timezone.utc) - timedelta(days=1)).date()


def days_of_adv(coin_id: str, amount: str | None, t0_ms: int | None, frame: Frame, code: str | None = None,
                *, loader=um.load_price) -> dict:
    """`unlock_days_of_adv` through Phase 06 `compute()` unchanged, with `load_price(coin, now = t0,
    price_date = D)`: tokens x the daily close of D / the mean daily USD volume of the 30 days ending the day
    before D. Every input closed at or before t0."""
    f = "unlock_days_of_adv"
    if code is not None or t0_ms is None:
        return measured(f, None, None, None, 0, ADV_WINDOW_DAYS + 1, code or NO_INSTANT)
    d = price_date(t0_ms, frame.newest_close_ms)
    lo = int(pd.Timestamp(d - timedelta(days=ADV_WINDOW_DAYS), tz="UTC").value // 1_000_000)
    hi = int(pd.Timestamp(d + timedelta(days=1), tz="UTC").value // 1_000_000)
    if amount is None:
        return measured(f, None, lo, hi, 0, ADV_WINDOW_DAYS + 1, NOT_COLLECTED, price_date=d.isoformat())
    p = loader(coin_id, datetime.fromtimestamp(t0_ms / 1000, tz=timezone.utc), price_date=d)
    m, _inputs = um.compute(amount, um.SupplyInput("missing", "not used here"), p)
    v = m["usd_vs_average_daily_volume"]
    used = sum(1 for x in p.volumes_usd if x is not None and x > 0) + (1 if p.close_usd is not None else 0)
    if v.state != "ok" or v.value is None:
        why = UNPRICED if p.state != "ok" else COVERAGE_CODE if used < COVERAGE * (ADV_WINDOW_DAYS + 1) \
            else NOT_COLLECTED
        return measured(f, None, lo, hi, used, ADV_WINDOW_DAYS + 1, why, price_date=d.isoformat())
    return measured(f, float(v.value), lo, hi, used, ADV_WINDOW_DAYS + 1, price_date=d.isoformat())


# --- one event -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class EventRef:
    """What the footprint needs from one stub: times, precision, kind, coin and its place against the legs."""
    id: str
    start_ms: int
    known_ms: int
    ann_ms: int
    prec: str
    unlock: bool
    coin_id: str | None                # None for a market-wide event
    relation: str                      # long | short | both | market | none
    amount: str | None = None          # unlock amount as stated


def footprint(ev: EventRef, frame: Frame, *, align_by: str, orient: str, legs: tuple[Hourly, Hourly] | None,
              coin: Hourly | None, adv_loader=um.load_price, pair_memo: dict | None = None) -> dict:
    """The footprint of one event: echo, flags and the two subjects (`pair` None without legs is a block of
    `legs_not_chosen` fields; `coin` None for a market-wide event)."""
    al = alignment(align_by=align_by, start_ms=ev.start_ms, known_ms=ev.known_ms, ann_ms=ev.ann_ms, prec=ev.prec,
                   unlock=ev.unlock)
    if legs:
        # The pair block depends on the frame and legs (one load), t0, the alignment code and, under
        # `event_leg_minus_other`, the relation: events sharing those share it (`pair_memo`, one load).
        key = (al.t0_ms, al.code, orient, ev.relation if orient == "event_leg_minus_other" else None)
        pair = pair_memo.get(key) if pair_memo is not None else None
        if pair is None:
            pair = pair_fields(frame, legs[0], legs[1], al, orient=orient, relation=ev.relation)
            if pair_memo is not None:
                pair_memo[key] = pair
        pair = dict(pair)
    else:
        pair = no_pair(al)
    coin_out = None
    if ev.coin_id is not None and coin is not None:
        if ev.unlock:
            adv = days_of_adv(ev.coin_id, ev.amount, al.t0_ms, frame, al.code, loader=adv_loader)
            coin_out = coin_fields(frame, coin, al, adv=adv)
        else:                           # the coin block of a non-unlock: coin, t0 and code alone (`pair_memo`)
            key = ("coin", ev.coin_id, al.t0_ms, al.code)
            coin_out = pair_memo.get(key) if pair_memo is not None else None
            if coin_out is None:
                coin_out = coin_fields(frame, coin, al)
                if pair_memo is not None:
                    pair_memo[key] = coin_out
            coin_out = dict(coin_out)
    return {"event_id": ev.id, "align_by": align_by, "orient": orient, "alignment": al.alignment,
            "t0": iso(al.t0_ms) if al.t0_ms is not None else None, "reason": al.code,
            "known_after_event": bool(ev.known_ms > ev.start_ms),
            "known_after_alignment": al.known_after_alignment, "inside_bar": al.inside_bar,
            "pair": pair, "coin": coin_out}


# --- loader: events of the read model on stored bars -------------------------------------------------------------------

def limits(now: datetime, asof_ms: int | None) -> tuple[int, int]:
    """(newest closed 1h bar, oldest retained 1h close): live the newest close at `now`; under `asof` the last
    close at or before it. Retention: bars opening before `now` - 730 days are gone (`bar_store.RETENTION`)."""
    from api.data.pair_trading import bar_store
    now_ms = int(now.timestamp() * 1000)
    newest = now_ms - now_ms % H_MS
    if asof_ms is not None:
        newest = min(newest, asof_ms - asof_ms % H_MS)
    keep = bar_store.RETENTION["1h"]
    if not keep:
        return newest, 0
    # The first bar opening at or after now - keep closes an hour later. On the hour grid so the bound (and the
    # footprint cache key holding it) stays the same for every request within one hour.
    gone = now_ms - int(keep.total_seconds() * 1000)
    return newest, gone + (-gone % H_MS) + H_MS


def event_refs(snap, pos: np.ndarray, legs: tuple[int | None, int | None]) -> list[EventRef]:
    """One `EventRef` per snapshot row (the read model's columns, no I/O)."""
    from api.analytics.pair_trading import timeline_index as ti
    market_prefix = "market-wide:"
    out = []
    unlock = ti.KINDS.index("unlock")
    for k in pos.tolist():
        code = int(snap.coin[k])
        cid = snap.coins[code]
        tags = set(snap.tag_coin[snap.tag_ptr[k]:snap.tag_ptr[k + 1]].tolist())
        on_long, on_short = legs[0] in tags, legs[1] in tags
        rel = ("market" if cid.startswith(market_prefix) else "both" if on_long and on_short
               else "long" if on_long else "short" if on_short else "none")
        part = snap.partitions[snap.seg_part[k]]
        is_unlock = int(snap.kind[k]) == unlock
        out.append(EventRef(id=snap.id[k], start_ms=int(snap.start_ms[k]), known_ms=int(snap.known_ms[k]),
                            ann_ms=int(snap.ann_ms[k]), prec=ti.PRECS[int(snap.prec[k])], unlock=is_unlock,
                            coin_id=None if cid.startswith(market_prefix) else cid, relation=rel,
                            amount=part.amount[int(snap.seg_idx[k])] if is_unlock else None))
    return out


CACHE_SIZE = 8192


def _cache():
    from api.analytics.pair_trading import timeline_context as tc
    global _FOOTPRINTS, _ANSWERS
    if _FOOTPRINTS is None:
        _FOOTPRINTS = tc.TileCache(CACHE_SIZE, 300.0)
        _ANSWERS = tc.TileCache(ANSWER_CACHE_SIZE, 300.0)
    return _FOOTPRINTS


ANSWER_CACHE_SIZE = 256
_FOOTPRINTS = None
_ANSWERS = None                     # whole answers: (snapshot generation, rows' ids, key) -> the finished list


def clear_cache() -> None:
    for c in (_FOOTPRINTS, _ANSWERS, _BARS):
        if c is not None:
            c.clear()
    _GRIDS.clear()


def _hourly(series, lo_open: pd.Timestamp, n: int) -> Hourly:
    from api.analytics.pair_trading import timeline_context as tc
    grid = pd.date_range(lo_open, periods=n, freq="1h")
    s = tc._on_grid(series, grid, {})
    priced = series is not None and series.market is not None and series.state in tc.CARRIES_VALUE
    return Hourly(s.close, s.volume, priced, _log(s.close), {})


def compute(snap, pos: np.ndarray, *, legs: tuple[str, str] | None, align_by: str, orient: str, now: datetime,
            asof_ms: int | None = None, adv_loader=um.load_price, as_json: bool = False) -> list:
    """Footprints of the rows `pos` (stub order kept), for the legs (coin ids, long then short) or None. Bars are
    read once for every coin involved; finished footprints are cached per (event, legs, `align_by`, `orient`,
    frame limits, bar fingerprints), and the whole answer (`as_json`: as JSON bytes) per (snapshot generation, rows, that key): every key is made
    of live file stats, so a collector write is seen on the next request."""
    from api.analytics.pair_trading import timeline_context as tc
    if align_by not in ALIGN_BY or orient not in ORIENTS:
        raise ValueError("align_by or orient not recognised")
    from api.analytics.pair_trading import timeline_index as ti
    pos = np.asarray(pos, dtype=np.int64)
    if not len(pos):
        return []
    newest, retained = limits(now, asof_ms)
    # The cache key from the rows' columns alone (no per-row objects): the coins they read and the bar fingerprints.
    # An unlock's days of volume read its coin's daily bars, so those files are in the key too (a rewrite is seen
    # at once); only the coins with an unlock in the rows.
    market_prefix = "market-wide:"
    coin_ids = sorted({cid for cid in (snap.coins[int(c)] for c in np.unique(snap.coin[pos]))
                       if not cid.startswith(market_prefix)} | set(legs or ()))
    unlocks = pos[snap.kind[pos] == ti.KINDS.index("unlock")]
    adv_coins = sorted({cid for cid in (snap.coins[int(c)] for c in np.unique(snap.coin[unlocks]))
                        if not cid.startswith(market_prefix)})
    fp = tc.fingerprints(coin_ids, ("1h",), also={"1d": adv_coins}) if coin_ids else ()
    key0 = (tuple(legs or ()), align_by, orient, newest, retained, fp)
    cache = _cache()
    answer_key = (snap.gen, tuple(snap.id[k] for k in pos.tolist()), key0)
    answer = _ANSWERS.get(answer_key, lambda: _footprints(snap, pos, legs, align_by, orient, now, newest, retained,
                                                          coin_ids, key0, cache, adv_loader))
    if as_json:                         # each footprint as JSON bytes (the wire's form), kept with the answer
        return list(_ANSWERS.get(("json", answer_key), lambda: tuple(orjson.dumps(f) for f in answer)))
    return list(answer)


GRID_STEP_MS = 30 * DAY_MS
_BARS = None                        # (coin, grid start, grid end, the coin's bar fingerprint) -> Hourly
_GRIDS: dict[int, list[int]] = {}   # grid end -> grid starts already used with it (a few, newest end only)


def _grid_start(need_ms: int, end_ms: int) -> int:
    """A grid start at or before `need_ms` for a grid ending at `end_ms`: the latest one already used with that end
    (its coins' bars are loaded), else `need_ms` on the 30-day step. Any such start covers every window."""
    starts = _GRIDS.get(end_ms)
    if starts is None:
        _GRIDS.clear()                  # the end moves with the newest close: older grids are not reused
        starts = _GRIDS[end_ms] = []
    usable = [s for s in starts if s <= need_ms]
    if usable:
        return max(usable)
    start = need_ms - need_ms % GRID_STEP_MS
    starts.append(start)
    return start


def _coin_bars(coin_ids: list[str], lo: int, hi: int, now: datetime) -> dict[str, Hourly]:
    """Each coin's 1h bars on the grid [lo, hi): reused when the coin's own fingerprint (its bar files, conversion
    series, source status file and the registries) is unchanged, read in one batch otherwise."""
    from api.analytics.pair_trading import timeline_context as tc
    from api.data.pair_trading import bar_store
    global _BARS
    if _BARS is None:
        _BARS = tc.TileCache(256, 300.0)
    n = (hi - lo) // H_MS
    keys = {c: (c, lo, hi, f) for c, f in tc.fingerprints_each(coin_ids, ("1h",)).items()}
    out = {c: h for c, h in ((c, _BARS.peek(k)) for c, k in keys.items()) if h is not None}
    missing = [c for c in coin_ids if c not in out]
    if missing:
        lo_open = pd.Timestamp(lo, unit="ms", tz="UTC")
        bars = bar_store.read_usd_bars_many(missing, "1h", lo_open, pd.Timestamp(hi, unit="ms", tz="UTC"), now=now)
        for c in missing:
            out[c] = _hourly(bars.get(c), lo_open, n)
            _BARS.put(keys[c], out[c])
    return out


def _footprints(snap, pos: np.ndarray, legs, align_by: str, orient: str, now: datetime, newest: int, retained: int,
                coin_ids: list[str], key0: tuple, cache, adv_loader) -> tuple[dict, ...]:
    """Each row's footprint through the per-event cache (one bar read for every miss)."""
    codes = {c: i for i, c in enumerate(snap.coins)}
    leg_codes = (codes.get(legs[0]), codes.get(legs[1])) if legs else (None, None)
    refs = event_refs(snap, pos, leg_codes)
    state: dict = {}

    def load() -> tuple[Frame, dict[str, Hourly]]:
        """The grid covering every event's windows (from the oldest t0's 30-day lookback to the newest close; its
        start on a 30-day step, so requests share it) and each coin's bars on it: a coin already loaded on this grid
        with the same bar files is reused, the others are read in one batch. A wider grid never changes a value:
        every window lies inside the one needed, and beyond the newest close `_range_codes` answers first."""
        if not state:
            t0s = [a.t0_ms for a in (alignment(align_by=align_by, start_ms=r.start_ms, known_ms=r.known_ms,
                                               ann_ms=r.ann_ms, prec=r.prec, unlock=r.unlock) for r in refs)
                   if a.t0_ms is not None]
            need = (min(t0s) if t0s else newest) - (CORR_PRE_H + 1) * H_MS - VOLUME_DAYS * DAY_MS
            lo = _grid_start(need, newest)
            hi = max(newest, lo + H_MS)
            n = (hi - lo) // H_MS
            state["frame"] = Frame(first_close_ms=lo + H_MS, n=n, newest_close_ms=newest, retained_from_ms=retained)
            state["bars"] = _coin_bars(coin_ids, lo, hi, now)
        return state["frame"], state["bars"]

    out = []
    for r in refs:
        def build(r=r):
            frame, loaded = load()
            pair_legs = (loaded[legs[0]], loaded[legs[1]]) if legs else None
            return footprint(r, frame, align_by=align_by, orient=orient, legs=pair_legs,
                             coin=loaded.get(r.coin_id) if r.coin_id else None, adv_loader=adv_loader,
                             pair_memo=state.setdefault("pair_memo", {}))
        out.append(cache.get((r.id, *key0), build))
    return tuple(out)


def sort_value(fp: Mapping, subject: str, field: str) -> float | None:
    block = fp.get(subject)
    m = block.get(field) if block else None
    return None if m is None else m["value"]


__all__ = ["ALIGN_BY", "ORIENTS", "PAIR_FIELDS", "COIN_FIELDS", "CHANGES", "Alignment", "EventRef", "Frame",
           "Hourly", "alignment", "coin_fields", "days_of_adv", "footprint", "no_pair", "pair_fields", "price_date",
           "sort_value"]
