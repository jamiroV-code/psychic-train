"""The section's honesty contract (contracts REF section 4). Frozen after Phase 01: change only through the
contract owner.

Every value the section shows is a `Sourced[...]`: a value with its source and date, or a named missing state. The
invariants are model validators, so a response that breaks one cannot be built:

1. `ok` needs a value and a provenance with `source_id` and `observed_at`.
2. `identity-unverified` never carries a value.
3. A value is allowed only for `ok`, `stale` and `source-unavailable` (last good data, dated by
   `unavailable_since`); any carried value is dated by its provenance.
4. No numeric default: a field that can be missing is `Sourced[...]`, never a bare `0`.
5. Every response model carries `sources: list[SourceStatus]` and `generated_at` (checked over the section's model
   list by the no-verdict contract test).
"""
from __future__ import annotations

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, model_validator

T = TypeVar("T")

ValueState = Literal[
    "ok", "stale",
    "source-unavailable",        # source failed; last good value may still be carried, dated
    "identity-unverified",       # value is ALWAYS None
    "no-market-data-source",     # coin has no verified market on any approved source
    "not-covered",               # coin is outside this measure's coverage list
    "missing",                   # source answered, this value absent
    "unavailable-input",         # a derived measure lacks one input
    "not-enough-history",
    "not-collected-yet",         # forward-only series before its first sample
    "anchor-not-covered",        # no collected bar at the anchor (not a late listing)
    "conversion-unavailable",    # native bar exists, no verified quote->USD bar at that time
    "source-not-approved",       # adapter refused: no approval record
]

BarInterval = Literal["1m", "5m", "15m", "1h", "4h", "1d"]

VALUE_STATES: tuple[str, ...] = ValueState.__args__
CARRIES_VALUE = frozenset({"ok", "stale", "source-unavailable"})


class Provenance(BaseModel):
    source_id: str               # key in sources.json
    source_label: str
    venue: str | None = None     # exchange name when the value is venue-specific
    observed_at: str | None      # the source's own time for the value, ISO-8601 Z
    fetched_at: str | None       # when this site fetched it
    unit: str | None = None      # e.g. "tokens", "percent", "USD per coin"
    quote: str | None = None     # native quote of the market the value came from: USDT | USDC | USD
    fx_source_id: str | None = None    # quote->USD conversion series used; None when quote == USD
    fx_observed_at: str | None = None  # time of the conversion bar used


class Sourced(BaseModel, Generic[T]):
    value: T | None
    state: ValueState
    reason: str = ""             # short plain text; never a verdict
    prov: Provenance | None = None
    unavailable_since: str | None = None

    @model_validator(mode="after")
    def _invariants(self):
        if self.state == "identity-unverified" and self.value is not None:
            raise ValueError("state identity-unverified never carries a value")
        if self.state == "ok" and self.value is None:
            raise ValueError("state ok needs a value")
        if self.value is not None:
            if self.state not in CARRIES_VALUE:
                raise ValueError(f"state {self.state} cannot carry a value; a missing value is a named state")
            if self.prov is None or not self.prov.source_id or not self.prov.observed_at:
                raise ValueError(f"state {self.state} with a value needs prov with source_id and observed_at")
            if self.state == "source-unavailable" and not self.unavailable_since:
                raise ValueError("a carried last good value needs unavailable_since")
        return self


class SourceStatus(BaseModel):
    source_id: str
    label: str
    family: str
    state: Literal["ok", "stale", "unavailable", "not-approved", "not-collected-yet"]
    last_success_at: str | None
    unavailable_since: str | None
    covered: int                 # coins covered
    total: int                   # universe size
    reason: str | None = None    # CR-P06-REASON: one PAIR_TRADING_CLOSED_CODES code only; None = no reason


class Coverage(BaseModel):
    shown: int
    hidden: int
    unavailable: int
    total: int


class Distribution(BaseModel):
    """A cross-section of one column (PT-UI-2b1 D-P2b-2): the five quartile points over the `n` values used, linear
    interpolation. `n = 0` gives every point `None`, never 0. Python computes it; the web only places it."""
    min: float | None
    q25: float | None
    median: float | None
    q75: float | None
    max: float | None
    n: int
