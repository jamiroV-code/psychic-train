"""Pydantic contracts for the narrative history and mindshare endpoints."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from api.models.screener import ChartHealth

# --- Narrative dashboard RFC-3: GET /api/narrative/history (ADR-4) ---------
#
# Separate model set from `NarrativeCategory` above: nothing here is used by
# `GET /api/narrative/categories`, so that endpoint's shape cannot drift.

HistorySource = Literal[
    "pytrends", "reddit", "coingecko", "coingecko-narrative",
    "exchange_volume_share", "exchange_new_listings",
    "pytrends-blended",  # narrative-v2 RFC-3: id-keyed multi-keyword blend
]
SeriesStatus = Literal["ok", "stale", "unavailable", "presumed-dead"]
EntryStatus = Literal["ok", "unavailable"]


class NarrativeHistoryPoint(BaseModel):
    date: str
    raw_value: float | None
    normalized_value: float | None  # null only when raw_value is null
    point_status: str | None  # stored source_status / volume_status / listing_status
    reason: str | None = None
    gap_before: bool
    # Narrative-v2 ADR-1: the owning series' data sufficiency. "insufficient"
    # (< history.MIN_SUFFICIENT_POINTS real points) => normalized_value is null
    # and the series never feeds the composite; "provisional" is thin history
    # (< history.MATURE_POINTS_THRESHOLD); "mature" otherwise.
    sufficiency: Literal["insufficient", "provisional", "mature"]


class NarrativeHistorySeries(BaseModel):
    source: HistorySource
    label: str
    variant: Literal["nightly-7d", "backfill-269d"] | None = None  # pytrends only
    cache_key: str
    redistributable: bool
    status: SeriesStatus
    reason: str | None
    first_date: str | None
    last_date: str | None
    max_gap_days: int
    in_composite: bool
    points: list[NarrativeHistoryPoint]
    chart_health: ChartHealth | None = None


class NarrativeCoin(BaseModel):
    symbol: str
    narrative_only: bool  # mapped only in the curated map, not the frozen legacy map


class NarrativeCompositePoint(BaseModel):
    date: str
    value: float
    coverage: float  # sources present / composite source slots
    sources_present: list[str]
    trust_weight: float
    mixed_scale: bool  # uses backfilled (269-day window) pytrends
    gap_before: bool


class NarrativeComposite(BaseModel):
    status: EntryStatus
    reason: str | None
    sources: list[str]  # composite source slots (coverage denominator)
    min_sources: int
    max_gap_days: int
    points: list[NarrativeCompositePoint]


class NarrativeHistoryCategory(BaseModel):
    category_id: str
    label: str
    keywords: list[str]
    coins: list[NarrativeCoin]
    series: list[NarrativeHistorySeries]
    composite: NarrativeComposite


class NarrativeComparisonEntry(BaseModel):
    category_id: str
    rank: int | None
    value: float | None
    mixed_scale: bool
    status: EntryStatus
    reason: str | None


class NarrativeComparison(BaseModel):
    as_of: str | None
    entries: list[NarrativeComparisonEntry]


class NarrativeChangeEntry(BaseModel):
    category_id: str
    delta: float | None
    rank: int | None
    baseline_date: str | None
    mixed_scale: bool
    status: EntryStatus
    reason: str | None


class NarrativeChange(BaseModel):
    window_days: int
    baseline_tolerance_days: int
    as_of: str | None
    entries: list[NarrativeChangeEntry]


class NarrativeHistoryResponse(BaseModel):
    generated_utc: str
    redistributable_all: bool
    grid_dates: list[str]
    categories: list[NarrativeHistoryCategory]
    comparison: NarrativeComparison
    change_in_attention: NarrativeChange
    chart_health: ChartHealth | None = None


# --- Narrative-v2 RFC-5 (ADR-5): GET /api/narrative/mindshare. Additive only;
# no existing model above is changed.


class NarrativeMindshareSources(BaseModel):
    pytrends: float | None
    coingecko: float | None
    reddit: float | None


class NarrativeMindshareEntry(BaseModel):
    category_id: str
    label: str
    mindshare: float | None  # headline share of the day; None when excluded
    sources: NarrativeMindshareSources  # per-source same-day share, shown alongside
    status: Literal["ok", "excluded"]
    reason: str | None


class NarrativeMindshareResponse(BaseModel):
    generated_utc: str
    date: str | None
    available_dates: list[str]
    sources_present: list[Literal["pytrends", "coingecko", "reddit"]]
    n_sources: int
    only_one_source: bool
    no_sources_available: bool
    entries: list[NarrativeMindshareEntry]
    chart_health: ChartHealth | None = None
