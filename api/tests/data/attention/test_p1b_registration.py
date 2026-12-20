"""WP1 steps 10-11: P1b source_catalog and StoreSpec registration tests (PL-1, FR-4, FR-10, PL-15)."""

from __future__ import annotations

import pytest

from api.data.attention import registry, source_catalog
from api.tests.network_guard import deny_network
from api.tests.p1b_support import p1b_env  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_telegram_channels_is_a_pc_side_voices_source_that_applies_to_every_coin():
    entry = source_catalog.by_id("telegram_channels")
    assert entry.kind == "voices"
    assert entry.fetch_side == "pc_side"
    assert entry.applicability == "always"
    assert entry.breadth_kind == "voices"
    assert entry.stores == ("telegram_channels",)


def test_news_gov_is_a_pc_side_voices_source_with_a_voices_floor():
    entry = source_catalog.by_id("news_gov")
    assert entry.kind == "voices"
    assert entry.fetch_side == "pc_side"
    assert entry.applicability == "always"
    assert entry.breadth_kind == "voices"
    assert entry.stores == ("news_gov",)


def test_catalog_still_has_14_entries_and_the_v3_sources_unchanged():
    assert len(source_catalog.CATALOG) == 14
    assert set(source_catalog.V3_SOURCES) == {
        "wikipedia", "trends", "reddit", "xsearch", "github_dev", "defillama", "exchange_activity"
    }
    assert set(source_catalog.default_fetch_side().keys()) == set(source_catalog.V3_SOURCES)


def test_context_stores_constant_is_unchanged():
    assert source_catalog.CONTEXT_STORES == {
        "perp_oi": (
            "funding_binance", "funding_hyperliquid", "hl_volume_ctx",
            "taker_ratio_binance", "long_short_ratio_binance",
        ),
        "dex_activity": (),
    }


def test_early_eligibility_unchanged():
    assert source_catalog.by_id("telegram_channels").early_eligible is True
    assert source_catalog.by_id("news_gov").early_eligible is True
    assert source_catalog.by_id("reddit").early_eligible is False
    assert source_catalog.by_id("xsearch").early_eligible is False


# --- Step 11: StoreSpecs ---


def test_the_two_voice_stores_have_a_spec_evidence_required_probe_exempt_kind_voices():
    specs = {s.name: s for s in registry.STORE_SPECS}
    for name in ("telegram_channels", "news_gov"):
        assert name in specs
        s = specs[name]
        assert s.evidence_required is True
        assert s.probe_exempt is True
        assert s.kind == "voices"
        assert s.known_lag_days is None


def test_pc_and_worker_store_sets_are_unchanged():
    assert registry.PC_STORES == frozenset({
        "xsearch_web", "reddit_web", "reddit_stream", "reddit_live_browser", "reddit_live_gql", "reddit_monid",
    })
    assert registry.WORKER_FETCHED_STORES == frozenset({
        "exchange_volume", "coinbase_volume", "kraken_volume", "defillama",
    })


def test_known_lag_days_stays_equal_to_todays_dict():
    assert registry.KNOWN_LAG_DAYS == {"reddit_live_browser": 1, "reddit_live_gql": 1, "close_1d": 1}


def test_neither_store_is_a_v3_store():
    v3_stores = {s for entry in source_catalog.CATALOG if entry.in_v3 for s in entry.stores}
    assert "telegram_channels" not in v3_stores
    assert "news_gov" not in v3_stores
