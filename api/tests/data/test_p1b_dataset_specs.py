"""WP1 step 16: P1b DatasetSpec rows in dataset_registry (AC-16, FR-18)."""

from __future__ import annotations

import json

import pytest

from api.data import dataset_registry as dr, freshness_supervisor
from api.scripts import social_gate
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows, p1b_env  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")

EXISTING_WITH_P1A = frozenset({
    "attention_discovery", "attention_perp_oi", "attention_dex_activity",
    "btc_1d", "defillama_stablecoins", "direction_workbench",
    "equities_bars", "eth_1d", "fred_liquidity", "htf_evidence", "liqtide",
    "narrative_proxies", "onchain_growth", "pair_trading_collector", "pair_trading_feeds",
    "pair_trading_supply_archive", "pairs_cointegration", "perp_positioning",
    "regime_composite", "screener_ohlcv",
})


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_two_voice_datasets_exist_disabled_by_default():
    for did, bkey in (
        ("attention_telegram_channels", "telegram_preview"),
        ("attention_news_gov", "news_feeds"),
    ):
        spec = dr.REGISTRY.get(did)
        assert spec is not None, did
        assert spec.enabled is False
        assert spec.domain == "attention"
        assert spec.provider == "attention"
        assert spec.recovery_mode == "observe_only"
        assert spec.calendar_profile == "daily_utc_window"
        assert spec.freshness_ttl_seconds == 86400
        assert spec.stale_after_seconds == 172800
        assert spec.proactive_lead_seconds == 0
        assert spec.priority == 3
        assert spec.handler_id == ""
        assert spec.retryable_manually is False
        assert spec.budget_key == bkey
        assert spec.is_credential_gated is False
        assert spec.report_group == "Narrative & Attention"
        assert spec.display_name
        assert spec.serves_sections == ("/narrative",)


def test_a_disabled_dataset_never_runs_in_the_supervisor(tmp_path, monkeypatch):
    approve_rows(
        tmp_path, monkeypatch,
        ["telegram-preview", "news-feeds", "discourse-forums", "hn-algolia"],
        status="pending", collect=False,
    )
    states = dr.resolve_system_states()
    assert states["attention_telegram_channels"].enabled is False
    assert states["attention_news_gov"].enabled is False
    toggles = tmp_path / "toggles.json"
    toggles.write_text(json.dumps({"attention_telegram_channels": True, "attention_news_gov": True}), encoding="utf-8")
    assert social_gate.source_enabled("attention_telegram_channels", toggles_path=toggles)[0] is False
    assert social_gate.source_enabled("attention_news_gov", toggles_path=toggles)[0] is False


def test_an_enabled_observe_only_dataset_with_no_handler_is_a_noop():
    sup = freshness_supervisor.FreshnessSupervisor()
    for did in ("attention_telegram_channels", "attention_news_gov"):
        spec = dr.REGISTRY.get(did)
        assert spec is not None and spec.recovery_mode == "observe_only" and spec.handler_id == ""
        assert did not in sup._handlers


def test_creator_pause_cascade_still_holds():
    states = dr.resolve_system_states()
    assert states["mysite_collector"].enabled is False
    assert states["attention_telegram_channels"].enabled is False
    assert states["attention_news_gov"].enabled is False


def test_existing_dataset_rows_are_literally_unchanged():
    ids = frozenset(s.dataset_id for s in dr.DEFAULT_SPECS)
    # Pin move (P1c step 7, P2 step 2): add attention_dex_volume_ctx and P2 keyed datasets.
    assert ids == EXISTING_WITH_P1A | {
        "attention_telegram_channels", "attention_news_gov", "attention_dex_volume_ctx",
        "attention_github_dev", "attention_youtube_channels", "attention_farcaster", "attention_tiktok_rotated",
        # Pin move (MF-1a, 21-12-26): archive-only Hyperliquid capture.
        "lake_hl_perp_bars", "lake_hl_funding_all", "lake_hl_ctx_hourly",
        # Pin move (Step 12A, 21-12-26): the owner's Hyperliquid account archive.
        "portfolio_hl",
        # Pin move (Step V V-0a, 25-12-26): Binance option marks archive.
        "direction_option_marks",
        # Pin move (on-chain PR C1, 27-12-26): BNB Chain activity.
        "onchain_bnb",
        "onchain_solana",  # 01-01-27
        # Pin move (Step 1 PR 2, 26-12-26): the research store, off by default.
        "lake_ohlcv_mirror", "lake_snapshot_archive", "lake_hl_universe", "lake_fred_alfred",
        "lake_perp_mirror", "lake_maintenance",
        "lake_archive_ingest", "lake_hl_funding_backfill",  # Step 1 PR 5
        "lake_xv_binance_usdm",  # Step 1 PR 6
        "lake_xv_binance_hourly",  # Step V, V-0
        "lake_treasury_bills",  # Step F, F-1 PR 3
        "lake_kraken_history",  # Step F, F-1 PR 4
        "direction_state",  # Step V, V-1 PR 2
        "direction_sources",  # Step V, V-1 PR 4
    }
