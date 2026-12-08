"""Revisions across archived days (Phase 06 S2-D2; decision 5; REF 12.2), incl. the D1 gap case (days 1, 2, 11)."""
from __future__ import annotations

from datetime import date, datetime, timezone

from api.analytics.pair_trading import supply, unlock_revisions as ur
from api.scripts.pair_trading_seed.supply import approve, entry, event, rate_row, write_curated_day
from api.tests.pair_trading.test_unlock_kinds import allow_display

D1, D2, D3 = date(2026, 11, 27), date(2026, 11, 28), date(2026, 12, 7)
NOW = datetime(2026, 12, 8, 6, 0, tzinfo=timezone.utc)
CID = "rev-fixture"


def _e(events, on="2026-11-26"):
    return approve(entry(CID, "RVX", "has-schedule", events), on)


def test_all_four_changes_once_each_with_date_first_seen_and_both_values():
    early = [event("moves", date="2026-12-10"), event("grows", tokens="100"), event("goes")]
    late = [event("moves", date="2026-12-24", checked_at="2026-11-27"), event("grows", tokens="150"),
            event("comes")]
    revs = ur.diff(CID, _e(early), _e(late), D1, D2)
    assert sorted(r.change for r in revs) == ["added", "moved", "removed", "resized"]
    by = {r.change: r for r in revs}
    assert all(r.first_seen_on == "2026-11-28" and r.earlier_on == "2026-11-27" and r.gap_days == 0 for r in revs)
    assert (by["moved"].earlier.date, by["moved"].later.date) == ("2026-12-10", "2026-12-24")
    assert by["moved"].later_checked_at == "2026-11-27"
    assert (by["resized"].earlier.tokens, by["resized"].later.tokens) == ("100", "150")
    assert by["removed"].later is None and by["added"].earlier is None


def test_date_and_amount_changed_together_give_one_moved_and_one_resized_and_identical_copies_nothing():
    a, b = [event("x", date="2026-12-10", tokens="1")], [event("x", date="2026-12-11", tokens="2")]
    assert sorted(r.change for r in ur.diff(CID, _e(a), _e(b), D1, D2)) == ["moved", "resized"]
    assert ur.diff(CID, _e(a), _e(a), D1, D2) == []


def test_rate_row_changes_and_shape_change():
    a, b = [rate_row("r", rate="5")], [rate_row("r", rate="4", valid_from="2026-11-27")]
    (r,) = ur.diff(CID, {"events": a}, {"events": b}, D1, D2)
    assert (r.change, r.earlier.rate_percent, r.later.rate_percent) == ("resized", "5", "4")
    text_only = [dict(rate_row("r", rate="5"), rate_text="Issuance stays 5% per year")]
    assert ur.diff(CID, {"events": a}, {"events": text_only}, D1, D2) == []
    shape = ur.diff(CID, {"events": a}, {"events": [event("r")]}, D1, D2)
    assert [x.change for x in shape] == ["removed", "added"]


def test_archive_gap_is_recorded_and_no_revision_is_dated_inside_it():
    """D1 on the live archive: days 2026-11-27, 2026-11-28, then 2026-12-07 (8 days missing)."""
    allow_display()
    write_curated_day(D1, {CID: _e([event("a", tokens="100")])})
    write_curated_day(D2, {CID: _e([event("a", tokens="120")])})
    write_curated_day(D3, {CID: _e([event("a", tokens="120")])})
    h = ur.history(CID, NOW)
    assert [(g.kind, g.start, g.end, g.days) for g in h.gaps] == [("archive_gap", "2026-11-29", "2026-12-06", 8)]
    assert [(r.change, r.earlier_on, r.first_seen_on) for r in h.revisions] == [
        ("resized", "2026-11-27", "2026-11-28")]                   # only the consecutive pair; nothing across
    gap_days = {f"2026-11-{d}" for d in range(29, 31)} | {f"2026-12-0{d}" for d in range(1, 7)}
    assert not any(r.first_seen_on in gap_days for r in h.revisions)


def test_change_found_across_the_gap_is_dated_on_the_later_archive_day_with_the_gap_counted():
    allow_display()
    write_curated_day(D2, {CID: _e([event("a", tokens="120")])})
    write_curated_day(D3, {CID: _e([event("a", tokens="130")])})
    (r,) = ur.history(CID, NOW).revisions
    assert (r.first_seen_on, r.earlier_on, r.gap_days) == ("2026-12-07", "2026-11-28", 8)


def test_not_effective_day_is_stated_and_skipped():
    allow_display()
    write_curated_day(D1, {CID: _e([event("a", tokens="100")])})
    pending = entry(CID, "RVX", "has-schedule", [event("a", tokens="999")])      # proposed: not effective
    write_curated_day(D2, {CID: pending})
    write_curated_day(date(2026, 11, 29), {CID: _e([event("a", tokens="110")])})
    h = ur.history(CID, NOW)
    assert [(g.kind, g.start, g.days) for g in h.gaps] == [("not_effective", "2026-11-28", 1)]
    (r,) = h.revisions
    assert (r.earlier.tokens, r.later.tokens, r.first_seen_on) == ("100", "110", "2026-11-29")
    assert r.gap_days == 0                     # 11-28 was archived (not effective), not a day without archive


def test_events_before_the_first_effective_snapshot_are_reconstructed_and_revision_reaches_the_timeline():
    allow_display()
    write_curated_day(D1, {CID: _e([event("old", date="2026-11-01"), event("new", date="2027-01-05")])})
    write_curated_day(D2, {CID: _e([event("old", date="2026-11-01"), event("new", date="2027-01-09")])})
    r = supply.unlocks(CID, "RVX", NOW)
    by = {e.event_id: e for e in r.events}
    assert by["old"].reconstructed_from == "2026-11-27" and by["new"].reconstructed_from is None
    assert r.schedule_recorded_on == "2026-11-28" and by["new"].date == "2027-01-09"
    (rec,) = supply.unlock_events([CID], "2027-01-01", "2027-02-01", now=NOW)
    assert rec.revision == "moved"
