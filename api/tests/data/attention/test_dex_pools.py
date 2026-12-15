"""Tests for api.data.attention.dex_pools (WP4 steps 27-28, AC-3, AC-10, catch 2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from api.tests.network_guard import deny_network
from api.tests.tooling_guards.test_pc_collector_guards import EVASION, network_offenders


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _pair(
    *,
    chain: str = "ethereum",
    pair_addr: str = "0xpair1",
    base_addr: str = "0xTokenA",
    quote_addr: str = "0xUSDC",
    price_usd: str | None = "1.00",
    liq_usd: float | None = 100_000.0,
    buys: object = 60,
    sells: object = 40,
) -> dict:
    doc: dict = {
        "chainId": chain,
        "pairAddress": pair_addr,
        "baseToken": {"address": base_addr},
        "quoteToken": {"address": quote_addr},
        "txns": {"h24": {"buys": buys, "sells": sells}},
    }
    if price_usd is not None:
        doc["priceUsd"] = price_usd
    if liq_usd is not None:
        doc["liquidity"] = {"usd": liq_usd}
    return doc


def test_only_base_token_pools_count():
    from api.data.attention import dex_pools

    pairs = [
        _pair(pair_addr="0x1", base_addr="0xAAA", quote_addr="0xUSDC", buys=10, sells=5),
        _pair(pair_addr="0x2", base_addr="0xOTHER", quote_addr="0xAAA", buys=999, sells=999),
    ]
    pools = dex_pools.qualifying_pools(pairs, "0xAAA", "ethereum")
    assert len(pools) == 1
    assert pools[0].pair_address == "0x1"


def test_quote_token_pools_of_a_wrapped_native_are_never_summed():
    from api.data.attention import dex_pools

    weth = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
    pairs = [_pair(pair_addr=f"0xq{i}", base_addr=f"0xmem{i}", quote_addr=weth, buys=50, sells=50) for i in range(200)]
    pairs.append(_pair(pair_addr="0xbase", base_addr=weth, quote_addr="0xUSDC", buys=120, sells=80))
    pools = dex_pools.qualifying_pools(pairs, weth, "ethereum")
    assert len(pools) == 1
    day = dex_pools.aggregate(pools)
    assert day is not None
    assert day.value == 200.0


def test_evm_address_match_is_case_insensitive_and_solana_is_exact():
    from api.data.attention import dex_pools

    evm_pairs = [_pair(chain="ethereum", pair_addr="0x1", base_addr="0xAbCdEf")]
    assert len(dex_pools.qualifying_pools(evm_pairs, "0xabcdef", "ethereum")) == 1

    sol_pairs = [_pair(chain="solana", pair_addr="SolPair1", base_addr="So11111111111111111111111111111111111111112")]
    assert len(dex_pools.qualifying_pools(sol_pairs, "So11111111111111111111111111111111111111112", "solana")) == 1
    assert len(dex_pools.qualifying_pools(sol_pairs, "so11111111111111111111111111111111111111112", "solana")) == 0


def test_liquidity_floor_boundary():
    from api.data.attention import dex_pools

    pairs = [
        _pair(pair_addr="0xlow", liq_usd=49_999.99),
        _pair(pair_addr="0xok", liq_usd=50_000.00),
        _pair(pair_addr="0xnone", liq_usd=None),
    ]
    pools = dex_pools.qualifying_pools(pairs, "0xTokenA", "ethereum")
    assert [p.pair_address for p in pools] == ["0xok"]


def test_pools_are_deduplicated_by_pair_address():
    from api.data.attention import dex_pools

    pairs = [
        _pair(pair_addr="0xDup", buys=30, sells=20, liq_usd=80_000.0),
        _pair(pair_addr="0xdup", buys=30, sells=20, liq_usd=80_000.0),
    ]
    pools = dex_pools.qualifying_pools(pairs, "0xTokenA", "ethereum")
    assert len(pools) == 1
    day = dex_pools.aggregate(pools)
    assert day is not None
    assert day.value == 50.0


def test_value_is_buys_plus_sells_h24_over_qualifying_pools():
    from api.data.attention import dex_pools

    pairs = [
        _pair(pair_addr="0x1", buys=30, sells=20),
        _pair(pair_addr="0x2", buys=70, sells=30),
    ]
    day = dex_pools.aggregate(dex_pools.qualifying_pools(pairs, "0xTokenA", "ethereum"))
    assert day is not None
    assert day.value == 150.0
    assert day.buys == 100
    assert day.sells == 50


def test_buy_share_and_summed_liquidity_and_pool_count():
    from api.data.attention import dex_pools

    pairs = [
        _pair(pair_addr="0x1", buys=30, sells=10, liq_usd=60_000.0),
        _pair(pair_addr="0x2", buys=50, sells=10, liq_usd=140_000.0),
    ]
    day = dex_pools.aggregate(dex_pools.qualifying_pools(pairs, "0xTokenA", "ethereum"))
    assert day is not None
    assert day.buy_share == pytest.approx(0.8)
    assert day.liquidity_usd == pytest.approx(200_000.0)
    assert day.pools == 2


def test_no_qualifying_pool_gives_none_not_zero():
    from api.data.attention import dex_pools

    assert dex_pools.aggregate([]) is None
    zero_tx = dex_pools.qualifying_pools([_pair(buys=0, sells=0)], "0xTokenA", "ethereum")
    assert dex_pools.aggregate(zero_tx) is None


def test_a_capped_pool_list_sets_pools_capped():
    from api.data.attention import dex_pools

    pairs = [_pair(pair_addr=f"0xp{i}", buys=1, sells=1) for i in range(30)]
    pools = dex_pools.qualifying_pools(pairs, "0xTokenA", "ethereum")
    day = dex_pools.aggregate(pools, pools_capped=dex_pools.is_capped(pairs))
    assert day is not None
    assert day.pools_capped is True


def test_non_finite_or_negative_counts_skip_the_pool():
    from api.data.attention import dex_pools

    pairs = [
        _pair(pair_addr="0xneg", buys=-1, sells=10),
        _pair(pair_addr="0xnan", buys=float("nan"), sells=10),
        _pair(pair_addr="0xbool", buys=True, sells=10),
        _pair(pair_addr="0xok", buys=5, sells=5),
    ]
    pools = dex_pools.qualifying_pools(pairs, "0xTokenA", "ethereum")
    assert [p.pair_address for p in pools] == ["0xok"]


def test_price_tolerance_boundary():
    from api.data.attention import dex_pools

    assert dex_pools.price_ok(1.10, 1.00) is True
    assert dex_pools.price_ok(0.90, 1.00) is True
    assert dex_pools.price_ok(1.1001, 1.00) is False
    assert dex_pools.price_ok(0.8999, 1.00) is False
    assert dex_pools.price_ok(1.00, 0.0) is False
    assert dex_pools.price_ok(1.00, None) is False
    assert dex_pools.price_ok(None, 1.00) is False


def test_chain_table_maps_the_coingecko_platforms():
    from api.data.attention import dex_pools

    expected = {
        "ethereum": "ethereum",
        "binance-smart-chain": "bsc",
        "solana": "solana",
        "base": "base",
        "arbitrum-one": "arbitrum",
        "polygon-pos": "polygon",
        "optimistic-ethereum": "optimism",
        "avalanche": "avalanche",
    }
    for cg, ds in expected.items():
        assert dex_pools.map_chain(cg) == ds
    assert dex_pools.map_chain("unknown-chain-xyz") is None


def test_module_imports_no_network_and_no_forged_word():
    from api.data.attention import dex_pools

    src = Path(dex_pools.__file__).read_text(encoding="utf-8")
    assert network_offenders(src) == []
    assert EVASION.search(src) is None
