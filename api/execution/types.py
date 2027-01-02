"""What can be written in the ledger: one strict form per kind. A step that needs more adds a kind here, never a table.

`BODIES` is the whole list. A kind that is not in it, a field too many or a value of another type is refused when it is written."""
from __future__ import annotations

from typing import Annotated, Any, Literal, NamedTuple

from pydantic import BaseModel, ConfigDict, Field

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")]
Code = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,59}$")]
Short = Annotated[str, Field(max_length=200)]
Uuid = Annotated[str, Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")]
Cmd = Literal["approve_rules", "arm", "disarm", "reset", "start_strategy", "resume_strategy", "ack_replay_mismatch"]
Mode = Literal["dry_run", "paper", "live"]
What = Literal["pause", "close_and_pause", "stop_all"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)


class Command(Strict):
    """What the owner signs. `head`: the newest event that changed the state, so a command cannot be kept for later. `target`: the rule set, the lock
    or the difference it is about."""
    cmd: Cmd
    nonce: Uuid
    issued_ms: int = Field(ge=0)
    head: Digest
    target: Digest | None = None
    strategy: Name | None = None
    mode: Mode | None = None


class Started(Strict):
    """The program began. `owner`: the fingerprint of the only key it listens to."""
    commit: Short
    owner: Digest


class Commanded(Strict):
    """A file with a good signature, carried out or refused (`refused` says why)."""
    command: Command
    refused: Code | None


class FileRefused(Strict):
    """A file that did nothing: no command, a bad signature, a request that is more than stopping."""
    why: Code


class Stop(Strict):
    """Asked without a signature, by the site or the owner. It can only stop. Without `strategy` it is about all of them."""
    what: What
    strategy: Name | None
    request_id: Uuid
    reason: Short


class Throttled(Strict):
    """Nothing new and nothing larger until this reason is gone. `about`: the digest of what it was, when the owner must name it."""
    code: Code
    about: Digest | None = None


class Eased(Strict):
    code: Code


class Locked(Strict):
    """Everything closes, and only a signature opens the program again."""
    code: Code


class StrategyPaused(Strict):
    """By the program itself: the loss budget of this strategy is used up."""
    strategy: Name
    code: Code


class StrategyClosed(Strict):
    """What `close_and_pause` asked is done: no position of this strategy is left, or of any when it was asked for all."""
    strategy: Name | None


class Made(Strict):
    """A decision, once a day (`key` is its day). Its exact inputs and what came out stand beside the events, under these digests."""
    day_ms: int = Field(ge=0)
    inputs: Digest
    outputs: Digest


Micro = Annotated[int, Field(ge=-10**15, le=10**15)]
Market = Literal["perp", "spot"]


class Looked(Strict):
    """The account of the perpetuals as the exchange says it is, and what every strategy earned until now: from its own fills and its own funding, at the
    mark price of the same moment. `braking`: whether the brake on the room is on after this look."""
    equity_micro: Micro
    results_micro: dict[str, Micro]
    braking: bool


class Moved(Strict):
    """Money that the owner put in the perpetual account, or took out (below zero)."""
    usd_micro: Micro


class Warned(Strict):
    """The owner was told that this strategy has used much of its budget."""
    strategy: Name


class Sent(Strict):
    """Written before the order leaves. `losses`: what the whole book with this order would lose in the three shocks, as parts of the account."""
    id: Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
    strategy: Name
    coin: Short
    market: Market
    purpose: Literal["open", "enlarge", "reduce", "close"]
    buy: bool
    size: Short
    limit: Short
    usd_micro: Annotated[int, Field(ge=0, le=10**15)]
    losses: dict[str, float] | None


class Filled(Strict):
    """What the exchange filled, once per fill (`key`). `order`: ours, or None for a stop or the exchange itself."""
    order: Short | None
    strategy: Name
    coin: Short
    market: Market
    size: Short                                                      # with its sign
    price: Short
    fee_micro: Micro
    by: Literal["order", "stop", "exchange"]


BODIES: dict[str, type[Strict]] = {
    "started": Started, "commanded": Commanded, "file_refused": FileRefused, "stop": Stop, "throttled": Throttled, "eased": Eased, "locked": Locked,
    "strategy_paused": StrategyPaused, "strategy_closed": StrategyClosed, "made": Made, "looked": Looked, "moved": Moved, "warned": Warned,
    "sent": Sent, "filled": Filled,
}


class New(NamedTuple):
    """An event before it stands in the ledger. `key`: what may happen once. `file_sha256`: the file it came from, which is read once."""
    kind: str
    body: dict[str, Any]
    key: str | None = None
    file_sha256: str | None = None


class Event(NamedTuple):
    seq: int
    t_ms: int
    kind: str
    key: str | None
    file_sha256: str | None
    body: dict[str, Any]
    prev: str
    digest: str
