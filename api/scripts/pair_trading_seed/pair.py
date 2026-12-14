"""Pair view fixture for the Pair Trading E2E (Phase 04 Step F1). Runs after the Phase 03 screen seed.

Uses the Phase 03 seed coins where they already hold a designed state and writes through the real writers only:
  - pairs: two quotes AVAX (USDT) / HBAR (USDC) on the moving seeded conversion bars; the gapped coin BCH against
    TRX (BCH's two-bar hole is the designed gap band); TRX / ZEC (`anchor-not-covered`); ADA / TRX for the
    context's `not-enough-history`;
  - 15m bars for those legs and the `usdt-usd` / `usdc-usd` 15m conversion series over the last 72 hours (48 hours
    plus one day), skipping any span an earlier seed wrote, so the inset and `tf=15m` draw;
  - activity: AVAX gets a second Binance spot market (AVAXUSDC) and a Bybit spot market (AVAXUSDT, no taker-buy
    volume) with their own 1h bars, and a verified Binance USD-M perp row; CoinGecko row-2 copies for AVAX (Binance
    USDT and USDC, Bybit, one other venue) and HBAR (older than 24 h: stale), and a row-3 copy with a matched
    AVAX perp and an unmatched one (`identity-unverified`), stored through `coingecko_store` (real DPAPI under
    Playwright; the fake codec under pytest).
The manifest's pair figures are worked from the stored closes with plain arithmetic, independent of `pair.py`.
F20 rule: the facts the earlier E2E specs read (universe count and narrative counts, the Phase 03 screen and
co-movement facts) are recomputed after this seed through the same analytics and must be equal; `check()` names
every designed state that did not come out.
"""
from __future__ import annotations

import json
import math
import os
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from api.analytics.pair_trading import activity, pair, pair_context, screen
from api.analytics.pair_trading import universe as universe_analytics
from api.data import cache
from api.data.pair_trading import bar_store, coingecko_store, identity
from api.scripts.pair_trading_seed import screen as screen_seed

H = pd.Timedelta(hours=1)
Q = pd.Timedelta(minutes=15)
PAIRS = {"two_quote": ("AVAX", "HBAR"), "gap": ("BCH", "TRX"), "not_covered": ("TRX", "ZEC"),
         "short_history": ("ADA", "TRX")}
INSET_LEGS = ("AVAX", "HBAR", "BCH", "TRX")
N_15M = 72 * 4
EXTRA = {  # AVAX's added markets: (source, market, quote, kind, volume per bar in quote units, taker-buy base)
    "AVAXUSDC": ("binance-spot", "AVAXUSDC", "USDC", "spot", 2000.0, 700.0),
    "BYBIT-AVAXUSDT": ("bybit-spot", "AVAXUSDT", "USDT", "spot", 1500.0, None),
}
PERP = ("binance-usdm", "AVAXUSDT", "USDT")
GUARDED_SCREEN = ("usd", "btc", "states", "btc_states", "own_start", "gap_nulls", "drawn", "coverage",
                  "unavailable_by_state", "anchor_b_states", "quotes", "max")


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _cid(sym: str) -> str:
    return screen_seed.COINS[sym][0]


def guarded(facts: dict) -> dict:
    """The facts the earlier E2E specs read: universe counts and the Phase 03 screen and co-movement facts."""
    u, s = facts["universe"], facts["screen"]
    return {"universe": {k: u.get(k) for k in ("count", "narrative_count", "unassigned_count", "parity_match")},
            "screen": {k: s["screen"].get(k) for k in GUARDED_SCREEN},
            "co_movement": s["co_movement"]["rows"], "anchor": s["anchor_resolved"]}


def _recompute(today, facts: dict) -> dict:
    s = facts["screen"]
    now = datetime.fromisoformat(s["now"].replace("Z", "+00:00"))
    anchor = pd.Timestamp(s["anchor_resolved"])
    again = screen_seed._facts(now, anchor, pd.Timestamp(s["anchor_b"]), s["phase01_before"], s["phase01_after"],
                               s["written"])
    resp = universe_analytics.build_universe(today, now)
    u = {"count": resp.count, "narrative_count": next((n.count for n in resp.narratives
                                                       if n.id == facts["universe"].get("narrative")), 0),
         "unassigned_count": sum(c.unassigned for c in resp.coins), "parity_match": resp.parity.match}
    return {"universe": u, "screen": {k: again["screen"].get(k) for k in GUARDED_SCREEN},
            "co_movement": again["co_movement"]["rows"], "anchor": again["anchor_resolved"]}


