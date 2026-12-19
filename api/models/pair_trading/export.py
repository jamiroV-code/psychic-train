"""The export manifest (Timetable v2 frozen 5.6; UI spec 8.6): the `manifest.json` every export zip carries. The writer
validates each manifest against this model, and the no-verdict gate walks it (UI-53)."""
from __future__ import annotations

from pydantic import BaseModel


class ExportColumn(BaseModel):
    name: str
    type: str
    unit: str | None
    meaning: str


class ExportManifest(BaseModel):
    view: str | None = None              # section exports only (UI 8.6); absent on `/timeline/export`
    schema_version: int
    format: str
    query: dict
    code_version: str
    input_fingerprints: dict
    generated_at: str
    row_counts: dict[str, int]
    files: dict[str, str]                # file name -> SHA-256
    content_sha256: str
    columns: dict[str, list[ExportColumn]]
    attribution: list[str]
    align_by: str | None
    orient: str | None
    z_fit: str | None
    study_preset: str | None
    lakehouse_mapping: dict
    missing_values: str
