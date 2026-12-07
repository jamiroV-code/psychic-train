"""S9A: equities refresh (sequential, isolated, never raises, no secret in
logs) and its status. Fetches are injected; no real network or key."""
from __future__ import annotations

import json
import logging
import threading
from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest

from api.data import equities_refresh, equities_store, lse_adapter
from api.tests import equities_fixtures as fx

NOW = pd.Timestamp("2026-10-13T12:00:00Z")
END = date(2026, 10, 12)


@pytest.fixture(autouse=True)
def _isolate(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_EQUITIES_PATH", str(tmp_path / "equities.json"))
    monkeypatch.setenv("SCREENER_LAYOUT_PATH", str(tmp_path / "layout.json"))
    monkeypatch.delenv("LSE_API_KEY", raising=False)
    yield
    assert equities_refresh.wait_until_idle(5.0)


def _ok(ticker):
    return SimpleNamespace(symbol=ticker, status="ok")


def test_refresh_ticker_uses_injected_fetch():
    seen = []
    result = equities_refresh.refresh_ticker("AAPL", fetch=lambda t: seen.append(t) or _ok(t))
    assert seen == ["AAPL"] and result.status == "ok"


def test_refresh_ticker_isolates_exception_and_logs_no_secret(caplog, monkeypatch):
    monkeypatch.setenv("LSE_API_KEY", fx.SYNTHETIC_CREDENTIAL)

    def boom(ticker):
        raise RuntimeError(f"GET {lse_adapter.BASE_URL}?k={fx.SYNTHETIC_CREDENTIAL}")

    with caplog.at_level(logging.DEBUG):
        assert equities_refresh.refresh_ticker("AAPL", fetch=boom) is None
    assert "RuntimeError" in caplog.text
    assert fx.SYNTHETIC_CREDENTIAL not in caplog.text
    assert lse_adapter.BASE_URL not in caplog.text


def test_refresh_all_is_sequential_and_isolates_each_ticker():
    for t in ("AAA", "BBB", "CCC"):
        equities_store.add_ticker(t)
    order = []

    def fetch(t):
        order.append(t)
        if t == "BBB":
            raise ValueError("boom")
        return _ok(t)

    assert equities_refresh.refresh_all(fetch=fetch) == {"ok": 2, "failed": 1}
    assert order == ["AAA", "BBB", "CCC"]


def test_default_fetch_publishes_native_without_secondary_key(monkeypatch):
    from api.data import equities_hyperliquid as native
    from api.tests.data.test_equities_hyperliquid import FixtureExchange
    monkeypatch.setattr(native, "_exchange", lambda: FixtureExchange())
    monkeypatch.setattr(lse_adapter, "_now", lambda: pd.Timestamp("2026-11-30T12:00Z"))
    assert equities_refresh.refresh_all(tickers=["ACME"]) == {"ok": 1, "failed": 0}
    assert native.capture("ACME")[1]["4h"].close.tolist() == [12, 13]


def test_refresh_inside_fresh_window_still_fetches(monkeypatch):
    monkeypatch.setenv("LSE_API_KEY", fx.SYNTHETIC_CREDENTIAL)
    fx.seed("AAPL", END, 120, fetched_at=NOW - pd.Timedelta(hours=1))
    assert lse_adapter._is_fresh("AAPL", "1d", NOW)
    transport = fx.CountingTransport(fx.candles_payload(END, 130))

    def fetch(t):
        return lse_adapter.refresh_equity(t, transport=transport, now=NOW)

    assert equities_refresh.refresh_all(tickers=["AAPL"], fetch=fetch) == {"ok": 1, "failed": 0}
    assert transport.calls == 1
    result, fetched_at = lse_adapter.read_cached_equity("AAPL", "1d", now=NOW)
    assert len(result.df) == 130 and fetched_at == NOW


def test_request_during_a_pass_is_not_lost():
    equities_store.add_ticker("AAA")
    gate, started = threading.Event(), threading.Event()
    seen = []

    def fetch(t):
        seen.append(t)
        if t == "AAA" and not started.is_set():
            started.set()
            assert gate.wait(5.0)
        return _ok(t)

    first = equities_refresh.request_refresh_now(fetch=fetch)
    assert first == {"accepted": True, "already_running": False}
    assert started.wait(5.0)
    equities_store.add_ticker("BBB")  # added mid-pass
    second = equities_refresh.request_refresh_now(fetch=fetch)
    third = equities_refresh.request_refresh_now(fetch=fetch)
    assert second == third == {"accepted": True, "already_running": True}
    gate.set()
    assert equities_refresh.wait_until_idle(5.0)
    # One more pass, not two: AAA (blocked), then AAA and BBB.
    assert seen == ["AAA", "AAA", "BBB"]


def test_status_without_key_reports_continuous_native_schedule(monkeypatch):
    monkeypatch.setattr(lse_adapter, "_now", lambda: NOW)
    body = equities_refresh.status()
    assert body["interval_seconds"] == 900
    assert body["disabled_reason"] != "missing-key"
    assert body["server_time"] == "2026-10-13T12:00:00Z"


def test_status_with_key_is_not_started_and_never_shows_the_key(monkeypatch):
    monkeypatch.setenv("LSE_API_KEY", fx.SYNTHETIC_CREDENTIAL)
    equities_store.add_ticker("AAPL")
    equities_store.add_ticker("MSFT")
    fx.seed("AAPL", date(2026, 10, 9), 80)
    fx.seed("MSFT", END, 80)
    body = equities_refresh.status(now=NOW)
    assert body["disabled_reason"] != "missing-key"
    assert body["last_bar_date"] == "2026-10-12"
    assert fx.SYNTHETIC_CREDENTIAL not in json.dumps(body)


def test_default_fetch_synthetic_dxy_fresh_cache_is_ok_and_failure_stays_unavailable(monkeypatch):
    import httpx
    from api.data import equities_hyperliquid as native, equities_prices

    now = pd.Timestamp("2026-11-27T17:30Z")
    monkeypatch.setattr(equities_refresh, "_source_due", {})
    monkeypatch.setattr(lse_adapter, "_now", lambda: now)
    monkeypatch.setattr(
        native,
        "refresh_ticker",
        lambda ticker, now=None: {"status": "unavailable", "intervals": {}, "reason": "unknown-ticker"},
    )

    # 1. Missing synthetic cache and failing ECB -> unavailable
    orig_refresh_synthetic = equities_prices.refresh_synthetic
    monkeypatch.setattr(
        equities_prices,
        "refresh_synthetic",
        lambda ticker, now=None: lse_adapter.EquityOhlcvResult(
            ticker, "1d", pd.DataFrame(columns=lse_adapter.OHLCV_COLUMNS), "unavailable", "network-error", source="ecb"
        ),
    )
    res_missing = equities_refresh._default_fetch("DXY", now=now)
    assert res_missing["status"] == "unavailable"

    # 2. Seed valid synthetic DXY cache via ECB -> ok, then clear failures & re-fetch within fresh window -> ok
    monkeypatch.setattr(equities_prices, "refresh_synthetic", orig_refresh_synthetic)
    equities_refresh._source_due.clear()
    rates = {
        (pd.Timestamp("2026-06-01") + pd.Timedelta(days=i)).date().isoformat(): {
            "EUR": 0.895, "JPY": 157.25, "GBP": 0.7463, "CAD": 1.3969, "SEK": 9.8264, "CHF": 0.82295
        }
        for i in range(120)
    }
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"rates": rates}))) as client:
        seeded = orig_refresh_synthetic("DXY", now=now, client=client)
    assert seeded.status == "ok"

    # Simulate fresh restart where _source_due is empty and ECB is not due yet
    equities_refresh._source_due.clear()
    res_fresh = equities_refresh._default_fetch("DXY", now=now)
    assert res_fresh["status"] == "ok"
    assert res_fresh["reference"] is None

    # 3. Cached file exists, but previous ECB refresh recorded failures > 0 -> still unavailable
    equities_refresh._source_due[("DXY", "ecb")] = {
        "next": now + pd.Timedelta(hours=1),
        "failures": 1,
    }
    res_prior_fail = equities_refresh._default_fetch("DXY", now=now)
    assert res_prior_fail["status"] == "unavailable"
