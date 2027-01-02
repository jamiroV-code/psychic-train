"""What a replay is asked to do (Step 5 spec (b)). Nothing that decides the outcome has a hidden default: leverage, exposure,
costs and the newest load that may be read are always given. Reads nothing; what depends on the store is checked by the reader."""
from __future__ import annotations

from collections.abc import Callable
import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from api.analytics.backtest.xs_factor.rules import Factor
from api.analytics.strategies.book import Book
from api.analytics.strategies.book_rules import Fall, Funding, Limits, Shock
from api.analytics.strategies.room import RoomRule
from api.analytics.strategies.rules import Adding, Exit, Trail
from api.analytics.strategies.selection import SelectionRule
from api.analytics.strategies.spot_season import SpotSeason
from api.analytics.strategies.strong_weak import StrongWeak
from api.analytics.strategies.trend_legs import FundingBrake, TrendLegs
from api.models.direction import AnyLane, DirectionConfig, FastSettings, StrictModel

EXCHANGE_CLOSE_DELAY = dt.time(0, 1)                              # a bar counts as known one minute after its close
Finite = Annotated[float, Field(allow_inf_nan=False)]
Above0 = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Name = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:@/-]{0,119}$")]


class SpecError(ValueError):
    """A refused description; `code` is stable."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code


class Period(StrictModel):
    """Whole UTC days, both included."""
    start: dt.date
    end: dt.date

    @model_validator(mode="after")
    def ordered(self):
        if self.start > self.end:
            raise ValueError("The period ends before it starts")
        return self


class Execution(StrictModel):
    """At the next open, or in equal parts over the next `twap_bars` hours."""
    mode: Literal["next_open", "twap"]
    twap_bars: int | None = Field(default=None, ge=2, le=24)
    latency_bars: int = Field(ge=0, le=23)

    @model_validator(mode="after")
    def matched(self):
        if (self.mode == "twap") != (self.twap_bars is not None):
            raise ValueError("twap_bars belongs to twap")
        if self.latency_bars + (self.twap_bars or 1) > 24:
            raise ValueError("The last part must be filled before the next decision, a day later")
        return self


class Margin(StrictModel):
    mode: Literal["isolated"]
    leverage: Above0


class Sizing(StrictModel):
    gross_exposure: Above0
    mode: Literal["compounding", "fixed_notional"]


class Leg(StrictModel):
    instrument: Name
    weight: Finite


class LaneSignal(StrictModel):
    """The state of one lane of the compass: +1, 0 or -1."""
    lane: AnyLane


class SignalStep(StrictModel):
    """One calculation of Step 2. `inputs`: the stored series for every role but the first."""
    op: Literal["log_return", "rolling_zscore", "rolling_beta", "spread", "threshold_band"]
    params: dict[str, bool | int | float]
    inputs: dict[str, Name] = Field(default_factory=dict)


class TargetSeries(StrictModel):
    """A position between -1 and 1 per moment: a stored series as it is, or after `steps`. `max_age_hours`: how long after the moment
    it is about the newest value still counts."""
    series: Name
    steps: list[SignalStep] = Field(default_factory=list, max_length=8)
    max_age_hours: int = Field(ge=1, le=24 * 31)


class Hedge(StrictModel):
    """The coin that takes away the common movement, by the beta of daily returns over the last `window_days`."""
    instrument: Name
    window_days: int = Field(ge=20, le=365)


class _Backtest(StrictModel):
    """`venue`: whose prices, fees and spot pairs. `ingest_cutoff`: the newest load of the store that may be read.
    `after_liquidation`: what is left of the margin is lost (careful), or as the exchange does it: it stays with the trader, unless
    less than two thirds of the maintenance margin is left."""
    v: Literal[1]
    period: Period
    venue: Literal["hyperliquid", "binance"]
    decision_time: dt.time
    execution: Execution
    margin: Margin
    sizing: Sizing
    initial_equity: Above0
    ingest_cutoff: int = Field(ge=1)
    after_liquidation: Literal["all_lost", "by_the_exchange"] = "all_lost"


class DirectionSingle(_Backtest):
    """One coin, held by the state of one lane."""
    kind: Literal["direction_single"]
    instrument: Name
    direction_config: DirectionConfig
    signal_lane: AnyLane
    short_policy: Literal["flat", "short"] = "flat"
    degraded_policy: Literal["flat", "hold"] = "flat"              # when the lane has no reading

    @property
    def instruments(self) -> tuple[str, ...]:
        return (self.instrument,)


class Basket(_Backtest):
    """Up to twenty coins with fixed weights, and optionally one more that takes away their common movement. One signal moves them
    together: at -1 every side is turned around (`short`), or nothing is held (`flat`). One liquidated coin closes all."""
    kind: Literal["basket"]
    legs: list[Leg] = Field(min_length=2, max_length=20)
    hedge: Hedge | None
    signal: LaneSignal | TargetSeries
    direction_config: DirectionConfig | None
    short_policy: Literal["flat", "short"]
    degraded_policy: Literal["flat", "hold"] = "flat"              # when the signal has no value; without a beta always flat

    @model_validator(mode="after")
    def whole(self):
        names = self.instruments
        if len(set(names)) != len(names):
            raise ValueError("Every instrument once")
        if abs(sum(abs(leg.weight) for leg in self.legs) - 1) > 1e-9:
            raise ValueError("The weights without their sign add up to 1")
        if isinstance(self.signal, LaneSignal) != (self.direction_config is not None):
            raise ValueError("A lane needs the compass model it is calculated with, a series has none")
        return self

    @property
    def instruments(self) -> tuple[str, ...]:
        return (*(leg.instrument for leg in self.legs), *((self.hedge.instrument,) if self.hedge else ()))


for _rules in (Adding, Exit, Trail, RoomRule, SelectionRule, SpotSeason, TrendLegs, FundingBrake, StrongWeak, Shock, Funding, Limits, Fall):
    _rules.__pydantic_config__ = ConfigDict(extra="forbid")          # the folder of the strategies is pure and knows no pydantic


class BookSizing(StrictModel):
    """A leg is a part of the money of its strategy: of what that money was at the start (`fixed_notional`), or is now."""
    mode: Literal["compounding", "fixed_notional"]


class StateSignal(StrictModel):
    """The state of the market (RG1 to RG6), which needs the fast lane."""
    long_rule: Literal["both", "no_objection"]
    fast: FastSettings


class Averages(StrictModel):
    """"up" or "down", from two averages of daily closes: what stands in the place of the compass in a comparison."""
    coin: Name
    short: int = Field(ge=1)
    long: int = Field(ge=2)


class TrendLegsPart(StrictModel):
    """`share`: the part of the perpetual money that this strategy works with. The owner sets it."""
    share: Above0
    rule: TrendLegs


class StrongWeakPart(StrictModel):
    share: Above0
    rule: StrongWeak


class SpotPart(StrictModel):
    """A pocket of its own, always with Hyperliquid's spot fees. No money goes from one pocket to the other."""
    money: Above0
    rule: SpotSeason


