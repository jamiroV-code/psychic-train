"""Step F §5.4 No Double Data guard: every registered dataset in `dataset_registry.py` answers a named question, and any
second dataset sharing a question must state an explicit reason (e.g. bitemporal lake vs. cache, different cadence/history,
or separate raw archive / derived view).

Stdlib + the registry only. The violation finder accepts `(ids, table)` so the planted-mistake tests run without mutating
the live registry.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping

from api.data.dataset_registry import REGISTRY

# dataset_id -> (question, reason_if_second)
# Primary dataset for a question may leave `reason_if_second` empty; every additional dataset sharing the same `question`
# MUST state a non-empty reason (Step F §5.4).
DATASET_QUESTIONS: dict[str, tuple[str, str]] = {
    # Screener & spot/perp OHLCV
    "screener_ohlcv": ("screener_crypto_ohlcv", ""),
    "btc_1d": ("screener_crypto_ohlcv", "freshness-tracking alias over screener_ohlcv's BTC 1d file"),
    "eth_1d": ("screener_crypto_ohlcv", "freshness-tracking alias over screener_ohlcv's ETH 1d file"),
    "lake_ohlcv_mirror": ("screener_crypto_ohlcv", "append-only lake mirror of screener_ohlcv for PIT research"),
    "pair_trading_collector": ("pair_trading_spot_bars_and_activity", ""),
    "lake_hl_perp_bars": ("hyperliquid_all_perp_ohlcv", ""),
    "lake_xv_binance_usdm": ("binance_usdm_perp_ohlcv_daily", ""),
    "lake_xv_binance_hourly": ("binance_usdm_perp_ohlcv_hourly", ""),
    "lake_kraken_history": ("kraken_long_daily_spot_ohlcv", ""),
    "equities_bars": ("equities_and_etf_ohlcv", ""),

    # Perp positioning, funding, options & portfolio
    "perp_positioning": ("perp_funding_and_oi_snapshots", ""),
    "lake_perp_mirror": ("perp_funding_and_oi_snapshots", "append-only lake mirror of perp_positioning for PIT research"),
    "lake_hl_ctx_hourly": ("hyperliquid_all_ctx_hourly_raw", ""),
    "lake_hl_funding_all": ("hyperliquid_all_funding_hourly_raw", ""),
    "lake_hl_funding_backfill": ("hyperliquid_all_funding_hourly_raw", "one-time archive backfill feeding lake_archive_ingest"),
    "lake_hl_universe": ("hyperliquid_listed_universe_history", ""),
    "direction_option_marks": ("btc_eth_option_marks_hourly", ""),
    "portfolio_hl": ("owner_hyperliquid_account_state", ""),

    # Macro, liquidity & ETF flows
    "fred_liquidity": ("us_macro_fred_series", ""),
    "lake_fred_alfred": ("us_macro_fred_series", "bitemporal ALFRED vintage lake copy (as_of knowledge_ts vs. mutable cache)"),
    "lake_treasury_bills": ("us_treasury_bills_net_issuance", ""),
    "defillama_stablecoins": ("stablecoin_circulating_supply", ""),
    "liqtide": ("liquidity_archive_and_btc_etf_flows", ""),
    "regime_composite": ("regime_liquidity_composite_derived", ""),

    # Bitcoin context & on-chain
    "htf_evidence": ("btc_htf_onchain_evidence", ""),
    "onchain_growth": ("l1_l2_onchain_activity", ""),
    "onchain_bnb": ("l1_l2_onchain_activity", "BNB Chain AWS public Parquet range reader alongside growthepie/ethbeat"),
    "onchain_solana": ("l1_l2_onchain_activity", "Solana counted from the raw blocks; no other free source has it"),

    # Narrative & attention
    "narrative_proxies": ("narrative_sector_proxies", ""),
    "attention_discovery": ("attention_top200_discovery_universe", ""),
    "attention_dex_activity": ("attention_dex_activity", ""),
    "attention_dex_volume_ctx": ("attention_dex_volume_context", ""),
    "attention_farcaster": ("attention_social_farcaster", ""),
    "attention_github_dev": ("attention_github_dev_activity", ""),
    "attention_news_gov": ("attention_news_and_governance", ""),
    "attention_perp_oi": ("attention_perp_oi_signals", ""),
    "attention_telegram_channels": ("attention_social_telegram", ""),
    "attention_tiktok_rotated": ("attention_social_tiktok", ""),
    "attention_youtube_channels": ("attention_social_youtube", ""),

    # Pair Trading feeds, supply & derived views
    "pair_trading_feeds": ("pair_trading_headline_and_event_feeds", ""),
    "pair_trading_supply_archive": ("pair_trading_supply_and_unlocks", ""),
    "pairs_cointegration": ("pairs_cointegration_derived", ""),

    # Direction workbench & state
    "direction_sources": ("direction_source_observations_derived", ""),
    "direction_state": ("direction_owner_state_and_fast_lane", ""),
    "direction_workbench": ("direction_workbench_derived", ""),

    # Lake ingestion & maintenance jobs
    "lake_archive_ingest": ("lake_raw_archive_ingestion_job", ""),
    "lake_snapshot_archive": ("lake_daily_snapshot_archive_job", ""),
    "lake_maintenance": ("lake_ducklake_maintenance_job", ""),
}


def double_data_violations(
    dataset_ids: Iterable[str],
    table: Mapping[str, tuple[str, str]] = DATASET_QUESTIONS,
) -> list[str]:
    """Return every No Double Data violation for `dataset_ids` against `table`."""
    ids = list(dataset_ids)
    id_set = set(ids)
    out: list[str] = []

    for ds in sorted(id_set):
        if ds not in table:
            out.append(f"{ds}: missing from DATASET_QUESTIONS")
    for ds in sorted(set(table) - id_set):
        out.append(f"{ds}: stale entry not in dataset_registry")

    by_question: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for ds in sorted(id_set & set(table)):
        question, reason = table[ds]
        if not question.strip():
            out.append(f"{ds}: empty question")
            continue
        by_question[question].append((ds, reason.strip()))

    for question, members in sorted(by_question.items()):
        if len(members) <= 1:
            continue
        without_reason = [ds for ds, reason in members if not reason]
        if len(without_reason) > 1:
            out.append(f"question {question!r}: multiple datasets without a reason_if_second ({', '.join(without_reason)})")
    return out


def _all_registered_ids() -> list[str]:
    return [s.dataset_id for s in REGISTRY.all()]


def test_every_registered_dataset_is_classified_with_no_unexplained_doubles():
    assert double_data_violations(_all_registered_ids(), DATASET_QUESTIONS) == []


def test_guard_catches_unclassified_dataset_and_unexplained_double():
    ids = _all_registered_ids()
    # Planted mistake 1: new dataset registered without an entry in DATASET_QUESTIONS
    assert double_data_violations([*ids, "new_mystery_feed"], DATASET_QUESTIONS) == [
        "new_mystery_feed: missing from DATASET_QUESTIONS"
    ]
    # Planted mistake 2: second dataset answering an existing question with an empty reason
    bad_table = {**DATASET_QUESTIONS, "dup_macro_feed": ("us_macro_fred_series", "")}
    assert double_data_violations([*ids, "dup_macro_feed"], bad_table) == [
        "question 'us_macro_fred_series': multiple datasets without a reason_if_second (dup_macro_feed, fred_liquidity)"
    ]
    # Adding a second dataset WITH an explicit reason passes
    good_table = {**DATASET_QUESTIONS, "dup_macro_feed": ("us_macro_fred_series", "separate archival snapshot")}
    assert double_data_violations([*ids, "dup_macro_feed"], good_table) == []