def _market(source_id, market, quote, kind) -> dict:
    return {"source_id": source_id, "market": market, "kind": kind, "quote": quote, "multiplier": 1,
            "status": "verified", "evidence": {"method": "venue-field", "ref": "E2E fixture: venue instrument list",
                                               "checked_at": "2026-12-04"},
            "listing_start": {"date": None, "at": None, "basis": "unknown"}, "valid_from": None, "valid_to": None}


def _identity() -> None:
    reg = json.loads(identity.path().read_text(encoding="utf-8"))
    markets = reg["coins"][_cid("AVAX")]["markets"]
    have = {(m["source_id"], m["market"]) for m in markets}
    for sid, market, quote, kind, _v, _t in EXTRA.values():
        if (sid, market) not in have:
            markets.append(_market(sid, market, quote, kind))
    if (PERP[0], PERP[1]) not in have:
        markets.append(_market(*PERP, "perp"))
    cache._atomic_write_json(reg, identity.path())
    identity.load_registry(overlay=False)


def _bars_1h(now) -> dict[str, int]:
    newest_open = pd.Timestamp(now).floor("1h") - H
    grid = pd.date_range(newest_open - 29 * H, newest_open, freq="1h")
    out = {}
    for k, (sid, market, quote, _kind, vol, taker) in enumerate(EXTRA.values()):
        rows = []
        for i, t in enumerate(grid):
            c = 30.0 + k + 0.1 * math.sin(i / 3)
            o = 30.0 + k + 0.1 * math.sin((i - 1) / 3)
            rows.append({"ts_open": t, "open": o, "high": max(o, c), "low": min(o, c), "close": c,
                         "volume_base": vol / c, "volume_quote": vol, "trade_count": 10,
                         "taker_buy_base": taker / c if taker else None, "source_id": sid, "market": market,
                         "quote": quote, "fetched_at": now})
        out[f"AVAX/{sid}/{market}"] = bar_store.write_bars(_cid("AVAX"), sid, market, "1h", rows, now=now)
    return out


def _bars_15m(now) -> dict[str, int]:
    grid = pd.date_range(pd.Timestamp(now).floor("15min") - N_15M * Q, pd.Timestamp(now).floor("15min") - Q,
                         freq="15min")
    wave = 0.01 * np.sin(np.arange(N_15M) / 9)
    out = {}
    for ref, (market, quote, base) in screen_seed.SHARED.items():
        if ref == "btc-reference":
            continue
        out[f"{ref}/15m"] = screen_seed._write(ref, screen_seed.SHARED_SOURCE[ref], market, quote, "15m", grid,
                                               0.1 * wave, base, now, shared=True)
    for k, sym in enumerate(INSET_LEGS):
        cid, _name, quote, _role = screen_seed.COINS[sym]
        out[f"{sym}/15m"] = screen_seed._write(cid, screen_seed.SOURCE, f"{sym}{quote}", quote, "15m", grid,
                                               wave * (1 + 0.3 * k), 5.0 + k, now, shared=True)
    return out


def _ticker(identifier, name, target, at, *, spread=0.05, up=2.0e5, down=1.8e5, vol=3.0e7, base="AVAX"):
    return {"market": {"identifier": identifier, "name": name}, "base": base, "target": target,
            "coin_id": _cid("AVAX") if base == "AVAX" else _cid("HBAR"), "target_coin_id": None,
            "bid_ask_spread_percentage": spread, "cost_to_move_up_usd": up, "cost_to_move_down_usd": down,
            "volume": 1e6, "converted_volume": {"usd": vol}, "last_traded_at": at, "timestamp": at,
            "is_stale": False, "is_anomaly": False}


