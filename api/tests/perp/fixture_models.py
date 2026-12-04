"""Synthetic plumbing fixtures only; thresholds and words have no market meaning."""
from __future__ import annotations

from api.analytics.perp.registry import ModelSpec, SeriesRef


def _first(frame):
    return "mora" if frame[("Binance", "premium")].iloc[-1] > 0 else "sela"


def _second(frame):
    return "tavi" if frame[("Bybit", "open_interest")].iloc[-1] > 50 else "nemi"


MODELS = (
    ModelSpec(
        id="fixture-one", name="FIXTURE one", version="1",
        inputs=(SeriesRef("BTC", "Binance", "premium"),),
        signal_range=("mora", "sela"), min_history_days=3,
        staleness_limit_days=2, calculate=_first,
    ),
    ModelSpec(
        id="fixture-two", name="FIXTURE two", version="1",
        inputs=(SeriesRef("BTC", "Bybit", "open_interest"),),
        signal_range=("tavi", "nemi"), min_history_days=3,
        staleness_limit_days=2, calculate=_second,
    ),
)
