"""One decision: the exact inputs go in, orders with a name of their own come out. Pure: the same inputs give the same bytes, on every day and machine.

What the strategies want is worked out by the functions of the replay (`api.analytics.strategies.book`). This module turns it into what the exchange
takes: a size that is cut off to its step, the worst price that is accepted, and a stop. It makes nothing larger than the strategies said."""
from __future__ import annotations

from typing import Any, Literal, NamedTuple

from api.analytics.strategies import book as books
from api.analytics.strategies.book import SPOT
from api.analytics.strategies.book_rules import Note
from api.analytics.strategies.rules import yearly
from api.analytics.strategies.spot_season import Spot
from api.execution import canonical, ticks
from api.execution.inputs import Inputs, rates

Purpose = Literal["open", "enlarge", "reduce", "close"]
SAME = 1e-9
FEES = 0.001                                                         # more than the exchange asks for one spot purchase


class Out(NamedTuple):
    """One order. It is filled at once as far as it can be and the rest falls away; it never rests. Numbers as text, as they go to the exchange."""
    id: str
    strategy: str
    coin: str
    market: Literal["perp", "spot"]
    purpose: Purpose
    part: int                                                        # 1 waits until 0 of the same coin is confirmed
    buy: bool
    size: str
    limit: str
    stop: str | None
    reduce_only: bool


class Decided(NamedTuple):
    day_ms: int
    inputs_sha256: str
    orders: tuple[Out, ...]
    notes: tuple[Note, ...]                                          # what was not done, or smaller, and why
    tell: tuple[tuple[str, str], ...]                                # (coin, code): something for the owner to know
    memory: books.Memory                                             # with the newest best close; the rest only changes by what is filled
    wanted: tuple[books.Order, ...]                                  # before rounding: what `settled` needs

    def body(self) -> dict[str, Any]:
        """What the ledger keeps of it."""
        return {"day_ms": self.day_ms, "inputs_sha256": self.inputs_sha256, "orders": [o._asdict() for o in self.orders], "notes": [n._asdict() for n in self.notes],
                "tell": [list(t) for t in self.tell]}


def strategies_want(i: Inputs) -> books.Decision:
    """The decider of the replay, with what this program knows."""
    return books.decide(i.rules.book(), i.seen(), i.memory, i.held, i.equity, braking=i.braking, paused=i.paused)


def decide(i: Inputs) -> Decided:
    sha = canonical.sha256(i.raw())
    got, orders, notes = strategies_want(i), [], []
    for o in got.orders:
        made, left = _perp(i, sha, o)
        orders += made
        notes += left
    spot, spot_notes = _spot(i, sha)
    first = {"close": 0, "reduce": 1, "open": 2, "enlarge": 2}       # what makes room goes before what takes it
    orders = sorted((*orders, *spot), key=lambda o: (first[o.purpose], i.rules.order.index(o.strategy) if o.strategy in i.rules.order else 99, o.coin, o.part))
    return Decided(i.day_ms, sha, tuple(orders), (*got.notes, *notes, *spot_notes), _tell(i), got.memory, got.orders)


def _id(sha: str, *what: Any) -> str:
    """128 bits. The same decision gives the same names, so sending it twice does nothing."""
    return canonical.digest([sha, *what])[:32]


def _perp(i: Inputs, sha: str, o: books.Order) -> tuple[list[Out], list[Note]]:
    (strategy, coin), x = o.key, i.coins[o.key[1]]
    goal = 0.0 if o.after is None else o.ask.size if o.ask.size is not None else o.ask.dollars / x.mark
    if o.had * goal < 0:                                             # to the other side: out first, and in only when that is confirmed
        steps = [("close", 0, -o.had, None), ("open", 1, goal, o.ask.stop)]
    elif not goal:
        steps = [("close", 0, -o.had, None)]
    elif not o.had:
        steps = [("open", 0, goal, o.ask.stop)]
    else:
        steps = [("enlarge" if abs(goal) > abs(o.had) else "reduce", 0, goal - o.had, o.ask.stop)]
    out, notes = [], []
    for purpose, part, change, stop in steps:
        larger, signed = purpose in ("open", "enlarge"), i.rules.strategies[strategy].largest * i.rules.perps_usd
        size = ticks.cut_size(change, x.fact.size_decimals) if larger else ticks.part_of(change, o.had, x.fact.size_decimals)
        value = float(size) * x.mark
        limit = _worst(change > 0, x.mark, i.rules.band_open if larger else i.rules.band_close, x.fact.size_decimals, "perp")
        at = None if stop is None else _stop(stop, goal > 0, x.fact.size_decimals)
        why = None
        if not size:                                                 # the exchange reads a size of 0 as "close everything"
            why = "size-zero"
        elif larger and value < i.rules.limits.order_usd:
            why = "below-smallest-order"
        elif larger and abs(goal) * x.mark > signed * (1 + SAME):
            why = "larger-than-signed"
        elif larger and x.fact.passive_only:
            why = "only-passive-orders"
        elif larger and (x.fact.leaving_ms is not None or x.fact.third_party):
            why = "leaves-the-exchange"
        elif larger and stop is not None and (o.ask.past_its_stop(x.mark) or (float(at) - x.mark) * goal >= 0):
            why = "opened-past-its-stop"                             # the price of now is there already
        elif larger and (float(limit) - x.mark) * change <= 0 or not float(limit) or at is not None and not float(at):
            why = "no-valid-tick"                                    # the steps of this coin are wider than the band
        if why:
            notes.append(Note(strategy, coin, why, change * x.mark, 0.0))
            break                                                    # and then not the other half of a turn either
        out.append(Out(_id(sha, strategy, coin, purpose, part), strategy, coin, "perp", purpose, part, change > 0, ticks.text(size),
                       limit, at, not larger))
    return out, notes


