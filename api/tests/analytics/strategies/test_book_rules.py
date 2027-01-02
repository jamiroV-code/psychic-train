"""T4b: room, and every limit of the account just inside and just outside."""
from __future__ import annotations

from dataclasses import replace

import pytest

from api.analytics.strategies.book_rules import Fall, Funding, Limits, Shock, allowed
from api.analytics.strategies.room import Compass, Leg, RoomRule, by_averages, resized, room_now
from api.analytics.strategies.rules import SettingError

NONE = Limits(one_side=None, one_strategy=None, gross=None, shorts=None, funding=None, shock=None, change_usd=None, change_part=None, order_usd=None)
SHOCK = Shock(limit=0.15, crash={"BTC": 0.20, "ETH": 0.25}, crash_others=0.50, shorts_that_stay=0.5, rise={"BTC": 0.15, "ETH": 0.20}, rise_others=0.40,
              one_coin=1.0, not_alone=("BTC", "ETH"))


def ask(limits: Limits, wanted: dict, held: dict | None = None, order=("a", "b"), funding=None, leverage=1.0):
    held = held or {}
    return allowed(limits, held, dict.fromkeys(held, 0.0) | wanted, order, equity=1000.0, leverage=leverage,
                   funding=funding if funding is not None else dict.fromkeys((c for _, c in wanted), 0.0))


def codes(got) -> list[tuple[str, str]]:
    return [(n.strategy, n.code) for n in got.notes]


# ---------------------------------------------------------------- room

RULE = RoomRule({"good": (1.0, 0.5), "bad": (0.25, 1.0)}, max_age_hours=8)
LEG = Leg(side=1, size=0.4, share=1.0, room=0.5, stop=90, since_ms=0, best=100)


def test_the_reading_gives_room_for_eight_hours():
    assert room_now(RULE, Compass("good", 8), 1) == (1, 0.5, True) and room_now(RULE, Compass("bad", 0), 0.5) == (0.125, 0.5, True)
    for none in (None, Compass("good", 8.01), Compass("good", -1), Compass("RG0", 1)):
        assert room_now(RULE, none, 1) == (1, 1, False)


def test_less_room_counts_at_once_and_more_only_for_a_larger_trade():
    good, bad = room_now(RULE, Compass("good", 1), 1), room_now(RULE, Compass("bad", 1), 1)
    assert resized(LEG, 1.0, good) == LEG                            # more room, the same trade: nothing
    assert resized(LEG, 1.0, bad).position == pytest.approx(0.1)
    third = LEG._replace(share=1 / 3)
    assert resized(third, 2 / 3, good).position == pytest.approx(0.4 * 2 / 3)                            # larger, so the room of today
    assert resized(LEG, 1 / 3, good).position == pytest.approx(0.4 / 3 * 0.5)
    assert resized(LEG._replace(side=-1), 1.0, room_now(RoomRule({"x": (1, 0)}, 8), Compass("x", 1), 1)) is None


def test_without_a_reading_nothing_becomes_larger_and_the_brake_still_works():
    none = room_now(RULE, None, 1)
    assert resized(LEG._replace(share=1 / 3), 1.0, none) == LEG._replace(share=1 / 3)
    assert resized(LEG, 1 / 3, none).share == 1 / 3
    assert resized(LEG._replace(room=1.0), 1.0, room_now(RULE, None, 0.5)).room == 0.5


def test_two_averages_in_the_place_of_the_compass():
    from api.tests.analytics.strategies.conftest import bars
    assert by_averages(bars([1, 2, 3, 4]).close, 2, 4) == "up" and by_averages(bars([4, 3, 2, 1]).close, 2, 4) == "down"
    assert by_averages(bars([1, 2, 3]).close, 2, 4) is None


def test_the_brake_on_the_fall():
    fall = Fall(on=0.11, off=0.055, room=0.5)
    assert [fall.braking(b, dd) for b, dd in ((False, 0.1099), (False, 0.11), (True, 0.0551), (True, 0.055))] == [False, True, True, False]
    with pytest.raises(SettingError):
        Fall(on=0.05, off=0.05, room=0.5)


# ---------------------------------------------------------------- the limits

