"""No-verdict gate for the section's schemas and seeded payloads (REF 13), with planted-label checks."""
from __future__ import annotations

from typing import Literal

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from api.main import app
from api.models.pair_trading.common import SourceStatus
from api.tests.pair_trading import no_verdict as nv

client = TestClient(app)


def _schemas():
    return nv.section_schemas(app.openapi())


def test_section_schemas_are_reached():
    names = set(_schemas())
    assert {"SectionResponse", "UniverseResponse", "IdentityResponse", "UniverseCoin", "IdentityMarket",
            "SourceStatus"} <= names


def test_schema_field_names_and_enum_values_are_clean():
    assert nv.schema_problems(_schemas()) == []
    assert nv.exception_problems(_schemas()) == []


def test_every_section_response_carries_generated_at_and_sources():
    for m in nv.SECTION_MODELS:
        assert {"generated_at", "sources"} <= set(m.model_fields), m.__name__
        assert m.model_fields["sources"].annotation == list[SourceStatus]
    responses = {op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[1]
                 for p, item in app.openapi()["paths"].items()
                 if p.startswith(nv.SECTION_PREFIX) and p not in nv.UTILITY_PATHS
                 for op in item.values()}
    assert responses == {m.__name__ for m in nv.SECTION_MODELS}


def _response_schema(path: str) -> str:
    op = app.openapi()["paths"][path]["get"]
    return op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[1]


@pytest.mark.parametrize("path,params", nv.SEEDED_REQUESTS)
def test_seeded_payload_values_are_clean(seeded, path, params):
    r = client.get(path, params=params)
    assert r.status_code == 200
    assert nv.payload_problems(r.json(), _response_schema(path), _schemas()) == []


def test_source_text_exemption_follows_the_schema_of_the_real_response(seeded):
    """The walk resolves nested models through $ref, lists and nullable unions: an exemption on one (schema, field)
    covers that field only, never the same key name elsewhere."""
    body = client.get("/api/pair-trading/universe").json()
    body["narratives"][0]["name"] = "bullish theme"
    body["coins"][0]["name"]["reason"] = "bullish note"
    exempt = frozenset({("UniverseNarrative", "name")})
    problems = nv.payload_problems(body, "UniverseResponse", _schemas(), exempt)
    assert problems == ["$.coins[0].name.reason: 'bullish note' contains ['bullish']"]


# --- planted labels: the gate must go red -------------------------------------------------------------------

def test_planted_verdict_field_turns_gate_red():
    class PlantedCoin(BaseModel):
        symbol: str
        momentum_score: float

    assert nv.schema_problems(nv.schemas_of([PlantedCoin])) == ["field name PlantedCoin.momentum_score"]


def test_planted_enum_value_turns_gate_red():
    class PlantedState(BaseModel):
        state: Literal["ok", "heavy-selling"]

    assert nv.schema_problems(nv.schemas_of([PlantedState])) == ["enum value PlantedState: 'heavy-selling'"]


def test_planted_payload_word_turns_gate_red_and_source_text_stays_green_on_its_own_model_only():
    class Item(BaseModel):
        reason: str
        title: str

    class Headline(BaseModel):
        title: str

    class Planted(BaseModel):
        coins: list[Item]
        headline: Headline | None

    schemas = nv.schemas_of([Planted])
    payload = {"coins": [{"reason": "Strong Buying", "title": "bearish"}], "headline": {"title": "says bullish"}}
    assert nv.payload_problems(payload, "Planted", schemas) == [
        "$.coins[0].reason: 'Strong Buying' contains ['buying']", "$.coins[0].title: 'bearish' contains ['bearish']",
        "$.headline.title: 'says bullish' contains ['bullish']"]
    assert nv.payload_problems(payload, "Planted", schemas, frozenset({("Headline", "title")})) == [
        "$.coins[0].reason: 'Strong Buying' contains ['buying']", "$.coins[0].title: 'bearish' contains ['bearish']"]


def test_source_text_field_is_exempt_only_when_on_the_closed_list():
    class Headline(BaseModel):
        title: str = Field(json_schema_extra={"source_text": True})

    schemas = nv.schemas_of([Headline])
    assert nv.schema_problems(schemas) == ["source_text marker outside the closed list: Headline.title"]
    assert nv.schema_problems(schemas, source_text=frozenset({("Headline", "title")})) == []


