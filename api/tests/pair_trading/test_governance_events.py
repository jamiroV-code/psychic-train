"""`vote_events` and `vote_coverage` from the Phase 05b stored Snapshot items (Phase 07 step 3; REF 11.2, 11.4).

Synthetic 05b-shaped items written through `headline_store.append` under the isolated cache: no DPAPI, no network.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from api.analytics.pair_trading import governance
from api.data.pair_trading import headline_store

FIXTURE = Path(__file__).parent / "fixtures" / "governance" / "spaces.json"
NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
START, END = "2026-12-01", "2026-12-31"


@pytest.fixture(autouse=True)
def _map(isolated_cache, monkeypatch):
    monkeypatch.setenv(governance.ENV, str(FIXTURE))


def _vote(iid, space, *, starts="2026-12-05T00:00:00Z", ends="2026-12-08T00:00:00Z", state="closed",
          created="2026-12-04T10:00:00Z", source="snapshot-governance", coin="aave"):
    return {"id": iid, "lane": "protocol", "publisher_id": source, "publisher_label": "Snapshot",
            "title": f"Proposal {iid}: raise the bearish buffer", "source_state": state,
            "url": f"https://snapshot.box/#/{space}/proposal/{iid}", "published_at": created,
            "first_seen_at": "2026-12-04T11:00:00Z",
            "coins": [{"coin_id": coin, "symbol": coin.upper(), "rule": "source-tag", "matched_text": space}],
            "story_id": iid, "other_source_count": 0, "is_roundup": False, "event_type": None, "scope": "coin",
            "scheduled_for": None, "starts_at": starts, "ends_at": ends}


def test_closed_vote_is_its_open_period_with_creation_announced_and_end_observed():
    headline_store.append([_vote("p1", "aave.eth")])
    [r] = governance.vote_events(["aave"], START, END)
    assert (r.id, r.kind, r.coin_id, r.date_precision) == ("p1", "governance-vote", "aave", "instant")
    assert (r.start, r.end) == ("2026-12-05T00:00:00Z", "2026-12-08T00:00:00Z")
    assert (r.announced_at, r.scheduled_for, r.observed_at) == (
        "2026-12-04T10:00:00Z", "2026-12-05T00:00:00Z", "2026-12-08T00:00:00Z")
    assert r.size is None and r.size_measure is None and r.revision is None
    assert (r.prov.source_id, r.prov.observed_at, r.prov.fetched_at) == (
        "snapshot-governance", "2026-12-04T10:00:00Z", "2026-12-04T11:00:00Z")


def test_period_edges_and_a_vote_straddling_the_range_start_are_in_range():
    headline_store.append([
        _vote("edge-end", "aave.eth", starts="2026-11-25T00:00:00Z", ends="2026-12-01T00:00:00Z"),
        _vote("straddle", "aave.eth", starts="2026-11-20T00:00:00Z", ends="2026-12-03T00:00:00Z"),
        _vote("edge-start", "aave.eth", starts="2026-12-31T00:00:00Z", ends="2027-01-05T00:00:00Z"),
        _vote("before", "aave.eth", starts="2026-11-01T00:00:00Z", ends="2026-11-30T23:59:59Z"),
        _vote("after", "aave.eth", starts="2027-01-01T00:00:00Z", ends="2027-01-05T00:00:00Z")])
    ids = {r.id for r in governance.vote_events(["aave"], START, END)}
    assert ids == {"edge-end", "straddle", "edge-start"}


def test_open_vote_has_no_observed_time():
    headline_store.append([_vote("open", "aave.eth", state="active", ends="2026-12-20T00:00:00Z")])
    [r] = governance.vote_events(["aave"], START, END)
    assert r.observed_at is None and r.end == "2026-12-20T00:00:00Z"


def test_moved_period_across_two_fetches_keeps_one_record_with_the_stored_period():
    headline_store.append([_vote("mv", "aave.eth")])
    headline_store.append([_vote("mv", "aave.eth", starts="2026-12-10T00:00:00Z", ends="2026-12-12T00:00:00Z")])
    recs = governance.vote_events(["aave"], START, END)
    assert [(r.id, r.start, r.end) for r in recs] == [("mv", "2026-12-05T00:00:00Z", "2026-12-08T00:00:00Z")]


def test_two_spaces_of_one_coin_both_count_and_unverified_or_unmapped_coins_give_none():
    headline_store.append([_vote("a1", "arbitrumfoundation.eth", coin="arbitrum"),
                           _vote("a2", "arbitrum-fixture.eth", coin="arbitrum"),
                           _vote("u1", "uniswapgovernance.eth", coin="uniswap"),
                           _vote("s1", "sky.eth", coin="sky")])
    recs = governance.vote_events(["arbitrum", "uniswap", "sky"], START, END)
    assert sorted((r.id, r.coin_id) for r in recs) == [("a1", "arbitrum"), ("a2", "arbitrum")]


def test_non_snapshot_protocol_item_is_ignored():
    headline_store.append([_vote("g1", "aave.eth", source="github-releases")])
    assert governance.vote_events(["aave"], START, END) == []


def test_coverage_span_is_bounded_by_retention_and_the_last_ok_run():
    headline_store.record_run("snapshot-governance", "2026-08-01T00:00:00Z", ok=True)
    headline_store.record_run("snapshot-governance", "2026-12-09T11:55:00Z", ok=True)
    cov = governance.vote_coverage(["aave", "uniswap", "sky"], now=NOW)
    assert set(cov) == {"aave"}                              # unverified and unmapped coins have no coverage
    c = cov["aave"]
    assert (c.source_id, c.state) == ("snapshot-governance", "ok")
    assert c.first_collected_at == "2026-09-10T12:00:00Z"    # now - 90 days, later than the first ok run
    assert c.last_collected_at == "2026-12-09T11:55:00Z"
    assert governance.unavailable_since() is None


def test_first_ok_run_inside_retention_starts_the_span_and_no_run_is_not_collected_yet():
    assert governance.vote_coverage(["aave"], now=NOW)["aave"].state == "not-collected-yet"
    headline_store.record_run("snapshot-governance", "2026-12-01T00:00:00Z", ok=True)
    c = governance.vote_coverage(["aave"], now=NOW)["aave"]
    assert (c.first_collected_at, c.span) == ("2026-12-01T00:00:00Z", "covered")


def test_failed_last_run_keeps_the_last_good_events_and_states_unavailable_with_its_date():
    headline_store.append([_vote("p1", "aave.eth")])
    headline_store.record_run("snapshot-governance", "2026-12-08T00:00:00Z", ok=True)
    headline_store.record_run("snapshot-governance", "2026-12-09T00:00:00Z", ok=False, reason="timeout")
    headline_store.record_run("snapshot-governance", "2026-12-09T06:00:00Z", ok=False, reason="timeout")
    assert [r.id for r in governance.vote_events(["aave"], START, END)] == ["p1"]
    c = governance.vote_coverage(["aave"], now=NOW)["aave"]
    assert (c.state, c.last_collected_at) == ("unavailable", "2026-12-08T00:00:00Z")
    assert governance.unavailable_since() == "2026-12-09T00:00:00Z"


def test_runs_are_read_in_time_order_whatever_order_they_were_recorded_in():
    headline_store.record_run("snapshot-governance", "2026-12-09T06:00:00Z", ok=False, reason="timeout")
    headline_store.record_run("snapshot-governance", "2026-10-01T00:00:00Z", ok=True)
    headline_store.record_run("snapshot-governance", "2026-12-08T00:00:00Z", ok=True)
    c = governance.vote_coverage(["aave"], now=NOW)["aave"]
    assert (c.state, c.first_collected_at, c.last_collected_at) == ("unavailable", "2026-10-01T00:00:00Z",
                                                                    "2026-12-08T00:00:00Z")
    assert governance.unavailable_since() == "2026-12-09T06:00:00Z"
