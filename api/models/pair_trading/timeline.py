"""Timeline and per-leg evidence models (Phase 07; contracts REF 10, 11.4; CR-P07-1, CR-P07-6).

`EventRecord` (Phase 01) is embedded unchanged. Title, link, the source's state word and the recipient label are
the source's own words (`source_text`, REF 13); every other string is computed and checked by the no-verdict gate.
A missing value is a named state or note, never 0 or blank. No score, position or outcome field exists.
"""
from __future__ import annotations

from typing import Literal, get_args

from pydantic import BaseModel, Field, model_validator

from api.models.pair_trading.common import Provenance, SourceStatus, ValueState
from api.models.pair_trading.conditions import ConditionsResponse
from api.models.pair_trading.events import EventKind, EventRecord
from api.models.pair_trading.headlines import CoverageGap, HeadlineItem
from api.models.pair_trading.supply import BorrowSample, NotBuiltFamily, TreasuryHolding, UnlockEvent
from api.models.screener import ChartHealth

_SOURCE_TEXT = {"source_text": True}

EVENT_KINDS: tuple[str, ...] = get_args(EventKind)
DateBasis = Literal["announced", "scheduled", "observed"]
LaneId = Literal["conditions", "headlines", "governance", "supply"]
LANE_KINDS: dict[str, tuple[str, ...]] = {
    "conditions": (),
    "headlines": ("listing", "delisting", "market-wide", "official-notice", "news", "protocol-release",
                  "security-advisory", "service-incident"),
    "governance": ("governance-vote",), "supply": ("unlock",)}
# Event families (frozen 4.3; the index's `FAMILIES`) and the kinds each holds, in kind-code order.
EventFamily = Literal["exchange", "official", "news", "protocol", "service-status", "supply"]
FAMILY_KINDS: dict[str, tuple[str, ...]] = {
    "exchange": ("listing", "delisting", "market-wide"), "official": ("official-notice",), "news": ("news",),
    "protocol": ("governance-vote", "protocol-release", "security-advisory"), "service-status": ("service-incident",),
    "supply": ("unlock",)}
NewsScope = Literal["legs", "all"]     # frozen 7.1: news for the pinned legs only unless "news for all coins" (TT-41)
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


# --- Timetable v2 Slice 1a: read-model contracts (frozen 7.1, 7.2; CR-1a-5, CR-1a-6, CR-1a-10, CR-1a-11) -----------

TimelineScope = Literal["all", "legs", "long", "short"]
TimelineTier = Literal["1h", "4h", "1d"]
DatePrecision = Literal["instant", "day", "month", "quarter"]
# Footprint columns (Slice 6, frozen 7.2, 7.3): "<subject>.<field>", sorted server-side with `align_by` and `orient`.
FootprintSort = Literal[
    "pair.change_pre_7d", "pair.change_pre_24h", "pair.change_post_24h", "pair.change_post_72h",
    "pair.change_post_7d", "pair.change_post_14d", "pair.vol_ratio_24h_vs_20d", "pair.corr_change_7d_vs_30d",
    "pair.volume_relative_24h_long", "pair.volume_relative_24h_short",
    "coin.change_pre_7d", "coin.change_pre_24h", "coin.change_post_24h", "coin.change_post_72h",
    "coin.change_post_7d", "coin.change_post_14d", "coin.vol_ratio_24h_vs_20d", "coin.volume_relative_24h",
    "coin.unlock_days_of_adv"]
