"""The whole program, from the owner's first signature to the daily check, against the made-up exchange. X2 and X6 for a day, X14, X18, and what the inbox lets through."""
from __future__ import annotations

import json
import os
import socket
import uuid

import pytest

from api.execution import canonical, check_day, rules as rule_sets
from api.execution.brakes import DAY
from api.execution.fake_exchange import Clock, FakeExchange
from api.execution.inputs import Reading
from api.execution.ledger import Ledger
from api.execution.main import HOUR, Program
from api.tests.execution.lives import PRICES, Died
from api.tests.execution.made import AT, V, coin, rules

START = AT - 10 * 60_000                                             # 00:40, ten minutes before the decision
STEPS = {"AAA": 0.05, "BBB": -0.05}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """X18: nothing of all this opens a connection."""
    def never(*_: object, **__: object):
        raise AssertionError("a connection")
    monkeypatch.setattr(socket, "socket", never)
    monkeypatch.setattr(socket, "create_connection", never)


class World:
    def __init__(self, folder, owner, **change) -> None:
        self.folder, self.owner = folder, owner
        self.rules = rules(**(dict(day_nothing_new=1.0, day_closes=1.0, closes_at_fall=1.0) | change))
        self.clock = Clock(START)
        self.x = FakeExchange(self.clock, PRICES, size_decimals=5)
        self.said, self.actions, self.die_at, self.p = [], 0, None, None
        self.reading = lambda: Reading(state="up", t_ms=self.clock.now_ms - HOUR, version=V, allowed=True)
        self.start()

    def _before(self, _: object) -> None:
        self.actions += 1
        if self.die_at is not None and self.actions >= self.die_at:
            self.die_at = None
            raise Died

    def _fetch(self, candles, now_ms) -> None:
        for name, step in (STEPS | {"BTC": 0.0, "ETH": 0.0}).items():
            c, last = coin(step, price=PRICES[name]), now_ms // DAY * DAY
            candles.add(name, "day", [(last - (13 - k) * DAY, *row) for k, row in enumerate(zip(c.high, c.low, c.close, c.volume))], seen_ms=now_ms)
            candles.add(name, "hour", [(now_ms // HOUR * HOUR - k * HOUR, 0.0) for k in range(1, 60)], seen_ms=now_ms)
            if name in ("BTC", "ETH"):
                candles.add(f"{name}-spot", "day", [(last - DAY, *(x[-1] for x in (c.high, c.low, c.close, c.volume)))], seen_ms=now_ms)

    def start(self) -> None:
        if self.p is not None:
            self.p.ledger.close()
        self.p = Program(self.folder, self.x, self.clock, self.owner.key.public_key(), commit="abc", fetch=self._fetch, compass=self.reading, message=self.said.append, before=self._before)

    def drop(self, raw: bytes) -> None:
        box = self.folder / "exec_inbox"
        box.mkdir(parents=True, exist_ok=True)
        (box / f"{uuid.uuid4()}.json").write_bytes(raw)

    def command(self, cmd: str, **fields) -> None:
        self.drop(self.owner.file(self.owner.command(self.p.state, cmd, at=self.clock.now_ms, **fields)))
        self.p.tick()

    def sign(self, r=None) -> str:
        r = r or self.rules
        d = rule_sets.digest(r)
        (self.folder / "rules").mkdir(parents=True, exist_ok=True)
        (self.folder / "rules" / f"{d}.json").write_bytes(canonical.text(rule_sets.dump(r)).encode())
        self.command("approve_rules", target=d)
        return d

    def on(self) -> None:
        d = self.sign()
        for s in self.rules.strategies:
            self.command("start_strategy", strategy=s)
        self.command("arm", target=d, mode="dry_run")
        assert self.p.state.status == "ARMED"

    def until(self, at_ms: int, step: float = 5.0) -> None:
        while self.clock.now_ms < at_ms:
            try:
                self.p.tick()
            except Died:
                self.start()
            self.clock.wait(step)

    def events(self, kind: str) -> list[dict]:
        return [e.body for e in self.p.ledger.read() if e.kind == kind]

    def orders(self) -> list[tuple]:
        return [(o.coin, o.market, o.buy, o.size) for o in self.x.sent if hasattr(o, "strategy")]


@pytest.fixture
def world(tmp_path, owner):
    made = []

    def make(**change):
        made.append(World(tmp_path / f"w{len(made)}", owner, **change))
        return made[-1]
    yield make
    for w in made:
        w.p.ledger.close()


def test_from_the_first_signature_to_the_first_trades(world):
    me = world()
    me.p.tick()
    assert me.p.state.status == "DISARMED" and me.p.m is None        # without rules it does nothing at all
    me.on()
    me.until(AT - 1_000)
    assert me.orders() == [] and me.events("made") == []
    me.until(AT + 5 * 60_000)
    assert len(me.events("made")) == 1 and {(c, m) for c, m, *_ in me.orders()} == {("AAA", "perp"), ("BBB", "perp"), ("BTC", "spot"), ("ETH", "spot")}
    assert {s.coin for s in me.x.stops.values()} == {"AAA", "BBB"} and me.p.state.lock is None
    assert any("AAA (trend_legs): open buy" in t for t in me.said)
    beat = json.loads((me.folder / "exec_heartbeat.json").read_text())
    assert beat["status"] == "ARMED" and not {"positions", "account_usd", "results"} & set(beat)
    page = json.loads((me.folder / "view" / "trade_view.json").read_text())
    assert {p["coin"]: p["stop"] is not None for p in page["positions"]} == {"AAA": True, "BBB": True}


def test_a_day_is_the_same_wherever_it_dies(world):
    """X6 and X2: the power goes off at one of many moments of the decision; afterwards there is one order per strategy and coin, and every position has its stop."""
    whole = world()
    whole.on()
    began = whole.actions
    whole.until(AT + 5 * 60_000)
    n = whole.actions - began
    want = sorted(whole.orders())
    for k in range(1, n, max(1, n // 25)):
        me = world()
        me.on()
        me.die_at = me.actions + k
        me.until(AT + 4 * 60_000)
        assert {s.coin for s in me.x.stops.values()} == {c for c, (n, _) in me.x.at.items() if n}, k
        if me.p.state.status == "DISARMED":                          # after a new start the owner signs first; then the rest of the same decision goes
            me.command("arm", target=rule_sets.digest(me.rules), mode="dry_run")
        me.until(AT + 6 * 60_000)
        if me.p.state.status == "DISARMED":                          # it died after the owner had signed
            me.command("arm", target=rule_sets.digest(me.rules), mode="dry_run")
        me.until(AT + 8 * 60_000)
        assert sorted(me.orders()) == want, k
        assert {s.coin for s in me.x.stops.values()} == {"AAA", "BBB"} and len(me.events("made")) == 1 and me.p.state.status == "ARMED", k


def test_after_a_new_start_it_is_switched_off_and_guards_what_is_open(world):
    me = world()
    me.on()
    me.until(AT + 5 * 60_000)
    me.x.lose_stops("AAA")
    me.start()
    assert me.p.state.status == "DISARMED" and {s.coin for s in me.x.stops.values()} == {"AAA", "BBB"}


def test_no_decision_without_a_compass_or_too_late(world):
    me = world()
    me.on()
    me.reading = None
    me.p.compass = lambda: None
    me.until(AT + 2 * 60_000)
    assert len(me.events("made")) == 1 and [o for o in me.orders() if o[1] == "perp"] == []
    late = world()
    late.on()
    late.clock.wait(21 * 60)                                         # 01:01
    late.until(AT + 40 * 60_000, 30.0)
    assert late.events("made") == [] and late.orders() == []


def test_the_site_can_stop_and_nothing_more(world):
    me = world()
    me.on()
    me.until(AT + 5 * 60_000)
    for raw in (b'{"command":{"cmd":"arm"}}', b"nonsense", b'{"stop":{"what":"arm","strategy":null,"request_id":"x","reason":""}}'):
        me.drop(raw)
    me.p.tick()
    assert me.p.state.status == "ARMED" and [e["why"] for e in me.events("file_refused")] == ["not-signed", "not-readable", "not-a-stop-request"] and not list((me.folder / "exec_inbox").iterdir())
    me.drop(json.dumps({"stop": {"what": "close_and_pause", "strategy": "trend_legs", "request_id": str(uuid.uuid4()), "reason": "button"}}).encode())
    me.until(me.clock.now_ms + 60_000)
    assert not me.p.state.may_open("trend_legs") and not me.p.state.closing and not [k for k, n in me.p.m.held.size.items() if k[0] == "trend_legs" and n]
    me.drop(json.dumps({"stop": {"what": "stop_all", "strategy": None, "request_id": str(uuid.uuid4()), "reason": "button"}}).encode())
    me.until(me.clock.now_ms + 60_000)
    assert me.p.state.status == "LOCKED" and not any(n for n, _ in me.x.at.values()) and me.x.spot["BTC"] > 0             # spot stays


def test_a_flood_of_files_does_not_keep_the_owner_out(world):
    me = world()
    me.on()
    for k in range(500):
        me.drop(b"%d" % k)
    target = rule_sets.digest(me.rules)
    me.drop(me.owner.file(me.owner.command(me.p.state, "disarm", at=me.clock.now_ms)))
    for _ in range(30):
        me.p.tick()
        me.clock.wait(1.0)
    assert me.p.state.status == "DISARMED" and len(me.events("file_refused")) == 200 and target


def test_a_rule_set_must_lie_there_and_follow_on_the_last(world):
    me = world()
    me.p.tick()
    for target, raw, why in (("a" * 64, None, "rules-file-missing"), ("b" * 64, b"{}", "rules-not-whole"), ("c" * 64, canonical.text(rule_sets.dump(me.rules)).encode(), "another-rule-set")):
        (me.folder / "rules").mkdir(exist_ok=True)
        if raw:
            (me.folder / "rules" / f"{target}.json").write_bytes(raw)
        me.command("approve_rules", target=target)
        assert me.events("commanded")[-1]["refused"] == why and me.p.state.rules == ()
    me.sign()
    small = {k: v for k, v in rule_sets.dump(me.rules)["strategies"].items() if k != "strong_weak"}
    me.sign(rule_sets.read(json.dumps(rule_sets.dump(me.rules) | {"strategies": small, "order": ["trend_legs"]}).encode()))
    assert me.events("commanded")[-1]["refused"] == "strategy-missing" and len(me.p.state.rules) == 1


def _check(me) -> dict:
    with Ledger(me.folder / "exec_ledger.sqlite3", read_only=True) as ledger:
        return check_day.check(ledger)


def test_the_daily_check(world, monkeypatch):
    """X14: the same is the same; another candle, another order, or no check at all stops what is new until the owner signs."""
    me = world()
    me.on()
    me.until(AT + 5 * 60_000)
    assert _check(me) == {"day_ms": me.p.state.decided_ms, "same": True, "why": None}
    args = ["--ledger", str(me.folder / "exec_ledger.sqlite3"), "--reports", str(me.folder / "exec_reports")]
    assert check_day.main(args) == 0
    me.p.tick()
    assert me.p.state.status == "ARMED"
    real = check_day.decide
    monkeypatch.setattr(check_day, "decide", lambda i: real(i.model_copy(update={"equity": i.equity + 1})))
    assert check_day.main(args) == 1
    me.p.tick()
    about = me.p.state.throttles["replay-mismatch"]
    assert me.p.state.status == "THROTTLED" and "daily check found a difference" in me.said[-1]
    me.command("ack_replay_mismatch", target="a" * 64)
    assert me.p.state.status == "THROTTLED"
    me.command("ack_replay_mismatch", target=about)
    me.p.tick()
    assert me.p.state.status == "ARMED"


def test_no_check_for_a_day_and_a_half(world):
    me = world()
    me.on()
    me.until(AT + 35 * HOUR, 1800.0)
    assert me.p.state.status == "ARMED"
    me.until(AT + 37 * HOUR, 1800.0)
    assert me.p.state.status == "THROTTLED" and me.p.state.throttles["replay-mismatch"]
    reports = me.folder / "exec_reports"
    reports.mkdir(exist_ok=True)
    (reports / "checked-1.json").write_text("{}")
    os.utime(reports / "checked-1.json", (me.clock.now_ms / 1000,) * 2)
    me.p.tick()
    assert me.p.state.status == "THROTTLED"                          # also then only the signature opens it
