"""The order program: one thread that reads its inbox, looks at the exchange, guards every stop, decides once a day and sends the orders of that decision.

Here it runs against a made-up exchange only (`--dry-run`). It starts switched off, or locked when it was; only the owner's signature switches it on."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from api.execution import check_day, core, drive, rules as rule_sets, view
from api.execution.brakes import DAY
from api.execution.candles import Candles
from api.execution.commands import fingerprint
from api.execution.core import Mind, Write, tell
from api.execution.decide import Decided, decide
from api.execution.exchange import Exchange, NoAnswer
from api.execution.inbox import Inbox
from api.execution.inputs import Inputs, Reading, gather
from api.execution.ledger import Ledger
from api.execution.rules import RuleSet
from api.execution.state import REPLAY, State, fold
from api.execution.types import Event, New

HOUR, MINUTE = 3_600_000, 60_000
OPEN_S, QUIET_S = 15, 60                                             # how often the exchange is looked at, with something open and without
UNCHECKED_MS = 36 * HOUR


class Program:
    """`fetch`: brings the candle store up to date. `compass`: the newest reading of the site, or None. `message`: sends one text; an error there stops nothing."""

    def __init__(self, folder: Path, exchange: Exchange, clock: drive.Time, owner: Ed25519PublicKey, *, commit: str, fetch: Callable[[Candles, int], None], compass: Callable[[], Reading | None],
                 message: Callable[[str], None], before: Callable[[Any], None] = lambda _: None) -> None:
        self.folder, self.exchange, self.clock, self.commit, self.before = folder, exchange, clock, commit, before
        self.fetch, self.compass, self.message = fetch, compass, message
        self.ledger = Ledger(folder / "exec_ledger.sqlite3")
        self.candles = Candles(folder / "candles")
        self.inbox = Inbox(folder / "exec_inbox", owner)
        self.signed: list[tuple[RuleSet, int]] = []
        self.m: Mind | None = None
        self.state = State()
        self.told: list[dict[str, Any]] = []
        self.looked_ms = self.armed_ms = self.last_ms = 0
        self.made: Decided | None = None
        events = list(self.ledger.read())
        self.state = fold(events)
        self._note(events)
        self.signed = [(rule_sets.read(self.ledger.blob(d)), t) for d, t in self.state.rules]
        self._write(New("started", {"commit": commit, "owner": fingerprint(owner)}))
        if self.signed:
            self._wake()

    # ---- what it knows

    def _wake(self) -> None:
        """From here on it has rules, so it may look at an exchange."""
        self.m = Mind(rule_sets.in_force(self.signed, self.clock.now_ms), self.exchange.facts())
        self.m.take(self.ledger.read())
        self._do(core.recover(self.m))
        self.looked_ms = 0

    def _note(self, events: list[Event]) -> None:
        for e in events:
            self.last_ms = e.t_ms
            if e.kind == "told":
                self.told.append({"t_ms": e.t_ms, **e.body})
            if e.kind == "commanded" and e.body["refused"] is None and e.body["command"]["cmd"] == "arm" and not self.armed_ms:
                self.armed_ms = e.t_ms
        self.told = self.told[-200:]

    def _take(self, events: list[Event]) -> None:
        self.state = fold(events, self.state)
        if self.m is not None:
            self.m.take(events)
        self._note(events)

    def _write(self, *new: New, blobs: tuple[bytes, ...] = ()) -> None:
        self._take(self.ledger.append(self.clock.now_ms, new, blobs))

    def _do(self, flow) -> Any:
        """Carries a step out. What it wrote is told afterwards, also when it ended in a lock."""
        self.m.fresh.clear()
        try:
            return drive.run(drive.safely(self.m, flow), self.ledger, self.exchange, self.clock, before=self.before)
        finally:
            self.state = self.m.state
            self._note(self.m.fresh)
            for e in self.m.fresh:
                if e.kind == "told":
                    self._say(e.body["text"])

    def _say(self, text: str) -> None:
        try:
            self.message(text)
        except Exception:                                            # noqa: BLE001 - a message that does not arrive stops nothing; it stands in the ledger and on the page
            pass

    # ---- once a second

    def tick(self) -> None:
        now = self.clock.now_ms
        self.inbox.take(self.ledger, lambda: self.state, max(now, self.last_ms), self._take, more=self._approve)            # a clock that was put back makes no old command young
        if self.signed and self.m is None:
            self._wake()
        m = self.m
        if m is None:
            return
        m.rules = rule_sets.in_force(self.signed, now)
        self._checked(now)
        open_ = any(m.held.size.values()) or bool(m.held.open)
        if m.state.lock and open_:
            self._do(core.close_all(m))
        elif m.state.closing:
            self._do(core.close_what_was_asked(m))
        if now - self.looked_ms >= 1000 * (OPEN_S if open_ else QUIET_S):
            self._do(core.look(m))
            self.looked_ms = self.clock.now_ms
            self._show()
        self._day(now)

    def _approve(self, new: New) -> tuple[New, tuple[bytes, ...]]:
        """A rule set that is signed lies beside the inbox under its digest. It must be whole, and follow on the one that is in force."""
        command = new.body["command"]
        if command["cmd"] != "approve_rules":
            return new, ()
        try:
            raw = (self.folder / "rules" / f"{command['target']}.json").read_bytes()
            found = rule_sets.read(raw)
            why = None if rule_sets.digest(found) == command["target"] else "another-rule-set"
            why = why or rule_sets.why_not(rule_sets.in_force(self.signed, self.clock.now_ms), found)
        except (OSError, rule_sets.RulesRefused) as e:
            why = str(e) if isinstance(e, rule_sets.RulesRefused) else "rules-file-missing"
        if why:
            return new._replace(body=new.body | {"refused": why}), ()
        self.signed.append((found, self.clock.now_ms))
        return new, (rule_sets.canonical.text(rule_sets.dump(found)).encode("ascii"),)

    def _checked(self, now: int) -> None:
        """No trade without the check of yesterday: a difference, or nothing for 36 hours since the first time it was switched on."""
        if not self.armed_ms or REPLAY in self.state.throttles:
            return
        reports = self.folder / "exec_reports"
        wrong = reports / check_day.MISMATCH
        about = None
        if wrong.is_file():
            about = rule_sets.canonical.sha256(wrong.read_bytes())
            if self.ledger.has(f"mismatch:{about}"):
                return
        elif now - max([self.armed_ms, *(round(p.stat().st_mtime * 1000) for p in reports.glob("checked-*.json"))]) <= UNCHECKED_MS:
            return
        else:
            about = rule_sets.canonical.digest(["unchecked", now // DAY])
            if self.ledger.has(f"mismatch:{about}"):
                return
        text = "The daily check found a difference." if wrong.is_file() else "The daily check did not run for 36 hours."
        self._write(New("throttled", {"code": REPLAY, "about": about}, key=f"mismatch:{about}"), tell(REPLAY, f"{text} Nothing new is opened until you have looked at it and signed."))
        self._say(text)

    # ---- once a day

    def _day(self, now: int) -> None:
        m, today = self.m, now // DAY * DAY
        hour, minute = map(int, m.rules.decision_time.split(":"))
        at = today + hour * HOUR + minute * MINUTE
        if not at <= now < today + (hour + 1) * HOUR or m.state.status not in ("ARMED", "THROTTLED"):
            return
        if m.state.decided_ms != today - DAY:
            inputs = self._gather(now)
            if inputs is None:
                return
            made = decide(inputs)
            out = check_day.outputs(inputs)
            best = {"/".join(k): leg.best for k, leg in made.memory.legs.items()}
            self._do(_just(Write((New("made", {"day_ms": made.day_ms, "inputs": made.inputs_sha256, "outputs": rule_sets.canonical.sha256(out), "best": best}, key=f"decision:{made.day_ms}"),
                                  *(tell(code, f"{coin}: {code.replace('-', ' ')}.") for coin, code in made.tell)), (inputs.raw(), out)), m))
            self.made = made
        elif self.made is None:                    # it died between the decision and its orders: the same decision again, from what was written down
            e = next(e for e in reversed(list(self.ledger.read())) if e.kind == "made")
            self.made = decide(Inputs.model_validate_json(self.ledger.blob(e.body["inputs"])))
        if self.made is not None and self.made.day_ms == today - DAY:
            done = {e.body.get("id") or e.body.get("order") for e in self.ledger.read() if e.kind in ("sent", "held_back")}
            left = [o for o in self.made.orders if o.id not in done]
            if left:
                self._do(core.orders_of(m, self.made, left))

    def _gather(self, now: int) -> Inputs | None:
        """Everything of this moment. Something that is missing is asked again at the next tick, until the hour is over."""
        m = self.m
        try:
            self.fetch(self.candles, now)
            facts, prices, account = self.exchange.facts(), self.exchange.prices(), self.exchange.account()
        except NoAnswer:
            return None
        m.facts = facts
        marks = {n: p.mark for n, p in prices.items()}
        paused = {s for s in m.rules.strategies if not m.state.may_open(s)}
        spot_usd = account.spot_usd
        try:
            return gather(m.rules, self.candles, facts, marks, t_ms=now, code=self.commit, compass=self.compass(), memory=m.held.memory, held={k: float(n) for k, n in m.held.size.items() if k in m.held.memory.legs},
                          equity=account.perps_usd, spot=m.held.spot, spot_cash=spot_usd, spot_equity=spot_usd + sum(x.amount * marks[f"{c}-spot"] for c, x in m.held.spot.items() if x.amount),
                          braking=m.brakes.braking, paused=paused)
        except (ValueError, KeyError) as e:
            if not self.ledger.has(key := f"no-decision:{now // DAY}"):
                self._write(tell("no-decision", f"No decision yet: {e}.", key=key))
            return None

    def _show(self) -> None:
        now = self.clock.now_ms
        view.put(self.folder / "exec_heartbeat.json", view.heartbeat(self.m, now))
        try:
            view.put(self.folder / "view" / "trade_view.json", view.page(self.m, now, self.exchange.account(), self.exchange.prices(), self.told))
        except NoAnswer:
            pass

    def run(self) -> None:
        while True:
            self.tick()
            self.clock.wait(1.0)


def _just(action: Write, m: Mind):
    m.take((yield action))
