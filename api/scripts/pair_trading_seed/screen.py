"""Screen and co-movement fixture for the Pair Trading E2E (Phase 03 Steps E1, CM9). Runs after the Phase 02 seed.

Writes through the real writers (universe snapshot, identity file with the atomic writer, bar store), then runs the
real `/screen`, `/screen/co-movement` and `/collection` analytics:
  - 14 more universe coins (Phase 01 `ROWS` read-only plus these rows), none in the memecoins narrative or
    Unassigned, none a screener watchlist, narrative perp or pairs fixture symbol, no REF 13 word in a name;
  - 1h bars for 121 days plus one bar up to the newest completed hour (the wall clock: the E2E API reads it too),
    1m bars for the last 2 days, 1d bars for 91 days for the grid coin and the shared series;
  - shared series (`btc-reference`, `usdt-usd`, `usdc-usd`) are extended only outside the span the Phase 02 seed
    wrote, so its holes (SHIB 1m, USDT 1m) and its bars stay; no `sources.record_status`.
Designed states at the manifest anchor (a custom instant 20 days back): same-period coins in USD, USDT and USDC,
a late-start coin (listing date after the anchor, first bar within a day), a gapped coin, an `anchor-not-covered`
coin with listing unknown, an `identity-unverified` coin, the Phase 01 no-market coin, a far outlier line, and at
least 12 drawn lines; `conversion-unavailable` at a second anchor one day later (the USDC bar missing there).
Co-movement: an ok coin with values hand-computed from the stored closes (plain numpy), a coin at 575 of 720
returns (`not-enough-history`), the gapped coin and a USDT coin with a moving rate.
`check(facts)` names every designed state that did not come out.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from api.analytics.pair_trading import co_movement as cm
from api.analytics.pair_trading import collection as collection_analytics
from api.analytics.pair_trading import screen
from api.analytics.pair_trading import universe as universe_analytics
from api.data import cache
from api.data.attention import universe_store
from api.data.pair_trading import bar_store, identity
from api.scripts.pair_trading_seed import universe as universe_seed

H = pd.Timedelta(hours=1)
N_1H = 121 * 24 + 1
SOURCE = "binance-spot"
# symbol -> (CoinGecko id, name, quote, design role)
COINS = {
    "TRX": ("tron", "TRON", "USD", "manifest"),
    "ADA": ("cardano", "Cardano", "USD", "not-enough-history"),
    "AVAX": ("avalanche-2", "Avalanche", "USDT", "usdt"),
    "SUI": ("sui", "Sui", "USD", "bulk"),
    "HBAR": ("hedera-hashgraph", "Hedera", "USDC", "usdc"),
    "LINK": ("chainlink", "Chainlink", "USD", "bulk"),
    "QNT": ("quant-network", "Quant", "USD", "bulk"),
    "FIL": ("filecoin", "Filecoin", "USDT", "bulk"),
    "ZRO": ("layerzero", "LayerZero", "USD", "outlier"),
    "XLM": ("stellar", "Stellar", "USD", "bulk"),
    "BCH": ("bitcoin-cash", "Bitcoin Cash", "USD", "gapped"),
    "LTC": ("litecoin", "Litecoin", "USD", "late"),
    "ZEC": ("zcash", "Zcash", "USD", "anchor-not-covered"),
    "XMR": ("monero", "Monero", "USDT", "identity-unverified"),
}
SHARED = {"btc-reference": ("BTCUSDT", "USDT", 91000.0), "usdt-usd": ("USDTUSD", "USD", 0.9991),
          "usdc-usd": ("USDCUSD", "USD", 1.0004)}
SHARED_SOURCE = {"btc-reference": "binance-spot", "usdt-usd": "kraken-spot", "usdc-usd": "kraken-spot"}
ANCHOR_DAYS = 20
GAP_AT = 100                                         # bars before the newest: BCH misses two bars there


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _paths(n: int, seed: int, beta: float, trend: float, btc: np.ndarray | None) -> np.ndarray:
    """Log price path: beta times the BTC path plus a seeded idiosyncratic walk and a linear trend."""
    rng = np.random.default_rng(seed)
    idio = np.cumsum(rng.normal(0, 0.003, n))
    base = btc if btc is not None else np.zeros(n)
    return beta * base + idio + trend * np.arange(n) / n


def _plan(newest_open: pd.Timestamp) -> dict:
    """Per series: grid (oldest first), log path, base price."""
    grid = pd.date_range(newest_open - (N_1H - 1) * H, newest_open, freq="1h")
    rng = np.random.default_rng(3)
    btc = np.cumsum(rng.normal(0, 0.004, N_1H))
    plan = {"btc-reference": (btc, SHARED["btc-reference"][2])}
    for k, ref in enumerate(("usdt-usd", "usdc-usd")):
        plan[ref] = (0.002 * np.sin(np.arange(N_1H) / (5 + 2 * k)), SHARED[ref][2])
    for k, (sym, (_cid, _n, _q, role)) in enumerate(COINS.items()):
        path = _paths(N_1H, 100 + k, 0.6 + 0.05 * k, 0.02 * ((k % 5) - 2), btc)
        if role == "outlier":
            start = N_1H - ANCHOR_DAYS * 24
            path = path + np.where(np.arange(N_1H) >= start, np.log(3.4) * (np.arange(N_1H) - start) / (N_1H - start),
                                   0.0)
        plan[sym] = (path, 5.0 + k)
    return {"grid": grid, "paths": plan}


def _rows(series: str, sid: str, market: str, quote: str, idx, grid, path, base, now) -> list[dict]:
    out = []
    for i in idx:
        c = float(base * math.exp(path[i]))
        o = float(base * math.exp(path[i - 1])) if i > 0 else c
        out.append({"ts_open": grid[i], "open": o, "high": max(o, c), "low": min(o, c), "close": c,
                    "volume_base": 1000.0, "volume_quote": 1000.0 * c, "trade_count": 10, "taker_buy_base": 400.0,
                    "source_id": sid, "market": market, "quote": quote, "fetched_at": now})
    return out


def _stored_span(folder: str, sid: str, market: str, interval: str):
    files = sorted(bar_store.series_dir(folder, sid, market, interval).glob("*.parquet"))
    if not files:
        return None
    f = bar_store._read_files(files)
    return (f["ts_open"].min(), f["ts_open"].max()) if not f.empty else None


def _write(series: str, sid: str, market: str, quote: str, interval: str, grid, path, base, now, *,
           idx=None, shared=False) -> int:
    idx = list(range(len(grid))) if idx is None else list(idx)
    if shared:                                           # never touch the span another phase's seed wrote
        span = _stored_span(series, sid, market, interval)
        if span is not None:
            idx = [i for i in idx if not (span[0] <= grid[i] <= span[1])]
    return bar_store.write_bars(series, sid, market, interval, _rows(series, sid, market, quote, idx, grid, path,
                                                                     base, now), now=now)


def _registries(anchor: pd.Timestamp) -> None:
    reg = json.loads(identity.path().read_text(encoding="utf-8"))
    late_listing = (anchor + pd.Timedelta(days=3)).strftime("%Y-%m-%d")
    for sym, (cid, _name, quote, role) in COINS.items():
        listing = ({"date": late_listing, "at": None, "basis": "venue-onboard-field"} if role == "late"
                   else {"date": None, "at": None, "basis": "unknown"})
        status = "unverified" if role == "identity-unverified" else "verified"
        reg["coins"][cid] = {"symbol": sym, "alt_ids": [], "lineage": [], "markets": [
            {"source_id": SOURCE, "market": f"{sym}{quote}", "kind": "spot", "quote": quote, "multiplier": 1,
             "status": status, "evidence": {"method": "venue-field", "ref": "E2E fixture: venue instrument list",
                                            "checked_at": "2026-11-22"},
             "listing_start": listing, "valid_from": None, "valid_to": None}]}
    cache._atomic_write_json(reg, identity.path())
    identity.load_registry(overlay=False)


def _universe_rows() -> list[dict]:
    rows = [dict(r) for r in universe_seed.ROWS]
    for k, (sym, (cid, name, _q, _r)) in enumerate(COINS.items()):
        rows.append({"id": cid, "symbol": sym, "name": name, "market_cap": 1.9e9 - k * 5e7, "volume_24h": 3e7,
                     "rank": 26 + k})
    return rows


def bar_clock(facts: dict) -> datetime:
    """The instant this seed wrote the hourly bars at (`facts["screen"]["now"]`). Later seeds that extend or read
    those bars use it instead of their own clock: a chain that crosses an hour boundary otherwise evaluates an hour
    no seed wrote, and the designed states (SUI without trade count, the pair context) do not come out."""
    return datetime.fromisoformat(facts["screen"]["now"])


def seed(today, facts: dict) -> dict:
    """Extend the fixture; `facts` is the manifest so far (Phase 01 and 02). Returns the Phase 03 facts and
    refreshes `facts["universe"]` count and coins from the real `/universe` analytics."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    newest_open = pd.Timestamp(now).floor("1h") - H
    anchor = newest_open + H - ANCHOR_DAYS * 24 * H
    anchor_b = anchor + pd.Timedelta(days=1)
    plan = _plan(newest_open)
    grid, paths = plan["grid"], plan["paths"]
    before = {k: facts["universe"].get(k) for k in ("narrative_count", "unassigned_count", "parity_match")}

    universe_store.write_snapshot(today.isoformat(), _universe_rows())
    _registries(anchor)

    written: dict[str, int] = {}
    # shared series, 1h over the whole span; 1m for 2 days; 1d for 91 days
    for ref, (market, quote, base) in SHARED.items():
        path, b = paths[ref]
        sid = SHARED_SOURCE[ref]
        skip = {int((anchor_b - grid[0]) / H)} if ref == "usdc-usd" else set()
        written[f"{ref}/1h"] = _write(ref, sid, market, quote, "1h", grid, path, b, now,
                                      idx=[i for i in range(N_1H) if i not in skip], shared=True)
    for sym, (cid, _name, quote, role) in COINS.items():
        path, base = paths[sym]
        if role == "late":
            first = int((pd.Timestamp(anchor.normalize() + pd.Timedelta(days=3, hours=2)) - grid[0]) / H)
            idx = range(first, N_1H)
        elif role == "anchor-not-covered":
            idx = range(int((anchor + pd.Timedelta(days=2) - grid[0]) / H), N_1H)
        elif role == "not-enough-history":
            idx = range(N_1H - 576, N_1H)                # 576 bars: 575 returns in the 720-return window
        elif role == "gapped":
            idx = [i for i in range(N_1H) if i not in (N_1H - GAP_AT, N_1H - GAP_AT + 1)]
        else:
            idx = range(N_1H)
        written[f"{sym}/1h"] = _write(cid, SOURCE, f"{sym}{quote}", quote, "1h", grid, path, base, now, idx=idx)
    grid_1m = pd.date_range(pd.Timestamp(now).floor("1min") - 2 * 1440 * pd.Timedelta(minutes=1),
                            pd.Timestamp(now).floor("1min") - pd.Timedelta(minutes=1), freq="1min")
    wave = np.cumsum(np.random.default_rng(11).normal(0, 0.0004, len(grid_1m)))
    for ref, (market, quote, base) in SHARED.items():
        written[f"{ref}/1m"] = _write(ref, SHARED_SOURCE[ref], market, quote, "1m", grid_1m,
                                      wave * (0.05 if ref != "btc-reference" else 1), base, now, shared=True)
    for k, (sym, (cid, _n, quote, role)) in enumerate(COINS.items()):
        if role in ("bulk", "manifest", "usdt", "usdc"):
            written[f"{sym}/1m"] = _write(cid, SOURCE, f"{sym}{quote}", quote, "1m", grid_1m, wave * (0.5 + 0.1 * k),
                                          5.0 + k, now)
    grid_1d = pd.date_range(pd.Timestamp(now).normalize() - 91 * pd.Timedelta(days=1),
                            pd.Timestamp(now).normalize() - pd.Timedelta(days=1), freq="1D")
    dwave = np.cumsum(np.random.default_rng(13).normal(0, 0.02, len(grid_1d)))
    for ref, (market, quote, base) in SHARED.items():
        written[f"{ref}/1d"] = _write(ref, SHARED_SOURCE[ref], market, quote, "1d", grid_1d,
                                      dwave * (0.01 if ref != "btc-reference" else 1), base, now, shared=True)
    written["TRX/1d"] = _write("tron", SOURCE, "TRXUSD", "USD", "1d", grid_1d, 0.7 * dwave, 5.0, now)

    screen.clear_cache()
    resp = universe_analytics.build_universe(today, now)
    facts["universe"]["count"] = resp.count
    facts["universe"]["coins"] = {c.symbol: {"unassigned": c.unassigned, "narratives": c.narratives,
                                             "price_source": c.price_source.state,
                                             "lineage": [r.change for r in c.lineage],
                                             "cells": {m.source_id: {"state": m.state,
                                                                     "registry_status": m.registry_status,
                                                                     "market": m.market, "quote": m.quote,
                                                                     "multiplier": m.multiplier}
                                                       for m in c.markets}} for c in resp.coins}
    after = {"narrative_count": next((n.count for n in resp.narratives if n.id == universe_seed.NARRATIVE), 0),
             "unassigned_count": sum(c.unassigned for c in resp.coins), "parity_match": resp.parity.match}
    return _facts(now, anchor, anchor_b, before, after, written)


