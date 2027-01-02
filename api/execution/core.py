"""What the program does, step by step. Pure: every step is a generator that asks for one thing at a time and is given the answer; it never touches the
ledger, the exchange or a clock itself (`drive.run` does). So a test can stop the program between any two things and begin again.

The order of everything here is one rule: **first written, then done, then asked.** And no answer is never taken for "it did not happen"."""
from __future__ import annotations

from collections.abc import Generator, Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, NamedTuple

from api.analytics.strategies import book as strategies
from api.analytics.strategies.book import SPOT
from api.execution import books, brakes, canonical, firewall, limits, ticks
from api.execution.books import Held, Key
from api.execution.brakes import Brakes, micro
from api.execution.decide import Decided, Out
from api.execution.exchange import Found, Row, StopOrder
from api.execution.inputs import Fact
from api.execution.rules import RuleSet
from api.execution.state import EVERYTHING, State, apply as state_after
from api.execution.types import Event, New
from api.execution.world import Account, Price, Resting

ROUNDS = (0.5, 0.5, 1.0)
STOP_IN_MS = 10_000                                                  # a position without a confirmed stop for longer: lock
GONE_MS, AGAIN_S, LATER_S = 60_000, 1.0, 5.0
STOP_BAND, EMERGENCY, BEHIND = 0.08, 0.15, 0.05
CLOSING_S = (5.0, 10.0, 15.0)
STRANGER = "unknown"                                                 # whose position it is when nobody of us asked for it


# ---------------------------------------------------------------- what a step may ask for

class Write(NamedTuple):
    new: tuple[New, ...]
    blobs: tuple[bytes, ...] = ()                                    # the exact inputs and orders of a decision


class Send(NamedTuple):                                              # answer: None (taken), "no-answer", or the code of a refusal
    order: Out | StopOrder


class Ask(NamedTuple):                                               # answer: `Answer`; the three questions go out at the same moment
    order: str | None
    since_ms: int


class Cancel(NamedTuple):                                            # answer: "gone", "filled", "no-answer"
    id: str


class Prices(NamedTuple):                                            # answer: prices, or None
    pass


class Wait(NamedTuple):
    seconds: float


class Now(NamedTuple):                                               # answer: the time in ms
    pass


class Answer(NamedTuple):
    order: Found | None
    rows: tuple[Row, ...] | None
    account: Account | None

    @property
    def whole(self) -> bool:
        return None not in self


Flow = Generator[Any, Any, Any]