def _coingecko(now) -> None:
    fresh = _iso(pd.Timestamp(now) - pd.Timedelta(minutes=20))
    old = _iso(pd.Timestamp(now) - pd.Timedelta(hours=30))
    coingecko_store.replace_newest(activity.TICKERS, _cid("AVAX"), {"coin_id": _cid("AVAX"), "page": 1, "tickers": [
        _ticker("binance", "Binance", "USDT", fresh, vol=4.1e7), _ticker("binance", "Binance", "USDC", fresh, vol=9.0e6),
        _ticker("bybit_spot", "Bybit", "USDT", fresh, spread=0.08, vol=1.2e7),
        _ticker("okx", "OKX", "USDT", fresh, vol=2.2e7)]}, fetched_at=now)
    coingecko_store.replace_newest(activity.TICKERS, _cid("HBAR"), {"coin_id": _cid("HBAR"), "page": 1, "tickers": [
        _ticker("binance", "Binance", "USDC", old, base="HBAR")]}, fetched_at=pd.Timestamp(now).to_pydatetime()
        - timedelta(hours=30))
    last = int((pd.Timestamp(now) - pd.Timedelta(minutes=5)).timestamp())
    rows = [{"market": "Binance (Futures)", "exchange_id": "binance_futures", "symbol": "AVAXUSDT", "index_id": "AVAX",
             "contract_type": "perpetual", "price": "30.10", "index": 30.05, "basis": 0.0012, "funding_rate": 0.01,
             "open_interest": 4.4e7, "volume_24h": 1.9e8, "last_traded_at": last},
            {"market": "Binance (Futures)", "exchange_id": "binance_futures", "symbol": "AVAXUSD_PERP",
             "index_id": "AVAX", "contract_type": "perpetual", "price": "30.11", "index": 30.05, "basis": 0.002,
             "funding_rate": 0.01, "open_interest": 1.1e6, "volume_24h": 2.0e6, "last_traded_at": last}]
    coingecko_store.write(activity.DERIVATIVES, {"tickers": rows, "pages": 1, "capped": False}, fetched_at=now)


def _frame(cid: str, start, end, now) -> pd.DataFrame:
    return bar_store.read_usd_bars(cid, "1h", start, end, now=now).frame.set_index("ts_open")


def _hand_pair(long: str, short: str, anchor: pd.Timestamp, now) -> dict:
    """REF 8.5 by hand from the stored closes: last bar where both legs have a US-dollar close."""
    end = pd.Timestamp(now).floor("1h")
    a, b = _frame(_cid(long), anchor, end, now), _frame(_cid(short), anchor, end, now)
    joined = [t for t in a.index if t in b.index and pd.notna(a.loc[t, "close_usd"]) and pd.notna(b.loc[t, "close_usd"])]
    k = joined[-1]
    r_l = a.loc[k, "close_usd"] / a.loc[anchor, "open_usd"] - 1
    r_s = b.loc[k, "close_usd"] / b.loc[anchor, "open_usd"] - 1
    native = a["quote"].iloc[0] == b["quote"].iloc[0]
    o, c = ("open", "close") if native else ("open_usd", "close_usd")
    r0 = a.loc[anchor, o] / b.loc[anchor, o]
    rk = a.loc[k, c] / b.loc[k, c]
    out = {"long": long, "short": short, "long_change": float(r_l), "short_change": float(r_s),
           "ratio_0": float(r0), "ratio_k": float(rk), "ratio_change": float(rk / r0 - 1), "last_at": _iso(k + H),
           "p0_long": float(a.loc[anchor, "open_usd"]), "last_long": float(a.loc[k, "close_usd"])}
    for wl in (0.5, 0.7):
        f = wl * r_l - (1 - wl) * r_s
        out[f"fraction_{wl}"] = float(f)
        out[f"usd_{wl}_1000"] = float(1000 * f)
        out[f"usd_{wl}_2500"] = float(2500 * f)
    return out


def _hand_spread(long: str, short: str, now) -> dict:
    end = pd.Timestamp(now).floor("1h")
    a, b = (_frame(_cid(s), end - 721 * H, end, now)["close_usd"].dropna() for s in (long, short))
    ra = np.log(a / a.shift(1))[a.index.to_series().diff() == H]
    rb = np.log(b / b.shift(1))[b.index.to_series().diff() == H]
    idx = [t for t in ra.index if t in rb.index and end - 720 * H <= t < end]
    d = ra.loc[idx].to_numpy() - rb.loc[idx].to_numpy()
    return {"value": float(np.std(d, ddof=1) * math.sqrt(24)) if len(d) > 1 else None, "bars_used": len(idx)}


