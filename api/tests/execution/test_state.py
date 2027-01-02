"""The state machine: every state against every command and every event, and what a restart leaves."""
from __future__ import annotations

from dataclasses import replace

import pytest

from api.execution.state import EVERYTHING, REPLAY, State, apply, fold, refusal
from api.execution.types import Command, Event, New
from api.tests.execution.conftest import OTHER, RULES, T0, begin, stop

LOCK, HEAD = "c" * 64, "d" * 64
READY = State(rules=((RULES, 1),), head=HEAD, owner="e" * 64, started=frozenset({"strong_weak"}))
STATES = {
    "DISARMED": READY, "ARMED": replace(READY, armed=True, mode="dry_run"), "THROTTLED": replace(READY, armed=True, mode="dry_run", throttles={REPLAY: OTHER}),
    "LOCKED": replace(READY, armed=True, mode="dry_run", lock=LOCK, lock_code="stop-all"),
}
GIVEN = {"approve_rules": dict(target=OTHER), "arm": dict(target=RULES, mode="dry_run"), "disarm": {}, "reset": dict(target=LOCK), "start_strategy": dict(strategy="trend_legs"),
         "resume_strategy": {}, "ack_replay_mismatch": dict(target=OTHER)}
ANSWER = {                                                           # DISARMED, ARMED, THROTTLED, LOCKED: the status after it, or why not
    "approve_rules": ("DISARMED", "disarm-first", "disarm-first", "LOCKED"),
    "arm": ("ARMED", "already-armed", "already-armed", "locked"),
    "disarm": ("not-armed", "DISARMED", "DISARMED", "not-armed"),
    "reset": ("not-locked", "not-locked", "not-locked", "DISARMED"),
    "start_strategy": ("DISARMED", "ARMED", "THROTTLED", "LOCKED"),
    "resume_strategy": ("not-paused",) * 4,
    "ack_replay_mismatch": ("another-difference", "another-difference", "ARMED", "another-difference"),
}


def command(cmd: str, **change) -> Command:
    return Command(**({"cmd": cmd, "nonce": "00000000-0000-4000-8000-000000000000", "issued_ms": T0, "head": HEAD} | GIVEN[cmd] | change))


def event(kind: str, body: dict, digest: str = "f" * 64) -> Event:
    return Event(7, T0, kind, None, None, body, HEAD, digest)


def done(state: State, c: Command) -> State:
    return apply(state, event("commanded", {"command": c.model_dump(), "refused": None}))


@pytest.mark.parametrize("cmd", list(ANSWER))
@pytest.mark.parametrize("name", list(STATES))
def test_every_command_in_every_state(cmd, name):
    state, want = STATES[name], ANSWER[cmd][list(STATES).index(name)]
    why = refusal(state, command(cmd))
    assert state.status == name and want == (why or done(state, command(cmd)).status)
    assert refusal(state, command(cmd, head=OTHER)) == "something-changed-since"


@pytest.mark.parametrize(("kind", "body", "after"), [
    ("started", dict(commit="x", owner=OTHER), ("DISARMED", "DISARMED", "DISARMED", "LOCKED")),
    ("stop", dict(what="stop_all", strategy=None, request_id="x", reason=""), ("LOCKED",) * 4),
    ("stop", dict(what="pause", strategy=None, request_id="x", reason=""), ("DISARMED", "ARMED", "THROTTLED", "LOCKED")),
    ("stop", dict(what="close_and_pause", strategy="trend_legs", request_id="x", reason=""), ("DISARMED", "ARMED", "THROTTLED", "LOCKED")),
    ("locked", dict(code="stop-missing"), ("LOCKED",) * 4),
    ("throttled", dict(code="feed-old", about=None), ("DISARMED", "THROTTLED", "THROTTLED", "LOCKED")),
    ("eased", dict(code=REPLAY), ("DISARMED", "ARMED", "THROTTLED", "LOCKED")),                    # only the signature takes this one away
    ("eased", dict(code="feed-old"), ("DISARMED", "ARMED", "THROTTLED", "LOCKED")),
    ("strategy_paused", dict(strategy="trend_legs", code="budget"), ("DISARMED", "ARMED", "THROTTLED", "LOCKED")),
    ("strategy_closed", dict(strategy="trend_legs"), ("DISARMED", "ARMED", "THROTTLED", "LOCKED")),
    ("file_refused", dict(why="bad-signature"), ("DISARMED", "ARMED", "THROTTLED", "LOCKED")),
    ("commanded", dict(command=command("arm").model_dump(), refused="too-late"), ("DISARMED", "ARMED", "THROTTLED", "LOCKED")),
])
def test_every_event_in_every_state(kind, body, after):
    for (name, state), want in zip(STATES.items(), after):
        got = apply(state, event(kind, body))
        assert got.status == want, name
        assert not (got.may_open("strong_weak") and not state.may_open("strong_weak"))             # no event of its own gives room
        assert got.seq == 7


@pytest.mark.parametrize("strategy", [None, "strong_weak"])
def test_closing_for_all_or_for_one_comes_to_an_end(ledger, strategy):
    """Asked, closed, and begun again with a signature; and asking for it over and over makes no command of the owner old."""
    def more(state: State, *new: New) -> State:
        return fold(ledger.append(T0, new), state)
    s = more(replace(READY, armed=True, mode="dry_run"), stop("close_and_pause", strategy))
    assert not s.may_open("strong_weak") and refusal(s, command("resume_strategy", strategy=strategy, head=s.head)) == "still-closing"
    s = more(s, New("strategy_closed", {"strategy": strategy}))
    head = s.head
    for _ in range(3):
        s = more(s, stop("close_and_pause", strategy), New("strategy_closed", {"strategy": strategy}))
    assert s.head == head and not s.closing
    c = command("resume_strategy", strategy=strategy, head=head)
    assert refusal(s, c) is None and done(s, c).may_open("strong_weak")


