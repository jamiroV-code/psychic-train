"""HTTP router for Step F slice F-2 drawings, observations, and pictures (`/api/observations`).

All state lives under `<SCREENER_DATA_ROOT>/observations/` via `api.data.observations_store`.
Every write enforces:
- Origin allowlist check (`SCREENER_CORS_ORIGINS`, 403 `forbidden-origin` on cross-origin writes).
- Strict `Content-Type` check (`application/json` for JSON writes; `image/png|image/jpeg|image/webp`
  for raw picture uploads; 415 otherwise), forcing CORS preflight in browsers.
- Bounded streamed body reads (`MAX_JSON_BYTES = 32 KiB`, `MAX_PICTURE_BYTES = 8 MiB`, 413 on overflow).
- Optimistic-concurrency `revision` CAS (409 `revision-conflict` with `current` state).
"""
from __future__ import annotations

import json
import re
from typing import Any, TypeVar

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool

from api.data import observations_store as store
from api.models.observations import (
    DrawingCreate,
    DrawingRecord,
    DrawingUpdate,
    ObservationCreate,
    ObservationKind,
    ObservationPillar,
    ObservationRecord,
    ObservationsResponse,
    ObservationUpdate,
    StudyResponse,
    StudySummary,
)

from api.write_guard import bounded_body, check_origin, media_type, require_json

router = APIRouter(prefix="/api/observations", tags=["observations"])

MAX_JSON_BYTES = 32 * 1024
MAX_PICTURE_BYTES = store.MAX_PICTURE_BYTES
_ALLOWED_PICTURE_MIMES = frozenset({"image/png", "image/jpeg", "image/webp"})
_SAFE_REV_RE = re.compile(r"0|[1-9][0-9]{0,15}")
_MAX_SAFE_INT = 9007199254740991

_ModelT = TypeVar("_ModelT", bound=BaseModel)


class DrawingMutationResponse(BaseModel):
    drawing: DrawingRecord
    study: StudyResponse


class ObservationMutationResponse(BaseModel):
    observation: ObservationRecord
    observations: ObservationsResponse


def _require_picture_content_type(request: Request) -> str:
    mt = media_type(request)
    if mt not in _ALLOWED_PICTURE_MIMES:
        raise HTTPException(
            status_code=415,
            detail={
                "code": "unsupported-media-type",
                "message": "Expected Content-Type: image/png, image/jpeg, or image/webp.",
            },
        )
    return mt


async def _parse_json_model(request: Request, model_cls: type[_ModelT]) -> _ModelT:
    check_origin(request)
    require_json(request)
    raw = await bounded_body(
        request,
        MAX_JSON_BYTES,
        "body-too-large",
        f"Request exceeds {MAX_JSON_BYTES} UTF-8 bytes.",
    )
    try:
        # Decode UTF-8 explicitly: json.loads(bytes) would also accept UTF-16.
        parsed = json.loads(raw.decode("utf-8"))
        return model_cls.model_validate(parsed)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=jsonable_encoder(exc.errors(include_context=False, include_input=False)),
        ) from exc
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "validation-error", "message": "Expected a valid UTF-8 JSON object."},
        ) from exc


def _parse_revision_param(request: Request) -> int:
    revisions = request.query_params.getlist("revision")
    if (
        len(revisions) != 1
        or not _SAFE_REV_RE.fullmatch(revisions[0])
        or int(revisions[0]) > _MAX_SAFE_INT
    ):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "validation-error",
                "message": "revision must be a canonical nonnegative safe decimal integer.",
            },
        )
    return int(revisions[0])


def _error(exc: store.ObservationsError) -> HTTPException:
    detail: dict[str, Any] = {"code": exc.code, "message": exc.message}
    if exc.current is not None:
        detail["current"] = (
            exc.current.model_dump() if hasattr(exc.current, "model_dump") else exc.current
        )
    return HTTPException(status_code=exc.status_code, detail=detail)


# ---------------------------------------------------------------------------
# Drawing studies
# ---------------------------------------------------------------------------


@router.get("/studies", response_model=list[StudySummary])
async def list_studies() -> list[StudySummary]:
    try:
        return await run_in_threadpool(store.list_studies)
    except store.ObservationsError as exc:
        raise _error(exc) from exc


@router.get("/studies/{study}", response_model=StudyResponse)
async def get_study(
    study: str,
    include_history: bool = Query(default=False),
) -> StudyResponse:
    try:
        return await run_in_threadpool(store.get_study, study, include_history=include_history)
    except store.ObservationsError as exc:
        raise _error(exc) from exc


