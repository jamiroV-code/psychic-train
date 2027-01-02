"""The book of several strategies at one decision: what each wants, what the limits leave of it, and the orders that follow.

The replay and the order program run these same functions. They remember nothing: what was known, the memory and the account as it really is go in,
orders come out. The memory changes only by `settled`, so by what was really filled and never by what was asked: a reduction that was refused is
asked again at the next decision, and the rest of an entry that was filled in part is not chased.

Perpetuals and spot are two accounts, and no money goes from one to the other."""
from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
import math
from typing import NamedTuple

import numpy as np

from api.analytics.strategies import selection, spot_season, strong_weak, trend_legs
from api.analytics.strategies.book_rules import Fall, Key, Limits, Note, allowed
from api.analytics.strategies.room import Compass, Leg, Room, RoomRule, Wish, room_now
from api.analytics.strategies.rules import Bars, check, yearly

SPOT = "spot_season"
SAME = 1e-9                                                          # sizes this close are one size


class Lazy(Mapping):
    """Something per coin that is made when it is asked for: a decision looks at a few of hundreds of coins."""

    def __init__(self, names: Iterable[str], make: Callable) -> None:
        self._names, self._make = dict.fromkeys(names), make

    def __getitem__(self, name: str):
        if name not in self._names:
            raise KeyError(name)
        return self._make(name)

    def __iter__(self) -> Iterator[str]:
        return iter(self._names)

    def __len__(self) -> int:
        return len(self._names)


class Ask(NamedTuple):
    """More than dollars: an exact `size` in coins (signed) in their place, and the price at which the exchange closes the position."""
    dollars: float = 0.0
    size: float | None = None
    stop: float | None = None

    def past_its_stop(self, price: float) -> bool:
        """An order that opens is not filled at or below its own stop (a short: at or above it)."""
        side = 1 if (self.size if self.size is not None else self.dollars) > 0 else -1
        return self.stop is not None and side * (price - self.stop) <= 0


@dataclass(frozen=True)
class Book:
    """`order`: which strategy goes first when two want the same coin. `shares`: the part of the money each works with: of what it was at the
    start (`fixed`), or is now. `funding_hours`: over how many hours the limits look at funding. `spot` has a pocket of its own."""
    order: tuple[str, ...]
    rules: Mapping[str, trend_legs.TrendLegs | strong_weak.StrongWeak]
    shares: Mapping[str, float]
    money: float
    fixed: bool
    leverage: float
    limits: Limits
    funding_hours: int
    room: RoomRule | None
    fall: Fall | None
    spot: spot_season.SpotSeason | None

    def __post_init__(self) -> None:
        check(set(self.order) == set(self.rules) == set(self.shares) and len(set(self.order)) == len(self.order), "every strategy once, with its rule and its share")
        check(self.room is not None or not self.order, "a strategy on perpetuals needs a table of room")


class Seen(NamedTuple):
    """What one decision had."""
    day_ms: int                                                      # the day that closed last
    bars: Mapping[str, Bars]
    rates: Mapping[str, Sequence[float]]                             # hourly, newest last
    lists: selection.Lists
    compass: Compass | None
    spot: Mapping[str, float]                                        # the last close of every spot coin
    known_ms: int | None                                             # when the newest row behind it became known

    def price(self, coin: str) -> float:
        """The last close that was known. A coin that is held always has one: its bars begin before the leg did."""
        close = self.bars[coin].close
        return float(close[np.flatnonzero(np.isfinite(close))[-1]])


# ---------------------------------------------------------------- the memory of the perpetuals

class Memory(NamedTuple):
    legs: Mapping[Key, Leg]                                          # what is really held, as its strategy sees it
    last: Mapping[Key, int]                                          # the side of the last leg of a coin that has none now

    def of(self, strategy: str) -> dict[str, Leg]:
        return {coin: leg for (who, coin), leg in self.legs.items() if who == strategy}


NOTHING = Memory({}, {})


class Order(NamedTuple):
    key: Key
    ask: Ask
    had: float                                                       # coins before it
    before: Leg | None
    after: Leg | None                                                # when all of it is filled

    @property
    def goal(self) -> float | None:
        """The coins that are there when all of it is filled; None for an order in dollars, which becomes coins at its price."""
        return 0.0 if self.after is None else self.ask.size


