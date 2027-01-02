"""Declarative dataset registry, companion worker specs, and cycle-checked DAG topology."""
from __future__ import annotations

import heapq
import json
import logging
import os
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal, Mapping

from api.data.reliability.classes import BAR_CLASSES, SeriesClass, validate_series_classes

logger = logging.getLogger(__name__)

DATASET_ID_RE = re.compile(r"^[a-z0-9_]+$")

VALID_DOMAINS: frozenset[str] = frozenset({
    "direction",
    "screener",
    "equities",
    "regime",
    "bitcoin_context",
    "narrative",
    "pairs",
    "onchain",
    "perp",
    "attention",
    "pair_trading",
    "research_lake",
    "portfolio",
})

RecoveryMode = Literal["backfillable", "forward_only", "derived", "observe_only"]
CalendarProfile = Literal["crypto_24x7", "xnys_cash", "macro_lag_2bd", "daily_utc_window"]
SystemEnableState = Literal["active", "turned_off_manual", "turned_off_cascade"]


class CycleError(ValueError):
    """Raised when dataset or system dependencies form a cycle."""


@dataclass(frozen=True)
class DatasetSpec:
    dataset_id: str
    domain: str
    provider: str
    recovery_mode: RecoveryMode
    calendar_profile: CalendarProfile
    freshness_ttl_seconds: int
    stale_after_seconds: int
    proactive_lead_seconds: int
    priority: int
    upstream_ids: tuple[str, ...] = ()
    budget_key: str | None = None
    required_factors: tuple[str, ...] = ()
    min_history_bars: int = 0
    min_overlap_days: int = 0
    is_credential_gated: bool = False
    retryable_manually: bool = True
    retry_cooldown_seconds: int = 60
    handler_id: str = ""
    display_name: str = ""
    report_group: str = ""
    serves_sections: tuple[str, ...] = ()
    enabled: bool = True
    disabled_reason: str | None = None
    # Step R (P10): column or series id -> semantic class; read by `reliability.classes.columns_for`.
    series_classes: tuple[tuple[str, SeriesClass], ...] = ()

    def __post_init__(self) -> None:
        if not DATASET_ID_RE.fullmatch(self.dataset_id):
            raise ValueError(f"Invalid dataset_id {self.dataset_id!r}; must match ^[a-z0-9_]+$")
        validate_series_classes(self.dataset_id, self.series_classes)
        if self.domain not in VALID_DOMAINS:
            raise ValueError(f"Invalid domain {self.domain!r} for {self.dataset_id}")
        if self.recovery_mode not in ("backfillable", "forward_only", "derived", "observe_only"):
            raise ValueError(f"Invalid recovery_mode {self.recovery_mode!r}")
        if self.calendar_profile not in ("crypto_24x7", "xnys_cash", "macro_lag_2bd", "daily_utc_window"):
            raise ValueError(f"Invalid calendar_profile {self.calendar_profile!r}")
        for field_name in (
            "freshness_ttl_seconds",
            "stale_after_seconds",
            "proactive_lead_seconds",
            "min_history_bars",
            "min_overlap_days",
            "retry_cooldown_seconds",
        ):
            if getattr(self, field_name) < 0:
                raise ValueError(f"{field_name} must be non-negative")
        if self.dataset_id in self.upstream_ids:
            raise CycleError(f"Dataset {self.dataset_id!r} cannot depend on itself")


@dataclass(frozen=True)
class WorkerSpec:
    """Declarative specification for an external/companion collector or feeder."""

    worker_id: str
    display_name: str
    report_group: str
    serves_sections: tuple[str, ...] = ()
    depends_on_systems: tuple[str, ...] = ()
    enabled: bool = True
    disabled_reason: str | None = None
    aliases: tuple[str, ...] = ()
    heartbeat_worker_name: str | None = None

    def __post_init__(self) -> None:
        if not DATASET_ID_RE.fullmatch(self.worker_id):
            raise ValueError(f"Invalid worker_id {self.worker_id!r}; must match ^[a-z0-9_]+$")
        if self.worker_id in self.depends_on_systems:
            raise CycleError(f"Worker {self.worker_id!r} cannot depend on itself")


@dataclass(frozen=True)
class SystemState:
    """Resolved operational state for a dataset or companion worker."""

    system_id: str
    kind: Literal["dataset", "worker"]
    display_name: str
    report_group: str
    serves_sections: tuple[str, ...]
    state: SystemEnableState
    enabled: bool
    reason: str | None = None
    root_system_id: str | None = None
    root_display_name: str | None = None
    root_reason: str | None = None
    depends_on: tuple[str, ...] = ()


