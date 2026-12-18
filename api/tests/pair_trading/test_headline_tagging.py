"""Disambiguator (Phase 05a Step B; REF 11.1 rule ladder, design decisions 3-4): fail closed per coin."""
from __future__ import annotations

import json

import pytest

from api.analytics.pair_trading import headline_tagging as ht


def _row(cid, sym, names, ow_t, ow_n, phrases=(), source_tags=None):
    return {"coin_id": cid, "symbol": sym, "names": list(names), "ordinary_word_ticker": ow_t,
            "ordinary_word_name": ow_n, "supporting_phrases": list(phrases), "source_tags": source_tags or {}}


RULES_DOC = {"as_of": "2026-12-09", "status": "reviewed", "roundup_categories": ["weekly-recap"],
             "roundup_min_coins": 4, "coins": [
                 _row("chainlink", "LINK", ["Chainlink"], True, False),
                 _row("near", "NEAR", ["Near"], True, True, ["NEAR Protocol"]),
                 _row("neo-gas", "GAS", ["Gas"], True, True),
                 _row("harmony", "ONE", ["Harmony"], True, True),
                 _row("optimism", "OP", ["Optimism"], True, True, ["OP Mainnet"]),
                 _row("arbitrum", "ARB", ["Arbitrum"], True, False),
                 _row("sui", "SUI", ["Sui"], True, True, ["Sui Network"]),
                 _row("pepe", "PEPE", ["Pepe"], False, False, source_tags={"bybit-announcements": ["PEPE"]}),
                 _row("solana", "SOL", ["Solana"], False, False),
                 _row("sky", "SKY", ["Sky"], True, True)]}


@pytest.fixture
def rules():
    return ht.parse_rules(RULES_DOC)


def _tags(title, rules, source_tags=(), source_id="bybit-announcements"):
    return {(t.coin_id, t.rule, t.matched_text) for t in ht.tag(title, list(source_tags), rules, source_id=source_id)}


@pytest.mark.parametrize("title", ["Click the LINK below to read more", "Exchange is NEAR the end of maintenance",
                                   "GAS fee adjustment for ERC-20 withdrawals", "ONE more step for KYC",
                                   "OP: system notice", "ARB window update", "SUI GENERIS event rules",
                                   "Sky is the limit campaign", "Gas station network upgrade"])
def test_ordinary_word_sentences_stay_untagged(rules, title):
    assert _tags(title, rules) == set()


@pytest.mark.parametrize("title,want", [
    ("Chainlink staking update", ("chainlink", "full-name", "Chainlink")),
    ("Promo for $LINK holders", ("chainlink", "cashtag", "$LINK")),
    ("New perpetual: LINKUSDT", ("chainlink", "bracketed-ticker", "LINKUSDT")),
    ("Bybit will list PEPE/USDT", ("pepe", "bracketed-ticker", "PEPE/USDT")),
    ("New listing: PEPEUSDT perpetual", ("pepe", "bracketed-ticker", "PEPEUSDT")),
    ("Arbitrum (ARB) deposit notice", ("arbitrum", "bracketed-ticker", "(ARB)")),
    ("Arbitrum network upgrade", ("arbitrum", "full-name", "Arbitrum")),
    ("Network upgrade [SOL]", ("solana", "bracketed-ticker", "[SOL]")),
    ("SOL deposits reopened", ("solana", "case-sensitive-ticker", "SOL")),
    ("NEAR Protocol network upgrade", ("near", "full-name", "NEAR Protocol")),
])
def test_each_rule_fires_with_its_matched_text(rules, title, want):
    assert want in _tags(title, rules)


def test_source_tag_fires_only_for_that_source(rules):
    assert ("pepe", "source-tag", "PEPE") in _tags("Campaign notice", rules, ["PEPE"])
    assert _tags("Campaign notice", rules, ["PEPE"], source_id="other-source") == set()


def test_first_match_per_coin_wins_and_two_coins_in_one_title(rules):
    got = ht.tag("Solana (SOL) and $PEPE trading pairs", [], rules, source_id="x")
    assert {(t.coin_id, t.rule) for t in got} == {("solana", "bracketed-ticker"), ("pepe", "cashtag")}


def test_lower_case_ticker_inside_a_word_does_not_tag(rules):
    assert _tags("consolidation of solvency reports", rules) == set()
    assert _tags("PEPEX token launch", rules) == set()


def test_ordinary_name_with_a_supporting_phrase_tags_by_full_name(rules):
    assert _tags("Sui Network maintenance", rules) == {("sui", "full-name", "Sui Network")}
    assert _tags("Sui maintenance", rules) == set()


def test_coin_without_a_rules_row_is_never_tagged_and_not_collectable(rules):
    assert _tags("Dogecoin (DOGE) listing", rules) == set()
    col = ht.collectable(rules, ["pepe", "dogecoin"])
    assert col == {"pepe": True, "dogecoin": False}


def test_missing_ordinary_word_value_fails_loudly_naming_the_coin():
    doc = json.loads(json.dumps(RULES_DOC))
    del doc["coins"][1]["ordinary_word_name"]
    with pytest.raises(ht.TagRulesError, match="near"):
        ht.parse_rules(doc)


def test_committed_rules_file_loads_with_one_explicit_row_per_coin():
    rules = ht.load_rules()
    assert rules.coins and len({r.coin_id for r in rules.coins}) == len(rules.coins)
    by = {r.symbol: r for r in rules.coins}
    for sym in ("LINK", "NEAR", "ARB", "SUI", "SKY"):
        assert by[sym].ordinary_word_ticker is True
    assert len(ht.rules_hash(rules)) == 64


# Phase 05b step 7 (Q-B3, Q-B4 final lists): repo and space source tags name their coin in the committed rules.
REPO_COINS = {"bitcoin/bitcoin": "bitcoin", "ethereum/go-ethereum": "ethereum", "anza-xyz/agave": "solana",
              "OffchainLabs/nitro": "arbitrum", "MystenLabs/sui": "sui", "near/nearcore": "near",
              "ava-labs/avalanchego": "avalanche-2", "IntersectMBO/cardano-node": "cardano",
              "paritytech/polkadot-sdk": "polkadot", "smartcontractkit/chainlink": "chainlink"}
SPACE_COINS = {"aave.eth": "aave", "uniswapgovernance.eth": "uniswap", "arbitrumfoundation.eth": "arbitrum",
               "ethenagovernance.eth": "ethena", "etherfi-dao.eth": "ether-fi", "morpho.eth": "morpho",
               "bitdao.eth": "mantle"}


def test_every_05b_repo_and_space_tags_its_coin_by_source_tag():
    from api.data.pair_trading import headlines_feeds, headlines_json
    rules = ht.load_rules()
    assert set(REPO_COINS) == set(headlines_feeds.REPOS) and set(SPACE_COINS) == set(headlines_json.SPACES)
    for sid, table in (("github-releases", REPO_COINS), ("snapshot-governance", SPACE_COINS)):
        for tag, coin in table.items():
            got = ht.tag("v1.2.3", [tag], rules, source_id=sid)
            assert [(t.coin_id, t.rule, t.matched_text) for t in got] == [(coin, "source-tag", tag)]
    assert ht.tag("v1.2.3", ["bitcoin/bitcoin"], rules, source_id="rekt-news") == []   # only that source