def seed(today, facts: dict) -> dict:
    """Extend the fixture; `facts` is the manifest so far. Returns the Phase 04 facts."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    before = guarded(facts)
    _identity()
    written = {**_bars_1h(now), **_bars_15m(now)}
    try:
        _coingecko(now)
        coingecko_seeded = True
    except OSError:
        if os.name == "nt":
            raise
        coingecko_seeded = False
    screen.clear_cache()
    after = _recompute(today, facts)
    anchor_txt = facts["screen"]["anchor"]
    anchor = pd.Timestamp(facts["screen"]["anchor_resolved"])
    bch = bar_store.read_usd_bars(_cid("BCH"), "1h", anchor, pd.Timestamp(now).floor("1h"), now=now)
    gap = bch.gaps[0] if bch.gaps else None
    two = _hand_pair(*PAIRS["two_quote"], anchor, now)
    # Real analytics, for check() only (the manifest values above are by hand).
    p2 = pair.build_pair(*PAIRS["two_quote"], anchor_txt, "1h", 0.5, 1000.0, now)
    pg = pair.build_pair(*PAIRS["gap"], anchor_txt, "1h", 0.5, 1000.0, now)
    pn = pair.build_pair(*PAIRS["not_covered"], anchor_txt, "1h", 0.5, 1000.0, now)
    ctx = pair_context.build_context(*PAIRS["short_history"], "1h", "30d", 0.5, now)
    ctx2 = pair_context.build_context(*PAIRS["two_quote"], "1h", "30d", 0.5, now)
    act = activity.build_activity(*PAIRS["two_quote"], now)
    rows = act.legs.long.rows
    cm_rows = facts["screen"]["co_movement"]["rows"]
    return {
        "now": _iso(now), "anchor": anchor_txt, "pairs": {k: {"long": v[0], "short": v[1]} for k, v in PAIRS.items()},
        "coingecko_seeded": coingecko_seeded,
        "written": written, "guarded_before": before, "guarded_after": after,
        "two_quote": two,
        "gap": {"start": _iso(gap[0]) if gap else None, "end": _iso(gap[1]) if gap else None,
                "bars": int((gap[1] - gap[0]) / H) if gap else 0},
        "context": {"beta_long": cm_rows["AVAX"]["beta"], "beta_short": cm_rows["HBAR"]["beta"],
                    "spread": _hand_spread(*PAIRS["two_quote"], now)},
        "analytics": {
            "two_quote_states": [p2.ratio_change.state, p2.fixed_amount_result_usd.state, p2.long_change.state],
            "two_quote_ratio_change": p2.ratio_change.value,
            "gap_starts": [g.start for g in pg.ratio.gaps],
            "not_covered": [pn.ratio_change.state, pn.ratio_change.reason],
            "short_history": [ctx.legs.long.corr_btc.state, ctx.pair_spread_vol_per_day.state],
            "context_spread": ctx2.pair_spread_vol_per_day.value,
            "inset_values": sum(v is not None for v in p2.inset.values),
            "rows": [[r.row_kind, r.venue, r.quote, r.volume.value, r.buyer_initiated_volume.state,
                      r.funding_rate.state] for r in rows],
            "short_rows": [[r.row_kind, r.spread.state] for r in act.legs.short.rows],
        },
    }


def check(facts: dict) -> list[str]:
    a = facts.get("analytics", {})
    two = facts.get("two_quote", {})
    rows = a.get("rows", [])
    venues = [(r[0], r[1], r[2]) for r in rows]
    own = [r for r in rows if r[0] == "venue-bars" and r[1] == "Binance"]
    want = {
        "guarded earlier facts unchanged": facts.get("guarded_before") == facts.get("guarded_after"),
        "two-quote pair figures": a.get("two_quote_states") == ["ok", "ok", "ok"]
                                  and abs((a.get("two_quote_ratio_change") or 9) - two.get("ratio_change", 0)) < 1e-9,
        "designed gap band": facts.get("gap", {}).get("start") in a.get("gap_starts", [])
                             and facts.get("gap", {}).get("bars") == 2,
        "anchor-not-covered pair": a.get("not_covered", [""])[0] == "anchor-not-covered",
        "not-enough-history leg": a.get("short_history", [""])[0] == "not-enough-history",
        "context spread volatility": a.get("context_spread") is not None
                                     and abs(a["context_spread"] - facts.get("context", {}).get("spread", {}).get(
                                         "value", 0)) < 1e-9,
        "15m inset": a.get("inset_values", 0) >= 100,
        "two venue rows with different values": len(own) >= 2 and own[0][3] is not None and own[1][3] is not None
                                                and own[0][3] != own[1][3],
        "Bybit row with missing buyer-initiated volume": any(r[0] == "venue-bars" and r[1] == "Bybit"
                                                             and r[4] == "missing" for r in rows),
    }
    if facts.get("coingecko_seeded", True):
        want.update({
            "via CoinGecko row directly under its venue row": venues[:2] == [("venue-bars", "Binance", "USDT"),
                                                                             ("coingecko-ticker", "Binance", "USDT")],
            "matched derivative": any(r[0] == "coingecko-derivative" and r[5] == "ok" for r in rows),
            "unmatched derivative (identity-unverified)": any(r[0] == "coingecko-derivative"
                                                              and r[5] == "identity-unverified" for r in rows),
            "stale CoinGecko copy": ["coingecko-ticker", "stale"] in a.get("short_rows", []),
        })
    return [name for name, ok in want.items() if not ok]