class DatasetRegistry:
    """Immutable, cycle-checked collection of `DatasetSpec` entries."""

    def __init__(self, specs: Iterable[DatasetSpec]) -> None:
        by_id: dict[str, DatasetSpec] = {}
        for spec in specs:
            if spec.dataset_id in by_id:
                raise ValueError(f"Duplicate dataset_id {spec.dataset_id!r}")
            by_id[spec.dataset_id] = spec

        for spec in by_id.values():
            for up in spec.upstream_ids:
                if up not in by_id:
                    raise ValueError(f"Dataset {spec.dataset_id!r} references unknown upstream {up!r}")

        self._specs = by_id
        self._children: dict[str, list[str]] = defaultdict(list)
        for spec in by_id.values():
            for up in spec.upstream_ids:
                self._children[up].append(spec.dataset_id)

        self._topo = self._compute_topological_order()

    def _compute_topological_order(self) -> tuple[DatasetSpec, ...]:
        in_degree: dict[str, int] = {
            ds_id: len(spec.upstream_ids) for ds_id, spec in self._specs.items()
        }
        heap: list[tuple[int, str]] = [
            (self._specs[ds_id].priority, ds_id)
            for ds_id, deg in in_degree.items()
            if deg == 0
        ]
        heapq.heapify(heap)
        ordered: list[DatasetSpec] = []

        while heap:
            _, current = heapq.heappop(heap)
            ordered.append(self._specs[current])
            for child in self._children.get(current, ()):
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    heapq.heappush(heap, (self._specs[child].priority, child))

        if len(ordered) != len(self._specs):
            remaining = sorted(ds for ds, deg in in_degree.items() if deg > 0)
            raise CycleError(f"Cycle detected in dataset registry: {remaining}")
        return tuple(ordered)

    def get(self, dataset_id: str) -> DatasetSpec:
        return self._specs[dataset_id]

    def __contains__(self, dataset_id: object) -> bool:
        return dataset_id in self._specs

    def all(self) -> tuple[DatasetSpec, ...]:
        return self._topo

    def by_domain(self, domain: str) -> tuple[DatasetSpec, ...]:
        return tuple(s for s in self._topo if s.domain == domain)

    def topological_order(self) -> tuple[DatasetSpec, ...]:
        return self._topo

    def dependents_of(self, dataset_id: str, *, transitive: bool = True) -> list[str]:
        if dataset_id not in self._specs:
            raise KeyError(dataset_id)
        if not transitive:
            direct = set(self._children.get(dataset_id, ()))
            return [s.dataset_id for s in self._topo if s.dataset_id in direct]

        seen: set[str] = set()
        stack = list(self._children.get(dataset_id, ()))
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            stack.extend(self._children.get(node, ()))
        return [s.dataset_id for s in self._topo if s.dataset_id in seen]


