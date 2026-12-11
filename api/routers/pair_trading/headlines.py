"""`/headlines` (Phase 05a Step F2; contracts REF 10, 11.1; CR-P05-4). Store reads only; no source call in a request.

`coin`, `long`, `short` are symbols of the Pair Trading list (the Screen's pattern): 422 when malformed, 404 when not
in an existing list; while the list itself is missing, 200 with the named state (R-6). `long` and `short` come
together (422 otherwise) and set each item's `pair_scope`. `since` is an ISO date or date-time (422 when
unreadable); default: the last 7 days. No prefix here: the section router holds it.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.pair_trading import coin_list
from api.analytics.pair_trading import headlines as headlines_analytics
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.headlines import HeadlinesResponse, Lane
from api.routers.pair_trading.screen import SYMBOL_PATTERN

router = APIRouter()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _since(raw: str | None) -> str | None:
    if raw is None:
        return None
    try:
        t = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=422, detail="since must be an ISO date or date-time") from None
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return headlines_analytics.iso(t)


@router.get("/headlines", response_model=HeadlinesResponse)
def headlines(coin: str | None = Query(None, pattern=SYMBOL_PATTERN),
              lane: Lane | None = None,
              since: str | None = None, hide_roundups: bool = False,
              long: str | None = Query(None, pattern=SYMBOL_PATTERN),
              short: str | None = Query(None, pattern=SYMBOL_PATTERN)) -> HeadlinesResponse:
    """Headlines per lane (exchange announcements, service status, official, publisher, protocol) as collected:
    title, time, link and the stated tag rule; an empty coin list carries its named state."""
    if (long is None) != (short is None):
        raise HTTPException(status_code=422, detail="long and short are given together")
    start = _since(since)
    now = _now()
    pu = universe_data.load(now.date())
    ids = {c.symbol: c.coin_id for c in pu.coins if c.coin_id}
    if coin_list.missing(pu) and (coin or long):
        return headlines_analytics.list_missing(now, coin=coin, lane=lane, since=start, hide_roundups=hide_roundups)

    def coin_id(symbol: str) -> str:
        if symbol not in ids:
            raise HTTPException(status_code=404, detail=f"{symbol} is not in the Pair Trading list")
        return ids[symbol]

    return headlines_analytics.headlines(
        now, total=len(ids), coin=(coin, coin_id(coin)) if coin else None, lane=lane, since=start,
        hide_roundups=hide_roundups, legs=(coin_id(long), coin_id(short)) if long and short else None)
