"""Project-statement flags (Phase 06 S2-C4; decision 8; REF 12.3): passed through, never invented, never change
tokens or dates."""
from __future__ import annotations

from datetime import date, datetime, timezone

from api.analytics.pair_trading import supply
from api.data.pair_trading import unlock_schedules
from api.scripts.pair_trading_seed.supply import approve, entry, event, write_curated_day
from api.tests.pair_trading.test_unlock_kinds import allow_display

DAY = date(2026, 11, 27)
NOW = datetime(2026, 11, 28, 6, 0, tzinfo=timezone.utc)


def test_flag_with_basis_and_link_passes_through_unchanged_and_changes_nothing_else():
    allow_display()
    flagged = event("move", flag=("treasury_transfer", False), tokens="777", date="2026-12-03")
    plain = event("plain", tokens="777", date="2026-12-03")
    write_curated_day(DAY, {"flag-fixture": approve(entry("flag-fixture", "FGX", "has-schedule", [flagged, plain]),
                                                    "2026-11-26")})
    by = {e.event_id: e for e in supply.unlocks("flag-fixture", "FGX", NOW).events}
    assert by["move"].treasury_transfer is False and by["move"].relocked is None
    assert (by["move"].flag_basis, by["move"].flag_source_url) == ("project-statement", flagged["flag_source_url"])
    assert (by["move"].tokens, by["move"].date) == (by["plain"].tokens, by["plain"].date) == ("777", "2026-12-03")
    assert (by["plain"].treasury_transfer, by["plain"].relocked, by["plain"].flag_basis) == (None, None, None)


def test_flag_without_basis_is_rejected_by_the_validator_so_nothing_is_shown():
    allow_display()
    bad = event("move")
    bad["treasury_transfer"] = True
    e = approve(entry("noflag-fixture", "NFX", "has-schedule", [bad]), "2026-11-26")
    assert unlock_schedules.validate_entry(e, coin_ids={"noflag-fixture"}, today=DAY)
    write_curated_day(DAY, {"noflag-fixture": e})
    r = supply.unlocks("noflag-fixture", "NFX", NOW)
    assert r.events == [] and r.curation.reason == "awaiting-review"
