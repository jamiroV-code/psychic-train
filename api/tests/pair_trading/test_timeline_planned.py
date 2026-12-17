"""Timetable v2 Slice 4 step 3 (frozen 3.9, 7.1; TT-45, D-C-4): `planned` holds the pinned legs' future scheduled
items (unlocks and governance vote ends) in date order, uncapped and "as known on" aware; no legs, no lines."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

from api.analytics.pair_trading import governance, timeline_wire
from api.analytics.pair_trading.supply import CURATED
from api.models.pair_trading.timeline import PlannedLine, TimelineResponseV2
from api.tests.pair_trading import timeline_v2_world as w

NOW = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)


@pytest.fixture
def world(seeded, tmp_path, monkeypatch):
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {"pepe": [("pepe-fixture.eth", "verified")]})
    w.curated_day(date(2026, 12, 1), {
        "pepe": [w.unlock_ev("past", "2026-11-20"), w.unlock_ev("soon", "2026-12-20"),
                 w.unlock_ev("later", "2027-01-15"), w.unlock_ev("q", "2027-02", precision="month", end="2027-02-28"),
                 w.unlock_ev("outside", "2027-09-01")],
        "shiba-inu": [w.unlock_ev("s1", "2026-12-28")],
        "mantle": [w.unlock_ev("m1", "2026-12-10")]})                      # not a leg: never planned
    tag = (("pepe", "pepe-fixture.eth"),)
    w.write_items([
        w.item("vote-open", lane="protocol", publisher=governance.SOURCE_ID, coins=tag, rule="source-tag", event=None,
               published="2026-12-01T00:00:00Z", first_seen="2026-12-01T00:05:00Z",
               starts="2026-12-01T00:00:00Z", ends="2026-12-08T00:00:00Z", state="active"),
        w.item("vote-closed", lane="protocol", publisher=governance.SOURCE_ID, coins=tag, rule="source-tag",
               event=None, published="2026-11-01T00:00:00Z", first_seen="2026-11-01T00:05:00Z",
               starts="2026-11-01T00:00:00Z", ends="2026-11-08T00:00:00Z", state="closed")])
    m = w.manager(NOW)
    yield m
    m.close()
    w.clear_caches()


def _planned(m, **kw):
    base = dict(start="2026-09-01", end="2027-03-31", default=False, long="pepe", short="shiba-inu", narr=(),
                kinds=("unlock", "governance-vote"))
    raw = timeline_wire.timeline_payload(m.current, m.status, timeline_wire.ViewParams(**{**base, **kw}), NOW)
    TimelineResponseV2.model_validate_json(raw)
    return json.loads(raw)["planned"]


def test_future_items_of_the_legs_in_date_order_with_kind_coin_date_precision_and_source(world):
    got = _planned(world)
    for p in got:
        PlannedLine.model_validate(p)
    assert [(p["id"], p["kind"], p["coin_id"], p["side"], p["at"], p["prec"]) for p in got] == [
        ("vote-open", "governance-vote", "pepe", "long", "2026-12-08T00:00:00Z", "instant"),   # the vote's end
        ("pepe:soon", "unlock", "pepe", "long", "2026-12-20T00:00:00Z", "day"),
        ("shiba-inu:s1", "unlock", "shiba-inu", "short", "2026-12-28T00:00:00Z", "day"),
        ("pepe:later", "unlock", "pepe", "long", "2027-01-15T00:00:00Z", "day"),
        ("pepe:q", "unlock", "pepe", "long", "2027-02-01T00:00:00Z", "month")]
    assert {p["source_id"] for p in got if p["kind"] == "unlock"} == {CURATED}
    assert {p["source_id"] for p in got if p["kind"] == "governance-vote"} == {governance.SOURCE_ID}


def test_no_legs_no_planned_lines_and_the_kinds_filter_applies(world):
    assert _planned(world, long=None, short=None) == []
    assert [p["kind"] for p in _planned(world, kinds=("governance-vote",))] == ["governance-vote"]
    assert _planned(world, kinds=("listing",)) == []


def test_scope_long_keeps_one_leg(world):
    assert {p["side"] for p in _planned(world, scope="long")} == {"long"}


def test_as_known_on_moves_the_present_and_hides_what_was_not_known(world):
    asof = datetime(2026, 12, 3, tzinfo=timezone.utc)                     # the archive day is known from 12-02
    got = [p["id"] for p in _planned(world, asof="2026-12-03T00:00:00Z", asof_ms=int(asof.timestamp() * 1000))]
    assert got[:2] == ["vote-open", "pepe:soon"]
    early = datetime(2026, 11, 30, tzinfo=timezone.utc)                    # before it: no unlock known yet
    got = _planned(world, asof="2026-11-30T00:00:00Z", asof_ms=int(early.timestamp() * 1000))
    assert [p["kind"] for p in got] == []                                  # the open vote was first seen 12-01
