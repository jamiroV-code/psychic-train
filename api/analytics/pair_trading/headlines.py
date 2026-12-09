"""Headline analytics (Phase 05a Step F; contracts REF 11.1, 11.3, 11.4; CR-P05-4).

Pure readers over `headline_store`; no source is called. `classify_announcement` is the collection-time rule
(design decisions 8-9): the venue's own category key gives the event type (unmapped: `other`); an announcement is
`market-wide` when its category is venue-wide or it names two or more coins.
"""
from __future__ import annotations

from api.data.pair_trading import announcements_bybit


def classify_announcement(category: str | None, coin_ids: list[str]) -> tuple[str, str]:
    """-> (event_type, scope)."""
    wide = announcements_bybit.venue_wide(category) or len(set(coin_ids)) >= 2
    return announcements_bybit.event_type(category), "market-wide" if wide else "coin"
