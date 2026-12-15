"""WP1 Step 12: P1a committed budget_shares.json rows and quota simulation (AC-6, FR-13)."""

from __future__ import annotations

import math
from datetime import datetime, timezone

import pytest

from api.data.pair_trading import budget
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_binance_futures_data_row():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    r = rows["binance_futures_data"]
    assert r.unit == "requests"
    assert r.windows[0].window_seconds == 300
    assert r.windows[0].documented_limit == 1000
    assert r.windows[0].share == 900
    assert r.halt == "utc-day"
    assert r.added_by == "narrative-p1a"
    assert r.approved_on == "2026-12-14"
    assert r.limit_ref and r.approval_ref


def test_dexscreener_row():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    r = rows["dexscreener"]
    assert r.unit == "requests"
    assert r.windows[0].window_seconds == 60
    assert r.windows[0].documented_limit == 300
    assert r.windows[0].share == 240
    assert r.halt == "utc-day"
    assert r.added_by == "narrative-p1a"
    assert r.approved_on == "2026-12-14"
    assert r.limit_ref and r.approval_ref


def test_existing_rows_are_unchanged():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    for host, share, win in (
        ("api.hyperliquid.xyz", 120, 60),
        ("fapi.binance.com", 240, 60),
        ("api.binance.com", 1200, 60),
    ):
        r = rows[host]
        assert (r.windows[0].share, r.windows[0].window_seconds) == (share, win)
        assert r.halt is None


def test_every_key_passes_validate_key_name():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    for key in rows:
        budget.validate_key_name(key)


@pytest.mark.parametrize("n_coins", [100, 150, 200, 300])
def test_p1a_call_counts_stay_under_every_window(n_coins: int, isolated_cache):
    now = [datetime(2026, 12, 15, 7, 40, tzinfo=timezone.utc).timestamp()]

    def clock() -> float:
        return now[0]

    def sleep(dt: float) -> None:
        now[0] += max(dt, 0.01)

    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)

    # 1. Binance: 3*N calls on binance_futures_data + 1 weight-10 premiumIndex on fapi.binance.com
    for _ in range(3 * n_coins):
        res = budget.acquire("binance_futures_data", 1, caller="perp_oi", timeout_s=5.0, clock=clock, sleep=sleep)
        assert isinstance(res, budget.Grant)
        now[0] += 0.05
    assert budget.usage("binance_futures_data", clock=clock)["used"] <= rows["binance_futures_data"].windows[0].share
    assert isinstance(budget.acquire("fapi.binance.com", 10, caller="perp_oi", timeout_s=5.0, clock=clock, sleep=sleep), budget.Grant)

    # 2. Hyperliquid: 1 weight-20 POST on api.hyperliquid.xyz
    assert isinstance(budget.acquire("api.hyperliquid.xyz", 20, caller="perp_oi", timeout_s=5.0, clock=clock, sleep=sleep), budget.Grant)

    # 3. DexScreener: ceil(N * 1.3) calls on dexscreener
    dex_calls = math.ceil(n_coins * 1.3)
    for _ in range(dex_calls):
        res = budget.acquire("dexscreener", 1, caller="dex_activity", timeout_s=65.0, clock=clock, sleep=sleep)
        assert isinstance(res, budget.Grant)
        now[0] += 0.2
    assert budget.usage("dexscreener", clock=clock)["used"] <= rows["dexscreener"].windows[0].share


def test_a_429_on_binance_futures_data_halts_until_00_00_utc(isolated_cache):
    now = [datetime(2026, 12, 15, 7, 40, tzinfo=timezone.utc).timestamp()]
    midnight = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc).timestamp()

    assert isinstance(budget.acquire("binance_futures_data", 1, caller="perp_oi", timeout_s=5.0, clock=lambda: now[0]), budget.Grant)
    budget.report("binance_futures_data", used_weight_header=None, status=429, clock=lambda: now[0])

    ref = budget.acquire("binance_futures_data", 1, caller="perp_oi", timeout_s=0.0, clock=lambda: now[0])
    assert isinstance(ref, budget.Refused)
    assert ref.reason == "halted" and ref.retry_at == midnight

    now[0] = midnight - 1.0
    ref2 = budget.acquire("binance_futures_data", 1, caller="perp_oi", timeout_s=0.0, clock=lambda: now[0])
    assert isinstance(ref2, budget.Refused)

    now[0] = midnight
    assert isinstance(budget.acquire("binance_futures_data", 1, caller="perp_oi", timeout_s=0.0, clock=lambda: now[0]), budget.Grant)
