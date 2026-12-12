"""Deterministic validation V1-V15 (AC-3, AC-5, AC-6, AC-4 validation half, AC-21/23 checks)."""
from __future__ import annotations

import copy

import pytest

from api.data.attention import llm_onboarding_evidence as ev
from api.data.attention import llm_onboarding_validate as va
from api.data.attention import trends_keywords as tk
from api.tests.network_guard import deny_network

DESC = "Sui is a Layer 1 blockchain designed for fast and scalable decentralized applications."
EXTRACT = "Sui is a blockchain network and cryptocurrency launched in 2023."


@pytest.fixture(autouse=True)
def _net(monkeypatch):
    deny_network(monkeypatch)


def pack():
    return ev.build_coin_pack("SUI", "sui", name="Sui", detail={"description": DESC, "categories": ["Layer 1 (L1)"]},
                              wiki={"canonical": "Sui (blockchain)", "extract": EXTRACT},
                              narratives=[{"id": i, "name": i, "definition": "d"} for i in ("layer-1", "defi")],
                              hint=[{"narrative": "layer-1", "category": "layer-1"}], site_class="normal",
                              trends_candidates=["sui crypto"])


def page(title):
    return {"canonical": title, "type": "standard", "description": "cryptocurrency",
            "extract": EXTRACT} if title == "Sui (blockchain)" else None


def ctx(**kw):
    km = tk.KeywordMap({"BTC": {"topic": "/m/05p0rrx", "label": "Bitcoin"},
                        "OTHER": {"term": "taken crypto", "label": "Other"}}, {"term": "bitcoin"},
                       ambiguous=frozenset({"SUI"}))
    base = dict(symbol="SUI", coingecko_id="sui", name="Sui", allowed_ids=["layer-1", "defi"], placed={"BTC"},
                site_class="normal", hint_ids={"layer-1"}, keywords=km, owner_trends={"BTC", "OTHER"},
                wiki_titles={"BTC": "Bitcoin"}, owner_wiki={"BTC"}, wiki_page=page,
                trends_verdict=lambda s, k, v: "use-term")
    base.update(kw)
    return va.CoinContext(**base)


Q1 = "Sui is a Layer 1 blockchain designed for fast"
Q2 = "a blockchain network and cryptocurrency"


def answer(**kw):
    a = {"schema": "llm-narrative-proposal-v1", "symbol": "SUI", "coingecko_id": "sui",
         "primary_narrative": {"id": "layer-1", "evidence": [{"source": "coingecko", "quote": Q1}]},
         "secondary_narratives": [{"id": "defi", "evidence": [{"source": "wikipedia", "quote": Q2}]}],
         "coin_class": {"value": "normal", "evidence": [{"source": "coingecko", "quote": Q1}]},
         "google_trends": {"kind": "term", "value": "sui crypto", "ambiguous_name": True, "qualifier_reason": "word"},
         "wikipedia_title": "Sui (blockchain)", "subreddit": "sui", "confidence": "high",
         "new_narrative_suggestion": None}
    a.update(kw)
    return a


def test_good_answer_passes_with_flags():
    v = va.validate_coin(answer(), pack(), ctx())
    assert v.ok and v.trends_state == "confirmed" and v.proposal["wikipedia_title"] == "Sui (blockchain)"
    assert {"class-agrees", "hint-agrees", "wikipedia-ok"} <= set(v.flags)


BAD = [
    ("invalid json shape", "not a dict"),
    ("unknown id", lambda a: a["primary_narrative"].update(id="privacy")),
    ("no approved definition", lambda a: a["secondary_narratives"][0].update(id="memecoins")),
    ("invented quote", lambda a: a["primary_narrative"]["evidence"][0].update(quote="Sui is the best chain on earth ever")),
    ("short quote", lambda a: a["primary_narrative"]["evidence"][0].update(quote="Sui is a")),
    ("oversize quote", lambda a: a["primary_narrative"]["evidence"][0].update(quote="x" * 301)),
    ("bidi", lambda a: a.update(subreddit="sui\u202e")),
    ("wrong identity", lambda a: a.update(symbol="ETH")),
    ("extra field", lambda a: a.update(extra=1)),
    ("too many secondaries", lambda a: a.update(secondary_narratives=[
        {"id": i, "evidence": [{"source": "coingecko", "quote": Q1}]} for i in ("defi", "x1", "x2")])),
]


@pytest.mark.parametrize("name,mutate", BAD, ids=[b[0] for b in BAD])
def test_bad_answers_never_applicable(name, mutate):
    if isinstance(mutate, str):
        v = va.validate_coin(mutate, pack(), ctx())
    else:
        a = answer()
        mutate(a)
        allowed = ["layer-1", "defi", "x1", "x2"] if name == "too many secondaries" else ["layer-1", "defi"]
        v = va.validate_coin(a, pack(), ctx(allowed_ids=allowed))
    assert not v.ok and v.reasons


