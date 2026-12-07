"""Exact global marker wire contract, mirrored in web/lib/types/chart-markers.ts."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, field_validator, model_validator

Revision = Annotated[StrictInt, Field(ge=0, le=9007199254740991)]
_WALL = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,3})?)?$")
_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ChartMarker(StrictModel):
    id: StrictStr
    timestamp: StrictStr
    label: Annotated[StrictStr, Field(max_length=128)] | None

    @field_validator("id")
    @classmethod
    def canonical_uuid(cls, value: str) -> str:
        if str(UUID(value)) != value:
            raise ValueError("id must be a canonical UUID")
        return value

    @field_validator("timestamp")
    @classmethod
    def exact_utc(cls, value: str) -> str:
        if not _UTC.fullmatch(value):
            raise ValueError("timestamp must be exact UTC milliseconds")
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return value

    @field_validator("label")
    @classmethod
    def unicode_label(cls, value: str | None) -> str | None:
        if value is not None:
            value.encode("utf-8")
        return value


class ChartMarkerCollection(StrictModel):
    revision: Revision
    markers: list[ChartMarker] = Field(max_length=128)

    @field_validator("markers")
    @classmethod
    def unique_ids(cls, value: list[ChartMarker]) -> list[ChartMarker]:
        if len({marker.id for marker in value}) != len(value):
            raise ValueError("duplicate marker ids")
        return value


class ChartMarkerFile(ChartMarkerCollection):
    version: StrictInt

    @field_validator("version")
    @classmethod
    def supported_version(cls, value: int) -> int:
        if value != 1:
            raise ValueError("unsupported marker file version")
        return value


class ChartMarkerCreate(StrictModel):
    revision: Revision
    wall_time: StrictStr
    zone: Literal["Europe/Brussels", "UTC"]
    fold: Annotated[StrictInt, Field(ge=0, le=1)] | None = None
    label: Annotated[StrictStr, Field(max_length=128)] | None = None

    @model_validator(mode="before")
    @classmethod
    def optional_fields_not_null(cls, value):
        if isinstance(value, dict):
            for key in ("fold", "label"):
                if key in value and value[key] is None:
                    raise ValueError(f"{key} must be omitted rather than null")
        return value

    @field_validator("wall_time")
    @classmethod
    def exact_wall_time(cls, value: str) -> str:
        if not _WALL.fullmatch(value):
            raise ValueError("wall_time must be a local ISO date/time with at most millisecond precision and no offset")
        datetime.fromisoformat(value)
        return value

    @field_validator("label")
    @classmethod
    def unicode_label(cls, value: str | None) -> str | None:
        return ChartMarker.unicode_label(value)

