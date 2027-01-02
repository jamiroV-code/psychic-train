"""One account in whole micro-dollars (Step 5 spec (d3) and (d4)).

Every amount is rounded once, when it is booked. Prices are always reference prices (the open of a bar, a liquidation price):
what a fill costs above or below that stands in `slippage` and `fee` and nowhere else. So the profit on the price is what the
position would have made without any cost, and price + funding + costs is the change of the account, to the micro-dollar.

Next to the ledger stands the state of the account in decimals: free cash, and per position its size, average entry and own
margin. `check` holds the two against each other."""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import NamedTuple

KINDS = ("price", "funding_hl", "funding_fallback", "fee", "slippage", "liquidation_penalty", "bankruptcy_credit")
FUNDING, COSTS = KINDS[1:3], KINDS[3:]
MICRO = 1_000_000


class LedgerError(RuntimeError):
    """The state of the account and the ledger tell a different story: a fault in the engine, never in the data."""


class Entry(NamedTuple):
    t_ms: int
    leg: str
    kind: str
    micro: int


class Position:
    """`size` is signed. `entry` is the average reference price, `margin` this position's own money."""
    __slots__ = ("size", "entry", "margin")

    def __init__(self) -> None:
        self.size = self.entry = self.margin = 0.0

    def equity(self, price: float) -> float:
        return self.margin + self.size * (price - self.entry)


class Account:
    def __init__(self, equity: float) -> None:
        self.start = round(equity * MICRO)
        self.cash = self.start / MICRO
        self.positions: dict[str, Position] = {}
        self.entries: list[Entry] = []
        self.counts: Counter[str] = Counter()
        self.opened: dict[str, int] = {}                             # when the position of now, or the last one, was opened
        self.liquidated: list[int] = []
        self._booked = 0

    # --- what happens ---------------------------------------------------------------------------------------------------

    def fill(self, t_ms: int, leg: str, change: float, price: float, *, leverage: float, fee: float, slip: float) -> float:
        """Trade `change` at the reference `price`; `fee` and `slip` are shares of the notional. Gives what was traded:
        an opening that asks more margin than there is cash becomes smaller and is counted."""
        held = self.positions.setdefault(leg, Position())
        if held.size and (held.size > 0) != (change > 0) and abs(change) > abs(held.size):          # turn: close, then open
            closed = self.fill(t_ms, leg, -held.size, price, leverage=leverage, fee=fee, slip=slip)
            return closed + self.fill(t_ms, leg, change - closed, price, leverage=leverage, fee=fee, slip=slip)
        opening = not held.size or (held.size > 0) == (change > 0)
        if opening and abs(change) * price / leverage > self.cash * (1 + 1e-9):      # several legs may use all of it, but for a rounding
            change = (1 if change > 0 else -1) * max(self.cash, 0.0) * leverage / price
            self.counts["margin-capped"] += 1
        if not change:
            return 0.0
        self._pay(t_ms, leg, held, change, price, fee, slip)
        if opening:
            if not held.size:
                self.opened[leg] = t_ms
            size = held.size + change
            held.entry = (abs(held.size) * held.entry + abs(change) * price) / abs(size)
            held.margin += abs(change) * price / leverage
            self.cash -= abs(change) * price / leverage
            held.size = size
        elif change == -held.size:
            self.cash += held.equity(price)
            self.positions[leg] = Position()
        else:
            part = abs(change) / abs(held.size)
            self.cash += part * held.margin - change * (price - held.entry)
            held.margin *= 1 - part
            held.size += change
        return change

    def size(self, leg: str) -> float:
        held = self.positions.get(leg)
        return held.size if held is not None else 0.0

    def fund(self, t_ms: int, leg: str, price: float, rate: float, *, fallback: bool = False) -> None:
        """The payment at the end of an hour, for the position held over it. A long pays when `rate` is above zero."""
        held = self.positions.get(leg)
        if held is None or not held.size:
            return
        amount = -held.size * price * rate
        held.margin += amount
        self._book(t_ms, leg, FUNDING[fallback], amount)

    def mark(self, t_ms: int, leg: str, before: float, after: float) -> None:
        """The reference price went from `before` to `after` with the position as it is now."""
        held = self.positions.get(leg)
        if held is not None and held.size:
            self._book(t_ms, leg, "price", held.size * (after - before))

    def liquidate(self, t_ms: int, leg: str, price: float, *, fee: float, slip: float, keep_rest: bool = False) -> None:
        """The exchange closes the position at `price`; the way to that price is booked by `mark`. A loss never goes past the
        margin of this position: what is missing is booked as a credit. What is left is lost, unless `keep_rest`."""
        held = self.positions[leg]
        self._pay(t_ms, leg, held, -held.size, price, fee, slip)
        left = held.equity(price)
        if left < 0:
            self._book(t_ms, leg, "bankruptcy_credit", -left)
            self.counts["beyond-bankruptcy"] += 1
        elif keep_rest:
            self.cash += left
        else:
            self._book(t_ms, leg, "liquidation_penalty", -left)
        self.counts["liquidations"] += 1
        self.liquidated.append(t_ms)
        self.positions[leg] = Position()

    def _pay(self, t_ms: int, leg: str, held: Position, change: float, price: float, fee: float, slip: float) -> None:
        paid = price * (1 + slip if change > 0 else 1 - slip)
        for kind, cost in (("fee", abs(change) * paid * fee), ("slippage", abs(change) * price * slip)):
            held.margin -= cost
            self._book(t_ms, leg, kind, -cost)

    def _book(self, t_ms: int, leg: str, kind: str, usd: float) -> None:
        micro = round(usd * MICRO)
        self.entries.append(Entry(t_ms, leg, kind, micro))
        self._booked += micro

    # --- what it is worth -----------------------------------------------------------------------------------------------

    @property
    def booked(self) -> int:
        """The account in micro-dollars, by the ledger."""
        return self.start + self._booked

    def equity(self, prices: Mapping[str, float]) -> float:
        """The account in dollars, by its state."""
        return self.cash + sum(p.equity(prices[leg]) for leg, p in self.positions.items() if p.size)

    def check(self, prices: Mapping[str, float]) -> None:
        """At most one micro-dollar apart per entry: that is what rounding can explain."""
        apart = abs(self.equity(prices) * MICRO - self.booked)
        if not apart <= max(1, len(self.entries)):
            raise LedgerError(f"the account and its ledger are {apart / MICRO} dollars apart after {len(self.entries)} entries")

    def totals(self, leg: str | None = None) -> dict[str, int]:
        """Micro-dollars per kind, of one leg or of all."""
        out = dict.fromkeys(KINDS, 0)
        for e in self.entries:
            if leg is None or e.leg == leg:
                out[e.kind] += e.micro
        return out
