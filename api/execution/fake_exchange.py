"""A made-up exchange that misbehaves on request. It keeps one position per coin, as the real one does, whoever ordered it; its stops have a fixed size,
do not shrink with the position, and can only make smaller. Nothing in it reaches a network."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import replace
from decimal import Decimal
from typing import Any

from api.execution.decide import Out
from api.execution.exchange import Found, NoAnswer, Refused, Row, StopOrder
from api.execution.inputs import Fact
from api.execution.world import Account, Position, Price, Resting

ZERO = Decimal(0)


class Clock:
    """Time that only goes on when somebody waits or asks."""

    def __init__(self, now_ms: int) -> None:
        self.now_ms = now_ms

    def wait(self, seconds: float) -> None:
        self.now_ms += round(seconds * 1000)

    def together(self, calls: Sequence[Callable[[], Any]]) -> list[Any]:
        """All of them begin now; it takes as long as the slowest."""
        began, ends, out = self.now_ms, [], []
        for call in calls:
            self.now_ms = began
            out.append(call())
            ends.append(self.now_ms)
        self.now_ms = max(ends)
        return out


class FakeExchange:
    """`faults`: what goes wrong next, by the name of the call: `lost` (done, no answer), `dead` (not done, no answer), `refuse`, `half`, `nothing` (an immediate
    order finds nobody), `filled` (a cancel that came too late). `silent`: calls without an answer until a moment. `hidden`: an order whose name is not known until a moment."""

    def __init__(self, clock: Clock, prices: dict[str, float], *, usd: float = 1000.0, spot_usd: float = 500.0, fee: float = 0.00045, size_decimals: int = 2) -> None:
        self.clock, self.fee, self.slow = clock, fee, 0.0
        self.price = {n: Price(p, None if n.endswith("-spot") else p, p, p, clock.now_ms) for n, p in prices.items()}
        self.fact = {n: Fact(size_decimals=size_decimals, leverage=((0, 10.0),)) for n in prices}
        self.cash, self.spot_usd = usd, spot_usd
        self.at: dict[str, tuple[Decimal, float]] = {}
        self.spot: dict[str, Decimal] = {}
        self.stops: dict[str, StopOrder] = {}
        self.known: dict[str, Found] = {}
        self.hidden: dict[str, int] = {}
        self.log: list[Row] = []
        self.faults: dict[str, list[str]] = {}
        self.silent: dict[str, int] = {}
        self.hide_for: int | None = None
        self.calls: Counter[str] = Counter()
        self.sent: list[Out | StopOrder] = []
        self.watch: Callable[[], None] = lambda: None

    # ---- what a test does to it

    def move(self, name: str, to: float, **change: float | None) -> None:
        """The price goes there, and the stops that it passes are filled."""
        oracle = None if name.endswith("-spot") else to
        self.price[name] = replace(Price(to, oracle, to, to, self.clock.now_ms), **change)
        for s in [s for s in self.stops.values() if s.coin == name]:
            if s.id in self.stops and (to >= float(s.trigger) if s.buy else to <= float(s.trigger)):
                del self.stops[s.id]
                size = self._reducing(s.coin, s.buy, Decimal(s.size))
                self.known[s.id] = Found("done", str(size))
                if size:
                    self._fill(s.coin, size if s.buy else -size, to, s.id)

    def fund(self, coin: str, usd: float) -> None:
        self.cash += usd
        self.log.append(Row(f"p{len(self.log)}", "funding", self.clock.now_ms, coin, "perp", None, "0", "0", usd))

    def put_in(self, usd: float) -> None:
        self.cash += usd
        self.log.append(Row(f"m{len(self.log)}", "moved", self.clock.now_ms, "", "perp", None, "0", "0", usd))

    def somebody_else(self, coin: str, size: str) -> None:
        self._fill(coin, Decimal(size), self.price[coin].mark, None)

    def lose_stops(self, coin: str) -> None:
        self.stops = {k: s for k, s in self.stops.items() if s.coin != coin}

    def equity(self) -> float:
        return self.cash + sum(float(n) * (self.price[c].mark - e) for c, (n, e) in self.at.items())

    # ---- what the program asks

    def _asked(self, call: str) -> str | None:
        self.calls[call] += 1
        self.clock.wait(self.slow)
        if self.silent.get(call, self.silent.get("all", 0)) > self.clock.now_ms:
            self.clock.wait(max((2.0 if call == "send" else 1.0) - self.slow, 0.0))
            raise NoAnswer(call)
        return self.faults[call].pop(0) if self.faults.get(call) else None

    def facts(self) -> dict[str, Fact]:
        self._asked("facts")
        return dict(self.fact)

    def prices(self) -> dict[str, Price]:
        self._asked("prices")
        return {n: replace(p, t_ms=self.clock.now_ms) for n, p in self.price.items()}

    def account(self) -> Account:
        self._asked("account")
        return Account(self.clock.now_ms, self.equity(), self.spot_usd, True, {c: Position(float(n), e) for c, (n, e) in self.at.items() if n},
                       {c: float(n) for c, n in self.spot.items() if n}, tuple(Resting(s.id, s.coin, s.buy, s.size, s.trigger) for s in self.stops.values()))

    def order(self, id: str) -> Found:
        self._asked("order")
        if self.hidden.get(id, 0) > self.clock.now_ms:
            return Found("unknown", "0")
        return self.known.get(id, Found("unknown", "0"))

    def rows(self, since_ms: int) -> list[Row]:
        self._asked("rows")
        return [r for r in self.log if r.t_ms >= since_ms and not (r.order and self.hidden.get(r.order, 0) > self.clock.now_ms)]

    def send(self, order: Out | StopOrder) -> None:
        fault = self._asked("send")
        if fault == "dead":
            self.clock.wait(2.0)
            raise NoAnswer("send")
        if order.id in self.known:
            raise Refused("same-name")
        if fault == "refuse":
            self.known[order.id] = Found("refused", "0")
            raise Refused("rejected")
        self.sent.append(order)
        if self.hide_for is not None:
            self.hidden[order.id] = self.clock.now_ms + self.hide_for
        if isinstance(order, StopOrder):
            self.stops[order.id], self.known[order.id] = order, Found("open", "0")
            self.move(order.coin, self.price[order.coin].mark)       # one that is passed already goes off at once
        else:
            self._trade(order, fault)
        if fault == "lost":
            self.clock.wait(2.0)
            raise NoAnswer("send")

    def cancel(self, id: str) -> str:
        fault = self._asked("cancel")
        if fault == "filled" and id in self.stops:
            s = self.stops[id]
            self.move(s.coin, float(s.trigger))
        return "gone" if self.stops.pop(id, None) is not None or self.known.get(id, Found("unknown", "0")).filled == "0" else "filled"

    def _trade(self, o: Out, fault: str | None) -> None:
        name = f"{o.coin}-spot" if o.market == "spot" else o.coin
        size, p = Decimal(o.size), self.price[name].mark
        if o.reduce_only:
            size = self._reducing(o.coin, o.buy, size)
        if fault == "half":
            size = (size / 2).quantize(Decimal(1).scaleb(-self.fact[name].size_decimals))
        if fault == "nothing" or (p > float(o.limit) if o.buy else p < float(o.limit)):
            size = ZERO
        self.known[o.id] = Found("done", str(size))
        if size and o.market == "spot":
            fee = float(size) * p * self.fee
            q = size if o.buy else -size
            self.spot[o.coin] = self.spot.get(o.coin, ZERO) + q
            self.spot_usd -= float(q) * p + fee
            self.log.append(Row(f"f{len(self.log)}", "fill", self.clock.now_ms, o.coin, "spot", o.id, str(q), repr(p), fee))
        elif size:
            self._fill(o.coin, size if o.buy else -size, p, o.id)

    def _reducing(self, coin: str, buy: bool, size: Decimal) -> Decimal:
        there = self.at.get(coin, (ZERO, 0.0))[0]
        return min(size, abs(there)) if there and (there < 0) is buy else ZERO

    def _fill(self, coin: str, q: Decimal, p: float, order: str | None) -> None:
        had, entry = self.at.get(coin, (ZERO, 0.0))
        fee = abs(float(q)) * p * self.fee
        if had * q >= 0:
            entry = (abs(float(had)) * entry + abs(float(q)) * p) / abs(float(had + q))
        else:
            self.cash += float(min(abs(q), abs(had))) * (p - entry) * (1 if had > 0 else -1)
            entry = p if abs(q) > abs(had) else entry
        self.cash -= fee
        self.at[coin] = (had + q, entry)
        self.log.append(Row(f"f{len(self.log)}", "fill", self.clock.now_ms, coin, "perp", order, str(q), repr(p), fee))
        self.watch()
