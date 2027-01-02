"""Several strategies on one account (trading system, section 4 "Step 5"; plan items 29 to 34).

What the strategies want comes from `api/analytics/strategies/book.py`, the code that the order program will run. Here is only what it is given:
closed bars, funding, the lists of the day and the reading of the compass, all as they were known at the decision."""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import fields, replace
from functools import partial
from typing import Any, NamedTuple

import numpy as np
import pandas as pd

from api.analytics.backtest import compass as walker, funding, series
from api.analytics.backtest.data import there
from api.analytics.backtest.known import Table
from api.analytics.backtest.ledger import Account
from api.analytics.backtest.margin import TierBook
from api.analytics.backtest.spec import Averages, LaneSignal, SpecError, StrategyBook
from api.analytics.direction_state.state import UNKNOWN
from api.analytics.strategies import book as books, selection, spot_season
from api.analytics.strategies.book import Ask, Lazy, Seen
from api.analytics.strategies.book_rules import Limits, Note
from api.analytics.strategies.room import Compass, by_averages
from api.analytics.strategies.rules import Bars
from api.analytics.strategies.strong_weak import StrongWeak

DAY_MS = 86_400_000
FIELDS = ("high", "low", "close", "volume")
SPOT_VENUE = "binance"                                               # its futures bars stand in for spot prices (`spot-price-proxy`)
NO_LIMITS = Limits(**{f.name: None for f in fields(Limits)})
SHOWN = 10                                                           # places of each list in the table of decisions
FUNDING_LATE = 25                                                    # hours: the payments of a live day are stored after it ended


# ---------------------------------------------------------------- what was known

def _days_back(spec: StrategyBook) -> int:
    rules = [r.history_days for r in spec.rules.values()] + ([spec.selection.history_days] if spec.selection else [])
    return max([*rules, spec.compass.long if isinstance(spec.compass, Averages) else 1]) + 1


