"""`/supply/*` responses (Phase 06 Stage 2a, S2-A; contracts REF 10 row 06, 11.4, 12.2, 12.3, 12.5).

Every size is a `Sourced` figure with its source and date, or a named missing state (never 0). `kind_text` is a
closed computed code (CR-P06-KINDCODE): the document's own wording of a release is not exposed. Recipient labels and
the quoted rate texts are verbatim project text (`source_text`, REF 13 closed list). No field holds a threshold, a
countdown or an expected move.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from api.models.pair_trading.common import Provenance, SourceStatus, Sourced
from api.models.screener import ChartHealth

KIND_CODES = ("one-off", "step-change", "continuous-emission", "as-published")
KindCode = Literal["one-off", "step-change", "continuous-emission", "as-published"]
CurationReason = Literal["has-schedule", "continuous-emission", "no-schedule-published", "not-yet-researched",
                         "awaiting-review", "no-file", "source-not-approved"]
_SOURCE_TEXT = {"source_text": True}


class MeasureInputs(BaseModel):
    """The input facts behind the four measures; each `ok` measure carries the facts it used."""
    supply_date: str | None = None             # archive date of the supply snapshot used
    price_usd: float | None = None
    price_date: str | None = None              # UTC day of the daily bar whose close was used
    venue: str | None = None
    window_start: str | None = None            # first UTC day of the volume window
    window_end: str | None = None              # last UTC day of the volume window
    days_used: int | None = None


class _Measured(BaseModel):
    pct_circulating: Sourced[float]
    pct_max_supply: Sourced[float]
    usd_value: Sourced[float]
    usd_vs_average_daily_volume: Sourced[float]
    inputs: MeasureInputs

    @model_validator(mode="after")
    def _inputs(self):
        i = self.inputs
        if (self.pct_circulating.state == "ok" or self.pct_max_supply.state == "ok") and not i.supply_date:
            raise ValueError("an ok supply measure needs inputs.supply_date")
        if self.usd_value.state == "ok" and (i.price_usd is None or not i.price_date or not i.venue):
            raise ValueError("an ok usd_value needs inputs price_usd, price_date and venue")
        if self.usd_vs_average_daily_volume.state == "ok" and (
                not i.window_start or not i.window_end or not i.days_used):
            raise ValueError("an ok usd_vs_average_daily_volume needs inputs window_start, window_end, days_used")
        return self


class UnlockEvent(_Measured):
    # PT-Supply-PIT (UI-41, frozen 5.3.1): True when the US-dollar measures use the last daily close before the event
    # (a past day-precision unlock); False: today's close, labelled with its date as not as of the event.
    valued_at_event: bool = False
    id: str                                    # <coin_id>:<event_id> (= EventRecord.id)
    coin_id: str
    event_id: str
    kind: Literal["one-off", "step-change"] | None
    kind_text: KindCode                        # closed computed code; "as-published" when kind is None
    date: str
    date_precision: Literal["day", "month", "quarter"]
    end: str | None
    tokens: str | None                         # whole tokens as stated (exact decimal string)
    tokens_per_year: str | None                # a step change carries the rate after the step
    tokens_derivation: Literal["stated", "computed-from-stated-share"] | None
    recipient_label: str | None = Field(json_schema_extra=_SOURCE_TEXT)
    source_url: str
    source_published_on: str | None
    checked_at: str
    schedule_recorded_on: str                  # archive date of the snapshot used
    reconstructed_from: str | None             # first effective archive date, for an event dated before it
    treasury_transfer: bool | None
    relocked: bool | None
    flag_basis: Literal["project-statement"] | None
    flag_source_url: str | None

    @model_validator(mode="after")
    def _shape(self):
        if (self.kind is None) != (self.kind_text == "as-published"):
            raise ValueError("kind_text is as-published exactly when kind is None")
        if self.kind is not None and self.kind_text != self.kind:
            raise ValueError("kind_text repeats kind when kind is stated")
        if self.flag_basis is None and (self.treasury_transfer is not None or self.relocked is not None):
            raise ValueError("a flag needs flag_basis")
        if self.flag_basis is not None and not self.flag_source_url:
            raise ValueError("flag_basis needs flag_source_url")
        if self.date_precision in ("month", "quarter") and not self.end:
            raise ValueError("a month or quarter event needs end")
        return self


class EmissionRate(_Measured):
    """Continuous emission: one yearly row; the four measures apply to the yearly amount ("per year")."""
    id: str
    coin_id: str
    event_id: str
    tokens_per_year: str
    start: str | None
    end: str | None                            # None: open-ended issuance
    rate_basis: str | None                     # curator wording; passes the word lists
    recipient_label: str | None = Field(json_schema_extra=_SOURCE_TEXT)
    source_url: str
    checked_at: str
    schedule_recorded_on: str


class RateIssuance(BaseModel):
    """A rate stated as a percentage (REF 12.5): no event, no measure; the calculated yearly figure with its label."""
    id: str
    coin_id: str
    event_id: str
    valid_from: str
    rate_percent: str | None
    rate_text: str | None = Field(json_schema_extra=_SOURCE_TEXT)
    rate_base: Literal["total-supply", "staked-supply", "as-stated"]
    rate_base_text: str = Field(json_schema_extra=_SOURCE_TEXT)
    recipient_label: str | None = Field(json_schema_extra=_SOURCE_TEXT)
    source_url: str
    checked_at: str
    schedule_recorded_on: str
    issuance_per_year_calculated: Sourced[str]
    label: str | None                          # REF 12.5 label, never left off when a figure is shown


class CurationState(BaseModel):
    reason: CurationReason
    status: str | None                         # the entry's status as filed, None without a file
    review_status: Literal["proposed", "approved"] | None
    approved_on: str | None
    batch: str | None
    checked_at: str | None                     # newest checked_at in the entry


class ScheduleCoverage(BaseModel):
    """REF 11.4 shape."""
    state: Literal["has-schedule", "zero-events", "no-schedule-in-source"]
    covered_from: str | None
    covered_to: str | None
    prov: Provenance


class RevisionValue(BaseModel):
    date: str | None = None
    date_precision: str | None = None
    end: str | None = None
    tokens: str | None = None
    tokens_per_year: str | None = None
    rate_percent: str | None = None
    rate_base: str | None = None
    stated_base_amount: str | None = None


class UnlockRevision(BaseModel):
    id: str
    event_id: str
    change: Literal["moved", "resized", "added", "removed"]
    first_seen_on: str                         # archive date of the first effective snapshot holding the change
    earlier_on: str                            # archive date of the snapshot compared against
    earlier: RevisionValue | None
    later: RevisionValue | None
    later_checked_at: str | None
    gap_days: int                              # archive days missing between earlier_on and first_seen_on

    @model_validator(mode="after")
    def _sides(self):
        if self.change != "added" and self.earlier is None:
            raise ValueError(f"{self.change} keeps the earlier value")
        if self.change != "removed" and self.later is None:
            raise ValueError(f"{self.change} needs the later value")
        return self


class ArchiveGap(BaseModel):
    """Days the comparison could not use: no archive (`archive_gap`) or the entry not effective that day."""
    kind: Literal["archive_gap", "not_effective"]
    start: str
    end: str
    days: int


class SupplyUnlocksResponse(BaseModel):
    coin_id: str | None                        # None only while the coin list itself is missing (R-6)
    symbol: str
    curation: CurationState
    coverage: ScheduleCoverage
    schedule_recorded_on: str | None           # archive date of the snapshot used; None: no effective snapshot
    reconstructed_from: str | None
    events: list[UnlockEvent]
    emission_rates: list[EmissionRate]
    rate_rows: list[RateIssuance]
    unclassified: int                          # events shown "as published"
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None


class SupplyRevisionsResponse(BaseModel):
    coin_id: str | None                        # None only while the coin list itself is missing (R-6)
    symbol: str
    first_effective_on: str | None
    last_archive_on: str | None
    revisions: list[UnlockRevision]
    gaps: list[ArchiveGap]
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None


class CoinCoverage(BaseModel):
    coin_id: str
    symbol: str | None
    coverage: ScheduleCoverage
    curation: CurationState


class SupplyCoverageResponse(BaseModel):
    coins: list[CoinCoverage]
    has_schedule: list[str]                    # coin ids, by name of the group
    zero_events: list[str]
    no_schedule_in_source: list[str]
    archive_from: str | None
    archive_to: str | None
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None


# --- Phase 06 Stage 2b (S2-F1): `/supply/evidence` ----------------------------------------------------------------

EvidenceState = Literal["ok", "stale", "not-covered", "not-collected-yet", "source-unavailable", "not-approved"]


class BorrowSample(BaseModel):
    """One venue's newest daily sample for one coin. The rate is per hour at the stated VIP level; the cap is a
    per-account limit, not a pool size. Missing = a named state with `None` values, never 0."""
    venue_id: str
    label: str                                 # "Bybit hourly borrow rate (No VIP)"
    cap_label: str                             # "per-account borrow cap"
    state: EvidenceState
    reason: str | None = None                  # one PAIR_TRADING_CLOSED_CODES code
    sample_date: str | None                    # UTC day of the sample shown (or that named the coin not covered)
    fetched_at: str | None
    last_good_date: str | None                 # newest stored sample during an outage
    borrowable: bool | None                    # as the venue states it
    hourly_borrow_rate: float | None
    per_account_borrow_cap: float | None


class TreasuryEntry(BaseModel):
    name: str = Field(json_schema_extra=_SOURCE_TEXT)     # the holder's own name, verbatim via CoinGecko
    symbol: str | None = None
    country: str | None = None
    total_holdings: float | None = None
    total_entry_value_usd: float | None = None
    percentage_of_total_supply: float | None = None


class TreasuryHolding(BaseModel):
    """Public treasury holdings of one entity type, dated, "via CoinGecko"; page 1 only (the largest `page_limit`)."""
    entity: Literal["companies", "governments"]
    state: EvidenceState
    reason: str | None = None
    fetched_at: str | None
    label: str                                 # "via CoinGecko"
    page_limit: int
    total_holdings: float | None
    entries: list[TreasuryEntry]


class NotBuiltFamily(BaseModel):
    family: Literal["staking", "exchange-balances", "labelled-transfers", "buyback-burn"]
    state: Literal["not-built"]
    reason: Literal["no-approved-source"]


class SupplyEvidenceResponse(BaseModel):
    coin_id: str | None                        # None only while the coin list itself is missing (R-6)
    symbol: str
    borrow: list[BorrowSample]
    treasury: list[TreasuryHolding]
    not_built: list[NotBuiltFamily]
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None
