"""Event-aligned view (superposition) (Timetable v2 Slice 6, frozen 5.4; TT-55 to TT-58, TT-75, TT-76).

One chart of the cohort's paths, each rebased to 0 at its event's `t0` (4.4), on a preset grid of hour offsets:

| preset     | window          | step | points |
|------------|-----------------|------|--------|
| `24h_72h`  | [-24 h, +72 h]  | 1 h  | 97     |
| `7d_14d`   | [-7 d, +14 d]   | 1 h  | 505    |
| `14d_30d`  | [-14 d, +30 d]  | 4 h  | 265    |

Subject `pair` (x = a - b, or under `event_leg_minus_other` b - a for short-leg events) or `coin` (the event coin's
log close). The cohort is the ledger's selection minus exclusions, each counted by code. Per offset: `n` paths with a
value, `missing` split by code, and `median`, `q25`, `q75` through `numpy.quantile(method="linear")` (type 7), null
where n < 5 (`fewer_than_min_paths`, Q11). No offset after the newest closed bar has a value (`horizon_not_reached`).
Paths are sent at the grid step up to 50 events, at 4 h up to 200, omitted above. Measured past values only: no
t-statistic, p-value, abnormal return or confidence band (5.4 "Not included").
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

from api.analytics.pair_trading import timeline_footprint as tf

PRESETS: dict[str, tuple[int, int, int]] = {"24h_72h": (-24, 72, 1), "7d_14d": (-168, 336, 1),
                                            "14d_30d": (-336, 720, 4)}
DEFAULT_PRESET = "7d_14d"
HOURLY = ("24h_72h", "7d_14d")
MIN_N = 5
MAX_COHORT = 1000
FULL_PATHS, THIN_PATHS, THIN_STEP_H = 50, 200, 4
QUANTILE_METHOD = "linear"
# Drawn paths only (5.4 payload budget, TT-58): log values to 1e-6 (0.0001 %), far below a pixel; the statistics are
# computed on the unrounded values and sent unrounded.
PATH_DECIMALS = 6
SUBJECTS = ("pair", "coin")


class CohortTooLarge(ValueError):
    pass


def offsets(preset: str) -> np.ndarray:
    lo, hi, step = PRESETS[preset]
    return np.arange(lo, hi + 1, step, dtype=np.int64)


# --- the cohort ----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Member:
    ref: tf.EventRef
    t0_ms: int
    sign: float


def cohort(refs: list[tf.EventRef], *, subject: str, preset: str, align_by: str, orient: str, include_day: bool,
           known_after: bool, legs: bool) -> tuple[list[Member], Counter]:
    """(members in the given order, excluded counts by code). Exclusions (5.4): no t0 (`date_not_precise_enough`,
    `instant_not_stated`); `known_after_alignment` unless `known_after`; day-aligned events in the 1 h presets unless
    `include_day` (`day_precision_in_hourly_view`); under `event_leg_minus_other` both-legs, market-wide and non-leg
    events; the coin subject has no market-wide event; the pair subject needs both legs."""
    out, excluded = [], Counter()
    for r in refs:
        al = tf.alignment(align_by=align_by, start_ms=r.start_ms, known_ms=r.known_ms, ann_ms=r.ann_ms,
                          prec=r.prec, unlock=r.unlock)
        code, sign = al.code, 1.0
        if code is None and subject == "pair" and not legs:
            code = tf.NO_LEGS
        if code is None and al.known_after_alignment and not known_after:
            code = tf.KNOWN_AFTER
        if code is None and preset in HOURLY and al.alignment in ("day-open", "day-end") and not include_day:
            code = tf.DAY_IN_HOURLY
        if code is None and subject == "pair" and orient == "event_leg_minus_other":
            if r.relation in tf.ORIENT_CODES:
                code = tf.ORIENT_CODES[r.relation]
            elif r.relation == "short":
                sign = -1.0
        if code is None and subject == "coin" and r.coin_id is None:
            code = tf.MARKET_WIDE
        if code is not None:
            excluded[code] += 1
            continue
        out.append(Member(r, int(al.t0_ms), sign))
    return out, excluded


def overlapping_windows(members: list[Member], preset: str, subject: str) -> int:
    """Events whose preset window overlaps another member's window on the same subject (the pair, or the coin)."""
    lo, hi, _ = PRESETS[preset]
    groups: dict[str, list[int]] = {}
    for m in members:
        groups.setdefault("pair" if subject == "pair" else str(m.ref.coin_id), []).append(m.t0_ms)
    span = (hi - lo) * tf.H_MS
    n = 0
    for t0s in groups.values():
        t = np.sort(np.asarray(t0s, dtype=np.int64))
        if len(t) < 2:
            continue
        gap_prev = np.r_[np.inf, np.diff(t)]
        gap_next = np.r_[np.diff(t), np.inf]
        n += int(((gap_prev <= span) | (gap_next <= span)).sum())
    return n