def test_primary_repeated_in_secondaries_is_normalized_not_rejected():
    a = answer(secondary_narratives=[{"id": "layer-1", "evidence": [{"source": "coingecko", "quote": Q1}]},
                                     {"id": "defi", "evidence": [{"source": "wikipedia", "quote": Q2}]},
                                     {"id": "defi", "evidence": [{"source": "wikipedia", "quote": Q2}]}])
    v = va.validate_coin(a, pack(), ctx())
    assert v.ok and [s["id"] for s in v.proposal["secondary_narratives"]] == ["defi"]
    assert any(f.startswith("normalized: primary layer-1") for f in v.flags)


def test_quote_matching_tolerates_trailing_punctuation_and_case():
    assert va.quote_ok("SUI is a Layer 1 blockchain designed for FAST.", DESC)
    assert va.quote_ok("“Sui is a Layer 1 blockchain designed for fast,”", DESC)
    assert not va.quote_ok("Sui is a Layer 2 blockchain designed for fast", DESC)


def test_bad_secondary_evidence_drops_only_that_secondary():
    a = answer()
    a["secondary_narratives"][0]["evidence"][0]["quote"] = "completely invented wikipedia sentence"
    v = va.validate_coin(a, pack(), ctx())
    assert v.ok and v.proposal["secondary_narratives"] == [] and v.dropped_parts


def test_already_placed_coin_is_void():
    assert not va.validate_coin(answer(), pack(), ctx(placed={"SUI"})).ok


# --- AC-5 Trends gate ---

def test_trends_ambiguous_without_qualifier_is_held():
    a = answer(google_trends={"kind": "term", "value": "sui network x", "ambiguous_name": False,
                              "qualifier_reason": None})
    a["google_trends"]["value"] = "sui"
    v = va.validate_coin(a, pack(), ctx())
    assert v.ok and v.trends_state == "unconfirmed" and any("qualifier" in f for f in v.flags)


def test_trends_duplicate_or_invalid_or_unverified_is_held():
    for value, verdict in (("taken crypto", "use-term"), ("bad|term", "use-term"), ("sui crypto", "untested")):
        a = answer(google_trends={"kind": "term", "value": value, "ambiguous_name": True, "qualifier_reason": None})
        v = va.validate_coin(a, pack(), ctx(trends_verdict=lambda s, k, x, _v=verdict: _v))
        assert v.ok and v.trends_state == "unconfirmed", value


def test_v6_has_no_held_state():
    for value, verdict in (("sui crypto", "untested"), ("sui crypto", "needs-owner"), ("bad|term", "use-term")):
        a = answer(google_trends={"kind": "term", "value": value, "ambiguous_name": True, "qualifier_reason": None})
        v = va.validate_coin(a, pack(), ctx(trends_verdict=lambda s, k, x, _v=verdict: _v))
        assert v.trends_state != "held"
        assert va.recheck_trends("SUI", "Sui", v.proposal["google_trends"],
                                 ctx(trends_verdict=lambda s, k, x, _v=verdict: _v)) != "held"


def test_unconfirmed_name_is_not_applied_on_approval():
    c = ctx(trends_verdict=lambda s, k, x: "untested")
    assert va.recheck_trends("SUI", "Sui", {"kind": "term", "value": "sui crypto"}, c) == "unconfirmed"


def test_d30_static_checks_unchanged():
    c = ctx()
    assert va.trends_static("SUI", "Sui", {"kind": "term", "value": "taken crypto"}, c.keywords)
    assert va.trends_static("SUI", "Sui", {"kind": "term", "value": "bad|term"}, c.keywords)
    assert va.trends_static("SUI", "Sui", {"kind": "term", "value": "sui crypto"}, c.keywords) is None


def test_ambiguous_coin_rule_unchanged():
    c = ctx()
    why = va.trends_static("SUI", "Sui", {"kind": "term", "value": "sui"}, c.keywords)
    assert why and "qualifier" in why


def test_trends_owner_entry_wins_and_part_is_dropped():
    v = va.validate_coin(answer(), pack(), ctx(owner_trends={"SUI"}))
    assert v.ok and v.trends_state == "owner" and v.proposal["google_trends"] is None


# --- AC-6 Wikipedia + class ---

def test_wikipedia_failures_drop_the_part():
    v = va.validate_coin(answer(wikipedia_title="Sui"), pack(), ctx())
    assert v.ok and v.proposal["wikipedia_title"] is None and any("wikipedia" in d for d in v.dropped_parts)
    v = va.validate_coin(answer(), pack(), ctx(wiki_titles={"BTC": "Bitcoin", "ZZZ": "Sui (blockchain)"}))
    assert v.proposal["wikipedia_title"] is None