def _hand_returns(cid: str, anchor: pd.Timestamp, now) -> dict:
    """US-dollar and BTC-relative change from the stored bars, by the REF 8.4 formula, at the coin's newest bar."""
    c = bar_store.read_usd_bars(cid, "1h", anchor, pd.Timestamp(now).floor("1h"), now=now).frame.set_index("ts_open")
    b = bar_store.read_usd_bars("btc-reference", "1h", anchor, pd.Timestamp(now).floor("1h"),
                                now=now).frame.set_index("ts_open")
    p0 = c.loc[anchor, "open_usd"]
    last = c.index[-1]
    usd = c.loc[last, "close_usd"] / p0 - 1
    same = c["quote"].iloc[0] == b["quote"].iloc[0]
    col_o, col_c = ("open", "close") if same else ("open_usd", "close_usd")
    both = [t for t in c.index if t in b.index]
    tb = both[-1]
    rel = (c.loc[tb, col_c] / c.loc[anchor, col_o]) / (b.loc[tb, col_c] / b.loc[anchor, col_o]) - 1
    closes = (c["close_usd"] / p0 - 1)
    return {"usd": float(usd), "btc": float(rel), "peak": float(closes.max()), "end": float(closes.iloc[-1])}


def _hand_corr(cid: str, now) -> dict:
    """Pearson correlation and beta of 1h log returns with BTC over the last 720 returns (plain numpy)."""
    end = pd.Timestamp(now).floor("1h")
    c = bar_store.read_usd_bars(cid, "1h", end - 721 * H, end, now=now).frame.set_index("ts_open")["close_usd"]
    b = bar_store.read_usd_bars("btc-reference", "1h", end - 721 * H, end, now=now).frame.set_index(
        "ts_open")["close_usd"]
    bend = b.index[-1] + H
    rc = np.log(c / c.shift(1))[c.index.to_series().diff() == H]
    rb = np.log(b / b.shift(1))[b.index.to_series().diff() == H]
    idx = [t for t in rc.index if t in rb.index and bend - 720 * H <= t < bend]
    x, y = rc.loc[idx].to_numpy(), rb.loc[idx].to_numpy()
    r = float(np.corrcoef(x, y)[0, 1])
    beta = float(np.cov(x, y, ddof=1)[0, 1] / np.var(y, ddof=1))
    return {"r": r, "beta": beta, "bars_used": len(idx), "btc_vol_7d": float(np.std(
        np.log(b / b.shift(1))[b.index.to_series().diff() == H].loc[lambda s: s.index >= bend - 168 * H].to_numpy(),
        ddof=1) * math.sqrt(24))}


