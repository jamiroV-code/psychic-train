"""Phase 1 (RFC-001) tests for calendar-aware staleness and gap classification."""
from __future__ import annotations

from datetime import date, datetime, timezone

from api.data.freshness_calendars import (
    detect_series_gaps,
    expected_latest_date,
    is_dataset_stale,
)


def test_xnys_weekend_and_holiday_do_not_false_alarm():
    # Thanksgiving 2026-11-26 is an NYSE holiday; Friday 2026-11-27 14:00Z is before Friday's close
    now_fri_early = datetime(2026, 11, 27, 14, 0, tzinfo=timezone.utc)
    assert expected_latest_date("xnys_cash", now_fri_early) == date(2026, 11, 25)
    assert is_dataset_stale("xnys_cash", date(2026, 11, 25), now_fri_early) is False

    # Sunday 2026-11-29 after Friday 2026-11-27 close
    now_sun = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)
    assert expected_latest_date("xnys_cash", now_sun) == date(2026, 11, 27)
    assert is_dataset_stale("xnys_cash", date(2026, 11, 27), now_sun) is False
    assert is_dataset_stale("xnys_cash", date(2026, 11, 25), now_sun) is True


def test_macro_lag_2bd_respects_weekends_and_federal_holidays():
    # Friday 2026-11-27 (Thanksgiving 2026-11-26 was Thursday -> 2 federal BDs back is Tue 2026-11-24)
    now_fri = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
    assert expected_latest_date("macro_lag_2bd", now_fri) == date(2026, 11, 24)
    assert is_dataset_stale("macro_lag_2bd", date(2026, 11, 24), now_fri) is False
    assert is_dataset_stale("macro_lag_2bd", date(2026, 11, 20), now_fri) is True


def test_crypto_24x7_and_daily_utc_window_staleness():
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    assert is_dataset_stale("crypto_24x7", datetime(2026, 12, 4, 11, 0, tzinfo=timezone.utc), now, timeframe="1h") is False
    assert is_dataset_stale("crypto_24x7", datetime(2026, 12, 4, 8, 0, tzinfo=timezone.utc), now, timeframe="1h") is True
    assert expected_latest_date("daily_utc_window", now) == date(2026, 12, 3)
    assert is_dataset_stale("daily_utc_window", date(2026, 12, 3), now) is False
    assert is_dataset_stale("daily_utc_window", date(2026, 12, 1), now) is True


def test_detect_series_gaps_separates_backfillable_vs_forward_only():
    # Backfillable crypto series missing 2026-12-02
    rep_backfill = detect_series_gaps(
        ["2026-12-01", "2026-12-03"],
        start_date="2026-12-01",
        end_date="2026-12-03",
        calendar_profile="crypto_24x7",
        recovery_mode="backfillable",
    )
    assert rep_backfill.internal_gaps == ["2026-12-02"]
    assert rep_backfill.backfillable == ["2026-12-02"]
    assert rep_backfill.permanent_gaps == []
    assert rep_backfill.should_retry_history is True

    # Forward-only archive missing 2026-12-02 -> permanent gap, zero historical retry
    rep_fwd = detect_series_gaps(
        ["2026-12-01", "2026-12-03"],
        start_date="2026-12-01",
        end_date="2026-12-03",
        calendar_profile="daily_utc_window",
        recovery_mode="forward_only",
    )
    assert rep_fwd.internal_gaps == []
    assert rep_fwd.backfillable == []
    assert rep_fwd.permanent_gaps == ["2026-12-02"]
    assert rep_fwd.should_retry_history is False

    # XNYS cash calendar ignores Thanksgiving + weekend when checking gaps
    rep_xnys = detect_series_gaps(
        ["2026-11-25", "2026-11-27"],
        start_date="2026-11-25",
        end_date="2026-11-29",
        calendar_profile="xnys_cash",
        recovery_mode="backfillable",
    )
    assert rep_xnys.internal_gaps == []
    assert rep_xnys.permanent_gaps == []
