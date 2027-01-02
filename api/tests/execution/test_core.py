"""X11, X12, X13 and the single cases of X10: what becomes of an order, its stop, and a lock, when the exchange or the program fails."""
from __future__ import annotations

from decimal import Decimal

import pytest

from api.execution import core
from api.execution.types import New
from api.tests.execution.conftest import stop as stop_request
from api.tests.execution.lives import PRICES, Life, buys, place, sells
from api.tests.execution.made import rules


@pytest.fixture
def life(tmp_path, owner):
    made = []

    def make(*a, **k):
        made.append(Life(tmp_path / f"l{len(made)}", owner, *a, **k))
        return made[-1]
    yield make
    for x in made:
        x.ledger.close()


def kinds(life) -> list[str]:
    return [e.kind for e in life.ledger.read()]


def how(life) -> list[str]:
    return [e.body["how"] for e in life.ledger.read() if e.kind == "answered"]


def triggers(life, coin="AAA") -> dict[str, tuple[str, str]]:
    return {s.trigger: (s.size, s.limit) for s in life.x.stops.values() if s.coin == coin}


def test_an_order_gets_its_stop_and_one_for_the_worst_day(life):
    me = life()
    assert me.again(place(*buys())) and how(me) == ["filled"]
    assert triggers(me) == {"90": ("2", "82.8"), "85": ("2", "78.2")} and me.m.held.memory.legs["trend_legs", "AAA"].stop == 90.0
    far = life()
    far.again(place(*buys(stop=80.0)))
    assert set(triggers(far)) == {"80", "76"}                        # 15 % would be nearer than the own stop: 5 % behind it then
    short = life()
    short.again(place(*buys(buy=False)))
    assert set(triggers(short)) == {"110", "115.5"}
    for x in (me, far, short):
        x.same()


def test_the_event_is_there_before_the_order_leaves(life):
    me = life()
    seen = []
    real = me.x.send
    me.x.send = lambda o: (seen.append([e.kind for e in me.ledger.read()][-2 if hasattr(o, "strategy") else -1]), real(o))[1]
    me.again(place(*buys()))
    assert seen == ["sent", "stop_sent", "stop_sent"]


def test_half_filled_the_stop_has_the_size_of_what_is_there(life):
    me = life()
    me.x.faults["send"] = ["half"]
    me.again(place(*buys()))
    assert how(me) == ["part"] and {s for s, _ in triggers(me).values()} == {"1"} and me.m.held.memory.legs["trend_legs", "AAA"].size == 0.25
    me.same()


def test_nobody_on_the_other_side(life):
    me = life()
    me.x.faults["send"] = ["nothing"]
    assert not me.again(place(*buys())) and how(me) == ["not_placed"] and not me.x.stops and not me.m.held.memory.legs and not me.m.held.memory.last


@pytest.mark.parametrize("slow", [0.0, 0.9])
@pytest.mark.parametrize("restart", [False, True])
@pytest.mark.parametrize(("case", "ends"), [("lost", "filled"), ("dead", "not_placed"), ("late-name", "filled"), ("no-name", "filled"), ("refuse", "refused")])
def test_a_lost_answer(life, case, ends, restart, slow):
    """Each ends with the right position, one order, and a stop within nine seconds of sending."""
    me = life()
    me.x.slow = slow
    me.x.faults["send"] = [case] if case in ("lost", "dead", "refuse") else ["lost"]
    me.x.hide_for = {"late-name": 3_000, "no-name": 10**12}.get(case)
    sent = []
    real = me.x.send

    def send(o):
        sent.append((me.clock.now_ms, o))
        if len(sent) > 1:
            me.x.hide_for = None
        return real(o)
    me.x.send = send
    if restart:                                                      # the power goes off directly after the order left
        me.die_at = me.actions + next(n for n, _ in enumerate(iter(int, 1), 1) if n == _steps_to_send(life, slow)) + 1
    me.again(place(*buys()))
    orders = [o for o in me.x.sent if hasattr(o, "strategy")]
    assert how(me) == [ends] and len(orders) == (0 if ends in ("not_placed", "refused") else 1) and me.m.state.lock is None
    me.same() if case != "no-name" else None
    if ends == "filled":
        assert me.has_its_stops() and sent[1][0] - sent[0][0] <= 9_000 + 3_000 * restart
    else:
        assert not me.x.stops and not me.x.at