def _worst(buy: bool, mark: float, band: float, size_decimals: int, market: str) -> str:
    """The worst price that is taken, on a step of the exchange and inside the band."""
    edge = ticks.exact(mark) * (1 + ticks.exact(band) * (1 if buy else -1))
    return ticks.text((ticks.floor_price if buy else ticks.ceil_price)(edge, size_decimals, market))


def _stop(stop: float, long: bool, size_decimals: int) -> str:
    """On the step that lies nearer to the entry: it never loses more than was tested."""
    return ticks.text((ticks.ceil_price if long else ticks.floor_price)(ticks.exact(stop), size_decimals))


def _spot(i: Inputs, sha: str) -> tuple[list[Out], tuple[Note, ...]]:
    rules = i.rules
    if SPOT not in rules.strategies:
        return [], ()
    cash = min(i.spot_cash, max(0.0, rules.spot_usd * rules.strategies[SPOT].share - sum(s.amount * s.mark for s in i.spot.values())))       # never more than was signed, gains included
    asks, notes = books.decide_spot(rules.book(), i.seen(), {c: Spot(s.amount, s.kept) for c, s in i.spot.items()}, cash, i.spot_equity)
    out, left = [], list(notes)
    bill = sum(max(ask.size - i.spot[c].amount, 0.0) * i.spot[c].mark for c, ask in asks.items()) * (1 + rules.band_open + FEES)
    part = min(1.0, cash / bill) if bill else 1.0                    # all of it payable at the worst price of now: else the last purchase does not go
    for coin, ask in sorted(asks.items()):
        x, change = i.spot[coin], ask.size - i.spot[coin].amount
        buy = change > 0
        change *= part if buy else 1.0
        size = ticks.cut_size(change, x.fact.size_decimals)          # also of a sale: what is never sold stays whole
        why = "paused" if buy and SPOT in i.paused else "size-zero" if not size else "below-smallest-order" if float(size) * x.mark < rules.limits.order_usd else (
            "larger-than-signed" if buy and (x.amount + float(size)) * x.mark > rules.strategies[SPOT].largest * rules.spot_usd * (1 + SAME) else None)
        limit = _worst(buy, x.mark, rules.band_open if buy else rules.band_close, x.fact.size_decimals, "spot")
        if not why and (not float(limit) or buy and float(limit) <= x.mark):
            why = "no-valid-tick"
        if not why and buy and (x.fact.passive_only or x.fact.leaving_ms is not None or x.fact.third_party):
            why = "only-passive-orders" if x.fact.passive_only else "leaves-the-exchange"
        if why:
            left.append(Note(SPOT, coin, why, change * x.mark, 0.0))
            continue
        purpose = "close" if not ask.size else "open" if not x.amount else "enlarge" if buy else "reduce"
        out.append(Out(_id(sha, SPOT, coin, purpose, 0), SPOT, coin, "spot", purpose, 0, buy, ticks.text(size),
                       limit, None, False))
    return out, tuple(left)


def _tell(i: Inputs) -> tuple[tuple[str, str], ...]:
    """Of the coins that are held: what the owner should know, and what the program does not do by itself."""
    out = []
    for leg in i.legs:
        x = i.coins.get(leg.coin)
        if x is None or not leg.held:
            continue
        if x.fact.leaving_ms is not None:
            out.append((leg.coin, "leaves-the-exchange"))
        elif not x.fact.leverage or not x.fact.leverage[-1][1] > i.rules.selection.leverage_above:
            out.append((leg.coin, "largest-leverage-lowered"))
        cost = yearly(rates(x.rate), i.rules.funding_hours)
        if leg.side < 0 and cost is not None and -cost > i.rules.limits.funding.short:
            out.append((leg.coin, "short-pays-too-much"))
    return tuple(sorted(set(out)))
