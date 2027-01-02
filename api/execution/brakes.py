"""The brakes of the account: the floor of the trial, the fall from the top, the day, and the budget of each strategy. Pure.

All of it comes from the events, so a restart forgets nothing. Money that the owner puts in or takes out is an event of its own and moves the floor, the
top and the start of the day with it: it is no gain and no loss. Amounts are whole millionths of a dollar."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType

from api.analytics.strategies.book import SPOT
from api.execution.rules import RuleSet
from api.execution.state import OVER, State
from api.execution.types import Event, New

DAY, MICRO = 86_400_000, 1_000_000
DAY_LOSS, BUDGET, FALL = "day-loss", "budget", "fall"


def micro(usd: float) -> int:
    return round(usd * MICRO)


@dataclass(frozen=True)
class Brakes:
    equity: int | None = None                                        # of the perpetual account at the newest look
    top: int = 0
    day: int = -1
    day_start: int = 0
    given: int = 0                                                   # the money of the owner that is in it: what was there first, and put in less taken out
    braking: bool = False
    results: Mapping[str, tuple[int, int]] = field(default_factory=lambda: MappingProxyType({}))    # per strategy what it earned until now, and its top
    warned: frozenset[str] = frozenset()
    spent_up: frozenset[str] = frozenset()                           # paused because the budget was used up
    fell: bool = False                                               # closed by the fall from the top, and not opened since
    day_hit: int = -1                                                # the day on which the loss of the day stopped what is new

    @property
    def fall(self) -> float:
        return 0.0 if self.equity is None or self.top <= 0 else max(0.0, 1 - self.equity / self.top)

    @property
    def day_loss(self) -> float:
        return 0.0 if self.equity is None or self.day_start <= 0 else max(0.0, 1 - self.equity / self.day_start)

    def spent(self, strategy: str, money: float) -> float:
        """How far a strategy fell from its own top, as a part of the money it was given."""
        now, top = self.results.get(strategy, (0, 0))
        return (top - now) / micro(money) if money > 0 else 1.0 if top > now else 0.0


def apply(b: Brakes, e: Event) -> Brakes:
    match e.kind:
        case "looked":
            equity, day = e.body["equity_micro"], max(e.t_ms // DAY, b.day)                         # a clock that was put back begins no new day
            top = equity if b.equity is None else max(b.top, equity)
            results = {n: (r, max(r, b.results.get(n, (0, 0))[1])) for n, r in e.body["results_micro"].items()}
            return replace(b, equity=equity, top=top, day=day, day_start=b.day_start if day == b.day else b.equity if b.equity is not None else equity, braking=e.body["braking"],
                           given=equity if b.equity is None else b.given,
                           results=dict(b.results) | results)
        case "counted":                                              # the first money: money that comes after it moves the floor, also before the first look
            usd = e.body["perps_micro"]
            return replace(b, equity=usd, top=usd, day=e.t_ms // DAY, day_start=usd, given=usd)
        case "moved" if b.equity is not None:
            usd, now = e.body["usd_micro"], b.equity + e.body["usd_micro"]
            # The top and the start of the day keep their distance in parts. Who takes money out takes the gain first.
            top, start = ((x * now // b.equity for x in (b.top, b.day_start)) if b.equity > 0 and now > 0 else (max(now, 0),) * 2)
            return replace(b, equity=now, top=top, day_start=start, given=b.given + (usd if usd > 0 else min(0, usd + max(0, b.equity - b.given))))
        case "strategy_paused" if e.body["code"] == BUDGET:
            return replace(b, spent_up=b.spent_up | {e.body["strategy"]})
        case "locked" if e.body["code"] == FALL:
            return replace(b, fell=True)
        case "commanded" if e.body["refused"] is None and e.body["command"]["cmd"] == "reset" and b.fell:
            return replace(b, fell=False, top=b.equity or 0)         # the owner goes on from here: else it would close again at the next look
        case "warned":
            return replace(b, warned=b.warned | {e.body["strategy"]})
        case "throttled" if e.body["code"] == DAY_LOSS:
            return replace(b, day_hit=e.t_ms // DAY)
        case "commanded" if e.body["refused"] is None and e.body["command"]["cmd"] == "resume_strategy":
            return _again(b, e.body["command"]["strategy"])
    return b


def _again(b: Brakes, strategy: str | None) -> Brakes:
    """The owner lets a strategy go on whose budget was used up: it begins again from where it is, or it would pause at once. After any other pause the
    budget is what it was."""
    if strategy not in b.spent_up:
        return b
    return replace(b, results=dict(b.results) | {strategy: (b.results[strategy][0],) * 2}, warned=b.warned - {strategy}, spent_up=b.spent_up - {strategy})


def fold(events: Iterable[Event], b: Brakes | None = None) -> Brakes:
    b = b or Brakes()
    for e in events:
        b = apply(b, e)
    return b


def look(b: Brakes, rules: RuleSet, equity_usd: float, results_usd: Mapping[str, float]) -> New:
    """The account as it is now. The brake on the room goes on and off here, once, and the decider is told."""
    equity = micro(equity_usd)
    top = equity if b.equity is None else max(b.top, equity)
    braking = rules.fall.braking(b.braking, round(max(0.0, 1 - equity / top), 9) if top > 0 else 0.0)          # exactly on the line counts
    return New("looked", {"equity_micro": equity, "results_micro": {n: micro(r) for n, r in sorted(results_usd.items())}, "braking": braking})


def _at(part: float, line: float) -> bool:
    """Exactly on the line counts as reached; the last digit of a division does not decide about it."""
    return part >= line - 1e-9


def what_follows(b: Brakes, rules: RuleSet, state: State) -> list[New]:
    """After a look: what the account itself asks for. What holds already is not asked again."""
    if b.equity is None:
        return []
    out, stopped = [], DAY_LOSS in state.throttles
    lose = rules.perps_usd - rules.floor_usd                         # the owner signed this much, whatever was put in or taken out since
    if rules.floor_usd > 0 and b.equity <= b.given - micro(lose):
        out += [New("locked", {"code": OVER})] if not state.over else []
    elif not state.lock and _at(b.fall, rules.closes_at_fall):
        out.append(New("locked", {"code": FALL}))
    elif not state.lock and _at(b.day_loss, rules.day_closes):
        out.append(New("locked", {"code": DAY_LOSS}))
    if _at(b.day_loss, rules.day_nothing_new) and not (stopped and b.day == b.day_hit):                    # told once a day; also on the day after a bad one
        out.append(New("throttled", {"code": DAY_LOSS}))
    elif stopped and b.day > b.day_hit and not _at(b.day_loss, rules.day_nothing_new):                     # only a new day, not a price that came back
        out.append(New("eased", {"code": DAY_LOSS}))
    for name, s in rules.strategies.items():
        if name == SPOT:                                             # has no budget: its season decides, and a market that falls does not stop it
            continue
        spent = b.spent(name, s.share * rules.perps_usd)
        if _at(spent, s.pause) and name in state.started and name not in state.paused:
            out.append(New("strategy_paused", {"strategy": name, "code": BUDGET}))
        if _at(spent, s.warn) and name not in b.warned:
            out.append(New("warned", {"strategy": name}))
    return out
