"""Dated event record (contracts REF 11.4): owned by Phase 01, filled by Phases 05, 06 and 07. Frozen after
Phase 01."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, model_validator

from api.models.pair_trading.common import Provenance, Sourced

# Timetable v2 Slice 4 (frozen 3.5, TT-40) adds the five headline kinds after the Phase 01 five; the order is the
# timetable's kind-code order (`timeline_index.KINDS`), so existing codes keep their numbers.
EventKind = Literal["unlock", "listing", "delisting", "governance-vote", "market-wide", "official-notice", "news",
                    "protocol-release", "security-advisory", "service-incident"]


class EventRecord(BaseModel):
    id: str
    kind: EventKind
    coin_id: str | None                       # None = market-wide row
    date_precision: Literal["instant", "day", "month", "quarter"]
    start: str
    end: str | None                           # span for month/quarter precision and for vote periods
    announced_at: str | None
    scheduled_for: str | None
    observed_at: str | None
    size: Sourced[float] | None               # unlocks: printed number
    size_measure: str | None                  # which named measure `size` is
    revision: Literal["moved", "resized", "added", "removed"] | None
    prov: Provenance

    @model_validator(mode="after")
    def _shape(self):
        if self.date_precision in ("month", "quarter") and not self.end:
            raise ValueError(f"{self.date_precision} precision needs end (the span it speaks for)")
        if self.kind == "governance-vote" and not self.end:
            raise ValueError("a governance vote needs end (its voting period)")
        if self.size is not None and not self.size_measure:
            raise ValueError("size needs size_measure")
        return self
