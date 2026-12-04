"""Catchup is source-specific, never a cash-only native worker injection."""
from datetime import date
import pandas as pd
import pytest
from api.data import equities_refresh as refresh, equities_prices as prices, lse_adapter
from api.tests import equities_fixtures as fx


@pytest.fixture(autouse=True)
def isolated(isolated_cache, monkeypatch):
    refresh._source_due.clear()
    monkeypatch.delenv("LSE_API_KEY", raising=False)


def test_cash_forming_fetch_requires_due_catchup_but_final_fetch_does_not(monkeypatch):
    monkeypatch.setenv("LSE_API_KEY", fx.SYNTHETIC_CREDENTIAL)
    now = pd.Timestamp("2026-10-13T12:00Z")
    fx.seed("NVDA", date(2026, 10, 12), 120, fetched_at=pd.Timestamp("2026-10-12T20:30Z"))
    assert refresh._secondary_due("NVDA", "lse", now)
    fx.seed("NVDA", date(2026, 10, 12), 120, fetched_at=pd.Timestamp("2026-10-12T21:01Z"))
    assert not refresh._secondary_due("NVDA", "lse", now)
    result, _ = prices.read_ticker("NVDA", now=now).read("1d")
    assert len(result.df) == 120 and result.source == "lse"


def test_missing_key_only_disables_secondary_and_missing_reference_is_due():
    now = pd.Timestamp("2026-11-27T17:30Z")
    assert not refresh._secondary_due("NVDA", "lse", now)
    assert refresh._secondary_due("DXY", "ecb", now)
    assert not refresh._secondary_due("NVDA", "ecb", now)


def test_failed_reference_retains_cache_and_has_own_retry_allowance(monkeypatch):
    import httpx
    now = pd.Timestamp("2026-11-27T17:30Z")
    original = prices.refresh_synthetic
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(503))) as client:
        monkeypatch.setattr(prices, "refresh_synthetic", lambda ticker, now: original(ticker, now=now, client=client))
        result = refresh._secondary_refresh("DXY", "ecb", now)
    assert result.status == "unavailable"
    assert refresh._source_due[("DXY", "ecb")]["error"] == "network-error"
    assert not refresh._secondary_due("DXY", "ecb", now + pd.Timedelta(minutes=15))
    assert refresh._secondary_due("DXY", "ecb", now + pd.Timedelta(hours=1))
    assert prices.read_ticker("DXY", now=now).read("1d")[0].df.empty
