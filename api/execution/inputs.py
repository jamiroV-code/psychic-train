"""Everything that one decision had, in one thing that can be written down, and read back to decide the same again. Nothing else reaches the decider."""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

import numpy as np
from pydantic import Field, model_validator

from api.analytics.strategies import selection
from api.analytics.strategies.book import SPOT, Memory, Seen
from api.analytics.strategies.room import Compass, Leg
from api.analytics.strategies.rules import Bars
from api.analytics.strategies.spot_season import Spot
from api.execution import canonical
from api.execution.candles import DAY, HOUR, Candles, columns
from api.execution.rules import RuleSet
from api.execution.types import Digest, Strict

Hole = float | None
LATE = 25                                                            # hours without a payment: then holding has no known cost, as in the replay
LATE_NOW = 3                                                         # the exchange itself is asked, so there a payment is never long in coming


class Fact(Strict):
    """What the exchange says of a coin at this moment. `leverage`: the largest one, with the moment from which we know it."""
    size_decimals: int = Field(ge=0, le=8)
    leverage: tuple[tuple[int, float], ...]
    leaving_ms: int | None = None
    third_party: bool = False
    passive_only: bool = False


class CoinIn(Strict):
    fact: Fact
    mark: float = Field(gt=0, allow_inf_nan=False)
    high: list[Hole]
    low: list[Hole]
    close: list[Hole]
    volume: list[Hole]
    rate: list[Hole]

    @model_validator(mode="after")
    def whole(self):
        if len({len(x) for x in (self.high, self.low, self.close, self.volume)}) != 1:
            raise ValueError("the same days of every column")
        return self


class SpotIn(Strict):
    fact: Fact
    mark: float = Field(gt=0, allow_inf_nan=False)
    close: Hole
    amount: float = Field(ge=0)
    kept: float = Field(ge=0)


class Reading(Strict):
    """Of the compass of the site: the state, when it was worked out, the version of the model, and whether every source behind it may feed a trade (D6)."""
    state: str
    t_ms: int
    version: Digest
    allowed: bool


class LegIn(Strict):
    strategy: str
    coin: str
    side: int
    size: float
    share: float
    room: float
    stop: float
    since_ms: int
    best: float
    held: float                                                      # coins that are really there


class Inputs(Strict):
    t_ms: int
    code: str
    rules: RuleSet
    compass: Reading | None
    coins: dict[str, CoinIn]
    spot: dict[str, SpotIn]
    legs: list[LegIn]                                                # in the order in which they were opened: who comes first matters when a limit is nearly full
    last: list[tuple[str, str, int]]
    equity: float
    spot_cash: float
    spot_equity: float
    braking: bool
    paused: list[str]                                                # who may open nothing, for whatever reason

    @property
    def day_ms(self) -> int:
        """The day that closed last."""
        return self.t_ms // DAY * DAY - DAY

    def raw(self) -> bytes:
        return canonical.text(self.model_dump(mode="json")).encode("ascii")

    @property
    def memory(self) -> Memory:
        return Memory({(x.strategy, x.coin): Leg(x.side, x.size, x.share, x.room, x.stop, x.since_ms, x.best) for x in self.legs}, {(s, c): side for s, c, side in self.last})

    @property
    def held(self) -> dict[tuple[str, str], float]:
        return {(x.strategy, x.coin): x.held for x in self.legs}

    def read_compass(self) -> Compass | None:
        """None when it is of another version, a model that was not tested with this strategy, or stands on a source that may not feed a trade."""
        r = self.compass
        if r is None or not r.allowed or r.version != self.rules.compass_version:
            return None
        age = (self.t_ms - r.t_ms) / HOUR
        return Compass(r.state, age) if 0 <= age <= self.rules.compass_age_hours else None

    def seen(self) -> Seen:
        """The same thing that the replay gives to the same decider."""
        days = lambda n: self.day_ms - DAY * np.arange(n - 1, -1, -1, dtype="int64")  # noqa: E731
        bars = {c: Bars(days(len(x.close)), *(np.array(getattr(x, f), "float64") for f in ("high", "low", "close"))) for c, x in self.coins.items()}
        return Seen(self.day_ms, bars, {c: rates(x.rate, LATE_NOW) for c, x in self.coins.items()}, self.lists(), self.read_compass(),
                    {c: float("nan") if s.close is None else s.close for c, s in self.spot.items()}, self.t_ms)

    def lists(self) -> selection.Lists:
        some = {}
        for name, x in self.coins.items():
            close, volume = (np.array(getattr(x, f), "float64") for f in ("close", "volume"))
            good = np.isfinite(close)
            if good.any():
                t = self.day_ms - DAY * np.arange(len(close) - 1, -1, -1, dtype="int64")
                some[name] = selection.Coin(t[good], close[good], (close * volume)[good], x.fact.leverage, None if x.fact.leaving_ms is None else 0, x.fact.third_party)            # it was told, whenever it leaves
        return selection.lists(self.rules.selection, some, self.t_ms)


