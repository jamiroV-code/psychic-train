"""Timeline and per-leg evidence models (Phase 07; contracts REF 10, 11.4; CR-P07-1, CR-P07-6).

`EventRecord` (Phase 01) is embedded unchanged. Title, link, the source's state word and the recipient label are
the source's own words (`source_text`, REF 13); every other string is computed and checked by the no-verdict gate.
A missing value is a named state or note, never 0 or blank. No score, position or outcome field exists.
"""
from __future__ import annotations

from typing import Literal, get_args

from pydantic import BaseModel, Field, model_validator

from api.models.pair_trading.common import SourceStatus, ValueState
from api.models.pair_trading.conditions import ConditionsResponse
from api.models.pair_trading.events import EventRecord
from api.models.pair_trading.headlines import CoverageGap, HeadlineItem
from api.models.pair_trading.supply import BorrowSample, NotBuiltFamily, TreasuryHolding, UnlockEvent
from api.models.screener import ChartHealth

_SOURCE_TEXT = {"source_text": True}

EventKind = Literal["unlock", "listing", "delisting", "governance-vote", "market-wide"]
EVENT_KINDS: tuple[str, ...] = get_args(EventKind)
DateBasis = Literal["announced", "scheduled", "observed"]
LaneId = Literal["conditions", "headlines", "governance", "supply"]
LANE_KINDS: dict[str, tuple[str, ...]] = {"conditions": (), "headlines": ("listing", "delisting", "market-wide"),
                                          "governance": ("governance-vote",), "supply": ("unlock",)}
CoverageNote = Literal[
    "events-in-range",                 # covered span holds the whole range and events are drawn
    "no-event-in-range",               # covered span holds the whole range, no event
    "partly-covered",                  # part of the range lies outside the covered span (span shown)
    "not-covered",                     # no part of the range is covered, or the coin is outside the source's list
    "collection-gap",                  # a collection gap inside the range (dates shown), no event
    "no-unlock-schedule-in-source",
    "schedule-has-no-events",
    "no-governance-source",            # "no governance source for this coin"
    "governance-space-unverified",
    "not-collected-yet",
    "source-unavailable",
]


class DrawScaleLimits(BaseModel):
    """Fixed logarithmic limits for the unlock marker size, in percent of circulating supply (D5)."""
    measure: Literal["pct_circulating"] = "pct_circulating"
    lower_pct: float
    upper_pct: float


class TimelineRange(BaseModel):
    start: str                         # ISO date, inclusive
    end: str                           # ISO date, inclusive
    default: bool                      # true when the request gave no range
    max_days: int


class EventDetail(BaseModel):
    source_state: str | None = Field(default=None, json_schema_extra=_SOURCE_TEXT)   # proposal state word as published
    recipient_label: str | None = Field(default=None, json_schema_extra=_SOURCE_TEXT)  # unlock recipient as published


class TimelineEvent(BaseModel):
    record: EventRecord
    date_basis: list[DateBasis]        # which of announced_at / scheduled_for / observed_at are present
    draw_scale: float | None           # unlock marker size in [0, 1] on the fixed scale; None: size unavailable
    title: str | None = Field(default=None, json_schema_extra=_SOURCE_TEXT)
    url: str | None = Field(default=None, json_schema_extra=_SOURCE_TEXT)
    detail: EventDetail | None = None

    @model_validator(mode="after")
    def _scale(self):
        if self.draw_scale is not None and not 0.0 <= self.draw_scale <= 1.0:
            raise ValueError("draw_scale lies in [0, 1]")
        return self


class KindCoverage(BaseModel):
    kind: EventKind
    state: ValueState
    note: CoverageNote
    reason: str | None = None          # one PAIR_TRADING_CLOSED_CODES code when the source is not ok
    covered_from: str | None
    covered_to: str | None
    unavailable_since: str | None = None
    gaps: list[CoverageGap] = Field(default_factory=list)   # collection gaps inside the requested range


class TimelineRow(BaseModel):
    row_id: str                        # coin id, or "market-wide:<source id>"
    coin_id: str | None                # None for a market-wide row
    symbol: str | None
    source_id: str | None = None       # market-wide rows: the announcement source
    pinned: Literal["long", "short"] | None
    events: list[TimelineEvent]
    coverage: list[KindCoverage]


