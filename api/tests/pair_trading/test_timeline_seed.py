"""Timeline seed (Phase 07 step 10; G1, G5): `check()` names every designed state that did not come out."""
from __future__ import annotations

import json
from datetime import date

import pytest

from api.analytics.pair_trading import governance
from api.data.pair_trading import headline_store
from api.models.pair_trading.timeline import EVENT_KINDS
from api.scripts.pair_trading_seed import timeline as seed_timeline

TODAY = date(2026, 12, 9)
FULL = {
    "kinds": ["delisting", "governance-vote", "listing", "market-wide", "unlock"],
    "served_kinds": sorted(EVENT_KINDS), "emission_segments": ["filecoin:step"], "planned": ["filecoin:team-cliff"],
    "month_events": ["filecoin:relock"], "vote_periods": ["v1"], "market_wide_rows": 1,
    "revised_unlocks": ["filecoin:moves"], "bases": ["announced", "observed", "scheduled"],
    "empty_leg": {"unlock": "no-unlock-schedule-in-source"},
    "counts": {"coins_shown": 3, "coins_with_schedule_nothing_in_range": 2, "coins_without_schedule_source": 9,
               "coins_schedule_source_unavailable": 0, "hidden_by_filter": 0, "total": 14},
    "no_governance_source": ["polygon-ecosystem-token"], "outside_covered_span": ["listing"],
    "evidence_covered_leg": ["unlocks", "headlines", "supply", "narrative", "dated_events"],
    "evidence_uncovered_reasons": {"unlocks": "no-unlock-schedule-in-source", "headlines": "no-headlines-in-period"},
    "cluster": ["a", "b", "c"], "overlapping_votes": ["v1", "v2"], "governance_gap": True,
    "agenda": ["x"], "agenda_holds_the_composed_events": True,
    "study": {"long": "LINK", "short": "SUI", "events": [f"study-{k}" for k in range(8)]},     # Slice 6
}


def test_a_complete_fixture_passes():
    assert seed_timeline.check(FULL) == []


@pytest.mark.parametrize("key", [k for k in FULL if k not in ("agenda",)])
def test_check_fails_when_a_designed_state_is_removed(key):
    v = FULL[key]
    broken = {**FULL, key: [] if isinstance(v, list) else {} if isinstance(v, dict) else 0 if isinstance(v, int)
              else False}
    assert seed_timeline.check(broken) != []


@pytest.mark.parametrize("kind", ["unlock", "listing", "delisting", "governance-vote", "market-wide"])
def test_check_names_a_missing_kind(kind):
    broken = {**FULL, "kinds": [k for k in FULL["kinds"] if k != kind]}
    assert f"an event of kind {kind}" in seed_timeline.check(broken)


@pytest.mark.parametrize("kind", ["official-notice", "news", "protocol-release", "security-advisory",
                                  "service-incident"])
def test_check_names_a_missing_served_headline_kind(kind):
    broken = {**FULL, "served_kinds": [k for k in FULL["served_kinds"] if k != kind]}
    assert seed_timeline.check(broken) == [f"a served event of kind {kind}"]


def test_counts_need_both_schedule_conditions():
    for key in ("coins_with_schedule_nothing_in_range", "coins_without_schedule_source"):
        broken = {**FULL, "counts": {**FULL["counts"], key: 0}}
        assert seed_timeline.check(broken) != []


def test_seed_without_a_map_path_writes_the_map_under_the_cache_root(isolated_cache, monkeypatch):
    monkeypatch.delenv(governance.ENV, raising=False)
    seed_timeline.seed(TODAY, {})
    p = isolated_cache / "pair_trading_governance_spaces.json"
    assert governance.path() == p and governance.space_for("filecoin", governance.load_spaces(p))


def test_seed_refuses_the_committed_map(isolated_cache, monkeypatch):
    monkeypatch.setenv(governance.ENV, str(governance.DEFAULT_PATH))
    with pytest.raises(SystemExit, match="REFUSING"):
        seed_timeline.seed(TODAY, {})


def test_seed_writes_the_fixture_map_and_05b_shaped_items_through_the_real_store(isolated_cache, tmp_path,
                                                                                    monkeypatch):
    p = tmp_path / "spaces.json"
    monkeypatch.setenv(governance.ENV, str(p))
    facts = seed_timeline.seed(TODAY, {})
    m = governance.load_spaces(p)
    assert [s.space_id for s in governance.space_for("filecoin", m)] == ["filecoin-fixture.eth"]
    assert governance.space_for("mantle", m) == [] and governance.governance_state("mantle", m) == "identity-unverified"
    votes = [i for i in headline_store.read(lane="protocol") if i["publisher_id"] == "snapshot-governance"]
    assert len(votes) >= 3 and all(i["starts_at"] and i["ends_at"] for i in votes)
    assert json.loads(p.read_text())["status"] == "reviewed"
    assert seed_timeline.check(facts) != []          # no universe in this cache: the designed states are named
