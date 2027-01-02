"""What really happened, hour by hour, to the coins of one replay (Step 5 plan P4 and P6). Only from an `OutcomeFrame`, so not
on real prices before Step 6.

Everything lies on one grid of hours without a hole. Where nothing is known stands NaN; the engine stops when it needs such an
hour, and never fills it in."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import NamedTuple

import numpy as np
import pandas as pd

from api.analytics.backtest import funding
from api.analytics.backtest.costs import day_spread_bps, prior_spread_bps
from api.analytics.backtest.data import OutcomeFrame, outcome_frame, there
from api.analytics.backtest.series import BARS, BINANCE_FUNDING, DAYS, FOURS, OWN_FUNDING, Venue
from api.analytics.backtest.spec import SpecError

HOUR, DAY = 3_600_000, 86_400_000
WITH_FALLBACK = ("BTC", "ETH")                                       # the only coins for which another exchange may stand in
SPREAD, OLD_SPREAD = "perp:hyperliquid-ctx:{}:1h:impact_spread_bps", "perp:hyperliquid:{}:1d:impact_spread_bps"
PRICES = ("open", "high", "low", "close")
ORACLE = "perp:hyperliquid-ctx:{}:1h:oracle_px"
NEAR_THE_LAST_BAR = 0.10                                             # measured: 51 of 58 removed coins (plan P14)


class Gone(NamedTuple):
    """The hour from which there is no bar any more, and what a position is worth then."""
    hour: int
    price: float
    mark: str                           # `settlement-frozen-oracle` or `settlement-proxy`
    worst: tuple[float, float]          # the lowest and the highest price of its last day


@dataclass(frozen=True, eq=False)
class Hours:
    """One coin. `rate`, `fallback` and `spread` have one more place than the bars: the end of the last hour."""
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    rate: np.ndarray                    # paid at this hour, for the hour before it
    fallback: np.ndarray                # that rate is another exchange's
    spread: np.ndarray                  # basis points: the middle value of the last closed day
    clamped: int = 0
    unconfirmed: np.ndarray = field(default_factory=lambda: np.empty(0, bool))      # the cap of that hour is not proven
    usd: np.ndarray | None = None       # traded in the hour; only for `several`
    guessed: np.ndarray | None = None   # the spread is a guess
    gone: Gone | None = None            # the coin left the exchange inside the period
    days_only: int = 0                  # so many hours come from the bar of their day
    fours: int = 0                      # so many hours come from a bar of four hours


@dataclass(frozen=True, eq=False)
class Market:
    start: int
    legs: dict[str, Hours]
    coins: dict[str, str] = field(default_factory=dict)              # a leg with another name than its coin

    @property
    def hours(self) -> int:
        return len(next(iter(self.legs.values())).open)

    def wider(self, hours: np.ndarray, times: float) -> Market:
        """The same market with the spread so many times larger in these hours."""
        return Market(self.start, {coin: replace(h, spread=np.where(hours, times * h.spread, h.spread)) for coin, h in self.legs.items()}, self.coins)

    def named(self, coins: dict[str, str]) -> Market:
        """The same hours under other names: `{name of a leg: its coin}`."""
        return Market(self.start, {name: self.legs[coin] for name, coin in coins.items()}, coins)


def names(coins: Iterable[str], venue: Venue) -> list[str]:
    """The series there are for these coins. A coin without bars on this exchange is refused, and never replaced by another market."""
    coins = tuple(coins)
    needed = {BARS[venue].format(coin) + field for coin in coins for field in PRICES}
    extra = {s.format(coin) for coin in coins for s in (OWN_FUNDING, *BINANCE_FUNDING.values(), SPREAD, OLD_SPREAD)}
    known = there(needed | extra)
    if missing := sorted(needed - known):
        raise SpecError("no-hl-perp" if venue == "hyperliquid" else "series-not-in-lake", ", ".join(missing[:4]))
    return sorted(known)


def load(coins: Iterable[str], venue: Venue, start: int, end: int, *, ingest_cutoff: int, token: str | None = None) -> Market:
    """From the hour `start` up to `end`, both on the hour, in UTC milliseconds."""
    coins = tuple(coins)
    first, last = (pd.Timestamp(t, unit="ms", tz="UTC") for t in (start - DAY, end))
    frame = outcome_frame(names(coins, venue), first, last, ingest_cutoff=ingest_cutoff, token=token)
    return Market(start, {coin: _coin(frame, coin, venue, start, end) for coin in coins})


def several(coins: Iterable[str], venue: Venue, start: int, end: int, *, ingest_cutoff: int, token: str | None = None, decided_at: int | None = None) -> Market:
    """`load` for a book of many coins: with what was traded in every hour, days that have no hours, a guess of the spread by what was traded
    where none was measured (`guessed`), and coins that leave the exchange.
    `decided_at`: see `_lay`; with it, a bar of four hours goes before the bar of the day."""
    coins = tuple(coins)
    first, last = (pd.Timestamp(t, unit="ms", tz="UTC") for t in (start - DAY, end))
    asked = {c: _of(c, venue) | ({FOURS.format(c) + f for f in PRICES} if decided_at is not None and venue == "hyperliquid" else set()) for c in coins}
    known = there(set().union(*asked.values()))
    if missing := sorted(c for c in coins if not {DAYS[venue].format(c) + f for f in PRICES} <= known):
        raise SpecError("no-hl-perp" if venue == "hyperliquid" else "series-not-in-lake", ", ".join(missing[:4]))
    return Market(start, {c: _with_days(outcome_frame(sorted(asked[c] & known), first, last, ingest_cutoff=ingest_cutoff, token=token), c, venue, start, end, decided_at)
                          for c in coins})


def _of(coin: str, venue: Venue) -> set[str]:
    """Of Binance nothing that belongs to Hyperliquid: its funding, its spreads and its oracle say nothing about another exchange."""
    return {s.format(coin) + f for s in (BARS[venue], DAYS[venue]) for f in (*PRICES, "volume")} | {
        s.format(coin) for s in (*BINANCE_FUNDING.values(), *((OWN_FUNDING, SPREAD, OLD_SPREAD, ORACLE) if venue == "hyperliquid" else ()))}


def _lay(bars: np.ndarray, first: int, bar: np.ndarray, hours: int, decided_at: int | None) -> None:
    """A bar of several hours over its hours. Everything lies still at its open until the one hour in which the whole bar happens, and at its close after.

    Without `decided_at` that is the last hour: an order of that day is filled at the open, and its stop is held against the high and the low that came
    after. With it (the hour of the day at which is decided) it is the hour of the decision: the order is filled at the close, the first price there is
    after it. In both, no decision sees a price of later."""
    turn = first + (hours - 1 if decided_at is None else decided_at % hours)
    bars[:, first:turn], bars[:, turn], bars[:, turn + 1:first + hours] = bar[0], bar, bar[3]


def _with_days(frame: OutcomeFrame, coin: str, venue: Venue, start: int, end: int, decided_at: int | None = None) -> Hours:
    hours = _coin(frame, coin, venue, start, end)
    n = len(hours.open)
    at = {f: frame.series(DAYS[venue].format(coin) + f) for f in (*PRICES, "volume")}
    day = {f: s.reindex(pd.date_range(pd.Timestamp(start, unit="ms", tz="UTC"), periods=n // 24, freq="D")).to_numpy() for f, s in at.items()}
    bars = np.array([hours.open, hours.high, hours.low, hours.close])
    volume = frame.series(BARS[venue].format(coin) + "volume")
    where = (volume.index.to_numpy("datetime64[ms]").astype("int64") - start) // HOUR
    traded, inside = np.full(n, np.nan), (where >= 0) & (where < n)
    traded[where[inside]] = volume.to_numpy()[inside]
    t4 = frame.series(FOURS.format(coin) + "close").index if decided_at is not None and venue == "hyperliquid" else pd.DatetimeIndex([])
    filled = 0
    if len(t4):
        where4 = (t4.to_numpy("datetime64[ms]").astype("int64") - start) // HOUR
        four = np.array([frame.series(FOURS.format(coin) + f).reindex(t4).to_numpy() for f in PRICES])
        for i, bar in zip(where4.tolist(), four.T):
            if not 0 <= i <= n - 4 or not np.isfinite(bar).all():
                continue
            empty = np.isnan(bars[3, i:i + 4])
            if empty.all():
                _lay(bars, i, bar, 4, decided_at)
            for h in np.flatnonzero(empty & ~empty.all()):           # a hole between hours: it lies still at the last price
                bars[:, i + h] = bars[3, i + h - 1] if h else bar[0]
            filled += int(empty.sum())
    lonely = np.isnan(bars).all(axis=0).reshape(-1, 24).all(axis=1) & np.isfinite([day[f] for f in PRICES]).all(axis=0)
    for d in np.flatnonzero(lonely):
        _lay(bars, d * 24, np.array([day[f][d] for f in PRICES]), 24, decided_at)
        traded[d * 24:(d + 1) * 24] = day["volume"][d] / 24
    there_is = np.flatnonzero(np.isfinite(bars[3]))
    gone = None
    if len(there_is) and there_is[-1] < n - 1:
        last = int(there_is[-1])
        close, whole_day = float(bars[3, last]), slice(max(0, last - 23), last + 1)
        oracle = frame.series(ORACLE.format(coin))
        after = oracle[oracle.index >= pd.Timestamp(start + (last + 1) * HOUR, unit="ms", tz="UTC")]
        near = len(after) and abs(after.iloc[0] / close - 1) <= NEAR_THE_LAST_BAR
        gone = Gone(last + 1, float(after.iloc[0]) if near else close, "settlement-frozen-oracle" if near else "settlement-proxy",
                    (float(np.nanmin(bars[2, whole_day])), float(np.nanmax(bars[1, whole_day]))))
        if lonely[last // 24]:                                       # it left inside a day that we only have whole: after its last payment none was made
            paid = slice(last // 24 * 24 + 1, last + 2)
            after_it = np.isnan(hours.rate[paid]) & (np.cumsum(np.isfinite(hours.rate[paid])[::-1])[::-1] == 0)
            hours = replace(hours, rate=np.r_[hours.rate[:paid.start], np.where(after_it, 0.0, hours.rate[paid]), hours.rate[paid.stop:]])
    by_day = at["close"] * at["volume"]
    guess = np.array([prior_spread_bps(float(v) if np.isfinite(v) else 0.0) for v in by_day.reindex(
        pd.date_range(pd.Timestamp(start - DAY, unit="ms", tz="UTC"), periods=n // 24 + 1, freq="D")).to_numpy()])
    guessed = np.isnan(hours.spread)
    return replace(hours, open=bars[0], high=bars[1], low=bars[2], close=bars[3], usd=traded * bars[3], gone=gone, days_only=24 * int(lonely.sum()), fours=filled,
                   spread=np.where(guessed, guess[np.arange(n + 1) // 24], hours.spread), guessed=guessed)


def _coin(frame: OutcomeFrame, coin: str, venue: Venue, start: int, end: int) -> Hours:
    n = (end - start) // HOUR

    def rows(sid: str) -> tuple[np.ndarray, np.ndarray]:
        s = frame.series(sid)
        return s.index.to_numpy("datetime64[ms]").astype("int64"), s.to_numpy()

    def on_grid(sid: str) -> np.ndarray:
        t, v = rows(sid)
        at, out = (t - start) // HOUR, np.full(n, np.nan)
        ok = (at >= 0) & (at < n)
        out[at[ok]] = v[ok]
        return out

    ends = funding.hour_ends(start, end)
    binance = np.full(len(ends), np.nan)
    if venue == "binance" or coin in WITH_FALLBACK:
        for hours, name in BINANCE_FUNDING.items():
            part = funding.from_periods(ends, *rows(name.format(coin)), hours)
            binance = np.where(np.isnan(binance), part, binance)
    if venue == "binance":
        paid = funding.HourlyFunding(ends, binance, np.zeros(len(ends), bool), 0, np.zeros(len(ends), bool))
    else:
        paid = funding.hourly(start, end, funding.from_periods(ends, *rows(OWN_FUNDING.format(coin)), 1), [binance])

    by_day: dict[int, float] = {int(t) // DAY: float(v) for t, v in zip(*rows(OLD_SPREAD.format(coin)))}
    t, v = rows(SPREAD.format(coin))
    days = t // DAY
    by_day |= {int(day): s for day in np.unique(days) if (s := day_spread_bps(v[days == day])) is not None}
    hours = (start + np.arange(n + 1) * HOUR) // DAY
    return Hours(*(on_grid(BARS[venue].format(coin) + name) for name in PRICES), rate=np.r_[np.nan, paid.rate],
                 fallback=np.r_[False, paid.fallback], spread=np.array([by_day.get(int(day) - 1, np.nan) for day in hours]),
                 clamped=paid.clamped, unconfirmed=np.r_[False, paid.cap_unconfirmed])
