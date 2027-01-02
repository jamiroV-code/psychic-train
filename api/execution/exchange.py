"""What this program asks of an exchange, and in which words it answers. Step 10 writes the real one; here only a made-up one exists.

Every call either answers in time (2 seconds for sending, 1 for a question) or raises `NoAnswer`. Whoever gets no answer knows nothing: not that it was
placed, and not that it was not."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, NamedTuple, Protocol

from api.execution.decide import Out
from api.execution.inputs import Fact
from api.execution.world import Account, Price


class NoAnswer(Exception):
    """Nothing is known."""


class Refused(Exception):
    """The exchange said no before it took the order. `str()` is the code."""


class StopOrder(NamedTuple):
    """Rests at the exchange and can only make smaller."""
    id: str
    coin: str
    buy: bool
    size: str
    trigger: str
    limit: str


class Row(NamedTuple):
    """One line of what happened: a fill, what holding cost, or money that went in or out. `id` is the exchange's own."""
    id: str
    kind: Literal["fill", "funding", "moved"]
    t_ms: int
    coin: str
    market: Literal["perp", "spot"]
    order: str | None                                                # the name that we gave, also for a stop
    size: str
    price: str
    usd: float                                                       # the fee of a fill; what funding or a move brought


class Found(NamedTuple):
    """What the exchange knows of an order by the name that we gave it."""
    status: Literal["unknown", "open", "done", "refused"]
    filled: str


class Exchange(Protocol):
    def facts(self) -> dict[str, Fact]: ...
    def prices(self) -> dict[str, Price]: ...
    def account(self) -> Account: ...
    def send(self, order: Out | StopOrder) -> None: ...
    def cancel(self, id: str) -> Literal["gone", "filled"]: ...
    def order(self, id: str) -> Found: ...
    def rows(self, since_ms: int) -> Sequence[Row]: ...