# --- paths and statistics -----------------------------------------------------------------------------------------

def path(frame: tf.Frame, x: np.ndarray, t0: int, offs: np.ndarray, *, priced: bool = True
         ) -> tuple[np.ndarray, np.ndarray]:
    """(values, codes) per offset: x(t0 + tau) - x(t0); a missing value carries its code (None where a value)."""
    n = len(offs)
    codes = np.full(n, None, dtype=object)
    vals = np.full(n, np.nan)
    if not priced:
        codes[:] = tf.UNPRICED
        return vals, codes
    times = t0 + offs * tf.H_MS
    idx = (times - frame.first_close_ms) // tf.H_MS
    inside = (idx >= 0) & (idx < frame.n)
    raw = np.full(n, np.nan)
    raw[inside] = x[idx[inside]]
    base_i = (t0 - frame.first_close_ms) // tf.H_MS
    base = x[base_i] if 0 <= base_i < frame.n else np.nan
    future = times > frame.newest_close_ms
    old = times < frame.retained_from_ms
    codes[future] = tf.HORIZON
    codes[~future & old] = tf.NOT_RETAINED
    rest = ~future & ~old
    if not np.isfinite(base) and t0 > frame.newest_close_ms:
        codes[rest] = tf.HORIZON
        return vals, codes
    if not np.isfinite(base):
        codes[rest] = tf.NOT_COLLECTED
        return vals, codes
    gap = rest & ~np.isfinite(raw)
    codes[gap] = tf.NOT_COLLECTED
    ok = rest & np.isfinite(raw)
    vals[ok] = raw[ok] - base
    return vals, codes


def summarise(values: np.ndarray, codes: np.ndarray) -> dict:
    """Per offset: n, missing by code, median and quartiles (numpy `linear`), null where n < 5."""
    m = values.shape[1] if values.ndim == 2 else 0
    n = np.isfinite(values).sum(axis=0) if values.size else np.zeros(m, dtype=np.int64)
    missing: dict[str, list[int]] = {}
    if codes.size:
        for code in sorted({c for c in codes.ravel().tolist() if c is not None}):
            missing[code] = (codes == code).sum(axis=0).astype(int).tolist()
    med, q25, q75 = [], [], []
    for j in range(m):
        col = values[:, j]
        col = col[np.isfinite(col)]
        if len(col) < MIN_N:
            med.append(None), q25.append(None), q75.append(None)
            continue
        a, b, c = np.quantile(col, [0.25, 0.5, 0.75], method=QUANTILE_METHOD)
        q25.append(float(a)), med.append(float(b)), q75.append(float(c))
    return {"n": [int(v) for v in n], "missing": missing, "median": med, "q25": q25, "q75": q75,
            "quantile_method": QUANTILE_METHOD, "min_n": MIN_N, "below_min_reason": tf.FEWER_PATHS}


def _paths_payload(members: list[Member], values: np.ndarray, offs: np.ndarray, step_h: int) -> dict:
    if len(members) > THIN_PATHS:
        return {"paths": None, "paths_omitted": True, "paths_step_h": None, "paths_offsets_h": None}
    keep = np.ones(len(offs), dtype=bool) if len(members) <= FULL_PATHS or step_h >= THIN_STEP_H \
        else (offs % THIN_STEP_H == 0)
    vals = np.round(values[:, keep], PATH_DECIMALS)
    rows = [[None if not np.isfinite(v) else float(v) for v in r] for r in vals.tolist()]
    return {"paths": {"event_ids": [m.ref.id for m in members], "values": rows}, "paths_omitted": False,
            "paths_step_h": THIN_STEP_H if not keep.all() else step_h, "paths_offsets_h": offs[keep].tolist()}


