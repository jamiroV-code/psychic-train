"""Identity registry rows and the Phase 01 responses: `/section`, `/universe`, `/identity` (contracts REF 5, 10).

Every response carries `generated_at` and `sources` (REF 4 invariant 5). `market_cap_rank` is the snapshot's own
market-value position: a fact about the list, the single documented exception of the no-verdict gate.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, model_validator

from api.models.pair_trading.common import SourceStatus, Sourced, ValueState

MarketStatus = Literal["verified", "unverified", "none", "legacy"]


class Evidence(BaseModel):
    method: Literal["venue-field", "venue-announcement", "third-party-mapping", "owner-check",
                    "price-consistency"] | None = None
    ref: str
    checked_at: str | None = None


class ListingStart(BaseModel):
    date: str | None = None
    at: str | None = None
    basis: Literal["venue-onboard-field", "venue-announcement", "unknown"] = "unknown"


class Market(BaseModel):
    source_id: str
    market: str
    kind: Literal["perp", "spot"]
    quote: Literal["USDT", "USDC", "USD"]
    multiplier: float
    status: MarketStatus
    evidence: Evidence
    listing_start: ListingStart = ListingStart()
    valid_from: str | None = None
    valid_to: str | None = None
    flags: list[str] = []                     # review notes, e.g. a multiplier read from the ticker spelling

    @model_validator(mode="after")
    def _evidence(self):
        if self.multiplier <= 0:
            raise ValueError("multiplier must be positive")
        if self.status in ("verified", "unverified") and not (self.evidence.method and self.evidence.checked_at):
            raise ValueError(f"a {self.status} market needs evidence.method and evidence.checked_at")
        return self


class LineageRow(BaseModel):
    prior_symbol: str
    change: Literal["rename", "redenomination"]
    ratio: float | None = None
    effective_date: str | None = None
    evidence: Evidence


class CoinIdentity(BaseModel):
    symbol: str
    alt_ids: list[str] = []
    markets: list[Market] = []
    lineage: list[LineageRow] = []


class Registry(BaseModel):
    as_of: str
    status: Literal["proposed", "reviewed"]
    coins: dict[str, CoinIdentity]
    references: dict[str, CoinIdentity] = {}


class UniverseMarket(BaseModel):
    """One cell of the coin list: this coin's market on one price source."""
    source_id: str
    label: str
    kind: Literal["perp", "spot"] | None
    state: ValueState
    registry_status: MarketStatus | None      # registry row status; None = no row for this source
    market: str | None                        # venue market name, only when the identity is verified
    quote: str | None
    multiplier: float | None


class UniverseCoin(BaseModel):
    coin_id: str | None                       # None only under a symbol-only `reference` override
    symbol: str
    name: Sourced[str]
    market_cap_rank: int
    narratives: list[str]
    primary_narrative: str | None
    unassigned: bool
    price_source: Sourced[str]
    markets: list[UniverseMarket]
    lineage: list[LineageRow]


class UniverseNarrative(BaseModel):
    id: str
    name: str
    count: int


class SourceCoverage(BaseModel):
    """Registry rows per price source (independent of approval): coins with a current verified row, coins with only
    unverified or legacy rows, coins with no row. `SourceStatus.covered` is the shown count (state ok)."""
    source_id: str
    label: str
    verified: int
    unverified: int
    absent: int
    total: int


class Parity(BaseModel):
    narrative_eligible_count: int
    count: int
    match: bool                               # False when there is no snapshot list to compare
    reason: str = ""                          # why match is False when the counts were not comparable


class UniverseResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    as_of: Sourced[str]
    narratives_as_of: Sourced[str]
    count: int
    coins: list[UniverseCoin]
    narratives: list[UniverseNarrative]
    coverage_by_source: list[SourceCoverage]
    parity: Parity


class HeadlineCount(BaseModel):
    """The shell's one-line headline count (UI spec 4.1, PT-UI-2a D-P2-7): items stored in the window
    `(window_start, window_end]` (by `first_seen_at`, every lane, round-ups included) and how many of the approved
    headline lanes had a successful run in it. A failure is a named state with no value, never 0."""
    stored: Sourced[int]
    window_start: str
    window_end: str
    lanes_collected: int
    lanes_approved: int


class SectionResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    universe_as_of: Sourced[str]
    eligible_count: Sourced[int]
    identity_status: Literal["proposed", "reviewed"]
    headlines_24h: HeadlineCount


class IdentityMarket(BaseModel):
    """A registry row with its current state. The venue market name and the unit factor are withheld (None) unless
    the row is verified (REF 5 rule 1: an unverified row gives no market and no figure)."""
    source_id: str
    label: str
    state: ValueState
    registry_status: MarketStatus
    kind: Literal["perp", "spot"]
    quote: Literal["USDT", "USDC", "USD"]
    market: str | None
    multiplier: float | None
    evidence: Evidence
    listing_start: ListingStart
    valid_from: str | None
    valid_to: str | None
    flags: list[str]


class IdentityResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    coin_id: str | None
    symbol: str
    name: Sourced[str]
    alt_ids: list[str]
    identity_status: Literal["proposed", "reviewed"]
    markets: list[IdentityMarket]
    lineage: list[LineageRow]
