"""Perp history reads and explicitly confirmed, local-only model decisions."""
from __future__ import annotations
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from api.analytics.perp import handover, pending, registry, series
from api.data.perp import confirmation_log, daily_store, snapshot_scan
from api.models.perp import (
    PerpDecisionRequest, PerpHandoverResponse, PerpHistoryEntry, PerpMarkersResponse,
    PerpModelsResponse, PerpMutationResponse, PerpSeriesResponse, PerpVersionRequest,
)

router = APIRouter(prefix="/api/perp", tags=["perp"])


def _query(request: Request, allowed: frozenset[str]) -> None:
    params = request.query_params
    if (
        any(key not in allowed for key in params.keys())
        or any(len(params.getlist(key)) > 1 for key in allowed)
    ):
        raise HTTPException(status_code=422, detail="perp_invalid_query")


@router.get("/series", response_model=PerpSeriesResponse)
def get_series(
    request: Request,
    symbol: str | None = Query(None),
    start: str | None = Query(None),
    end: str | None = Query(None),
) -> PerpSeriesResponse:
    _query(request, frozenset({"symbol", "start", "end"}))
    try:
        return series.build_series_response(symbol, start, end)
    except series.ScanBusyError as exc:
        raise HTTPException(status_code=503, detail="perp_scan_busy") from exc
    except (daily_store.StoreIntegrityError, snapshot_scan.StoreIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="perp_store_unavailable") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="perp_invalid_query") from exc


@router.get("/markers", response_model=PerpMarkersResponse)
def get_markers(
    request: Request,
    symbol: str | None = Query(None),
    venue: str | None = Query(None),
    series_id: str | None = Query(None),
    rule: str | None = Query(None),
    start: str | None = Query(None),
    end: str | None = Query(None),
) -> PerpMarkersResponse:
    _query(request, frozenset({"symbol", "venue", "series_id", "rule", "start", "end"}))
    try:
        return series.build_markers_response(symbol, venue, series_id, rule, start, end)
    except series.ScanBusyError as exc:
        raise HTTPException(status_code=503, detail="perp_scan_busy") from exc
    except (daily_store.StoreIntegrityError, snapshot_scan.StoreIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="perp_store_unavailable") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="perp_invalid_query") from exc


@contextmanager
def _plumbing_errors():
    try:
        yield
    except pending.UnknownModel as exc:
        raise HTTPException(status_code=404, detail="perp_unknown_model") from exc
    except pending.DecisionMismatch as exc:
        raise HTTPException(status_code=409, detail="perp_suggestion_changed") from exc
    except confirmation_log.LogUnreadableError as exc:
        raise HTTPException(status_code=409, detail="perp_history_unreadable") from exc
    except confirmation_log.LogLockError as exc:
        raise HTTPException(status_code=503, detail="lock-left-behind") from exc
    except confirmation_log.LogWriteError as exc:
        raise HTTPException(status_code=503, detail="perp_history_unavailable") from exc
    except registry.RegistryError as exc:
        raise HTTPException(status_code=503, detail="perp_models_unavailable") from exc
    except (daily_store.StoreIntegrityError, snapshot_scan.StoreIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="perp_store_unavailable") from exc
    except series.ScanBusyError as exc:
        raise HTTPException(status_code=503, detail="perp_scan_busy") from exc


def _require_json(request: Request) -> None:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail="perp_json_required")
    _query(request, frozenset())


@router.get("/models", response_model=PerpModelsResponse)
def get_models(request: Request) -> PerpModelsResponse:
    _query(request, frozenset())
    with _plumbing_errors():
        return pending.build_models_response()


@router.get("/history", response_model=list[PerpHistoryEntry])
def get_history(request: Request) -> list[PerpHistoryEntry]:
    _query(request, frozenset())
    with _plumbing_errors():
        history = confirmation_log.read()
        if history.status == "unreadable":
            raise HTTPException(status_code=409, detail="perp_history_unreadable")
        return [
            PerpHistoryEntry(**{key: record.get(key) for key in PerpHistoryEntry.model_fields})
            for record in reversed(history.records)
        ]


@router.get("/handover", response_model=PerpHandoverResponse)
def get_handover(request: Request) -> dict:
    _query(request, frozenset())
    with _plumbing_errors():
        return handover.build_handover()


def _decision(model_id: str, event: str, payload: dict[str, str]) -> PerpMutationResponse:
    with _plumbing_errors():
        # Reject malformed dates before any log or store path is constructed.
        if "data_day" in payload:
            try:
                daily_store.parse_day(payload["data_day"])
            except ValueError as exc:
                raise HTTPException(status_code=422, detail="perp_invalid_data_day") from exc
        result = pending.apply_decision(model_id, event, payload)
        return PerpMutationResponse(appended=result.appended)


@router.post("/models/{model_id}/confirm", response_model=PerpMutationResponse,
             dependencies=[Depends(_require_json)])
def confirm(model_id: str, body: PerpDecisionRequest) -> PerpMutationResponse:
    return _decision(model_id, "confirm", body.model_dump())


@router.post("/models/{model_id}/reject", response_model=PerpMutationResponse,
             dependencies=[Depends(_require_json)])
def reject(model_id: str, body: PerpDecisionRequest) -> PerpMutationResponse:
    return _decision(model_id, "reject", body.model_dump())


@router.post("/models/{model_id}/approve", response_model=PerpMutationResponse,
             dependencies=[Depends(_require_json)])
def approve(model_id: str, body: PerpVersionRequest) -> PerpMutationResponse:
    return _decision(model_id, "approve", body.model_dump())


@router.post("/models/{model_id}/withdraw", response_model=PerpMutationResponse,
             dependencies=[Depends(_require_json)])
def withdraw(model_id: str, body: PerpVersionRequest) -> PerpMutationResponse:
    return _decision(model_id, "withdraw", body.model_dump())