def test_the_smallest_change_needs_both():
    limits = replace(NONE, change_usd=15, change_part=0.10)
    held = {("a", "SOL"): 100.0}
    assert ask(limits, {("a", "SOL"): 115.0}, held).book == {("a", "SOL"): 115.0}
    assert codes(ask(limits, {("a", "SOL"): 114.9}, held)) == [("a", "small-change")]
    assert codes(ask(limits, {("a", "SOL"): 85.1}, held)) == [("a", "small-change")]
    assert ask(limits, {("a", "SOL"): 10.5}, {}).book == {("a", "SOL"): 10.5}                            # opening is no change of a position
    big = {("a", "SOL"): 900.0}
    assert ask(limits, {("a", "SOL"): 999.0}, big).book == big       # 99 dollars is less than a tenth of 999
    assert ask(limits, {("a", "SOL"): 1000.0}, big).book == {("a", "SOL"): 1000.0}


def test_the_smallest_order_and_a_whole_position_may_always_go():
    limits = replace(NONE, order_usd=10)
    assert ask(limits, {("a", "SOL"): 10.0}).book == {("a", "SOL"): 10.0}
    assert codes(ask(limits, {("a", "SOL"): 9.99})) == [("a", "below-smallest-order")]
    assert ask(replace(limits, change_usd=15, change_part=0.1), {}, {("a", "SOL"): 9.0}).book == {}


def test_all_together_at_most_the_account_in_the_fixed_order():
    limits, wanted = replace(NONE, gross=1.0), {("b", "SOL"): 700.0, ("a", "BTC"): -600.0}
    got = ask(limits, wanted)
    assert got.book == {("a", "BTC"): -600.0, ("b", "SOL"): 400.0} and codes(got) == [("b", "gross")]
    assert ask(limits, wanted, order=("b", "a")).book == {("b", "SOL"): 700.0, ("a", "BTC"): -300.0}
    assert ask(limits, {("a", "BTC"): 1000.0}).notes == []


def test_what_becomes_smaller_makes_place_first():
    got = ask(replace(NONE, gross=1.0), {("a", "BTC"): 800.0, ("b", "SOL"): 200.0}, {("b", "SOL"): 900.0})
    assert got.book == {("a", "BTC"): 800.0, ("b", "SOL"): 200.0} and not got.notes


def test_shorts_at_most_a_half():
    limits = replace(NONE, shorts=0.5)
    assert ask(limits, {("a", "BTC"): -500.0, ("a", "ETH"): 900.0}).notes == []
    got = ask(limits, {("a", "BTC"): -300.0, ("b", "ETH"): -300.0})
    assert got.book[("b", "ETH")] == -200 and codes(got) == [("b", "shorts")]


@pytest.mark.parametrize("dollars, cost, good", [(100.0, 0.50, True), (100.0, 0.501, False), (-100.0, -0.25, True), (-100.0, -0.251, False),
                                                 (100.0, -9.0, True), (-100.0, 9.0, True), (100.0, None, False)])
def test_funding(dollars, cost, good):
    limits = replace(NONE, funding=Funding(long=0.50, short=0.25))
    got = ask(limits, {("a", "SOL"): dollars}, funding={"SOL": cost})
    assert bool(got.book) == good and codes(got) == ([] if good else [("a", "funding-unknown" if cost is None else "funding-too-high")])
    held = {("a", "SOL"): dollars * 2}
    assert ask(limits, {("a", "SOL"): dollars}, held, funding={"SOL": 9.0 * dollars}).book == {("a", "SOL"): dollars}    # smaller always goes


def test_the_common_shock_is_what_the_specification_says():
    limits = replace(NONE, shock=SHOCK)
    assert ask(limits, {("a", "BTC"): 750.0}).notes == []
    assert ask(limits, {("a", "BTC"): 800.0}).book[("a", "BTC")] == pytest.approx(750)
    assert ask(limits, {("a", "SOL"): 200.0}).book[("a", "SOL")] == pytest.approx(150)                  # one coin alone
    many = ask(limits, {("a", c): 100.0 for c in ("SOL", "XRP", "ADA", "TON")})
    assert sum(many.book.values()) == pytest.approx(300) and codes(many) == [("a", "shock")]
    assert ask(limits, {("a", "SOL"): 200.0}, leverage=2.0).notes == []                                 # its margin is 100
    assert ask(limits, {("a", "SOL"): -200.0}).book[("a", "SOL")] == pytest.approx(-150)


