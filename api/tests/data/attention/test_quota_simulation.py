"""Quota simulation over the six P0-P2 program budget rows (T-09)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from api.data.pair_trading import budget
from api.tests.network_guard import deny_network

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "program_budget_shares.json"

DOCUMENTED_LIMITS = {
    "monid": 45,
    "binance_futures_data": 1000,
    "hyperliquid": 1200,
    "github_graphql": 5000,
    "youtube_units": 10000,
    "telegram_preview": 1,
}

BASE_DAILY_CALLS_150 = {
    "monid": (150, 1),
    "binance_futures_data": (60, 1),
    "hyperliquid": (30, 2),
    "github_graphql": (150, 1),
    "youtube_units": (20, 100),
    "telegram_preview": (40, 1),
}


@pytest.fixture(autouse=True)
def _block_network(monkeypatch):
    deny_network(monkeypatch)


def _load_raw() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_each_fixture_row_share_is_at_most_its_documented_limit():
    raw = _load_raw()
    hosts = raw["hosts"]
    assert set(hosts.keys()) == set(DOCUMENTED_LIMITS.keys())
    for key, row in hosts.items():
        assert row["share"] <= DOCUMENTED_LIMITS[key]
        assert row["documented_limit"] <= DOCUMENTED_LIMITS[key]


def test_each_fixture_row_has_an_approval_ref():
    raw = _load_raw()
    for key, row in raw["hosts"].items():
        ref = row.get("approval_ref", "")
        assert isinstance(ref, str) and ref.startswith("SPEC-B7-"), key


def test_every_fixture_row_loads_and_has_rolling_first_window():
    rows = budget.load_shares(FIXTURE_PATH)
    assert set(rows.keys()) == set(DOCUMENTED_LIMITS.keys())
    for key, row in rows.items():
        assert row.windows[0].calendar is None, key
        assert (row.windows[0].window_seconds or 0) > 0, key


@pytest.mark.parametrize("universe_size", [100, 150, 200, 300])
def test_daily_quota_simulation_never_exceeds_any_window(
    universe_size: int, isolated_cache, tmp_path: Path, monkeypatch
):
    shares_path = tmp_path / "shares.json"
    shares_path.write_text(FIXTURE_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(budget, "SHARES_PATH", shares_path)

    rows = budget.load_shares(shares_path)
    now = [1_765_000_000.0]  # 2025-12-06 ~03:06:40 UTC

    def fake_clock() -> float:
        return now[0]

    def fake_sleep(dt: float) -> None:
        now[0] += max(dt, 0.01)

    for key, (base_calls, weight) in BASE_DAILY_CALLS_150.items():
        total_calls = max(1, math.ceil(base_calls * universe_size / 150))
        granted = 0
        refused_reasons: list[str] = []
        row = rows[key]

        for _ in range(total_calls):
            res = budget.acquire(
                key,
                weight,
                caller="attention",
                timeout_s=5.0,
                clock=fake_clock,
                sleep=fake_sleep,
            )
            if isinstance(res, budget.Refused):
                assert res.reason in {
                    budget.DAILY_REASON,
                    "monthly-budget-reached",
                    "halted",
                    "remote-exhausted",
                    "share-exhausted",
                    "window-exhausted",
                }
                refused_reasons.append(res.reason)
            else:
                granted += 1
            now[0] += 3.0

            snap = budget.usage(key, clock=fake_clock)
            assert snap["used"] <= row.windows[0].share
            state = budget._norm(budget._read(key), row, fake_clock())
            for w in row.windows:
                if w.calendar == "utc-day":
                    used = budget._day_used(state, fake_clock())
                elif w.calendar == "utc-month":
                    used = int(state.get("month_used", 0))
                else:
                    used, _ = budget._used(state, w, fake_clock(), False)
                assert used <= w.share, f"{key} window {w} exceeded: {used} > {w.share}"

        assert granted + len(refused_reasons) == total_calls
