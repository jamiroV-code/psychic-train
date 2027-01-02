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
DAY_LOSS, BUDGET = "day-loss", "budget"


def micro(usd: float) -> int:
    return round(usd * MICRO)


@dataclass(frozen=True)
class Brakes:
    equity: int | None = None                                        # of the perpetual account at the newest look
    top: int = 0
    day: int = -1
    day_start: int = 0
    moved: int = 0                                                   # put in less taken out, since the first look
    braking: bool = False
    results: Mapping[str, tuple[int, int]] = field(default_factory=lambda: MappingProxyType({}))    # per strategy what it earned until now, and its top
    warned: frozenset[str] = frozenset()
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
            equity, day = e.body["equity_micro"], e.t_ms // DAY
            top = equity if b.equity is None else max(b.top, equity)
            results = {n: (r, max(r, b.results.get(n, (0, 0))[1])) for n, r in e.body["results_micro"].items()}
            return replace(b, equity=equity, top=top, day=day, day_start=b.day_start if day == b.day else b.equity if b.equity is not None else equity, braking=e.body["braking"],
                           results=dict(b.results) | results)
        case "counted":                                              # the first money: money that comes after it moves the floor, also before the first look
            usd = e.body["perps_micro"]
            return replace(b, equity=usd, top=usd, day=e.t_ms // DAY, day_start=usd)
        case "moved" if b.equity is not None:
            usd = e.body["usd_micro"]
            return replace(b, equity=b.equity + usd, top=b.top + usd, day_start=b.day_start + usd, moved=b.moved + usd)
        case "warned":
            return replace(b, warned=b.warned | {e.body["strategy"]})
        case "throttled" if e.body["code"] == DAY_LOSS:
            return replace(b, day_hit=e.t_ms // DAY)
        case "commanded" if e.body["refused"] is None and e.body["command"]["cmd"] == "resume_strategy":
            return _again(b, e.body["command"]["strategy"])
    return b


def _again(b: Brakes, strategy: str | None) -> Brakes:
    """The owner lets a strategy go on: its budget begins again from where it is, or it would pause at once."""
    names = [strategy] if strategy else list(b.results)
    return replace(b, results=dict(b.results) | {n: (b.results[n][0],) * 2 for n in names if n in b.results}, warned=b.warned - set(names))


def fold(events: Iterable[Event], b: Brakes | None = None) -> Brakes:
    b = b or Brakes()
    for e in events:
        b = apply(b, e)
    return b


def look(b: Brakes, rules: RuleSet, equity_usd: float, results_usd: Mapping[str, float]) -> New:
    """The account as it is now. The brake on the room goes on and off here, once, and the decider is told."""
    equity = micro(equity_usd)
    top = equity if b.equity is None else max(b.top, equity)
    braking = rules.fall.braking(b.braking, 1 - equity / top if top > 0 else 1.0)
    return New("looked", {"equity_micro": equity, "results_micro": {n: micro(r) for n, r in sorted(results_usd.items())}, "braking": braking})


def _at(part: float, line: float) -> bool:
    """Exactly on the line counts as reached; the last digit of a division does not decide about it."""
    return part >= line - 1e-9


def what_follows(b: Brakes, rules: RuleSet, state: State) -> list[New]:
    """After a look: what the account itself asks for. What holds already is not asked again."""
    if b.equity is None:
        return []
    out, stopped = [], DAY_LOSS in state.throttles
    if b.equity <= micro(rules.floor_usd) + b.moved:
        out += [New("locked", {"code": OVER})] if not state.over else []
    elif not state.lock and _at(b.fall, rules.closes_at_fall):
        out.append(New("locked", {"code": "fall"}))
    elif not state.lock and _at(b.day_loss, rules.day_closes):
        out.append(New("locked", {"code": DAY_LOSS}))
    if not stopped and _at(b.day_loss, rules.day_nothing_new):
        out.append(New("throttled", {"code": DAY_LOSS}))
    elif stopped and b.day > b.day_hit and not _at(b.day_loss, rules.day_nothing_new):                     # only a new day, not a price that came back
        out.append(New("eased", {"code": DAY_LOSS}))
    for name, s in rules.strategies.items():
        spent = b.spent(name, s.share * (rules.spot_usd if name == SPOT else rules.perps_usd))
        if _at(spent, s.pause) and name in state.started and name not in state.paused:
            out.append(New("strategy_paused", {"strategy": name, "code": BUDGET}))
        if _at(spent, s.warn) and name not in b.warned:
            out.append(New("warned", {"strategy": name}))
    return out