@router.post("/studies/{study}/drawings", response_model=DrawingMutationResponse)
async def create_drawing(study: str, request: Request) -> DrawingMutationResponse:
    body = await _parse_json_model(request, DrawingCreate)
    try:
        rec, state = await run_in_threadpool(store.create_drawing, study, body)
        return DrawingMutationResponse(drawing=rec, study=state)
    except store.ObservationsError as exc:
        raise _error(exc) from exc


@router.put("/studies/{study}/drawings/{drawing_id}", response_model=DrawingMutationResponse)
async def update_drawing(
    study: str,
    drawing_id: str,
    request: Request,
) -> DrawingMutationResponse:
    body = await _parse_json_model(request, DrawingUpdate)
    try:
        rec, state = await run_in_threadpool(store.update_drawing, study, drawing_id, body)
        return DrawingMutationResponse(drawing=rec, study=state)
    except store.ObservationsError as exc:
        raise _error(exc) from exc


@router.delete("/studies/{study}/drawings/{drawing_id}", response_model=DrawingMutationResponse)
async def delete_drawing(
    study: str,
    drawing_id: str,
    request: Request,
) -> DrawingMutationResponse:
    check_origin(request)
    await bounded_body(
        request,
        MAX_JSON_BYTES,
        "body-too-large",
        f"Request exceeds {MAX_JSON_BYTES} UTF-8 bytes.",
    )
    revision = _parse_revision_param(request)
    try:
        rec, state = await run_in_threadpool(store.delete_drawing, study, drawing_id, revision)
        return DrawingMutationResponse(drawing=rec, study=state)
    except store.ObservationsError as exc:
        raise _error(exc) from exc


# ---------------------------------------------------------------------------
# Pictures & observations notebook
# ---------------------------------------------------------------------------


@router.get("/pictures/{observation_id}")
async def get_picture(observation_id: str) -> Response:
    try:
        raw, mime = await run_in_threadpool(store.read_picture, observation_id)
    except store.ObservationsError as exc:
        raise _error(exc) from exc
    return Response(
        content=raw,
        media_type=mime,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "inline",
        },
    )


@router.get("", response_model=ObservationsResponse)
async def list_observations(
    pillar: ObservationPillar | None = Query(default=None),
    kind: ObservationKind | None = Query(default=None),
) -> ObservationsResponse:
    try:
        return await run_in_threadpool(store.list_observations, pillar=pillar, kind=kind)
    except store.ObservationsError as exc:
        raise _error(exc) from exc


@router.post("", response_model=ObservationMutationResponse)
async def create_observation(request: Request) -> ObservationMutationResponse:
    body = await _parse_json_model(request, ObservationCreate)
    try:
        rec, state = await run_in_threadpool(store.create_observation, body)
        return ObservationMutationResponse(observation=rec, observations=state)
    except store.ObservationsError as exc:
        raise _error(exc) from exc


@router.put("/{observation_id}", response_model=ObservationMutationResponse)
async def update_observation(observation_id: str, request: Request) -> ObservationMutationResponse:
    body = await _parse_json_model(request, ObservationUpdate)
    try:
        rec, state = await run_in_threadpool(store.update_observation, observation_id, body)
        return ObservationMutationResponse(observation=rec, observations=state)
    except store.ObservationsError as exc:
        raise _error(exc) from exc


@router.put("/{observation_id}/picture", response_model=ObservationMutationResponse)
async def upload_picture(observation_id: str, request: Request) -> ObservationMutationResponse:
    check_origin(request)
    _require_picture_content_type(request)
    revision = _parse_revision_param(request)
    raw = await bounded_body(
        request,
        MAX_PICTURE_BYTES,
        "picture-too-large",
        f"Picture exceeds {MAX_PICTURE_BYTES} bytes.",
    )
    try:
        rec, state = await run_in_threadpool(store.attach_picture, observation_id, revision, raw)
        return ObservationMutationResponse(observation=rec, observations=state)
    except store.ObservationsError as exc:
        raise _error(exc) from exc


@router.delete("/{observation_id}", response_model=ObservationMutationResponse)
async def delete_observation(observation_id: str, request: Request) -> ObservationMutationResponse:
    check_origin(request)
    await bounded_body(
        request,
        MAX_JSON_BYTES,
        "body-too-large",
        f"Request exceeds {MAX_JSON_BYTES} UTF-8 bytes.",
    )
    revision = _parse_revision_param(request)
    try:
        rec, state = await run_in_threadpool(store.delete_observation, observation_id, revision)
        return ObservationMutationResponse(observation=rec, observations=state)
    except store.ObservationsError as exc:
        raise _error(exc) from exc
