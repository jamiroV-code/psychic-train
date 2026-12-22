"""The chart route refuses a symbol that is not a ticker: it becomes part of a
cache file path, and a Windows backslash would otherwise reach it."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.analytics import screener_board
from api.models.screener import ChartView, ChartSeries
from api.routers import screener


@pytest.fixture
def seen(monkeypatch):
    calls: list[str] = []

    def fake_build(symbol, timeframe="4h"):
        calls.append(symbol)
        return ChartView(symbol=symbol, timeframe=timeframe, chart=ChartSeries(price=[], sma=[], available=False))

    monkeypatch.setattr(screener_board, "build_chart_view", fake_build)
    return calls


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(screener.router)
    return TestClient(app)


@pytest.mark.parametrize("raw", ["..%5C..%5CX", "%2E%2E", "A%5CB", "C%3AX", "BTC%00", "A" * 16])
def test_chart_refuses_a_symbol_that_is_not_a_ticker(client, seen, raw):
    assert client.get(f"/api/screener/{raw}/chart").status_code == 422
    assert seen == []


@pytest.mark.parametrize("raw, expected", [("BTC", "BTC"), ("btc", "BTC"), ("BRK.B", "BRK.B"), ("1INCH", "1INCH")])
def test_chart_accepts_tickers(client, seen, raw, expected):
    assert client.get(f"/api/screener/{raw}/chart").status_code == 200
    assert seen == [expected]
