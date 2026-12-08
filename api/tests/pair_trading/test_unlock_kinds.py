"""Unlock kinds, curation reasons and coverage (Phase 06 S2-C2; decisions 6, 7, 12; REF 12.3, 12.5)."""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timezone

import pytest

from api.analytics.pair_trading import supply
from api.data.pair_trading import coingecko_store
from api.scripts.pair_trading_seed.supply import (approve, entry, event, rate_row, write_curated_day,
                                                  write_supply_day)
from api.tests.pair_trading.cg_fakes import FakeCodec

DAY = date(2026, 11, 27)
NOW = datetime(2026, 11, 28, 6, 0, tzinfo=timezone.utc)


def allow_display(ids: tuple[str, ...] = ("curated-unlock-schedules", "coingecko-supply")) -> None:
    p = os.environ["PAIR_TRADING_SOURCES_PATH"]
    doc = json.loads(open(p, encoding="utf-8").read())
    for r in doc["sources"]:
        if r["id"] in ids:
            r["approval"]["scope"]["display"] = True
    open(p, "w", encoding="utf-8").write(json.dumps(doc))


@pytest.fixture
def world(monkeypatch):
    allow_display()
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    ok = lambda e: approve(e, "2026-11-26")   # noqa: E731
    write_curated_day(DAY, {
        "alpha-fixture": ok(entry("alpha-fixture", "ALX", "has-schedule", [
            event("team-cliff"),
            event("rate-step", kind="step-change", tokens=None, per_year="5000000", rate_basis="emission halves",
                  date="2027-01-01"),
            event("treasury-move", flag=("treasury_transfer", True)),
            event("relock", flag=("relocked", True), date="2027-02"[:7], precision="month", end="2027-02-28"),
            event("unstated", kind=None, kind_text="released over time")])),
        "flow-fixture": ok(entry("flow-fixture", "FLX", "continuous-emission", [
            event("issuance", kind="continuous-emission", tokens=None, per_year="1000000", rate_basis="block reward",
                  date="2020-01-01"),
            rate_row("staking-rate")])),
        "silent-fixture": ok(entry("silent-fixture", "SLX", "no-schedule-published", [])),
        "fresh-fixture": ok(entry("fresh-fixture", "FRX", "not-yet-researched", [])),
        "pending-fixture": entry("pending-fixture", "PDX", "has-schedule", [event("a")]),
        "nofile-fixture": None,
    })
    write_supply_day(DAY, [{"coin_id": "flow-fixture", "circulating_supply": "900", "max_supply": None,
                            "total_supply": "1000000000", "observed_at": "2026-11-27T10:00:00Z",
                            "fetched_at": "2026-11-27T10:05:00Z"}])


def test_each_kind_is_told_apart(world):
    r = supply.unlocks("alpha-fixture", "ALX", NOW)
    by = {e.event_id: e for e in r.events}
    assert by["team-cliff"].kind == "one-off" and by["team-cliff"].tokens == "10000000"
    step = by["rate-step"]
    assert step.kind == "step-change" and step.tokens_per_year == "5000000" and step.tokens is None
    assert by["unstated"].kind is None and by["unstated"].kind_text == "as-published"
    assert r.unclassified == 1
    assert "released over time" not in r.model_dump_json()           # document wording never exposed
    assert by["treasury-move"].treasury_transfer is True and by["treasury-move"].flag_basis == "project-statement"
    assert by["treasury-move"].flag_source_url.endswith("/blog/statement")
    assert by["relock"].relocked is True and by["relock"].end == "2027-02-28"
    assert by["team-cliff"].id == "alpha-fixture:team-cliff" and r.schedule_recorded_on == "2026-11-27"
    assert r.curation.reason == "has-schedule" and r.coverage.state == "has-schedule"


def test_continuous_emission_is_one_yearly_row_and_zero_events(world):
    r = supply.unlocks("flow-fixture", "FLX", NOW)
    assert r.events == [] and len(r.emission_rates) == 1
    assert r.emission_rates[0].tokens_per_year == "1000000" and r.emission_rates[0].end is None
    assert r.coverage.state == "zero-events"
    assert supply.unlock_events(["flow-fixture"], "2000-01-01", "2100-01-01", now=NOW) == []


def test_rate_row_is_shown_with_its_calculated_figure_and_gives_no_event(world):
    r = supply.unlocks("flow-fixture", "FLX", NOW)
    (rate,) = r.rate_rows
    assert rate.rate_percent == "5" and rate.issuance_per_year_calculated.value == "50000000"
    assert rate.label == "calculated from 5% x total_supply (via CoinGecko) on 2026-11-27"
    assert all(e.event_id != "staking-rate" for e in r.events)


@pytest.mark.parametrize("cid,reason", [("silent-fixture", "no-schedule-published"),
                                        ("fresh-fixture", "not-yet-researched"),
                                        ("pending-fixture", "awaiting-review"), ("nofile-fixture", "no-file")])
def test_no_schedule_in_source_carries_its_own_reason(world, cid, reason):
    r = supply.unlocks(cid, cid[:3].upper(), NOW)
    assert r.events == [] and r.curation.reason == reason and r.coverage.state == "no-schedule-in-source"
    cov = supply.coverage(NOW, {})
    assert cid in cov.no_schedule_in_source
    assert sorted(cov.has_schedule) == ["alpha-fixture"] and cov.zero_events == ["flow-fixture"]


def test_an_entry_not_effective_contributes_nothing(world):
    r = supply.unlocks("pending-fixture", "PDX", NOW)
    assert (r.events, r.emission_rates, r.rate_rows, r.schedule_recorded_on) == ([], [], [], None)
    assert supply.unlock_events(["pending-fixture"], "2000-01-01", "2100-01-01", now=NOW) == []


def test_curated_display_not_approved_shows_nothing(world):
    p = os.environ["PAIR_TRADING_SOURCES_PATH"]
    doc = json.loads(open(p, encoding="utf-8").read())
    for row in doc["sources"]:
        if row["id"] == "curated-unlock-schedules":
            row["approval"]["scope"]["display"] = False
    open(p, "w", encoding="utf-8").write(json.dumps(doc))
    r = supply.unlocks("alpha-fixture", "ALX", NOW)
    assert r.events == [] and r.curation.reason == "source-not-approved"
