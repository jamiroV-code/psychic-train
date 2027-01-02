"""Guards of routes that write: who may ask, in what form, and how much."""
from __future__ import annotations

import os

from fastapi import HTTPException, Request

_DEFAULT_CORS_ORIGINS = "http://localhost:3000"


def _allowed_origins() -> list[str]:
    raw = os.environ.get("SCREENER_CORS_ORIGINS")
    value = _DEFAULT_CORS_ORIGINS if raw is None else raw
    return [origin.strip() for origin in value.split(",") if origin.strip()]


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin not in _allowed_origins():
        raise HTTPException(
            status_code=403,
            detail={"code": "forbidden-origin", "message": "Cross-origin write refused."},
        )


def media_type(request: Request) -> str:
    raw = request.headers.get("content-type") or ""
    return raw.split(";", 1)[0].strip().lower()


def require_json(request: Request) -> None:
    if media_type(request) != "application/json":
        raise HTTPException(
            status_code=415,
            detail={
                "code": "unsupported-media-type",
                "message": "Expected Content-Type: application/json.",
            },
        )


async def bounded_body(request: Request, max_bytes: int, code: str, message: str) -> bytes:
    cl = request.headers.get("content-length")
    if cl is not None and cl.strip().isdigit() and int(cl.strip()) > max_bytes:
        raise HTTPException(status_code=413, detail={"code": code, "message": message})
    chunks = bytearray()
    async for chunk in request.stream():
        if len(chunks) + len(chunk) > max_bytes:
            raise HTTPException(status_code=413, detail={"code": code, "message": message})
        chunks.extend(chunk)
    return bytes(chunks)