def test_market_cap_rank_on_another_model_turns_gate_red():
    class OtherCoin(BaseModel):
        market_cap_rank: int

    schemas = nv.schemas_of([OtherCoin])
    assert nv.exception_problems(schemas) == ["market_cap_rank on OtherCoin"]
    assert nv.schema_problems(schemas) == ["field name OtherCoin.market_cap_rank"]


def test_second_exception_or_missing_reason_turns_gate_red():
    extra = {**nv.FACTUAL_EXCEPTIONS, ("UniverseCoin", "volume_rank"): ""}
    assert nv.exception_problems(_schemas(), extra) == ["the factual exception list changed"]
    assert "exception UniverseCoin.volume_rank has no reason" in nv.schema_problems(_schemas(), extra)
    blank = {k: " " for k in nv.FACTUAL_EXCEPTIONS}
    assert nv.exception_problems(_schemas(), blank) == ["the factual exception list changed"]


# --- co-movement word list (Phase 03, REF 13, CR-CM-1) ---------------------------------------------------------

def test_co_movement_schemas_are_clean_against_both_lists():
    schemas = nv.schemas_of(nv.COMOVE_MODELS)
    assert {"CoMoveResponse", "CoMoveRow", "CoMoveGridResponse", "CorrValue", "WindowSpan"} <= set(schemas)
    assert nv.comove_schema_problems(schemas) == []


@pytest.mark.parametrize("path,params", [r for r in nv.SEEDED_REQUESTS if r[0] in nv.COMOVE_PATHS])
def test_seeded_co_movement_payloads_are_clean(seeded, path, params):
    r = client.get(path, params=params)
    assert r.status_code == 200
    assert nv.comove_payload_problems(r.json()) == []


@pytest.mark.parametrize("label,field", [("rank", "corr_rank"), ("confidence", "confidence_band"),
                                         ("decoupling", "decoupling_flag")])
def test_planted_co_movement_label_turns_gate_red(label, field):
    planted = type("PlantedRow", (BaseModel,), {"__annotations__": {"symbol": str, field: str}})
    assert nv.comove_schema_problems(nv.schemas_of([planted])) == [f"field name PlantedRow.{field}"]
    payload = {"rows": [{"note": f"{label} label"}]}
    found = nv.comove_payload_problems(payload) + nv.payload_problems(payload)
    assert found and all(f"'{label} label'" in p for p in found)


# --- Phase 06 supply (REF 12.3, 13; CR-P06-KINDCODE) -------------------------------------------------------------

def _supply_payload():
    from datetime import date, datetime, timezone

    from api.analytics.pair_trading import supply
    from api.scripts.pair_trading_seed.supply import approve, entry, event, write_curated_day
    from api.tests.pair_trading.test_unlock_kinds import allow_display

    allow_display()
    ev = event("cliff", label="Reserve for selling and buying programs")       # listed words inside source text
    write_curated_day(date(2026, 11, 27), {"wordy-fixture": approve(entry("wordy-fixture", "WDX", "has-schedule",
                                                                          [ev]), "2026-11-26")})
    return supply.unlocks("wordy-fixture", "WDX", datetime(2026, 11, 28, tzinfo=timezone.utc)).model_dump(mode="json")


def test_supply_word_inside_recipient_label_stays_green_and_kind_text_is_not_exempt():
    assert ("UnlockEvent", "kind_text") not in nv.SOURCE_TEXT_FIELDS
    body = _supply_payload()
    assert nv.payload_problems(body, "SupplyUnlocksResponse", _schemas()) == []


@pytest.mark.parametrize("word", ["selling", "buying", "dumping", "accumulation"])
def test_supply_planted_word_in_a_reason_or_rate_basis_or_enum_turns_red(word):
    body = _supply_payload()
    body["events"][0]["pct_circulating"]["reason"] = f"{word} seen"
    found = nv.payload_problems(body, "SupplyUnlocksResponse", _schemas())
    assert found == [f"$.events[0].pct_circulating.reason: '{word} seen' contains ['{word}']"]
    rate = {"emission_rates": [{"rate_basis": f"{word} schedule"}]}
    assert nv.payload_problems(rate) and nv.payload_problems({"events": [{"kind_text": word}]})

    class PlantedKind(BaseModel):
        kind_text: Literal["one-off", f"{word}-phase"]

    assert nv.schema_problems(nv.schemas_of([PlantedKind])) == [f"enum value PlantedKind: '{word}-phase'"]


# --- Phase 05a headlines (REF 11.1, 13; CR-P05-6) ------------------------------------------------------------------

