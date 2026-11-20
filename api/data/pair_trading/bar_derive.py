"""Derived bars (Phase 02 Step B3; contracts REF 8.2, decision I-1): 5m from stored 1m, 4h from stored 1h, at read.

A derived bar exists only when every constituent bar exists: open of the first, close of the last, max high, min
low, summed volumes and counts. A summed field is null when any constituent's field is null. The grid is the UTC
epoch grid (pandas `floor`), so 4h bars open at 00:00, 04:00, ... UTC.
"""
from __future__ import annotations

import pandas as pd

DERIVED = {"5m": ("1m", 5, "5min"), "4h": ("1h", 4, "4h")}
SUMMED = ("volume_base", "volume_quote", "trade_count", "taker_buy_base")
KEPT = ("source_id", "market", "quote")


def derive(frame: pd.DataFrame, interval: str) -> pd.DataFrame:
    if interval not in DERIVED:
        raise ValueError(f"bar_derive: {interval} is not a derived interval")
    _, n, freq = DERIVED[interval]
    cols = list(frame.columns)
    if frame.empty:
        return frame.iloc[0:0].copy()
    f = frame.sort_values("ts_open")
    key = f["ts_open"].dt.floor(freq)
    g = f.groupby(key, sort=True)
    out = pd.DataFrame({"ts_open": list(g.groups)})
    out["count"] = g["ts_open"].nunique().to_numpy()
    out["open"] = g["open"].first().to_numpy()
    out["high"] = g["high"].max().to_numpy()
    out["low"] = g["low"].min().to_numpy()
    out["close"] = g["close"].last().to_numpy()
    for c in SUMMED:
        if c in f:
            out[c] = g[c].sum(min_count=n).to_numpy()
            if c == "trade_count":
                out[c] = out[c].astype("Int64")
    for c in KEPT:
        if c in f:
            out[c] = g[c].first().to_numpy()
    if "fetched_at" in f:
        out["fetched_at"] = g["fetched_at"].max().to_numpy()
    out = out[out["count"] == n].drop(columns="count").reset_index(drop=True)
    out["ts_open"] = pd.to_datetime(out["ts_open"], utc=True)
    return out[[c for c in cols if c in out.columns]]