class WildHour(StrictModel):
    """How much worse than its trigger a stop is filled in an hour that moves more than `move`; `worse` names coins, `others` is for the rest."""
    move: Above0
    worse: dict[Name, Above0]
    others: Above0


class LossBudget(StrictModel):
    """Falls of a strategy from its own top. Reported, never acted on: going on after a pause needs a signature."""
    warn: Above0
    pause: Above0


class StrategyBook(_Backtest):
    """One or more strategies on one account: perpetuals, long and short, and a pocket of spot. `initial_equity` is the perpetual money.
    `order`: which strategy goes first when two want opposite sides, fixed beforehand."""
    kind: Literal["strategy_book"]
    sizing: BookSizing
    coins: list[Name] = Field(min_length=1, max_length=1_200)
    order: list[Literal["trend_legs", "strong_weak"]]
    trend_legs: TrendLegsPart | None
    strong_weak: StrongWeakPart | None
    spot_season: SpotPart | None
    compass: LaneSignal | StateSignal | Averages
    direction_config: DirectionConfig | None
    room: RoomRule | None
    selection: SelectionRule | None
    select_by: Literal["strength", "trade"] | None                   # `trade`: the most traded coins, to see what the choice adds
    limits: Limits
    funding_hours: int = Field(ge=1, le=24 * 14)                     # over how many hours the limits look at funding
    fall: Fall | None
    wild_hour: WildHour | None
    loss_budget: LossBudget
    late_hours: int = Field(ge=1, le=23)                             # the run in which opening and enlarging come so much later

    @model_validator(mode="after")
    def whole(self):
        there = [name for name in ("trend_legs", "strong_weak") if getattr(self, name)]
        if sorted(self.order) != sorted(there) or not (there or self.spot_season):
            raise ValueError("`order` names every perpetual strategy that is there, once")
        if there and not (self.room and self.selection and self.select_by):
            raise ValueError("A perpetual strategy needs room and a choice of coins")
        if sum(getattr(self, name).share for name in there) > 1 + 1e-9:
            raise ValueError("The strategies together work with at most all the money")
        if len(set(self.coins)) != len(self.coins):
            raise ValueError("Every coin once")
        if isinstance(self.compass, Averages) == (self.direction_config is not None):
            raise ValueError("A lane or a state needs the compass model it is calculated with, two averages have none")
        if self.late_hours + self.execution.latency_bars + (self.execution.twap_bars or 1) > 24:
            raise ValueError("Also the late run is filled before the next decision")
        if self.loss_budget.warn > self.loss_budget.pause:
            raise ValueError("The warning comes before the pause")
        return self

    @property
    def instruments(self) -> tuple[str, ...]:
        return tuple(self.coins)

    @property
    def rules(self) -> dict[str, TrendLegs | StrongWeak]:
        return {name: getattr(self, name).rule for name in self.order}

    @property
    def book(self) -> Book:
        """What the decider asks."""
        return Book(tuple(self.order), self.rules, {name: getattr(self, name).share for name in self.order}, self.initial_equity,
                    self.sizing.mode == "fixed_notional", self.margin.leverage, self.limits, self.funding_hours, self.room, self.fall,
                    self.spot_season.rule if self.spot_season else None)