def settled(memory: Memory, key: Key, order: Order | None, *, goal: float | None, held: float, was_there: bool) -> Memory:
    """What became of one coin since the last decision. `held`: the coins that are there now; `goal`: those the order asked for, None when that
    is not known and all of it counts as filled. `was_there`: a position that was opened and is gone again: a stop, or the exchange."""
    legs, last = dict(memory.legs), dict(memory.last)
    leg = legs.get(key)                                              # it keeps its place: who was opened first comes first when a limit is nearly full
    sides = {x.side for x in (leg, order.after if order else None) if x is not None}
    check(not held or any(side * held > 0 for side in sides), f"a position on a side that nobody asked for: {key}")
    if order is not None and order.after is None:
        goal = 0.0
    if not held:
        legs.pop(key, None)
        leg = leg or (order.after if order and was_there else None)
        if leg is not None:
            last[key] = leg.side
    elif order is None:
        check(leg is not None, f"a position that nobody asked for: {key}")
        legs[key] = leg
    elif goal is None or abs(held - goal) <= SAME * abs(goal):
        legs[key] = order.after
    elif goal * held > 0 and (goal * order.had <= 0 or abs(goal) > abs(order.had)):                                 # opened or enlarged: what is missing is not chased, what is too much counts
        legs[key] = order.after._replace(size=order.after.size * held / goal)
    else:                                                            # what closes or becomes smaller is asked again, to the same goal
        legs[key] = _part(order, held / order.had)
    return Memory(legs, last)


def _part(order: Order, left: float) -> Leg:
    """The leg of a reduction that was only partly filled: `left` of it is there. Its share goes down first and then its room, neither below what
    was asked, so the next decision asks for the rest and not for a part of the rest."""
    before, wanted = order.before, order.after.share if order.after else 0.0
    share = max(before.share * left, min(wanted, before.share))
    return before._replace(share=share, room=before.room * before.share * left / share)


# ---------------------------------------------------------------- one decision

class Blocked(NamedTuple):
    """A trade that another strategy in the same coin kept from beginning."""
    strategy: str
    coin: str
    leg: Leg
    dollars: float


class Decision(NamedTuple):
    orders: tuple[Order, ...]
    memory: Memory                                                   # the legs with their best close until now; nothing of the orders
    notes: tuple[Note, ...]
    blocked: tuple[Blocked, ...]


def decide(book: Book, now: Seen, memory: Memory, held: Mapping[Key, float], equity: float, *, braking: bool, paused: Collection[str]) -> Decision:
    """`held`: coins per leg of the memory. `braking`: the fall of the account (`Fall`), which the caller follows. `paused`: strategies that open
    and enlarge nothing; what they hold ends under their own rules and counts in every limit."""
    room = _room(book, now, braking)
    wishes = {(s, coin): wish for s in book.order
              for coin, wish in _wishes(book, s, now, memory, room._replace(new=room.new and s not in paused)).items()}
    dollars = {key: size * now.price(key[1]) for key, size in held.items()}
    wanted = {key: _wanted(book, memory.legs.get(key), wish.leg, dollars.get(key, 0.0), key[0], equity) for key, wish in wishes.items()}
    given = allowed(book.limits, dollars, wanted, book.order, equity=max(equity, 0.0), leverage=book.leverage,
                    funding=Lazy(now.rates, lambda coin: yearly(now.rates[coin], book.funding_hours)))
    blocked = tuple(Blocked(n.strategy, n.coin, wishes[n.strategy, n.coin].leg, n.wanted) for n in given.notes
                    if n.code in ("blocked-opposite", "coin-taken") and (n.strategy, n.coin) not in memory.legs)
    orders, legs = _written(wishes, memory, held, dollars, wanted, given.book)
    return Decision(orders, legs, tuple(given.notes), blocked)


def _room(book: Book, now: Seen, braking: bool) -> Room:
    return room_now(book.room, now.compass, book.fall.room if book.fall and braking else 1.0)


