"""Declarative 14-source catalog for narrative attention (P0-1.5, B6, PL-1).

Pure module: stdlib and dataclasses only; no network, no I/O, no analytics imports.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceEntry:
    id: str
    kind: str
    early_eligible: bool
    late: bool
    stores: tuple[str, ...]
    impls: tuple[str, ...]
    fetch_side: str
    applicability: str
    breadth_kind: str | None
    in_v3: bool


CATALOG: tuple[SourceEntry, ...] = (
    # Seven v3 weighted sources in exact WEIGHTED_SOURCES order.
    SourceEntry(
        id="exchange_activity",
        kind="slot",
        early_eligible=False,
        late=False,
        stores=("exchange_volume", "coinbase_volume", "kraken_volume"),
        impls=(),
        fetch_side="github",
        applicability="always",
        breadth_kind=None,
        in_v3=True,
    ),
    SourceEntry(
        id="wikipedia",
        kind="series",
        early_eligible=False,
        late=True,
        stores=("wikipedia",),
        impls=(),
        fetch_side="github",
        applicability="always",
        breadth_kind=None,
        in_v3=True,
    ),
    SourceEntry(
        id="trends",
        kind="series",
        early_eligible=False,
        late=True,
        stores=("trends",),
        impls=(),
        fetch_side="github",
        applicability="always",
        breadth_kind=None,
        in_v3=True,
    ),
    SourceEntry(
        id="reddit",
        kind="voices",
        early_eligible=False,
        late=False,
        stores=("reddit", "reddit_web", "reddit_stream", "reddit_live_browser", "reddit_live_gql", "reddit_monid"),
        impls=("reddit", "reddit_web", "reddit_stream", "reddit_live_browser", "reddit_live_gql", "reddit_monid"),
        fetch_side="pc_side",
        applicability="always",
        breadth_kind="voices",
        in_v3=True,
    ),
    SourceEntry(
        id="xsearch",
        kind="voices",
        early_eligible=False,
        late=False,
        stores=("xsearch", "xsearch_web"),
        impls=("xsearch", "xsearch_web"),
        fetch_side="pc_side",
        applicability="always",
        breadth_kind="voices",
        in_v3=True,
    ),
    SourceEntry(
        id="github_dev",
        kind="series",
        early_eligible=True,
        late=False,
        stores=("github_dev",),
        impls=(),
        fetch_side="github",
        applicability="always",
        breadth_kind=None,
        in_v3=True,
    ),
    SourceEntry(
        id="defillama",
        kind="series",
        early_eligible=True,
        late=False,
        stores=("defillama",),
        impls=(),
        fetch_side="github",
        applicability="always",
        breadth_kind=None,
        in_v3=True,
    ),
    # Seven later-phase sources (PL-1).
    SourceEntry(
        id="telegram_channels",
        kind="voices",
        early_eligible=True,
        late=False,
        stores=("telegram_channels",),
        impls=(),
        fetch_side="pc_side",
        applicability="always",
        breadth_kind="voices",
        in_v3=False,
    ),
    SourceEntry(
        id="dex_activity",
        kind="market",
        early_eligible=True,
        late=False,
        stores=("dex_activity",),
        impls=(),
        fetch_side="pc_side",
        applicability="map:dex",
        breadth_kind="daily_count",
        in_v3=False,
    ),
    SourceEntry(
        id="perp_oi",
        kind="market",
        early_eligible=True,
        late=False,
        stores=("perp_oi_binance", "perp_oi_hyperliquid", "perp_oi_cex"),
        impls=(),
        fetch_side="pc_side",
        applicability="map:perp",
        breadth_kind=None,
        in_v3=False,
    ),
    SourceEntry(
        id="news_gov",
        kind="voices",
        early_eligible=True,
        late=False,
        stores=("news_gov",),
        impls=(),
        fetch_side="pc_side",
        applicability="always",
        breadth_kind="voices",
        in_v3=False,
    ),
    SourceEntry(
        id="youtube_channels",
        kind="voices",
        early_eligible=False,
        late=True,
        stores=("youtube_channels",),
        impls=(),
        fetch_side="pc_side",
        applicability="always",
        breadth_kind="voices",
        in_v3=False,
    ),
    SourceEntry(
        id="tiktok_rotated",
        kind="voices",
        early_eligible=False,
        late=True,
        stores=("tiktok_rotated",),
        impls=(),
        fetch_side="pc_side",
        applicability="always",
        breadth_kind="voices",
        in_v3=False,
    ),
    SourceEntry(
        id="farcaster",
        kind="voices",
        early_eligible=True,
        late=False,
        stores=("farcaster",),
        impls=(),
        fetch_side="pc_side",
        applicability="always",
        breadth_kind="voices",
        in_v3=False,
    ),
)

_BY_ID: dict[str, SourceEntry] = {entry.id: entry for entry in CATALOG}

KNOWN_SOURCES: tuple[str, ...] = tuple(entry.id for entry in CATALOG)
V3_SOURCES: tuple[str, ...] = tuple(entry.id for entry in CATALOG if entry.in_v3)
EARLY_ELIGIBLE: tuple[str, ...] = tuple(entry.id for entry in CATALOG if entry.early_eligible)
LATE_SOURCES: tuple[str, ...] = tuple(entry.id for entry in CATALOG if entry.late)
CONTEXT_STORES: dict[str, tuple[str, ...]] = {
    "perp_oi": (
        "funding_binance",
        "funding_hyperliquid",
        "hl_volume_ctx",
        "taker_ratio_binance",
        "long_short_ratio_binance",
    ),
    "dex_activity": (),
}


def by_id(source_id: str) -> SourceEntry:
    return _BY_ID[source_id]


def default_fetch_side() -> dict[str, str]:
    return {entry.id: entry.fetch_side for entry in CATALOG if entry.in_v3}


def source_impls_default() -> dict[str, tuple[str, ...]]:
    return {entry.id: entry.impls for entry in CATALOG if entry.impls}
