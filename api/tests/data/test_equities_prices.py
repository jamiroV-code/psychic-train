"""Selected ticker source is coherent across requested intervals."""
import pandas as pd
import pytest
from api.data import equities_hyperliquid as native, equities_prices as prices
from api.tests.data.test_equities_hyperliquid import FixtureExchange


@pytest.fixture(autouse=True)
def isolated_source_schedule(monkeypatch):
    from api.data import equities_refresh
    monkeypatch.setattr(equities_refresh, "_source_due", {})


def test_capture_remains_consistent_after_new_publication(isolated_cache):
    now = pd.Timestamp("2026-11-30T12:00Z")
    exchange = FixtureExchange()
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    snapshot = prices.read_ticker("ACME", now=now)
    exchange.close = 82
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    assert snapshot.read("1d")[0].df.close.tolist() == [12, 13]
    assert prices.read_ticker("ACME", now=now).read("1d")[0].df.close.tolist() == [82, 83]
    assert snapshot.info.clock == "continuous"
    assert snapshot.info.cache_generation == native.GENERATION


def test_unknown_cache_does_not_claim_unsupported_intervals(isolated_cache):
    snapshot = prices.read_ticker("EMPTY", now=pd.Timestamp("2026-11-27T17:30Z"))
    assert snapshot.info.supported_timeframes is None
    result, _ = snapshot.read("4h")
    assert result.df.empty
    assert result.reason == "no-data"
    assert result.source is None


def test_established_native_support_rejects_explicit_unsupported_request(isolated_cache):
    exchange = FixtureExchange()
    exchange.timeframes = {"1d": "1d"}
    native.refresh_ticker("ACME", exchange=exchange, now=pd.Timestamp("2026-11-30T12:00Z"))
    snapshot = prices.read_ticker("ACME", now=pd.Timestamp("2026-11-30T12:00Z"))
    result, _ = snapshot.read("4h")
    assert result.df.empty
    assert result.reason == "unsupported-timeframe"
    assert snapshot.read("1d")[0].df.close.tolist() == [12, 13]


def test_reconstructed_reference_formula_and_cached_values(isolated_cache):
    import httpx
    import pytest
    from api.data import equities_dxy
    assert equities_dxy.dxy_from_rates({currency: 1.0 for currency in equities_dxy.CURRENCIES}) == pytest.approx(50.14348112)
    rates = {"EUR": 0.895, "JPY": 157.25, "GBP": 0.7463, "CAD": 1.3969, "SEK": 9.8264, "CHF": 0.82295}
    payload = {"rates": {(pd.Timestamp("2026-06-01") + pd.Timedelta(days=i)).date().isoformat(): rates for i in range(120)}}
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload))) as client:
        result = prices.refresh_synthetic("DXY", now=pd.Timestamp("2026-11-27T17:30Z"), client=client)
    assert result.status == "ok" and result.source == "ecb"
    assert (result.df.open == result.df.close).all()
    assert (result.df.volume == 0).all()
    snapshot = prices.read_ticker("DXY", now=pd.Timestamp("2026-11-27T17:30Z"))
    assert snapshot.read("1d")[0].df.close.tolist() == result.df.close.tolist()
    assert snapshot.read("4h")[0].reason == "unsupported-timeframe"
    assert not snapshot.read("1w")[0].df.empty


def test_secondary_acquisition_failure_warns_retained_current_prices_then_recovers(isolated_cache, monkeypatch):
    from datetime import date
    import httpx
    from api.data import equities_refresh as refresh, lse_adapter
    from api.analytics import equities_board
    from api.tests import equities_fixtures as fx
    now = pd.Timestamp("2026-11-27T17:30Z")
    monkeypatch.setenv("LSE_API_KEY", fx.SYNTHETIC_CREDENTIAL)
    refresh._source_due.clear()
    original = lse_adapter.refresh_equity
    transport = fx.CountingTransport(fx.candles_payload(date(2026, 11, 25), 120, "NVDA"))
    initial = original("NVDA", now=now, transport=transport)
    assert initial.status == "ok"
    retained = initial.df
    assert equities_board.build_chart_view("NVDA", "1d", now=now).chart.health.state == "current"
    transport.payload = []
    monkeypatch.setattr(lse_adapter, "refresh_equity", lambda ticker, now: original(ticker, now=now, transport=transport))
    monkeypatch.setattr(refresh, "_secondary_due", lambda ticker, source, now: source == "lse")
    refresh._secondary_refresh("NVDA", "lse", now)
    warning = equities_board.build_chart_view("NVDA", "1d", now=now).chart
    assert warning.available and warning.health.state == "warning"
    assert [bar.close for bar in warning.price] == retained.close.tolist()
    assert warning.health.reasons
    transport.payload = fx.candles_payload(date(2026, 11, 25), 121, "NVDA")
    refresh._secondary_refresh("NVDA", "lse", now + pd.Timedelta(minutes=1))
    recovered = equities_board.build_chart_view("NVDA", "1d", now=now + pd.Timedelta(minutes=1)).chart
    assert recovered.health.state == "current"
    assert len(recovered.price) == 121
    refresh._source_due.clear()


