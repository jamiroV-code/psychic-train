"""GET /api/refresh/status, POST /api/refresh/now (T35 / S8).

The status endpoint reports the background refresh worker's state, and
`disabled_reason` when it is not running. `POST /now` only wakes the worker
(202); it never fetches inside the request, and at most one run is pending.
With the worker off it answers 503 `worker-not-running` rather than a false
202.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response

from api.data import freshness_supervisor, refresh_worker
from api.routers.freshness import attach_freshness_headers, enforce_legacy_retry_guards

router = APIRouter(prefix="/api/refresh", tags=["refresh"])


@router.get("/status")
def get_status() -> dict:
    return refresh_worker.status()


@router.post("/now", status_code=202)
def post_refresh_now(response: Response) -> dict:
    sup = freshness_supervisor.current_supervisor()
    enforce_legacy_retry_guards("screener_ohlcv", consume_cooldown=(sup is not None and sup.running))
    worker = refresh_worker.current_worker()
    if worker is None or not worker.running:
        raise HTTPException(status_code=503, detail="worker-not-running")
    queued = worker.request_now()
    attach_freshness_headers(response, enqueue=False)
    if sup is not None and sup.running:
        response.headers["X-Freshness-In-Flight"] = "true"
    return {"accepted": True, "already_pending": not queued}