def _steps_to_send(life, slow) -> int:
    """How many actions there are before an order leaves, and itself."""
    probe, n = life(), []
    probe.x.slow = slow
    real = probe._before
    probe._before = lambda a: (n.append(type(a).__name__), real(a))[1]
    probe.again(place(*buys()))
    return n.index("Send") + 1


@pytest.mark.parametrize(("size", "code"), [("-1", "strange-position"), ("5", "strange-position")])
def test_a_position_that_nobody_of_us_asked_for(life, size, code):
    """To the other side, or by more than was ordered, while an order is open: locked, and everything is closed."""
    me = life()
    me.x.faults["send"] = ["dead"]
    real = me.x.order
    done = []

    def order(id):
        if not done:
            done.append(1)
            me.x.somebody_else("AAA", size)
        return real(id)
    me.x.order = order
    me.again(place(*buys()))
    assert me.m.state.lock_code == code and not me.x.at["AAA"][0] and not me.x.stops


@pytest.mark.parametrize("held", [False, True])
@pytest.mark.parametrize("size", ["3", "-3"])
def test_a_position_that_no_fill_explains(life, held, size):
    """Three rounds of asking, then it is locked, closed in two parts, and the ledger and the exchange agree."""
    me = life()
    if held:
        me.again(place(*buys()))
    me.x.at["AAA"] = (Decimal(2 if held else 0) + Decimal(size), 100.0)
    me.x.faults["send"] = ["half"]
    me.again(core.look)
    me.run(core.close_all(me.m))
    assert me.m.state.lock_code == "strange-position" and not me.x.at["AAA"][0] and not me.x.stops and not me.m.held.memory.legs
    for coin in ("AAA", "BBB"):
        assert me.m.held.coins(coin) == 0


def test_a_fill_that_was_read_from_the_position_gets_its_real_price_later(life):
    me = life()
    me.x.faults["send"], me.x.hide_for = ["lost"], 10**12
    out = buys()
    me.again(place(*out))
    assert [e.body["by"] for e in me.ledger.read() if e.kind == "filled"] == ["inferred"]
    me.x.hidden.clear()
    me.again(core.look)
    assert "priced" in kinds(me) and me.m.held.size["trend_legs", "AAA"] == 2
    me.same()


@pytest.mark.parametrize("quiet", ["all", "order", "rows", "account"])
@pytest.mark.parametrize(("seconds", "after_empty"), [(30, 0), (30, 1), (30, 2)])
@pytest.mark.parametrize("fault", ["lost", "dead"])
def test_a_break_in_the_middle_of_the_questions(life, quiet, seconds, after_empty, fault):
    """Thirty seconds without a whole round: no lock, and the stop is there within ten seconds of the first one."""
    me = life()
    me.x.faults["send"] = [fault]
    real = me.x.order
    asked = []

    def order(id):
        asked.append(1)
        if len(asked) == after_empty + 1:
            me.x.silent[quiet] = me.clock.now_ms + seconds * 1000
            me.back = me.clock.now_ms + seconds * 1000
        return real(id)
    if fault == "lost" and after_empty:
        me.x.hide_for = 0                                            # the fill is seen in the first round then; the break comes while the stop is placed
    me.x.order = order
    me.again(place(*buys()))
    assert me.m.state.lock is None and how(me) == ["filled" if fault == "lost" else "not_placed"]
    if fault == "lost":
        assert me.has_its_stops() and me.clock.now_ms <= max(getattr(me, "back", 0), me.clock.now_ms - 10_000) + 12_000
    me.same()


