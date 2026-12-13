"""Tests for Trends campaign selection and V6 non-holding rules (WP3 step 24, AC-A5, AC-A6, OT-06, OI-1)."""
from __future__ import annotations

from pathlib import Path

import pytest

from api.data.attention import llm_onboarding_bot as bot
from api.data.attention import llm_onboarding_evidence as ev
from api.data.attention import llm_onboarding_validate as va
from api.data.attention import trends_keywords as tk
from api.tests.network_guard import deny_network

FIXTURE = Path(__file__).parent / "fixtures" / "trends_campaign_realistic.json"


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


def _km(entries=None, ambiguous=frozenset()):
    return tk.KeywordMap(entries or {}, {"term": "bitcoin"}, ambiguous=frozenset(ambiguous))


def test_use_term_equal_to_proposal_is_confirmed(monkeypatch):
    monkeypatch.setattr(tk, "safe_load_merged", lambda: (_km(), ""))
    v = bot.campaign_trends_verdict(FIXTURE)
    assert v("QQQX", "term", "qqqx crypto") == "use-term"


def test_use_topic_equal_to_proposal_is_confirmed(monkeypatch):
    monkeypatch.setattr(tk, "safe_load_merged", lambda: (_km(), ""))
    v = bot.campaign_trends_verdict(FIXTURE)
    assert v("TOPX", "topic", "/m/0123456") == "use-topic"


def test_ok_alone_is_not_confirmed(monkeypatch):
    # SPIK has outcome="ok" and metrics.verdict="ok" but spike=True -> trends_select rejects it
    monkeypatch.setattr(tk, "safe_load_merged", lambda: (_km(), ""))
    v = bot.campaign_trends_verdict(FIXTURE)
    assert v("SPIK", "term", "spik crypto") not in va.CONFIRMED


def test_outcomes_with_suffixes_parse(monkeypatch):
    monkeypatch.setattr(tk, "safe_load_merged", lambda: (_km(), ""))
    v = bot.campaign_trends_verdict(FIXTURE)
    assert v("SUFX", "term", "sufx crypto") == "use-term"


def test_stored_vocabulary_ok_too_little_interest_quiet_then_surge(monkeypatch):
    monkeypatch.setattr(tk, "safe_load_merged", lambda: (_km(), ""))
    v = bot.campaign_trends_verdict(FIXTURE)
    assert v("QQQX", "term", "qqqx crypto") == "use-term"
    assert v("LOWX", "term", "lowx crypto") == "needs-owner"
    assert v("WAKX", "term", "wakx crypto") == "waking-up"


def test_selected_term_differs_from_proposal_is_unconfirmed(monkeypatch):
    monkeypatch.setattr(tk, "safe_load_merged", lambda: (_km(), ""))
    v = bot.campaign_trends_verdict(FIXTURE)
    # QQQX selects "qqqx crypto" (lower zero_pct), so proposing "qqqx coin" is not confirmed
    assert v("QQQX", "term", "qqqx coin") not in va.CONFIRMED


def test_overlay_approved_name_counts_as_decided():
    km = _km(entries={"QQQX": {"term": "qqqx crypto", "label": "Qqqx"}})
    pack = ev.build_coin_pack(
        "QQQX", "qqqx", name="Qqqx",
        detail={"description": "Qqqx is a Layer 1 blockchain for decentralized applications.", "categories": []},
        wiki=None, narratives=[{"id": "layer-1", "name": "Layer 1", "definition": "d"}],
        hint=[], site_class="normal", trends_candidates=["qqqx crypto"],
    )
    ans = {
        "schema": "llm-narrative-proposal-v1", "symbol": "QQQX", "coingecko_id": "qqqx",
        "primary_narrative": {"id": "layer-1", "evidence": [{"source": "coingecko", "quote": "Qqqx is a Layer 1 blockchain for decentralized"}]},
        "secondary_narratives": [],
        "coin_class": {"value": "normal", "evidence": [{"source": "coingecko", "quote": "Qqqx is a Layer 1 blockchain for decentralized"}]},
        "google_trends": {"kind": "term", "value": "qqqx crypto", "ambiguous_name": False, "qualifier_reason": None},
        "wikipedia_title": None, "subreddit": None, "confidence": "high", "new_narrative_suggestion": None,
    }
    ctx = va.CoinContext(
        symbol="QQQX", coingecko_id="qqqx", name="Qqqx", allowed_ids=["layer-1"], placed=set(),
        site_class="normal", hint_ids=set(), keywords=km, owner_trends=set(),
        wiki_titles={}, owner_wiki=set(), wiki_page=lambda t: None,
        trends_verdict=lambda s, k, val: "untested",
    )
    res = va.validate_coin(ans, pack, ctx)
    assert res.ok and res.trends_state == "decided"


