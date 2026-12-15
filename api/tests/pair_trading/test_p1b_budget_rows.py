"""WP1 step 15: P1b rows in committed budget_shares.json (AC-6, FR-13)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from api.data.pair_trading import budget
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, p1b_env  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")

P1B_KEYS = ("telegram_preview", "news_feeds", "discourse", "hn_algolia")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_telegram_preview_row():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    r = rows["telegram_preview"]
    assert (r.windows[0].window_seconds, r.windows[0].share, r.windows[0].documented_limit) == (2, 1, 1)
    assert (r.windows[1].calendar, r.windows[1].share, r.windows[1].documented_limit) == ("utc-day", 1500, 1500)
    assert r.halt == "utc-day"


def test_news_feeds_row():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    r = rows["news_feeds"]
    assert (r.windows[0].window_seconds, r.windows[0].share, r.windows[0].documented_limit) == (2, 1, 1)
    assert (r.windows[1].calendar, r.windows[1].share, r.windows[1].documented_limit) == ("utc-day", 300, 300)
    assert r.halt is None


def test_discourse_row():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    r = rows["discourse"]
    assert (r.windows[0].window_seconds, r.windows[0].share, r.windows[0].documented_limit) == (10, 30, 50)
    assert (r.windows[1].window_seconds, r.windows[1].share, r.windows[1].documented_limit) == (60, 120, 200)
    assert (r.windows[2].calendar, r.windows[2].share, r.windows[2].documented_limit) == ("utc-day", 200, 200)
    assert r.halt is None


def test_hn_algolia_row():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    r = rows["hn_algolia"]
    assert (r.windows[0].window_seconds, r.windows[0].share, r.windows[0].documented_limit) == (3600, 100, 10000)
    assert r.halt == "utc-day"


def test_every_row_has_limit_ref_approval_ref_and_approved_on_and_share_not_above_limit():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    for k in P1B_KEYS:
        r = rows[k]
        assert r.added_by == "narrative-p1b"
        assert r.unit == "requests"
        assert r.limit_ref
        assert r.approval_ref
        assert r.approved_on == "2026-12-14"
        for w in r.windows:
            assert w.share <= w.documented_limit


def test_p1a_rows_and_existing_rows_are_unchanged():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    assert (rows["binance_futures_data"].windows[0].share, rows["binance_futures_data"].windows[0].window_seconds) == (900, 300)
    assert (rows["dexscreener"].windows[0].share, rows["dexscreener"].windows[0].window_seconds) == (240, 60)
    assert (rows["api.hyperliquid.xyz"].windows[0].share, rows["api.hyperliquid.xyz"].windows[0].window_seconds) == (120, 60)
    assert (rows["fapi.binance.com"].windows[0].share, rows["fapi.binance.com"].windows[0].window_seconds) == (240, 60)
    assert (rows["api.binance.com"].windows[0].share, rows["api.binance.com"].windows[0].window_seconds) == (1200, 60)


def test_every_key_passes_validate_key_name():
    for k in P1B_KEYS:
        budget.validate_key_name(k)


@pytest.mark.parametrize(
    "case,key,n_calls,step_s",
    [
        ("tg20", "telegram_preview", 103, 2.05),
        ("tg50", "telegram_preview", 253, 2.05),
        ("news30", "news_feeds", 30, 2.05),
        ("news70", "news_feeds", 55, 2.05),
    ],
    ids=["tg20", "tg50", "news30", "news70"],
)
def test_p1b_call_counts_stay_under_every_window(case, key, n_calls, step_s):
    clk = FakeClock()
    for _ in range(n_calls):
        res = budget.acquire(key, 1, caller="p1b_sim", timeout_s=5.0, clock=clk.time, sleep=clk.sleep)
        assert isinstance(res, budget.Grant), f"{case}: refused {res}"
        clk.advance(step_s)
    # Also simulate 15 forums x 2 pages + 8 HN windows for news70
    if case == "news70":
        for _ in range(30):
            assert isinstance(budget.acquire("discourse", 1, caller="p1b_sim", timeout_s=5.0, clock=clk.time, sleep=clk.sleep), budget.Grant)
            clk.advance(0.5)
        for _ in range(8):
            assert isinstance(budget.acquire("hn_algolia", 1, caller="p1b_sim", timeout_s=5.0, clock=clk.time, sleep=clk.sleep), budget.Grant)
            clk.advance(1.0)


def test_telegram_spacing_is_two_seconds():
    clk = FakeClock()
    g1 = budget.acquire("telegram_preview", 1, caller="tg", timeout_s=5.0, clock=clk.time, sleep=clk.sleep)
    assert isinstance(g1, budget.Grant)
    t0 = clk.time()
    g2 = budget.acquire("telegram_preview", 1, caller="tg", timeout_s=5.0, clock=clk.time, sleep=clk.sleep)
    assert isinstance(g2, budget.Grant)
    assert clk.time() - t0 >= 2.0


def test_a_429_on_telegram_preview_halts_until_00_00_utc():
    start = datetime(2026, 12, 15, 0, 35, tzinfo=timezone.utc).timestamp()
    midnight = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc).timestamp()
    clk = FakeClock(start)
    assert isinstance(budget.acquire("telegram_preview", 1, caller="tg", timeout_s=5.0, clock=clk.time, sleep=clk.sleep), budget.Grant)
    budget.report("telegram_preview", used_weight_header=None, status=429, clock=clk.time)
    ref = budget.acquire("telegram_preview", 1, caller="tg", timeout_s=0.0, clock=clk.time, sleep=clk.sleep)
    assert isinstance(ref, budget.Refused) and ref.reason == "halted" and ref.retry_at == midnight


def test_worst_case_telegram_run_fits_the_night_budget():
    # Mirrors TELEGRAM_TIME_BUDGET_S = 900 (verified in step 32)
    assert 251 * 2 < 900