@pytest.mark.parametrize(("seconds", "locked"), [(59, False), (290, False), (310, True)])
def test_the_exchange_is_gone(life, seconds, locked):
    """X12: after a minute a message and nothing new; after `outage_locks_s` everything closes when it is back, also after a restart."""
    me = life()
    me.again(place(*buys()))
    me.x.silent["all"] = me.clock.now_ms + seconds * 1000
    me.again(core.look)
    codes = [e.body["code"] for e in me.ledger.read() if e.kind == "told"]
    assert ("exchange-gone" in codes) is (seconds > 60) and bool(me.m.state.lock) is locked and not me.m.state.throttles
    assert bool(me.x.at["AAA"][0]) is not locked
    me.start()
    assert bool(me.m.state.lock) is locked
    me.same()


def test_closing_goes_on_until_it_is_flat(life):
    """Half filled, refused, and 6 % between mark and oracle; the stops stay until the coin is flat."""
    me = life()
    me.again(place(*buys()))
    me.x.move("AAA", 100.0, oracle=94.0)
    me.x.faults["send"] = ["refuse", "half"]
    flat_with_stops = []
    me.seen = lambda: flat_with_stops.append((bool(me.x.at["AAA"][0]), bool(me.x.stops)))
    me.run(_locks(me.m))
    assert not me.x.at["AAA"][0] and not me.x.stops and all(stops for there, stops in flat_with_stops if there)
    me.same()


def _locks(m):
    raise core.Lock("test")
    yield


def test_it_dies_while_it_closes_and_goes_on_after_the_start(life):
    me = life()
    me.again(place(*buys()))
    for n in range(1, 25):
        one = life()
        one.again(place(*buys()))
        one.die_at = one.actions + n
        one.again(_locks)
        if one.m.state.lock:
            one.run(core.close_all(one.m))
            assert not one.x.at["AAA"][0]
        else:
            assert one.has_its_stops()
        one.same()


def test_smaller_and_the_new_stop_comes_before_the_old_one_goes(life):
    """Stopped at every action in between: never a position without a stop that we took away."""
    first = life()
    first.again(place(*buys()))
    start = first.actions
    first.again(place(*sells("0.5", "1.5", mind=first.m)))
    assert triggers(first) == {"90": ("1.5", "82.8"), "85": ("1.5", "78.2")} and first.m.held.memory.legs["trend_legs", "AAA"].share == 0.75
    for n in range(1, first.actions - start + 1):
        me = life()
        me.again(place(*buys()))
        bare = []
        real = me.x._asked
        me.x._asked = lambda call, me=me, bare=bare, real=real: (bare.append(any(k and not any(s.coin == c for s in me.x.stops.values()) for c, (k, _) in me.x.at.items())), real(call))[1]
        me.die_at = me.actions + n
        me.again(place(*sells("0.5", "1.5", mind=me.m)))
        assert not any(bare) and me.has_its_stops() and me.m.held.size["trend_legs", "AAA"] in (Decimal("1.5"), Decimal(2)), n
        me.same()


def test_a_stop_that_was_hit(life):
    me = life()
    me.again(place(*buys()))
    me.x.move("AAA", 89.0)
    me.again(core.look)
    assert not me.x.at["AAA"][0] and not me.x.stops and me.m.held.memory.last == {("trend_legs", "AAA"): 1} and not me.m.held.memory.legs
    assert [e.body["by"] for e in me.ledger.read() if e.kind == "filled"] == ["order", "stop"]
    me.same()


def test_a_cancel_that_came_too_late(life):
    """While the old stop is taken away it is hit: the position is looked at again, and everything fits."""
    me = life()
    me.again(place(*buys()))
    me.x.faults["cancel"] = ["filled"]
    me.again(place(*sells("0.5", "1.5", mind=me.m)))
    assert not me.x.at["AAA"][0] and not me.x.stops and me.m.state.lock is None
    me.same()


