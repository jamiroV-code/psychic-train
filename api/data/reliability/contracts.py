"""Row-level schema contracts (spec b3 "Schema contract", b4; plan P16).

One Pandera `DataFrameSchema` per frame shape, each with one whole-row check that returns the row mask (True = the
row is well-formed). The mask functions are plain numpy, so `audit.audit_batch` calls them directly for speed; the
schemas double as machine-readable schema documents for the later distiller (R4a) and are validated in tests.

Time is judged by the audit (null or unparsable time, or a bar that opens after now + 120 s); the contracts judge
values only.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd
import pandera.pandas as pa

Mask = Callable[[pd.DataFrame], np.ndarray]


@dataclass(frozen=True)
class FrameContract:
    name: str
    columns: tuple[str, ...]
    mask: Mask
    schema: pa.DataFrameSchema

    def missing_columns(self, df: pd.DataFrame) -> tuple[str, ...]:
        return tuple(c for c in self.columns if c not in df.columns)


def _num(df: pd.DataFrame, col: str) -> np.ndarray:
    raw = df[col].to_numpy()
    if raw.dtype.kind == "f":
        return raw.astype("float64", copy=False)
    values = pd.to_numeric(raw, errors="coerce")
    return np.asarray(pd.array(values, dtype="Float64").to_numpy(dtype="float64", na_value=np.nan))


def _bars_mask(require_volume: bool) -> Mask:
    def mask(df: pd.DataFrame) -> np.ndarray:
        o, h, l, c = (_num(df, k) for k in ("open", "high", "low", "close"))
        v = _num(df, "volume")
        with np.errstate(invalid="ignore"):
            prices_ok = (
                np.isfinite(o) & np.isfinite(h) & np.isfinite(l) & np.isfinite(c)
                & (o > 0) & (h > 0) & (l > 0) & (c > 0)
                & (l <= np.minimum(o, c)) & (h >= np.maximum(o, c))
            )
            # A missing crypto volume stays empty and is no fault; an equity row needs one (an empty volume makes
            # the whole stored equity file unreadable, A20).
            vol_ok = (np.isfinite(v) & (v >= 0)) if require_volume else (np.isnan(v) | (np.isfinite(v) & (v >= 0)))
        return prices_ok & vol_ok

    return mask


def _value_mask(column: str, lo: float | None, hi: float | None, strictly_positive: bool) -> Mask:
    def mask(df: pd.DataFrame) -> np.ndarray:
        x = _num(df, column)
        ok = np.isfinite(x)
        with np.errstate(invalid="ignore"):
            if strictly_positive:
                ok &= x > 0
            if lo is not None:
                ok &= x >= lo
            if hi is not None:
                ok &= x <= hi
        return ok

    return mask


def _liqtide_mask(df: pd.DataFrame) -> np.ndarray:
    score = _num(df, "tide_score")
    with np.errstate(invalid="ignore"):
        ok = np.isfinite(score) & (score >= -1.0) & (score <= 1.0)
        if "tide_value" in df.columns:
            tv = _num(df, "tide_value")
            ok &= np.isnan(tv) | (np.isfinite(tv) & (tv >= 0.0) & (tv <= 100.0))
    for col in LIQTIDE_METRICS:
        if col in df.columns:
            x = _num(df, col)
            ok &= np.isnan(x) | np.isfinite(x)
    return ok


LIQTIDE_METRICS: tuple[str, ...] = ("net_liquidity", "dollar", "stables", "btc_dom")


def _schema(name: str, columns: tuple[str, ...], mask: Mask) -> pa.DataFrameSchema:
    return pa.DataFrameSchema(
        columns={c: pa.Column(nullable=True, required=True) for c in columns},
        checks=[pa.Check(lambda df: pd.Series(mask(df), index=df.index), name=f"{name}-row", error=f"{name} row rule")],
        name=name,
        strict=False,
    )


def _contract(name: str, columns: tuple[str, ...], mask: Mask) -> FrameContract:
    return FrameContract(name=name, columns=columns, mask=mask, schema=_schema(name, columns, mask))


_BAR_COLUMNS = ("open", "high", "low", "close", "volume")

BARS_CRYPTO = _contract("bars-crypto", _BAR_COLUMNS, _bars_mask(require_volume=False))
BARS_EQUITY = _contract("bars-equity", _BAR_COLUMNS, _bars_mask(require_volume=True))
SERIES_NONNEG = _contract("series-nonneg", ("value",), _value_mask("value", 0.0, None, False))
SERIES_POSITIVE = _contract("series-positive", ("value",), _value_mask("value", None, None, True))
# RRPONTSYD: billions, near 0 with quarter-end peaks (P5).
SERIES_RRP = _contract("series-rrp", ("value",), _value_mask("value", 0.0, 10_000.0, False))
ETF_FLOWS = _contract("etf-flows", ("net_flow_usd_m",), _value_mask("net_flow_usd_m", None, None, False))
LIQTIDE_LATEST = _contract("liqtide-latest", ("tide_score",), _liqtide_mask)

_SERIES_CONTRACTS: dict[str, FrameContract] = {"DTWEXBGS": SERIES_POSITIVE, "RRPONTSYD": SERIES_RRP}

ALL_CONTRACTS: tuple[FrameContract, ...] = (
    BARS_CRYPTO, BARS_EQUITY, SERIES_NONNEG, SERIES_POSITIVE, SERIES_RRP, ETF_FLOWS, LIQTIDE_LATEST,
)


def contract_for(dataset_id: str, subsource_id: str, columns: pd.Index) -> FrameContract:
    """The contract of one write site, chosen by dataset and frame shape."""
    if dataset_id == "equities_bars":
        return BARS_EQUITY
    if dataset_id in ("screener_ohlcv", "btc_1d", "eth_1d"):
        return BARS_CRYPTO
    if dataset_id == "liqtide":
        return ETF_FLOWS if "net_flow_usd_m" in columns else LIQTIDE_LATEST
    if dataset_id == "fred_liquidity":
        return _SERIES_CONTRACTS.get(subsource_id, SERIES_NONNEG)
    # DefiLlama supply, on-chain counts and any other one-value feed: finite and >= 0.
    return SERIES_NONNEG
