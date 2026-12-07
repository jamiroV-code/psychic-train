"""Evidence packs (AC-2): allow-listed fields, cap, hash, no secrets/paths; only approved narratives offered."""
from __future__ import annotations

import json

import pytest

from api.data.attention import llm_onboarding_evidence as ev
from api.data.attention import llm_onboarding_prompts as pr
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _net(monkeypatch):
    deny_network(monkeypatch)


def pack(**kw):
    base = dict(name="Sui", detail={"description": "Sui is a Layer 1 blockchain. " * 200, "categories": ["Layer 1 (L1)"],
                                    "asset_platform_id": None, "secret": "x"},
                wiki={"canonical": "Sui (blockchain)", "extract": "Sui is a blockchain network.", "type": "standard"},
                narratives=[{"id": "layer-1", "name": "Layer 1", "definition": "Base chains."}],
                hint=[{"narrative": "layer-1", "category": "layer-1"}], site_class="normal",
                trends_candidates=["sui crypto"])
    base.update(kw)
    return ev.build_coin_pack("SUI", "sui", **base)


def test_coin_pack_fields_are_allow_listed_and_capped():
    p = pack()
    assert set(p) == set(ev.COIN_FIELDS)
    assert set(p["coingecko"]) == {"description", "categories"}
    assert len(json.dumps(p, ensure_ascii=False)) <= ev.MAX_PACK_CHARS
    assert ev.forbidden_content(p) == []


def test_pack_hash_is_stable_and_content_sensitive():
    assert ev.pack_sha256(pack()) == ev.pack_sha256(pack())
    assert ev.pack_sha256(pack()) != ev.pack_sha256(pack(site_class="stablecoin"))


def test_only_approved_narratives_reach_the_schema_enum():
    p = pack(narratives=[{"id": "defi", "name": "DeFi", "definition": "Lending."}])
    schema = pr.coin_schema([n["id"] for n in p["narratives"]])
    assert schema["properties"]["primary_narrative"]["properties"]["id"]["enum"] == ["defi"]
    msgs = pr.coin_messages(p)
    assert "layer-1" not in msgs[1]["content"].split("Evidence pack")[1].split('"hint"')[0]


def test_forbidden_content_detects_paths_and_tokens():
    p = pack(name="C:\\Users\\jamir\\secret")
    assert ev.forbidden_content(p)
    assert ev.forbidden_content({"x": "bot1234567:AAAAAAAAAAAA"})
    assert ev.forbidden_content({"x": "A" * 45})


def test_control_and_bidi_characters_removed():
    p = pack(name="Sui\u202e\x00x")
    assert p["name"] == "Sui x"


def test_definition_pack_uses_at_most_five_members_and_cap():
    members = [{"symbol": f"C{i}", "description": "d" * 3000, "categories": ["x"]} for i in range(8)]
    p = ev.build_definition_pack("infrastructure", "Infrastructure", members)
    assert len(p["members"]) == 5 and len(json.dumps(p)) <= ev.MAX_PACK_CHARS
    assert set(p) == set(ev.DEFINITION_FIELDS)


def test_keyword_pack_fields():
    p = ev.build_keyword_pack("infrastructure", "Infrastructure", "Oracles and storage.", ["crypto infrastructure"])
    assert set(p) == set(ev.KEYWORD_FIELDS)
