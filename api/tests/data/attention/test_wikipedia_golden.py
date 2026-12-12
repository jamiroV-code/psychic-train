"""Golden Wikipedia verdict tests W-1..W-7 and bot/resolver agreement (WP4 step 35, AC-A8, OT-08)."""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from api.data.attention import llm_onboarding_evidence as ev
from api.data.attention import llm_onboarding_validate as va
from api.data.attention import onboarding_resolver as res
from api.data.attention import onboarding_sources as osrc
from api.tests.data.attention.conftest import client_for
from api.tests.network_guard import deny_network

WIKI_FIX = Path(__file__).parent / "fixtures" / "wiki"


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


def _load_page(fname: str) -> dict:
    raw = json.loads((WIKI_FIX / fname).read_text(encoding="utf-8"))
    titles = raw.get("titles") or {}
    return {
        "canonical": (titles.get("normalized") or titles.get("canonical") or raw.get("title") or "").replace("_", " "),
        "type": raw.get("type", ""),
        "description": raw.get("description", ""),
        "extract": raw.get("extract", ""),
    }


def test_w1_aptos_blockchain_passes_on_parenthetical_strip():
    page = _load_page("w1_aptos.json")
    v = res.wiki_verdict("APT", "Aptos (blockchain)", page, taken={}, pageview_days=90, min_days=30)
    assert v.action == "applied" and v.value == {"title": "Aptos (blockchain)"}


def test_w2_redirect_to_crypto_article_passes():
    page = _load_page("w2_redirect.json")
    v = res.wiki_verdict("LINK", "Chainlink", page, taken={}, pageview_days=90, min_days=30)
    assert v.action == "applied" and v.value == {"title": "Chainlink (blockchain)"}


def test_w3_title_already_held_is_pending_title_already_assigned():
    page = _load_page("w1_aptos.json")
    v = res.wiki_verdict("APT", "Aptos", page, taken={"aptos (blockchain)": "OTHER"}, pageview_days=90, min_days=30)
    assert v.action == "pending" and v.reason == "title already assigned to OTHER"


def test_w4_disambiguation_is_pending():
    page = _load_page("w4_disambig.json")
    v = res.wiki_verdict("SUI", "Sui", page, taken={}, pageview_days=90, min_days=30)
    assert v.action == "pending" and v.reason == "disambiguation page"


def test_w5_no_crypto_terms_is_pending():
    page = _load_page("w5_no_crypto.json")
    v = res.wiki_verdict("ROSE", "Oasis", page, taken={}, pageview_days=90, min_days=30)
    assert v.action == "pending" and v.reason == "no crypto terms"


def test_w6_404_is_no_article():
    v = res.wiki_verdict("ZZZ", "NoSuchCoin", None, taken={}, pageview_days=0, min_days=30)
    assert v.action == "none" and v.reason == "no article for the name"


def test_w7_200_without_type_or_titles_is_unavailable():
    raw = json.loads((WIKI_FIX / "w7_bad_shape.json").read_text(encoding="utf-8"))
    page, state = osrc.fetch_wiki_page("Broken", client=client_for(lambda r: httpx.Response(200, json=raw)))
    assert (page, state) == (None, "unavailable")

    no_titles = {"type": "standard", "title": "Broken", "extract": "Broken is a cryptocurrency."}
    page2, state2 = osrc.fetch_wiki_page("Broken", client=client_for(lambda r: httpx.Response(200, json=no_titles)))
    assert (page2, state2) == (None, "unavailable")


def test_bot_check_and_resolver_agree_on_every_case():
    cases = [
        ("APT", "Aptos", "Aptos (blockchain)", _load_page("w1_aptos.json"), "ok", True),
        ("LINK", "Chainlink", "Chainlink", _load_page("w2_redirect.json"), "ok", True),
        ("SUI", "Sui", "Sui", _load_page("w4_disambig.json"), "ok", False),
        ("ROSE", "Oasis", "Oasis", _load_page("w5_no_crypto.json"), "ok", False),
        ("ZZZ", "NoSuchCoin", "NoSuchCoin", None, "none", False),
    ]
    for sym, name, title, page, fstate, expect_ok in cases:
        rv = res.wiki_verdict(sym, name, page, taken={}, pageview_days=0, min_days=0, fetch_state=fstate)
        ctx = va.CoinContext(
            symbol=sym, coingecko_id=sym.lower(), name=name, allowed_ids=["layer-1"], placed=set(),
            site_class="normal", hint_ids=set(), keywords=None, owner_trends=set(),
            wiki_titles={}, owner_wiki=set(), wiki_page=lambda t, _p=page: _p,
            wiki_state=lambda t, _s=fstate: _s, trends_verdict=lambda s, k, val: "use-term",
        )
        kept, _, _ = va.recheck_wiki(sym, name, title, ctx)
        assert (rv.action == "applied") == expect_ok
        assert (kept is not None) == expect_ok


def test_check_uses_coin_name_not_proposed_title():
    # Proposed title has parenthetical "(blockchain)" while first sentence starts with "Aptos is..."
    page = _load_page("w1_aptos.json")
    pack = ev.build_coin_pack(
        "APT", "aptos", name="Aptos",
        detail={"description": "Aptos is a Layer 1 proof-of-stake blockchain for apps.", "categories": []},
        wiki=page, narratives=[{"id": "layer-1", "name": "Layer 1", "definition": "d"}],
        hint=[], site_class="normal", trends_candidates=["aptos crypto"],
    )
    ans = {
        "schema": "llm-narrative-proposal-v1", "symbol": "APT", "coingecko_id": "aptos",
        "primary_narrative": {"id": "layer-1", "evidence": [{"source": "coingecko", "quote": "Aptos is a Layer 1 proof-of-stake blockchain"}]},
        "secondary_narratives": [],
        "coin_class": {"value": "normal", "evidence": [{"source": "coingecko", "quote": "Aptos is a Layer 1 proof-of-stake blockchain"}]},
        "google_trends": {"kind": "term", "value": "aptos crypto", "ambiguous_name": False, "qualifier_reason": None},
        "wikipedia_title": "Aptos (blockchain)", "subreddit": None, "confidence": "high", "new_narrative_suggestion": None,
    }
    ctx = va.CoinContext(
        symbol="APT", coingecko_id="aptos", name="Aptos", allowed_ids=["layer-1"], placed=set(),
        site_class="normal", hint_ids=set(), keywords=None, owner_trends=set(),
        wiki_titles={}, owner_wiki=set(), wiki_page=lambda t: page,
        trends_verdict=lambda s, k, val: "use-term",
    )
    v = va.validate_coin(ans, pack, ctx)
    assert v.ok and v.proposal["wikipedia_title"] == "Aptos (blockchain)"


def test_wiki_verdict_default_call_matches_the_refresh_script_call():
    page = {"canonical": "Foo Coin", "type": "standard", "description": "cryptocurrency",
            "extract": "Foo Coin is a cryptocurrency network."}
    v = res.wiki_verdict("FOO", "Foo Coin", page, taken={}, pageview_days=90, min_days=30)
    assert v.action == "applied" and v.value == {"title": "Foo Coin"}


def test_wiki_verdict_pageviews_none_is_pending_unavailable():
    page = {"canonical": "Foo Coin", "type": "standard", "description": "cryptocurrency",
            "extract": "Foo Coin is a cryptocurrency network."}
    v = res.wiki_verdict("FOO", "Foo Coin", page, taken={}, pageview_days=None, min_days=30)
    assert v.action == "pending" and v.reason == "pageviews unavailable; retry next run"