class Lock(Exception):
    """Something that only the owner may open again. Everything closes."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class Mind:
    """What the program knows, all of it worked out from the events. `rules` are those in force, `facts` those of the exchange."""
    rules: RuleSet
    facts: Mapping[str, Fact]
    state: State = field(default_factory=State)
    held: Held = field(default_factory=Held)
    brakes: Brakes = field(default_factory=Brakes)
    acts: list[Event] = field(default_factory=list)                  # what `limits.count` counts
    keys: dict[str, None] = field(default_factory=dict)              # rows of the exchange that are written already
    newest_ms: int = 0
    fresh: list[Event] = field(default_factory=list)                 # since somebody last took them: what is to be told and shown
    waited_ms: int = 0                                               # how long the exchange was gone, all together: that time does not count

    def take(self, events: Iterable[Event]) -> None:
        for e in events:
            self.fresh.append(e)
            self.state, self.held, self.brakes = state_after(self.state, e), books.apply(self.held, e), brakes.apply(self.brakes, e)
            if e.kind in ("sent", "filled"):
                self.acts.append(e)
            if e.key and e.key.startswith("row:"):
                self.keys[e.key] = None
            self.newest_ms = max(self.newest_ms, e.t_ms)


def write(m: Mind, *new: New) -> Flow:
    if new:
        m.take((yield Write(tuple(new))))


def tell(code: str, text: str, *, alarm: bool = True, key: str | None = None) -> New:
    return New("told", {"severity": "alarm" if alarm else "info", "code": code, "text": text[:500]}, key=key)


# ---------------------------------------------------------------- asking the exchange

def whole(m: Mind, order: str | None, since_ms: int) -> Flow:
    """One round in which all three questions are answered. Until then it asks on; the time in between does not count for a stop (`Mind.waited_ms`). After a
    minute nothing new is opened; after `outage_locks_s` everything closes as soon as somebody answers."""
    began = yield Now()
    while True:
        a: Answer = yield Ask(order, since_ms)
        now = yield Now()
        gone = now - began
        if a.whole:
            if "exchange-gone" in m.state.throttles:
                yield from write(m, New("eased", {"code": "exchange-gone"}), tell("exchange-back", "The exchange answers again.", alarm=False))
            if gone > 1_500:
                m.waited_ms += gone
            if gone > m.rules.outage_locks_s * 1000 and not m.state.lock:
                raise Lock("exchange-gone-too-long")
            return a
        if gone > GONE_MS and "exchange-gone" not in m.state.throttles:
            yield from write(m, New("throttled", {"code": "exchange-gone"}), tell("exchange-gone", "The exchange does not answer for a minute. Nothing new is opened; the stops stand there."))
        yield Wait(AGAIN_S if gone < 10_000 else LATER_S)


def since(m: Mind) -> int:
    """From here on rows are asked. A day back is enough: each counts once, by its name."""
    return max(m.held.newest_ms, m.newest_ms - brakes.DAY) - 60_000


def book_rows(m: Mind, rows: Iterable[Row]) -> Flow:
    """Writes what is new: fills of our orders and stops, what holding cost, and money that came or went."""
    for r in sorted(rows, key=lambda r: (r.t_ms, r.id)):
        key = f"row:{r.id}"
        if key in m.keys:
            continue
        if r.kind == "moved":
            yield from write(m, New("moved", {"usd_micro": micro(r.usd)}, key=key), tell("money-moved", f"{r.usd:+.2f} dollars in the perpetual account.", alarm=False))
            continue
        stop = m.held.stops.get(r.order or "")
        ours = m.held.open.get(r.order or "")
        if r.kind == "funding":
            who = m.held.owner(r.coin) or _last_owner(m, r.coin)
            if who:
                yield from write(m, New("funded", {"strategy": who, "coin": r.coin, "usd_micro": micro(r.usd)}, key=key))
            continue
        if r.order in m.held.guessed:
            who = next(e.body["strategy"] for e in reversed(m.acts) if e.kind == "sent" and e.body["id"] == r.order)
            yield from write(m, New("priced", {"order": r.order, "strategy": who, "coin": r.coin, "price": r.price, "fee_micro": micro(r.usd)}, key=key))
            continue
        who = stop["strategy"] if stop else ours["strategy"] if ours else _sender(m, r.order) or m.held.owner(r.coin)
        before = m.held.coins(r.coin)
        by = "stop" if stop else "order" if r.order else "exchange"
        body = {"order": r.order if by == "order" else None, "strategy": who or STRANGER, "coin": r.coin, "market": r.market, "size": r.size, "price": r.price, "fee_micro": micro(r.usd), "by": by}
        gone = [New("stop_gone", {"id": r.order, "why": "filled"})] if stop else []
        said = tell(f"{by}-filled", f"{r.coin} ({who or 'nobody of us'}): {r.size} at {r.price}" + (", by its stop." if stop else "."), alarm=False)
        yield from write(m, New("filled", body, key=key), *gone, said)
        if by == "exchange":                                         # the exchange may make a position smaller; whoever makes one larger is not ours
            if r.market == "perp" and (abs(m.held.coins(r.coin)) > abs(before) or m.held.coins(r.coin) * before < 0):
                if not m.state.lock:
                    raise Lock("strange-position")
            else:
                yield from write(m, tell("closed-by-the-exchange", f"{r.coin}: the exchange itself made this position smaller."))


def _sender(m: Mind, order: str | None) -> str | None:
    return next((e.body["strategy"] for e in reversed(m.acts) if e.kind == "sent" and e.body["id"] == order), None)


def _last_owner(m: Mind, coin: str) -> str | None:
    return next((e.body["strategy"] for e in reversed(m.acts) if e.body["coin"] == coin and e.body["market"] == "perp"), None)


# ---------------------------------------------------------------- one order

def memory_of(out: Out, order: strategies.Order | None, had: float) -> dict[str, Any]:
    """What the fold needs to know of this order. A turn to the other side is two: one that ends the old leg, and one that begins the new one."""
    change = (1 if out.buy else -1) * float(out.size)
    leg = lambda x: None if x is None else x._asdict()  # noqa: E731
    before, after = (order.before, order.after) if order else (None, None)
    if out.part == 1 or not had:
        before = None
    goal = 0.0 if out.purpose == "close" else float(Decimal(repr(had)) + Decimal(repr(change)))
    return {"had": had, "goal": goal, "before": leg(before), "after": None if out.purpose == "close" else leg(after)}


def place(m: Mind, out: Out, order: strategies.Order | None, *, reason: str) -> Flow:
    """One order, from the last look at it until its end, with its stop. Gives back whether anything of it was filled."""
    prices: Mapping[str, Price] | None = yield Prices()
    a: Answer = yield from whole(m, None, since(m))
    yield from book_rows(m, a.rows)
    now = yield Now()
    if prices is None:
        yield from write(m, New("held_back", {"order": out.id, "why": "no-price"}))
        return False
    if out.market == "perp":
        a = yield from agree(m, out.coin, a)
    marks = {n: p.mark for n, p in prices.items()}
    look = firewall.Now(now, m.rules, m.state, a.account, prices, limits.count(m.acts, now), {c: s for (s, c), n in m.held.size.items() if n}, m.held.expected(marks))
    if why := firewall.refused(out, look):
        yield from write(m, New("held_back", {"order": out.id, "why": why}))
        return False
    key = (out.strategy, out.coin)
    had = float(m.held.size.get(key, 0)) if out.market == "perp" else 0.0
    larger, change = out.purpose in ("open", "enlarge"), (1 if out.buy else -1) * float(out.size)
    body = {"id": out.id, "strategy": out.strategy, "coin": out.coin, "market": out.market, "purpose": out.purpose, "buy": out.buy, "size": out.size, "limit": out.limit,
            "usd_micro": micro(float(out.size) * marks[out.coin if out.market == "perp" else f"{out.coin}-spot"]),
            "losses": firewall.shocks(look, {out.coin: change}).parts if larger and out.market == "perp" else None,
            "keep": m.rules.strategies[SPOT].what.rule.keep if out.market == "spot" else None, **memory_of(out, order if out.market == "perp" else None, had)}
    yield from write(m, New("sent", body, key=f"order:{out.id}"), tell("order-sent", f"{out.coin} ({out.strategy}): {out.purpose} {'buy' if out.buy else 'sell'} {out.size}, {reason}.", alarm=False))
    answer = yield Send(out)
    if answer not in (None, "no-answer"):
        yield from write(m, New("answered", {"order": out.id, "how": "refused", "code": answer}), tell("order-refused", f"{out.coin}: the exchange refused it ({answer})."))
        return False
    return (yield from find(m, out.id, now))


def find(m: Mind, id: str, sent_ms: int) -> Flow:
    """What became of an order: asked by its name, by the fills, and by the position, until one of them says it or all three say nothing three times."""
    o = m.held.open[id]
    empty, waited = 0, m.waited_ms
    while True:
        yield Wait(ROUNDS[min(empty, 2)])
        a: Answer = yield from whole(m, id, since(m))
        yield from book_rows(m, a.rows)
        o = m.held.open[id]
        if o["market"] == "perp":
            yield from _infer(m, id, a)
            o = m.held.open[id]
        size = abs(o["filled"])
        known = Decimal(a.order.filled)
        if size and size >= known or a.order.status == "done" and not known or a.order.status == "refused":
            how = "refused" if a.order.status == "refused" else "filled" if size >= Decimal(o["size"]) else "part" if size else "not_placed"
            yield from write(m, New("answered", {"order": id, "how": how, "code": None}))
            break
        empty += 1
        if empty >= 3 and a.order.status == "unknown" and not size:
            yield from write(m, New("answered", {"order": id, "how": "not_placed", "code": None}), tell("order-lost", f"{o['coin']}: an order never reached the exchange. It is not sent again."))
            break
    if o["market"] == "perp":
        yield from guard(m, o["coin"], sent_ms, m.waited_ms - waited)
    return bool(size)


def _infer(m: Mind, id: str, a: Answer) -> Flow:
    """The position changed and no fill says why. To the side of the order and by no more than was ordered, it is this order; else nobody knows who trades here."""
    o = m.held.open[id]
    gap = position(a.account, o["coin"]) - m.held.coins(o["coin"])
    if not gap:
        return
    if (gap > 0) is not o["buy"] or abs(gap) + abs(o["filled"]) > Decimal(o["size"]):
        prices = yield Prices()
        yield from adopt(m, o["coin"], gap, prices)
        return
    prices = yield Prices()
    price = prices[o["coin"]].mark if prices else float(o["limit"])
    yield from write(m, New("filled", {"order": id, "strategy": o["strategy"], "coin": o["coin"], "market": "perp", "size": format(gap, "f"), "price": repr(price), "fee_micro": 0, "by": "inferred"},
                            key=f"inferred:{id}"))


def position(a: Account, coin: str) -> Decimal:
    return Decimal(repr(a.positions[coin].size)) if coin in a.positions else Decimal(0)


def agree(m: Mind, coin: str, a: Answer) -> Flow:
    """Before anything is done in a coin: is there what the ledger says? One answer may lag behind another, so three are asked. Then it is a position that
    nobody of us asked for."""
    for _ in range(3):
        if position(a.account, coin) == m.held.coins(coin):
            return a
        yield Wait(0.5)
        a = yield from whole(m, None, since(m))
        yield from book_rows(m, a.rows)
    gap = position(a.account, coin) - m.held.coins(coin)
    if gap:
        prices = yield Prices()
        yield from adopt(m, coin, gap, prices)
    return a


def adopt(m: Mind, coin: str, gap: Decimal, prices: Mapping[str, Price] | None) -> Flow:
    """A position that nobody of us asked for and no fill explains. It is written down as it is, so that it can be closed and counted, and it locks."""
    now = yield Now()
    price = prices[coin].mark if prices and coin in prices else next((m.held.entry[k] for k in m.held.entry if k[1] == coin), None)
    if price is None:                                                # nobody can say what it is worth; the next round asks again
        raise Lock("strange-position")
    body = {"order": None, "strategy": m.held.owner(coin) or STRANGER, "coin": coin, "market": "perp", "size": format(gap, "f"), "price": repr(price), "fee_micro": 0, "by": "exchange"}
    yield from write(m, New("filled", body, key=f"adopted:{coin}:{now}"), tell("strange-position", f"{coin}: {gap} coins that no order of ours explains."))
    if not m.state.lock:
        raise Lock("strange-position")


# ---------------------------------------------------------------- stops

def wanted_stops(m: Mind, coin: str) -> list[tuple[StopOrder, bool]]:
    """The stop of the strategy, and behind it the one for the worst day, never nearer."""
    found = next(((k, n) for k, n in m.held.size.items() if k[1] == coin and n), None)
    if found is None:
        return []
    (strategy, _), size = found
    leg = m.held.memory.legs.get((strategy, coin))
    after = next((o["after"] for o in m.held.open.values() if o["coin"] == coin and o["market"] == "perp" and o["after"]), None)
    own = leg.stop if leg else after["stop"] if after else None
    if own is None and not m.state.lock:
        raise Lock("position-without-a-plan")
    long, entry, places = size > 0, m.held.entry[strategy, coin], m.facts[coin].size_decimals
    side = 1 if long else -1
    far = entry * (1 - side * EMERGENCY)
    if own is not None:
        far = min(far, own * (1 - BEHIND)) if long else max(far, own * (1 + BEHIND))
    out = []
    for at, emergency in ((own, False), (far, True)):
        if at is None:
            continue
        trigger = (ticks.ceil_price if long else ticks.floor_price)(at, places)
        limit = (ticks.floor_price if long else ticks.ceil_price)(ticks.exact(float(trigger) * (1 - side * STOP_BAND)), places)
        text = (coin, not long, ticks.text(abs(size)), ticks.text(trigger), ticks.text(limit))
        out.append((StopOrder(canonical.digest([*text, emergency])[:32], *text), emergency))
    return out


def _is(r: Resting, w: StopOrder) -> bool:
    return (r.coin, r.buy, Decimal(r.size), Decimal(r.trigger)) == (w.coin, w.buy, Decimal(w.size), Decimal(w.trigger))


def guard(m: Mind, coin: str, from_ms: int | None = None, waited: int = 0) -> Flow:
    """Until this coin has just the stops it should have. The right one is placed and seen before a wrong one goes, so that no position is ever without one
    because of us. Ten seconds without, and everything closes."""
    now = yield Now()
    began, before = now if from_ms is None else from_ms, m.waited_ms - waited
    for tries in range(10**6):
        a: Answer = yield from whole(m, None, since(m))
        yield from book_rows(m, a.rows)
        a = yield from agree(m, coin, a)
        now = yield Now()
        resting = [r for r in a.account.resting if r.coin == coin]
        wanted = wanted_stops(m, coin)
        missing = [(w, e) for w, e in wanted if not any(_is(r, w) for r in resting)]
        seen = [r.id for r in resting if r.id in m.held.stops and not m.held.stops[r.id]["there"]]
        yield from write(m, *(New("stop_there", {"id": i}) for i in seen))
        if not missing:
            keep = [next(r.id for r in resting if _is(r, w)) for w, _ in wanted]
            extra = [r for r in resting if r.id not in keep]
            for r in extra:
                how = yield Cancel(r.id)
                if how == "gone" and r.id in m.held.stops:
                    yield from write(m, New("stop_gone", {"id": r.id, "why": "cancelled"}))
            lost = [i for i, s in m.held.stops.items() if s["coin"] == coin and i not in {r.id for r in resting}]
            yield from write(m, *(New("stop_gone", {"id": i, "why": "lost"}) for i in lost))
            if not extra:
                return
            continue
        own_missing = any(not e for _, e in missing)
        if own_missing and not m.state.lock and now - began - (m.waited_ms - before) > STOP_IN_MS:
            raise Lock("stop-missing")
        if tries >= 3 and (m.state.lock or not own_missing):         # closing goes on without it; and the one for the worst day may come at the next look
            yield from write(m, tell("stop-not-placed", f"{coin}: {'no stop' if own_missing else 'the emergency stop is not there'}."))
            return
        for w, emergency in missing:
            w = w._replace(id=canonical.digest([w, now])[:32])
            strategy = next(s for (s, c), n in m.held.size.items() if c == coin and n)
            yield from write(m, New("stop_sent", {"strategy": strategy, "emergency": emergency, **w._asdict()}))
            answer = yield Send(w)
            if answer not in (None, "no-answer"):
                yield from write(m, New("stop_gone", {"id": w.id, "why": "refused"}), tell("stop-refused", f"{coin}: the exchange refused a stop ({answer})."))
        yield Wait(0.5)


# ---------------------------------------------------------------- closing

def close_all(m: Mind, *, only: str | None = None) -> Flow:
    """Everything of the perpetuals, or of one strategy, until the exchange shows that it is gone. A coin keeps its stops until it is flat. Spot stays."""
    began = yield Now()
    told = False
    for n in range(10**6):
        a: Answer = yield from whole(m, None, since(m))
        yield from book_rows(m, a.rows)
        left = {c: p.size for c, p in a.account.positions.items() if p.size and (only is None or m.held.owner(c) == only)}
        for c in {*(r.coin for r in a.account.resting)} - a.account.positions.keys():
            for r in (r for r in a.account.resting if r.coin == c):
                if (yield Cancel(r.id)) == "gone" and r.id in m.held.stops:
                    yield from write(m, New("stop_gone", {"id": r.id, "why": "cancelled"}))
        if not left:
            return
        now = yield Now()
        if now - began > GONE_MS and not told:
            told = True
            yield from write(m, tell("still-open", f"After a minute still open: {', '.join(sorted(left))}. The stops stand; it goes on."))
        prices = yield Prices()
        for coin, size in sorted(left.items()):
            if prices is None or coin not in prices:
                continue
            p, places, buy = prices[coin], m.facts[coin].size_decimals, size < 0
            at = (p.ask if buy else p.bid) or p.mark
            limit = (ticks.floor_price if buy else ticks.ceil_price)(ticks.exact(at * (1 + (1 if buy else -1) * m.rules.band_close)), places)
            amount = ticks.text(ticks.exact(repr(abs(size))))
            strategy = m.held.owner(coin) or "unknown"
            out = Out(canonical.digest(["close", coin, amount, now, n])[:32], strategy, coin, "perp", "close", 0, buy, amount, ticks.text(limit), None, True)
            had = float(m.held.coins(coin))
            leg = m.held.memory.legs.get((strategy, coin))
            yield from write(m, New("sent", {"id": out.id, "strategy": strategy, "coin": coin, "market": "perp", "purpose": "close", "buy": buy, "size": amount, "limit": out.limit,
                                             "usd_micro": micro(abs(size) * p.mark), "losses": None, "keep": None, "had": had, "goal": 0.0, "before": leg and leg._asdict(), "after": None},
                                    key=f"order:{out.id}"))
            answer = yield Send(out)
            if answer not in (None, "no-answer"):
                yield from write(m, New("answered", {"order": out.id, "how": "refused", "code": answer}))
            else:
                yield from find(m, out.id, now)
        yield Wait(CLOSING_S[min(n, 2)])


def lock(m: Mind, code: str) -> Flow:
    if not m.state.lock:
        yield from write(m, New("locked", {"code": code}), tell("locked", f"Locked ({code}): every position in perpetuals is closed. Only your signature opens the program again."))


# ---------------------------------------------------------------- the start, a look, and a day

def recover(m: Mind) -> Flow:
    """After a new start, before anything else, also when it is switched off: what became of open orders, what happened meanwhile, and every stop."""
    a: Answer = yield from whole(m, None, since(m))
    if m.held.cash is None:
        yield from write(m, New("counted", {"perps_micro": micro(a.account.perps_usd), "spot_micro": micro(a.account.spot_usd)}))
        m.keys |= dict.fromkeys(f"row:{r.id}" for r in a.rows)       # what was before us is not ours
        if a.account.positions:
            raise Lock("strange-position")
    yield from book_rows(m, a.rows)
    for id in list(m.held.open):
        yield from find(m, id, m.held.open[id]["t_ms"]) if id in m.held.open else iter(())
    for coin in sorted({c for (_, c), n in m.held.size.items() if n} | a.account.positions.keys() | {r.coin for r in a.account.resting}):
        yield from guard(m, coin)


def look(m: Mind) -> Flow:
    """The account as it is: every position with its stops, the brakes, and what follows from them."""
    a: Answer = yield from whole(m, None, since(m))
    yield from book_rows(m, a.rows)
    for coin in sorted({c for (_, c), n in m.held.size.items() if n} | a.account.positions.keys() | {r.coin for r in a.account.resting}):
        yield from guard(m, coin)
    prices = yield Prices()
    if prices is None:
        return
    marks = {n: p.mark for n, p in prices.items()}
    a = yield from whole(m, None, since(m))
    now = yield Now()
    view = firewall.Now(now, m.rules, m.state, a.account, prices, limits.Done(), {}, m.held.expected(marks))
    wrong = firewall.unexplained(view)
    if wrong and "balance-unexplained" not in m.state.throttles:
        yield from write(m, New("throttled", {"code": "balance-unexplained"}), tell("balance-unexplained", f"The exchange and the ledger differ: {', '.join(wrong)}. Nothing new is opened."))
    elif not wrong and "balance-unexplained" in m.state.throttles:
        yield from write(m, New("eased", {"code": "balance-unexplained"}))
    yield from write(m, brakes.look(m.brakes, m.rules, a.account.perps_usd, m.held.results(marks)))
    follows = brakes.what_follows(m.brakes, m.rules, m.state)
    for n in follows:
        if n.kind == "locked":
            raise Lock(n.body["code"])
        yield from write(m, n, tell(n.body.get("code", n.kind).replace("budget", "budget-used"), f"{n.kind.replace('_', ' ')}: {n.body.get('strategy', '')} {n.body.get('code', '')}".strip() + "."))


def orders_of(m: Mind, d: Decided, left: Iterable[Out]) -> Flow:
    """The orders of a decision that are still to go, closing before opening. What became of one decides about the next: a lock ends it all."""
    wanted: dict[Key, strategies.Order] = {o.key: o for o in d.wanted}
    for out in left:
        if m.state.lock:
            return
        yield from place(m, out, wanted.get((out.strategy, out.coin)), reason="decided on the close of the day")


def close_what_was_asked(m: Mind) -> Flow:
    """`close_and_pause`, for one strategy or for all."""
    for which in sorted(m.state.closing):
        yield from close_all(m, only=None if which == EVERYTHING else which)
        yield from write(m, New("strategy_closed", {"strategy": None if which == EVERYTHING else which}), tell("closed", f"Closed: {'everything' if which == EVERYTHING else which}.", alarm=False))