def seen(spec: StrategyBook, times: Sequence[pd.Timestamp], states: Sequence[str | None], readings: Sequence[walker.Reading], tiers: TierBook) -> list[Seen]:
    """`states`: the reading of the compass at each moment; not used with two averages in its place. Bars and funding are made when they are asked for."""
    if not spec.decision_time.minute:
        raise SpecError("clock-before-availability", "a book decides at least one minute after the hour: only then is every bar of the hour before known")
    coins, back = tuple(spec.coins) if spec.order else (), _days_back(spec)
    spots = tuple(spec.spot_season.rule.weights) if spec.spot_season else ()
    also = (spec.compass.coin,) if isinstance(spec.compass, Averages) else ()
    perps, spot_days = series.DAYS[spec.venue], series.DAYS[SPOT_VENUE]
    daily = {perps.format(c) + f for c in {*coins, *also} for f in FIELDS} | {spot_days.format(c) + "close" for c in spots}
    paid = {name: every for c in coins for name, every in _paid(c, spec.venue)}
    there_is = there(daily | set(paid))
    if missing := sorted(s for s in daily - there_is if not s.endswith("volume")):
        raise SpecError("series-not-in-lake", ", ".join(missing[:4]))
    at = np.array([int(t.value // 1_000_000) for t in times], "int64")
    first_day = int(at[0]) // DAY_MS * DAY_MS - (back + 1) * DAY_MS
    days = Table(sorted(daily & there_is), first_day, DAY_MS, at).read(ingest_cutoff=spec.ingest_cutoff)
    hours = max(spec.funding_hours, spec.trend_legs.rule.funding.hours if spec.trend_legs and spec.trend_legs.rule.funding else 0) + FUNDING_LATE
    rates = {every: Table(names, int(at[0]) - (hours + 24) * funding.HOUR, every * funding.HOUR, at).read(ingest_cutoff=spec.ingest_cutoff)
             for every in sorted(set(paid.values())) if (names := sorted(n for n in there_is if paid.get(n) == every))}
    axis, out = days.axis, []
    for k, (t, state) in enumerate(zip(times, states)):
        last = (int(at[k]) // DAY_MS * DAY_MS - DAY_MS - first_day) // DAY_MS                     # yesterday
        t_ms = axis[last - back + 1:last + 1]
        bars = Lazy(coins, partial(_bars, days, perps, k, last, back, t_ms))
        read = None if state is None else Compass(state, 0.0)
        if isinstance(spec.compass, Averages):
            line = days.window(perps.format(spec.compass.coin) + "close", k, last, back)
            state = by_averages(line, spec.compass.short, spec.compass.long)
            read = None if state is None else Compass(state, 0.0)
        known = (days.known(k, last, back), *(table.known(k, *_back(table, k, hours)) for table in rates.values()),
                 int(readings[k].known.value // 1_000_000) if readings and readings[k].known is not None else None)
        out.append(Seen(int(t_ms[-1]), bars, Lazy(coins, partial(_rates, rates, spec.venue, k, hours)), _lists(spec, days, perps, k, last, back, t_ms, at[k], tiers), read,
                        {c: float(days.window(spot_days.format(c) + "close", k, last, 1)[0]) for c in spots}, max((w for w in known if w is not None), default=None)))
    return out


def _bars(days: Table, perps: str, k: int, last: int, back: int, t_ms: np.ndarray, coin: str) -> Bars:
    return Bars(t_ms, *(days.window(perps.format(coin) + f, k, last, back) for f in ("high", "low", "close")))


def _paid(coin: str, venue: str) -> list[tuple[str, int]]:
    """The series that say what holding cost, the coin's own exchange first, with the hours of one payment."""
    own = [(series.OWN_FUNDING.format(coin), 1)] if venue == "hyperliquid" else []
    return own + [(name.format(coin), every) for every, name in series.BINANCE_FUNDING.items()]


def _back(table: Table, k: int, hours: int) -> tuple[int, int]:
    """The newest place of this table, and how many reach over the last `hours`."""
    return table.closed(k), (hours + 8) * funding.HOUR // table.step + 1


def _rates(rates: Mapping[int, Table], venue: str, k: int, hours: int, coin: str) -> list[float]:
    """What every hour cost, up to the newest payment that was known. The coin's own exchange, else Binance."""
    line, ends = np.full(hours, np.nan), None
    for name, every in _paid(coin, venue):
        if every not in rates or name not in rates[every].names:
            continue
        table = rates[every]
        if ends is None:
            ends = int(table.times[k]) // funding.HOUR * funding.HOUR - funding.HOUR * np.arange(hours - 1, -1, -1, dtype="int64")
        last, size = _back(table, k, hours)
        opens = table.start + table.step * np.arange(last - size + 1, last + 1, dtype="int64")
        value = table.window(name, k, last, size)
        good = np.isfinite(value)
        if good.any():
            line = np.where(np.isnan(line), funding.from_periods(ends, opens[good], value[good], every), line)
    there_is = np.flatnonzero(np.isfinite(line))
    return line[:there_is[-1] + 1].tolist() if len(there_is) and there_is[-1] >= len(line) - FUNDING_LATE else []


def _lists(spec: StrategyBook, days: Table, perps: str, k: int, last: int, back: int, t_ms: np.ndarray, at_ms: int, tiers: TierBook) -> selection.Lists:
    if not spec.order:
        return selection.Lists((), (), {})
    coins = {}
    for c in spec.coins:
        close = days.window(perps.format(c) + "close", k, last, back)
        good = np.isfinite(close)
        if good.any():
            usd = close * days.window(perps.format(c) + "volume", k, last, back)
            coins[c] = selection.Coin(t_ms[good], close[good], usd[good], [(0, tiers.at(c, int(at_ms))[0][0].leverage)], None, False)
    got = selection.lists(spec.selection, coins, int(at_ms))
    got = selection.most_traded(got) if spec.select_by == "trade" else got
    most = max(SHOWN, _places(spec))                                 # no strategy looks further, and seven years of whole lists fill the memory
    return selection.Lists(got.long[:most], got.short[:most], Counter(got.out.values()))


def _places(spec: StrategyBook) -> int:
    """How far down a list any strategy looks."""
    return max((rule.each_side if isinstance(rule, StrongWeak) else rule.places for rule in spec.rules.values()), default=0)


def taking_part(spec: StrategyBook, past: Sequence[Seen]) -> list[str]:
    """The coins that stood high enough on a list at any decision to be traded: only what happened to those is read."""
    most = _places(spec)
    high = {p.coin for s in past for places in (s.lists.long, s.lists.short) for p in places[:most]}
    return [c for c in spec.coins if c in high]


def states(spec: StrategyBook, walked: walker.Compass | None, times: Sequence[pd.Timestamp], readings: Sequence[walker.Reading]) -> list[str | None]:
    """The reading of the compass as a word for the table of room: "1", "0" or "-1" of a lane, or the state of the market."""
    if walked is None:
        return [None] * len(times)
    if isinstance(spec.compass, LaneSignal):
        return [None if (v := r.lanes[spec.compass.lane]["reading"]) is None else str(v) for r in readings]
    return [None if (state := walked.state(t, spec.compass.long_rule)) == UNKNOWN else state for t in times]


def decisions(past: Sequence[Seen], moments: Sequence[int]) -> pd.DataFrame:
    """What every decision knew, in short: the state, and the first places of both lists."""
    first = lambda places: " ".join(p.coin for p in places[:SHOWN])                              # noqa: E731
    return pd.DataFrame({"t_ms": np.asarray(moments), "known_ms": pd.array([s.known_ms for s in past], "Int64"), "state": [s.compass.state if s.compass else None for s in past],
                         "long": [first(s.lists.long) for s in past], "short": [first(s.lists.short) for s in past], "left_out": [sum(s.lists.out.values()) for s in past]})


# ---------------------------------------------------------------- what the decider remembers between two days of a replay

class Blocked(NamedTuple):
    """A trade that another strategy in the same coin kept from beginning, and at which decision."""
    k: int
    trade: books.Blocked


class Perpetuals:
    """One replay of the decider; a new one for every run, because it remembers. `only`: one strategy by itself. `follow`: the trades that were
    blocked in another run, each followed by the rules of its strategy until it ends, without any limit."""

    def __init__(self, spec: StrategyBook, past: Sequence[Seen], moments: Sequence[int], account: Account, *, only: str | None = None,
                 follow: Sequence[Blocked] | None = None) -> None:
        order = [name for name in spec.order if only in (None, name)]
        self.book = replace(spec.book, order=tuple(order), rules={n: spec.rules[n] for n in order}, shares={n: getattr(spec, n).share for n in order},
                            limits=spec.limits if follow is None else NO_LIMITS)
        self.past, self.moments, self.account, self.follow = past, moments, account, follow
        self.memory, self.asked, self.since = books.NOTHING, {}, 0
        self.notes: list[tuple[int, Note]] = []
        self.blocked: list[Blocked] = []
        self.top, self.braking = 0.0, False

    def decide(self, k: int, equity: float) -> dict[str, Ask]:
        self.top = max(self.top, equity)
        if self.book.fall:
            self.braking = self.book.fall.braking(self.braking, 1 - equity / self.top)
        for key in {**self.memory.legs, **self.asked}:
            leg, order = "/".join(key), self.asked.get(key)
            self.memory = books.settled(self.memory, key, order, goal=order.goal if order else None, held=self.account.size(leg),
                                        was_there=self.account.opened.get(leg, -1) >= self.since)
        held = {key: self.account.size("/".join(key)) for key in self.memory.legs}
        got = self._decide(k, held, equity)
        self.memory, self.asked, self.since = got.memory, {o.key: o for o in got.orders}, int(self.moments[k])
        self.notes += [(k, n) for n in got.notes]
        self.blocked += [Blocked(k, b) for b in got.blocked]
        return {"/".join(o.key): o.ask for o in got.orders}

    def _decide(self, k: int, held: Mapping[books.Key, float], equity: float) -> books.Decision:
        if self.follow is None:
            return books.decide(self.book, self.past[k], self.memory, held, equity, braking=self.braking, paused=())
        return books.followed(self.book, self.past[k], self.memory, held, equity, [b.trade for b in self.follow if b.k == k], braking=self.braking)


class SpotPocket:
    """The same for the spot account."""

    def __init__(self, spec: StrategyBook, past: Sequence[Seen], account: Account) -> None:
        self.book, self.past, self.account = spec.book, past, account
        self.held = {c: spot_season.Spot(0.0, 0.0) for c in self.book.spot.weights}
        self.notes: list[tuple[int, Note]] = []

    def decide(self, k: int, equity: float) -> dict[str, Ask]:
        self.held = {c: spot_season.filled(self.book.spot, h, self.account.size(c)) for c, h in self.held.items()}
        asks, notes = books.decide_spot(self.book, self.past[k], self.held, self.account.cash, equity)
        self.notes += [(k, n) for n in notes]
        return asks


# ---------------------------------------------------------------- the three shocks at every hour

class Worst:
    """Follows a replay and keeps the hour in which each shock would have cost the largest part of the account."""

    def __init__(self, spec: StrategyBook) -> None:
        self.shock, self.leverage = spec.limits.shock, spec.margin.leverage
        self.found: dict[str, dict[str, Any]] = {}

    def __call__(self, t: int, book: Mapping[str, float], account: float) -> None:
        if not book or account <= 0:
            return
        crash, rise, alone = self.shock.losses({tuple(n.split("/", 1)): usd for n, usd in book.items()}, self.leverage)
        coin = max(alone, key=lambda c: (alone[c], c))
        for name, loss, what in (("crash", crash, {}), ("rise", rise, {}), ("one_coin", alone[coin], {"coin": coin})):
            part = loss / account
            if part > self.found.get(name, {"part": 0.0})["part"]:
                self.found[name] = {"part": part, "usd": loss, "t_ms": t, "book": dict(book), **what}

    def worst(self) -> str | None:
        return max(self.found, key=lambda n: (self.found[n]["part"], n), default=None)


def counted(notes: Sequence[tuple[int, Note]]) -> dict[str, dict[str, int]]:
    """Per strategy how often each limit spoke."""
    out: dict[str, Counter[str]] = {}
    for _, note in notes:
        out.setdefault(note.strategy, Counter())[note.code] += 1
    return {name: dict(sorted(c.items())) for name, c in sorted(out.items())}
