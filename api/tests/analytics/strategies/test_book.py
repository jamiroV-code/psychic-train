"""The decider of the book, as the order program will use it: what it remembers comes from what was filled, not from what it asked."""
from __future__ import annotations

from dataclasses import replace
import json

import pytest

from api.analytics.strategies import book as books
from api.analytics.strategies.book import NOTHING, Ask, Book, Memory, Seen, decide, decide_spot, settled
from api.analytics.strategies.book_rules import Fall
from api.analytics.strategies.room import Compass, Leg, Room, RoomRule, resized
from api.analytics.strategies.rules import SettingError
from api.analytics.strategies.spot_season import Spot, SpotSeason
from api.tests.analytics.strategies.conftest import bars
from api.tests.analytics.strategies.test_book_rules import NONE
from api.tests.analytics.strategies.test_three_strategies import RISING, RULE, ranked

A = ("trend_legs", "A")
BOOK = Book(order=("trend_legs",), rules={"trend_legs": RULE}, shares={"trend_legs": 0.5}, money=1000.0, fixed=True, leverage=1.0, limits=NONE, funding_hours=2,
            room=RoomRule({"up": (1.0, 0.0), "down": (0.5, 1.0)}, 8.0), fall=Fall(0.15, 0.075, 0.5), spot=None)


def day(b=RISING, state="up", spot=None) -> Seen:
    return Seen(int(b.t_ms[-1]), {"A": b}, {"A": [0.0, 0.0]}, ranked(["A"]), Compass(state, 0.0), spot or {}, 0)


def ask(now, memory=NOTHING, held=None, *, book=BOOK, equity=1000.0, braking=False, paused=()):
    return decide(book, now, memory, held or {}, equity, braking=braking, paused=paused)


def bought(part=1.0) -> Memory:
    """150 dollars at 15: ten coins were asked, `part` of them came."""
    got = ask(day())
    return settled(got.memory, A, got.orders[0], goal=10.0, held=10.0 * part, was_there=True)


def test_an_order_is_no_memory():
    got = ask(day())
    assert [(o.key, o.ask) for o in got.orders] == [(A, Ask(dollars=150.0, stop=10.0))] and got.memory == NOTHING
    assert settled(NOTHING, A, got.orders[0], goal=10.0, held=0.0, was_there=False) == NOTHING                     # never filled: no last leg either
    assert settled(NOTHING, A, got.orders[0], goal=10.0, held=0.0, was_there=True) == Memory({}, {A: 1})           # filled and stopped at once


def test_half_an_entry_is_half_a_leg_and_is_not_chased():
    memory = bought(0.5)
    assert memory.legs[A].size == 0.15 and memory.legs[A].position == 0.15
    assert ask(day(), memory, {A: 5.0}).orders == ()


def test_a_reduction_that_was_refused_is_asked_again():
    memory, held = bought(), {A: 10.0}
    first = ask(day(state="down"), memory, held)
    assert [o.ask for o in first.orders] == [Ask(size=5.0, stop=10.0)]
    same = settled(first.memory, A, first.orders[0], goal=5.0, held=10.0, was_there=True)
    assert [o.ask for o in ask(day(state="down"), same, held).orders] == [Ask(size=5.0, stop=10.0)]
    part = settled(first.memory, A, first.orders[0], goal=5.0, held=8.0, was_there=True)                            # 2 of the 5 were sold
    assert [o.ask.size for o in ask(day(state="down"), part, {A: 8.0}).orders] == [pytest.approx(5.0)]              # still down to the same 5
    done = settled(first.memory, A, first.orders[0], goal=5.0, held=5.0, was_there=True)
    assert ask(day(state="down"), done, {A: 5.0}).orders == () and done.legs[A].room == 0.5


def test_a_close_that_failed_is_asked_again():
    falls, memory = bars([10, 11, 12, 13, 5]), bought()
    first = ask(day(falls), memory, {A: 10.0})
    assert [o.ask for o in first.orders] == [Ask()]
    left = settled(first.memory, A, first.orders[0], goal=0.0, held=4.0, was_there=True)
    assert left.legs[A].position == pytest.approx(0.12) and [o.ask for o in ask(day(falls), left, {A: 4.0}).orders] == [Ask()]
    assert settled(left, A, first.orders[0], goal=0.0, held=0.0, was_there=True) == Memory({}, {A: 1})


