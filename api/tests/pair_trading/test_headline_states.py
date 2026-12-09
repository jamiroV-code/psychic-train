"""Per-coin states and `pair_scope` (Phase 05a Step F; REF 11.1, CR-P05-4): an empty list always has a named state."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from api.analytics.pair_trading import headlines as hl
from api.data.pair_trading import headline_store, sources
from api.models.pair_trading.headlines import HeadlineItem

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
SINCE = "2026-12-02T12:00:00Z"
AT = "2026-12-09T11:55:00Z"


@pytest.fixture(autouse=True)
def _iso_cache(isolated_cache):
    return isolated_cache


def _ok(*sids):
    for sid in sids:
        sources.record_status(sid, ok=True, at=AT)


def _down(*sids):
    for sid in sids:
        sources.record_status(sid, ok=False, at=AT, reason="timeout")


def _state(coin_id, lane=None):
    return hl.coin_state(coin_id, lane, SINCE, hl.iso(NOW), hl.source_rows(NOW, 10))


def test_coin_not_collectable_reads_cannot_be_collected():
    headline_store.write_tagging_state("h", {"pepe": True, "dogecoin": False})
    _ok(*hl.HEADLINE_SOURCES)
    assert _state("dogecoin").state == "cannot-be-collected"
    assert _state("unknown-coin").state == "cannot-be-collected"


def test_every_source_of_the_lane_down_reads_source_unavailable():
    headline_store.write_tagging_state("h", {"pepe": True})
    _down(*hl.LANE_SOURCES["exchange-announcement"])
    _ok(*hl.LANE_SOURCES["service-status"])
    st = _state("pepe", "exchange-announcement")
    assert (st.state, st.reason, st.healthy_sources) == ("source-unavailable", "source_unavailable", [])
    assert set(st.unavailable_sources) == set(hl.LANE_SOURCES["exchange-announcement"])


def test_never_collected_reads_source_unavailable_not_no_headlines():
    assert _state("pepe").state == "source-unavailable"


def test_partly_failed_lane_limits_the_claim_to_the_healthy_sources():
    headline_store.write_tagging_state("h", {"pepe": True})
    _ok("bybit-announcements")
    _down("bybit-instrument-changes")
    st = _state("pepe", "exchange-announcement")
    assert (st.state, st.healthy_sources, st.unavailable_sources) == (
        "no-headlines-in-period", ["bybit-announcements"], ["bybit-instrument-changes"])
    assert (st.period_start, st.period_end) == (SINCE, "2026-12-09T12:00:00Z")


def _item(scope="coin", coins=("pepe",)):
    return HeadlineItem(id="a", lane="exchange-announcement", publisher_id="bybit-announcements",
                        publisher_label="Bybit", title="t", url="u", published_at=AT, first_seen_at=AT,
                        coins=[{"coin_id": c, "symbol": c.upper(), "rule": "cashtag", "matched_text": "$X"}
                               for c in coins], story_id="a", other_source_count=0, is_roundup=False,
                        event_type="other", scope=scope)


@pytest.mark.parametrize("scope,coins,want", [
    ("coin", ("pepe",), "long-leg"), ("coin", ("shiba-inu",), "short-leg"),
    ("market-wide", ("pepe", "shiba-inu"), "both-legs"), ("market-wide", ("pepe", "sui"), "long-leg"),
    ("market-wide", ("sui", "aave"), "market-wide"), ("coin", ("pepe", "shiba-inu"), "both-legs"),
    ("coin", ("sui",), "unrelated"), ("coin", (), "unrelated"), ("market-wide", (), "market-wide")])
def test_pair_scope_golden_cases(scope, coins, want):
    assert hl.pair_scope(_item(scope, coins), "pepe", "shiba-inu") == want


def test_classify_announcement():
    assert hl.classify_announcement("new_crypto", ["pepe"]) == ("listing", "coin")
    assert hl.classify_announcement("delistings", ["pepe", "sui"]) == ("delisting", "market-wide")
    assert hl.classify_announcement("maintenance_updates", []) == ("other", "market-wide")
    assert hl.classify_announcement("brand_new", []) == ("other", "coin")


# Phase 05b step 10 (CR-P05-10): the official, publisher and protocol lanes have their own sources.
def test_05b_lane_sources():
    assert hl.LANE_SOURCES["official"] == ("sec-press", "sec-filings", "fed-press", "fed-speeches", "cftc-press",
                                           "bls-latest", "ecb-press")
    assert hl.LANE_SOURCES["publisher"] == ("gdelt-crypto", "rekt-news")
    assert hl.LANE_SOURCES["protocol"] == ("github-releases", "github-advisories", "snapshot-governance")
    assert set(hl.HEADLINE_SOURCES) == {s for ids in hl.LANE_SOURCES.values() for s in ids}
    assert "sec-submissions" not in hl.HEADLINE_SOURCES                         # Q-B10: no job


def test_official_lane_down_reads_source_unavailable_naming_only_its_sources():
    headline_store.write_tagging_state("h", {"bitcoin": True})
    _down(*hl.LANE_SOURCES["official"])
    _ok(*hl.LANE_SOURCES["publisher"])
    st = _state("bitcoin", "official")
    assert st.state == "source-unavailable" and set(st.unavailable_sources) == set(hl.LANE_SOURCES["official"])
    assert _state("bitcoin", "publisher").state == "no-headlines-in-period"


def test_source_rows_cover_the_05b_families():
    fams = {r.family for r in hl.source_rows(NOW, 10)}
    assert {"official", "publisher", "protocol", "governance"} <= fams