def test_owner_keyword_file_wins():
    km = _km(entries={"QQQX": {"term": "qqqx crypto", "label": "Qqqx"}})
    pack = ev.build_coin_pack(
        "QQQX", "qqqx", name="Qqqx",
        detail={"description": "Qqqx is a Layer 1 blockchain for decentralized applications.", "categories": []},
        wiki=None, narratives=[{"id": "layer-1", "name": "Layer 1", "definition": "d"}],
        hint=[], site_class="normal", trends_candidates=["qqqx crypto"],
    )
    ans = {
        "schema": "llm-narrative-proposal-v1", "symbol": "QQQX", "coingecko_id": "qqqx",
        "primary_narrative": {"id": "layer-1", "evidence": [{"source": "coingecko", "quote": "Qqqx is a Layer 1 blockchain for decentralized"}]},
        "secondary_narratives": [],
        "coin_class": {"value": "normal", "evidence": [{"source": "coingecko", "quote": "Qqqx is a Layer 1 blockchain for decentralized"}]},
        "google_trends": {"kind": "term", "value": "qqqx crypto", "ambiguous_name": False, "qualifier_reason": None},
        "wikipedia_title": None, "subreddit": None, "confidence": "high", "new_narrative_suggestion": None,
    }
    ctx = va.CoinContext(
        symbol="QQQX", coingecko_id="qqqx", name="Qqqx", allowed_ids=["layer-1"], placed=set(),
        site_class="normal", hint_ids=set(), keywords=km, owner_trends={"QQQX"},
        wiki_titles={}, owner_wiki=set(), wiki_page=lambda t: None,
        trends_verdict=lambda s, k, val: "use-term",
    )
    res = va.validate_coin(ans, pack, ctx)
    assert res.ok and res.trends_state == "owner" and res.proposal["google_trends"] is None


def test_missing_or_unreadable_campaign_file_reads_unconfirmed_nothing_held(tmp_path, monkeypatch):
    monkeypatch.setattr(tk, "safe_load_merged", lambda: (_km(), ""))
    missing = bot.campaign_trends_verdict(tmp_path / "does_not_exist.json")
    assert missing("QQQX", "term", "qqqx crypto") == "untested"
    bad = tmp_path / "corrupt.json"
    bad.write_text("{not json", encoding="utf-8")
    corrupt = bot.campaign_trends_verdict(bad)
    assert corrupt("QQQX", "term", "qqqx crypto") == "untested"


def test_missing_keyword_map_reads_no_entry_and_no_ambiguous_set(monkeypatch):
    from api.data.attention import trends_select

    seen = []
    orig_select = trends_select.select

    def spy_select(symbol, coin, entry, ambiguous):
        seen.append((symbol, entry, ambiguous))
        return orig_select(symbol, coin, entry, ambiguous)

    monkeypatch.setattr(tk, "safe_load_merged", lambda: (None, "corrupt"))
    monkeypatch.setattr(trends_select, "select", spy_select)
    v = bot.campaign_trends_verdict(FIXTURE)
    # With entry=None and empty ambiguous, QQQX still confirms from campaign records, while LOWX is unconfirmed
    assert v("QQQX", "term", "qqqx crypto") == "use-term"
    assert v("LOWX", "term", "lowx crypto") not in va.CONFIRMED
    assert seen[0] == ("QQQX", None, frozenset())


def test_ambiguous_symbol_without_approved_term_needs_approval(monkeypatch):
    km = _km(entries={"AMBX": {"term": "ambx crypto", "label": "Ambx"}}, ambiguous={"AMBX"})
    monkeypatch.setattr(tk, "safe_load_merged", lambda: (km, ""))
    v = bot.campaign_trends_verdict(FIXTURE)
    assert v("AMBX", "term", "ambx crypto") == "needs-approval"
    assert v("AMBX", "term", "ambx crypto") not in va.CONFIRMED
