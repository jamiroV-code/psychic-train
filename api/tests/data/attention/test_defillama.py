"""Read-only DefiLlama saved-choice accessor (Slice B, Step 30, AC-B7, AC-B12)."""
from __future__ import annotations

import json

import pytest

from api.data.attention import defillama
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _iso(isolated_cache, monkeypatch):
    deny_network(monkeypatch)


def test_saved_choice_reads_the_map_without_a_network_call():
    p = defillama.map_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "AAVE": {"kind": "protocol", "slug": "aave"},
        "SOL": {"kind": "chain", "name": "Solana"},
        "NONE": None,
    }), encoding="utf-8")
    assert defillama.saved_choice("aave") == {"kind": "protocol", "slug": "aave"}
    assert defillama.saved_choice("SOL") == {"kind": "chain", "name": "Solana"}
    assert defillama.saved_choice("NONE") is None


def test_saved_choice_is_none_for_an_unknown_symbol_or_a_missing_map():
    assert defillama.saved_choice("UNKNOWN") is None
    p = defillama.map_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"BTC": {"kind": "chain", "name": "Bitcoin"}}), encoding="utf-8")
    assert defillama.saved_choice("UNKNOWN") is None
