"""History token is checked before every append, not just before opening a file."""
import datetime as dt

import pytest

from api.data.perp import daily_store as store


@pytest.mark.parametrize("kind", ["events", "daily"])
def test_history_token_loss_between_rows_prevents_next_write(kind):
    now = dt.datetime(2026, 1, 10, tzinfo=dt.timezone.utc)
    checks = iter([True, True, False])  # file boundary, first append, second append
    guard = lambda: next(checks)
    if kind == "events":
        rows = [(now - dt.timedelta(days=2), "0.001"), (now - dt.timedelta(days=1), "0.002")]
        result = store.append_events("Binance", "BTC", rows, now, guard=guard)
        assert len(store.read_events("Binance", "BTC").events) == 1
    else:
        rows = [(dt.date(2026, 1, 2), "100", 1), (dt.date(2026, 1, 3), "101", 1)]
        result = store.append_daily("Bybit", "BTC", "open_interest", rows, now, guard=guard)
        assert len(store.read_daily("Bybit", "BTC", "open_interest", now).rows) == 1
    assert result.written == 1 and result.failed
    assert store.PROBLEM_RUN_LOCK_LOST in result.problems
