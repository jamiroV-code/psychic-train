"""Carries out what the steps of `core` ask for. The only place where the ledger, the exchange and the clock meet."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import time
from typing import Any, Protocol

from api.execution.core import Answer, Ask, Cancel, Flow, Lock, Mind, Now, Prices, Send, Wait, Write, close_all, lock
from api.execution.exchange import Exchange, NoAnswer, Refused
from api.execution.ledger import Ledger


class Time(Protocol):
    now_ms: int

    def wait(self, seconds: float) -> None: ...

    def together(self, calls: Sequence[Callable[[], Any]]) -> list[Any]: ...


class RealTime:
    """The clock of the machine. Three questions at once are three short threads that only read; everything else is one thread."""

    def __init__(self) -> None:
        self._pool = ThreadPoolExecutor(3, thread_name_prefix="ask")

    @property
    def now_ms(self) -> int:
        return time.time_ns() // 1_000_000

    def wait(self, seconds: float) -> None:
        time.sleep(seconds)

    def together(self, calls: Sequence[Callable[[], Any]]) -> list[Any]:
        return [f.result() for f in [self._pool.submit(c) for c in calls]]


def _try(call: Callable[..., Any], *a: Any) -> Any:
    try:
        return call(*a)
    except NoAnswer:
        return None


def carry_out(action: Any, ledger: Ledger, exchange: Exchange, clock: Time) -> Any:
    match action:
        case Write(new, blobs):
            return ledger.append(clock.now_ms, new, blobs)
        case Send(order):
            try:
                return exchange.send(order)
            except NoAnswer:
                return "no-answer"
            except Refused as e:
                return str(e)
        case Ask(order, since_ms):
            found, rows, account = clock.together([partial(_try, exchange.order, order) if order else lambda: (), partial(_try, exchange.rows, since_ms), partial(_try, exchange.account)])
            return Answer(found, None if rows is None else tuple(rows), account)
        case Cancel(id):
            try:
                return exchange.cancel(id)
            except NoAnswer:
                return "no-answer"
        case Prices():
            return _try(exchange.prices)
        case Wait(seconds):
            return clock.wait(seconds)
        case Now():
            return clock.now_ms
    raise TypeError(action)


def run(flow: Flow, ledger: Ledger, exchange: Exchange, clock: Time, *, before: Callable[[Any], None] = lambda _: None) -> Any:
    """`before` is called with every action before it is carried out; a test stops the program there."""
    answer = None
    while True:
        try:
            action = flow.send(answer)
        except StopIteration as done:
            return done.value
        before(action)
        answer = carry_out(action, ledger, exchange, clock)


def safely(m: Mind, flow: Flow) -> Flow:
    """A step that finds something only the owner may open again locks the program and closes everything, and goes on closing until it is done."""
    try:
        return (yield from flow)
    except Lock as e:
        yield from lock(m, e.code)
    yield from closing(m)


def closing(m: Mind) -> Flow:
    while True:
        try:
            return (yield from close_all(m))
        except Lock as e:                                            # locked already; a position that is strange is closed like any other
            yield from lock(m, e.code)
            yield Wait(1.0)
