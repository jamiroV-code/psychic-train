"""Owner-configured direction rules; no installed/default market model."""
from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Lane = Literal['cycle', 'htf', 'mtf', 'ltf']
Reading = Literal[-1, 0, 1]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class SuggestionRule(StrictModel):
    lower: float
    upper: float
    higher_is_positive: bool

    @model_validator(mode='after')
    def ordered(self):
        if not math.isfinite(self.lower) or not math.isfinite(self.upper) or self.lower >= self.upper:
            raise ValueError('Suggestion thresholds must be finite and lower < upper')
        return self


class DirectionInput(StrictModel):
    id: str = Field(pattern=r'^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$')
    source_id: str = Field(min_length=1, max_length=100)
    lane: Lane
    contribute: bool
    weight: float = Field(gt=0, le=1000, allow_inf_nan=False)
    suggestion: SuggestionRule | None


class DirectionConfig(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    inputs: list[DirectionInput] = Field(max_length=32)
    boundaries: dict[Lane, float]
    cycle_influence: dict[Literal['htf', 'mtf', 'ltf'], float]

    @field_validator('name')
    @classmethod
    def name_text(cls, value):
        if not value.strip() or any(ord(c) < 32 for c in value):
            raise ValueError('Model name must be printable text')
        return value.strip()

    @model_validator(mode='after')
    def complete(self):
        if len({i.id for i in self.inputs}) != len(self.inputs):
            raise ValueError('Input identifiers must be distinct')
        if len({(i.lane, i.source_id) for i in self.inputs}) != len(self.inputs):
            raise ValueError('A source cannot be counted twice in the same lane')
        if set(self.boundaries) != {'cycle', 'htf', 'mtf', 'ltf'}:
            raise ValueError('Set a decision boundary for all four lanes')
        if set(self.cycle_influence) != {'htf', 'mtf', 'ltf'}:
            raise ValueError('Set Cycle influence for all three horizons')
        if any(not math.isfinite(v) or not 0 < v <= 1 for v in self.boundaries.values()):
            raise ValueError('Decision boundaries must be greater than 0 and at most 1')
        if any(not math.isfinite(v) or not 0 <= v <= 1 for v in self.cycle_influence.values()):
            raise ValueError('Cycle influence must be between 0 and 1')
        return self


class RevisionRequest(StrictModel):
    expected_revision: str = Field(pattern=r'^(?:empty|[0-9a-f]{64})$')


class ConfigureRequest(RevisionRequest):
    config: DirectionConfig


class InputDecision(RevisionRequest):
    action: Literal['confirm', 'reject', 'revoke']
    source_token: str = Field(pattern=r'^[0-9a-f]{64}$')
    reading: Reading | None

    @field_validator('reading', mode='before')
    @classmethod
    def numeric_reading(cls, value):
        if value is not None and type(value) is not int:
            raise ValueError('Reading must be the integer -1, 0 or 1')
        return value

    @model_validator(mode='after')
    def confirm_reading(self):
        if self.action == 'confirm' and self.reading is None:
            raise ValueError('An explicit input reading is required')
        if self.action != 'confirm' and self.reading is not None:
            raise ValueError('Only confirmation accepts a reading')
        return self
