"""Headline models (Phase 05a Step A; REF 11.1, CR-P05-4): validators fail closed, no score-like field."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from api.models.pair_trading.headlines import (HeadlineCoinState, HeadlineItem, HeadlinesResponse, HeadlineTag,
                                               LaneCoverage)
from api.tests.pair_trading import no_verdict as nv

T = "2026-12-09T10:00:00Z"


def _item(**kw) -> dict:
    base = {"id": "a1", "lane": "exchange-announcement", "publisher_id": "bybit-announcements",
            "publisher_label": "Bybit announcements", "title": "New listing: PEPEUSDT", "url": "https://x.example/a",
            "published_at": T, "first_seen_at": T,
            "coins": [{"coin_id": "pepe", "symbol": "PEPE", "rule": "bracketed-ticker", "matched_text": "PEPEUSDT"}],
            "story_id": "a1", "other_source_count": 0, "is_roundup": False, "event_type": "listing", "scope": "coin"}
    base.update(kw)
    return base


def _resp(**kw) -> dict:
    base = {"generated_at": T, "sources": [], "items": [], "coin": None, "coin_state": None,
            "last_collected_at": None, "hidden_roundups": 0}
    base.update(kw)
    return base


def test_valid_announcement_and_status_items_build():
    assert HeadlineItem(**_item()).summary is None
    st = HeadlineItem(**_item(lane="service-status", publisher_id="status-kraken", event_type=None,
                              scope="market-wide", coins=[], source_state="investigating, minor"))
    assert st.source_state == "investigating, minor" and st.pair_scope is None


@pytest.mark.parametrize("lane", ["publisher", "service-status"])
def test_event_type_only_on_the_exchange_lane(lane):
    with pytest.raises(ValidationError, match="event_type"):
        HeadlineItem(**_item(lane=lane))


def test_market_wide_only_on_announcement_and_status_lanes():
    HeadlineItem(**_item(scope="market-wide"))
    with pytest.raises(ValidationError, match="market-wide"):
        HeadlineItem(**_item(lane="publisher", event_type=None, scope="market-wide"))


def test_tag_rule_is_closed_and_matched_text_non_empty():
    with pytest.raises(ValidationError):
        HeadlineTag(coin_id="pepe", symbol="PEPE", rule="guess", matched_text="PEPE")
    with pytest.raises(ValidationError, match="matched_text"):
        HeadlineTag(coin_id="pepe", symbol="PEPE", rule="cashtag", matched_text=" ")


def test_pair_scope_is_closed():
    HeadlineItem(**_item(pair_scope="both-legs"))
    with pytest.raises(ValidationError):
        HeadlineItem(**_item(pair_scope="favourable"))


def test_coin_given_and_no_items_needs_a_coin_state():
    with pytest.raises(ValidationError, match="coin_state"):
        HeadlinesResponse(**_resp(coin="SHIB"))
    state = HeadlineCoinState(state="no-headlines-in-period", reason="", period_start=T, period_end=T,
                              healthy_sources=["bybit-announcements"], unavailable_sources=[])
    r = HeadlinesResponse(**_resp(coin="SHIB", coin_state=state))
    assert r.refresh_default_seconds == 300 and r.chart_health is None


def test_coin_state_values_are_the_three_named_states():
    with pytest.raises(ValidationError):
        HeadlineCoinState(state="empty", reason="", period_start=T, period_end=T, healthy_sources=[],
                          unavailable_sources=[])


def test_lane_coverage_span_states():
    c = LaneCoverage(source_id="bybit-instrument-changes", state="ok", first_collected_at=T, last_collected_at=T,
                     gaps=[], baseline_at=T, span="baseline-only")
    assert c.span == "baseline-only"


def test_no_score_like_field_or_verdict_enum_on_any_headline_model():
    schemas = nv.schemas_of([HeadlinesResponse, LaneCoverage])
    assert {"HeadlineItem", "HeadlineTag", "HeadlineCoinState"} <= set(schemas)
    src = frozenset({("HeadlineItem", "title"), ("HeadlineItem", "summary"), ("HeadlineItem", "source_state"),
                     ("HeadlineItem", "url"), ("HeadlineTag", "matched_text")})
    assert nv.schema_problems(schemas, source_text=src) == []


# Phase 05b (CR-P05-10): `official` and `protocol` lanes; `official` may be market-wide, `protocol` may not.
@pytest.mark.parametrize("lane", ["official", "protocol"])
def test_05b_lanes_build_and_refuse_event_type(lane):
    assert HeadlineItem(**_item(lane=lane, event_type=None)).lane == lane
    with pytest.raises(ValidationError, match="event_type"):
        HeadlineItem(**_item(lane=lane))


def test_official_lane_may_be_market_wide_protocol_may_not():
    assert HeadlineItem(**_item(lane="official", event_type=None, scope="market-wide", coins=[])).scope == "market-wide"
    with pytest.raises(ValidationError, match="market-wide"):
        HeadlineItem(**_item(lane="protocol", event_type=None, scope="market-wide"))


def test_05b_lanes_add_no_severity_or_score_field():
    assert not {"severity", "score", "importance", "sentiment"} & set(HeadlineItem.model_fields)
