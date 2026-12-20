"""Quote to US-dollar conversion (Phase 02 Step C; contracts REF 8.6, frozen rule).

`quote == "USD"`: factor exactly 1, no conversion series. Any other quote joins the verified `<quote>/USD` conversion
bar (reference id `usdt-usd` or `usdc-usd`, REF 5 rule 8) with the same interval and the same `ts_open`:
`open_usd = open * fx_open`, `close_usd = close * fx_close`, `volume_usd = volume_quote * fx_close`. A missing
conversion bar gives null US-dollar values and `usd_state == "conversion-unavailable"` for that bar only. No earlier,
later, daily or constant rate is ever substituted, and no peg is assumed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

REFERENCE_FOR_QUOTE = {"USDT": "usdt-usd", "USDC": "usdc-usd"}
USD_COLUMNS = ["open_usd", "close_usd", "volume_usd", "usd_state"]


def convert(native: pd.DataFrame, quote: str, fx: pd.DataFrame | None) -> pd.DataFrame:
    """`native` bars plus the US-dollar columns. `fx` is the conversion series of the same interval (None: no
    usable conversion series, every bar `conversion-unavailable`)."""
    out = native.copy()
    if quote == "USD":
        out["open_usd"], out["close_usd"], out["volume_usd"] = out["open"], out["close"], out["volume_quote"]
        out["usd_state"] = "ok"
        return out
    if fx is None or fx.empty:
        out["open_usd"] = out["close_usd"] = out["volume_usd"] = float("nan")
        out["usd_state"] = "conversion-unavailable"
        return out
    fx_ts = pd.Index(fx["ts_open"])
    if fx_ts.is_unique:
        # Same ts_open only (never a nearby bar), by index lookup: the rows of the left join below, without it.
        at = fx_ts.get_indexer(out["ts_open"])
        hit = at >= 0
        fx_open = np.where(hit, fx["open"].to_numpy(dtype="float64", na_value=np.nan)[at], np.nan)
        fx_close = np.where(hit, fx["close"].to_numpy(dtype="float64", na_value=np.nan)[at], np.nan)
        out["open_usd"] = (out["open"] * fx_open).to_numpy()
        out["close_usd"] = (out["close"] * fx_close).to_numpy()
        out["volume_usd"] = (out["volume_quote"].astype("float64") * fx_close).to_numpy()
        valid = ~np.isnan(fx_close)
    else:
        rate = fx[["ts_open", "open", "close"]].rename(columns={"open": "fx_open", "close": "fx_close"})
        j = out.merge(rate, on="ts_open", how="left")          # same ts_open only: never a nearby bar
        out["open_usd"] = (j["open"] * j["fx_open"]).to_numpy()
        out["close_usd"] = (j["close"] * j["fx_close"]).to_numpy()
        out["volume_usd"] = (j["volume_quote"].astype("float64") * j["fx_close"]).to_numpy()
        valid = j["fx_close"].notna().to_numpy()
    # One vector test, not a Python loop per bar; the column stays Python strings (object), as before, and an
    # empty frame gets the empty list it always got (a float64 column).
    out["usd_state"] = np.where(valid, "ok", "conversion-unavailable").astype(object) if len(out) else []
    return out
