"""The rule set that the owner signs, and what of it is in force at a moment. Pure.

What gives more room counts 24 hours after the signature, what gives less at once. Every field is held against what was in force at the moment of the
signature, so an increase that is still waiting falls away with the next signature. Per field it stands below which direction gives less (`LESS`);
a field without such a direction, and every rule of a strategy, always waits: until then the old one holds."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from functools import lru_cache
import json
import math
from typing import Annotated, Any, Literal

from pydantic import ConfigDict, Field, ValidationError, model_validator

from api.analytics.strategies.book import SPOT, Book
from api.analytics.strategies.book_rules import Fall, Funding, Limits, Shock
from api.analytics.strategies.room import RoomRule
from api.analytics.strategies.rules import Adding, Exit, Trail
from api.analytics.strategies.selection import SelectionRule
from api.analytics.strategies.spot_season import SpotSeason
from api.analytics.strategies.strong_weak import StrongWeak
from api.analytics.strategies.trend_legs import FundingBrake, TrendLegs
from api.execution import canonical
from api.execution.types import Digest, Strict

WAITS_MS = 86_400_000
LARGEST_GROSS = 1.0                                                  # D-55, point 7: also with a signature
Part = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Dollars = Annotated[float, Field(ge=0, allow_inf_nan=False)]
KINDS = {"trend_legs": TrendLegs, "strong_weak": StrongWeak, SPOT: SpotSeason}

for _rule in (Adding, Exit, Trail, FundingBrake, TrendLegs, StrongWeak, SpotSeason, SelectionRule, RoomRule, Shock, Funding, Limits, Fall):
    _rule.__pydantic_config__ = ConfigDict(extra="forbid", strict=True)                       # the folder of the strategies is pure and knows no pydantic


class RulesRefused(ValueError):
    """`str()` is the code."""


class Grade(Strict):
    """Why this strategy may trade: a grade of Step 6, the owner's own choice, or nothing yet (then only without money)."""
    kind: Literal["none", "grade", "owner"]
    report_sha256: Digest | None


class What(Strict):
    """The tested description and its rule belong together and change together."""
    spec_sha256: Digest
    rule: TrendLegs | StrongWeak | SpotSeason
    grade: Grade


class Strategy(Strict):
    what: What
    share: Part                         # of the money of its pocket
    largest: Part                       # one position, of the money of its pocket
    warn: Part                          # its fall from its own top: a message, and a pause
    pause: Part
    orders_a_day: int = Field(ge=0)     # that open or enlarge
    turnover_a_week: float = Field(ge=0, allow_inf_nan=False)                                       # times its money
    wait_hours: float = Field(ge=0, allow_inf_nan=False)                                            # after a stop, in the same coin