FOOTPRINT_SORTS: tuple[str, ...] = get_args(FootprintSort)
LedgerSort = Literal["date", "coin", "kind", FootprintSort]
AlignBy = Literal["effective_at", "known_at", "announced_at"]
Orient = Literal["long_minus_short", "event_leg_minus_other"]
LedgerDir = Literal["asc", "desc"]
RevisionChange = Literal["moved", "resized", "added", "removed"]
# Stub flag bits (frozen 7.1) and the date-basis bitmask; `in_span` stays 0 until spans exist (Slice 6).
# `inside_bar` (2) is set for the request's `tf`; `inside_1h`, `inside_4h`, `inside_1d` (Slice 2, D2-4) by the same
# rule for every tier, so the client reads the current tier's bit and a tier change makes no stubs request.
# `market_row` (512, Slice 4): the stub's `row` indexes `market_wide_rows`, not `rows`; with the headline kinds a
# market-wide row holds more than the `market-wide` kind, so the kind alone no longer says which list `row` is in.
# `one_off` (1024) and `step_change` (2048), Slice 4: the curated unlock kind, so a one-off draws a diamond on a cliff
# stem (TT-44) and a step sits at the start of its emission band (TT-43); neither for other unlocks.
STUB_FLAGS: dict[str, int] = {"revised": 1, "inside_bar": 2, "known_after_event": 4, "both_legs": 8, "open_end": 16,
                              "in_span": 32, "inside_1h": 64, "inside_4h": 128, "inside_1d": 256, "market_row": 512,
                              "one_off": 1024, "step_change": 2048}
BASIS_BITS: dict[str, int] = {"announced": 1, "scheduled": 2, "observed": 4}


class EventStubs(BaseModel):
    """Parallel columns, one entry per event, in the server's date order (frozen 7.1). No title, link, provenance,
    revision list or footprint (TT-4): `/timeline/events` serves those."""
    id: list[str]
    kind: list[int]                    # code -> `kind_codes`
    row: list[int]                     # index into `rows` (coin events) or `market_wide_rows` (market-wide events)
    start_ms: list[int]                # effective_at, epoch milliseconds
    end_ms: list[int | None]           # span end; None for a point event and for an open end (flag open_end)
    known_ms: list[int]                # known_at
    prec: list[int]                    # code -> `prec_codes`
    basis: list[int]                   # bitmask announced=1, scheduled=2, observed=4
    scale: list[float | None]          # unlock draw_scale; None: size unavailable or not an unlock
    size_pct: list[float | None]       # unlock size, percent of circulating supply
    flags: list[int]                   # STUB_FLAGS bits: revised=1, inside_bar=2, ..., inside_1h=64, inside_4h=128, inside_1d=256

    @model_validator(mode="after")
    def _parallel(self):
        n = len(self.id)
        if any(len(getattr(self, f)) != n for f in type(self).model_fields):
            raise ValueError("stub columns are parallel arrays of one length")
        return self


class TimelineRowV2(BaseModel):
    """A v1 row without its events: the stubs point at it through `row`."""
    row_id: str
    coin_id: str | None
    symbol: str | None
    source_id: str | None = None
    pinned: Literal["long", "short"] | None
    coverage: list[KindCoverage]


class TimelineFamily(BaseModel):
    """One event family of the response (frozen 7.1 `families`): its kinds asked for, the best state among its
    sources, and which coins it is drawn for (`none` with a closed `reason` when it cannot be drawn, TT-41)."""
    family: EventFamily
    kinds: list[EventKind]
    state: ValueState
    drawn: Literal["all", "legs", "none"]
    reason: str | None = None          # one PAIR_TRADING_CLOSED_CODES code: `legs_not_chosen` for news without legs
    sources: list[str]                 # the family's sources whose states make `state`


class EmissionSegment(BaseModel):
    """One stated emission rate of a `step-change` unlock (frozen 3.7, TT-43): from its step to the next step, or an
    open end after the last one. `tokens_per_year` is the curated text as stated, never recomputed (D-C-3)."""
    coin_id: str
    event_id: str                      # the step's unlock id (`<coin>:<event_id>`, as in the stubs)
    start: str                         # ISO date of the step
    end: str | None                    # ISO date of the next step; None with `open_end`
    open_end: bool
    tokens_per_year: str               # decimal text as stated
    rate_basis: str | None = None
    source_id: str
    prov: Provenance


class PlannedLine(BaseModel):
    """A future scheduled item of a pinned leg (frozen 3.9, TT-45): an unlock at its date or a governance vote at its
    end. The server sends every one in the range; the view draws at most 8 (D-C-4). Never a countdown."""
    id: str                            # the event id, as in the stubs
    kind: Literal["unlock", "governance-vote"]
    coin_id: str
    symbol: str | None
    side: Literal["long", "short"]
    at: str                            # ISO instant: the unlock's start, the vote's end
    prec: DatePrecision
    source_id: str


