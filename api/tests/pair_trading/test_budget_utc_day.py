"""WP5 Step 49: utc-day window, halt: utc-day, and rolling windows[0] invariant (AC-6, FR-13)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from api.data.pair_trading import budget
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _write_shares(tmp_path, monkeypatch, hosts: dict):
    p = tmp_path / "shares.json"
    p.write_text(json.dumps({"hosts": hosts}), encoding="utf-8")
    monkeypatch.setattr(budget, "SHARES_PATH", p)


def _monid_row(**overrides) -> dict:
    row = {
        "unit": "requests",
        "share": 45,
        "documented_limit": 45,
        "window_seconds": 3600,
        "halt": "utc-day",
        "windows": [{"window": "utc-day", "share": 5, "documented_limit": 200}],
        "limit_ref": "test",
        "added_by": "p0",
        "approval_ref": "test",
        "approved_on": "2026-12-14",
    }
    row.update(overrides)
    return row


def test_utc_day_window_counts_from_00_00_utc(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"monid": _monid_row()})
    t0 = datetime(2026, 12, 14, 23, 50, tzinfo=timezone.utc).timestamp()
    for i in range(5):
        g = budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: t0 + i)
        assert isinstance(g, budget.Grant)
    ref = budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: t0 + 10)
    assert isinstance(ref, budget.Refused) and ref.reason == "daily-budget-reached"


def test_utc_day_window_resets_at_midnight_with_a_fake_clock(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"monid": _monid_row()})
    t0 = datetime(2026, 12, 14, 23, 59, 50, tzinfo=timezone.utc).timestamp()
    for i in range(5):
        assert isinstance(budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: t0 + i), budget.Grant)
    midnight = datetime(2026, 12, 15, 0, 0, 0, tzinfo=timezone.utc).timestamp()
    assert isinstance(budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: midnight), budget.Grant)


def test_utc_day_full_refuses_at_once_with_daily_budget_reached_and_retry_at_midnight(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"monid": _monid_row()})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    for _ in range(5):
        assert isinstance(budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: t0), budget.Grant)
    slept = []
    ref = budget.acquire("monid", 1, caller="test", timeout_s=10.0, clock=lambda: t0, sleep=slept.append)
    assert isinstance(ref, budget.Refused) and ref.reason == "daily-budget-reached"
    assert ref.retry_at == datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc).timestamp()
    assert slept == []


def test_rolling_and_day_windows_must_both_fit(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"monid": _monid_row(share=2, documented_limit=45,
                                                              windows=[{"window": "utc-day", "share": 5, "documented_limit": 200}])})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    assert isinstance(budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: t0), budget.Grant)
    assert isinstance(budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: t0), budget.Grant)
    # Day still has 3 left, but rolling 3600s share=2 is full -> share-exhausted
    ref = budget.acquire("monid", 1, caller="test", timeout_s=0.0, clock=lambda: t0)
    assert isinstance(ref, budget.Refused) and ref.reason == "share-exhausted"


def test_halt_utc_day_stops_the_key_until_00_00_utc_on_418_or_429(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"monid": _monid_row()})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    midnight = datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc).timestamp()
    budget.report("monid", used_weight_header=None, status=429, clock=lambda: t0)

    ref1 = budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: t0 + 1)
    assert isinstance(ref1, budget.Refused) and ref1.reason == "halted" and ref1.retry_at == midnight

    ref2 = budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: midnight - 1)
    assert isinstance(ref2, budget.Refused) and ref2.reason == "halted"

    g = budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: midnight)
    assert isinstance(g, budget.Grant)


def test_rows_without_halt_keep_the_existing_backoff(isolated_cache, tmp_path, monkeypatch):
    row = _monid_row()
    row.pop("halt")
    _write_shares(tmp_path, monkeypatch, {"monid": row})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    budget.report("monid", used_weight_header=None, status=429, clock=lambda: t0)
    ref = budget.acquire("monid", 1, caller="test", timeout_s=0.1, clock=lambda: t0 + 1)
    assert isinstance(ref, budget.Refused) and ref.reason == "halted" and ref.retry_at == t0 + 60.0


def test_snapshot_still_reports_the_monthly_window_for_coingecko(isolated_cache):
    snap = budget.snapshot()
    cg = snap["api.coingecko.com"]
    assert cg.month_share is not None and cg.month_used == 0


def test_bad_window_kind_and_halt_value_fail_loudly(tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"bad": _monid_row(halt="forever")})
    with pytest.raises(budget.BudgetConfigError, match="bad"):
        budget.load_shares()

    _write_shares(tmp_path, monkeypatch, {"bad": _monid_row(windows=[{"window": "utc-week", "share": 1, "documented_limit": 10}])})
    with pytest.raises(budget.BudgetConfigError, match="bad"):
        budget.load_shares()


def test_a_row_whose_first_window_is_not_rolling_is_refused(tmp_path, monkeypatch):
    bad1 = {
        "unit": "requests", "window": "utc-day", "share": 5, "documented_limit": 200,
        "limit_ref": "x", "added_by": "p0", "approval_ref": "x", "approved_on": "2026-12-14",
    }
    _write_shares(tmp_path, monkeypatch, {"bad_first": bad1})
    with pytest.raises(budget.BudgetConfigError, match="bad_first"):
        budget.load_shares()


def test_every_committed_row_has_a_rolling_first_window():
    rows = budget.load_shares()
    for host, row in rows.items():
        assert row.windows[0].window_seconds is not None and row.windows[0].calendar is None, host