class RuleSet(Strict):
    v: Literal[1]
    decision_time: str = Field(pattern=r"^([01]\d|2[0-3]):(4[5-9]|5\d)$")                          # UTC, at most 15 minutes before the hour
    perps_usd: Dollars
    spot_usd: Dollars
    strategies: dict[str, Strategy]
    order: tuple[str, ...]                                           # who goes first when two want one coin
    selection: SelectionRule
    room: RoomRule
    reductions: dict[str, Part]                                      # of the playbook: per state what is left of the room
    limits: Limits
    funding_hours: int = Field(ge=1, le=336)
    leverage: float
    fall: Fall
    lose_usd: Dollars                                                # of the money the owner put in, at most; then everything closes, for good
    closes_at_fall: Part
    day_nothing_new: Part
    day_closes: Part
    band_open: Annotated[float, Field(gt=0, le=0.05)]
    band_close: Annotated[float, Field(gt=0, le=0.10)]
    outage_locks_s: int = Field(ge=60, le=86_400)
    compass_version: Digest
    compass_age_hours: Annotated[float, Field(gt=0, le=8)]
    required_feeds: tuple[str, ...]

    @model_validator(mode="after")
    def whole(self):
        if any(name not in KINDS or type(s.what.rule) is not KINDS[name] for name, s in self.strategies.items()):
            raise ValueError("a strategy with a rule of its own kind")
        if sorted(self.order) != sorted(set(self.strategies) - {SPOT}):
            raise ValueError("`order` names every strategy on perpetuals once")
        if sum(s.share for n, s in self.strategies.items() if n != SPOT) > 1 + 1e-9:
            raise ValueError("the strategies together work with at most all the money")
        if any(s.warn > s.pause for s in self.strategies.values()):
            raise ValueError("the message comes before the pause")
        if set(self.reductions) != set(self.room.table):
            raise ValueError("a reduction for every state that gives room, 1 where there is none")
        if self.leverage != 1.0:
            raise ValueError("leverage is 1.0")
        open_ = [n for n in Limits.__dataclass_fields__ if getattr(self.limits, n) is None]
        if open_:
            raise ValueError(f"every limit counts: {', '.join(open_)}")
        if self.limits.gross > LARGEST_GROSS:
            raise ValueError("all positions together are at most the account")
        if not (self.limits.one_strategy and self.limits.one_side):
            raise ValueError("one strategy per coin")
        if self.required_feeds:
            raise ValueError("no strategy waits for a feed of the site yet")
        if self.lose_usd > self.perps_usd:
            raise ValueError("nobody loses more than there is")
        if self.day_nothing_new > self.day_closes:
            raise ValueError("nothing new comes before closing")
        return self

    def book(self) -> Book:
        """What the decider of the strategies asks. Sizes are parts of the money that was given, never of a gain."""
        here = tuple(self.order)
        table = {state: (long * self.reductions[state], short * self.reductions[state]) for state, (long, short) in self.room.table.items()}
        spot = self.strategies.get(SPOT)
        return Book(here, {n: self.strategies[n].what.rule for n in here}, {n: self.strategies[n].share for n in here}, self.perps_usd, True, self.leverage, self.limits,
                    self.funding_hours, RoomRule(table, self.room.max_age_hours), self.fall, spot.what.rule if spot else None)


def read(raw: bytes) -> RuleSet:
    try:
        return RuleSet.model_validate_json(raw)
    except (ValidationError, RecursionError) as e:
        raise RulesRefused("rules-not-whole") from e


def dump(rules: RuleSet) -> dict[str, Any]:
    return json.loads(canonical.text(rules.model_dump(mode="json")))


def digest(rules: RuleSet) -> str:
    return canonical.digest(dump(rules))


# ---------------------------------------------------------------- what gives less room

WHOLE = {"strategies.*.what", "selection", "order", "required_feeds", "limits.shock.not_alone"}              # one thing, however much stands in it
# The sizes of the shocks wait: a larger crash counts a short as a larger gain, so it gives the longs beside it more room.
LESS: dict[str, Literal["smaller", "larger", "waits"]] = {
    "v": "waits", "decision_time": "waits", "perps_usd": "smaller", "spot_usd": "smaller", "order": "waits", "selection": "waits", "required_feeds": "waits",
    "strategies.*.what": "waits", "strategies.*.share": "smaller", "strategies.*.largest": "smaller", "strategies.*.warn": "smaller", "strategies.*.pause": "smaller",
    "strategies.*.orders_a_day": "smaller", "strategies.*.turnover_a_week": "smaller", "strategies.*.wait_hours": "larger",
    "room.table.*.*": "smaller", "room.max_age_hours": "smaller", "reductions.*": "smaller", "funding_hours": "waits", "leverage": "smaller",
    "limits.one_side": "waits", "limits.one_strategy": "waits", "limits.gross": "smaller", "limits.shorts": "smaller", "limits.funding.long": "smaller", "limits.funding.short": "smaller",
    "limits.shock.limit": "smaller", "limits.shock.crash.*": "waits", "limits.shock.crash_others": "waits", "limits.shock.shorts_that_stay": "smaller",
    "limits.shock.rise.*": "waits", "limits.shock.rise_others": "waits", "limits.shock.one_coin": "larger", "limits.shock.not_alone": "waits",
    "limits.change_usd": "waits", "limits.change_part": "waits", "limits.order_usd": "waits",
    "fall.on": "smaller", "fall.off": "smaller", "fall.room": "smaller", "lose_usd": "smaller", "closes_at_fall": "smaller", "day_nothing_new": "smaller", "day_closes": "smaller",
    "band_open": "smaller", "band_close": "waits", "outage_locks_s": "smaller", "compass_version": "waits", "compass_age_hours": "smaller",
}


