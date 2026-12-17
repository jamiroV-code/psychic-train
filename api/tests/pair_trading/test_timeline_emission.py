"""Timetable v2 Slice 4 step 2 (frozen 3.7, 7.1; TT-43): `emission_segments` runs each stated `step-change` rate from
its step to the next step or an open end, with `tokens_per_year` exactly as stated and the source named."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

from api.analytics.pair_trading import timeline_supply, timeline_wire
from api.analytics.pair_trading.supply import CURATED
from api.models.pair_trading.timeline import STUB_FLAGS, EmissionSegment, TimelineResponseV2
from api.scripts.pair_trading_seed import supply as supply_seed
from api.tests.pair_trading import timeline_v2_world as w


def _step(eid, d, *, per_year=None, tokens=None, precision="day", kind="step-change", end=None):
    return supply_seed.event(eid, kind=kind, date=d, precision=precision, end=end, tokens=tokens, per_year=per_year,
                             rate_basis="as-stated" if per_year else None)


EVENTS = {"sui": [
    _step("a", "2026-01-01", per_year="1200000"),
    _step("cliff", "2026-03-01", tokens="99", kind="one-off"),          # a one-off is neither a band nor a boundary
    _step("b", "2026-07-01", per_year="600000.25"),
    _step("c", "2027-01-01", tokens="5000"),                            # a step without a stated rate: a boundary only
    _step("d", "2027-04", per_year="10.5", precision="month", end="2027-04-30"),
]}


def _segs(events=EVENTS, lo="2025-01-01", hi="2028-01-01"):
    return timeline_supply.emission_segments(events, {"sui": "2026-11-30"}, lo, hi)


def test_each_stated_rate_runs_to_the_next_step_or_an_open_end_with_the_rate_unchanged():
    got = [(s["event_id"], s["start"], s["end"], s["open_end"], s["tokens_per_year"]) for s in _segs()]
    assert got == [("sui:a", "2026-01-01", "2026-07-01", False, "1200000"),
                   ("sui:b", "2026-07-01", "2027-01-01", False, "600000.25"),
                   ("sui:d", "2027-04-01", None, True, "10.5")]


def test_every_segment_names_its_source_and_validates():
    for s in _segs():
        seg = EmissionSegment.model_validate(s)
        assert seg.source_id == CURATED and seg.prov.source_id == CURATED
        assert seg.prov.observed_at == "2026-11-30T00:00:00Z" and seg.coin_id == "sui"
        assert seg.rate_basis == "as-stated"


@pytest.mark.parametrize("lo,hi,want", [
    ("2026-08-01", "2026-12-31", ["sui:b"]),                    # only the band over the window
    ("2025-01-01", "2025-12-31", []),                           # before the first step
    ("2028-01-01", "2029-01-01", ["sui:d"]),                    # an open end reaches every later window
    ("2026-07-01", "2026-07-01", ["sui:a", "sui:b"]),           # boundaries are inclusive
])
def test_the_window_keeps_overlapping_segments(lo, hi, want):
    assert [s["event_id"] for s in _segs(lo=lo, hi=hi)] == want


def test_no_step_change_no_segment_and_coins_keep_their_order():
    two = {"pepe": [_step("x", "2026-02-01", per_year="7")], "sui": EVENTS["sui"][:1],
           "mantle": [_step("y", "2026-02-01", tokens="5", kind="one-off")]}
    got = timeline_supply.emission_segments(two, {"pepe": "2026-11-30", "sui": "2026-11-30"}, "2025-01-01",
                                            "2028-01-01")
    assert [(s["coin_id"], s["open_end"]) for s in got] == [("pepe", True), ("sui", True)]


NOW = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)


@pytest.fixture
def world(seeded, tmp_path, monkeypatch):
    w.setup(monkeypatch)
    w.spaces(tmp_path, monkeypatch, {})
    w.curated_day(date(2026, 12, 1), {"pepe": [_step("p1", "2026-10-01", per_year="250000"),
                                               _step("cliff", "2026-12-20", tokens="500", kind="one-off"),
                                               supply_seed.event("pub", kind=None, kind_text="per the published plan",
                                                                 date="2026-12-24", tokens="40")],
                                      "mantle": [_step("m1", "2026-11-01", per_year="1000")]})
    m = w.manager(NOW)
    yield m
    m.close()
    w.clear_caches()


def _payload(m, **kw):
    base = dict(start="2026-09-01", end="2027-03-01", default=False, long="pepe", short="shiba-inu", narr=(),
                kinds=("unlock",))
    raw = timeline_wire.timeline_payload(m.current, m.status, timeline_wire.ViewParams(**{**base, **kw}), NOW)
    TimelineResponseV2.model_validate_json(raw)
    return json.loads(raw)


def test_the_payload_serves_segments_for_the_coins_in_scope_and_as_known_on(world):
    legs = _payload(world, scope="legs")["emission_segments"]
    assert [(s["event_id"], s["tokens_per_year"], s["open_end"]) for s in legs] == [("pepe:p1", "250000", True)]
    every = {s["coin_id"] for s in _payload(world)["emission_segments"]}
    assert every == {"pepe", "mantle"}
    before = _payload(world, asof="2026-11-30T00:00:00Z", asof_ms=int(
        datetime(2026, 11, 30, tzinfo=timezone.utc).timestamp() * 1000))["emission_segments"]
    assert before == []                                         # the archive day is known from 2026-12-02 00:00 UTC
    assert _payload(world, kinds=("listing",))["emission_segments"] == []   # supply not asked: no bands


def test_stub_flags_tell_one_off_and_step_change_unlocks_apart(world):
    st = _payload(world, scope="legs")["stubs"]
    flags = dict(zip(st["id"], st["flags"]))
    one, step = STUB_FLAGS["one_off"], STUB_FLAGS["step_change"]
    assert flags["pepe:cliff"] & one and not flags["pepe:cliff"] & step
    assert flags["pepe:p1"] & step and not flags["pepe:p1"] & one
    assert not flags["pepe:pub"] & (one | step)                 # kind as published: neither