def _wishes(book: Book, strategy: str, now: Seen, memory: Memory, room: Room) -> dict[str, Wish]:
    rule, legs = book.rules[strategy], memory.of(strategy)
    if strategy == "trend_legs":
        last = {coin: side for (who, coin), side in memory.last.items() if who == strategy}
        return trend_legs.decide(rule, Lazy(now.bars, lambda c: trend_legs.CoinNow(now.bars[c], now.rates[c])), legs, last, now.lists, room)
    return strong_weak.decide(rule, now.bars, legs, now.lists, room, now.day_ms)


def _wanted(book: Book, before: Leg | None, after: Leg | None, dollars: float, strategy: str, equity: float) -> float:
    if after is None:
        return 0.0
    if before is None:
        return after.position * (book.shares[strategy] * (book.money if book.fixed else max(equity, 0.0)))
    # The coins that are held, more or less of them: no new dollars.
    return dollars if after.position == before.position else dollars * after.position / before.position


def _written(wishes: Mapping[Key, Wish], memory: Memory, held: Mapping[Key, float], dollars: Mapping[Key, float], wanted: Mapping[Key, float],
            given: Mapping[Key, float]) -> tuple[tuple[Order, ...], Memory]:
    """The orders for what the limits `given`, and the legs with their newest best close."""
    orders, legs = [], dict(memory.legs)
    for key, wish in wishes.items():
        had, before, after, leg = memory.legs.get(key), dollars.get(key, 0.0), given.get(key, 0.0), wish.leg
        if had is not None and leg is not None:
            legs[key] = had = had._replace(best=leg.best)
        if after == before:                                          # nothing changes; a wish that was refused comes again by itself
            continue
        if not after:
            orders.append(Order(key, Ask(), held[key], had, None))
            continue
        new = leg._replace(size=leg.size * after / wanted[key])      # the limits may have left a part of it
        ask = Ask(dollars=after, stop=new.stop) if not before else Ask(size=held[key] * after / before, stop=new.stop)
        orders.append(Order(key, ask, held.get(key, 0.0), had, new))
    return tuple(orders), Memory(legs, memory.last)


def followed(book: Book, now: Seen, memory: Memory, held: Mapping[Key, float], equity: float, begins: Sequence[Blocked], *, braking: bool) -> Decision:
    """The trades that were blocked, as if they had not been: `begins` are those of this decision. Nothing else is opened and no limit counts."""
    room = _room(book, now, braking)
    wishes = {(s, coin): wish for s in book.order for coin, wish in _wishes(book, s, now, memory, room).items() if (s, coin) in memory.legs}
    dollars = {key: size * now.price(key[1]) for key, size in held.items()}
    wanted = {key: _wanted(book, memory.legs.get(key), wish.leg, dollars.get(key, 0.0), key[0], equity) for key, wish in wishes.items()}
    new = {(b.strategy, b.coin): b for b in begins if b.strategy in book.order and (b.strategy, b.coin) not in memory.legs}
    wishes |= {key: Wish(b.leg, "blocked") for key, b in new.items()}
    wanted |= {key: b.dollars for key, b in new.items()}
    orders, legs = _written(wishes, memory, held, dollars, wanted, wanted)
    return Decision(orders, legs, (), ())


# ---------------------------------------------------------------- spot

def decide_spot(book: Book, now: Seen, held: Mapping[str, spot_season.Spot], cash: float, equity: float) -> tuple[dict[str, Ask], tuple[Note, ...]]:
    """The spot pocket. `held` is the memory: the coins that are there, and those that are never sold (`spot_season.filled`)."""
    price = now.spot
    if not all(map(math.isfinite, price.values())):
        return {}, ()
    want = spot_season.decide(book.spot, now.compass, held, price, cash)
    before = {(SPOT, c): h.amount * price[c] for c, h in held.items() if h.amount}
    after = {(SPOT, c): before.get((SPOT, c), 0.0) if w.amount == held[c].amount else w.amount * price[c] for c, w in want.items()}
    limits = replace(book.limits, one_side=None, one_strategy=None, gross=None, shorts=None, funding=None, shock=None)
    given = allowed(limits, before, after, (SPOT,), equity=equity, leverage=1.0, funding={})
    return {c: Ask(size=w.amount) for c, w in want.items() if given.book.get((SPOT, c), 0.0) != before.get((SPOT, c), 0.0)}, tuple(given.notes)
