"""What is held, by whom, and what it earned: worked out from the events alone. Pure.

What a strategy remembers changes only through the same `settled` that the replay uses, when an order has its end or a stop was hit, and through the
best close of a decision. Coins are exact decimals, so that a position that was sold again is nothing and not almost nothing."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import Any

from api.analytics.strategies.book import NOTHING, Ask, Memory, Order, settled
from api.analytics.strategies.room import Leg
from api.analytics.strategies.spot_season import Spot
from api.execution.brakes import MICRO, micro
from api.execution.types import Event

Key = tuple[str, str]
ZERO = Decimal(0)
REMEMBERS = 5_000                                                    # names of rows of the exchange, so that none counts twice


@dataclass(frozen=True)
class Held:
    size: Mapping[Key, Decimal] = field(default_factory=dict)        # perpetuals, below zero for a short
    entry: Mapping[Key, float] = field(default_factory=dict)
    earned: Mapping[str, int] = field(default_factory=dict)          # per strategy, closed results with fees and funding, in millionths
    memory: Memory = NOTHING
    spot: Mapping[str, Spot] = field(default_factory=dict)
    cash: int | None = None                                          # of the perpetuals, without open results; None before the first look
    spot_cash: int = 0
    open: Mapping[str, dict[str, Any]] = field(default_factory=dict)                                # orders without an end: what was sent, and `filled`
    guessed: Mapping[str, tuple[Decimal, float]] = field(default_factory=dict)                      # orders of which a fill was only inferred: coins and the price we took
    stops: Mapping[str, dict[str, Any]] = field(default_factory=dict)
    newest_ms: int = 0                                               # of a row of the exchange

    def owner(self, coin: str) -> str | None:
        return next((s for (s, c), n in self.size.items() if c == coin and n), None) or next((b["strategy"] for b in self.open.values() if b["coin"] == coin and b["market"] == "perp"), None)

    def coins(self, coin: str) -> Decimal:
        return sum((n for (_, c), n in self.size.items() if c == coin), ZERO)

    def open_result(self, marks: Mapping[str, float]) -> dict[str, float]:
        out: dict[str, float] = {}
        for (s, c), n in self.size.items():
            if n:
                out[s] = out.get(s, 0.0) + float(n) * (marks[c] - self.entry[s, c])
        return out

    def results(self, marks: Mapping[str, float]) -> dict[str, float]:
        """Per strategy in dollars, closed and open together."""
        now = self.open_result(marks)
        return {s: self.earned.get(s, 0) / MICRO + now.get(s, 0.0) for s in {*self.earned, *now}}

    def expected(self, marks: Mapping[str, float]) -> dict[str, float]:
        """What the exchange should show (`firewall.unexplained`)."""
        if self.cash is None:
            return {}
        return {c: float(self.coins(c)) for c in {c for (_, c), n in self.size.items() if n}} | {f"{c}-spot": s.amount for c, s in self.spot.items() if s.amount} | {
            "perps_usd": self.cash / MICRO + sum(self.open_result(marks).values()), "spot_usd": self.spot_cash / MICRO}


def _leg(body: dict[str, Any] | None) -> Leg | None:
    return None if body is None else Leg(**body)


def _filled(h: Held, e: Event) -> Held:
    b = e.body
    q, price, key = Decimal(b["size"]), float(b["price"]), (b["strategy"], b["coin"])
    order = h.open.get(b["order"]) if b["order"] else None
    if order is not None:
        h = replace(h, open=dict(h.open) | {b["order"]: order | {"filled": order["filled"] + q}})
    if b["by"] == "inferred":
        h = replace(h, guessed=dict(h.guessed) | {b["order"]: (q, price)})
    fee = b["fee_micro"]
    if b["market"] == "spot":
        old = h.spot.get(b["coin"], Spot(0.0, 0.0))
        amount = float(Decimal(repr(old.amount)) + q)
        keep = order["keep"] if order and order["keep"] is not None else 0.0
        return replace(h, spot=dict(h.spot) | {b["coin"]: Spot(amount, max(old.kept, keep * amount))}, spot_cash=h.spot_cash - micro(float(q) * price) - fee,
                       earned=dict(h.earned) | {b["strategy"]: h.earned.get(b["strategy"], 0) - fee})
    had, entry, gain = h.size.get(key, ZERO), h.entry.get(key, 0.0), 0
    if had * q >= 0:
        entry = (abs(float(had)) * entry + abs(float(q)) * price) / abs(float(had + q))
    else:
        gain = micro(float(min(abs(q), abs(had))) * (price - entry) * (1 if had > 0 else -1))
        entry = price if abs(q) > abs(had) else entry
    now = had + q
    h = replace(h, size=dict(h.size) | {key: now}, entry=dict(h.entry) | {key: entry}, cash=None if h.cash is None else h.cash + gain - fee,
                earned=dict(h.earned) | {b["strategy"]: h.earned.get(b["strategy"], 0) + gain - fee})
    if b["by"] in ("stop", "exchange") and not now:                  # nobody asked for it: the leg is gone, and its side is remembered
        h = replace(h, memory=settled(h.memory, key, None, goal=None, held=0.0, was_there=True))
    return h


def _priced(h: Held, b: dict[str, Any]) -> Held:
    """The real price of a fill that was booked at the mark."""
    q, took = h.guessed[b["order"]]
    key, size = (b["strategy"], b["coin"]), h.size.get((b["strategy"], b["coin"]), ZERO)
    worse = micro(float(q) * (float(b["price"]) - took))             # dollars paid more, or got less
    h = replace(h, guessed={k: v for k, v in h.guessed.items() if k != b["order"]})
    if size * q > 0:                                                 # it opened: the entry was another one
        h, worse = replace(h, entry=dict(h.entry) | {key: h.entry[key] + worse / MICRO / float(size)}), 0
    cost = worse + b["fee_micro"]
    return replace(h, cash=None if h.cash is None else h.cash - cost, earned=dict(h.earned) | {b["strategy"]: h.earned.get(b["strategy"], 0) - cost})


def _answered(h: Held, b: dict[str, Any]) -> Held:
    o = h.open.get(b["order"])
    if o is None:
        return h
    h = replace(h, open={k: v for k, v in h.open.items() if k != b["order"]})
    if o["market"] == "spot":
        return h
    key = (o["strategy"], o["coin"])
    held = float(h.size.get(key, ZERO))
    knows = [x["side"] for x in (o["before"], o["after"]) if x] + [leg.side for k, leg in h.memory.legs.items() if k == key]
    if held and not any(side * held > 0 for side in knows):          # a position of nobody: no strategy remembers it, and it is being closed
        return replace(h, memory=Memory({k: leg for k, leg in h.memory.legs.items() if k != key}, h.memory.last))
    order = Order(key, Ask(), o["had"], _leg(o["before"]), _leg(o["after"]))
    return replace(h, memory=settled(h.memory, key, order, goal=o["goal"], held=held, was_there=bool(o["filled"])))


def apply(h: Held, e: Event) -> Held:
    b = e.body
    match e.kind:
        case "sent":
            return replace(h, open=dict(h.open) | {b["id"]: b | {"filled": ZERO, "t_ms": e.t_ms}})
        case "answered":
            return _answered(h, b)
        case "filled":
            return _filled(h, e)
        case "priced" if b["order"] in h.guessed:
            return _priced(h, b)
        case "stop_sent":
            return replace(h, stops=dict(h.stops) | {b["id"]: b | {"there": False}})
        case "stop_there" if b["id"] in h.stops:
            return replace(h, stops=dict(h.stops) | {b["id"]: h.stops[b["id"]] | {"there": True}})
        case "stop_gone":
            return replace(h, stops={k: v for k, v in h.stops.items() if k != b["id"]})
        case "funded":
            return replace(h, cash=None if h.cash is None else h.cash + b["usd_micro"], earned=dict(h.earned) | {b["strategy"]: h.earned.get(b["strategy"], 0) + b["usd_micro"]})
        case "moved":
            return replace(h, cash=None if h.cash is None else h.cash + b["usd_micro"])
        case "counted":
            return replace(h, cash=b["perps_micro"], spot_cash=b["spot_micro"])
        case "made":
            legs = {k: leg._replace(best=b["best"].get("/".join(k), leg.best)) for k, leg in h.memory.legs.items()}
            return replace(h, memory=Memory(legs, h.memory.last))
    return h


def fold(events: Iterable[Event], h: Held | None = None) -> Held:
    h = h or Held()
    for e in events:
        h = apply(h, e)
    return h
