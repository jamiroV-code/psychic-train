"""Declarative dataset registry and cycle-checked DAG topology."""
from __future__ import annotations

import heapq
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable, Literal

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
})

RecoveryMode = Literal["backfillable", "forward_only", "derived", "observe_only"]
CalendarProfile = Literal["crypto_24x7", "xnys_cash", "macro_lag_2bd", "daily_utc_window"]


class CycleError(ValueError):
    """Raised when dataset upstream dependencies form a cycle."""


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

    def __post_init__(self) -> None:
        if not DATASET_ID_RE.fullmatch(self.dataset_id):
            raise ValueError(f"Invalid dataset_id {self.dataset_id!r}; must match ^[a-z0-9_]+$")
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
    ),
)

REGISTRY = DatasetRegistry(DEFAULT_SPECS)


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