def _facts(now, anchor, anchor_b, before, after, written) -> dict:
    a = _iso(anchor).replace(":00Z", "Z")              # "YYYY-MM-DDTHH:MMZ", the selection.ts form
    u = screen.build_screen(a, "1h", "usd", [], now)
    b = screen.build_screen(a, "1h", "btc", [], now)
    ub = screen.build_screen(_iso(anchor_b).replace(":00Z", "Z"), "1h", "usd", [], now)
    lines = {x.symbol: x for x in u.lines}
    blines = {x.symbol: x for x in b.lines}
    drawn = [x for x in u.lines if x.state in ("ok", "stale", "source-unavailable")]
    listed = {r.symbol: r.change.value for r in [*u.list_, *u.own_start_list]}
    blisted = {r.symbol: r.change.value for r in [*b.list_, *b.own_start_list]}
    co = cm.build_co_movement("1h", "30d", [], None, now)
    rows = {r.symbol: r for r in co.rows}
    coll = collection_analytics.build_collection(now)
    binance = next((s for s in coll.bar_sources if s.source_id == SOURCE), None)
    trx = _hand_returns("tron", anchor, now)
    zro = _hand_returns("layerzero", anchor, now)
    return {
        "now": _iso(now), "anchor": a, "anchor_resolved": u.anchor_resolved.instant, "anchor_b": _iso(anchor_b),
        "phase01_before": before, "phase01_after": after, "written": written,
        "added_coins": list(COINS),
        "manifest_coin": "TRX", "hand": {"TRX": trx, "ZRO": zro},
        "screen": {"usd": listed.get("TRX"), "btc": blisted.get("TRX"),
                   "states": {s: x.state for s, x in lines.items()},
                   "btc_states": {s: x.state for s, x in blines.items()},
                   "own_start": {s: x.own_start.date for s, x in lines.items() if x.own_start},
                   "gap_nulls": {s: sum(v is None for v in x.values[1:]) for s, x in lines.items()
                                 if x.state == "ok" and not x.own_start},
                   "drawn": len(drawn), "coverage": u.coverage.model_dump(),
                   "unavailable_by_state": u.unavailable_by_state,
                   "anchor_b_states": {s: x.state for s, x in ((y.symbol, y) for y in ub.lines)},
                   "quotes": {s: x.quote for s, x in lines.items() if x.state == "ok"},
                   "max": {s: max(v for v in x.values if v is not None) for s, x in lines.items() if x in drawn}},
        "co_movement": {"hand": _hand_corr("tron", now),
                        "rows": {s: {"state": r.corr_btc.state, "r": r.corr_btc.value.r if r.corr_btc.value else None,
                                     "low": r.corr_btc.value.low if r.corr_btc.value else None,
                                     "high": r.corr_btc.value.high if r.corr_btc.value else None,
                                     "beta": r.beta_btc.value, "bars_used": r.span.bars_used,
                                     "bars_expected": r.span.bars_expected} for s, r in rows.items()},
                        "btc_vol": {w: v.value for w, v in co.reference.btc_vol_per_day.items()}},
        "collection": {"source_label": binance.label if binance else None,
                       "gap_count_1h": next((iv.gap_count.value for iv in binance.intervals if iv.interval == "1h"),
                                            None) if binance else None,
                       "conversion": [c.quote for c in coll.conversion]},
    }


