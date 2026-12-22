"""Tests for api.data.attention.dex_contracts (WP5 steps 34-35, catch 1)."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import (
    llm_onboarding_overlay as ov,
    onboarding_store,
    web_evidence,
)
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _pair(
    chain: str,
    pair_addr: str,
    base_addr: str,
    *,
    price_usd: str = "1.00",
    liq_usd: float = 100_000.0,
    buys: int = 50,
    sells: int = 30,
) -> dict:
    return {
        "chainId": chain,
        "pairAddress": pair_addr,
        "baseToken": {"address": base_addr},
        "quoteToken": {"address": "0xUSDC"},
        "priceUsd": price_usd,
        "liquidity": {"usd": liq_usd},
        "txns": {"h24": {"buys": buys, "sells": sells}},
    }


def _seed_close(sym: str, day: date, price: float, today: date):
    now = datetime(today.year, today.month, today.day, 7, 30, tzinfo=timezone.utc)
    web_evidence.commit_point("close_1d", sym, day, price, now=now, method="test-close", positive=True)


def test_native_asset_platform_none_is_excluded_even_with_bridged_addresses(isolated_cache):
    from api.data.attention import dex_contracts

    today = date(2026, 12, 15)
    _seed_close("BTC", date(2026, 12, 14), 90000.0, today)
    platforms_doc = {
        "coins": {
            "bitcoin": {
                "symbol": "BTC",
                "asset_platform_id": None,
                "platforms": {"ethereum": "0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599"},
            }
        }
    }
    prop = dex_contracts.build_proposal(
        platforms_doc,
        today=today,
        fetch_pools_fn=lambda chain, addrs: [_pair(chain, "0xp1", addrs[0], price_usd="90000.0")],
    )
    assert prop is None


def test_unmapped_platform_is_skipped_and_counted(isolated_cache):
    from api.data.attention import dex_contracts

    today = date(2026, 12, 15)
    _seed_close("UNI", date(2026, 12, 14), 10.0, today)
    platforms_doc = {
        "coins": {
            "uniswap": {
                "symbol": "UNI",
                "asset_platform_id": "ethereum",
                "platforms": {
                    "ethereum": "0xUniEth",
                    "mystery-chain-99": "0xMystery",
                },
            }
        }
    }
    prop = dex_contracts.build_proposal(
        platforms_doc,
        today=today,
        fetch_pools_fn=lambda chain, addrs: [_pair(chain, "0xp1", addrs[0], price_usd="10.0")],
    )
    assert prop is not None
    assert prop["unmapped"] == 1
    assert len(prop["items"]) == 1
    assert prop["items"][0]["chain"] == "ethereum"


def test_candidate_needs_a_base_pool_of_50k_and_a_price_within_tolerance(isolated_cache):
    from api.data.attention import dex_contracts

    today = date(2026, 12, 15)
    _seed_close("UNI", date(2026, 12, 14), 10.0, today)
    platforms_doc = {
        "coins": {
            "uniswap": {
                "symbol": "UNI",
                "asset_platform_id": "ethereum",
                "platforms": {
                    "ethereum": "0xForgedAddr",
                    "arbitrum-one": "0xGoodAddr",
                },
            }
        }
    }

    def fake_fetch(chain, addrs):
        if chain == "ethereum":
            # Forged 60k pool at 3x the reference price -> must fail!
            return [_pair("ethereum", "0xforged", "0xForgedAddr", price_usd="30.0", liq_usd=60_000.0)]
        if chain == "arbitrum":
            return [_pair("arbitrum", "0xgood", "0xGoodAddr", price_usd="10.2", liq_usd=75_000.0)]
        return []

    prop = dex_contracts.build_proposal(platforms_doc, today=today, fetch_pools_fn=fake_fetch)
    assert prop is not None
    assert len(prop["items"]) == 1
    assert prop["items"][0]["address"] == "0xGoodAddr"
    assert prop["items"][0]["chain"] == "arbitrum-one"
    assert any(r["address"] == "0xForgedAddr" and r["reason"] == "price_mismatch" for r in prop["rejected"])


def test_price_reference_order_is_close_1d_then_enrichment_then_skip(isolated_cache):
    from api.data.attention import dex_contracts

    today = date(2026, 12, 15)
    _seed_close("AAA", date(2026, 12, 14), 5.0, today)
    # Matches enrichment_probe.py:258 real schema (`coingecko_usd`)
    enr = {"coins": {"aaa-id": {"coingecko_usd": 99.0}, "bbb-id": {"coingecko_usd": 2.5}}}

    # close_1d wins over enrichment
    assert dex_contracts.reference_price("AAA", today, coin_id="aaa-id", enrichment_doc=enr) == pytest.approx(5.0)
    # enrichment used when close_1d absent
    assert dex_contracts.reference_price("BBB", today, coin_id="bbb-id", enrichment_doc=enr) == pytest.approx(2.5)
    # neither -> None (skip)
    assert dex_contracts.reference_price("CCC", today, coin_id="ccc-id", enrichment_doc=enr) is None


def test_stale_close_older_than_3_days_is_not_a_reference(isolated_cache):
    from api.data.attention import dex_contracts

    today = date(2026, 12, 15)
    _seed_close("OLD", date(2026, 12, 11), 5.0, today)  # 4 days old -> stale!
    assert dex_contracts.reference_price("OLD", today) is None

    _seed_close("FRESH", date(2026, 12, 12), 5.0, today)  # 3 days old -> fresh!
    assert dex_contracts.reference_price("FRESH", today) == pytest.approx(5.0)


def test_a_coin_with_an_existing_contracts_entry_is_not_proposed_again(isolated_cache):
    from api.data.attention import dex_contracts

    today = date(2026, 12, 15)
    _seed_close("UNI", date(2026, 12, 14), 10.0, today)
    approved = {
        "entries": {
            "UNI": {
                "coin_id": "uniswap",
                "proposal_id": "prev-batch",
                "decided_at": "2026-12-10T00:00:00Z",
                "contracts": [{"chain": "ethereum", "address": "0xExisting", "origin": "coingecko", "verified": False}],
            }
        }
    }
    platforms_doc = {
        "coins": {
            "uniswap": {"symbol": "UNI", "asset_platform_id": "ethereum", "platforms": {"ethereum": "0xExisting"}}
        }
    }
    prop = dex_contracts.build_proposal(
        platforms_doc,
        today=today,
        approved_metadata=approved,
        fetch_pools_fn=lambda chain, addrs: [_pair(chain, "0xp1", addrs[0], price_usd="10.0")],
    )
    assert prop is None


def test_non_unique_symbol_is_skipped(isolated_cache):
    from api.data.attention import dex_contracts

    today = date(2026, 12, 15)
    _seed_close("DUP", date(2026, 12, 14), 1.0, today)
    platforms_doc = {
        "coins": {
            "dup-coin": {"symbol": "DUP", "asset_platform_id": "ethereum", "platforms": {"ethereum": "0xDup"}}
        }
    }
    prop = dex_contracts.build_proposal(
        platforms_doc,
        today=today,
        universe_counts={"DUP": 2},
        fetch_pools_fn=lambda chain, addrs: [_pair(chain, "0xp1", addrs[0], price_usd="1.0")],
    )
    assert prop is None


def test_platforms_file_is_capped_at_40_coins_per_run_and_resumes(isolated_cache, monkeypatch):
    from api.data.attention import dex_contracts
    from api.data.pair_trading import budget
    from api.scripts import pair_trading_identity_probe as probe_mod

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "test-demo-key")
    # Advance the ledger clock by 3s per acquire so 55 simulated CoinGecko calls don't sleep on the 60s share window
    orig_acquire = budget.acquire
    sim_t = [1_800_000_000.0]

    def fast_acquire(key, weight=1, **kw):
        sim_t[0] += 3.0
        kw.setdefault("clock", lambda: sim_t[0])
        return orig_acquire(key, weight, **kw)

    monkeypatch.setattr(budget, "acquire", fast_acquire)
    ledger = {"coins": {f"coin-{i:03d}": {"symbol": f"C{i:03d}"} for i in range(55)}}
    placed = {f"C{i:03d}" for i in range(55)}
    fetched_ids: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        cid = req.url.path.split("/")[-1]
        fetched_ids.append(cid)
        return httpx.Response(
            200,
            json={"id": cid, "name": cid, "categories": [], "asset_platform_id": "ethereum", "platforms": {"ethereum": f"0x{cid}"}},
            headers={"content-type": "application/json"},
        )

    transport = httpx.MockTransport(handler)
    r1 = dex_contracts.collect_platforms(
        placed, None, lambda _: None, date(2026, 12, 15), ledger=ledger, cap=40, factory=lambda: httpx.Client(transport=transport)
    )
    r2 = dex_contracts.collect_platforms(
        placed, None, lambda _: None, date(2026, 12, 15), ledger=ledger, cap=40, factory=lambda: httpx.Client(transport=transport)
    )

    assert r1["fetched"] == 40
    assert r1["complete"] is False
    assert r2["fetched"] == 15
    assert r2["complete"] is True
    assert len(set(fetched_ids)) == 55
    saved = onboarding_store.read_json("dex_platforms.json")
    assert saved is not None
    assert len(saved["coins"]) == 55


def test_proposal_is_one_record_listing_coin_chain_address_liquidity_price_diff(isolated_cache):
    from api.data.attention import dex_contracts

    today = date(2026, 12, 15)
    _seed_close("UNI", date(2026, 12, 14), 10.0, today)
    platforms_doc = {
        "coins": {
            "uniswap": {"symbol": "UNI", "asset_platform_id": "ethereum", "platforms": {"ethereum": "0xUniEth"}}
        }
    }
    prop = dex_contracts.build_proposal(
        platforms_doc,
        today=today,
        batch_id="dex-20261215",
        fetch_pools_fn=lambda chain, addrs: [_pair(chain, "0xp1", addrs[0], price_usd="10.5", liq_usd=250_000.0)],
    )
    assert prop is not None
    assert prop["batch_id"] == "dex-20261215"
    item = prop["items"][0]
    assert item["symbol"] == "UNI"
    assert item["coin_id"] == "uniswap"
    assert item["chain"] == "ethereum"
    assert item["address"] == "0xUniEth"
    assert item["liquidity_usd"] == pytest.approx(250_000.0)
    assert item["price_diff_pct"] == pytest.approx(5.0)


def test_apply_builds_entries_that_pass_the_real_overlay_validator(isolated_cache):
    from api.data.attention import dex_contracts

    current = {
        "schema": ov.SCHEMAS[ov.COIN_METADATA],
        "entries": {
            "UNI": {
                "coin_id": "uniswap",
                "proposal_id": "old-prop-1",
                "decided_at": "2026-12-01T00:00:00Z",
                "defillama_slug": "uniswap",
                "class": {
                    "value": "normal",
                    "kind": "confirmed",
                    "reason": "dex token",
                    "decided_by": "owner",
                    "decided_at": "2026-12-01T00:00:00Z",
                },
                "repos": [{"url": "https://github.com/Uniswap/v3-core", "origin": "coingecko", "verified": False}],
                "contracts": [{"chain": "ethereum", "address": "0xOldEth", "origin": "coingecko", "verified": False}],
            }
        },
    }
    proposal = {
        "batch_id": "dex-20261215",
        "items": [
            {"symbol": "UNI", "coin_id": "uniswap", "chain": "arbitrum-one", "address": "0xNewArb", "liquidity_usd": 120_000.0, "price_diff_pct": 1.0},
            {"symbol": "AAVE", "coin_id": "aave", "chain": "ethereum", "address": "0xAaveEth", "liquidity_usd": 500_000.0, "price_diff_pct": 0.5},
        ],
    }
    merged = dex_contracts.merged_metadata_doc(current, proposal, decided_at="2026-12-15T08:00:00Z")
    ov.validate(ov.COIN_METADATA, merged)
    res = ov.apply_all({ov.COIN_METADATA: merged})
    assert res.ok, res
    read_back = ov.read_approved(ov.COIN_METADATA)
    assert read_back["entries"]["UNI"]["defillama_slug"] == "uniswap"
    assert len(read_back["entries"]["UNI"]["repos"]) == 1
    assert len(read_back["entries"]["UNI"]["contracts"]) == 2
    assert read_back["entries"]["UNI"]["contracts"][1]["chain"] == "arbitrum-one"
    assert read_back["entries"]["UNI"]["contracts"][1]["origin"] == "coingecko"
    assert read_back["entries"]["UNI"]["contracts"][1]["verified"] is False
    assert read_back["entries"]["AAVE"]["contracts"][0]["address"] == "0xAaveEth"


def test_enrichment_runner_calls_collect_platforms_with_its_real_arguments(isolated_cache, monkeypatch, capsys):
    from api.data.attention import dex_contracts, enrichment_probe, onboarding_settings, web_queries
    from api.scripts import refresh_attention

    monkeypatch.setattr(onboarding_settings, "safe_load", lambda: (object(), "ok"))
    monkeypatch.setattr(onboarding_store, "read_ledger", lambda: ({"coins": {"uniswap": {"symbol": "UNI"}}}, "ok"))
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["UNI"])
    monkeypatch.setattr(enrichment_probe, "run", lambda *a, **kw: {"coins": {"uniswap": {}}, "stopped": None, "limited": False})

    seen = []

    def spy_collect(placed, client, sleep, today, **kwargs):
        seen.append((set(placed), today, kwargs.get("ledger")))
        return {"fetched": 3, "complete": True, "coins": {}}

    monkeypatch.setattr(dex_contracts, "collect_platforms", spy_collect)
    rc = refresh_attention.main(["--sources", "enrichment"], today=date(2026, 12, 15), sleep=lambda _: None)
    assert rc == 0
    out = capsys.readouterr().out
    assert "dexp=3" in out
    assert len(seen) == 1
    assert "UNI" in seen[0][0] and len(seen[0][0]) > 1     # placed coins plus every universe coin (21-12-26)
    assert seen[0][1] == date(2026, 12, 15)


def _write_cg_sources(tmp_path: Path, monkeypatch, *, approve: bool) -> None:
    from api.data.pair_trading import sources as pt_sources

    doc = json.loads(Path(pt_sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in doc.get("sources", []):
        if row.get("id") == "coingecko-coin-detail":
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = bool(approve)
            if approve:
                row["approval"] = {
                    "status": "approved",
                    "date": "2026-12-14",
                    "scope": scope,
                    "record_ref": "test-approval",
                }
            else:
                row["approval"] = {
                    "status": "pending",
                    "date": None,
                    "scope": scope,
                    "record_ref": None,
                }
    p = tmp_path / "sources.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def test_enrichment_runner_sends_demo_key_and_passes_coingecko_source_gate(isolated_cache, tmp_path, monkeypatch, capsys):
    from api.data.attention import dex_contracts, enrichment_probe, onboarding_settings, web_queries
    from api.scripts import pair_trading_identity_probe as probe_mod, refresh_attention

    monkeypatch.setenv(probe_mod.COINGECKO_KEY_ENV, "demo-secret-key-123")
    monkeypatch.setattr(onboarding_settings, "safe_load", lambda: (object(), "ok"))
    monkeypatch.setattr(onboarding_store, "read_ledger", lambda: ({"coins": {"uniswap": {"symbol": "UNI"}}}, "ok"))
    monkeypatch.setattr(web_queries, "placed_symbols", lambda: ["UNI"])
    monkeypatch.setattr(enrichment_probe, "run", lambda *a, **kw: {"coins": {}, "stopped": None, "limited": False})

    seen_headers: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_headers.append(dict(req.headers))
        return httpx.Response(
            200,
            json={"id": "uniswap", "name": "Uniswap", "categories": [], "asset_platform_id": "ethereum", "platforms": {"ethereum": "0xUni"}},
            headers={"content-type": "application/json"},
        )

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(dex_contracts, "_default_cg_factory", lambda: httpx.Client(transport=transport))

    # Pass a shared unkeyed client to refresh_attention.main (as production does) — collect_platforms must ignore it!
    shared_transport = httpx.MockTransport(lambda req: (_ for _ in ()).throw(AssertionError("must not use shared client")))

    # 1) With `coingecko-coin-detail` pending -> zero CoinGecko requests and dexp=0 (F-1)
    (tmp_path / "pending").mkdir(exist_ok=True)
    _write_cg_sources(tmp_path / "pending", monkeypatch, approve=False)
    with httpx.Client(transport=shared_transport) as shared_client:
        rc0 = refresh_attention.main(["--sources", "enrichment"], client=shared_client, today=date(2026, 12, 15), sleep=lambda _: None)
    assert rc0 == 0
    assert "dexp=0" in capsys.readouterr().out
    assert seen_headers == []

    # 2) With `coingecko-coin-detail` approved -> exactly 1 request carrying the Demo key header and dexp=1 (F-1)
    (tmp_path / "approved").mkdir(exist_ok=True)
    _write_cg_sources(tmp_path / "approved", monkeypatch, approve=True)
    with httpx.Client(transport=shared_transport) as shared_client:
        rc1 = refresh_attention.main(["--sources", "enrichment"], client=shared_client, today=date(2026, 12, 15), sleep=lambda _: None)
    assert rc1 == 0
    assert "dexp=1" in capsys.readouterr().out
    assert len(seen_headers) == 1
    assert seen_headers[0].get(probe_mod.COINGECKO_KEY_HEADER.lower()) == "demo-secret-key-123"
