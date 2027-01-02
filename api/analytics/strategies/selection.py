"""Which coins (layer 3): who may take part, and two lists, strongest first and weakest first.

A list is worked out from what was known at its moment. Whatever comes later, a bar, a listing, a removal or another highest leverage, changes
nothing in it."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import math
from typing import NamedTuple

import numpy as np

from api.analytics.strategies.rules import DAY_MS, check


@dataclass(frozen=True)
class SelectionRule:
    median_days: int                    # the trade of a day is the median over so many days
    min_usd_a_day: float
    largest: int | None                 # of those that may take part, only so many: the most traded
    history_days: int                   # so many days without a hole
    max_age_hours: float                # of the newest closed day
    leverage_above: float               # the highest leverage must be above this
    lookback_days: int                  # strength: the return over so many days
    skip_days: int                      # ... that ended so many days ago
    vol_days: int                       # ... per unit of the movement of so many days
    vol_floor: float                    # the least daily movement that is counted

    def __post_init__(self) -> None:
        check(min(self.median_days, self.lookback_days) > 0 and self.vol_days > 1 and self.skip_days >= 0, "the numbers of days are too small")
        check(self.history_days >= max(self.median_days, self.lookback_days + self.skip_days + 1, self.vol_days + 1), "the history is shorter than what is measured on it")
        check(self.largest is None or self.largest > 0, "the number of largest coins lies above zero")
        check(self.max_age_hours >= 0 and self.min_usd_a_day >= 0 and self.leverage_above >= 0 and self.vol_floor > 0, "a limit is below zero")


class Coin(NamedTuple):
    t_ms: np.ndarray                    # the start of each day
    close: np.ndarray
    usd: np.ndarray                     # traded that day
    leverage: Sequence[tuple[int, float]]                            # (known from, highest leverage), oldest first
    removal_told_ms: int | None         # when the exchange said that the coin leaves
    third_party: bool                   # a market that is not of the exchange itself


class Place(NamedTuple):
    coin: str
    strength: float
    usd_a_day: float


class Lists(NamedTuple):
    long: tuple[Place, ...]             # strongest first
    short: tuple[Place, ...]            # weakest first
    out: Mapping[str, str] | Mapping[str, int]                       # why each of the others takes no part; in a replay how many per reason


def strength(rule: SelectionRule, close: np.ndarray) -> float:
    """The return over the lookback, per unit of the coin's own movement over that time."""
    end = len(close) - 1 - rule.skip_days
    move = float(np.std(np.diff(np.log(close[-rule.vol_days - 1:])), ddof=1))
    return (float(close[end]) / float(close[end - rule.lookback_days]) - 1) / (max(move, rule.vol_floor) * math.sqrt(rule.lookback_days))


def _place(rule: SelectionRule, name: str, coin: Coin, closed: int, at_ms: int) -> Place | str:
    if coin.third_party:
        return "third-party"
    if coin.removal_told_ms is not None and coin.removal_told_ms <= at_ms:
        return "leaves-the-exchange"
    if at_ms - int(coin.t_ms[closed - 1]) - DAY_MS > rule.max_age_hours * 3_600_000:
        return "old-data"
    known = [value for since, value in coin.leverage if since <= at_ms]
    if not known or not known[-1] > rule.leverage_above:
        return "low-leverage"
    n = rule.history_days
    if closed < n:
        return "short-history"
    days, close, usd = (part[closed - n:closed] for part in (coin.t_ms, coin.close, coin.usd))
    if int(days[-1]) - int(days[0]) != (n - 1) * DAY_MS or not (np.isfinite(close).all() and np.isfinite(usd).all() and (close > 0).all()):
        return "hole-in-history"
    if not (usd > 0).all():
        return "days-without-trade"                                  # some exchanges give flat days from before a coin was there
    traded = float(np.median(usd[-rule.median_days:]))
    if traded < rule.min_usd_a_day:
        return "too-little-trade"
    return Place(name, strength(rule, close), traded)


def lists(rule: SelectionRule, coins: Mapping[str, Coin], at_ms: int) -> Lists:
    """The two lists at a moment. Equal strength goes by name. A coin that had no closed day yet is not mentioned."""
    places, out = [], {}
    for name in sorted(coins):
        closed = int(np.searchsorted(coins[name].t_ms, at_ms - DAY_MS, side="right"))
        if not closed:
            continue
        place = _place(rule, name, coins[name], closed, at_ms)
        if isinstance(place, str):
            out[name] = place
        else:
            places.append(place)
    if rule.largest is not None:
        places.sort(key=lambda p: (-p.usd_a_day, p.coin))
        out |= dict.fromkeys((p.coin for p in places[rule.largest:]), "not-among-the-largest")
        del places[rule.largest:]
    return Lists(tuple(sorted(places, key=lambda p: (-p.strength, p.coin))), tuple(sorted(places, key=lambda p: (p.strength, p.coin))), out)


def most_traded(chosen: Lists) -> Lists:
    """The yardstick: the same coins by trade, without an opinion on strength."""
    by_trade = tuple(sorted(chosen.long, key=lambda p: (-p.usd_a_day, p.coin)))
    return Lists(by_trade, by_trade, chosen.out)