def _headline_payload(**item_kw) -> dict:
    from api.models.pair_trading.headlines import HeadlinesResponse
    item = {"id": "a", "lane": "exchange-announcement", "publisher_id": "bybit-announcements",
            "publisher_label": "Bybit announcements", "title": "Bearish traders keep selling the dip",
            "source_state": None, "url": "https://x.example/a", "published_at": "2026-12-09T10:00:00Z",
            "first_seen_at": "2026-12-09T10:00:00Z",
            "coins": [{"coin_id": "pepe", "symbol": "PEPE", "rule": "cashtag", "matched_text": "$PEPE buying"}],
            "story_id": "a", "other_source_count": 0, "is_roundup": False, "event_type": "listing", "scope": "coin",
            "pair_scope": "long-leg", **item_kw}
    return HeadlinesResponse(generated_at="2026-12-09T10:00:00Z", sources=[], items=[item], coin=None,
                             coin_state=None, last_collected_at=None, hidden_roundups=0).model_dump(mode="json")


def test_headline_models_and_source_text_fields_are_on_the_lists():
    from api.models.pair_trading.headlines import HeadlinesResponse
    assert HeadlinesResponse in nv.SECTION_MODELS
    assert {("HeadlineItem", "title"), ("HeadlineItem", "summary"), ("HeadlineItem", "source_state"),
            ("HeadlineItem", "url"), ("HeadlineTag", "matched_text")} <= nv.SOURCE_TEXT_FIELDS   # url: CR-P05-9
    assert {"/api/pair-trading/headlines"} == {p for p, _ in nv.SEEDED_REQUESTS if p.endswith("/headlines")}


def test_headline_word_inside_title_matched_text_or_source_state_stays_green():
    body = _headline_payload(source_state="selling pressure, bearish")
    assert nv.payload_problems(body, "HeadlinesResponse", _schemas()) == []


def test_a_venue_link_slug_with_a_listed_word_stays_green():                 # CR-P05-9: the venue's own link
    body = _headline_payload(url="https://announcements.bybit.com/en/article/top-pick-bullish-campaign")
    assert nv.payload_problems(body, "HeadlinesResponse", _schemas()) == []


@pytest.mark.parametrize("field,value", [("publisher_label", "Bullish desk"), ("story_id", "top-pick")])
def test_headline_planted_word_in_a_computed_field_turns_red(field, value):
    problems = nv.payload_problems(_headline_payload(**{field: value}), "HeadlinesResponse", _schemas())
    assert problems and all(f"items[0].{field}" in p for p in problems)


def test_headline_planted_word_in_a_reason_or_pair_scope_enum_turns_red():
    from api.models.pair_trading.headlines import HeadlineCoinState
    st = HeadlineCoinState(state="source-unavailable", reason="bearish feed", period_start="x", period_end="y",
                           healthy_sources=[], unavailable_sources=[]).model_dump(mode="json")
    assert nv.payload_problems(st, "HeadlineCoinState", _schemas()) == [
        "$.reason: 'bearish feed' contains ['bearish']"]

    class PlantedScope(BaseModel):
        pair_scope: Literal["long-leg", "buying-leg"]

    assert nv.schema_problems(nv.schemas_of([PlantedScope])) == ["enum value PlantedScope: 'buying-leg'"]


# --- Phase 07 timeline and evidence (REF 10 row 07, 11.2, 13; CR-P07-1, CR-P07-6) ---------------------------------

def _timeline_payload(reason=None):
    """A `/timeline` body (v2 since Slice 1b) whose row coverage carries `reason`."""
    from api.models.pair_trading.timeline import (DrawScaleLimits, EventStubs, KindCoverage, TimelineCounts,
                                                  TimelineRange, TimelineResponseV2, TimelineRowV2)
    cov = KindCoverage(kind="governance-vote", state="ok", note="events-in-range", reason=reason, covered_from=None,
                       covered_to=None)
    row = TimelineRowV2(row_id="aave", coin_id="aave", symbol="AAVE", pinned="long", coverage=[cov])
    stubs = EventStubs(id=["v1"], kind=[3], row=[0], start_ms=[1796169600000], end_ms=[1796515200000],
                       known_ms=[1796169600000], prec=[0], basis=[0], scale=[None], size_pct=[None], flags=[0])
    return TimelineResponseV2(
        range=TimelineRange(start="2026-12-01", end="2026-12-31", default=False, max_days=731),
        kinds=["governance-vote"], scope="all", news="legs", families=[], tf="1d", asof=None, rows=[row],
        market_wide_rows=[],
        counts=TimelineCounts(coins_shown=1, coins_with_schedule_nothing_in_range=0, coins_without_schedule_source=0,
                              coins_schedule_source_unavailable=0, hidden_by_filter=0, total=1),
        lane_health=[], draw_scale_limits=DrawScaleLimits(lower_pct=0.05, upper_pct=50.0),
        kind_codes={3: "governance-vote"}, prec_codes={0: "instant"}, stubs=stubs, snapshot_gen=1,
        index_as_of="2026-12-09T00:00:00Z", generated_at="2026-12-09T00:00:00Z", sources=[],
        headlines_retained_from="2026-09-10T00:00:00Z", emission_segments=[], planned=[]).model_dump(mode="json")


