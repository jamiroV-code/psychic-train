"""Forward return labels for calibration (D5-2, R9.1, T-19). Store only; no network."""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median

from api.analytics.attention.calibration import HORIZONS
from api.data.attention import store, web_evidence


@dataclass(frozen=True)
class HorizonLabel:
    symbol: str
    day: date
    horizon: int
    excess_vs_btc: float | None       # L-1 primary: ln(c_{t+H}/c_t) - ln(btc_{t+H}/btc_t)
    raw_log_return: float | None      # L-2 diagnostic only: ln(c_{t+H}/c_t)
    excess_vs_median: float | None    # L-3 diagnostic only: L-2 - cross-sectional median(L-2)
    backfilled_close: bool = False    # True if either close endpoint was backfilled (allowed for labels, flag kept)


def close_map_with_backfill(symbol: str) -> tuple[dict[date, float], set[date]]:
    """Read `close_1d` store points and the set of dates flagged `backfilled` in `web_evidence`."""
    pts = store.read_points("close_1d", symbol)
    closes: dict[date, float] = {}
    for d, v in pts:
        if v is not None and math.isfinite(float(v)) and float(v) > 0:
            closes[d] = float(v)
    ev = web_evidence.read_rows("close_1d", symbol)
    bf_days = {d for d, r in ev.items() if r.backfilled}
    return closes, bf_days


def compute_l1_excess(
    coin_closes: Mapping[date, float],
    btc_closes: Mapping[date, float],
    day: date,
    horizon: int,
) -> tuple[float | None, float | None]:
    """Return `(L-1 excess_vs_btc, L-2 raw_log_return)`. Missing close -> `(None, None)`, never 0."""
    target = day + timedelta(days=horizon)
    c0 = coin_closes.get(day)
    c1 = coin_closes.get(target)
    if c0 is None or c1 is None or c0 <= 0 or c1 <= 0:
        return None, None
    raw = math.log(c1 / c0)
    b0 = btc_closes.get(day)
    b1 = btc_closes.get(target)
    if b0 is None or b1 is None or b0 <= 0 or b1 <= 0:
        return None, raw
    return raw - math.log(b1 / b0), raw


def build_labels(
    symbols: list[str],
    days: list[date],
    *,
    as_of: date,
    horizons: tuple[int, ...] = HORIZONS,
    closes_by_symbol: Mapping[str, Mapping[date, float]] | None = None,
    backfilled_by_symbol: Mapping[str, set[date]] | None = None,
) -> dict[tuple[str, date, int], HorizonLabel]:
    """Compute L-1, L-2, L-3 labels for all matured `(symbol, day, horizon)` where `day + horizon <= as_of`.

    A delisted coin (missing close at `day + H`) gets `excess_vs_btc=None` (missing, never 0) for that horizon,
    while earlier horizons whose close still exists remain valid.
    """
    loaded_closes: dict[str, Mapping[date, float]] = {}
    loaded_bf: dict[str, set[date]] = {}
    all_syms = sorted(set(symbols) | {"BTC"})
    for sym in all_syms:
        if closes_by_symbol is not None:
            loaded_closes[sym] = closes_by_symbol.get(sym, {})
            loaded_bf[sym] = set((backfilled_by_symbol or {}).get(sym, ()))
        else:
            cm, bf = close_map_with_backfill(sym)
            loaded_closes[sym] = cm
            loaded_bf[sym] = bf

    btc_closes = loaded_closes.get("BTC", {})
    btc_bf = loaded_bf.get("BTC", set())

    raw_by_dh: dict[tuple[date, int], dict[str, tuple[float | None, float | None, bool]]] = {}
    for h in horizons:
        for d in days:
            target = d + timedelta(days=h)
            if target > as_of:
                continue
            bucket: dict[str, tuple[float | None, float | None, bool]] = {}
            for sym in symbols:
                cm = loaded_closes.get(sym, {})
                l1, l2 = compute_l1_excess(cm, btc_closes, d, h)
                bf = (d in loaded_bf.get(sym, set()) or target in loaded_bf.get(sym, set())
                      or d in btc_bf or target in btc_bf)
                bucket[sym] = (l1, l2, bf)
            raw_by_dh[(d, h)] = bucket

    out: dict[tuple[str, date, int], HorizonLabel] = {}
    for (d, h), bucket in raw_by_dh.items():
        l2_vals = [l2 for _, l2, _ in bucket.values() if l2 is not None and math.isfinite(l2)]
        med_l2 = float(median(l2_vals)) if l2_vals else None
        for sym, (l1, l2, bf) in bucket.items():
            l3 = (l2 - med_l2) if (l2 is not None and med_l2 is not None) else None
            out[(sym, d, h)] = HorizonLabel(
                symbol=sym,
                day=d,
                horizon=h,
                excess_vs_btc=l1,
                raw_log_return=l2,
                excess_vs_median=l3,
                backfilled_close=bf,
            )
    return out