class TimelineSpan(BaseModel):
    """Events of at least two families within 2H on one row (frozen 5.5); the family count is the only number."""
    row_id: str                        # a coin id, or "market-wide" for the market band
    start: str
    end: str
    families: list[str]
    event_ids: list[str]


class TimelineResponseV2(BaseModel):
    """`GET /timeline?v=2` (frozen 7.1): columnar stubs over the full query range from one immutable snapshot."""
    range: TimelineRange
    kinds: list[EventKind]
    scope: TimelineScope
    news: NewsScope
    families: list[TimelineFamily]
    tf: TimelineTier                   # the tier `inside_bar` is computed for (frozen 4.2)
    asof: str | None                   # "as known on" instant; None: live
    rows: list[TimelineRowV2]          # legs pinned first (long, short), then universe order
    market_wide_rows: list[TimelineRowV2]
    counts: TimelineCounts
    lane_health: list[LaneHealth]
    draw_scale_limits: DrawScaleLimits
    kind_codes: dict[int, EventKind]
    prec_codes: dict[int, DatePrecision]
    stubs: EventStubs
    snapshot_gen: int                  # the snapshot every value came from; paging restarts when it changes
    index_as_of: str                   # newest input file time folded into that snapshot
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None
    # Headlines first seen before this instant are not kept (store retention `headline_store.KEEP_DAYS` before the
    # request, frozen Q8): L2 and L3 draw the `headlines_not_retained` band from the range start to here (D-B-4, TT-72).
    headlines_retained_from: str
    emission_segments: list[EmissionSegment]   # coins in scope; only when `unlock` is asked for (TT-43)
    planned: list[PlannedLine]                 # the pinned legs' future scheduled items, date order (TT-45)
    spans: list[TimelineSpan] = []             # Slice 6: multi-family spans (frozen 5.5)
    span_h: int = 48
    span_market: bool = False


class EventRevision(BaseModel):
    """One archived version of an event (frozen 7.2): the archive day it was first seen and its instants."""
    rev_seq: int
    change: RevisionChange | None      # the record's `revision` at this version (Phase 06 wording)
    removed: bool                      # the event left the schedule on this archive day
    effective_at: str
    end_at: str | None
    known_at: str
    announced_at: str | None
    publish_lag_s: int | None          # known_at - announced_at
    publish_lag_reason: Literal["instant_not_stated"] | None = None
    notice_s: int                      # effective_at - known_at (CR-1a-6)


class MeasureWindow(BaseModel):
    start: str
    end: str


class FootprintMeasured(BaseModel):
    """One measured footprint number (frozen 5.3): `value` None with one closed `reason` code when missing, never
    0; the window it covers and its bar counts."""
    value: float | None
    unit: Literal["log_return", "ratio", "correlation_diff", "days"]
    state: Literal["ok", "missing"]
    reason: str | None = None
    window: MeasureWindow | None
    bars_used: int
    bars_expected: int
    price_date: str | None = None      # unlock_days_of_adv: the daily close it used (5.3.1)


class PairFootprint(BaseModel):
    change_pre_7d: FootprintMeasured
    change_pre_24h: FootprintMeasured
    change_post_24h: FootprintMeasured
    change_post_72h: FootprintMeasured
    change_post_7d: FootprintMeasured
    change_post_14d: FootprintMeasured
    vol_ratio_24h_vs_20d: FootprintMeasured
    corr_change_7d_vs_30d: FootprintMeasured
    volume_relative_24h_long: FootprintMeasured
    volume_relative_24h_short: FootprintMeasured


class CoinFootprint(BaseModel):
    change_pre_7d: FootprintMeasured
    change_pre_24h: FootprintMeasured
    change_post_24h: FootprintMeasured
    change_post_72h: FootprintMeasured
    change_post_7d: FootprintMeasured
    change_post_14d: FootprintMeasured
    vol_ratio_24h_vs_20d: FootprintMeasured
    volume_relative_24h: FootprintMeasured
    unlock_days_of_adv: FootprintMeasured | None = None


