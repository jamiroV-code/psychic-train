"""X10 and X2: many random lives with faults, each stopped at random moments and begun again. After every action the made-up exchange is looked at: does a position
stand without its stop for longer than ten seconds, other than when everything is being closed?"""
from __future__ import annotations

import os
import random

import pytest

from api.execution import core
from api.execution.core import Wait
from api.tests.execution.lives import PRICES, Died, Life, buys, place, sells
from api.tests.execution.made import rules

LIVES = int(os.environ.get("EXEC_LIVES", "60"))
FAULTS = {"send": ["lost", "dead", "refuse", "half", "nothing"], "cancel": ["filled"]}


class Watched(Life):
    """Counts how long a position is without a stop, without the time in which the exchange did not answer or the program was dead."""
    since = None
    worst = 0

    def _before(self, action):
        quiet = any(t > self.clock.now_ms for t in self.x.silent.values())
        if self.has_its_stops() or self.m is None or self.m.state.lock or quiet:
            self.since = None
        elif self.since is None:
            self.since = self.clock.now_ms
        else:
            self.worst = max(self.worst, self.clock.now_ms - self.since)
        emergency = [s for s in self.x.stops.values() if s.coin in self.x.at and self.x.at[s.coin][0]]
        for s in emergency:                                          # no stop can turn a position around
            assert s.buy is (self.x.at[s.coin][0] < 0) or not isinstance(action, Wait)
        super()._before(action)


def _a_life(path, owner, seed: int) -> Watched:
    rng = random.Random(seed)
    me = Watched(path, owner, rules(day_nothing_new=1.0, day_closes=1.0, closes_at_fall=1.0, floor_usd=100.0, strategies__trend_legs__orders_a_day=99, strategies__trend_legs__turnover_a_week=999.0,
                                    strategies__strong_weak__orders_a_day=99, strategies__strong_weak__turnover_a_week=999.0, strategies__trend_legs__wait_hours=0.0, strategies__strong_weak__wait_hours=0.0))
    me.x.slow = rng.choice([0.0, 0.0, 0.3, 0.9])
    for n in range(rng.randint(4, 10)):
        for call, kinds in FAULTS.items():
            me.x.faults[call] = [rng.choice(kinds) if rng.random() < 0.25 else "ok" for _ in range(6)]
        me.x.hide_for = rng.choice([None, None, None, 3_000, 10**12])
        if rng.random() < 0.15:
            me.x.silent = {rng.choice(["all", "order", "rows", "account", "send", "prices"]): me.clock.now_ms + rng.choice([2_000, 30_000, 120_000])}
        if rng.random() < 0.4:
            me.die_at = me.actions + rng.randint(1, 30)
        coin = rng.choice(["AAA", "BBB"])
        holds = me.m.held.owner(coin) if me.m.held.coins(coin) else None
        what = rng.random()
        if what < 0.35:
            price = me.x.price[coin].mark
            buy = rng.random() < 0.5
            out, order = buys(coin, str(rng.randint(1, 20) / 10 if coin == "AAA" else rng.randint(1, 12)), buy=buy, strategy=rng.choice(["trend_legs", "strong_weak"]), name=f"{n}a")
            stop = round(price * (0.9 if buy else 1.1), 2)
            order = order._replace(after=order.after._replace(stop=stop))
            me.again(place(out._replace(limit=repr(price * (1.02 if buy else 0.98)), stop=repr(stop)), order))
        elif what < 0.55 and holds and me.m.held.coins(coin) > 1 and (holds, coin) in me.m.held.memory.legs:
            had = float(me.m.held.coins(coin))
            goal = rng.choice([0.0, round(had / 2, 1)])
            out, order = sells(str(round(had - goal, 2)), str(goal), name=f"{n}b", coin=coin, strategy=holds, mind=me.m)
            me.again(place(out._replace(limit=repr(me.x.price[coin].mark * 0.93)), order))
        elif what < 0.75:
            me.x.move(coin, round(me.x.price[coin].mark * rng.choice([0.85, 0.95, 1.0, 1.05, 1.15]), 2))
            me.again(core.look)
        elif what < 0.8:
            me.x.somebody_else(coin, rng.choice(["1", "-1", "3"]))
            me.again(core.look)
        elif what < 0.85:
            me.x.lose_stops(coin)
            me.again(core.look)
        else:
            me.clock.wait(rng.choice([20.0, 4_000.0]))
            me.again(core.look)
    me.x.faults, me.x.hide_for, me.die_at = {}, None, None
    me.x.hidden.clear()
    me.x.silent.clear()
    me.start()
    if me.m.state.lock:
        me.run(core.close_all(me.m))
    me.again(core.look)
    return me


def test_many_lives(tmp_path, owner):
    locked, held = 0, 0
    for seed in range(LIVES):
        me = _a_life(tmp_path / f"{seed}", owner, seed)
        assert me.worst <= 10_000 + 3_000, (seed, me.worst)          # a round that was under way when the ten seconds ended, is finished
        me.same()
        if me.m.state.lock:
            locked += 1
            assert not any(n for n, _ in me.x.at.values()) and not me.x.stops, seed
        else:
            held += any(n for n, _ in me.x.at.values())
            assert me.has_its_stops(), seed
        assert not me.m.held.open, seed
        me.ledger.close()
    assert LIVES < 60 or locked > LIVES // 20 and held > LIVES // 10


@pytest.mark.parametrize("seed", range(3))
def test_a_life_is_the_same_every_time(tmp_path, owner, seed):
    a, b = (_a_life(tmp_path / f"{k}", owner, seed) for k in "ab")
    assert (a.x.log, a.clock.now_ms, a.m.held.size) == (b.x.log, b.clock.now_ms, b.m.held.size) and PRICES and Died
    a.ledger.close()
    b.ledger.close()