def check(facts: dict, universe_facts: dict | None = None) -> list[str]:
    s = facts.get("screen", {})
    st = s.get("states", {})
    hand = facts.get("hand", {}).get("TRX", {})
    cmr = facts.get("co_movement", {}).get("rows", {})
    ch = facts.get("co_movement", {}).get("hand", {})
    quotes = s.get("quotes", {})
    maxes = s.get("max", {})
    bulk = [v for k, v in maxes.items() if k != "ZRO"]
    want = {
        "same-period USD coin": quotes.get("TRX") == "USD" and st.get("TRX") == "ok",
        "same-period USDT coin": quotes.get("AVAX") == "USDT",
        "same-period USDC coin": quotes.get("HBAR") == "USDC",
        "late-start coin": "LTC" in s.get("own_start", {}),
        "gapped coin": s.get("gap_nulls", {}).get("BCH", 0) >= 2,
        "anchor-not-covered coin (listing unknown)": st.get("ZEC") == "anchor-not-covered",
        "conversion-unavailable coin": s.get("anchor_b_states", {}).get("HBAR") == "conversion-unavailable",
        "identity-unverified coin": st.get("XMR") == "identity-unverified",
        "no-market-data-source coin": st.get("QZX") == "no-market-data-source",
        "at least 12 drawn lines": s.get("drawn", 0) >= 12,
        "clipped outlier coin": maxes.get("ZRO", 0) > 2 and bool(bulk) and max(bulk) < 0.5,
        "manifest value (US dollars)": s.get("usd") is not None and abs(s["usd"] - hand.get("usd", 1e9)) < 1e-9,
        "manifest value (relative to BTC)": s.get("btc") is not None and abs(s["btc"] - hand.get("btc", 1e9)) < 1e-9,
        "co-movement ok coin": cmr.get("TRX", {}).get("state") == "ok"
                               and abs((cmr["TRX"].get("r") or 9) - ch.get("r", 0)) < 1e-9
                               and abs((cmr["TRX"].get("beta") or 9) - ch.get("beta", 0)) < 1e-9,
        "co-movement not-enough-history (575/720)": cmr.get("ADA", {}).get("state") == "not-enough-history"
                                                    and cmr["ADA"].get("bars_used") == 575,
        "co-movement gapped coin": cmr.get("BCH", {}).get("bars_used") == 717,
        "co-movement USDT coin": cmr.get("AVAX", {}).get("state") == "ok",
        "BTC volatility context": all(v is not None for v in facts.get("co_movement", {}).get("btc_vol", {}).values()),
        "Phase 01 facts unchanged": facts.get("phase01_before") == facts.get("phase01_after"),
        "collection block": bool(facts.get("collection", {}).get("source_label")),
    }
    out = [name for name, ok in want.items() if not ok]
    if universe_facts is not None:
        out += [f"Phase 01 state: {p}" for p in universe_seed.check(universe_facts)]
    return out
