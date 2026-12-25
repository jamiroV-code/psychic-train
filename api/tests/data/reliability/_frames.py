"""Frame builders shared by the Step R audit tests. Fixtures only; no provider is called."""
from __future__ import annotations

import numpy as np
import pandas as pd


def bars(start: str, closes, freq: str = "1h", volume=1.0) -> pd.DataFrame:
    """Well-formed OHLCV bars: open = previous close, high/low bracket both."""
    closes = np.asarray(closes, dtype="float64")
    opens = np.concatenate([[closes[0]], closes[:-1]])
    ts = pd.date_range(pd.Timestamp(start, tz="UTC"), periods=len(closes), freq=freq)
    vol = np.full(len(closes), volume, dtype="float64") if np.isscalar(volume) else np.asarray(volume, dtype="float64")
    return pd.DataFrame(
        {
            "timestamp": ts,
            "open": opens,
            "high": np.maximum(opens, closes) * 1.001,
            "low": np.minimum(opens, closes) * 0.999,
            "close": closes,
            "volume": vol,
        }
    )


def series(start: str, values, freq: str = "D") -> pd.DataFrame:
    """A one-value series by date (FRED, DefiLlama, on-chain)."""
    dates = pd.date_range(pd.Timestamp(start), periods=len(values), freq=freq)
    return pd.DataFrame({"date": dates, "value": np.asarray(values, dtype="float64")})


def walk(n: int, seed: int, sigma: float = 0.01, start: float = 100.0, flat_share: float = 0.0) -> np.ndarray:
    """A seeded random walk; `flat_share` of the hours have no trade (return exactly 0)."""
    rng = np.random.default_rng(seed)
    rets = rng.normal(0.0, sigma, n)
    if flat_share:
        rets[rng.random(n) < flat_share] = 0.0
    return start * np.exp(np.cumsum(rets))


class RecordingStore:
    """Captures what a run writes; optional failures for A18."""

    def __init__(self, fail_counts: bool = False, fail_exists: bool = False):
        self.rows: list[dict] = []
        self.fail_counts = fail_counts
        self.fail_exists = fail_exists

    def add_audit_counts(self, rows):
        if self.fail_counts:
            raise RuntimeError("database is locked")
        self.rows.extend(rows)

    def audit_result_exists(self, **_):
        if self.fail_exists:
            raise RuntimeError("database is locked")
        return False

    def hits(self, check_id: str, verdict: str | None = None, subsource_id: str | None = None) -> int:
        return sum(
            r["hits"]
            for r in self.rows
            if r["check_id"] == check_id
            and (verdict is None or r["verdict"] == verdict)
            and (subsource_id is None or r["subsource_id"] == subsource_id)
        )
