"""What is true now, worked out from the events and from nothing else. Pure: no clock, no file, no chance.

    DISARMED --arm--> ARMED <--> THROTTLED        any of these --locked, stop_all--> LOCKED --reset--> DISARMED
        ^------- disarm, a new start -------+

`throttles`, `paused`, `closing` and `started` stand beside the status, and survive a restart as the lock does."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Literal

from api.execution.types import Command, Event

EVERYTHING = "*"                                                     # `paused` and `closing` of all strategies together
BEGINNING = "0" * 64
REPLAY = "replay-mismatch"
OVER = "trial-over"                                                  # the floor was reached: everything closes, and it is never armed again
NOTHING: Mapping[str, str] = MappingProxyType({})
Status = Literal["DISARMED", "ARMED", "THROTTLED", "LOCKED"]


@dataclass(frozen=True)
class State:
    armed: bool = False
    lock: str | None = None                                          # the digest of the event that locked it
    lock_code: str | None = None
    mode: str | None = None
    rules: tuple[tuple[str, int], ...] = ()                          # every approved rule set with the moment of its signature, oldest first
    started: frozenset[str] = frozenset()
    paused: Mapping[str, str] = field(default_factory=lambda: NOTHING)                              # strategy, or all: why
    closing: frozenset[str] = frozenset()
    throttles: Mapping[str, str | None] = field(default_factory=lambda: NOTHING)                    # code: the digest it is about
    owner: str | None = None
    over: bool = False
    head: str = BEGINNING                                            # of the newest event that changed something here
    seq: int = 0
    decided_ms: int | None = None                                    # the newest day that was decided on

    @property
    def status(self) -> Status:
        if self.lock:
            return "LOCKED"
        return "DISARMED" if not self.armed else "THROTTLED" if self.throttles else "ARMED"

    def may_open(self, strategy: str) -> bool:
        """May this strategy open or enlarge something, as far as the state is concerned?"""
        return self.status == "ARMED" and not self.over and strategy in self.started and not {strategy, EVERYTHING} & (self.paused.keys() | self.closing)


def refusal(state: State, c: Command) -> str | None:
    """Why this command does nothing now; None when it is carried out. Its signature, age and nonce were looked at before."""
    if c.head != state.head:
        return "something-changed-since"
    needs = {"approve_rules": ("target",), "arm": ("target", "mode"), "reset": ("target",), "start_strategy": ("strategy",), "ack_replay_mismatch": ("target",)}.get(c.cmd, ())
    may = (*needs, "strategy") if c.cmd == "resume_strategy" else needs
    given = {name for name in ("target", "strategy", "mode") if getattr(c, name) is not None}
    if not set(needs) <= given or given - set(may):
        return "fields-do-not-fit"
    match c.cmd:
        case "approve_rules":
            return "disarm-first" if state.armed and not state.lock else None
        case "arm":
            if state.lock:
                return "locked"
            if state.armed:
                return "already-armed"
            if state.over:
                return OVER
            if c.mode != "dry_run":
                return "mode-not-built"
            return None if state.rules and state.rules[-1][0] == c.target else "rules-not-approved"
        case "disarm":
            return None if state.armed and not state.lock else "not-armed"
        case "reset":
            return "trial-over" if state.over else None if state.lock and state.lock == c.target else "another-lock" if state.lock else "not-locked"
        case "start_strategy":
            return "already-started" if c.strategy in state.started else None if state.rules else "rules-not-approved"
        case "resume_strategy":
            which = c.strategy or EVERYTHING
            return "still-closing" if which in state.closing else None if which in state.paused else "not-paused"
        case "ack_replay_mismatch":
            return None if REPLAY in state.throttles and state.throttles[REPLAY] == c.target else "another-difference"


def _without(old: Mapping[str, str | None], name: str) -> Mapping[str, str | None]:
    return {k: v for k, v in old.items() if k != name}


def _commanded(s: State, c: Command, t_ms: int) -> State:
    match c.cmd:
        case "approve_rules":
            return replace(s, rules=(*s.rules, (c.target, t_ms)))
        case "arm":
            return replace(s, armed=True, mode=c.mode)
        case "disarm":
            return replace(s, armed=False)
        case "reset":
            return replace(s, lock=None, lock_code=None, armed=False)
        case "start_strategy":
            return replace(s, started=s.started | {c.strategy})
        case "resume_strategy":
            return replace(s, paused=_without(s.paused, c.strategy or EVERYTHING))
        case "ack_replay_mismatch":
            return replace(s, throttles=_without(s.throttles, REPLAY))


def apply(s: State, e: Event) -> State:
    """The state after one more event. An event that stands in the ledger is never refused here: that was decided before it was written."""
    b, old = e.body, s
    match e.kind:
        case "started":
            s = replace(s, armed=False, owner=b["owner"])
            return replace(s, head=e.digest, seq=e.seq)
        case "commanded" if b["refused"] is None:
            s = _commanded(s, Command(**b["command"]), e.t_ms)
            return replace(s, head=e.digest, seq=e.seq)
        case "stop" if b["what"] == "stop_all":
            s = s if s.lock else replace(s, lock=e.digest, lock_code="stop-all")
        case "stop" if b["strategy"] is None or b["strategy"] in s.started:                      # one that never started holds nothing and opens nothing
            which = b["strategy"] or EVERYTHING
            s = replace(s, paused={which: "asked"} | dict(s.paused), closing=s.closing | {which} if b["what"] == "close_and_pause" else s.closing)
        case "locked":
            s = replace(s if s.lock else replace(s, lock=e.digest, lock_code=b["code"]), over=s.over or b["code"] == OVER)
        case "strategy_paused":
            s = replace(s, paused={b["strategy"]: b["code"]} | dict(s.paused))
        case "strategy_closed":
            return replace(s, closing=s.closing - {b["strategy"] or EVERYTHING}, seq=e.seq)
        # These come and go by themselves, so they do not make a command of the owner old.
        case "throttled":
            return replace(s, throttles=dict(s.throttles) | {b["code"]: b["about"]}, seq=e.seq)
        case "made":
            return replace(s, decided_ms=b["day_ms"], seq=e.seq)
        case "eased" if b["code"] != REPLAY:                         # a difference that was found goes away by the owner's signature alone
            return replace(s, throttles=_without(s.throttles, b["code"]), seq=e.seq)
    # What changed nothing makes no command old, and neither does closing once more what is paused: else a site that asks for it every second keeps the
    # owner from his own program. While it closes, `resume_strategy` is refused for that reason alone.
    return replace(s, seq=e.seq) if replace(s, closing=old.closing) == old else replace(s, head=e.digest, seq=e.seq)


def fold(events: Iterable[Event], state: State | None = None) -> State:
    state = state or State()
    for e in events:
        state = apply(state, e)
    return state
