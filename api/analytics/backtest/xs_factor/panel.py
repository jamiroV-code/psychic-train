"""What every decision of the factor knew: who takes part, the score of each coin and its place among the others.

The fast way: one table for all decisions between two late arrivals of data. A bar that was known in time at the first decision that could use it
is the same for all of them; a correction, or a bar that came later, counts from the first decision after it. `of_moment` is the slow way, one
decision at a time through `decision_frame`; a test holds them together to the last bit."""
from __future__ import annotations

from collections.abc import Callable, Sequence
import json
import math
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd

from api.analytics.backtest import funding
from api.analytics.backtest.data import decision_frame, history, in_ms, there
from api.analytics.backtest.series import BINANCE_FUNDING, DAYS, FOURS, OWN_FUNDING, Venue
from api.analytics.backtest.spec import SpecError, XsFactor
from api.analytics.transforms.causal.xs import cross
from api.analytics.transforms.panel import Panel, PanelStep, SizeMask, panel_pipeline

HOUR, DAY = 3_600_000, 86_400_000
AGE, ACTIVE, FEWEST = 60, (30, 24), 10                               # days since the first trade; 24 of the last 30 days; coins at least
VOL_DAYS, FUNDING_HOURS, BETA_DAYS = 30, 120, 90
LOOK = pd.Timedelta(days=1)                                          # past the last decision: only to count what came late for it
AT_ONCE = 20                                                         # coins per question to the store
LISTED = 1_567_296_000_000                                           # 1 September 2019, before the first contract of either exchange
HYPERPS = json.loads(Path(__file__).with_name("hyperps.json").read_text(encoding="utf-8"))["names"]


class Scores(NamedTuple):
    """One row per decision, one column per coin in the order of `coins`."""
    coins: tuple[str, ...]
    inside: np.ndarray
    raw: np.ndarray                                                  # return per unit of movement, over the lookback
    share: np.ndarray                                                # the place: 0 the weakest, 1 the strongest
    fifth: np.ndarray                                                # 1 to 5
    vol: np.ndarray                                                  # per bar, not below the floor of that moment
    close: np.ndarray                                                # the last close that was known, for every coin that has one
    nulls: np.ndarray                                                # coins of the universe that fell out for a missing number
    days: np.ndarray                                                 # [decision, 91 days, coin]: daily closes, for the beta
    known_ms: list[int | None]
    late: np.ndarray                                                 # coins that took part the day before and now fell out: something of theirs came only after the decision


class _Grid(NamedTuple):
    """`close` and the like: bars of the signal, `[bar, coin]`. `day_*`: daily bars. `paid`: funding per hour, at its end."""
    close: np.ndarray
    high: np.ndarray
    volume: np.ndarray
    day_close: np.ndarray
    day_volume: np.ndarray
    paid: np.ndarray


class _Late(NamedTuple):
    from_row: int                                                    # the first decision that knows it
    what: str
    at: int
    coin: int
    value: float
    known: int


class _Clock(NamedTuple):
    """The moments and the three grids."""
    times: np.ndarray                                                # of the decisions, ms
    step: int                                                        # of a bar of the signal
    bars: np.ndarray
    days: np.ndarray
    hours: np.ndarray                                                # ends
    row: np.ndarray                                                  # the newest bar of the signal per decision


