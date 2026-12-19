"""Timetable v2 Slice 1a stubs and event detail (TT-4 schema half, T1a-13): the stubs carry exactly the frozen 7.1
columns and no title, link, provenance, revision list or footprint; the new models pass the no-verdict gate."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from api.models.pair_trading.common import SourceStatus
from api.models.pair_trading.timeline import (EventStubs, LedgerPage, TimelineEvent, TimelineEventsResponse,
                                              TimelineEventV2, TimelineResponseV2)
from api.tests.pair_trading import no_verdict as nv

STUB_COLUMNS = {"id", "kind", "row", "start_ms", "end_ms", "known_ms", "prec", "basis", "scale", "size_pct", "flags"}
V2_SOURCE_TEXT = nv.SOURCE_TEXT_FIELDS | {("TimelineEventV2", "title"), ("TimelineEventV2", "url")}


def test_stubs_hold_exactly_the_frozen_columns_and_no_detail_field():
    assert set(EventStubs.model_fields) == STUB_COLUMNS
    detail = {"title", "url", "prov", "provenance", "revisions", "footprint", "record", "detail"}
    assert not detail & set(EventStubs.model_fields)
    assert not detail & set(TimelineResponseV2.model_fields)


def test_stub_columns_are_parallel():
    ok = {c: [] for c in STUB_COLUMNS}
    EventStubs(**ok)
    with pytest.raises(ValidationError, match="parallel"):
        EventStubs(**{**ok, "id": ["a"]})


def test_event_detail_extends_the_v1_event_with_instants_and_versions():
    assert set(TimelineEvent.model_fields) < set(TimelineEventV2.model_fields)
    # the request appends the version list, then the footprint (Slice 6), last
    assert list(TimelineEventV2.model_fields)[-2:] == ["revisions", "footprint"]
    assert {"effective_at", "known_at", "announced_at", "publish_lag_s", "notice_s",
            "known_after_event"} <= set(TimelineEventV2.model_fields)


@pytest.mark.parametrize("model", [TimelineResponseV2, TimelineEventsResponse, LedgerPage])
def test_every_new_response_carries_generated_at_sources_and_the_snapshot_generation(model):
    assert {"generated_at", "sources", "snapshot_gen", "index_as_of"} <= set(model.model_fields)
    assert model.model_fields["sources"].annotation == list[SourceStatus]


def test_new_models_pass_the_no_verdict_schema_gate():
    schemas = nv.schemas_of([TimelineResponseV2, TimelineEventsResponse, LedgerPage])
    assert {"EventStubs", "TimelineRowV2", "TimelineEventV2", "EventRevision"} <= set(schemas)
    assert nv.schema_problems(schemas, source_text=V2_SOURCE_TEXT) == []
    marked = {(n, f) for n, s in schemas.items() for f, p in (s.get("properties") or {}).items()
              if isinstance(p, dict) and p.get("source_text")}
    assert marked <= V2_SOURCE_TEXT