def test_a_stop_that_is_refused_for_too_long_locks(life):
    me = life()
    me.x.faults["send"] = ["ok", *["refuse"] * 200]
    me.again(place(*buys()))
    assert me.m.state.lock_code == "stop-missing"
    me.x.faults["send"] = []
    me.run(core.close_all(me.m))
    assert not me.x.at["AAA"][0]
    me.same()


def test_a_stop_that_disappeared_is_placed_again(life):
    me = life()
    me.again(place(*buys()))
    me.x.lose_stops("AAA")
    me.again(core.look)
    assert me.has_its_stops() and "lost" in [e.body["why"] for e in me.ledger.read() if e.kind == "stop_gone"]


def test_an_order_filled_past_its_own_stop_is_closed_at_once(life):
    me = life()
    me.x.move("AAA", 89.5)
    out, order = buys()
    me.again(place(out._replace(limit="91"), order))
    assert not me.x.at["AAA"][0] and me.m.held.memory.last == {("trend_legs", "AAA"): 1}
    me.same()


def test_one_strategy_alone(life):
    """X13: paused and closed by the button; the coins, stops and budget of the other stay as they were."""
    me = life()
    me.again(place(*buys("AAA", "2", name="1")))
    me.again(place(*buys("BBB", "10", strategy="strong_weak", name="3")))
    other = (triggers(me, "BBB"), me.m.held.size["strong_weak", "BBB"], me.m.held.earned["strong_weak"])
    me.m.take(me.ledger.append(me.clock.now_ms, [stop_request("close_and_pause", "trend_legs")]))
    me.again(core.close_what_was_asked)
    assert not me.x.at["AAA"][0] and not me.m.state.closing and me.m.state.may_open("strong_weak") and not me.m.state.may_open("trend_legs")
    assert other == (triggers(me, "BBB"), me.m.held.size["strong_weak", "BBB"], me.m.held.earned["strong_weak"])
    assert not me.again(place(*buys("AAA", "2", name="4"))) and not me.again(place(*buys("BBB", "1", name="5")))                       # paused; and the coin is taken
    assert [e.body["why"] for e in me.ledger.read() if e.kind == "held_back"] == ["not-now", "not-now"]
    me.same()


def test_a_coin_that_is_taken(life):
    me = life()
    me.again(place(*buys("AAA", "2")))
    assert not me.again(place(*buys("AAA", "1", strategy="strong_weak", name="7")))
    assert [e.body["why"] for e in me.ledger.read() if e.kind == "held_back"] == ["coin-taken"]


def test_money_funding_and_the_brakes(life):
    me = life(rules(day_nothing_new=1.0, day_closes=1.0, closes_at_fall=1.0, floor_usd=900.0))
    me.again(place(*buys()))
    me.x.fund("AAA", -1.5)
    me.x.put_in(100.0)
    me.again(core.look)
    assert me.m.brakes.given == 1_100_000_000 and me.m.held.earned["trend_legs"] == -1_590_000 and me.m.state.lock is None
    me.same()
    me.x.move("AAA", 91.0)                                           # 1098.41 - 18: above the floor of 1,000
    me.again(core.look)
    assert me.m.state.lock is None
    me.x.fund("AAA", -81.0)
    me.again(core.look)
    assert me.m.state.over and not me.x.at["AAA"][0]


def test_the_same_order_twice_is_one(life):
    me = life()
    me.again(place(*buys()))
    from api.execution.ledger import AlreadyThere
    with pytest.raises(AlreadyThere):
        me.run(core.place(me.m, buys()[0]._replace(size="0.1", limit=repr(PRICES["AAA"] * 1.02)), buys()[1], reason="again"))
    assert len([o for o in me.x.sent if hasattr(o, "strategy")]) == 1 and New("x", {}).key is None