DEFAULT_SPECS: tuple[DatasetSpec, ...] = (
    DatasetSpec(
        dataset_id="screener_ohlcv",
        domain="screener",
        provider="ccxt",
        recovery_mode="backfillable",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=180,
        stale_after_seconds=3600,
        proactive_lead_seconds=30,
        priority=1,
        min_history_bars=200,
        handler_id="screener_ohlcv",
        display_name="Crypto Price & Volume Bars",
        report_group="Crypto Screener",
        serves_sections=("/screener", "/pairs"),
        series_classes=BAR_CLASSES,
    ),
    DatasetSpec(
        dataset_id="btc_1d",
        domain="screener",
        provider="ccxt",
        recovery_mode="backfillable",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=900,
        stale_after_seconds=173700,
        proactive_lead_seconds=120,
        priority=1,
        min_history_bars=200,
        handler_id="btc_1d",
        display_name="Bitcoin Daily Benchmark Bars",
        report_group="Crypto Screener",
        serves_sections=("/screener", "/bitcoin-context", "/pairs", "/"),
        series_classes=BAR_CLASSES,
    ),
    DatasetSpec(
        dataset_id="eth_1d",
        domain="screener",
        provider="ccxt",
        recovery_mode="backfillable",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=900,
        stale_after_seconds=173700,
        proactive_lead_seconds=120,
        priority=1,
        min_history_bars=200,
        handler_id="eth_1d",
        display_name="Ethereum Daily Benchmark Bars",
        report_group="Crypto Screener",
        serves_sections=("/screener", "/"),
        series_classes=BAR_CLASSES,
    ),
    DatasetSpec(
        dataset_id="equities_bars",
        domain="equities",
        provider="lse",
        recovery_mode="backfillable",
        calendar_profile="xnys_cash",
        freshness_ttl_seconds=1800,
        stale_after_seconds=172800,
        proactive_lead_seconds=300,
        priority=1,
        is_credential_gated=True,
        handler_id="equities_bars",
        display_name="US & Global Equity Prices",
        report_group="Equities Screener",
        serves_sections=("/equities",),
        series_classes=BAR_CLASSES,
    ),
    DatasetSpec(
        dataset_id="fred_liquidity",
        domain="regime",
        provider="fred",
        recovery_mode="backfillable",
        calendar_profile="macro_lag_2bd",
        freshness_ttl_seconds=21600,
        stale_after_seconds=432000,
        proactive_lead_seconds=600,
        priority=2,
        required_factors=("WALCL", "WTREGEN", "RRPONTSYD", "DTWEXBGS"),
        handler_id="fred_liquidity",
        display_name="US Macro Liquidity Series (FRED)",
        report_group="Macro & Liquidity Regime",
        serves_sections=("/regime",),
        series_classes=(
            ("WALCL", "stock_macro"),
            ("WTREGEN", "stock_macro"),
            ("WDTGAL", "stock_macro"),
            ("RRPONTSYD", "stock_macro"),
            ("DTWEXBGS", "price_level"),
        ),
    ),
    DatasetSpec(
        dataset_id="defillama_stablecoins",
        domain="regime",
        provider="defillama",
        recovery_mode="backfillable",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=21600,
        stale_after_seconds=172800,
        proactive_lead_seconds=600,
        priority=2,
        handler_id="defillama_stablecoins",
        display_name="Stablecoin Supply Series (DefiLlama)",
        report_group="Macro & Liquidity Regime",
        serves_sections=("/regime", "/"),
        series_classes=(("stablecoin_supply", "stock_macro"),),
    ),
    DatasetSpec(
        dataset_id="liqtide",
        domain="regime",
        provider="liqtide",
        recovery_mode="forward_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=21600,
        stale_after_seconds=172800,
        proactive_lead_seconds=600,
        priority=2,
        handler_id="liqtide",
        display_name="Liquidity Tide Daily Archive",
        report_group="Macro & Liquidity Regime",
        serves_sections=("/regime", "/"),
        series_classes=(
            ("net_flow_usd_m", "flow_volume"),
            ("tide_score", "rate_bounded"),
            ("tide_value", "rate_bounded"),
            ("net_liquidity", "stock_macro"),
            ("dollar", "price_level"),
            ("stables", "stock_macro"),
            ("btc_dom", "rate_bounded"),
        ),
    ),
    DatasetSpec(
        dataset_id="regime_composite",
        domain="regime",
        provider="internal",
        recovery_mode="derived",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=3600,
        stale_after_seconds=172800,
        proactive_lead_seconds=60,
        priority=3,
        upstream_ids=("fred_liquidity", "defillama_stablecoins", "liqtide"),
        min_overlap_days=30,
        handler_id="regime_composite",
        display_name="Macro Regime Composite",
        report_group="Macro & Liquidity Regime",
        serves_sections=("/regime",),
    ),
    DatasetSpec(
        dataset_id="htf_evidence",
        domain="bitcoin_context",
        provider="htf",
        recovery_mode="backfillable",
        calendar_profile="macro_lag_2bd",
        freshness_ttl_seconds=86400,
        stale_after_seconds=259200,
        proactive_lead_seconds=900,
        priority=2,
        upstream_ids=("btc_1d",),
        budget_key="bg-etf",
        handler_id="htf_evidence",
        display_name="Bitcoin Context Multi-Factor History",
        report_group="Bitcoin Context",
        serves_sections=("/bitcoin-context", "/"),
    ),
    DatasetSpec(
        dataset_id="pairs_cointegration",
        domain="pairs",
        provider="internal",
        recovery_mode="derived",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=3600,
        stale_after_seconds=172800,
        proactive_lead_seconds=120,
        priority=3,
        upstream_ids=("screener_ohlcv", "btc_1d"),
        min_overlap_days=60,
        handler_id="pairs_cointegration",
        display_name="Crypto Pairs Statistical Spreads",
        report_group="Crypto Pairs",
        serves_sections=("/pairs",),
    ),
    DatasetSpec(
        dataset_id="narrative_proxies",
        domain="narrative",
        provider="narrative",
        recovery_mode="forward_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=21600,
        stale_after_seconds=172800,
        proactive_lead_seconds=600,
        priority=3,
        handler_id="narrative_proxies",
        display_name="Narrative Category Trends (Google Trends / CoinGecko / Exchange)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
    ),
    DatasetSpec(
        dataset_id="attention_discovery",
        domain="attention",
        provider="attention",
        recovery_mode="forward_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=3600,
        stale_after_seconds=172800,
        proactive_lead_seconds=300,
        priority=3,
        handler_id="attention_discovery",
        display_name="Coin Spot Volume & Discovery",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
    ),
    DatasetSpec(
        dataset_id="attention_perp_oi",
        domain="attention",
        provider="attention",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        budget_key="binance_futures_data",
        is_credential_gated=False,
        retryable_manually=False,
        handler_id="",
        display_name="Perp Open Interest (Binance & Hyperliquid)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
        enabled=False,
        disabled_reason="turned off by creator (P1a)",
    ),
    DatasetSpec(
        dataset_id="attention_dex_activity",
        domain="attention",
        provider="attention",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        budget_key="dexscreener",
        is_credential_gated=False,
        retryable_manually=False,
        handler_id="",
        display_name="DEX Activity (DexScreener)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
        enabled=False,
        disabled_reason="turned off by creator (P1a)",
    ),
    DatasetSpec(
        dataset_id="attention_telegram_channels",
        domain="attention",
        provider="attention",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        budget_key="telegram_preview",
        is_credential_gated=False,
        retryable_manually=False,
        handler_id="",
        display_name="Telegram Public Channels (Voices)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
        enabled=False,
        disabled_reason="turned off by creator (P1b)",
    ),
    DatasetSpec(
        dataset_id="attention_news_gov",
        domain="attention",
        provider="attention",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        budget_key="news_feeds",
        is_credential_gated=False,
        retryable_manually=False,
        handler_id="",
        display_name="News, Newsletters, Discourse & Hacker News (Voices)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
        enabled=False,
        disabled_reason="turned off by creator (P1b)",
    ),
    DatasetSpec(
        dataset_id="attention_dex_volume_ctx",
        domain="attention",
        provider="attention",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        budget_key="api.llama.fi",
        is_credential_gated=False,
        retryable_manually=False,
        handler_id="",
        display_name="DefiLlama DEX Volume (Context)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
        enabled=False,
        disabled_reason="turned off by creator (P1c)",
    ),
    DatasetSpec(
        dataset_id="attention_github_dev",
        domain="attention",
        provider="attention",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        budget_key="github_graphql",
        is_credential_gated=True,
        retryable_manually=False,
        handler_id="",
        display_name="GitHub Developer Activity (GraphQL)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
        enabled=False,
        disabled_reason="turned off by creator (P2)",
    ),
    DatasetSpec(
        dataset_id="attention_youtube_channels",
        domain="attention",
        provider="attention",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        budget_key="youtube",
        is_credential_gated=True,
        retryable_manually=False,
        handler_id="",
        display_name="YouTube Curated Channels (Voices)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
        enabled=False,
        disabled_reason="turned off by creator (P2)",
    ),
    DatasetSpec(
        dataset_id="attention_farcaster",
        domain="attention",
        provider="attention",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        budget_key="neynar",
        is_credential_gated=True,
        retryable_manually=False,
        handler_id="",
        display_name="Farcaster Curated Channels (Voices)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
        enabled=False,
        disabled_reason="turned off by creator (P2)",
    ),
    DatasetSpec(
        dataset_id="attention_tiktok_rotated",
        domain="attention",
        provider="attention",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        budget_key="monid",
        is_credential_gated=True,
        retryable_manually=False,
        handler_id="",
        display_name="TikTok Rotated Creators (Monid)",
        report_group="Narrative & Attention",
        serves_sections=("/narrative",),
        enabled=False,
        disabled_reason="turned off by creator (P2)",
    ),
    DatasetSpec(
        dataset_id="onchain_growth",
        domain="onchain",
        provider="growthepie",
        recovery_mode="forward_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=21600,
        stale_after_seconds=172800,
        proactive_lead_seconds=600,
        priority=3,
        handler_id="onchain_growth",
        display_name="Layer-2 & Chain Activity Metrics",
        report_group="On-Chain Activity",
        serves_sections=("/onchain",),
        series_classes=(("active_addresses", "flow_volume"), ("transactions", "flow_volume")),
    ),
    # On its own: one day takes about a minute and 300 MB, which must not hold up the other chains.
    DatasetSpec(
        dataset_id="onchain_bnb",
        domain="onchain",
        provider="aws_open_data",
        recovery_mode="forward_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=21600,
        stale_after_seconds=259200,
        proactive_lead_seconds=600,
        priority=3,
        handler_id="onchain_bnb",
        display_name="BNB Chain Activity (counted from AWS raw data)",
        report_group="On-Chain Activity",
        serves_sections=("/onchain",),
        series_classes=(("active_addresses", "flow_volume"), ("transactions", "flow_volume")),
    ),
    # Counted at night by a program of its own (`mysite-solana.timer`). The handler only reads what that one stored.
    DatasetSpec(
        dataset_id="onchain_solana",
        domain="onchain",
        provider="substreams",
        recovery_mode="forward_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=3600,
        stale_after_seconds=259200,
        proactive_lead_seconds=0,
        priority=3,
        retryable_manually=False,
        handler_id="onchain_solana",
        display_name="Solana Activity (counted from the raw blocks)",
        report_group="On-Chain Activity",
        serves_sections=("/onchain",),
        series_classes=(("active_addresses", "flow_volume"), ("transactions", "flow_volume")),
        enabled=False,
        disabled_reason="turned off by creator",
    ),
    DatasetSpec(
        dataset_id="perp_positioning",
        domain="perp",
        provider="perp",
        recovery_mode="forward_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=3600,
        stale_after_seconds=172800,
        proactive_lead_seconds=300,
        priority=2,
        handler_id="perp_positioning",
        display_name="Perpetuals Funding & Open Interest",
        report_group="Perpetuals Positioning",
        serves_sections=("/perp", "/"),
    ),
    DatasetSpec(
        dataset_id="direction_workbench",
        domain="direction",
        provider="internal",
        recovery_mode="derived",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=900,
        stale_after_seconds=172800,
        proactive_lead_seconds=60,
        priority=4,
        upstream_ids=("btc_1d", "eth_1d", "liqtide", "htf_evidence"),
        handler_id="direction_workbench",
        display_name="Direction Horizon Summary",
        report_group="Direction Home",
        serves_sections=("/",),
    ),
    DatasetSpec(
        dataset_id="direction_state",
        domain="direction",
        provider="internal",
        recovery_mode="derived",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=14400,
        stale_after_seconds=36000,
        proactive_lead_seconds=0,
        priority=4,
        handler_id="direction_state",
        display_name="Calculated Direction (every 4 hours)",
        report_group="Direction Home",
        serves_sections=("/",),
        enabled=False,
        disabled_reason="waits for the owner to turn on the calculated direction",
    ),
    DatasetSpec(
        dataset_id="direction_sources",
        domain="direction",
        provider="internal",
        recovery_mode="derived",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=43200,
        stale_after_seconds=129600,
        proactive_lead_seconds=0,
        priority=4,
        handler_id="direction_sources",
        display_name="Listed Direction Sources (rates, credit, market stress)",
        report_group="Direction Home",
        serves_sections=("/",),
        enabled=False,
        disabled_reason="waits for the research store (FRED data)",
    ),
    DatasetSpec(
        dataset_id="pair_trading_collector",
        domain="pair_trading",
        provider="pair_trading_collector",
        recovery_mode="observe_only",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=300,
        stale_after_seconds=7200,
        proactive_lead_seconds=0,
        priority=2,
        retryable_manually=False,
        handler_id="",
        display_name="Pair Trading Price & Conversion Collector",
        report_group="Pair Trading",
        serves_sections=("/pair-trading", "/pair-trading/pair", "/pair-trading/timeline"),
    ),
    DatasetSpec(
        dataset_id="pair_trading_feeds",
        domain="pair_trading",
        provider="pair_trading_collector",
        recovery_mode="observe_only",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=3600,
        stale_after_seconds=86400,
        proactive_lead_seconds=0,
        priority=3,
        retryable_manually=False,
        handler_id="",
        display_name="Pair Trading News, Notice & Status Feeds",
        report_group="Pair Trading",
        serves_sections=("/pair-trading", "/pair-trading/pair", "/pair-trading/timeline"),
    ),
    DatasetSpec(
        dataset_id="pair_trading_supply_archive",
        domain="pair_trading",
        provider="pair_trading_archive",
        recovery_mode="observe_only",
        calendar_profile="daily_utc_window",
        freshness_ttl_seconds=86400,
        stale_after_seconds=172800,
        proactive_lead_seconds=0,
        priority=3,
        retryable_manually=False,
        handler_id="",
        display_name="Pair Trading Daily Supply & Unlock Archive",
        report_group="Pair Trading",
        serves_sections=("/pair-trading", "/pair-trading/pair", "/pair-trading/timeline"),
    ),
    # MF-1a (owner 21-12-26, item 10 = A): archive-only Hyperliquid capture before the lake.
    DatasetSpec(
        dataset_id="lake_hl_perp_bars",
        domain="research_lake",
        provider="hl_archive_bars",
        recovery_mode="forward_only",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=14400,
        stale_after_seconds=43200,
        proactive_lead_seconds=0,
        priority=3,
        handler_id="lake_hl_perp_bars",
        display_name="Hyperliquid Perp Candles Archive (1d/4h/1h)",
        report_group="Research Archive (Hyperliquid)",
        serves_sections=("/system",),
    ),
    DatasetSpec(
        dataset_id="lake_hl_funding_all",
        domain="research_lake",
        provider="hl_archive_funding",
        recovery_mode="forward_only",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=14400,
        stale_after_seconds=43200,
        proactive_lead_seconds=0,
        priority=3,
        handler_id="lake_hl_funding_all",
        display_name="Hyperliquid All-Perp Funding Archive",
        report_group="Research Archive (Hyperliquid)",
        serves_sections=("/system",),
    ),
    DatasetSpec(
        dataset_id="lake_hl_ctx_hourly",
        domain="research_lake",
        provider="hl_archive_ctx",
        recovery_mode="forward_only",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=3600,
        stale_after_seconds=10800,
        proactive_lead_seconds=0,
        priority=3,
        handler_id="lake_hl_ctx_hourly",
        display_name="Hyperliquid Hourly Market Context Archive",
        report_group="Research Archive (Hyperliquid)",
        serves_sections=("/system",),
    ),
    # Step V V-0a (owner 25-12-26): BTC and ETH option marks every 4 hours, archive-only; lost if not stored.
    DatasetSpec(
        dataset_id="direction_option_marks",
        domain="research_lake",
        provider="binance_options",
        recovery_mode="forward_only",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=14400,
        stale_after_seconds=28800,
        proactive_lead_seconds=0,
        priority=3,
        handler_id="direction_option_marks",
        display_name="Binance Option Marks Archive (BTC/ETH, 4h)",
        report_group="Research Archive (Binance options)",
        serves_sections=("/system",),
    ),
    # Step 1 (D-39): the research store. Off until the owner turns it on in `system_toggles.json`. No `upstream_ids`:
    # a feed with a warning must not stop the copy of what it did store.
    *(
        DatasetSpec(
            dataset_id=dataset_id,
            domain="research_lake",
            provider=provider,
            recovery_mode=recovery,  # type: ignore[arg-type]
            calendar_profile=calendar,  # type: ignore[arg-type]
            freshness_ttl_seconds=ttl,
            stale_after_seconds=stale,
            proactive_lead_seconds=0,
            priority=4,
            handler_id=dataset_id,
            display_name=name,
            report_group="Research Store",
            serves_sections=("/system",),
            enabled=False,
            disabled_reason="waits for the owner to turn on the research store",
        )
        for dataset_id, provider, recovery, calendar, ttl, stale, name in (
            ("lake_ohlcv_mirror", "local_cache", "derived", "crypto_24x7", 3600, 14400, "Research Store: Price Bars"),
            ("lake_snapshot_archive", "local_cache", "forward_only", "daily_utc_window", 21600, 172800,
             "Research Store: Daily Copies (ETF, Stablecoins, On-chain)"),
            ("lake_hl_universe", "hyperliquid_info", "forward_only", "daily_utc_window", 21600, 172800,
             "Research Store: Hyperliquid Listed Coins"),
            ("lake_fred_alfred", "fred_api", "backfillable", "macro_lag_2bd", 21600, 432000,
             "Research Store: US Macro Data with Every Revision (FRED)"),
            ("lake_treasury_bills", "us_treasury_fiscaldata", "backfillable", "macro_lag_2bd", 21600, 432000,
             "Research Store: US Treasury Bills Net Issuance (Fiscal Data)"),
            ("lake_kraken_history", "kraken_spot", "backfillable", "crypto_24x7", 86400, 172800,
             "Research Store: Kraken Long Daily Spot History (BTC, ETH/BTC, SOL)"),
            ("lake_perp_mirror", "local_cache", "derived", "crypto_24x7", 3600, 14400,
             "Research Store: Funding and Impact Spread (BTC/ETH)"),
            ("lake_archive_ingest", "local_cache", "derived", "crypto_24x7", 900, 7200,
             "Research Store: Hyperliquid Archives (Candles, Funding, Contexts)"),
            ("lake_hl_funding_backfill", "hl_archive_funding_backfill", "forward_only", "daily_utc_window", 86400, 259200,
             "Hyperliquid Funding History (Night Backfill)"),
            ("lake_xv_binance_usdm", "binance_public_data", "forward_only", "daily_utc_window", 86400, 172800,
             "Research Store: Binance Futures (Daily Bars, Funding)"),
            ("lake_xv_binance_hourly", "binance_public_data", "forward_only", "crypto_24x7", 14400, 43200,
             "Research Store: Binance Futures by the Hour (BTC, ETH, SOL)"),
            ("lake_maintenance", "local_cache", "derived", "daily_utc_window", 86400, 259200,
             "Research Store: Upkeep and Backup"),
        )
    ),
    DatasetSpec(
        dataset_id="portfolio_hl",
        domain="portfolio",
        provider="hyperliquid_info",
        recovery_mode="forward_only",
        calendar_profile="crypto_24x7",
        freshness_ttl_seconds=300,
        stale_after_seconds=1800,
        proactive_lead_seconds=0,
        priority=3,
        handler_id="portfolio_hl",
        display_name="Own Hyperliquid Account Archive",
        report_group="Portfolio",
        serves_sections=("/portfolio",),
    ),
)

