"""Headline seed (Phase 05a Step H): every designed state comes out, and `check()` names a removed one."""
from __future__ import annotations

from datetime import date

import pytest

from api.data.pair_trading import headline_store
from api.scripts.pair_trading_seed import headlines as seed_headlines

TODAY = date(2026, 12, 9)


@pytest.fixture
def facts(isolated_cache):
    return seed_headlines.seed(TODAY, {})


def test_every_designed_state_comes_out(facts):
    assert seed_headlines.check(facts) == []
    assert set(facts["rules_fired"]) == {"source-tag", "bracketed-ticker", "cashtag", "full-name",
                                         "case-sensitive-ticker"}
    assert set(facts["pair_scopes"]) == {"long-leg", "short-leg", "both-legs", "market-wide", "unrelated"}
    assert set(facts["coin_states"].values()) == {"cannot-be-collected", "source-unavailable",
                                                  "no-headlines-in-period"}
    assert len(facts["status_sources"]) == 6 and facts["clustered_story_count"] == 1


def test_seed_writes_through_the_real_store_metadata_only(facts, isolated_cache):
    assert len(headline_store.read()) == facts["item_count"]
    raw = "".join(p.read_text() for p in (isolated_cache / "pair_trading" / "headlines").rglob("*.json"))
    assert "description" not in raw


@pytest.mark.parametrize("key", ["rules_fired", "pair_scopes", "event_types", "coin_states", "status_sources",
                                 "roundups", "market_wide", "listed_word_title", "clustered_story_count"])
def test_check_fails_when_a_designed_state_is_removed(facts, key):
    broken = {**facts, key: [] if isinstance(facts[key], list) else {} if isinstance(facts[key], dict) else 0}
    assert seed_headlines.check(broken) != []


def test_check_names_a_removed_rule():
    facts = {"rules_fired": ["cashtag"]}
    assert "tag rule source-tag" in seed_headlines.check(facts)


# Phase 05b step 12: each lane, a cross-source publisher story, protocol lane down for one empty state, guarded append.
def test_05b_lanes_and_publisher_story(facts):
    assert set(facts["lanes"]) == {"exchange-announcement", "service-status", "official", "publisher", "protocol"}
    assert facts["publisher_story_count"] == 1 and facts["official_market_wide"]
    assert facts["coin_states"]["mantle"] == "source-unavailable"


@pytest.mark.parametrize("key", ["lanes", "publisher_story_count", "official_market_wide"])
def test_check_names_a_removed_05b_state(facts, key):
    broken = {**facts, key: [] if isinstance(facts[key], list) else 0}
    assert seed_headlines.check(broken) != []


def test_append_new_item_refuses_outside_the_e2e_root(isolated_cache, monkeypatch):
    monkeypatch.delenv("COMPARISON_E2E", raising=False)
    with pytest.raises(SystemExit):
        seed_headlines.append_new_item()
    monkeypatch.setenv("COMPARISON_E2E", "1")
    monkeypatch.setenv("E2E_CACHE_ROOT", str(isolated_cache / "elsewhere"))
    with pytest.raises(SystemExit):
        seed_headlines.append_new_item()
    assert headline_store.read() == []


def test_append_new_item_adds_one_official_item_and_a_run(isolated_cache, monkeypatch):
    monkeypatch.setenv("COMPARISON_E2E", "1")
    monkeypatch.setenv("E2E_CACHE_ROOT", str(isolated_cache))
    title = seed_headlines.append_new_item()
    (item,) = headline_store.read(lane="official")
    assert item["title"] == title and item["scope"] == "market-wide"
    assert headline_store.last_collected_at() == item["first_seen_at"]
    assert seed_headlines.append_new_item() != title and len(headline_store.read(lane="official")) == 2


def test_restore_undoes_every_append_since_the_seed(facts, isolated_cache, monkeypatch):
    monkeypatch.setenv("COMPARISON_E2E", "1")
    monkeypatch.setenv("E2E_CACHE_ROOT", str(isolated_cache))
    seeded = headline_store.read()
    seeded_runs = headline_store.runs("sec-press")
    seed_headlines.append_new_item()
    seed_headlines.append_new_item()
    assert len(headline_store.read()) == len(seeded) + 2
    assert seed_headlines.restore() == 2
    assert headline_store.read() == seeded and headline_store.runs("sec-press") == seeded_runs
    assert seed_headlines.restore() == 0                                   # nothing kept: nothing to undo


def test_restore_removes_files_the_append_created(isolated_cache, monkeypatch):
    monkeypatch.setenv("COMPARISON_E2E", "1")
    monkeypatch.setenv("E2E_CACHE_ROOT", str(isolated_cache))
    seed_headlines.append_new_item()                                       # an empty store: both files are new
    seed_headlines.restore()
    assert headline_store.read() == [] and headline_store.runs("sec-press") == []


def test_restore_refuses_outside_the_e2e_root(isolated_cache, monkeypatch):
    monkeypatch.delenv("COMPARISON_E2E", raising=False)
    with pytest.raises(SystemExit):
        seed_headlines.restore()


def test_runs_and_statuses_are_recorded_at_the_wall_clock(facts):
    from datetime import datetime, timedelta, timezone

    from api.data.pair_trading import sources
    at = datetime.fromisoformat(sources._read_status("gdelt-crypto")["last_success_at"].replace("Z", "+00:00"))
    assert abs(datetime.now(timezone.utc) - at) < timedelta(minutes=5)   # not the seed's 12:00 cap