def test_nothing_that_did_nothing_makes_a_command_old():
    """Else whoever can drop files would keep the owner from his own program; and a feed that comes and goes as well."""
    for kind, body in (("file_refused", dict(why="x")), ("commanded", dict(command=command("arm").model_dump(), refused="too-late")), ("throttled", dict(code="a", about=None)), ("eased", dict(code="a"))):
        assert apply(READY, event(kind, body)).head == HEAD
    paused = apply(STATES["ARMED"], event("stop", dict(what="close_and_pause", strategy=None, request_id="x", reason="")))
    for state, what, strategy in ((paused, "pause", None), (paused, "close_and_pause", None), (READY, "pause", "never_started"), (READY, "close_and_pause", "nor_this_one"), (STATES["LOCKED"], "stop_all", None)):
        again = apply(state, event("stop", dict(what=what, strategy=strategy, request_id="y", reason=""), digest="9" * 64))
        assert again == replace(state, seq=7)
    for kind, body in (("locked", dict(code="x")), ("strategy_paused", dict(strategy="a", code="budget")), ("started", dict(commit="x", owner=OTHER))):
        assert apply(READY, event(kind, body)).head != HEAD


def test_who_may_open():
    on = done(replace(STATES["ARMED"], started=frozenset()), command("start_strategy"))
    assert on.may_open("trend_legs") and not on.may_open("strong_weak")
    for what, strategy, other in (("pause", "trend_legs", True), ("pause", None, False), ("close_and_pause", "trend_legs", True), ("close_and_pause", None, False)):
        both = replace(on, started=on.started | {"strong_weak"})
        got = apply(both, event("stop", dict(what=what, strategy=strategy, request_id="x", reason="")))
        assert not got.may_open("trend_legs") and got.may_open("strong_weak") is other
        assert got.closing == (frozenset() if what == "pause" else {strategy or EVERYTHING})


def test_going_on_after_closing_waits_until_it_is_closed():
    s = apply(done(STATES["ARMED"], command("start_strategy")), event("stop", dict(what="close_and_pause", strategy="trend_legs", request_id="x", reason="")))
    c = command("resume_strategy", strategy="trend_legs", head=s.head)
    assert refusal(s, c) == "still-closing"
    flat = apply(s, event("strategy_closed", dict(strategy="trend_legs")))
    assert refusal(flat, c) is None and not done(flat, c).paused


def test_the_first_reason_stays_and_a_second_lock_is_not_another_one():
    s = apply(READY, event("strategy_paused", dict(strategy="trend_legs", code="budget")))
    assert apply(s, event("stop", dict(what="pause", strategy="trend_legs", request_id="x", reason=""))).paused == {"trend_legs": "budget"}
    locked = apply(STATES["LOCKED"], event("locked", dict(code="later")))
    assert (locked.lock, locked.lock_code) == (LOCK, "stop-all")


@pytest.mark.parametrize(("cmd", "change", "why"), [
    ("arm", dict(mode="live"), "mode-not-built"), ("arm", dict(mode="paper"), "mode-not-built"), ("arm", dict(target=OTHER), "rules-not-approved"), ("arm", dict(mode=None), "fields-do-not-fit"),
    ("arm", dict(strategy="trend_legs"), "fields-do-not-fit"), ("disarm", dict(target=RULES), "fields-do-not-fit"), ("start_strategy", dict(strategy=None), "fields-do-not-fit"),
])
def test_what_does_not_fit_is_refused(cmd, change, why):
    assert refusal(READY, command(cmd, **change)) == why


def test_the_older_rules_cannot_be_armed():
    newer = done(READY, command("approve_rules"))
    assert refusal(newer, command("arm", head=newer.head)) == "rules-not-approved" and refusal(newer, command("arm", head=newer.head, target=OTHER)) is None
    assert refusal(State(head=HEAD), command("start_strategy")) == "rules-not-approved"


def test_a_trial_that_is_over_is_never_armed_again():
    """Also when something else had locked it first, and after the lock was taken away."""
    for start in (STATES["ARMED"], STATES["LOCKED"]):
        over = apply(start, event("locked", dict(code="trial-over"), digest="1" * 64))
        free = done(over, command("reset", head=over.head, target=over.lock))
        assert over.over and free.status == "DISARMED" and refusal(free, command("arm", head=free.head)) == "trial-over"


def test_a_restart_keeps_what_stops_and_not_what_goes(ledger, owner):
    begin(ledger, owner)
    ledger.append(T0, [stop("pause"), stop("stop_all")])
    got = begin(ledger, owner)
    assert got.status == "LOCKED" and got.paused == {EVERYTHING: "asked"} and got == fold(ledger.read())
    events = list(ledger.read())
    assert fold(events[2:], fold(events[:2])) == got                 # in two parts it is the same


def test_a_new_kind_is_never_silently_nothing():
    from api.execution.types import BODIES
    assert set(BODIES) == {"started", "commanded", "file_refused", "stop", "throttled", "eased", "locked", "strategy_paused", "strategy_closed", "made", "looked", "moved", "warned", "sent", "answered", "held_back", "filled", "priced", "stop_sent", "stop_there",
                           "stop_gone", "funded", "counted", "told", "day_checked"}
    assert New("x", {}).key is None