DEFAULT_WORKERS: tuple[WorkerSpec, ...] = (
    WorkerSpec(
        worker_id="mysite_collector",
        display_name="X & Reddit Social Collector",
        report_group="Social & Proxy Collectors",
        serves_sections=("/narrative",),
        depends_on_systems=(),
        enabled=False,
        disabled_reason="due for fixing - choice by creator",
        aliases=("attention_collector",),
        heartbeat_worker_name="attention-collector",
    ),
    WorkerSpec(
        worker_id="mysite_route_feeder",
        display_name="Free-Proxy Route Feeder",
        report_group="Social & Proxy Collectors",
        serves_sections=("/narrative",),
        depends_on_systems=("mysite_collector",),
        enabled=True,
        disabled_reason=None,
        aliases=("route_feeder",),
        heartbeat_worker_name="route-feeder",
    ),
    WorkerSpec(
        worker_id="mysite_narrative_bot",
        display_name="Narrative Onboarding Telegram Bot",
        report_group="Social & Proxy Collectors",
        serves_sections=("/narrative",),
        depends_on_systems=(),
        enabled=True,
        disabled_reason=None,
        aliases=("narrative_bot",),
        heartbeat_worker_name="narrative-bot",
    ),
    WorkerSpec(
        worker_id="mysite_pair_collector",
        display_name="Pair Trading External Collector",
        report_group="Pair Trading",
        serves_sections=("/pair-trading", "/pair-trading/pair"),
        depends_on_systems=(),
        enabled=True,
        disabled_reason=None,
        aliases=("pair_collector",),
        heartbeat_worker_name="pair-collector",
    ),
    WorkerSpec(
        worker_id="mysite_pair_archive",
        display_name="Pair Trading Daily Supply & Unlock Archive Worker",
        report_group="Pair Trading",
        serves_sections=("/pair-trading", "/pair-trading/pair"),
        depends_on_systems=(),
        enabled=True,
        disabled_reason=None,
        aliases=("pair_archive",),
        heartbeat_worker_name=None,
    ),
    WorkerSpec(
        worker_id="mysite_research_worker",
        display_name="Research Worker (heavy calculations in their own process)",
        report_group="Research Store",
        serves_sections=("/system",),
        depends_on_systems=(),
        enabled=False,
        disabled_reason="research lake off until the owner turns it on",
        aliases=("research_worker",),
        # Its heartbeat is in the research queue, which the API does not open before Step 2.
        heartbeat_worker_name=None,
    ),
)