def _clock(spec: XsFactor, times: np.ndarray) -> _Clock:
    step = 4 * HOUR if spec.venue == "hyperliquid" else DAY
    opens = (times - 60_000) // step * step - step                   # known one minute after its close
    back = max(VOL_DAYS, spec.factor.days + (spec.factor.skip_days or 0), ACTIVE[0]) + 3
    first = int(times[0]) // DAY * DAY - back * DAY
    bars = np.arange(first, int(opens[-1]) + step, step, dtype="int64")
    hours = np.arange(int(opens[0]) + step - FUNDING_HOURS * HOUR, int(opens[-1]) + step + HOUR, HOUR, dtype="int64")
    days = np.arange(LISTED, int(bars[-1]) // DAY * DAY + DAY, DAY, dtype="int64")
    return _Clock(times, step, bars, days, hours, (opens - first) // step)


def scores(spec: XsFactor, times: Sequence[pd.Timestamp]) -> Scores:
    """All decisions of a replay."""
    t = np.array([int(x.value // 1_000_000) for x in times], "int64")
    clock = _clock(spec, t)
    grid, late, known = _read(spec, clock, lambda ids, start: history(ids, times[-1] + LOOK, ingest_cutoff=spec.ingest_cutoff, start=start, availability="exchange_close").rows)
    waiting = _waiting(clock, grid, late)                            # before the grid is filled further
    starts = sorted({0, *(x.from_row for x in late if x.from_row < len(t))})
    parts = []
    for a, b in zip(starts, (*starts[1:], len(t))):
        for x in late:
            if x.from_row == a:
                getattr(grid, x.what)[x.at, x.coin] = x.value
        parts.append(_table(spec, clock, grid, a, b))
    columns = [np.concatenate([p[i] for p in parts]) for i in range(len(parts[0]))]
    inside = columns[0]
    waiting[1:] &= inside[:-1] & ~inside[1:]
    waiting[0] = False                                               # nobody knows who took part the day before
    return Scores(tuple(spec.coins), *columns, known, waiting.sum(axis=1))


def _waiting(clock: _Clock, grid: _Grid, late: list[_Late]) -> np.ndarray:
    """Per decision the coins of which something was not known yet: its first version came later. A correction of what was known does not count."""
    out, seen = np.zeros((len(clock.times), grid.close.shape[1]), bool), set()
    ends, day = (clock.bars[clock.row] + clock.step - clock.hours[0]) // HOUR, _day_rows(clock, 0, len(clock.times))
    for x in late:
        cell = (x.what, x.at, x.coin)
        if cell in seen or np.isfinite(getattr(grid, x.what)[x.at, x.coin]):
            continue
        seen.add(cell)
        before = slice(0, x.from_row)
        rows = (ends[before] >= x.at) & (ends[before] < x.at + FUNDING_HOURS) if x.what == "paid" else day[before] == x.at if x.what.startswith("day_") else clock.row[before] == x.at
        out[before, x.coin] |= rows
    return out


def of_moment(spec: XsFactor, time: pd.Timestamp) -> Scores:
    """One decision, from `decision_frame`."""
    clock = _clock(spec, np.array([int(time.value // 1_000_000)], "int64"))

    def read(ids: Sequence[str], start: pd.Timestamp) -> pd.DataFrame:
        return decision_frame(ids, time, ingest_cutoff=spec.ingest_cutoff, start=start, availability="exchange_close").rows

    grid, late, known = _read(spec, clock, read)
    if late:
        raise AssertionError("one moment has nothing that comes later")
    return Scores(tuple(spec.coins), *_table(spec, clock, grid, 0, 1), known, np.zeros(1, "int64"))


# ---------------------------------------------------------------- reading

def _names(coin: str, venue: Venue) -> dict[str, str]:
    signal = FOURS if venue == "hyperliquid" else DAYS[venue]
    return {signal.format(coin) + "close": "close", signal.format(coin) + "high": "high", signal.format(coin) + "volume": "volume"} | {
        DAYS[venue].format(coin) + f: f"day_{f}" for f in ("close", "volume")}


def _paid(coin: str, venue: Venue) -> dict[str, int]:
    return {OWN_FUNDING.format(coin): 1} if venue == "hyperliquid" else {s.format(coin): hours for hours, s in BINANCE_FUNDING.items()}


def _read(spec: XsFactor, clock: _Clock, read: Callable[[list[str], pd.Timestamp], pd.DataFrame]) -> tuple[_Grid, list[_Late], list[int | None]]:
    """The grids with what was known in time, and what came later, in order of arrival. `read(series, start)` gives rows with the moment of knowing."""
    everything = {c: {*_names(c, spec.venue), *_paid(c, spec.venue)} for c in spec.coins}
    store = there(set().union(*everything.values()))
    if missing := sorted(c for c in spec.coins if DAYS[spec.venue].format(c) + "close" not in store):
        raise SpecError("no-hl-perp" if spec.venue == "hyperliquid" else "series-not-in-lake", ", ".join(missing[:4]))
    n, days = len(spec.coins), clock.days
    shapes = {"close": len(clock.bars), "high": len(clock.bars), "volume": len(clock.bars), "day_close": len(days), "day_volume": len(days), "paid": len(clock.hours)}
    grid = _Grid(**{f: np.full((size, n), np.nan) for f, size in shapes.items()})
    late: list[_Late] = []
    known = np.full(len(clock.times), -1, "int64")
    for first in range(0, n, AT_ONCE):
        names, paid, mine = {}, {}, {}
        for i, coin in enumerate(spec.coins[first:first + AT_ONCE], first):
            a, b = _names(coin, spec.venue), _paid(coin, spec.venue)
            names, paid, mine = names | a, paid | b, mine | dict.fromkeys((*a, *b), i)
        daily = {s for s in names if s.startswith(DAYS[spec.venue].format(spec.coins[mine[s]]))}
        for ids, start in ((set(names) - daily, int(clock.bars[0])), (daily, LISTED), (set(paid), int(clock.hours[0]) - 8 * HOUR)):
            if ids & store:
                part = read(sorted(ids & store), pd.Timestamp(start, unit="ms", tz="UTC"))
                for sid, g in part.groupby("series_id", sort=True, observed=True):
                    _put(spec, clock, grid, late, known, mine[str(sid)], str(sid), names, paid, g)
    late.sort(key=lambda x: (x.from_row, x.known))
    return grid, late, [None if k < 0 else int(k) for k in known]


def _put(spec: XsFactor, clock: _Clock, grid: _Grid, late: list[_Late], known: np.ndarray, coin: int, sid: str, names, paid, rows: pd.DataFrame) -> None:
    at = rows["event_ts_utc"].to_numpy("datetime64[ms]").astype("int64")
    value = rows["value"].to_numpy("float64")
    when = in_ms(rows["effective_ts"])
    if "quality_flag" in rows:
        value = np.where(rows["quality_flag"].eq("absent").to_numpy(), np.nan, value)
    if sid == OWN_FUNDING.format(spec.coins[coin]) and (np.abs(value) > funding.cap_at(at + HOUR)).any():
        raise funding.FundingIntegrityError(f"{sid}: a rate above the cap of its day")
    if sid in paid:                                                  # a payment of `hours` hours is the same share for each of them
        every = paid[sid]
        at = np.concatenate([at + (k + 1) * HOUR for k in range(every)])
        value, when, goals, closes = np.tile(value / every, every), np.tile(when, every), [("paid", clock.hours)], at
    else:
        what = names[sid]
        daily = sid.startswith(DAYS[spec.venue].format(spec.coins[coin]))
        goals = [(f"day_{what.removeprefix('day_')}", clock.days)] if daily else [(what, clock.bars)]
        if daily and spec.venue == "binance":                        # the daily bar is the bar of the signal too
            field = sid.rsplit(":", 1)[1]
            goals = [(field, clock.bars)] + ([(f"day_{field}", clock.days)] if field in ("close", "volume") else [])
        closes = at + (DAY if daily else clock.step)
    order = np.argsort(when, kind="stable")
    at, value, when, closes = at[order], value[order], when[order], closes[order]
    # The first decision whose newest bar reaches this row; and the first one that was made after it was known.
    needed = np.searchsorted(clock.bars[clock.row] + clock.step, closes, side="left")
    reached = np.searchsorted(clock.times, when, side="left")
    for what, axis in goals:
        size = int(axis[1] - axis[0])
        where = (at - axis[0]) // size
        ok = (where >= 0) & (where < len(axis)) & (needed < len(clock.times)) & ((at - axis[0]) % size == 0)
        in_time = ok & (reached <= needed)
        getattr(grid, what)[where[in_time], coin] = value[in_time]
        for j in np.flatnonzero(ok & ~in_time):                      # from a row past the last decision: it only counts as late
            late.append(_Late(int(reached[j]), what, int(where[j]), coin, float(value[j]), int(when[j])))
    used = np.maximum(needed, reached)
    np.maximum.at(known, used[used < len(known)], when[used < len(known)])


# ---------------------------------------------------------------- the sums

def _pipeline(spec: XsFactor):
    f, bars = spec.factor, DAY // (4 * HOUR if spec.venue == "hyperliquid" else DAY)
    active = {"w": ACTIVE[0], "f": ACTIVE[1] / ACTIVE[0]}
    traded = dict(derive=[PanelStep("day", "daily_notional", {"close": "close", "volume": "volume"}), PanelStep("notional", "rolling_mean", {"x": "day"}, active)],
                  features=[]) if bars == 6 else dict(derive=[], features=[PanelStep("notional", "rolling_mean", {"x": "traded"}, active)])
    measure = PanelStep("measure", "simple_return", {"x": "close"}, {"L": f.days * bars, "s": f.skip_days * bars}) if f.measure == "ret" else PanelStep(
        "measure", "px_to_high", {"close": "close", "high": "high"}, {"w": f.days * bars})
    traded["features"] += [measure, PanelStep("vol", "rolling_std_logret", {"x": "close"}, {"w": VOL_DAYS * bars, "f": 0.8})]
    return panel_pipeline(**traded, size=None if f.size == "all" else SizeMask("notional", int(f.size[3:]))), bars


def _table(spec: XsFactor, clock: _Clock, grid: _Grid, a: int, b: int) -> tuple[np.ndarray, ...]:
    """The decisions from `a` up to `b`."""
    first = max(0, int(clock.row[a]) - (max(VOL_DAYS, spec.factor.days + (spec.factor.skip_days or 0), ACTIVE[0]) + 2) * (DAY // clock.step))
    first -= int(clock.bars[first] % DAY) // clock.step              # a day begins at midnight
    cut = slice(max(first, 0), int(clock.row[b - 1]) + 1)
    close, rows = grid.close[cut], clock.row[a:b] - cut.start
    order = np.argsort(np.array(spec.coins))                         # the panel wants the names in order
    back = np.argsort(order)
    fields = {"close": close, "high": grid.high[cut], "volume": grid.volume[cut]}
    if clock.step == DAY:
        fields["traded"] = np.where((close > 0) & (fields["volume"] >= 0), close * fields["volume"], np.nan)
    eligible = np.zeros(close.shape, bool)
    eligible[rows] = _may(spec, clock, grid, a, b) & np.isfinite(close[rows])
    calculate, bars = _pipeline(spec)
    got = calculate(Panel(clock.bars[cut], clock.step, tuple(np.array(spec.coins)[order]), {k: v[:, order] for k, v in fields.items()}, eligible[:, order]))
    notional, measure, vol = (got.fields[k][rows][:, back] for k in ("notional", "measure", "vol"))
    inside = got.universe[rows][:, back] & (notional > 0)
    numbers = np.isfinite(measure) & np.isfinite(vol)
    carry = None
    if spec.factor.lambda_carry:
        ends = clock.bars[clock.row[a:b]] + clock.step
        at = (ends - clock.hours[0]) // HOUR
        carry = np.stack([grid.paid[i - FUNDING_HOURS + 1:i + 1].mean(axis=0) for i in at])                                        # all 120, or nothing
        numbers &= np.isfinite(carry)
    nulls = (inside & ~numbers).sum(axis=1)
    inside = inside & numbers
    floored = cross.floor_pct(vol, inside, cross.FloorPct()).fields["floored"]
    raw = np.where(inside, measure, np.nan) / (floored * math.sqrt(spec.factor.days * bars))
    score = raw
    if carry is not None:
        wins = cross.ZscoreWinsor()
        score = cross.zscore_winsor(raw, inside, wins).fields["z"] - spec.factor.lambda_carry * cross.zscore_winsor(carry, inside, wins).fields["z"]
    share, fifth = cross.pct_rank(score, inside, cross.PctRank()).fields["share"], cross.quantile_bin(score, inside, cross.QuantileBin()).fields["bin"]
    days = np.stack([grid.day_close[i - BETA_DAYS:i + 1] for i in _day_rows(clock, a, b)])
    return inside, raw, share, fifth, floored, _last(close, rows), nulls, days


def _day_rows(clock: _Clock, a: int, b: int) -> np.ndarray:
    """The newest day that is complete at the newest bar of the signal."""
    return ((clock.bars[clock.row[a:b]] + clock.step) // DAY * DAY - DAY - clock.days[0]) // DAY


def _last(close: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """The newest close up to each row, for what is held although its newest bar is missing."""
    at = np.where(np.isfinite(close), np.arange(len(close))[:, None], -1)
    at = np.maximum.accumulate(at, axis=0)[rows]
    return np.where(at >= 0, np.take_along_axis(close, np.maximum(at, 0), axis=0), np.nan)


def _may(spec: XsFactor, clock: _Clock, grid: _Grid, a: int, b: int) -> np.ndarray:
    """Old enough, counted from its first day with a trade, and no contract without a market behind it."""
    traded = grid.day_volume > 0
    first = np.where(traded.any(axis=0), traded.argmax(axis=0), len(clock.days))
    old = _day_rows(clock, a, b)[:, None] - first[None, :] + 1 >= AGE
    for i, coin in enumerate(spec.coins):
        if coin in HYPERPS:
            begin, end = (None if d is None else int(pd.Timestamp(d, tz="UTC").value // 1_000_000) for d in HYPERPS[coin])
            t = clock.times[a:b]
            old[:, i] &= ~((t >= begin) & ((end is None) | (t < (end or 0) + DAY)))
    return old
