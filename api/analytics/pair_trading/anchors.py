"""The one anchor resolver of the section (Phase 03 Step A; contracts REF 8.2, 8.4 frozen formulas).

Read by Phases 03, 04 and 08 so "start of this week" means one instant everywhere. Pure; the clock is injected.

Grid: bars open at multiples of the interval from the UTC epoch. `day` = 00:00 UTC today, `week` = Monday 00:00
UTC, `month` = first day 00:00 UTC, `bars:N` = open of the N-th most recent completed bar on the clock grid (not per
coin), a custom instant (`YYYY-MM-DDTHH:MM[:SS[.mmm]]Z`, the `selection.ts` form) is rounded up to the grid.
Absent anchor -> `month`, absent interval -> `1h` (owner mockup 2026-11-21).

Refusals (`AnchorError.kind`), checked in this order: `bad` (malformed or future value), `retention` (anchor older
than the interval's retention, REF 8.2), `span` (more than `MAX_POINTS` completed bars since the anchor), `zero` (no
completed bar since the anchor yet).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from api.data.pair_trading.bar_store import RETENTION, STEP_S, UsdBarSeries
from api.models.pair_trading.universe import Market

MAX_POINTS = 2000
DEFAULT_ANCHOR = "month"
DEFAULT_TF = "1h"
_KINDS = ("day", "week", "month")
_BARS = re.compile(r"^bars:([1-9][0-9]{0,5})$")
_INSTANT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,3})?)?Z$")
_RETENTION_OF = {"5m": "1m", "4h": "1h"}               # derived intervals follow their base (REF 8.2)


class AnchorError(ValueError):
    """A refused anchor; `kind` is one of `bad`, `retention`, `span`, `zero`; the message is plain text."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class AnchorResolved:
    instant: pd.Timestamp
    kind: str                       # day | week | month | bars | custom
    requested: str
    rounded: bool
    tf: str


@dataclass(frozen=True)
class Baseline:
    state: str                      # ok | own_start | anchor-not-covered | conversion-unavailable
    p0: float | None                # open_usd of the baseline bar; None unless ok / own_start
    at: pd.Timestamp | None         # ts_open of the baseline bar
    own_start_date: str | None      # listing date when own_start
    first_bar: pd.Timestamp | None  # the series' first collected bar


def _step(tf: str) -> pd.Timedelta:
    return pd.Timedelta(seconds=STEP_S[tf])


def newest_close(tf: str, now) -> pd.Timestamp:
    """Close of the newest completed bar on the grid (= `now` floored to the step); exclusive end on `ts_open`."""
    return pd.Timestamp(now).tz_convert("UTC").floor(f"{STEP_S[tf]}s")


def resolve_anchor(anchor: str | None, tf: str | None, now: datetime) -> AnchorResolved:
    tf = DEFAULT_TF if tf is None else tf
    if tf not in STEP_S:
        raise AnchorError("bad", f"Interval {tf!r} is not one of 1m, 5m, 15m, 1h, 4h, 1d.")
    requested = DEFAULT_ANCHOR if anchor is None else anchor
    t = pd.Timestamp(now).tz_convert("UTC")
    today = t.normalize()
    if requested == "day":
        return AnchorResolved(today, "day", requested, False, tf)
    if requested == "week":
        return AnchorResolved(today - pd.Timedelta(days=today.weekday()), "week", requested, False, tf)
    if requested == "month":
        return AnchorResolved(today.replace(day=1), "month", requested, False, tf)
    m = _BARS.match(requested)
    if m:
        n = int(m.group(1))
        if n > MAX_POINTS:
            raise AnchorError("span", f"At most {MAX_POINTS:,} bars per line; bars:{n} asks for {n:,}.")
        return AnchorResolved(newest_close(tf, t) - n * _step(tf), "bars", requested, False, tf)
    if _INSTANT.match(requested):
        try:
            raw = pd.Timestamp(requested)
        except (ValueError, OverflowError):
            raw = None
        if raw is not None:
            raw = raw.tz_convert("UTC")
            if raw > t:
                raise AnchorError("bad", f"Anchor {requested} is in the future.")
            inst = raw.ceil(f"{STEP_S[tf]}s")
            return AnchorResolved(inst, "custom", requested, inst != raw, tf)
    raise AnchorError("bad", f"Anchor {requested!r} is not day, week, month, bars:N or a UTC time like "
                             "2026-11-17T09:00Z.")


def span_bars(resolved: AnchorResolved, now) -> int:
    """Completed bars of `resolved.tf` from the anchor to `now` (negative counts as 0)."""
    return max(0, int((newest_close(resolved.tf, now) - resolved.instant) // _step(resolved.tf)))


def retention_ok(resolved: AnchorResolved, now) -> bool:
    keep = RETENTION[_RETENTION_OF.get(resolved.tf, resolved.tf)]
    return keep is None or resolved.instant >= pd.Timestamp(now).tz_convert("UTC") - keep


def check(resolved: AnchorResolved, now) -> int:
    """The refusals after parsing, in order: retention, span, zero span. Returns the span in bars."""
    if not retention_ok(resolved, now):
        base = _RETENTION_OF.get(resolved.tf, resolved.tf)
        days = RETENTION[base].days
        raise AnchorError("retention", f"{base} bars are kept {days} days; the anchor "
                                       f"{resolved.instant:%Y-%m-%d %H:%M} UTC is older.")
    n = span_bars(resolved, now)
    if n > MAX_POINTS:
        raise AnchorError("span", f"At most {MAX_POINTS:,} bars per line; this anchor at {resolved.tf} spans "
                                  f"{n:,} bars. Choose a later anchor or a larger interval.")
    if n == 0:
        raise AnchorError("zero", f"There is no completed {resolved.tf} bar since the anchor yet.")
    return n


def _listing_later(market: Market | None, anchor: pd.Timestamp) -> tuple[bool, pd.Timestamp | None, str | None]:
    """REF 8.4 "provably later" (CR-PT-03-1). Returns (later, listing instant for the one-day rule, listing date)."""
    ls = market.listing_start if market is not None else None
    if ls is None or ls.basis == "unknown" or not (ls.date or ls.at):
        return False, None, None
    if ls.at:
        at = pd.Timestamp(ls.at).tz_convert("UTC")
        return at > anchor, at, ls.date or f"{at:%Y-%m-%d}"
    d = pd.Timestamp(ls.date, tz="UTC")
    later = d.date() > anchor.date() or (d.date() == anchor.date() and anchor == anchor.normalize())
    return later, d, ls.date


def baseline(series: UsdBarSeries, anchor: AnchorResolved, market: Market | None) -> Baseline:
    """Baseline of one coin's US-dollar series at the anchor (REF 8.4)."""
    f = series.frame
    first = series.first_bar
    at = f[f["ts_open"] == anchor.instant] if not f.empty else f
    if len(at):
        p0 = at["open_usd"].iloc[0]
        if pd.isna(p0):
            return Baseline("conversion-unavailable", None, anchor.instant, None, first)
        return Baseline("ok", float(p0), anchor.instant, None, first)
    later, listed, ldate = _listing_later(market, anchor.instant)
    if later and first is not None and first > anchor.instant and first <= listed + pd.Timedelta(days=1):
        own = f[f["ts_open"] == first]
        if len(own) and pd.notna(own["open_usd"].iloc[0]):
            return Baseline("own_start", float(own["open_usd"].iloc[0]), first, ldate, first)
        if len(own):
            return Baseline("conversion-unavailable", None, first, None, first)
    return Baseline("anchor-not-covered", None, None, None, first)