class XsFactor(_Backtest):
    """The momentum factor. `coins`: every contract the exchange ever had, also those that are gone; who takes part is decided anew every day."""
    kind: Literal["xs_factor"]
    coins: list[Name] = Field(min_length=10, max_length=1_200)
    factor: Factor

    @model_validator(mode="after")
    def whole(self):
        if len(set(self.coins)) != len(self.coins):
            raise ValueError("Every coin once")
        if self.factor.hedge == "btc_beta" and "BTC" not in self.coins:
            raise ValueError("The hedge is Bitcoin, which is not among the coins")
        at = dt.time(1) if self.venue == "binance" or self.factor.rebalance == "weekly_saturday" else dt.time(17)
        if self.decision_time != at:
            raise ValueError(f"This version decides at {at:%H:%M}")
        if self.execution != Execution(mode="next_open", latency_bars=0):
            raise ValueError("The factor is filled at the next open")
        if self.sizing.gross_exposure != 1.0 or self.margin.leverage != 2.0:
            raise ValueError("The factor holds 1.0 times the account, long and short together, with leverage 2 per coin")
        return self

    @property
    def direction_config(self) -> None:
        return None

    @property
    def instruments(self) -> tuple[str, ...]:
        return tuple(self.coins)


AnySpec = DirectionSingle | Basket | StrategyBook | XsFactor
BacktestSpec = Annotated[AnySpec, Field(discriminator="kind")]
_ADAPTER: TypeAdapter[AnySpec] = TypeAdapter(BacktestSpec)

# What the store can answer for a moment in the past: the sources made from daily bars (`direction_sources.price_sources`) and
# the reviewed FRED ones. By name, because the modules that calculate them need pandas; a test holds the two together.
SOURCES = frozenset(
    [f"btc.{period}.{feature}" for period in ("1d", "1w", "1m", "1q", "1y") for feature in ("close", "change", "sma12", "rsi14")]
    + ["ethbtc.1w.ratio", "btc.200d.distance"]
    + [entry["id"] for entry in json.loads((Path(__file__).parent.parent / "direction_source_list.json").read_text(encoding="utf-8"))])


def parse(text: str | bytes) -> AnySpec:
    """A description from JSON, or a `SpecError`."""
    try:
        return _ADAPTER.validate_json(text)
    except ValidationError as e:
        first = e.errors(include_input=False, include_url=False)[0]
        where = ".".join(str(p) for p in first["loc"])
        code = ("cross-margin-unsupported" if where.endswith("margin.mode") else
                "ingest-cutoff-required" if where.endswith("ingest_cutoff") else "validation-error")
        raise SpecError(code, f"{where}: {first['msg']}") from None


def check(spec: AnySpec, max_leverage: Callable[[str, dt.date], float]) -> None:
    """What the fields say together. `max_leverage`: the most the exchange allows for an instrument on a day."""
    if spec.decision_time.tzinfo is not None or spec.decision_time < EXCHANGE_CLOSE_DELAY:
        raise SpecError("clock-before-availability", "the bar of a day is known at 00:01 UTC; give a time from there on, without a zone")
    leverage = spec.margin.leverage
    gross = (spec.limits.gross or 0.0) if spec.kind == "strategy_book" else spec.sizing.gross_exposure
    if gross > leverage:
        raise SpecError("gross-above-leverage", f"{gross} times the account asks more than leverage {leverage} gives")
    for name in spec.instruments:
        most = max_leverage(name, spec.period.start)
        if leverage > most:
            raise SpecError("leverage-exceeds-tier", f"{name}: at most {most} on {spec.period.start}")
    if spec.direction_config is not None:
        for source in (i for i in spec.direction_config.inputs if i.contribute):
            if source.source_id not in SOURCES:
                raise SpecError("unsupported-source", source.source_id)
            if source.suggestion is None:
                raise SpecError("missing-suggestion-rule", source.source_id)


def digest(spec: AnySpec) -> str:
    """The name of this exact description."""
    return hashlib.sha256(text(spec).encode()).hexdigest()


def text(spec: AnySpec) -> str:
    """This exact description in the one way it is written."""
    return json.dumps(spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