def _events_payload(title="Raise the bearish buffer", source_state="closed", recipient="Team"):
    """A `/timeline/events` body with one governance vote carrying the source's own words."""
    from api.models.pair_trading.common import Provenance
    from api.models.pair_trading.events import EventRecord
    from api.models.pair_trading.timeline import EventDetail, TimelineEventsResponse, TimelineEventV2
    rec = EventRecord(id="v1", kind="governance-vote", coin_id="aave", date_precision="instant",
                      start="2026-12-02T00:00:00Z", end="2026-12-06T00:00:00Z", announced_at=None,
                      scheduled_for=None, observed_at=None, size=None, size_measure=None, revision=None,
                      prov=Provenance(source_id="snapshot-governance", source_label="Snapshot", observed_at=None,
                                      fetched_at=None))
    ev = TimelineEventV2(record=rec, date_basis=[], draw_scale=None, title=title, url="https://snapshot.box/selling",
                         detail=EventDetail(source_state=source_state, recipient_label=recipient),
                         effective_at="2026-12-02T00:00:00Z", known_at="2026-12-02T00:00:00Z", announced_at=None,
                         publish_lag_s=None, notice_s=0, known_after_event=False, revisions=[])
    return TimelineEventsResponse(snapshot_gen=1, index_as_of="2026-12-09T00:00:00Z", asof=None, items=[ev],
                                  missing_ids=[], generated_at="2026-12-09T00:00:00Z", sources=[]).model_dump(mode="json")


def test_timeline_models_paths_and_source_text_fields_are_on_the_lists():
    from api.models.pair_trading.timeline import EvidenceResponse, TimelineEventsResponse, TimelineResponseV2
    assert {TimelineResponseV2, TimelineEventsResponse, EvidenceResponse} <= set(nv.SECTION_MODELS)
    assert {("TimelineEventV2", "title"), ("TimelineEventV2", "url"), ("EventDetail", "source_state"),
            ("EventDetail", "recipient_label")} <= nv.SOURCE_TEXT_FIELDS
    paths = {p for p, _ in nv.SEEDED_REQUESTS}
    assert {"/api/pair-trading/timeline", "/api/pair-trading/timeline/events", "/api/pair-trading/evidence"} <= paths


def test_proposal_title_state_word_and_recipient_with_a_listed_word_stay_green():
    body = _events_payload(title="Bearish selling pressure proposal", source_state="selling", recipient="Top pick fund")
    assert nv.payload_problems(body, "TimelineEventsResponse", _schemas()) == []


@pytest.mark.parametrize("planted,word", [("unlock in 3 days", "in 3 days"), ("12 days until the vote", "days until"),
                                          ("Countdown to the unlock", "countdown"), ("T-minus 2", "t-minus"),
                                          ("one day left", "day left")])
def test_timeline_countdown_wording_in_a_value_turns_red(planted, word):
    """TT-46, D-C-5: a scheduled item is stated by its date; any countdown phrase in a served value is caught."""
    problems = nv.payload_problems(_timeline_payload(reason=planted), "TimelineResponseV2", _schemas())
    assert len(problems) == 1 and word in problems[0]


def test_timeline_planted_word_in_a_computed_field_or_enum_turns_red():
    problems = nv.payload_problems(_timeline_payload(reason="bearish_feed"), "TimelineResponseV2", _schemas())
    assert problems == ["$.rows[0].coverage[0].reason: 'bearish_feed' contains ['bearish']"]

    class PlantedNote(BaseModel):
        note: Literal["no-event-in-range", "selling-window"]

    assert nv.schema_problems(nv.schemas_of([PlantedNote])) == ["enum value PlantedNote: 'selling-window'"]

    class PlantedField(BaseModel):
        impact_score: float

    assert nv.schema_problems(nv.schemas_of([PlantedField])) == ["field name PlantedField.impact_score"]