def test_class_disagreement_flagged():
    a = answer(coin_class={"value": "stablecoin", "evidence": [{"source": "coingecko", "quote": Q1}]})
    v = va.validate_coin(a, pack(), ctx())
    assert v.ok and "class-disagrees" in v.flags


def test_new_narrative_suggestion_kept_separate_never_an_id():
    a = answer(new_narrative_suggestion={"name": "Move chains", "definition": "Chains using Move.",
                                         "evidence": [{"source": "coingecko", "quote": Q1}]})
    v = va.validate_coin(a, pack(), ctx())
    assert v.ok and v.proposal["new_narrative_suggestion"]["name"] == "Move chains"
    assert "Move chains" not in [v.proposal["primary_narrative"]["id"]]


def test_recheck_for_apply_catches_later_changes():
    v = va.validate_coin(answer(), pack(), ctx())
    assert va.recheck_for_apply(v.proposal, ["layer-1", "defi"], ctx()) == []
    assert va.recheck_for_apply(v.proposal, ["layer-1"], ctx(placed={"SUI"}))
    assert va.recheck_for_apply(v.proposal, ["layer-1"], ctx(allowed_ids=["defi"]))
    km = copy.deepcopy(ctx().keywords)
    km.entries["NEW"] = {"term": "sui crypto", "label": "x"}
    # V13 no longer fails on Trends (D8, SG-1): duplicate Trends name is handled at apply without failing apply
    assert va.recheck_for_apply(v.proposal, ["layer-1"], ctx(keywords=km)) == []


# --- V14 / V15 ---

def dpack():
    return ev.build_definition_pack("infrastructure", "Infrastructure",
                                    [{"symbol": "LINK", "description": "Chainlink is a decentralized oracle network.",
                                      "categories": ["Oracle"]}])


def test_definition_rules():
    good = {"schema": "llm-narrative-definition-v1", "narrative_id": "infrastructure",
            "definition": "Networks other chains rely on, such as oracles and storage.",
            "evidence": [{"source": "coingecko", "symbol": "LINK", "quote": "a decentralized oracle network"}]}
    assert va.validate_definition(good, dpack(), all_symbols={"LINK"}).ok
    for mutate in (lambda d: d.update(definition="two\nlines here and there ok"),
                   lambda d: d.update(definition="short"),
                   lambda d: d.update(definition="x" * 201),
                   lambda d: d.update(definition="LINK"),
                   lambda d: d["evidence"][0].update(quote="an invented quote about oracles"),
                   lambda d: d.update(narrative_id="defi")):
        bad = copy.deepcopy(good)
        mutate(bad)
        assert not va.validate_definition(bad, dpack(), all_symbols={"LINK"}).ok


def test_keyword_rules():
    kpack = ev.build_keyword_pack("infrastructure", "Infrastructure", "def", [])
    good = {"schema": "llm-narrative-keyword-v1", "history_narrative_id": "infrastructure",
            "keywords": [{"kind": "term", "value": "crypto infrastructure"}]}
    assert va.validate_keyword(good, kpack, owner_keywords=[], other_keywords={"rwa crypto"}).ok
    assert not va.validate_keyword(good, kpack, owner_keywords=["x"], other_keywords=set()).ok
    assert not va.validate_keyword(good, kpack, owner_keywords=[], other_keywords={"crypto infrastructure"}).ok
    bad = copy.deepcopy(good)
    bad["keywords"][0]["value"] = "bad|term"
    assert not va.validate_keyword(bad, kpack, owner_keywords=[], other_keywords=set()).ok
    bad["keywords"] = []
    assert not va.validate_keyword(bad, kpack, owner_keywords=[], other_keywords=set()).ok


# --- V7 fetch_state (WP4 step 35, AC-A8) --------------------------------------------------------------------------

def test_v7_unavailable_fetch_reads_request_failed_not_no_article():
    c = ctx(wiki_page=lambda t: None, wiki_state=lambda t: "unavailable")
    v = va.validate_coin(answer(), pack(), c)
    assert v.ok and v.proposal["wikipedia_title"] is None
    assert any("request failed" in d for d in v.dropped_parts)
    assert not any("no article" in d for d in v.dropped_parts)


def test_v7_capped_fetch_reads_rate_limited():
    c = ctx(wiki_page=lambda t: None, wiki_state=lambda t: "capped")
    v = va.validate_coin(answer(), pack(), c)
    assert v.ok and v.proposal["wikipedia_title"] is None
    assert any("rate limited" in d for d in v.dropped_parts)

