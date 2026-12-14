"""Per-venue trading activity of the two legs (Phase 04 Step C; Q-P04-1 = A, Q-P04-2 = A; contracts REF 10, 16).

Rows per leg, never added together:
- `venue-bars`: one per verified current spot market of an approved bar source (`SOURCE_ORDER`, then USDT, USDC,
  USD), from the stored 1h bars (`bar_store.read_usd_markets_many`, one batched read of the last 25 completed bars).
  The 24 h figures use the 24 bars ending at that series' own newest stored bar (the collector's hourly sweep runs at
  no fixed minute) and need all 24 bars and their conversion bars. Buyer-initiated volume is the taker-buy base
  volume (coins); seller-initiated is base volume minus it (derived). An unverified market is listed with no figure.
- `coingecko-ticker`: the leg's newest stored CoinGecko row-2 copy (`coingecko-tickers`, page 1). A ticker of one of
  the leg's own venues sits directly under the `venue-bars` row of the same venue and quote; an own-venue ticker
  whose quote has no own row follows that venue's last own row; a verified venue market missing from the page reads
  `missing`. Every other ticker goes to `other_coingecko_tickers` in CoinGecko's order.
- `coingecko-derivative`: rows of the newest row-3 copy (`coingecko-derivatives`) whose (`exchange_id` mapped to a
  source, `symbol`) equals a verified current perp row of the leg's coin; a ticker of the leg's index that matches
  none is listed `identity-unverified` with no figure. CoinGecko's own coin id never attaches a row.

CoinGecko values are dated by their own trade time (`stale` past 24 h, `coingecko_store.age_state`); a source whose
last run failed marks only its own rows `source-unavailable` with the reason and time. Store reads only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pandas as pd

from api.analytics.pair_trading import anchors, coin_list, pair
from api.analytics.pair_trading.screen import cached
from api.data import cache
from api.data.pair_trading import (activity_coingecko_derivatives, activity_coingecko_tickers, bar_store,
                                   coingecko_store, identity, sources)
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import CARRIES_VALUE, Provenance, Sourced
from api.models.pair_trading.pair import ActivityLeg, ActivityRow, PairActivityLegs, PairActivityResponse

TICKERS = activity_coingecko_tickers.SOURCE_ID
DERIVATIVES = activity_coingecko_derivatives.SOURCE_ID
WINDOW_BARS = 24
READ_BARS = 25
VENUE = {"binance-spot": "Binance", "bybit-spot": "Bybit"}
TICKER_VENUE = activity_coingecko_tickers.MARKET_SOURCE            # CoinGecko market -> bar source (CG6)
DERIVATIVE_SOURCE = activity_coingecko_derivatives.EXCHANGE_SOURCE  # CoinGecko exchange -> perp source (CG6)
DERIVATIVE_VENUE = {"binance-usdm": "Binance USD-M perp", "bybit-linear": "Bybit perp",
                    "hyperliquid-perp": "Hyperliquid perp"}
MEASURES = ("last_close_usd", "volume", "buyer_initiated_volume", "seller_initiated_volume", "open_interest",
            "funding_rate", "perp_spot_gap", "spread", "depth_up_usd", "depth_down_usd")
NOT_ON_PAGE = "not on CoinGecko's first ticker page"
NO_TAKER = {"bybit-spot": "Bybit klines carry no taker-buy volume"}


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _none(state: str, reason: str) -> Sourced[float]:
    return Sourced[float](value=None, state=state, reason=reason)


def _row(kind, venue, market, label, source_id, quote, **measures) -> ActivityRow:
    filled = {m: measures.get(m) or _none("not-covered", "not measured on this row") for m in MEASURES}
    return ActivityRow(row_kind=kind, venue=venue, market=market, label=label, source_id=source_id, quote=quote,
                       **filled)


def _same_state(state: str, reason: str, **only) -> dict:
    return {m: _none(state, reason) for m in (only or MEASURES)}


# --- cache key ----------------------------------------------------------------------------------------------------

def _newest_name(folder) -> str | None:
    try:
        names = [p.name for p in folder.iterdir() if coingecko_store.NAME_RE.fullmatch(p.name)]
    except OSError:
        return None
    return max(names, default=None)


def build_activity(long: str, short: str, now: datetime, *,
                   universe: universe_data.PairUniverse | None = None) -> PairActivityResponse:
    """Raises `AnchorError` (equal legs) and `LegNotFound`."""
    pu = universe if universe is not None else universe_data.load(pd.Timestamp(now).date())
    lrow, srow = pair.resolve_legs(long, short, pu)
    marks = tuple(_newest_name(coingecko_store.root(TICKERS) / c) if c else None for c in (lrow.coin_id, srow.coin_id))
    key = ("pair-activity", long, short, lrow.coin_id, srow.coin_id, anchors.newest_close("1h", now), marks,
           _newest_name(coingecko_store.root(DERIVATIVES)), str(cache.cache_root()), identity.registry_stamp(),
           str(sources.path()))
    out = cached(key, ("1h",), lambda: _compute(lrow, srow, now))
    return coin_list.relabel(out, now) if coin_list.missing(pu) else out


# --- own bars -------------------------------------------------------------------------------------------------------

def _markets(coin, rows) -> tuple[list, list]:
    """(verified, unverified) current spot markets of approved bar sources, in source then quote order."""
    srcs = [s for s in bar_store.SOURCE_ORDER if s in rows and rows[s].family == "bars"
            and sources.permits(s, "display", rows)]
    qrank = {q: i for i, q in enumerate(bar_store.QUOTE_ORDER)}
    ok, unv = [], []
    for sid in srcs:
        ms = [m for m in coin.markets if m.source_id == sid and m.kind == "spot" and m.valid_to is None]
        for m in sorted(ms, key=lambda m: qrank.get(m.quote, 9)):
            (ok if m.status == "verified" else unv if m.status in ("unverified", "legacy") else []).append(m)
    return ok, unv


def _venue_row(s: bar_store.UsdBarSeries, m, rows) -> ActivityRow:
    venue = VENUE.get(m.source_id, rows[m.source_id].label)
    label = rows[m.source_id].label
    base = dict(kind="venue-bars", venue=venue, market=m.market, label=label, source_id=m.source_id, quote=m.quote)
    gaps = dict(open_interest=_none("not-covered", "spot market"), funding_rate=_none("not-covered", "spot market"),
                perp_spot_gap=_none("not-covered", "spot market"),
                spread=_none("not-covered", "see the via CoinGecko row"),
                depth_up_usd=_none("not-covered", "see the via CoinGecko row"),
                depth_down_usd=_none("not-covered", "see the via CoinGecko row"))
    if s.market is None or s.state not in CARRIES_VALUE or s.frame.empty:
        state = s.state if s.state not in CARRIES_VALUE else "not-collected-yet"
        reason = s.reason or ("no 1h bar in the last 25 hours" if state == "not-collected-yet" else state)
        return _row(**base, **{**_same_state(state, reason, last_close_usd=1, volume=1, buyer_initiated_volume=1,
                                              seller_initiated_volume=1), **gaps})
    f = s.frame
    newest = f["ts_open"].iloc[-1]
    step = pd.Timedelta(hours=1)
    observed = _iso(newest + step)
    since = s.unavailable_since if s.state == "source-unavailable" else None
    fetched = s.prov.fetched_at if s.prov else None

    def val(v: float, unit: str) -> Sourced[float]:
        return Sourced[float](value=float(v), state=s.state, unavailable_since=since, prov=Provenance(
            source_id=m.source_id, source_label=label, venue=label, observed_at=observed, fetched_at=fetched,
            unit=unit, quote=m.quote, fx_source_id=s.prov.fx_source_id if s.prov else None,
            fx_observed_at=s.prov.fx_observed_at if s.prov else None))

    last = f["close_usd"].iloc[-1]
    last_close = (val(last, "US dollars per coin") if pd.notna(last) else
                  _none("conversion-unavailable", f"no {m.quote}/USD conversion bar for the newest bar"))
    w = f[f["ts_open"] > newest - WINDOW_BARS * step]
    measures: dict = {"last_close_usd": last_close}
    if len(w) < WINDOW_BARS:
        why = f"{len(w)} of {WINDOW_BARS} hourly bars in the 24 hours to {observed}"
        measures.update(_same_state("unavailable-input", why, volume=1, buyer_initiated_volume=1,
                                    seller_initiated_volume=1))
        return _row(**base, **measures, **gaps)
    lost = int(w["volume_usd"].isna().sum())
    measures["volume"] = (val(w["volume_usd"].sum(), "US dollars, 24 h") if not lost else _none(
        "unavailable-input", f"no US-dollar volume for {lost} of {WINDOW_BARS} hourly bars (quote volume or "
                             f"{m.quote}/USD conversion bar missing)"))
    taker = w["taker_buy_base"]
    if taker.isna().any():
        why = NO_TAKER.get(m.source_id, f"taker-buy volume absent in {int(taker.isna().sum())} of {WINDOW_BARS} bars")
        measures.update(_same_state("missing", why, buyer_initiated_volume=1, seller_initiated_volume=1))
    else:
        buy = float(taker.sum())
        measures["buyer_initiated_volume"] = val(buy, "coins, 24 h")
        no_base = int(w["volume_base"].isna().sum())
        measures["seller_initiated_volume"] = (
            val(float(w["volume_base"].sum()) - buy, "coins, 24 h (derived: base volume minus buyer-initiated)")
            if not no_base else _none("missing", f"base volume absent in {no_base} of {WINDOW_BARS} bars"))
    return _row(**base, **measures, **gaps)


# --- CoinGecko ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Cg:
    """A CoinGecko source's newest copy for a key, its state and the source's own status."""
    doc: dict | None
    state: str                                     # ok | not-collected-yet | source-unavailable | not-approved
    reason: str
    fetched_at: str | None
    status_reason: str
    since: str | None


def _cg(source_id: str, key: str | None, rows, now) -> _Cg:
    if source_id not in rows or not sources.permits(source_id, "display", rows):
        return _Cg(None, "not-approved", "", None, "", None)
    st = sources._read_status(source_id) or {}
    since = st.get("unavailable_since")
    status_reason = (st.get("reason") or "source failed") if since else ""
    got = coingecko_store.newest_key(source_id, key) if key is not None else coingecko_store.newest(source_id)
    if got is None:
        if since:
            return _Cg(None, "source-unavailable", status_reason, None, status_reason, since)
        return _Cg(None, "not-collected-yet", "no CoinGecko copy stored yet", None, "", None)
    at, sourced = got
    if sourced.state != "ok" or not isinstance(sourced.value, dict):
        return _Cg(None, "source-unavailable", coingecko_store.UNREADABLE, coingecko_store.iso(at), status_reason,
                   since)                          # dated only by a failed run, never by the request time
    return _Cg(sourced.value, "ok", "", coingecko_store.iso(at), status_reason, since)


def _num(v) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _cg_value(cg: _Cg, source_id: str, label: str, raw, observed: str, unit: str, now) -> Sourced[float]:
    x = _num(raw)
    if x is None:
        if cg.state == "source-unavailable":
            return _none("source-unavailable", cg.status_reason)
        return _none("missing", "CoinGecko gave no value")
    prov = Provenance(source_id=source_id, source_label=f"{label}", venue=label, observed_at=observed,
                      fetched_at=cg.fetched_at, unit=unit)
    if cg.since:
        return Sourced[float](value=x, state="source-unavailable", reason=cg.status_reason, prov=prov,
                              unavailable_since=cg.since)
    state, reason = coingecko_store.age_state({"observed_at": observed}, now)
    return Sourced[float](value=x, state=state, reason=reason, prov=prov)


def _observed(*candidates) -> str | None:
    for v in candidates:
        if isinstance(v, str) and v:
            try:
                return coingecko_store.iso(coingecko_store.parse_time(v))
            except ValueError:
                continue
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            return coingecko_store.iso(datetime.fromtimestamp(v, tz=timezone.utc))
    return None


def _ticker_row(t: dict, cg: _Cg, venue: str, now) -> ActivityRow:
    label = f"{venue} {coingecko_store.LABEL}"
    target, base = t.get("target"), t.get("base")
    observed = _observed(t.get("last_traded_at"), t.get("timestamp"), cg.fetched_at) or cg.fetched_at or ""
    conv = t.get("converted_volume") if isinstance(t.get("converted_volume"), dict) else {}
    note = "; ".join(w for w, flag in (("CoinGecko marks this ticker stale", t.get("is_stale")),
                                      ("CoinGecko marks this ticker anomalous", t.get("is_anomaly"))) if flag)

    def v(raw, unit):
        out = _cg_value(cg, TICKERS, label, raw, observed, unit, now)
        return out.model_copy(update={"reason": "; ".join(x for x in (out.reason, note) if x)}) if note else out

    return _row("coingecko-ticker", venue, f"{base}/{target}" if base and target else None, label, TICKERS,
                target if isinstance(target, str) else None,
                spread=v(t.get("bid_ask_spread_percentage"), "percent of price, bid-ask, as CoinGecko states it"),
                depth_up_usd=v(t.get("cost_to_move_up_usd"), "US dollars to move the price up 2%"),
                depth_down_usd=v(t.get("cost_to_move_down_usd"), "US dollars to move the price down 2%"),
                volume=v(conv.get("usd"), "US dollars, 24 h, as CoinGecko states it"),
                last_close_usd=_none("not-covered", "price taken from the venue's own bars"),
                buyer_initiated_volume=_none("not-covered", "not given by CoinGecko"),
                seller_initiated_volume=_none("not-covered", "not given by CoinGecko"),
                open_interest=_none("not-covered", "spot market"), funding_rate=_none("not-covered", "spot market"),
                perp_spot_gap=_none("not-covered", "spot market"))


def _placeholder_ticker(m, cg: _Cg, rows) -> ActivityRow:
    venue = VENUE.get(m.source_id, rows[m.source_id].label)
    if cg.doc is None:
        state, reason = cg.state, cg.reason
    else:
        state, reason = "missing", NOT_ON_PAGE
    cells = _same_state(state, reason, spread=1, depth_up_usd=1, depth_down_usd=1, volume=1)
    return _row("coingecko-ticker", venue, None, f"{venue} {coingecko_store.LABEL}", TICKERS, m.quote, **cells,
                last_close_usd=_none("not-covered", "price taken from the venue's own bars"),
                buyer_initiated_volume=_none("not-covered", "not given by CoinGecko"),
                seller_initiated_volume=_none("not-covered", "not given by CoinGecko"),
                open_interest=_none("not-covered", "spot market"), funding_rate=_none("not-covered", "spot market"),
                perp_spot_gap=_none("not-covered", "spot market"))


def _derivative_row(t: dict, cg: _Cg, sid: str | None, verified: bool, now) -> ActivityRow:
    venue = DERIVATIVE_VENUE.get(sid, str(t.get("market") or t.get("exchange_id") or "unknown venue"))
    label = f"{venue} {coingecko_store.LABEL}"
    symbol = t.get("symbol") if isinstance(t.get("symbol"), str) else None
    common = dict(last_close_usd=_none("not-covered", "CoinGecko perp price is in the contract's quote"),
                  buyer_initiated_volume=_none("not-covered", "not given by CoinGecko"),
                  seller_initiated_volume=_none("not-covered", "not given by CoinGecko"),
                  spread=_none("not-covered", "not given for perps"),
                  depth_up_usd=_none("not-covered", "not given for perps"),
                  depth_down_usd=_none("not-covered", "not given for perps"))
    if not verified:
        why = "no verified perp market with this symbol on this venue; no figure"
        return _row("coingecko-derivative", venue, symbol, label, DERIVATIVES, None, **common,
                    **_same_state("identity-unverified", why, volume=1, open_interest=1, funding_rate=1,
                                  perp_spot_gap=1))
    observed = _observed(t.get("last_traded_at"), cg.fetched_at) or cg.fetched_at or ""

    def v(raw, unit):
        return _cg_value(cg, DERIVATIVES, label, raw, observed, unit, now)

    return _row("coingecko-derivative", venue, symbol, label, DERIVATIVES, None, **common,
                volume=v(t.get("volume_24h"), "US dollars, 24 h, as CoinGecko states it"),
                open_interest=v(t.get("open_interest"), "US dollars, as CoinGecko states it"),
                funding_rate=v(t.get("funding_rate"), "percent per funding interval, as CoinGecko states it"),
                perp_spot_gap=v(t.get("basis"), "basis: perp price vs its index, as CoinGecko states it"))


def _absent_derivative(m, cg: _Cg, why: str) -> ActivityRow:
    venue = DERIVATIVE_VENUE[m.source_id]
    return _row("coingecko-derivative", venue, m.market, f"{venue} {coingecko_store.LABEL}", DERIVATIVES, m.quote,
                **_same_state("missing", why, volume=1, open_interest=1, funding_rate=1, perp_spot_gap=1),
                last_close_usd=_none("not-covered", "CoinGecko perp price is in the contract's quote"),
                buyer_initiated_volume=_none("not-covered", "not given by CoinGecko"),
                seller_initiated_volume=_none("not-covered", "not given by CoinGecko"),
                spread=_none("not-covered", "not given for perps"),
                depth_up_usd=_none("not-covered", "not given for perps"),
                depth_down_usd=_none("not-covered", "not given for perps"))


# --- assembly -------------------------------------------------------------------------------------------------------

def _leg(row, coin, read: dict, rows, derivs: _Cg, now) -> ActivityLeg:
    if coin is None:
        return ActivityLeg(symbol=row.symbol, coin_id=row.coin_id, state="no-market-data-source",
                           reason="no identity entry for this coin", rows=[], other_coingecko_tickers=[])
    ok, unv = _markets(coin, rows)
    tick = _cg(TICKERS, row.coin_id, rows, now)
    tickers = [t for t in (tick.doc or {}).get("tickers", []) if isinstance(t, dict)]
    out: list[ActivityRow] = []
    used: set[int] = set()

    def find(sid: str, quote: str) -> int | None:
        for i, t in enumerate(tickers):
            m = t.get("market") if isinstance(t.get("market"), dict) else {}
            if i not in used and TICKER_VENUE.get(m.get("identifier")) == sid and t.get("target") == quote:
                return i
        return None

    show_cg = tick.state != "not-approved"
    for sid in dict.fromkeys(m.source_id for m in ok):
        for m in (x for x in ok if x.source_id == sid):
            out.append(_venue_row(read[(row.coin_id, m.source_id, m.market)], m, rows))
            if not show_cg:
                continue
            i = find(sid, m.quote)
            if i is None:
                out.append(_placeholder_ticker(m, tick, rows))
            else:
                used.add(i)
                out.append(_ticker_row(tickers[i], tick, VENUE.get(sid, rows[sid].label), now))
        for i, t in enumerate(tickers):              # own-venue tickers whose quote has no own row
            m = t.get("market") if isinstance(t.get("market"), dict) else {}
            if i not in used and TICKER_VENUE.get(m.get("identifier")) == sid:
                used.add(i)
                out.append(_ticker_row(t, tick, VENUE.get(sid, rows[sid].label), now))
    for m in unv:
        venue = VENUE.get(m.source_id, rows[m.source_id].label)
        out.append(_row("venue-bars", venue, m.market, rows[m.source_id].label, m.source_id, m.quote,
                        **_same_state("identity-unverified", "market not verified in the identity registry; no "
                                                             "figure")))
    others = [_ticker_row(t, tick, str((t.get("market") or {}).get("name") or (t.get("market") or {}).get(
        "identifier") or "unknown venue"), now) for i, t in enumerate(tickers) if i not in used]
    if derivs.state != "not-approved" and derivs.doc is not None:
        perps = {(m.source_id, m.market) for m in coin.markets
                 if m.kind == "perp" and m.status == "verified" and m.valid_to is None}
        matched, unmatched = [], []
        for t in (x for x in derivs.doc.get("tickers", []) if isinstance(x, dict)):
            sid = DERIVATIVE_SOURCE.get(t.get("exchange_id"))
            if sid is not None and (sid, activity_coingecko_derivatives.identity_symbol(
                    t.get("exchange_id"), t.get("symbol"))) in perps:
                matched.append(_derivative_row(t, derivs, sid, True, now))
            elif t.get("index_id") == row.symbol:
                unmatched.append(_derivative_row(t, derivs, sid, False, now))
        found = {(sid, activity_coingecko_derivatives.identity_symbol(t.get("exchange_id"), t.get("symbol")))
                 for t in derivs.doc.get("tickers", []) if isinstance(t, dict)
                 for sid in [DERIVATIVE_SOURCE.get(t.get("exchange_id"))] if sid is not None}
        why = (f"not fetched: CoinGecko derivatives page cap ({derivs.doc.get('pages')} pages) reached"
               if derivs.doc.get("capped") else "not listed by CoinGecko")
        absent = [_absent_derivative(m, derivs, why) for m in coin.markets
                  if m.kind == "perp" and m.status == "verified" and m.valid_to is None
                  and m.source_id in DERIVATIVE_VENUE and (m.source_id, m.market) not in found]
        out += matched + absent + unmatched
    state, reason = ("ok", "") if ok else ("no-market-data-source", "no verified spot market on an approved source")
    return ActivityLeg(symbol=row.symbol, coin_id=row.coin_id, state=state, reason=reason, rows=out,
                       other_coingecko_tickers=others)


def _compute(lrow, srow, now: datetime) -> PairActivityResponse:
    rows = sources.load()
    reg = identity.load_registry(rows)
    coins = [identity.entry(r.coin_id, reg) if r.coin_id else None for r in (lrow, srow)]
    keys = [(r.coin_id, m.source_id, m.market) for r, c in zip((lrow, srow), coins) if c is not None
            for m in _markets(c, rows)[0]]
    end = anchors.newest_close("1h", now)
    read = bar_store.read_usd_markets_many(keys, "1h", end - timedelta(hours=READ_BARS), end, now=now) if keys else {}
    derivs = _cg(DERIVATIVES, None, rows, now)
    legs = [_leg(r, c, read, rows, derivs, now) for r, c in zip((lrow, srow), coins)]
    covered: dict[str, int] = {}
    for k in keys:
        if read[k].state in CARRIES_VALUE:
            covered[k[1]] = covered.get(k[1], 0) + 1
    return PairActivityResponse(generated_at=_iso(now), sources=sources.status_rows(total=2, covered=covered,
                                                                                    now=now, rows=rows),
                                legs=PairActivityLegs(long=legs[0], short=legs[1]))
