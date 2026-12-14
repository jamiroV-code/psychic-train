"""Headline and announcement models (Phase 05a; contracts REF 11.1, 11.4; CR-P05-4, CR-P05-5).

`title`, `summary`, `matched_text`, `source_state` and `url` are the source's own words (`source_text`, REF 13;
`url` by CR-P05-9); every other
string is computed and checked by the no-verdict gate. No sentiment, importance or score field exists.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from api.models.pair_trading.common import SourceStatus
from api.models.screener import ChartHealth

Lane = Literal["publisher", "exchange-announcement", "service-status", "official", "protocol"]   # 05b CR-P05-10
TagRule = Literal["source-tag", "bracketed-ticker", "cashtag", "full-name", "case-sensitive-ticker"]
EventType = Literal["listing", "delisting", "caution-notice", "deposit-withdrawal-suspension", "token-migration",
                    "other"]
PairScope = Literal["long-leg", "short-leg", "both-legs", "market-wide", "unrelated"]
CoinStateCode = Literal["no-headlines-in-period", "cannot-be-collected", "source-unavailable"]
SourceStateCode = Literal["ok", "stale", "unavailable", "not-approved", "not-collected-yet"]
MARKET_WIDE_LANES = ("exchange-announcement", "service-status", "official")


class HeadlineTag(BaseModel):
    coin_id: str
    symbol: str
    rule: TagRule
    matched_text: str = Field(json_schema_extra={"source_text": True})

    @model_validator(mode="after")
    def _matched(self):
        if not self.matched_text.strip():
            raise ValueError("matched_text must be non-empty")
        return self


class HeadlineItem(BaseModel):
    id: str                                   # hash of the canonical link (diff items: link + event key)
    lane: Lane
    publisher_id: str
    publisher_label: str
    title: str = Field(json_schema_extra={"source_text": True})
    summary: str | None = Field(default=None, json_schema_extra={"source_text": True})   # None for every 05a source
    source_state: str | None = Field(default=None, json_schema_extra={"source_text": True})  # status page words
    url: str = Field(json_schema_extra={"source_text": True})   # the venue's own link and slug (CR-P05-9)
    published_at: str
    first_seen_at: str
    coins: list[HeadlineTag]
    story_id: str
    other_source_count: int
    is_roundup: bool
    event_type: EventType | None = None       # exchange lane only, from the venue's own category
    scope: Literal["coin", "market-wide"]
    scheduled_for: str | None = None          # only from a structured venue date field
    starts_at: str | None = None
    ends_at: str | None = None
    pair_scope: PairScope | None = None       # set in a response only when long and short are given

    @model_validator(mode="after")
    def _lane_rules(self):
        if self.event_type is not None and self.lane != "exchange-announcement":
            raise ValueError("event_type is set only on the exchange-announcement lane")
        if self.scope == "market-wide" and self.lane not in MARKET_WIDE_LANES:
            raise ValueError("market-wide scope only on the announcement, status and official lanes")
        return self


class HeadlineCoinState(BaseModel):
    state: CoinStateCode
    reason: str                               # a closed code or ""
    period_start: str
    period_end: str
    healthy_sources: list[str]
    unavailable_sources: list[str]


class CoverageGap(BaseModel):
    start: str
    end: str


class LaneCoverage(BaseModel):
    source_id: str
    state: SourceStateCode
    first_collected_at: str | None
    last_collected_at: str | None
    gaps: list[CoverageGap]
    baseline_at: str | None = None            # instruments diff: first snapshot, no events before it
    span: Literal["covered", "baseline-only", "not-covered"] = "covered"


class HeadlinesResponse(BaseModel):
    generated_at: str
    sources: list[SourceStatus]
    items: list[HeadlineItem]
    coin: str | None
    coin_state: HeadlineCoinState | None
    last_collected_at: str | None
    refresh_default_seconds: int = 300
    hidden_roundups: int
    chart_health: ChartHealth | None = None

    @model_validator(mode="after")
    def _empty_needs_state(self):
        if self.coin is not None and not self.items and self.coin_state is None:
            raise ValueError("a coin request with no items must carry coin_state")
        return self
