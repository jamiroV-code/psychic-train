"""WP1 Step 6: P1a source_catalog and StoreSpec registration tests (AC-16, PL-1, PL-15)."""

from __future__ import annotations

import pytest

from api.data.attention import registry, source_catalog
from api.tests.network_guard import deny_network

P1A_STORES = frozenset({
    "perp_oi_binance",
    "perp_oi_hyperliquid",
    "funding_binance",
    "funding_hyperliquid",
    "hl_volume_ctx",
    "dex_activity",
    "taker_ratio_binance",
    "long_short_ratio_binance",
})

TODAY_V3_STORES = frozenset({
    "wikipedia", "coingecko", "trends", "reddit", "xsearch", "hyperliquid_volume", "github_dev",
})
TODAY_PROBE_EXEMPT = frozenset({
    "xsearch_web", "reddit_web", "reddit_stream", "reddit_live_browser", "reddit_live_gql",
    "exchange_volume", "coinbase_volume", "kraken_volume", "defillama",
})


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_perp_oi_stores_are_the_two_venue_stores():
    entry = source_catalog.by_id("perp_oi")
    assert entry.stores == ("perp_oi_binance", "perp_oi_hyperliquid", "perp_oi_cex")


def test_perp_oi_and_dex_activity_are_pc_side():
    assert source_catalog.by_id("perp_oi").fetch_side == "pc_side"
    assert source_catalog.by_id("dex_activity").fetch_side == "pc_side"
    assert source_catalog.by_id("news_gov").fetch_side == "pc_side"


def test_catalog_context_stores_are_the_five_context_stores():
    assert hasattr(source_catalog, "CONTEXT_STORES")
    assert set(source_catalog.CONTEXT_STORES["perp_oi"]) == {
        "funding_binance",
        "funding_hyperliquid",
        "hl_volume_ctx",
        "taker_ratio_binance",
        "long_short_ratio_binance",
    }
    assert source_catalog.CONTEXT_STORES["dex_activity"] == ()


def test_all_eight_new_stores_have_a_spec_with_evidence_required_and_probe_exempt():
    by_name = {s.name: s for s in registry.STORE_SPECS}
    for name in P1A_STORES:
        assert name in by_name, name
        spec = by_name[name]
        assert spec.evidence_required is True, name
        assert spec.probe_exempt is True, name
        assert registry.is_evidence_required(name) is True
        assert registry.is_probe_exempt(name) is True
    for name in ("perp_oi_binance", "taker_ratio_binance", "long_short_ratio_binance"):
        assert by_name[name].kind == "market"
    for name in ("perp_oi_hyperliquid", "funding_binance", "funding_hyperliquid", "hl_volume_ctx", "dex_activity"):
        assert by_name[name].kind == "rolling"


def test_none_of_the_eight_is_in_v3_stores_or_in_todays_probe_exempt():
    assert P1A_STORES.isdisjoint(TODAY_V3_STORES)
    assert P1A_STORES.isdisjoint(TODAY_PROBE_EXEMPT)


def test_hyperliquid_volume_spec_is_unchanged():
    spec = next(s for s in registry.STORE_SPECS if s.name == "hyperliquid_volume")
    assert spec.kind == "registry"
    assert spec.evidence_required is False
    assert spec.probe_exempt is False


def test_source_impls_default_equals_todays_dict():
    impls = source_catalog.source_impls_default()
    assert "perp_oi" not in impls
    assert "dex_activity" not in impls
    assert set(impls.keys()) == {"reddit", "xsearch"}


def test_known_lag_days_stays_equal_to_todays_dict():
    assert registry.KNOWN_LAG_DAYS == {"reddit_live_browser": 1, "reddit_live_gql": 1, "close_1d": 1}
