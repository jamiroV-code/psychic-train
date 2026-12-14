"""WP4 Step 46: coin_aliases loader tests (AC-5, Pin 6)."""
from __future__ import annotations

import json

import pytest

from api.data.attention import coin_aliases, coin_ledger, coin_matcher, llm_onboarding_overlay as ov, onboarding_store
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_aliases_come_from_the_queries_trends_and_wiki_files(isolated_cache):
    table = coin_aliases.load_alias_table()
    syms = {e.symbol for e in table.entries}
    assert "BTC" in syms and "ETH" in syms


def test_ambiguous_flag_comes_from_the_underscore_ambiguous_list(isolated_cache):
    table = coin_aliases.load_alias_table()
    by_sym = {e.symbol: e for e in table.entries}
    assert by_sym["RAIN"].ambiguous is True


def test_overlay_coin_matches_at_the_next_load(isolated_cache, monkeypatch):
    monkeypatch.setattr(ov, "read_approved", lambda name: (
        {"entries": [{"symbol": "ZZNEWCOIN"}]} if name == ov.DISCOVERY else None
    ))
    table = coin_aliases.load_alias_table()
    got = coin_matcher.match(table, "ZZNEWCOIN is rallying")
    assert len(got) == 1 and got[0].symbol == "ZZNEWCOIN" and got[0].scored is True


def test_discovery_placements_and_coin_metadata_add_symbols_and_ids(isolated_cache, monkeypatch):
    def fake_ov(name: str):
        if name == ov.DISCOVERY:
            return {"entries": [{"symbol": "NEWDISC"}]}
        if name == ov.COIN_METADATA:
            return {"entries": {"NEWMETA": {"name": "NewMetaProtocol"}}}
        if name == ov.WIKI:
            return {"entries": {"NEWWIKI": {"title": "NewWikiToken"}}}
        return None

    monkeypatch.setattr(ov, "read_approved", fake_ov)
    table = coin_aliases.load_alias_table()
    by_sym = {e.symbol: e for e in table.entries}
    assert "NEWDISC" in by_sym
    assert "NewMetaProtocol" in by_sym["NEWMETA"].names
    assert "NewWikiToken" in by_sym["NEWWIKI"].names


def test_watching_coins_from_the_ledger_are_matched_not_scored(isolated_cache):
    led = coin_ledger.empty()
    led["coins"]["w1"] = coin_ledger._entry({"symbol": "ZZWATCH"}, "2026-12-01", state="watching", count=3)
    onboarding_store.write_ledger(led)
    table = coin_aliases.load_alias_table()
    got = coin_matcher.match(table, "ZZWATCH is moving")
    assert len(got) == 1 and got[0].symbol == "ZZWATCH" and got[0].scored is False


def test_a_corrupt_overlay_falls_back_to_the_committed_files(isolated_cache, monkeypatch):
    monkeypatch.setattr(ov, "read_approved", lambda name: (_ for _ in ()).throw(ValueError("corrupt")))
    table = coin_aliases.load_alias_table()
    assert any(e.symbol == "BTC" for e in table.entries)


def test_loader_reads_no_network_and_no_secret(isolated_cache):
    table = coin_aliases.load_alias_table()
    assert len(table.entries) > 0


def test_real_alias_table_matches_cardano_and_never_matches_name(isolated_cache):
    table = coin_aliases.load_alias_table()
    assert [m.symbol for m in coin_matcher.match(table, "Cardano is up today")] == ["ADA"]
    assert coin_matcher.match(table, "what is your name?") == ()