def rates(rate: list[Hole], late: int = LATE) -> list[float]:
    """Up to the newest payment that is there, unless that is old; a hole stays a hole."""
    there = [k for k, r in enumerate(rate) if r is not None]
    return [float("nan") if r is None else r for r in rate[:there[-1] + 1]] if there and there[-1] >= len(rate) - late else []


def back(rules: RuleSet) -> int:
    """Days of every coin that the rules look at, and one more."""
    return max([rules.selection.history_days, *(s.what.rule.history_days for n, s in rules.strategies.items() if n in rules.order)]) + 1


def gather(rules: RuleSet, candles: Candles, facts: Mapping[str, Fact], marks: Mapping[str, float], *, t_ms: int, code: str, compass: Reading | None, memory: Memory,
           held: Mapping[tuple[str, str], float], equity: float, spot: Mapping[str, Spot], spot_cash: float, spot_equity: float, braking: bool, paused: Collection[str]) -> Inputs:
    """`facts` and `marks`: a perpetual by its coin, spot as `BTC-spot`. A coin without a price now takes no part, except when something is held in
    it: then there is no decision, and the caller waits (`price-missing`)."""
    missing = [c for (_, c), size in held.items() if size and (c not in marks or c not in facts)] + [c for c in rules_spot(rules) if f"{c}-spot" not in marks or f"{c}-spot" not in facts]
    if missing:
        raise ValueError(f"price-missing: {', '.join(sorted(set(missing)))}")
    n, hours = back(rules), rules.funding_hours + LATE
    trend = rules.strategies.get("trend_legs")
    hours = max(hours, trend.what.rule.funding.hours + LATE if trend and trend.what.rule.funding else 0)
    coins: dict[str, Any] = {}
    for c in sorted(facts):
        if c.endswith("-spot") or c not in marks:
            continue
        days = columns(candles.last(c, "day", t_ms, n), "day")
        if any(v is not None for v in days["close"]):
            coins[c] = CoinIn(fact=facts[c], mark=marks[c], **days, rate=columns(candles.last(c, "hour", t_ms, hours), "hour")["rate"])
    if unknown := sorted({c for (_, c), size in held.items() if size and c not in coins} | {c for (_, c) in memory.legs if c not in coins}):
        raise ValueError(f"candles-missing: {', '.join(unknown)}")     # something is held and nobody knows its days
    money = {c: SpotIn(fact=facts[f"{c}-spot"], mark=marks[f"{c}-spot"], close=columns(candles.last(f"{c}-spot", "day", t_ms, 1), "day")["close"][0],
                       amount=spot[c].amount if c in spot else 0.0, kept=spot[c].kept if c in spot else 0.0) for c in rules_spot(rules)}
    return Inputs(t_ms=t_ms, code=code, rules=rules, compass=compass, coins=coins, spot=money, equity=equity, spot_cash=spot_cash, spot_equity=spot_equity, braking=braking,
                  paused=sorted(paused), last=[(s, c, side) for (s, c), side in memory.last.items()],
                  legs=[LegIn(strategy=s, coin=c, held=held[s, c], **leg._asdict()) for (s, c), leg in memory.legs.items()])


def rules_spot(rules: RuleSet) -> list[str]:
    return sorted(rules.strategies[SPOT].what.rule.weights) if SPOT in rules.strategies else []
