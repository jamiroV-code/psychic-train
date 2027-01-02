"""The walk through the hours (Step 5 plan P1). One core for every kind of replay: a kind only says which positions it wants, and
when. Funding, fills, liquidation and bookkeeping happen here and nowhere else.

In every hour, in this order: the price moves to the open, funding for the hour that ended, orders that are due at the open
(first those that make a position smaller: they free the money for the others),
a decision made inside the hour (its orders come later), a stop that was touched, and then whether the position lived through the hour. What a position
needs and is not known, stops the replay: nothing is filled in.

An entry in the ledger carries the moment at which its price was known, so nothing in it can depend on a later bar."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import NamedTuple

import numpy as np

from api.analytics.backtest import clock
from api.analytics.backtest.costs import Cell, over_impact
from api.analytics.backtest.ledger import MICRO, Account, Position
from api.analytics.backtest.margin import Tier, TierBook, liquidation_price, maintenance
from api.analytics.backtest.market import HOUR, Hours, Market, Venue
from api.analytics.backtest.spec import Execution
from api.analytics.strategies.book import Ask


Decide = Callable[[int, float], Mapping[str, "float | Ask"]]
"""`(number of the decision, account in dollars)` gives the dollars wanted per leg; below zero is short. A leg that is not in
the answer keeps what it has."""


class Wild(NamedTuple):
    """In an hour in which the price moves more than `move`, a stop is filled this much worse than its trigger, but not past the worst price."""
    move: float
    worse: Mapping[str, float]                                       # per coin
    others: float

    def of(self, coin: str) -> float:
        return self.worse.get(coin, self.others)


class DataGap(ValueError):
    """An open position, or an order, needs an hour that is not known; `code` is stable."""

    def __init__(self, code: str, coin: str, hours: Sequence[int]) -> None:
        shown = [np.datetime_as_string(np.datetime64(t, "ms"), "h") for t in hours[:5]]
        super().__init__(f"{code}: {coin}, {len(hours)} hours, {', '.join(shown)}{' ...' if len(hours) > 5 else ''}")
        self.code = code


class Fill(NamedTuple):
    t_ms: int
    leg: str
    size: float                         # signed
    price: float


class Run(NamedTuple):
    account: Account
    fills: list[Fill]
    marks: frozenset[str]
    held: int                           # hours in which there was a position
    exposure: float                     # the average position, signed, as a share of the account
    ruined: bool


class _Order:
    """`wanted` dollars, in equal parts at the hours `at`. The part is fixed at the first fill: later prices do not change it."""
    __slots__ = ("ask", "at", "done", "step", "goal")

    def __init__(self, ask: Ask, at: list[int]) -> None:
        self.ask, self.at, self.done, self.step, self.goal = ask, at, 0, 0.0, 0.0

    def next(self, size: float, price: float) -> float:
        if not self.done:
            self.goal = self.ask.dollars / price if self.ask.size is None else self.ask.size
            self.step = (self.goal - size) / len(self.at)
        self.done += 1
        rest = self.goal - size
        return rest if self.done == len(self.at) and abs(rest - self.step) <= 1e-9 * max(abs(size), abs(self.goal)) else self.step


def replay(market: Market, moments: Sequence[int], decide: Decide, account: Account, cell: Cell, *, venue: Venue, leverage: float,
           execution: Execution, tiers: TierBook, knowledge: Sequence[int | None] | None = None, keep_rest: bool = False,
           together: bool = False, spot: bool = False, late: int = 0, wild: Wild | None = None, worst_exit: bool = False,
           watch: Callable[[int, Mapping[str, float], float], None] | None = None) -> Run:
    """`moments`: the decisions, in order; `knowledge`: when the newest row behind each became known. `keep_rest`: after a
    liquidation the rest stays with the account, unless less is left than the exchange's own limit for taking it over.
    `together`: when one coin is liquidated, the others are sold at the close of that hour: nobody reacts at once.
    `spot`: coins that are owned: no funding, no liquidation, and never more than there is cash.
    `late`: so many hours later for what opens or enlarges. `worst_exit`: a coin that leaves is settled at the worst price of its last day.
    `watch` sees every hour: the moment, the dollars per leg at the open, and the account."""
    n, start = market.hours, market.start
    legs = [(name, _Leg(name, hours, start, market.coins.get(name, name))) for name, hours in market.legs.items()]
    stops: dict[str, float] = {}
    prices = {name: 0.0 for name, _ in legs}
    due: dict[str, _Order] = {}
    fills: list[Fill] = []
    marks: set[str] = set()
    k, held_hours, exposure, ruined = 0, 0, 0.0, False
    fee = cell.fee("spot" if spot else "perp", venue)

    def forward(t: int, i: int, name: str, leg: _Leg, price: float) -> None:
        """The price moves to `price`, and the hour that ends here is paid."""
        account.mark(t, name, prices[name], price)
        prices[name] = price
        if spot:
            return
        account.fund(t, name, price, leg.need(leg.rate, i, "funding-gap"), fallback=leg.fallback[i])
        if leg.unconfirmed and leg.unconfirmed[i]:
            marks.add("funding-cap-unconfirmed")

    def trade(t: int, i: int, name: str, leg: _Leg, change: float, price: float) -> None:
        spread = leg.need(leg.spread, i, "impact-spread-gap")
        done = account.fill(t, name, change, price, leverage=leverage, fee=fee, slip=cell.slip(spread))
        if done:
            fills.append(Fill(t, name, done, price))
            account.counts["exceeds-impact-notional"] += over_impact(leg.coin, done * price)
            if not account.positions[name].size:
                stops.pop(name, None)
            if leg.guessed and leg.guessed[i]:
                marks.add("assumed-spread")
        prices[name] = price

    def limit_of(t: int, name: str, leg: _Leg, p: Position) -> tuple[float, Sequence[Tier]]:
        table, mark = leg.tiers(tiers, t)
        if mark:
            marks.add(mark)
        return liquidation_price(p.size, p.entry, p.margin, table), table

    def stopped(t: int, i: int, name: str, leg: _Leg, p: Position) -> bool:
        """The stop comes before a better price of the same hour. After a jump past it the open is the fill. Not when the exchange would have
        closed the position first."""
        side, stop, opened = 1 if p.size > 0 else -1, stops[name], leg.open[i]
        worst = leg.low[i] if side > 0 else leg.high[i]
        if side * (worst - stop) > 0:
            return False
        price = opened if side * (opened - stop) <= 0 else stop
        if wild is not None:
            before = leg.close[i - 1] if i and leg.close[i - 1] == leg.close[i - 1] else opened
            if max(leg.high[i], before) - min(leg.low[i], before) > wild.move * before:
                bad = stop * (1 - side * wild.of(leg.coin))
                bad = max(bad, worst) if side > 0 else min(bad, worst)
                price = min(price, bad) if side > 0 else max(price, bad)
                account.counts["wild-stops"] += 1
        if side * (price - limit_of(t, name, leg, p)[0]) <= 0:
            return False
        account.mark(t, name, opened, price)
        trade(t, i, name, leg, -p.size, price)
        account.counts["stops"] += 1
        due.pop(name, None)
        return True

    def settle(t: int, i: int, name: str, leg: _Leg, p: Position) -> None:
        """The coin left the exchange, which closes the position itself at one price. We pay the fee and no spread."""
        gone = leg.gone
        price = gone.price if not worst_exit else gone.worst[0] if p.size > 0 else gone.worst[1]
        account.mark(t, name, prices[name], price)
        prices[name] = price
        if not spot and leg.rate[i] == leg.rate[i]:
            account.fund(t, name, price, leg.rate[i], fallback=leg.fallback[i])
        fills.append(Fill(t, name, -p.size, price))
        account.fill(t, name, -p.size, price, leverage=leverage, fee=fee, slip=0.0)
        account.counts["settled"] += 1
        marks.add(gone.mark)
        stops.pop(name, None)
        due.pop(name, None)

    for i in range(n):
        t = start + i * HOUR
        for name, leg in legs:
            if (p := account.positions.get(name)) is not None and p.size:
                if leg.gone is not None and i >= leg.gone.hour:
                    settle(t, i, name, leg, p)
                else:
                    forward(t, i, name, leg, leg.bar(i))
        if due:
            ready = []
            for name, leg in legs:
                order = due.get(name)
                if order is not None and order.at[order.done] == i:
                    size = p.size if (p := account.positions.get(name)) is not None else 0.0
                    if leg.gone is not None and i >= leg.gone.hour:
                        account.counts["coin-left"] += 1
                        del due[name]
                        continue
                    if (stop := order.ask.stop) is not None:
                        if not size and order.ask.past_its_stop(leg.bar(i)):
                            account.counts["opened-past-its-stop"] += 1
                            del due[name]
                            continue
                        stops[name] = stop
                    if change := order.next(size, leg.bar(i)):
                        ready.append((abs(size + change) > abs(size), name, leg, change))
                    if order.done == len(order.at):
                        del due[name]
            for _, name, leg, change in sorted(ready, key=lambda r: r[0]):
                trade(t, i, name, leg, change, leg.open[i])
        while k < len(moments) and moments[k] < t + HOUR:
            at = clock.fills(moments[k], execution)
            clock.assert_post_decision(moments[k], None if knowledge is None else knowledge[k], at)
            known = {name: leg.close[i - 1] if i and leg.close[i - 1] == leg.close[i - 1] else prices[name] for name, leg in legs}
            hours = [int(h - start) // HOUR for h in at]
            for name, wanted in decide(k, account.equity(known)).items():
                ask = wanted if isinstance(wanted, Ask) else Ask(wanted)
                size = p.size if (p := account.positions.get(name)) is not None else 0.0
                goal = ask.dollars if ask.size is None else ask.size
                if goal or size:
                    before = size if ask.size is not None else size * known[name]
                    larger = late and goal and (goal * before < 0 or abs(goal) > abs(before))
                    due[name] = _Order(ask, [h + late for h in hours] if larger else hours)
                else:                                                # nothing held and nothing wanted needs no price
                    due.pop(name, None)
            k += 1
        closed = account.counts["liquidations"] if together else 0
        open_now, some_open, booked = 0.0, False, account.booked      # as it was before a liquidation in this hour
        for name, leg in legs:
            p = account.positions.get(name)
            if p is None or not p.size:
                continue
            some_open = True
            open_now += p.size * leg.open[i]
            if spot:
                continue
            if name in stops and stopped(t, i, name, leg, p):
                continue
            limit, table = limit_of(t, name, leg, p)
            side = 1 if p.size > 0 else -1
            worst = leg.low[i] if side > 0 else leg.high[i]
            leg.need(leg.spread, i, "impact-spread-gap")
            if side * (worst - limit) > 0 and side * (leg.open[i] - limit) > 0:
                continue
            price = leg.open[i] if side * (leg.open[i] - limit) <= 0 else limit
            account.mark(t, name, leg.open[i], price)
            slip = cell.slip(leg.spread[i])
            notional = abs(p.size) * price
            left = p.equity(price) - notional * (slip + fee * (1 - side * slip))
            account.liquidate(t, name, price, fee=fee, slip=slip, keep_rest=keep_rest and left >= 2 / 3 * maintenance(table, notional))
            account.counts["liquidation-over-100k"] += notional > 100_000              # the exchange closes that in steps
            fills.append(Fill(t, name, -p.size, price))
            due.pop(name, None)                                      # flat until the next decision
            stops.pop(name, None)
        if together and account.counts["liquidations"] > closed:
            due.clear()
            for name, leg in legs:
                if (p := account.positions.get(name)) is not None and p.size:
                    forward(t + HOUR, i + 1, name, leg, leg.close[i])
                    trade(t + HOUR, i + 1, name, leg, -p.size, leg.close[i])
        if some_open:
            held_hours += 1
            exposure += open_now * MICRO / booked if booked > 0 else 0.0
            account.check(prices)
        if watch is not None:
            watch(t, {name: p.size * leg.open[i] for name, leg in legs if (p := account.positions.get(name)) is not None and p.size}, account.booked / MICRO)
        if account.booked <= 0:
            ruined = True
            break
    if not ruined:
        t = start + n * HOUR
        for name, leg in legs:                                       # the last bar closes, and so does the account
            if (p := account.positions.get(name)) is not None and p.size:
                leg.bar(n - 1)
                forward(t, n, name, leg, leg.close[n - 1])
                trade(t, n, name, leg, -p.size, leg.close[n - 1])
        account.counts["never-filled"] += len(due)
    account.check(prices)
    return Run(account, fills, frozenset(marks), held_hours, exposure / n, ruined)


def _numbers(values: np.ndarray) -> memoryview:
    return memoryview(np.ascontiguousarray(values, "float64"))


def _flags(values: np.ndarray) -> memoryview:
    return memoryview(np.ascontiguousarray(values, "bool"))


class _Leg:
    """The hours of one coin, looked at in the arrays themselves: as fast to walk through as lists, and nothing is copied. Hundreds of coins fit."""

    def __init__(self, name: str, hours: Hours, start: int, coin: str) -> None:
        self.name, self.start, self.coin, self.gone = name, start, coin, hours.gone
        self.guessed = _flags(hours.guessed) if hours.guessed is not None else None
        self.open, self.high, self.low, self.close = (_numbers(a) for a in (hours.open, hours.high, hours.low, hours.close))
        self.whole = _flags(np.isfinite([hours.open, hours.high, hours.low, hours.close]).all(axis=0))
        self.rate, self.fallback, self.spread = _numbers(hours.rate), _flags(hours.fallback), _numbers(hours.spread)
        self.unconfirmed = _flags(hours.unconfirmed) if hours.unconfirmed.any() else None
        self._table, self._until = None, -1.0

    def bar(self, i: int) -> float:
        if not self.whole[i]:
            raise DataGap("execution-bars-gap", self.name, self._hours(self.whole, i))
        return self.open[i]

    def need(self, values: Sequence[float], i: int, code: str) -> float:
        value = values[i]
        if value != value:
            raise DataGap(code, self.name, self._hours([v == v for v in values], i))
        return value

    def tiers(self, book: TierBook, t: int):
        if t >= self._until:
            self._table, self._until = book.at(self.coin, t), book.until(self.coin, t)
        return self._table

    def _hours(self, good: Sequence[bool], first: int) -> list[int]:
        return [self.start + i * HOUR for i in range(first, len(good)) if not good[i]]