class EventFootprint(BaseModel):
    """Per-event footprint (frozen 5.3, 4.4): the alignment it used and the two subjects."""
    event_id: str
    align_by: AlignBy
    orient: Orient
    alignment: Literal["hour", "day-open", "day-end"] | None
    t0: str | None
    reason: str | None                 # date_not_precise_enough | instant_not_stated when there is no t0
    known_after_event: bool
    known_after_alignment: bool
    inside_bar: bool
    pair: PairFootprint
    coin: CoinFootprint | None


class TimelineEventV2(TimelineEvent):
    """The v1 `TimelineEvent` content plus the event's instants and its versions known at the request's `asof`;
    `footprint` when the request names both legs (Slice 6)."""
    effective_at: str
    known_at: str
    announced_at: str | None
    publish_lag_s: int | None
    publish_lag_reason: Literal["instant_not_stated"] | None = None
    notice_s: int
    known_after_event: bool
    revisions: list[EventRevision]
    footprint: EventFootprint | None = None


class TimelineEventsResponse(BaseModel):
    """`GET /timeline/events?ids=&asof=` (frozen 7.2, CR-1a-5, CR-1a-10): an unknown id never fails the batch."""
    snapshot_gen: int
    index_as_of: str
    asof: str | None
    items: list[TimelineEventV2]
    missing_ids: list[str]
    generated_at: str
    sources: list[SourceStatus]


StudyPreset = Literal["24h_72h", "7d_14d", "14d_30d"]
StudySubject = Literal["pair", "coin"]


class StudyCohort(BaseModel):
    """The header's counts (frozen 5.4, Q11): exact n, exclusions by code, overlapping windows, and the echo."""
    n: int
    excluded: dict[str, int]
    excluded_total: int
    overlapping_windows: int
    # Events in the ledger's selection; above 1,000 the study takes the newest 1,000 of them (n counts the studied).
    selected: int | None = None
    align_by: AlignBy
    orient: Orient
    preset: StudyPreset
    step_h: int
    subject: StudySubject
    include_day: bool
    known_after: bool


class StudyPaths(BaseModel):
    event_ids: list[str]
    values: list[list[float | None]]


class StudyStats(BaseModel):
    """Per offset: paths with a value, missing by code, and quartiles (numpy `linear`), null below `min_n`."""
    n: list[int]
    missing: dict[str, list[int]]
    median: list[float | None]
    q25: list[float | None]
    q75: list[float | None]
    quantile_method: Literal["linear"]
    min_n: int
    below_min_reason: Literal["fewer_than_min_paths"]


class EventStudyResponse(BaseModel):
    """`GET /timeline/study` (frozen 5.4, 7.2): measured past paths around each cohort event's t0, rebased to 0."""
    range: TimelineRange
    asof: str | None
    offsets_h: list[int]
    cohort: StudyCohort
    paths: StudyPaths | None
    paths_omitted: bool
    paths_step_h: int | None
    paths_offsets_h: list[int] | None
    stats: StudyStats
    headlines_stored_from: str | None   # the headline retention cutoff when the range reaches before it
    generated_at: str
    sources: list[SourceStatus]


class LedgerSortValue(BaseModel):
    value: float | None
    reason: str | None


class LedgerPage(BaseModel):
    """`GET /timeline/ledger` (frozen 7.2, 7.3): one page of ids in server order from the same selection as
    `/timeline`. `in_window` counts the window's events, `total` those left after the facet filters; facet counts
    are over the window's events, before paging."""
    snapshot_gen: int
    index_as_of: str
    range: TimelineRange
    kinds: list[EventKind]
    scope: TimelineScope
    asof: str | None
    sort: LedgerSort
    dir: LedgerDir
    align_by: AlignBy = "effective_at"
    orient: Orient = "long_minus_short"
    sort_values: list[LedgerSortValue] | None = None   # footprint sorts: the page's values, nulls last with a code
    page: int                          # 1-based
    page_size: int
    pages: int
    total: int
    in_window: int
    ids: list[str]
    facet_counts: dict[str, dict[str, int]]
    generated_at: str
    sources: list[SourceStatus]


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
    unavailable_since: str | None = None   # R-7: set when the narratives row reads `unavailable` (REF 4); optional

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
    coin_id: str | None          # None only while the coin list itself is missing (R-6)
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


# --- Timetable v2 Slice 2: context tiles (frozen 3.3, 3.4, 5.1, 5.2, 7.2, 7.4; PLAN D2-1 to D2-15) ---------------