def test_more_than_was_asked_counts_as_held():
    """A better price than the last one: eleven coins for the dollars of ten."""
    got = ask(day())
    more = settled(got.memory, A, got.orders[0], goal=10.0, held=11.0, was_there=True)
    assert more.legs[A].position == pytest.approx(0.33) and ask(day(), more, {A: 11.0}).orders == ()
    half = bought()._replace(legs={A: bought().legs[A]._replace(room=0.5)})
    larger = books.Order(A, Ask(size=10.0, stop=10.0), 5.0, half.legs[A], bought().legs[A])
    assert settled(half, A, larger, goal=10.0, held=12.0, was_there=True).legs[A].position == pytest.approx(0.36)
    assert settled(half, A, larger, goal=10.0, held=7.0, was_there=True).legs[A].position == pytest.approx(0.21)


@pytest.mark.parametrize(("share", "room"), [(0.5, 1.0), (1.0, 0.5), (0.5, 0.5), (0.25, 0.8)])
@pytest.mark.parametrize("sold", [0.2, 0.7])
def test_what_is_left_of_a_reduction_goes_to_the_same_goal(share, room, sold):
    """Whichever made it smaller, the rule of the exit or the compass: the next day asks for the rest."""
    whole = bought().legs[A]
    less, goal = whole._replace(share=share, room=room), 10.0 * share * room
    held = 10.0 - sold * (10.0 - goal)
    left = settled(Memory({A: whole}, {}), A, books.Order(A, Ask(size=goal, stop=10.0), 10.0, whole, less), goal=goal, held=held, was_there=True).legs[A]
    assert left.position == pytest.approx(whole.position * held / 10.0)
    again = resized(left, share, Room(room, room, True))
    assert held * again.position / left.position == pytest.approx(goal)


def test_a_turn_to_the_other_side_in_one_step():
    long = bought().legs[A]
    short = long._replace(side=-1, stop=20.0)
    turn = books.Order(A, Ask(size=-10.0, stop=20.0), 10.0, long, short)
    memory = Memory({A: long}, {})
    assert settled(memory, A, turn, goal=-10.0, held=4.0, was_there=True).legs[A] == long._replace(room=pytest.approx(0.4))        # only a part of the long went
    there = settled(memory, A, turn, goal=-10.0, held=-5.0, was_there=True).legs[A]
    assert there.side == -1 and there.size == pytest.approx(short.size / 2)


def test_a_side_that_nobody_asked_for_is_refused():
    """A stop and a close that were both filled leave ten coins on the other side."""
    memory, close = bought(), books.Order(A, Ask(), 10.0, bought().legs[A], None)
    for order, goal in ((close, 0.0), (close, None), (None, None)):
        with pytest.raises(SettingError, match="nobody asked for"):
            settled(memory, A, order, goal=goal, held=-10.0, was_there=True)
    assert settled(memory, A, close, goal=None, held=4.0, was_there=True).legs[A].position == pytest.approx(0.12)                  # a close never counts as done


def test_a_blocked_trade_of_another_strategy_is_not_followed():
    leg = bought().legs[A]
    assert books.followed(BOOK, day(), NOTHING, {}, 1000.0, [books.Blocked("strong_weak", "A", leg, 150.0)], braking=False).orders == ()


def test_a_stop_ends_a_leg_without_an_order_and_a_strange_position_is_refused():
    assert settled(bought(), A, None, goal=None, held=0.0, was_there=True) == Memory({}, {A: 1})
    with pytest.raises(SettingError):
        settled(NOTHING, A, None, goal=None, held=3.0, was_there=True)