def test_reference_acquisition_failure_warns_without_losing_prices_then_recovers(isolated_cache, monkeypatch):
    import httpx
    from api.data import equities_refresh as refresh
    from api.analytics import equities_board
    now = pd.Timestamp("2026-11-27T17:30Z")
    refresh._source_due.clear()
    rates = {day.date().isoformat(): {"EUR": 0.9 + i * 0.0001, "JPY": 150, "GBP": 0.75, "CAD": 1.4, "SEK": 9.5, "CHF": 0.82} for i, day in enumerate(pd.bdate_range(end="2026-11-27", periods=120))}
    response = [200]
    transport = httpx.MockTransport(lambda request: httpx.Response(response[0], json={"rates": rates}))
    original = prices.refresh_synthetic
    with httpx.Client(transport=transport) as client:
        initial = original("DXY", now=now, client=client)
        assert initial.status == "ok"
        before = equities_board.build_chart_view("DXY", "1d", now=now).chart
        assert before.health.state == "current"
        monkeypatch.setattr(prices, "refresh_synthetic", lambda ticker, now: original(ticker, now=now, client=client))
        monkeypatch.setattr(refresh, "_secondary_due", lambda ticker, source, now: source == "ecb")
        response[0] = 503
        refresh._secondary_refresh("DXY", "ecb", now)
        warning = equities_board.build_chart_view("DXY", "1d", now=now).chart
        assert warning.health.state == "warning"
        assert [point.close for point in warning.price] == [point.close for point in before.price]
        response[0] = 200
        refresh._secondary_refresh("DXY", "ecb", now + pd.Timedelta(minutes=1))
        assert equities_board.build_chart_view("DXY", "1d", now=now + pd.Timedelta(minutes=1)).chart.health.state == "current"
    refresh._source_due.clear()


@pytest.mark.parametrize("age,state,partial", [(3, "current", True), (8, "warning", False)])
def test_native_weekly_without_lower_heartbeat_uses_actual_open_not_fetch_age(isolated_cache, age, state, partial):
    from api.analytics import equities_board
    now = pd.Timestamp("2026-11-27T17:30Z")
    exchange = FixtureExchange()
    exchange.timeframes = {"1w": "1w"}
    last = now - pd.Timedelta(days=age)
    exchange.fetch_ohlcv = lambda *args, **kwargs: [
        [int(at.timestamp() * 1000), 100, 103, 99, close, 50]
        for at, close in ((last - pd.Timedelta(days=7), 101), (last, 102))
    ]
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    chart = equities_board.build_chart_view("ACME", "1w", now=now).chart
    assert chart.available and [point.close for point in chart.price] == [101, 102]
    assert pd.Timestamp(chart.last_bar_ts) == last
    assert pd.Timestamp(chart.fetched_at) == now
    assert chart.is_partial is partial
    assert chart.health.state == state and chart.stale is (state == "warning")
    assert chart.source == "hyperliquid" and chart.source_info.clock == "continuous"
    assert not {"perp-not-spot", "trades-24-7"}.intersection(chart.health.reasons)


def test_native_failed_acquisition_warns_current_retained_prices_then_recovers(isolated_cache):
    from api.analytics import equities_board
    from api.tests.comparison_scenarios import NativeFixture
    now = pd.Timestamp("2026-11-27T17:30Z")
    exchange = NativeFixture("NVDA")
    native.refresh_ticker("NVDA", exchange=exchange, now=now)
    before = equities_board.build_chart_view("NVDA", "4h", now=now).chart
    assert before.available and before.health.state == "current"
    original = exchange.fetch_ohlcv
    def fail(*args, **kwargs):
        raise RuntimeError("declared acquisition outage")
    exchange.fetch_ohlcv = fail
    native.refresh_ticker("NVDA", exchange=exchange, now=now + pd.Timedelta(minutes=1))
    failed = equities_board.build_chart_view("NVDA", "4h", now=now + pd.Timedelta(minutes=1)).chart
    assert failed.available and failed.health.state == "warning"
    assert [point.close for point in failed.price] == [point.close for point in before.price]
    assert failed.source_info == before.source_info
    assert "acquisition-failed" in failed.health.reasons
    exchange.fetch_ohlcv = original
    native.refresh_ticker("NVDA", exchange=exchange, now=now + pd.Timedelta(minutes=2))
    recovered = equities_board.build_chart_view("NVDA", "4h", now=now + pd.Timedelta(minutes=2)).chart
    assert recovered.health.state == "current"
    assert [point.close for point in recovered.price] == [point.close for point in before.price]
