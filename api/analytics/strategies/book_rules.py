"""The limits of the account, for all strategies together (perpetuals only: spot is a pocket of its own).

They look at a trade that opens or enlarges. Closing always goes on, and what is held is never made smaller by a limit: that is for the stops,
the exit rules and the room. Each limit may be None, which leaves it out; `on` names those that count."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields
import math
from typing import NamedTuple

from api.analytics.strategies.rules import check

Key = tuple[str, str]                                                # (strategy, coin)


@dataclass(frozen=True)
class Shock:
    """Three days that never came: a crash in which the exchange takes part of the shorts away, a rise, and one coin against us. `limit` and
    every number are parts; a coin that is not named moves like `others`."""
    limit: float
    crash: Mapping[str, float]
    crash_others: float
    shorts_that_stay: float
    rise: Mapping[str, float]
    rise_others: float
    one_coin: float                     # how far any one coin goes against us
    not_alone: tuple[str, ...]          # the coins that this is not asked of

    def __post_init__(self) -> None:
        parts = (*self.crash.values(), self.crash_others, *self.rise.values(), self.rise_others, self.one_coin)
        check(self.limit > 0 and min(parts) >= 0 and 0 <= self.shorts_that_stay <= 1, "a shock is made of parts from zero on")

    def per_dollar(self, coin: str, side: int, leverage: float) -> tuple[float, float, float]:
        """What one dollar of a position loses in each shock; below zero is a gain. One coin alone costs at most its margin."""
        fall, up = self.crash.get(coin, self.crash_others), self.rise.get(coin, self.rise_others)
        alone = 0.0 if coin in self.not_alone else min(self.one_coin, 1 / leverage)
        return (fall, -up, alone) if side > 0 else (-fall * self.shorts_that_stay, up, alone)

    def losses(self, book: Mapping[Key, float], leverage: float) -> tuple[float, float, dict[str, float]]:
        """What the whole book loses in the crash, in the rise, and per coin alone. Stops do not count."""
        crash, rise, alone = 0.0, 0.0, {}
        for (_, coin), dollars in book.items():
            a, b, c = self.per_dollar(coin, 1 if dollars > 0 else -1, leverage)
            crash, rise = crash + a * abs(dollars), rise + b * abs(dollars)
            alone[coin] = alone.get(coin, 0.0) + c * abs(dollars)
        return crash, rise, alone


@dataclass(frozen=True)
class Funding:
    """The most that holding may cost, per year, for a trade that opens or enlarges."""
    long: float
    short: float

    def __post_init__(self) -> None:
        check(0 <= self.long < math.inf and 0 <= self.short < math.inf, "the cost of holding lies from zero on")


@dataclass(frozen=True)
class Limits:
    one_side: bool | None               # one side per coin: the strategy that is in keeps it
    one_strategy: bool | None           # the same, and another strategy does not come in on the same side either
    gross: float | None                 # of the account, long and short added up
    shorts: float | None
    funding: Funding | None
    shock: Shock | None
    change_usd: float | None            # a change of a position that is there, below this, or ...
    change_part: float | None           # ... below this part of the wanted position, is left
    order_usd: float | None             # the smallest order the exchange takes

    def __post_init__(self) -> None:
        for name in ("gross", "shorts", "change_usd", "change_part", "order_usd"):
            value = getattr(self, name)
            check(value is None or 0 <= value < math.inf, f"{name} lies from zero on")

    @property
    def on(self) -> tuple[str, ...]:
        return tuple(f.name for f in fields(self) if getattr(self, f.name) not in (None, False))


class Note(NamedTuple):
    strategy: str
    coin: str
    code: str
    wanted: float
    given: float


class Allowed(NamedTuple):
    book: dict[Key, float]              # dollars, below zero for a short
    notes: list[Note]


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


def allowed(limits: Limits, held: Mapping[Key, float], wanted: Mapping[Key, float], order: Sequence[str], *, equity: float, leverage: float,
            funding: Mapping[str, float | None]) -> Allowed:
    """What each strategy gets. `held` and `wanted` are dollars; a position that is held must be in `wanted`, with 0 to close it. `funding` is
    what a long pays per year; without a number nothing is opened in that coin.

    What becomes smaller goes first. Then the trades that open or enlarge, strategy by strategy in the fixed `order` and within a strategy
    in the order of `wanted`. A trade that would turn a position around closes it when the other side is not given."""
    check(set(held) <= set(wanted), "a position that is held is not in the wishes")
    check({strategy for strategy, _ in wanted} <= set(order), "a strategy is not in the fixed order")
    check(equity >= 0 and leverage > 0, "the account lies from zero on and the leverage above zero")
    book, notes, larger = {k: v for k, v in held.items() if v}, [], []

    def put(key: Key, dollars: float) -> None:
        book.pop(key, None)
        if dollars:
            book[key] = dollars

    def small(before: float, after: float) -> str | None:
        change = abs(after - before)
        if limits.order_usd is not None and after and change < limits.order_usd:
            return "below-smallest-order"
        if before and after and ((limits.change_usd is not None and change < limits.change_usd) or (limits.change_part is not None and change < limits.change_part * abs(after))):
            return "small-change"
        return None

    for key in sorted(wanted, key=lambda k: order.index(k[0])):
        before, want = held.get(key, 0.0), wanted[key]
        if want == before:
            continue
        if _sign(want) == _sign(before) and abs(want) > abs(before) or want and _sign(want) != _sign(before):
            larger.append(key)
            if _sign(want) == -_sign(before):
                put(key, 0.0)
        elif code := small(before, want):
            notes.append(Note(*key, code, want, before))
        else:
            put(key, want)

    # The side of a coin is taken by whoever was in it before this decision, also when that strategy leaves now.
    sides: dict[str, set[tuple[str, int]]] = {}
    for (strategy, coin), dollars in held.items():
        if dollars:
            sides.setdefault(coin, set()).add((strategy, _sign(dollars)))

    for key in larger:
        (strategy, coin), want = key, wanted[key]
        side, before = _sign(want), book.get(key, 0.0)

        def refuse(code: str) -> None:
            notes.append(Note(strategy, coin, code, want, before))

        if limits.one_strategy and any(other != strategy for other, _ in sides.get(coin, ())):
            refuse("coin-taken")
            continue
        if limits.one_side and any(other != strategy and theirs == -side for other, theirs in sides.get(coin, ())):
            refuse("blocked-opposite")
            continue
        if limits.funding:
            cost = funding.get(coin)
            if cost is None:
                refuse("funding-unknown")
                continue
            if side * cost > (limits.funding.long if side > 0 else limits.funding.short):
                refuse("funding-too-high")
                continue
        room, code = abs(want) - abs(before), None
        for name, free in _free(limits, book, coin, side, equity, leverage):
            if free < room:
                room, code = max(free, 0.0), name
        given = side * (abs(before) + room)
        if room <= 0:
            refuse(code)
            continue
        if why := small(before, given):
            refuse(code or why)
            continue
        put(key, given if code else want)
        sides.setdefault(coin, set()).add((strategy, side))
        if code:
            notes.append(Note(strategy, coin, code, want, given))
    return Allowed(book, notes)


def _free(limits: Limits, book: Mapping[Key, float], coin: str, side: int, equity: float, leverage: float) -> list[tuple[str, float]]:
    """How many dollars more each limit leaves on this side of this coin."""
    out = []
    if limits.gross is not None:
        out.append(("gross", limits.gross * equity - sum(map(abs, book.values()))))
    if limits.shorts is not None and side < 0:
        out.append(("shorts", limits.shorts * equity + sum(v for v in book.values() if v < 0)))
    if limits.shock:
        crash, rise, alone = limits.shock.losses(book, leverage)
        for loss, dollar in zip((crash, rise, alone.get(coin, 0.0)), limits.shock.per_dollar(coin, side, leverage)):
            if dollar > 0:
                out.append(("shock", (limits.shock.limit * equity - loss) / dollar))
    return out


@dataclass(frozen=True)
class Fall:
    """The brake on the fall of the account from its top: `room` from `on`, and the whole room again at `off`."""
    on: float
    off: float
    room: float

    def __post_init__(self) -> None:
        check(0 <= self.off < self.on and 0 <= self.room <= 1, "the brake goes off below where it goes on")

    def braking(self, before: bool, fall: float) -> bool:
        return fall >= self.on or before and fall > self.off
