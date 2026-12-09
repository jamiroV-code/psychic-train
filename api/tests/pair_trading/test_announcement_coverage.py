"""`announcement_coverage` (Phase 05a Step F; REF 11.4, design decision 10a): spans and gaps from the run log."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from api.analytics.pair_trading import headlines as hl
from api.data.pair_trading import headline_store, sources

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _iso_cache(isolated_cache):
    return isolated_cache


def test_every_05a_source_is_reported_and_a_never_collected_one_has_no_span():
    cov = hl.announcement_coverage(NOW)
    assert set(cov) == set(hl.ANNOUNCEMENT_SOURCES) and len(cov) == 8              # 05a sources only (05b)
    c = cov["status-kraken"]
    assert (c.first_collected_at, c.last_collected_at, c.gaps, c.span, c.state) == (
        None, None, [], "not-covered", "not-collected-yet")


def test_first_last_and_a_gap_longer_than_the_threshold():
    for at, ok in (("2026-12-09T08:00:00Z", True), ("2026-12-09T08:05:00Z", True), ("2026-12-09T08:10:00Z", False),
                   ("2026-12-09T09:00:00Z", True), ("2026-12-09T09:05:00Z", True)):
        headline_store.record_run("bybit-announcements", at, ok=ok)
    c = hl.announcement_coverage(NOW)["bybit-announcements"]
    assert (c.first_collected_at, c.last_collected_at, c.span) == ("2026-12-09T08:00:00Z", "2026-12-09T09:05:00Z",
                                                                  "covered")
    assert [(g.start, g.end) for g in c.gaps] == [("2026-12-09T08:05:00Z", "2026-12-09T09:00:00Z")]   # > 900 s


def test_instruments_baseline_only_span_then_covered():
    headline_store.record_run("bybit-instrument-changes", "2026-12-09T08:00:00Z", ok=True, baseline=True)
    c = hl.announcement_coverage(NOW)["bybit-instrument-changes"]
    assert (c.span, c.baseline_at) == ("baseline-only", "2026-12-09T08:00:00Z")
    headline_store.record_run("bybit-instrument-changes", "2026-12-09T08:15:00Z", ok=True)
    assert hl.announcement_coverage(NOW)["bybit-instrument-changes"].span == "covered"


def test_state_comes_from_the_source_status():
    sources.record_status("status-base", ok=False, at="2026-12-09T11:00:00Z", reason="source_unavailable")
    assert hl.announcement_coverage(NOW)["status-base"].state == "unavailable"
