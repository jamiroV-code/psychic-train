"""Continuous worker proofs use actual native publication and source due hooks."""
import threading
import pandas as pd
import pytest
from api.data import equities_refresh as refresh, equities_hyperliquid as native
from api.tests.data.test_equities_hyperliquid import FixtureExchange


@pytest.fixture(autouse=True)
def isolated(isolated_cache, monkeypatch):
    monkeypatch.delenv("LSE_API_KEY", raising=False)
    refresh._source_due.clear()
    yield
    refresh.stop_worker()
    assert refresh.wait_until_idle(5)


def test_keyless_weekend_native_publication_and_next_future_tick(monkeypatch):
    clock = [pd.Timestamp("2026-11-29T12:00Z")]
    exchange = FixtureExchange()
    monkeypatch.setattr(native, "_exchange", lambda: exchange)
    worker = refresh.EquitiesRefreshWorker(clock=lambda: clock[0], tickers=lambda: ["ACME"])
    assert worker.schedule_first() == clock[0] + pd.Timedelta(seconds=20)
    worker.run_tick()
    _, frames = native.capture("ACME")
    assert frames["4h"].close.tolist() == [12, 13]
    assert worker.next_tick_at == pd.Timestamp("2026-11-29T12:15Z")
    exchange.close = 42
    exchange.failed = {"1h"}
    clock[0] += pd.Timedelta(minutes=15)
    worker.run_tick()
    _, frames = native.capture("ACME")
    assert frames["1h"].close.tolist() == [12, 13]
    assert frames["4h"].close.tolist() == [42, 43]


def test_slow_pass_skips_missed_ticks_without_burst(monkeypatch):
    clock = [pd.Timestamp("2026-11-29T12:00Z")]
    exchange = FixtureExchange()
    original = exchange.fetch_ohlcv
    def slow(*args, **kwargs):
        clock[0] = pd.Timestamp("2026-11-29T13:07Z")
        return original(*args, **kwargs)
    exchange.fetch_ohlcv = slow
    monkeypatch.setattr(native, "_exchange", lambda: exchange)
    worker = refresh.EquitiesRefreshWorker(clock=lambda: clock[0], tickers=lambda: ["ACME"])
    worker.run_tick()
    assert worker.next_tick_at == pd.Timestamp("2026-11-29T13:15Z")
    assert native.capture("ACME")[1]["1d"].close.tolist() == [12, 13]
    assert worker.ticks == 1


def test_disabled_schedule_does_not_disable_explicit_manual_refresh(monkeypatch):
    monkeypatch.setattr(native, "_exchange", lambda: FixtureExchange())
    monkeypatch.setattr(refresh.lse_adapter, "_now", lambda: pd.Timestamp("2026-11-29T12:00Z"))
    monkeypatch.setattr(refresh.equities_store, "load_tickers", lambda: ["ACME"])
    assert refresh.start_from_env(env={"SCREENER_REFRESH_WORKER": "0"}) is None
    assert refresh.request_refresh_now()["accepted"]
    assert refresh.wait_until_idle(5)
    assert native.capture("ACME")[1]["4h"].close.tolist() == [12, 13]


def test_stop_joins_inflight_pass_and_retains_publication(monkeypatch):
    entered, release = threading.Event(), threading.Event()
    exchange = FixtureExchange()
    original = exchange.fetch_ohlcv
    def held(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return original(*args, **kwargs)
    exchange.fetch_ohlcv = held
    monkeypatch.setattr(native, "_exchange", lambda: exchange)
    worker = refresh.EquitiesRefreshWorker(clock=lambda: pd.Timestamp("2026-11-29T12:00Z"), tickers=lambda: ["ACME"], first_delay_seconds=0)
    worker.start()
    try:
        assert entered.wait(5)
        release.set()
        worker.stop()
        assert not worker.running
        assert native.capture("ACME")[1]["1d"].close.tolist() == [12, 13]
    finally:
        release.set()
        worker.stop()


def test_secondary_due_is_not_repeated_on_each_native_tick(monkeypatch):
    from api.tests import equities_fixtures as fx
    from api.data import lse_adapter
    from datetime import date
    monkeypatch.setenv("LSE_API_KEY", fx.SYNTHETIC_CREDENTIAL)
    transport = fx.CountingTransport(fx.candles_payload(date(2026, 11, 25), 120, "NVDA"))
    original = lse_adapter.refresh_equity
    monkeypatch.setattr(lse_adapter, "refresh_equity", lambda ticker, now: original(ticker, now=now, transport=transport))
    now = pd.Timestamp("2026-11-27T17:30Z")
    result = refresh._secondary_refresh("NVDA", "lse", now)
    assert result.status == "ok"
    before, fetched = lse_adapter.read_cache_pair("NVDA", "1d")
    assert len(before) == 120 and fetched == now
    assert refresh._secondary_refresh("NVDA", "lse", now + pd.Timedelta(minutes=15)) is None
    after, after_fetch = lse_adapter.read_cache_pair("NVDA", "1d")
    assert after.close.tolist() == before.close.tolist() and after_fetch == fetched
    assert transport.calls == 1
    assert refresh._source_due[("NVDA", "lse")]["next"] == pd.Timestamp("2026-11-27T18:30Z")
