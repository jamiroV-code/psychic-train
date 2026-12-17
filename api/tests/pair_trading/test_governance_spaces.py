"""Reviewed coin-to-space map (Phase 07 step 2; REF 11.2, CR-P07-3; owner Q8 09-12-26)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from api.analytics.pair_trading import governance
from api.data.pair_trading import headlines_json

FIXTURE = Path(__file__).parent / "fixtures" / "governance" / "spaces.json"
REAL_RULES = governance.DEFAULT_PATH.parent / "headline_tag_rules.json"
REAL_IDENTITY = REAL_RULES.parent / "identity.json"


@pytest.fixture
def fixture_map(monkeypatch):
    monkeypatch.setenv(governance.ENV, str(FIXTURE))


def _write(tmp_path, spaces: dict, **top) -> Path:
    p = tmp_path / "spaces.json"
    p.write_text(json.dumps({"as_of": "2026-12-09", "status": "reviewed", "spaces": spaces, **top}))
    return p


def _row(space_id: str, status: str = "verified", **kw) -> dict:
    return {"space_id": space_id, "status": status,
            "evidence": {"method": "owner-check", "ref": "x", "checked_at": "2026-12-09"},
            "valid_from": None, "valid_to": None, "note": "", **kw}


def test_real_map_is_reviewed_and_its_space_set_equals_the_05b_query_and_tag_rules():
    m = governance.load_spaces(governance.DEFAULT_PATH)
    assert m.status == "reviewed"
    mapped = {s.space_id for rows in m.rows.values() for s in rows if s.status == "verified"}
    rules = json.loads(REAL_RULES.read_text(encoding="utf-8"))
    tagged = {t for row in rules["coins"] for t in (row.get("source_tags") or {}).get("snapshot-governance", [])}
    assert mapped == set(headlines_json.SPACES) == tagged


def test_real_map_keys_are_identity_coin_ids_with_evidence():
    """Q8 spaces carry the owner check; data-tracks T-2 spaces the project page that links the space."""
    m = governance.load_spaces(governance.DEFAULT_PATH)
    ids = set(json.loads(REAL_IDENTITY.read_text(encoding="utf-8"))["coins"])
    owner = {"aave", "uniswap", "arbitrum"}
    assert set(m.rows) == owner | {"ethena", "ether-fi", "morpho", "mantle"} and set(m.rows) <= ids
    for coin, rows in m.rows.items():
        for s in rows:
            if coin in owner:
                assert s.evidence["method"] == "owner-check" and "Q8" in s.evidence["ref"]
            else:
                assert s.evidence["method"] in ("project-docs", "project-site", "governance-forum")
                assert s.evidence["ref"].startswith("https://")


def test_verified_unverified_two_space_and_no_row_coins(fixture_map):
    assert [s.space_id for s in governance.space_for("aave")] == ["aave.eth"]
    assert [s.space_id for s in governance.space_for("arbitrum")] == ["arbitrumfoundation.eth",
                                                                       "arbitrum-fixture.eth"]
    assert governance.space_for("uniswap") == []
    assert governance.space_for("sky") == []
    assert governance.governance_state("aave") == "ok"
    assert governance.governance_state("uniswap") == "identity-unverified"
    assert governance.governance_state("sky") == "not-covered"
    assert governance.NO_SOURCE == "no governance source for this coin"


def test_malformed_row_fails_naming_the_coin(tmp_path):
    p = _write(tmp_path, {"aave": [_row("aave.eth")], "uniswap": [{"space_id": "", "status": "verified"}]})
    with pytest.raises(governance.SpaceMapError, match="uniswap"):
        governance.load_spaces(p)
    p = _write(tmp_path, {"aave": [_row("aave.eth", status="maybe")]})
    with pytest.raises(governance.SpaceMapError, match="aave"):
        governance.load_spaces(p)


def test_duplicate_space_id_under_two_coins_fails(tmp_path):
    p = _write(tmp_path, {"aave": [_row("aave.eth")], "uniswap": [_row("AAVE.eth")]})
    with pytest.raises(governance.SpaceMapError, match="aave.eth"):
        governance.load_spaces(p)


def test_override_is_honoured_when_set_after_import(tmp_path, monkeypatch):
    p = _write(tmp_path, {"sky": [_row("sky.eth")]})
    monkeypatch.setenv(governance.ENV, str(p))
    assert governance.path() == p
    assert [s.space_id for s in governance.space_for("sky")] == ["sky.eth"]
    monkeypatch.delenv(governance.ENV)
    assert governance.path() == governance.DEFAULT_PATH
