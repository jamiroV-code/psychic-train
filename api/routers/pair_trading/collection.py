"""`/collection` (Phase 02 Step G1; contracts REF 10). Store, ledger and heartbeat reads only; no provider call.

No prefix here: the section router in `__init__.py` holds `/api/pair-trading`.
"""
from __future__ import annotations

from fastapi import APIRouter

from api.analytics.pair_trading import collection as collection_analytics
from api.models.pair_trading.collection import CollectionResponse

router = APIRouter()


@router.get("/collection", response_model=CollectionResponse)
def collection() -> CollectionResponse:
    return collection_analytics.build_collection()
