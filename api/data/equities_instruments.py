"""Established reference applicability, never inferred from a provider symbol."""
from api.models.screener import SourceInfo

# Explicit US cash references only. Unknown instruments deliberately have no calendar.
_US_STOCKS = frozenset({"AAPL", "AMZN", "GOOG", "GOOGL", "META", "MSFT", "NVDA", "TSLA", "AMD", "INTC", "COIN", "MSTR", "PLTR", "NFLX", "AVGO", "ORCL", "HOOD", "CRCL"})
_US_INDICES = frozenset({"SPX", "NDX", "DJI", "RUT"})


def source_info(ticker, source=None, *, market_id=None, supported_timeframes=None, cache_generation=None):
    asset = "equity" if ticker in _US_STOCKS else "equity-index" if ticker in _US_INDICES else "commodity" if ticker in {"GOLD", "COPPER"} else "fx-reference" if ticker == "DXY" else "unknown"
    return SourceInfo(
        kind="perpetual" if source == "hyperliquid" else "reconstructed" if source == "ecb" else "spot" if source == "lse" else "unknown",
        asset_class=asset,
        clock="continuous" if source == "hyperliquid" else "reference-daily" if source == "ecb" else "cash-session" if source == "lse" else "unknown",
        market_id=market_id, supported_timeframes=supported_timeframes,
        cash_calendar="XNYS" if asset in {"equity", "equity-index"} else None,
        cache_generation=cache_generation,
    )

