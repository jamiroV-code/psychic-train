"""A life of the program against the made-up exchange: begun, stopped at any action, and begun again from its ledger."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from api.analytics.strategies.book import Ask as Wish, Order
from api.analytics.strategies.room import Leg
from api.execution import books, core, drive
from api.execution.core import Mind, Wait
from api.execution.decide import Out
from api.execution.fake_exchange import Clock, FakeExchange
from api.execution.ledger import Ledger
from api.execution.rules import RuleSet
from api.execution.state import refusal
from api.execution.types import New
from api.tests.execution.conftest import OTHER, Owner
from api.tests.execution.made import AT, rules

PRICES = {"AAA": 100.0, "BBB": 20.0, "BTC": 60_000.0, "ETH": 3_000.0, "BTC-spot": 60_000.0, "ETH-spot": 3_000.0}


class Died(BaseException):
    """The power went off."""


class Life:
    def __init__(self, path, owner: Owner, r: RuleSet | None = None, *, armed: bool = True, **how: Any) -> None:
        self.path, self.owner, self.rules = path, owner, r or rules(day_nothing_new=1.0, day_closes=1.0, closes_at_fall=1.0)
        self.clock = Clock(AT)
        self.x = FakeExchange(self.clock, PRICES, **how)
        self.actions, self.die_at, self.bare = 0, None, 0
        self.ledger, self.m = None, None
        self.start()
        if armed:
            self.command("approve_rules", target=OTHER)
            for s in self.rules.strategies:
                self.command("start_strategy", strategy=s)
            self.command("arm", target=OTHER, mode="dry_run")

    def start(self) -> None:
        if self.ledger is not None:
            self.ledger.close()
        self.ledger = Ledger(self.path)
        self.m = Mind(self.rules, self.x.fact)
        self.m.take(self.ledger.read())
        self.m.take(self.ledger.append(self.clock.now_ms, [New("started", {"commit": "x", "owner": OTHER})]))
        self.run(core.recover(self.m))

    def command(self, cmd: str, **fields: Any) -> None:
        c = self.owner.command(self.m.state, cmd, **fields)
        why = refusal(self.m.state, c)
        assert why is None, why
        self.m.take(self.ledger.append(self.clock.now_ms, [New("commanded", {"command": c.model_dump(), "refused": None})]))

    def _before(self, action: Any) -> None:
        self.actions += 1
        if self.die_at is not None and self.actions >= self.die_at:
            self.die_at = None
            raise Died
        if isinstance(action, Wait):
            self.seen()

    def seen(self) -> None:
        """Is a position without its stop?"""

    def run(self, flow) -> Any:
        return drive.run(drive.safely(self.m, flow), self.ledger, self.x, self.clock, before=self._before)

    def again(self, flow: Callable[[Mind], Any]) -> Any:
        """Does it, and begins again when it died on the way."""
        try:
            return self.run(flow(self.m))
        except Died:
            self.clock.wait(3.0)
            self.start()
            return None

    def same(self) -> None:
        """The ledger alone gives the same mind, and the exchange shows what it says."""
        alone = Mind(self.rules, self.x.fact)
        alone.take(self.ledger.read())
        assert (alone.held, alone.state, alone.brakes) == (self.m.held, self.m.state, self.m.brakes)
        for coin in PRICES:
            there = self.x.at.get(coin, (0, 0.0))[0]
            assert self.m.held.coins(coin) == there, coin
        want = self.m.held.expected({c: p.mark for c, p in self.x.price.items()})
        assert abs(want["perps_usd"] - self.x.equity()) < 0.01 and abs(want["spot_usd"] - self.x.spot_usd) < 0.01

    def has_its_stops(self) -> bool:
        for coin, (n, _) in self.x.at.items():
            if n and not any(s.coin == coin and abs(float(s.size) - abs(float(n))) < 1e-9 and s.buy is (n < 0) for s in self.x.stops.values()):
                return False
        return True


def buys(coin: str = "AAA", size: str = "2", *, stop: float | None = None, strategy: str = "trend_legs", buy: bool = True, name: str = "1") -> tuple[Out, Order]:
    p = PRICES[coin]
    side = 1 if buy else -1
    stop = stop if stop is not None else p * (1 - 0.1 * side)
    leg = Leg(side, 0.5, 1.0, 1.0, stop, AT - 86_400_000, p)
    out = Out(name.rjust(32, "0"), strategy, coin, "perp", "open", 0, buy, size, repr(p * (1 + 0.02 * side)), repr(stop), False)
    return out, Order((strategy, coin), Wish(dollars=side * float(size) * p, stop=stop), 0.0, None, leg)


def sells(size: str, goal: str, *, name: str = "2", coin: str = "AAA", strategy: str = "trend_legs", mind: Mind | None = None) -> tuple[Out, Order]:
    """Makes a long smaller, from `size` and `goal` in coins; to nothing closes it."""
    leg = mind.held.memory.legs[strategy, coin]
    had = float(mind.held.size[strategy, coin])
    after = None if not float(goal) else leg._replace(share=leg.share * float(goal) / had)
    out = Out(name.rjust(32, "0"), strategy, coin, "perp", "close" if after is None else "reduce", 0, False, size, repr(PRICES[coin] * 0.92), None if after is None else repr(leg.stop), True)
    return out, Order((strategy, coin), Wish(size=float(goal) if after else None, stop=leg.stop if after else None), had, leg, after)


def place(out: Out, order: Order) -> Callable[[Mind], Any]:
    return lambda m: core.place(m, out, order, reason="test")


def folded(ledger: Ledger) -> books.Held:
    return books.fold(ledger.read())
