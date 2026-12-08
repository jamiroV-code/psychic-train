"""`unlock_events` for the Timeline and `schedule_coverage` (Phase 06 S2-C3; REF 11.4; decisions 11, 12)."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from api.analytics.pair_trading import supply
from api.scripts.pair_trading_seed.supply import approve, entry, event, rate_row, write_curated_day
from api.tests.pair_trading.test_unlock_kinds import allow_display

DAY = date(2026, 11, 27)
NOW = datetime(2026, 11, 28, 6, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def world():
    allow_display()
    write_curated_day(DAY, {"ev-fixture": approve(entry("ev-fixture", "EVX", "has-schedule", [
        event("early", date="2026-12-05"),
        event("monthly", date="2027-03", precision="month", end="2027-03-31"),
        event("late", date="2027-06-01"),
        rate_row("rate")]), "2026-11-26")})


def test_ids_match_the_unlocks_payload_and_carry_the_size_measure():
    ids = {e.id for e in supply.unlocks("ev-fixture", "EVX", NOW).events}
    recs = supply.unlock_events(["ev-fixture"], "2026-01-01", "2028-01-01", now=NOW)
    assert {r.id for r in recs} == ids == {"ev-fixture:early", "ev-fixture:monthly", "ev-fixture:late"}
    assert all(r.kind == "unlock" and r.size_measure == "pct_circulating" for r in recs)
    assert all(r.size.state == "unavailable-input" and r.size.value is None for r in recs)   # no supply: named


def test_range_filter_and_month_span():
    recs = supply.unlock_events(["ev-fixture"], "2027-03-15", "2027-04-01", now=NOW)
    assert [r.id for r in recs] == ["ev-fixture:monthly"]
    (m,) = recs
    assert (m.date_precision, m.start, m.end) == ("month", "2027-03-01", "2027-03-31")


def test_rate_row_gives_no_event_record():
    recs = supply.unlock_events(["ev-fixture"], "2000-01-01", "2100-01-01", now=NOW)
    assert all(not r.id.endswith(":rate") for r in recs)


def test_schedule_coverage_states_and_covered_dates():
    cov = supply.schedule_coverage(NOW)
    c = cov["ev-fixture"]
    assert (c.state, c.covered_from, c.covered_to) == ("has-schedule", "2026-12-05", "2027-06-01")
    assert c.prov.source_id == "curated-unlock-schedules"