def test_the_two_days_of_the_shock_by_hand():
    crash, rise, alone = SHOCK.losses({("a", "BTC"): 500.0, ("b", "SOL"): -100.0, ("a", "SOL"): -50.0}, 1.0)
    assert crash == pytest.approx(500 * 0.20 - 150 * 0.50 * 0.5) and rise == pytest.approx(150 * 0.40 - 500 * 0.15)
    assert alone == {"BTC": 0, "SOL": 150}


def test_a_trade_that_lowers_the_shock_goes_on():
    """The crash costs 200 of the 150 allowed; a short in Bitcoin makes that less."""
    held = {("a", "BTC"): 1000.0}
    assert ask(replace(NONE, shock=SHOCK), {("a", "BTC"): 1000.0, ("b", "ETH"): -100.0}, held).notes == []


def test_the_first_one_in_keeps_the_side():
    limits = replace(NONE, one_side=True)
    held = {("b", "SOL"): -100.0}
    got = ask(limits, {("a", "SOL"): 50.0, ("b", "SOL"): -100.0}, held)
    assert got.book == held and got.notes == [("a", "SOL", "blocked-opposite", 50.0, 0.0)]
    assert codes(ask(limits, {("a", "SOL"): 50.0}, held)) == [("a", "blocked-opposite")]                # it leaves now: the next decision
    assert ask(limits, {("a", "SOL"): -50.0, ("b", "SOL"): -100.0}, held).book == {("a", "SOL"): -50.0, ("b", "SOL"): -100.0}
    assert ask(limits, {("a", "SOL"): 50.0, ("b", "SOL"): -100.0}, order=("b", "a")).book == {("b", "SOL"): -100.0}
    assert ask(NONE, {("a", "SOL"): 50.0, ("b", "SOL"): -100.0}, held).notes == []


def test_a_coin_belongs_to_the_strategy_that_is_in_it():
    limits = replace(NONE, one_strategy=True)
    held = {("b", "SOL"): 100.0}
    assert codes(ask(limits, {("a", "SOL"): 50.0, ("b", "SOL"): 100.0}, held)) == [("a", "coin-taken")]
    assert ask(limits, {("a", "SOL"): 50.0, ("b", "SOL"): 150.0}, held).book == {("b", "SOL"): 150.0}                # the one that is in may add
    assert ask(limits, {("a", "SOL"): 50.0, ("b", "SOL"): 50.0}).book == {("a", "SOL"): 50.0}                       # at once: the fixed order


def test_turning_around():
    limits = replace(NONE, one_side=True)
    assert ask(limits, {("a", "SOL"): -80.0}, {("a", "SOL"): 100.0}).book == {("a", "SOL"): -80.0}
    held = {("a", "SOL"): 100.0, ("b", "SOL"): 100.0}
    got = ask(limits, {("a", "SOL"): -80.0, ("b", "SOL"): 100.0}, held)
    assert got.book == {("b", "SOL"): 100.0} and codes(got) == [("a", "blocked-opposite")]


def test_a_refused_trade_takes_no_side_and_no_place():
    limits = replace(NONE, one_side=True, gross=1.0, funding=Funding(0.5, 0.25))
    got = ask(limits, {("a", "SOL"): 900.0, ("b", "SOL"): -900.0}, funding={"SOL": 0.9})
    assert got.book == {("b", "SOL"): -900.0} and codes(got) == [("a", "funding-too-high")]


def test_what_is_held_is_never_cut_by_a_limit_and_the_report_names_what_was_on():
    held = {("a", "BTC"): 2000.0}
    limits = replace(NONE, gross=1.0, shock=SHOCK)
    assert ask(limits, dict(held), held).book == held and limits.on == ("gross", "shock") and NONE.on == ()
    with pytest.raises(SettingError):
        allowed(NONE, held, {}, ("a",), equity=1.0, leverage=1.0, funding={})
    with pytest.raises(SettingError):
        ask(NONE, {("c", "BTC"): 1.0})
    with pytest.raises(SettingError):
        ask(NONE, {("a", "BTC"): 1.0}, leverage=0.0)