def _fits(path: tuple[str, ...], pattern: str) -> bool:
    parts = pattern.split(".")
    return len(parts) == len(path) and all(p in ("*", x) for p, x in zip(parts, path))


def _leaves(what: Any, path: tuple[str, ...] = ()) -> Iterable[tuple[tuple[str, ...], Any]]:
    if path and any(_fits(path, p) for p in WHOLE) or not isinstance(what, (dict, list)):
        yield path, what
        return
    for name, value in (what.items() if isinstance(what, dict) else enumerate(what)):
        yield from _leaves(value, (*path, str(name)))


@lru_cache(maxsize=1024)
def direction(path: tuple[str, ...]) -> str:
    """Which way gives less room. A field that is not in the table is an error of ours, and refuses."""
    for pattern, way in LESS.items():
        if _fits(path, pattern):
            return way
    raise RulesRefused("field-without-a-direction")


Flat = dict[tuple[str, ...], Any]


def flat(rules: RuleSet) -> Flat:
    return dict(_leaves(dump(rules)))


def _less(now: Flat, new: Flat) -> Flat:
    """What is in force directly after the signature: of every field what gives the least. A name that is new waits with the rest."""
    out = dict(now)
    for path, old in now.items():
        way, value = direction(path), new[path]
        if way != "waits" and (value < old if way == "smaller" else value > old):
            out[path] = value
    return out


def why_not(now: RuleSet | None, new: RuleSet) -> str | None:
    """Why a rule set cannot follow on the one that is in force. Nothing that holds positions disappears by a signature: its share goes to zero,
    or it is closed with the button."""
    if now is None:
        return None
    gone = {p for p, _ in _leaves(dump(now))} - {p for p, _ in _leaves(dump(new))}
    return None if not gone else "strategy-missing" if set(now.strategies) - set(new.strategies) else "names-differ"


def flat_in_force(signed: Iterable[tuple[Flat, int]], now_ms: int) -> Flat | None:
    now: Flat | None = None
    waiting: tuple[Flat, int] | None = None
    for new, t in signed:
        if t > now_ms:
            break
        if waiting and t >= waiting[1]:
            now = waiting[0]
        now = new if now is None else _less(now, new)
        waiting = (new, t + WAITS_MS)
    return waiting[0] if waiting and now_ms >= waiting[1] else now


def in_force(signed: Sequence[tuple[RuleSet, int]], now_ms: int) -> RuleSet | None:
    """`signed`: every approved rule set with the moment of its signature, oldest first. The first one counts at once: there was nothing to be larger than."""
    got = flat_in_force([(flat(r), t) for r, t in signed], now_ms)
    if got is None:
        return None
    out = next(d for r, _ in signed if set(_flat_names(d := dump(r))) == set(got))                  # one that has just these names gives the form
    for path, value in got.items():
        at: Any = out
        for name in path[:-1]:
            at = at[int(name) if isinstance(at, list) else name]
        at[int(path[-1]) if isinstance(at, list) else path[-1]] = value
    return RuleSet.model_validate_json(canonical.text(out))


def _flat_names(what: dict[str, Any]) -> Iterable[tuple[str, ...]]:
    return (path for path, _ in _leaves(what))


def room_it_gives(rules: Flat) -> Mapping[tuple[str, ...], float]:
    """Every field with a direction as a number that grows with the room it gives; to hold two rule sets against each other."""
    return {path: (-1.0 if direction(path) == "larger" else 1.0) * float(value) for path, value in rules.items()
            if direction(path) != "waits" and isinstance(value, (int, float)) and math.isfinite(value)}
