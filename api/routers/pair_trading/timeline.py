"""`/timeline` and `/evidence` (Phase 07; contracts REF 10 row 07, 11.4; CR-P07-1). Store reads only; no provider
call in a request.

`long`/`short` are symbols of the Pair Trading list (422 malformed, 404 not in an existing list; while the list itself
is missing 200 with the named state, R-6), given together and different (422 otherwise); optional on `/timeline` (no
pinned rows), required on `/evidence`. `start`/`end` are ISO dates given together (default: the stated default
range), `end` after `start`, at most `timeline.MAX_DAYS` days.
`kinds` is a comma list of `EventRecord` kinds (422 on an unknown kind); `narr` a comma list of narrative ids (422
on an unknown id). No prefix here: the section router holds it.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from api.analytics.pair_trading import evidence as evidence_analytics
from api.analytics.pair_trading import timeline as timeline_analytics
from api.analytics.pair_trading.anchors import AnchorError
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.timeline import EVENT_KINDS, EvidenceResponse, TimelineResponse
from api.routers.pair_trading.screen import SYMBOL_PATTERN

router = APIRouter()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _list(raw: str | None) -> list[str]:
    return list(dict.fromkeys(x for x in (raw or "").split(",") if x))


def _legs(pu: universe_data.PairUniverse, long: str | None, short: str | None) -> tuple[str | None, str | None]:
    if (long is None) != (short is None):
        raise HTTPException(status_code=422, detail="long and short are given together")
    if long is None:
        return None, None
    if long == short:
        raise HTTPException(status_code=422, detail="long and short must be different coins")
    if not pu.coins:                    # the list itself is missing: no pinned rows, the status rows name it (R-6)
        return None, None
    ids = {c.symbol: c.coin_id for c in pu.coins if c.coin_id}
    for s in (long, short):
        if s not in ids:
            raise HTTPException(status_code=404, detail=f"{s} is not in the Pair Trading list")
    return ids[long], ids[short]


def _range(start: str | None, end: str | None, now: datetime) -> tuple[str, str, bool]:
    if start is None and end is None:
        return (*timeline_analytics.default_range(now), True)
    if start is None or end is None:
        raise HTTPException(status_code=422, detail="start and end are given together")
    try:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        raise HTTPException(status_code=422, detail="start and end must be ISO dates") from None
    if b <= a:
        raise HTTPException(status_code=422, detail="end must be after start")
    if (b - a).days > timeline_analytics.MAX_DAYS:
        raise HTTPException(status_code=422, detail=f"the range is at most {timeline_analytics.MAX_DAYS} days")
    return a.isoformat(), b.isoformat(), False


@router.get("/timeline", response_model=TimelineResponse)
def timeline(start: str | None = Query(None, max_length=10), end: str | None = Query(None, max_length=10),
             long: str | None = Query(None, pattern=SYMBOL_PATTERN),
             short: str | None = Query(None, pattern=SYMBOL_PATTERN),
             narr: str | None = Query(None, max_length=2000),
             kinds: str | None = Query(None, max_length=200)) -> TimelineResponse:
    """Dated events of the coins on one time axis (unlocks, listings, delistings, governance votes, market-wide
    notices) with per-kind coverage, the three counts and the Phase 08 conditions figures as context."""
    now = _now()
    pu = universe_data.load(now.date())
    long_id, short_id = _legs(pu, long, short)
    s, e, default = _range(start, end, now)
    wanted = _list(kinds) or None
    unknown = [k for k in wanted or [] if k not in EVENT_KINDS]
    if unknown:
        raise HTTPException(status_code=422, detail=f"unknown kind: {', '.join(unknown)}")
    try:
        return timeline_analytics.compose(s, e, long_id, short_id, _list(narr), wanted, now=now, universe=pu,
                                          range_default=default)
    except AnchorError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/evidence", response_model=EvidenceResponse)
def evidence(long: str = Query(..., pattern=SYMBOL_PATTERN),
             short: str = Query(..., pattern=SYMBOL_PATTERN)) -> EvidenceResponse:
    """Per leg: next unlocks, tagged headlines, other supply evidence, narrative and dated events, each with its
    source and date or a stated reason when empty."""
    now = _now()
    pu = universe_data.load(now.date())
    long_id, short_id = _legs(pu, long, short)
    if long_id is None:
        return evidence_analytics.list_missing(long, short, now=now)
    return evidence_analytics.leg_evidence(long_id, short_id, now=now, universe=pu)