def test_the_memory_can_be_written_down():
    """As JSON and back it decides the same."""
    memory = bought()
    text = json.dumps({"legs": [[*k, *leg] for k, leg in memory.legs.items()], "last": [[*k, side] for k, side in memory.last.items()]})
    doc = json.loads(text)
    back = Memory({(s, c): Leg(*leg) for s, c, *leg in doc["legs"]}, {(s, c): side for s, c, side in doc["last"]})
    assert back == memory and ask(day(state="down"), back, {A: 10.0}) == ask(day(state="down"), memory, {A: 10.0})


def test_a_paused_strategy_begins_nothing_and_still_ends_what_it_has():
    assert ask(day(), paused=("trend_legs",)).orders == ()
    memory = bought()
    assert [o.ask for o in ask(day(bars([10, 11, 12, 13, 5])), memory, {A: 10.0}, paused=("trend_legs",)).orders] == [Ask()]


def test_what_a_paused_strategy_holds_keeps_its_place_in_the_limits(monkeypatch):
    """800 of 1,000 dollars stand with the one that is paused: the other gets 200 of its 500."""
    two = replace(BOOK, order=("trend_legs", "strong_weak"), rules={"trend_legs": RULE, "strong_weak": RULE}, shares={"trend_legs": 0.5, "strong_weak": 0.5}, limits=replace(NONE, gross=1.0))
    leg = Leg(1, 1.0, 1.0, 1.0, 1.0, 0, 15.0)
    wishes = {"trend_legs": {"A": books.Wish(leg, "hold")}, "strong_weak": {"B": books.Wish(leg, "new")}}
    monkeypatch.setattr(books, "_wishes", lambda book, strategy, now, memory, room: {} if strategy != "trend_legs" and not room.new else wishes[strategy])
    now = day()._replace(bars={"A": RISING, "B": RISING}, rates={"A": [], "B": []})
    got = ask(now, Memory({A: leg}, {}), {A: 800 / 15}, book=two, paused=("trend_legs",))
    assert [(o.key, o.ask.dollars) for o in got.orders] == [(("strong_weak", "B"), pytest.approx(200.0))] and [n.code for n in got.notes] == ["gross"]


def test_the_brake_counts_once():
    """Half the room, for what is new and at once for what is there."""
    assert [o.ask.dollars for o in ask(day(), braking=True).orders] == [75.0]
    assert [o.ask.size for o in ask(day(), bought(), {A: 10.0}, braking=True).orders] == [5.0]


def test_the_same_question_has_the_same_answer():
    memory, held = bought(), {A: 10.0}
    assert ask(day(state="down"), memory, held) == ask(day(state="down"), memory, held) and memory == bought() and held == {A: 10.0}


@pytest.mark.parametrize("ask_, price, past", [(Ask(100.0, stop=10.0), 10.0, True), (Ask(100.0, stop=10.0), 10.1, False), (Ask(-100.0, stop=10.0), 10.0, True),
                                               (Ask(size=-5.0, stop=10.0), 9.9, False), (Ask(100.0), 1.0, False)])
def test_an_order_past_its_own_stop(ask_, price, past):
    assert ask_.past_its_stop(price) is past


def test_the_spot_pocket_remembers_only_what_is_never_sold():
    book = Book((), {}, {}, 1000.0, True, 1.0, NONE, 1, None, None, SpotSeason({"BTC": 1.0}, 0.4, ("up",), ("down",), 8.0))
    price = {"BTC": 100.0}
    assert decide_spot(book, day(spot=price), {"BTC": Spot(0.0, 0.0)}, 500.0, 500.0) == ({"BTC": Ask(size=5.0)}, ())
    assert decide_spot(book, day(state="down", spot=price), {"BTC": Spot(5.0, 2.0)}, 0.0, 500.0) == ({"BTC": Ask(size=2.0)}, ())
    assert decide_spot(book, day(state="down", spot={"BTC": float("nan")}), {"BTC": Spot(5.0, 2.0)}, 0.0, 500.0) == ({}, ())


def test_a_book_names_every_strategy_once():
    for wrong in (dict(order=("trend_legs", "trend_legs")), dict(shares={}), dict(room=None)):
        with pytest.raises(SettingError):
            replace(BOOK, **wrong)