def study(members: list[Member], excluded: Counter, frame: tf.Frame, series: dict[str, tf.Hourly], *,
          subject: str, legs: tuple[str, str] | None, preset: str, align_by: str, orient: str, include_day: bool,
          known_after: bool) -> dict:
    """The `EventStudyResponse` body without the page fields (range, sources, generated_at)."""
    offs = offsets(preset)
    step_h = PRESETS[preset][2]
    rows_v, rows_c = [], []
    pair_x = None
    if subject == "pair" and legs:
        a, b = series[legs[0]], series[legs[1]]
        pair_x = (tf._log(a.close) - tf._log(b.close), a.priced and b.priced)
    for m in members:
        if subject == "pair":
            x, priced = pair_x
            v, c = path(frame, m.sign * x, m.t0_ms, offs, priced=priced)
        else:
            s = series[m.ref.coin_id]
            v, c = path(frame, tf._log(s.close), m.t0_ms, offs, priced=s.priced)
        rows_v.append(v), rows_c.append(c)
    values = np.vstack(rows_v) if rows_v else np.zeros((0, len(offs)))
    codes = np.vstack(rows_c) if rows_c else np.zeros((0, len(offs)), dtype=object)
    return {"offsets_h": offs.tolist(),
            "cohort": {"n": len(members), "excluded": dict(sorted(excluded.items())),
                       "excluded_total": int(sum(excluded.values())),
                       "overlapping_windows": overlapping_windows(members, preset, subject),
                       "align_by": align_by, "orient": orient, "preset": preset, "step_h": step_h,
                       "subject": subject, "include_day": include_day, "known_after": known_after},
            **_paths_payload(members, values, offs, step_h),
            "stats": summarise(values, codes)}


# --- loader ---------------------------------------------------------------------------------------------------------

def build(snap, pos: np.ndarray, *, legs: tuple[str, str] | None, subject: str, preset: str, align_by: str,
          orient: str, include_day: bool, known_after: bool, now: datetime, asof_ms: int | None = None) -> dict:
    """The study over the snapshot rows `pos` (the ledger's selection): one bar read for the series involved."""
    from api.analytics.pair_trading import timeline_context as tc
    if preset not in PRESETS or subject not in SUBJECTS:
        raise ValueError("preset or subject not recognised")
    pos = np.asarray(pos, dtype=np.int64)
    selected = len(pos)
    codes = {c: i for i, c in enumerate(snap.coins)}
    leg_codes = (codes.get(legs[0]), codes.get(legs[1])) if legs else (None, None)
    refs = tf.event_refs(snap, pos, leg_codes)
    members, excluded = cohort(refs, subject=subject, preset=preset, align_by=align_by, orient=orient,
                               include_day=include_day, known_after=known_after, legs=legs is not None)
    newest, retained = tf.limits(now, asof_ms)
    # Above the cap the view studies MAX_COHORT members and says so (`selected` in the header) rather than refusing:
    # the default window of a busy pair holds more than 1,000 events. Those whose t0 has a closed bar come first,
    # newest first (20-12-26, live: the newest 1,000 by start were scheduled events, every one without a path).
    if len(members) > MAX_COHORT:
        keep = sorted(range(len(members)), key=lambda i: (members[i].t0_ms <= newest, members[i].t0_ms))[-MAX_COHORT:]
        members = [members[i] for i in sorted(keep)]
    lo_h, hi_h, _ = PRESETS[preset]
    t0s = [m.t0_ms for m in members]
    lo = (min(t0s) if t0s else newest) + lo_h * tf.H_MS - tf.H_MS
    hi = max(min((max(t0s) if t0s else newest) + hi_h * tf.H_MS, newest), lo + tf.H_MS)
    n = (hi - lo) // tf.H_MS
    ids = sorted(set(legs or ()) if subject == "pair" else {m.ref.coin_id for m in members if m.ref.coin_id})
    bars = tc._read(ids, "1h", pd.Timestamp(hi, unit="ms", tz="UTC"), now) if ids else {}
    lo_open = pd.Timestamp(lo, unit="ms", tz="UTC")
    series = {c: tf._hourly(bars.get(c), lo_open, n) for c in ids}
    frame = tf.Frame(first_close_ms=lo + tf.H_MS, n=n, newest_close_ms=newest, retained_from_ms=retained)
    body = study(members, excluded, frame, series, subject=subject, legs=legs, preset=preset, align_by=align_by,
                 orient=orient, include_day=include_day, known_after=known_after)
    body["cohort"]["selected"] = selected
    return body


__all__ = ["DEFAULT_PRESET", "MAX_COHORT", "MIN_N", "PRESETS", "CohortTooLarge", "Member", "build", "cohort",
           "offsets", "overlapping_windows", "path", "study", "summarise"]
