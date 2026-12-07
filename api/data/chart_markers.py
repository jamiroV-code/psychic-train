"""Irreplaceable marker state: fail closed, process-local CAS, atomic replacement.

SCREENER_CHART_MARKERS_PATH is resolved on every call, otherwise chart_markers.json
lives beside the resolved watchlist. Back up this file; it is not a cache. There
is no recovery/reset/migration of unknown versions, and no multi-process lock.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from api.data import cache, watchlist
from api.models.chart_markers import ChartMarker, ChartMarkerCollection, ChartMarkerCreate, ChartMarkerFile

_LOCK = threading.Lock()


class MarkerError(Exception):
    def __init__(self, code: str, message: str, status: int = 422, *, current: ChartMarkerCollection | None = None, choices: list[dict] | None = None):
        super().__init__(message)
        self.code, self.status, self.current, self.choices = code, status, current, choices


def _resolve(path: Path | None) -> Path:
    if path is not None:
        return path
    configured = os.environ.get("SCREENER_CHART_MARKERS_PATH")
    if configured:
        return Path(configured)
    return watchlist._resolve(None).with_name("chart_markers.json")


def _storage_error() -> MarkerError:
    return MarkerError("storage-unavailable", "Marker storage is unavailable; retained state was not reset.", 503)


def _read(path: Path) -> ChartMarkerCollection:
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        # Only absence is empty authority; a dangling symlink is not absence.
        if path.is_symlink():
            raise _storage_error()
        return ChartMarkerCollection(revision=0, markers=[])
    except OSError as exc:
        raise _storage_error() from exc
    try:
        stored = ChartMarkerFile.model_validate(json.loads(raw))
        return ChartMarkerCollection(revision=stored.revision, markers=stored.markers)
    except (ValueError, UnicodeError, ValidationError) as exc:
        raise _storage_error() from exc


def read_chart_markers(path: Path | None = None) -> ChartMarkerCollection:
    with _LOCK:
        return _read(_resolve(path))


def _timestamp(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def resolve_timestamp(body: ChartMarkerCreate) -> str:
    wall = datetime.fromisoformat(body.wall_time)
    try:
        zone = ZoneInfo(body.zone)
        choices = []
        for fold in (0, 1):
            local = wall.replace(tzinfo=zone, fold=fold)
            utc = local.astimezone(timezone.utc)
            back = utc.astimezone(zone)
            if back.replace(tzinfo=None) == wall and back.fold == fold:
                choices.append({"fold": fold, "offset_minutes": int(local.utcoffset().total_seconds() // 60), "timestamp": _timestamp(utc)})
    except (ValueError, OverflowError) as exc:
        raise MarkerError("invalid-local-time", "Time is outside the supported calendar range.") from exc
    if not choices:
        raise MarkerError("nonexistent-local-time", "This local time does not exist in the selected zone.")
    if body.fold is None and len(choices) > 1:
        raise MarkerError("ambiguous-local-time", "Choose an explicit occurrence of this local time.", choices=choices)
    if body.fold is not None:
        for choice in choices:
            if choice["fold"] == body.fold:
                return choice["timestamp"]
        raise MarkerError("invalid-fold", "The selected occurrence is not valid for this time.", choices=choices)
    return choices[0]["timestamp"]


def _check_revision(revision: int, current: ChartMarkerCollection) -> None:
    if type(revision) is not int or revision < 0 or revision > 9007199254740991:
        raise MarkerError("validation-error", "revision must be a nonnegative safe integer")
    if revision != current.revision:
        raise MarkerError("revision-conflict", "Markers changed elsewhere; review current state before resubmitting.", 409, current=current)
    if revision == 9007199254740991:
        raise _storage_error()


def _replace(path: Path, authority: ChartMarkerCollection) -> None:
    # Only this operation's unique temporary is disposable; authority is never
    # removed or recovered from another file.
    temporary: str | None = None
    try:
        payload = json.dumps({"version": 1, **authority.model_dump()}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        with tempfile.NamedTemporaryFile(mode="wb", prefix=f".{path.name}.", suffix=".tmp", dir=path.parent, delete=False) as stream:
            temporary = stream.name
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        cache._replace_atomic(temporary, path)
        temporary = None
    except (OSError, UnicodeError) as exc:
        raise _storage_error() from exc
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                # Replacement already consumed it, or cleanup itself failed.
                # Neither case permits touching the authoritative file.
                pass


def create_chart_marker(body: ChartMarkerCreate, path: Path | None = None) -> ChartMarkerCollection:
    with _LOCK:
        target = _resolve(path)
        current = _read(target)
        _check_revision(body.revision, current)
        if len(current.markers) >= 128:
            raise MarkerError("marker-limit", "Remove a marker before adding another (128 maximum).", 409)
        marker = ChartMarker(id=str(uuid4()), timestamp=resolve_timestamp(body), label=body.label)
        updated = ChartMarkerCollection(revision=current.revision + 1, markers=[*current.markers, marker])
        _replace(target, updated)
        return updated


def remove_chart_marker(marker_id: str, revision: int, path: Path | None = None) -> ChartMarkerCollection:
    with _LOCK:
        target = _resolve(path)
        current = _read(target)
        _check_revision(revision, current)
        if not any(marker.id == marker_id for marker in current.markers):
            raise MarkerError("marker-not-found", "Marker not found.", 404)
        updated = ChartMarkerCollection(revision=current.revision + 1, markers=[marker for marker in current.markers if marker.id != marker_id])
        _replace(target, updated)
        return updated

