"""Coverage filler (owner 21-12-26): GitHub repos from CoinGecko's coin detail are mapped automatically. No network."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from api.data.attention import coverage_filler, github_dev, llm_onboarding_overlay as ov, onboarding_store
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 21)
NOW = datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _platforms(coins: dict) -> None:
    onboarding_store.write_json("dex_platforms.json", {"as_of": TODAY.isoformat(), "complete": True, "coins": coins})


def test_repo_urls_keep_only_links_naming_one_repository():
    assert coverage_filler.repo_urls([
        "https://github.com/ethereum/go-ethereum",
        "https://github.com/ethereum/go-ethereum/",          # duplicate after normalising
        "https://github.com/solana-labs",                    # an org names no repository
        "https://gitlab.com/x/y",
        "https://github.com/aave/aave-v3-core.git",
    ]) == ["https://github.com/ethereum/go-ethereum", "https://github.com/aave/aave-v3-core"]


def test_fill_writes_repos_and_github_dev_reads_them(isolated_cache):
    _platforms({
        "uniswap": {"symbol": "UNI", "asset_platform_id": "ethereum", "platforms": {},
                    "repos": ["https://github.com/Uniswap/v4-core", "https://github.com/Uniswap"]},
        "leo-token": {"symbol": "LEO", "asset_platform_id": "ethereum", "platforms": {}, "repos": []},
    })
    assert coverage_filler.fill_repos(TODAY, NOW) == "repos=2"
    entries = ov.read_approved(ov.COIN_METADATA)["entries"]
    assert entries["UNI"]["coin_id"] == "uniswap"
    assert entries["UNI"]["repos"] == [{"url": "https://github.com/Uniswap/v4-core", "origin": "coingecko",
                                        "verified": False}]
    assert entries["LEO"]["repos"] == []                     # checked: CoinGecko lists none, the data does not exist
    assert entries["UNI"]["proposal_id"] == "auto-cg-20261221"
    assert ("Uniswap", "v4-core") in [tuple(r[:2]) for r in github_dev._approved_repos().get("UNI", [])] or \
        github_dev._approved_repos().get("UNI")
    assert coverage_filler.fill_repos(TODAY, NOW) == "repos=0"   # idempotent


def test_an_owner_entry_keeps_its_class_and_provenance(isolated_cache):
    cls = {"value": "stablecoin", "kind": "excluded", "reason": "owner", "decided_by": "owner",
           "decided_at": "2026-12-20T00:00:00+00:00"}
    ov.apply_all({ov.COIN_METADATA: {"schema": ov.SCHEMAS[ov.COIN_METADATA], "entries": {
        "UNI": {"coin_id": "uniswap", "proposal_id": "dex-20261221", "decided_at": "2026-12-21T09:23:33Z",
                "class": cls,
                "contracts": [{"chain": "ethereum", "address": "0xabc", "origin": "coingecko", "verified": False}]}}}})
    _platforms({"uniswap": {"symbol": "UNI", "asset_platform_id": "ethereum", "platforms": {},
                            "repos": ["https://github.com/Uniswap/v4-core"]}})
    assert coverage_filler.fill_repos(TODAY, NOW) == "repos=1"
    e = ov.read_approved(ov.COIN_METADATA)["entries"]["UNI"]
    assert e["class"] == cls and e["proposal_id"] == "dex-20261221" and len(e["contracts"]) == 1
    assert e["repos"][0]["url"] == "https://github.com/Uniswap/v4-core"


def test_a_shared_ticker_or_an_unchecked_coin_is_never_guessed(isolated_cache):
    _platforms({
        "token-a": {"symbol": "ABC", "asset_platform_id": "ethereum", "platforms": {}, "repos": ["https://github.com/a/a"]},
        "token-b": {"symbol": "ABC", "asset_platform_id": "ethereum", "platforms": {}, "repos": ["https://github.com/b/b"]},
        "old-row": {"symbol": "OLD", "asset_platform_id": "ethereum", "platforms": {}},       # fetched before repos
    })
    assert coverage_filler.fill_repos(TODAY, NOW) == "repos=0"
    assert not (ov.read_approved(ov.COIN_METADATA) or {}).get("entries")


def test_a_broken_platforms_file_never_breaks_the_step(isolated_cache):
    onboarding_store.write_json("dex_platforms.json", {"coins": "not-a-dict"})
    assert coverage_filler.fill_repos(TODAY, NOW) == "repos=0"
