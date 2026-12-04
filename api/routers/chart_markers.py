"""Bounded exact-time marker resource; independent of market/layout lifecycle."""
from __future__ import annotations

import json
import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from api.data import chart_markers as store
from api.models.chart_markers import ChartMarkerCollection, ChartMarkerCreate

router = APIRouter(prefix="/api/chart-markers", tags=["chart-markers"])
MAX_BODY_BYTES = 4096


def _error(exc: store.MarkerError) -> HTTPException:
    detail = {"code": exc.code, "message": str(exc)}
    if exc.current is not None:
        detail["current"] = exc.current.model_dump()
    if exc.choices is not None:
        detail["choices"] = exc.choices
    return HTTPException(status_code=exc.status, detail=detail)


async def _bounded_body(request: Request) -> bytes:
    chunks = bytearray()
    async for chunk in request.stream():
        if len(chunks) + len(chunk) > MAX_BODY_BYTES:
            raise HTTPException(413, detail={"code": "body-too-large", "message": "Marker request exceeds 4096 UTF-8 bytes."})
        chunks.extend(chunk)
    return bytes(chunks)


@router.get("", response_model=ChartMarkerCollection)
def get_chart_markers() -> ChartMarkerCollection:
    try:
        return store.read_chart_markers()
    except store.MarkerError as exc:
        raise _error(exc) from exc


@router.post("", response_model=ChartMarkerCollection)
async def create_chart_marker(request: Request) -> ChartMarkerCollection:
    raw = await _bounded_body(request)
    try:
        # Decode UTF-8 explicitly: json.loads(bytes) would also accept UTF-16.
        body = ChartMarkerCreate.model_validate(json.loads(raw.decode("utf-8")))
    except ValidationError as exc:
        raise HTTPException(422, detail=jsonable_encoder(exc.errors(include_context=False, include_input=False))) from exc
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise HTTPException(422, detail={"code": "validation-error", "message": "Expected a valid UTF-8 JSON marker object."}) from exc
    try:
        return await run_in_threadpool(store.create_chart_marker, body)
    except store.MarkerError as exc:
        raise _error(exc) from exc


@router.delete("/{marker_id}", response_model=ChartMarkerCollection)
async def remove_chart_marker(marker_id: str, request: Request) -> ChartMarkerCollection:
    await _bounded_body(request)
    revisions = request.query_params.getlist("revision")
    if len(revisions) != 1 or not re.fullmatch(r"0|[1-9][0-9]{0,15}", revisions[0]) or int(revisions[0]) > 9007199254740991:
        raise HTTPException(422, detail={"code": "validation-error", "message": "revision must be a canonical nonnegative safe decimal integer."})
    try:
        return await run_in_threadpool(store.remove_chart_marker, marker_id, int(revisions[0]))
    except store.MarkerError as exc:
        raise _error(exc) from exc

