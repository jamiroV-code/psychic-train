"""Read-only HTTP router for `/btc-war-room` (`/api/war-room`, Step F, F-3 PR 2)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from starlette.concurrency import run_in_threadpool

from api.analytics.war_room import cycles as war_room_cycles
from api.models.war_room import (
    FlowSeriesName,
    WarRoomConfigResponse,
    WarRoomCyclesResponse,
    WarRoomFlowsResponse,
)

router = APIRouter(prefix="/api/war-room", tags=["war-room"])


@router.get("/config", response_model=WarRoomConfigResponse)
async def get_config() -> WarRoomConfigResponse:
    return await run_in_threadpool(war_room_cycles.build_config)


@router.get("/cycles", response_model=WarRoomCyclesResponse)
async def get_cycles() -> WarRoomCyclesResponse:
    return await run_in_threadpool(war_room_cycles.build_cycles)


@router.get("/flows", response_model=WarRoomFlowsResponse)
async def get_flows(
    series: FlowSeriesName = Query(...),
    window: int = Query(..., ge=1, le=365),
) -> WarRoomFlowsResponse:
    allowed = war_room_cycles.FLOW_WINDOWS[series]
    if window not in allowed:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid-window",
                "message": f"window for {series} must be one of {list(allowed)}.",
            },
        )
    return await run_in_threadpool(war_room_cycles.build_flows, series, window)
