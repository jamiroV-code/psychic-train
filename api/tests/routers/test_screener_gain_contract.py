"""Gain-chip behavioral contract: computed interval values and serialized facts."""
from __future__ import annotations


import pandas as pd

from api.analytics import screener_board
from api.data import watchlist as watchlist_store
from api.data.ccxt_adapter import OhlcvResult



def _df(n: int, freq: str, step: float) -> pd.DataFrame:
    closes = [100.0 + i * step for i in range(n)]
    return pd.DataFrame(
        {
            "timestamp": pd.date_range(start="2024-01-01", periods=n, freq=freq, tz="UTC"),
            "open": [closes[0]] + closes[:-1],
            "high": closes,
            "low": closes,
            "close": closes,
            "volume": [1.0] * n,
            "source": "test",
        }
    )


def test_percent_change_by_timeframe_equals_chip_pct(monkeypatch):
    frames = {"15m": _df(90, "15min", 1.0), "1h": _df(90, "h", -1.0), "4h": pd.DataFrame(), "1d": _df(90, "D", 2.0)}
    frames["1w"] = frames["1d"]

    def fetch(symbol, timeframe, since=None, limit=None, exchange=None):
        df = frames[timeframe]
        return OhlcvResult(symbol, timeframe, df, len(df) < 60, "ok" if not df.empty else "unavailable")

    monkeypatch.setattr(screener_board.ccxt_adapter, "fetch_ohlcv", fetch)
    monkeypatch.setattr(watchlist_store, "read_watchlist", lambda *a, **kw: ["BTC"])

    panel = screener_board.build_screener_board(timeframe="1d").coins[0]
    assert set(panel.gain_by_timeframe) == {"15m", "1h", "4h", "1d", "1w"}
    for tf, chip in panel.gain_by_timeframe.items():
        assert panel.percent_change_by_timeframe[tf] == chip.pct, tf
    assert panel.gain_by_timeframe["15m"].pct > 0
    assert panel.gain_by_timeframe["1h"].pct < 0
    assert panel.gain_by_timeframe["4h"].pct is None
    assert panel.gain_by_timeframe["4h"].reason == "source-unavailable"
    # Serialized payload: the chip's open is a `Z` timestamp (convention 3).
    payload = panel.model_dump()
    assert payload["gain_by_timeframe"]["1d"]["open_ts"].endswith("Z")