class TimelineCounts(BaseModel):
    """SPEC outcome 34: a partition of the universe after the narrative filter."""
    coins_shown: int
    coins_with_schedule_nothing_in_range: int
    coins_without_schedule_source: int
    coins_schedule_source_unavailable: int
    hidden_by_filter: int
    total: int

    @model_validator(mode="after")
    def _partition(self):
        parts = (self.coins_shown + self.coins_with_schedule_nothing_in_range + self.coins_without_schedule_source
                 + self.coins_schedule_source_unavailable)
        if parts != self.total - self.hidden_by_filter:
            raise ValueError("the counts must partition the universe after the narrative filter")
        return self


class LaneHealth(BaseModel):
    lane: LaneId
    kinds: list[EventKind]
    state: ValueState
    reason: str | None = None          # one PAIR_TRADING_CLOSED_CODES code when not ok
    as_of: str | None = None


def _event_ids(rows: list[TimelineRow]) -> list[str]:
    return [e.record.id for r in rows for e in r.events]


class TimelineResponse(BaseModel):
    range: TimelineRange
    kinds: list[EventKind]
    rows: list[TimelineRow]            # coin rows: legs pinned first (long, short), then universe order
    market_wide_rows: list[TimelineRow]
    agenda: list[str]                  # the same event ids in date order (start, then row order)
    counts: TimelineCounts
    lanes: list[LaneHealth]
    draw_scale_limits: DrawScaleLimits
    conditions_context: ConditionsResponse | None   # Phase 08 figures, embedded unchanged (CR-P07-6)
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None

    @model_validator(mode="after")
    def _agenda(self):
        ids = _event_ids(self.rows + self.market_wide_rows)
        if len(ids) != len(set(ids)):
            raise ValueError("an event id appears twice")
        if sorted(ids) != sorted(self.agenda):
            raise ValueError("the agenda lists exactly the drawn event ids")
        return self


# --- `/evidence` (REF 10 row 07, AC-9) ----------------------------------------------------------------------------

UnlocksReason = Literal["no-unlock-schedule-in-source", "schedule-has-no-upcoming-unlock", "source-unavailable",
                        "source-not-approved"]
HeadlinesReason = Literal["no-headlines-in-period", "cannot-be-collected", "source-unavailable"]
SupplyReason = Literal["not-covered", "source-unavailable", "not-collected-yet"]
NarrativeReason = Literal["unassigned", "narrative-list-unavailable"]
DatedReason = Literal["no-dated-event-in-window"]


class _Block(BaseModel):
    state: ValueState
    sources: list[str]

    def _empty(self) -> bool:
        raise NotImplementedError

    @model_validator(mode="after")
    def _reason(self):
        if self._empty() and not getattr(self, "reason"):
            raise ValueError(f"an empty {type(self).__name__} needs its reason")
        return self


class UnlocksBlock(_Block):
    items: list[UnlockEvent]           # upcoming unlocks as produced by Phase 06, date order
    reason: UnlocksReason | None = None

    def _empty(self) -> bool:
        return not self.items


class HeadlinesBlock(_Block):
    items: list[HeadlineItem]          # items tagged to the leg, as produced by Phase 05
    period_start: str
    period_end: str
    reason: HeadlinesReason | None = None

    def _empty(self) -> bool:
        return not self.items


class SupplyBlock(_Block):
    borrow: list[BorrowSample]         # Phase 06 `/supply/evidence` families, unchanged
    treasury: list[TreasuryHolding]
    not_built: list[NotBuiltFamily]
    reason: SupplyReason | None = None

    def _empty(self) -> bool:
        return not any(b.state in ("ok", "stale") for b in self.borrow) and \
            not any(t.state in ("ok", "stale") for t in self.treasury)


class NarrativeMembership(BaseModel):
    id: str
    name: str
    primary: bool


class NarrativeBlock(_Block):
    items: list[NarrativeMembership]
    reason: NarrativeReason | None = None

    def _empty(self) -> bool:
        return not self.items


class DatedEventsBlock(_Block):
    row: TimelineRow                   # the leg's row from the same composition as `/timeline`
    window_start: str
    window_end: str
    reason: DatedReason | None = None  # the per-kind reasons are on `row.coverage`

    def _empty(self) -> bool:
        return not self.row.events


class LegEvidence(BaseModel):
    side: Literal["long", "short"]
    coin_id: str
    symbol: str
    unlocks: UnlocksBlock
    headlines: HeadlinesBlock
    supply: SupplyBlock
    narrative: NarrativeBlock
    dated_events: DatedEventsBlock


class EvidenceResponse(BaseModel):
    legs: list[LegEvidence]            # long, then short
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None