REGISTRY = DatasetRegistry(DEFAULT_SPECS)


def default_toggles_path() -> Path:
    from api.data import cache

    return cache.data_root() / "state" / "system_toggles.json"


def _parse_disabled_env(raw: str | None) -> dict[str, tuple[bool, str | None]]:
    out: dict[str, tuple[bool, str | None]] = {}
    if not raw or not raw.strip():
        return out
    for token in raw.split(","):
        item = token.strip()
        if not item:
            continue
        if "=" in item:
            sys_id, reason = item.split("=", 1)
            sys_id = sys_id.strip()
            reason_clean = reason.strip() or None
        else:
            sys_id = item
            reason_clean = "disabled via SCREENER_DISABLED_SYSTEMS"
        if sys_id:
            out[sys_id] = (False, reason_clean)
    return out


def _read_toggles_file(path: Path) -> dict[str, tuple[bool, str | None]]:
    if not path.is_file() or not path.stat().st_size:       # the installer of the server makes it empty: nothing is switched
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        logger.warning("ignoring unreadable system_toggles.json: %s", type(exc).__name__)
        return {}
    if not isinstance(doc, Mapping):
        logger.warning("ignoring non-mapping system_toggles.json")
        return {}

    out: dict[str, tuple[bool, str | None]] = {}
    for key, val in doc.items():
        if not isinstance(key, str) or not key.strip():
            continue
        if isinstance(val, bool):
            out[key.strip()] = (val, None)
        elif isinstance(val, Mapping):
            enabled = bool(val.get("enabled", True))
            reason_raw = val.get("reason")
            reason = str(reason_raw).strip() if reason_raw is not None and str(reason_raw).strip() else None
            out[key.strip()] = (enabled, reason)
    return out


