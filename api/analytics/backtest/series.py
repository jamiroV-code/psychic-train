"""The names of the series of a coin, for what decides and for what happened. Names only: nothing is read here."""
from __future__ import annotations

from typing import Literal

Venue = Literal["hyperliquid", "binance"]
BARS = {"hyperliquid": "ohlcv:hyperliquid-perp-all:{}:1h:", "binance": "ohlcv:binance-usdm-hourly:{}USDT:1h:"}
FOURS = "ohlcv:hyperliquid-perp-all:{}:4h:"
DAYS = {"hyperliquid": "ohlcv:hyperliquid-perp-all:{}:1d:", "binance": "ohlcv:binance-usdm:{}USDT:1d:"}
OWN_FUNDING = "funding:hyperliquid-perp-all:{}:1h:rate"
BINANCE_FUNDING = {hours: "funding:binance-usdm:{}USDT:" + f"{hours}h:rate" for hours in (1, 2, 4, 8)}
