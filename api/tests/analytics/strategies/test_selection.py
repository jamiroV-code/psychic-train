"""T6: who takes part, in which order, and that a list of a past day never changes."""
from __future__ import annotations

from dataclasses import replace
import math

import numpy as np
import pytest

from api.analytics.strategies.rules import DAY_MS, SettingError
from api.analytics.strategies.selection import Coin, SelectionRule, lists, most_traded, strength

HOUR = 3_600_000
RULE = SelectionRule(median_days=3, min_usd_a_day=1000, largest=None, history_days=8, max_age_hours=2, leverage_above=3, lookback_days=4, skip_days=1, vol_days=5, vol_floor=0.001)
AT = 20 * DAY_MS + HOUR                                              # day 19 closed an hour ago


def coin(step: float, *, days: int = 20, first: int = 0, usd: float = 5000, leverage=((0, 10),), told=None, third=False) -> Coin:
    wave = np.exp(np.cumsum(step + 0.01 * (-1.0) ** np.arange(days)))
    return Coin(DAY_MS * (first + np.arange(days)), 100 * wave, np.full(days, float(usd)), leverage, told, third)


COINS = {"UP": coin(0.03), "FLAT": coin(0.0), "DOWN": coin(-0.03), "TWIN": coin(0.0)}


def names(places) -> list[str]:
    return [p.coin for p in places]


def test_strength_by_hand():
    close = np.array([90.0, 100, 101, 99, 103, 110, 50])
    moves = np.diff(np.log(close[-6:]))
    assert strength(RULE, close) == pytest.approx((110 / 100 - 1) / (np.std(moves, ddof=1) * 2))         # day 5 against day 1, not the last day


def test_two_lists_and_equal_strength_by_name():
    got = lists(RULE, COINS, AT)
    assert names(got.long) == ["UP", "FLAT", "TWIN", "DOWN"] and names(got.short) == ["DOWN", "FLAT", "TWIN", "UP"] and not got.out


@pytest.mark.parametrize("bad, why", [
    (coin(0.1, third=True), "third-party"),
    (coin(0.1, told=AT), "leaves-the-exchange"),
    (coin(0.1, days=19), "old-data"),
    (coin(0.1, leverage=((0, 10), (AT, 3))), "low-leverage"),
    (coin(0.1, leverage=()), "low-leverage"),
    (coin(0.1, days=7, first=13), "short-history"),
    (coin(0.1, usd=999), "too-little-trade"),
    (coin(0.1)._replace(usd=np.where(np.arange(20) < 15, 0.0, 9e6)), "days-without-trade"),
    (coin(0.1)._replace(close=np.where(np.arange(20) == 15, math.nan, 100.0)), "hole-in-history"),
    (Coin(*(np.delete(part, 15) for part in coin(0.1)[:3]), ((0, 10),), None, False), "hole-in-history"),
])
def test_who_does_not_take_part_and_why(bad, why):
    got = lists(RULE, COINS | {"BAD": bad}, AT)
    assert got.out == {"BAD": why} and names(got.long) == names(lists(RULE, COINS, AT).long)


@pytest.mark.parametrize("good", [
    coin(0.1, told=AT + 1), coin(0.1, leverage=((0, 3), (AT, 4))), coin(0.1, days=8, first=12), coin(0.1, usd=1000), coin(0.1, days=25),
])
def test_just_inside_every_limit(good):
    assert names(lists(RULE, COINS | {"GOOD": good}, AT).long)[0] == "GOOD"


def test_a_day_counts_from_the_moment_it_closes():
    rule = replace(RULE, max_age_hours=0)
    assert len(lists(rule, COINS, 20 * DAY_MS).long) == 4 and not lists(rule, COINS, 20 * DAY_MS - 1).long


def test_a_list_of_a_past_day_never_changes():
    before = lists(RULE, COINS, AT)
    later = {name: Coin(np.append(c.t_ms, AT - HOUR), np.append(c.close, 1e6), np.append(c.usd, 0.0), (*c.leverage, (AT + 1, 1)), AT + 1, False)
             for name, c in COINS.items()}
    later["NEW"] = coin(0.5, first=20)                               # listed on the day that is still running
    assert lists(RULE, later, AT) == before
    assert lists(RULE, later, AT + 1).out == dict.fromkeys(COINS, "leaves-the-exchange")


def test_only_the_largest_of_those_that_may():
    """The most traded coin of all is too young: it takes no place. Equal trade goes by name."""
    some = {"UP": coin(0.03, usd=4000), "FLAT": coin(0.0, usd=6000), "DOWN": coin(-0.03, usd=5000), "TWIN": coin(0.0, usd=5000), "NEW": coin(0.1, days=3, first=17, usd=9e9)}
    got = lists(replace(RULE, largest=2), some, AT)
    assert names(got.long) == ["FLAT", "DOWN"] and got.out == {"NEW": "short-history", "UP": "not-among-the-largest", "TWIN": "not-among-the-largest"}
    assert lists(replace(RULE, largest=4), some, AT)[:2] == lists(RULE, some, AT)[:2]
    with pytest.raises(SettingError):
        replace(RULE, largest=0)


def test_the_yardstick_goes_by_trade():
    coins = {"A": coin(0.03, usd=2000), "B": coin(-0.03, usd=9000), "C": coin(0.0, usd=2000)}
    got = most_traded(lists(RULE, coins, AT))
    assert names(got.long) == names(got.short) == ["B", "A", "C"]


def test_the_history_must_hold_what_is_measured():
    with pytest.raises(SettingError):
        replace(RULE, history_days=5)
