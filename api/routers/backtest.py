"""`/api/backtest`: the campaigns, what was tried, and the proof. No route sorts or filters by a number of the test (H14)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, TypeVar

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool

from api.analytics import backtest_desk as desk
from api.models.backtest import Asked, CampaignDetail, Desk, NewCampaign, ProveAsk, RunAsk, TrialDetail
from api.write_guard import bounded_body, check_origin, require_json

router = APIRouter(prefix="/api/backtest", tags=["research"])
T = TypeVar("T")
MOST_BYTES = 2 * 1024 ** 2


def _or_error(ask: Callable[[], T]) -> T:
    try:
        return ask()
    except desk.Refused as e:
        raise HTTPException(e.status, detail={"code": e.code, "message": e.message}) from e


def _writes(request: Request) -> None:
    check_origin(request)
    require_json(request)


@router.get("")
def get_desk() -> Desk:
    return desk.desk()


@router.get("/campaigns/{campaign_id}")
def get_campaign(campaign_id: str) -> CampaignDetail:
    return _or_error(lambda: desk.campaign(campaign_id))


@router.get("/trials/{trial_id}")
def get_trial(trial_id: str, series: Annotated[list[str], Query(max_length=8)] = []) -> TrialDetail:  # noqa: B006
    return _or_error(lambda: desk.trial(trial_id, series))


@router.post("/campaigns", dependencies=[Depends(_writes)])
async def post_campaign(request: Request) -> NewCampaign:
    raw = await bounded_body(request, MOST_BYTES, "campaign-too-large", "A campaign is at most 2 MB.")
    return await run_in_threadpool(_or_error, lambda: desk.register(raw))


@router.post("/campaigns/{campaign_id}/run", dependencies=[Depends(_writes)])
def post_run(campaign_id: str, ask: RunAsk) -> Asked:
    return _or_error(lambda: desk.run(campaign_id, ask))


@router.post("/campaigns/{campaign_id}/prove", dependencies=[Depends(_writes)])
def post_prove(campaign_id: str, ask: ProveAsk) -> Asked:
    return _or_error(lambda: desk.prove(campaign_id, ask))


@router.post("/jobs/{job_id}/cancel", dependencies=[Depends(_writes)])
def post_cancel(job_id: str) -> Asked:
    return _or_error(lambda: desk.cancel(job_id))