ContextKey = Literal["pair-ratio", "leg-changes", "spread-standardized", "btc-vs-average", "share-above-average",
                     "corr", "vol-ratio", "volume-relative", "hedge-ratio"]
CONTEXT_KEYS: tuple[str, ...] = get_args(ContextKey)
L1_KEYS: tuple[str, ...] = ("pair-ratio", "leg-changes", "spread-standardized", "btc-vs-average",
                            "share-above-average")
L1B_KEYS: tuple[str, ...] = ("corr", "vol-ratio", "volume-relative", "hedge-ratio")
RESERVED_CONTEXT_KEYS: tuple[str, ...] = ("perp-funding", "perp-open-interest")   # listed, refused: "not built"
ContextCode = Literal["context_short_history", "context_leg_unpriced", "context_conversion_gap",
                      "context_not_collected", "window_coverage_below_80pct", "bars_not_retained",
                      "legs_not_chosen", "zero_variance"]


class ContextGap(BaseModel):
    """A run of bars without a value: from the close of the last bar with a value (or the tile start) to the close
    of the last bar of the run, with its closed code and phrase (frozen 7.4)."""
    start: str
    end: str
    reason_code: ContextCode
    phrase: str


class ContextLine(BaseModel):
    key: str                           # `ratio`, `long`, `short`, `z`, `beta`, `distance`, `share`, ...
    label: str
    times: list[str]                   # bar closes, ISO-8601 Z (frozen 4.1); the anchor point is the anchor instant
    values: list[float | None]         # None inside a gap, never 0, NaN or infinity
    gaps: list[ContextGap]
    state: ValueState                  # the series' source state (ok, stale, source-unavailable, ...)
    reason: str | None = None          # Phase 08 reason text where a strict-family value is missing, or the state's
    prov: str | None = None            # "<source label> <market>" of each series read, ", " joined
    label_note: str | None = None      # stated with the legend and the readout in every mode (D2-7)
    sources: list[str] = Field(default_factory=list)    # source ids of every series read (market and conversion)


class ZHist(BaseModel):
    """The pair's daily z over the trailing 365 days in 18 fixed bins (UI spec 7.7, UI-32, D-C-6): `edges` −4 to +4 by
    0.5; `counts[0]` below −4, `counts[17]` at 4 and above. `today_bin` None when today's z is missing. Counts as
    computed; the web draws them as served."""
    edges: list[float]
    counts: list[int]
    today_bin: int | None
    n: int
    missing: int
    window_days: int


ContextExtra = dict[str, list[float | int | None] | list[str | None] | int | float | str | ZHist | None]


class ContextChannel(BaseModel):
    key: ContextKey
    family: Literal["context", "co-movement"]   # L1 or L1b
    unit: str
    axis: Literal["primary", "strip"]
    scale: Literal["linear", "log"]
    reference: float | None            # the reference line (100, 0 or 1); None: none
    window: str | None = None          # "60 d · 1h bars · ols hedge · same fit", "20 d · 1h bars · simple returns"
    lines: list[ContextLine]
    extra: ContextExtra = Field(default_factory=dict)   # β and bar counts (spread), coin counts (share)


class ContextAnchor(BaseModel):
    instant: str                       # resolved once on the 1h grid (D2-1); every tier divides by this point
    kind: Literal["day", "week", "month", "bars", "custom"]
    requested: str
    rounded: bool
    tf: Literal["1h"]
    retained: bool                     # False: older than the 1h retention, anchored series read bars_not_retained


class ContextSeriesResponse(BaseModel):
    """`GET /timeline/context` (frozen 7.2): one calendar tile of context channels at one tier."""
    tf: TimelineTier
    tile: str                          # ISO week `2026-W50` (1h), month `2026-12` (4h), quarter `2026-Q4` (1d)
    tile_start: str
    tile_end: str                      # exclusive
    asof: str | None                   # "as known on" instant; None: live
    newest_close: str | None           # the last bar close any series of the tile could hold (now or asof)
    anchor_resolved: ContextAnchor
    channels: list[ContextChannel]
    generated_at: str
    sources: list[SourceStatus]
    chart_health: ChartHealth | None = None