def resolve_system_states(
    *,
    registry: DatasetRegistry = REGISTRY,
    workers: Iterable[WorkerSpec] = DEFAULT_WORKERS,
    toggles_path: Path | None = None,
    disabled_env: str | None = None,
) -> dict[str, SystemState]:
    """Resolve manual creator pauses and transitive dependency cascades across all systems."""
    nodes: dict[str, dict[str, object]] = {}
    alias_to_id: dict[str, str] = {}

    for spec in registry.all():
        nodes[spec.dataset_id] = {
            "kind": "dataset",
            "display_name": spec.display_name or spec.dataset_id,
            "report_group": spec.report_group or spec.domain,
            "serves_sections": tuple(spec.serves_sections),
            "depends_on": tuple(spec.upstream_ids),
            "enabled": bool(spec.enabled),
            "reason": spec.disabled_reason,
        }
        alias_to_id[spec.dataset_id] = spec.dataset_id

    for worker in workers:
        if worker.worker_id in nodes:
            raise ValueError(f"System id collision: {worker.worker_id!r}")
        nodes[worker.worker_id] = {
            "kind": "worker",
            "display_name": worker.display_name,
            "report_group": worker.report_group,
            "serves_sections": tuple(worker.serves_sections),
            "depends_on": tuple(worker.depends_on_systems),
            "enabled": bool(worker.enabled),
            "reason": worker.disabled_reason,
        }
        alias_to_id[worker.worker_id] = worker.worker_id
        for alias in worker.aliases:
            alias_to_id[alias] = worker.worker_id

    # Normalize dependency references through alias table and validate graph edges
    deps_by_id: dict[str, tuple[str, ...]] = {}
    children: dict[str, list[str]] = defaultdict(list)
    in_degree: dict[str, int] = {}
    for sys_id, meta in nodes.items():
        raw_deps = meta["depends_on"]  # type: ignore[assignment]
        norm_deps: list[str] = []
        for dep in raw_deps:  # type: ignore[attr-defined]
            target = alias_to_id.get(dep, dep)
            if target not in nodes:
                raise ValueError(f"System {sys_id!r} references unknown dependency {dep!r}")
            if target == sys_id:
                raise CycleError(f"System {sys_id!r} cannot depend on itself")
            norm_deps.append(target)
            children[target].append(sys_id)
        deps_by_id[sys_id] = tuple(norm_deps)
        in_degree[sys_id] = len(norm_deps)

    # Topological sort + cycle check
    queue = sorted(sid for sid, deg in in_degree.items() if deg == 0)
    topo: list[str] = []
    while queue:
        cur = queue.pop(0)
        topo.append(cur)
        for ch in children.get(cur, ()):
            in_degree[ch] -= 1
            if in_degree[ch] == 0:
                queue.append(ch)
                queue.sort()

    if len(topo) != len(nodes):
        cyclic = sorted(sid for sid, deg in in_degree.items() if deg > 0)
        raise CycleError(f"Cycle detected in system dependency graph: {cyclic}")

    # Merge runtime overrides: system_toggles.json -> SCREENER_DISABLED_SYSTEMS
    resolved_toggles_path = toggles_path if toggles_path is not None else default_toggles_path()
    overrides = _read_toggles_file(resolved_toggles_path)
    env_raw = disabled_env if disabled_env is not None else os.environ.get("SCREENER_DISABLED_SYSTEMS")
    overrides.update(_parse_disabled_env(env_raw))

    effective_enabled: dict[str, tuple[bool, str | None]] = {}
    for sys_id, meta in nodes.items():
        effective_enabled[sys_id] = (bool(meta["enabled"]), meta["reason"])  # type: ignore[arg-type]

    for key, (en, rsn) in overrides.items():
        canon = alias_to_id.get(key)
        if canon is None or canon not in nodes:
            continue
        prev_en, prev_rsn = effective_enabled[canon]
        effective_enabled[canon] = (en, rsn if rsn is not None else (None if en else prev_rsn))

    resolved: dict[str, SystemState] = {}
    for sys_id in topo:
        meta = nodes[sys_id]
        display_name = str(meta["display_name"])
        report_group = str(meta["report_group"])
        serves_sections = meta["serves_sections"]  # type: ignore[assignment]
        kind = meta["kind"]  # type: ignore[assignment]
        deps = deps_by_id[sys_id]
        self_enabled, self_reason = effective_enabled[sys_id]

        if not self_enabled:
            reason_text = self_reason or "turned off by creator"
            resolved[sys_id] = SystemState(
                system_id=sys_id,
                kind=kind,
                display_name=display_name,
                report_group=report_group,
                serves_sections=serves_sections,  # type: ignore[arg-type]
                state="turned_off_manual",
                enabled=False,
                reason=reason_text,
                root_system_id=sys_id,
                root_display_name=display_name,
                root_reason=reason_text,
                depends_on=deps,
            )
            continue

        blocked_dep: SystemState | None = None
        for dep_id in deps:
            dep_state = resolved[dep_id]
            if not dep_state.enabled:
                blocked_dep = dep_state
                break

        if blocked_dep is not None:
            root_id = blocked_dep.root_system_id or blocked_dep.system_id
            root_name = blocked_dep.root_display_name or blocked_dep.display_name
            root_reason = blocked_dep.root_reason or blocked_dep.reason or "turned off by creator"
            resolved[sys_id] = SystemState(
                system_id=sys_id,
                kind=kind,
                display_name=display_name,
                report_group=report_group,
                serves_sections=serves_sections,  # type: ignore[arg-type]
                state="turned_off_cascade",
                enabled=False,
                reason=f"auto-paused: {root_name} is turned off ({root_reason})",
                root_system_id=root_id,
                root_display_name=root_name,
                root_reason=root_reason,
                depends_on=deps,
            )
            continue

        resolved[sys_id] = SystemState(
            system_id=sys_id,
            kind=kind,
            display_name=display_name,
            report_group=report_group,
            serves_sections=serves_sections,  # type: ignore[arg-type]
            state="active",
            enabled=True,
            reason=None,
            root_system_id=None,
            root_display_name=None,
            root_reason=None,
            depends_on=deps,
        )

    return resolved


def get_system_state(
    system_id: str,
    states: Mapping[str, SystemState] | None = None,
    *,
    workers: Iterable[WorkerSpec] = DEFAULT_WORKERS,
) -> SystemState | None:
    resolved = states if states is not None else resolve_system_states(workers=workers)
    if system_id in resolved:
        return resolved[system_id]
    for worker in workers:
        if system_id in worker.aliases:
            return resolved.get(worker.worker_id)
    return None


def topological_order(specs: Iterable[DatasetSpec] | None = None) -> tuple[DatasetSpec, ...]:
    reg = REGISTRY if specs is None else DatasetRegistry(specs)
    return reg.topological_order()


def dependents_of(
    dataset_id: str,
    specs: Iterable[DatasetSpec] | None = None,
    *,
    transitive: bool = True,
) -> list[str]:
    reg = REGISTRY if specs is None else DatasetRegistry(specs)
    return reg.dependents_of(dataset_id, transitive=transitive)
