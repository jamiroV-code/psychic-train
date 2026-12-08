"""Four unlock size measures (Phase 06 Stage 2a, S2-B; design decision 9; contracts REF 12.1, 12.3, 8.6).

`pct_circulating`, `pct_max_supply`, `usd_value` and `usd_vs_average_daily_volume` are pure functions of their
inputs; each missing input gives that measure its named state and leaves the others alone. Two loaders read the
inputs once per coin: `load_supply` (the newest archived `coingecko-supply` snapshot dated on or before the
computation date, decrypted through `coingecko_store`) and `load_price` (the coin's daily US-dollar bars from
`bar_store.read_usd_bars`). Nothing here writes; `total_supply` is never used.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

import pandas as pd

from api.data.pair_trading import bar_store, coingecko_store, identity, sources, supply_archive
from api.models.pair_trading.common import Provenance, Sourced
from api.models.pair_trading.supply import MeasureInputs

SUPPLY_SOURCE = "coingecko-supply"
SUPPLY_LABEL = "CoinGecko markets"
WINDOW_DAYS = 30
NO_MAX = "the source states no maximum supply"
NO_CIRC = "circulating supply missing"
NO_SNAPSHOT = "no archived supply snapshot"
NOT_RETURNED = "the source did not return this coin"
REDENOM = "redenomination without a ratio: supply and schedule units differ"
NO_PRICE = "US-dollar price unavailable"


@dataclass(frozen=True)
class SupplyInput:
    state: str                                  # ok | stale | missing | unavailable-input | source-unavailable
    reason: str = ""
    day: date | None = None                     # archive date of the snapshot
    circulating: str | None = None
    max_supply: str | None = None
    observed_at: str | None = None
    fetched_at: str | None = None


@dataclass(frozen=True)
class PriceInput:
    state: str                                  # ok | unavailable-input
    price_date: date
    reason: str = ""
    close_usd: float | None = None
    source_id: str | None = None
    source_label: str | None = None
    venue: str | None = None
    quote: str | None = None
    fx_source_id: str | None = None
    fx_observed_at: str | None = None
    fetched_at: str | None = None
    window_start: date | None = None
    window_end: date | None = None
    volumes_usd: tuple[float | None, ...] = ()  # one per window day; None = no volume or no conversion bar


def _missing(state: str, reason: str) -> Sourced[float]:
    return Sourced[float](value=None, state=state, reason=reason)


def _dec(v) -> Decimal | None:
    try:
        d = Decimal(str(v)) if v is not None else None
    except InvalidOperation:
        return None
    return d if d is not None and d.is_finite() and d > 0 else None


def _supply_prov(s: SupplyInput) -> Provenance:
    return Provenance(source_id=SUPPLY_SOURCE, source_label=SUPPLY_LABEL, observed_at=s.observed_at or
                      f"{s.day.isoformat()}T00:00:00Z", fetched_at=s.fetched_at, unit="percent")


def _share(tokens: str, field: str | None, s: SupplyInput, absent: tuple[str, str]) -> Sourced[float]:
    if s.state not in ("ok", "stale"):
        return _missing(s.state, s.reason)
    base, t = _dec(field), _dec(tokens)
    if base is None or t is None:
        return _missing(*absent)
    return Sourced[float](value=float(t / base * 100), state=s.state, reason=s.reason, prov=_supply_prov(s))


def pct_circulating(tokens: str, s: SupplyInput) -> Sourced[float]:
    return _share(tokens, s.circulating, s, ("unavailable-input", NO_CIRC))


def pct_max_supply(tokens: str, s: SupplyInput) -> Sourced[float]:
    return _share(tokens, s.max_supply, s, ("missing", NO_MAX))


def _price_prov(p: PriceInput, unit: str) -> Provenance:
    return Provenance(source_id=p.source_id or "", source_label=p.source_label or "", venue=p.venue,
                      observed_at=f"{(p.price_date + timedelta(days=1)).isoformat()}T00:00:00Z",
                      fetched_at=p.fetched_at, unit=unit, quote=p.quote, fx_source_id=p.fx_source_id,
                      fx_observed_at=p.fx_observed_at)


def usd_value(tokens: str, p: PriceInput) -> Sourced[float]:
    t = _dec(tokens)
    if p.state != "ok" or p.close_usd is None or t is None:
        return _missing("unavailable-input", p.reason or NO_PRICE)
    return Sourced[float](value=float(t) * p.close_usd, state="ok", prov=_price_prov(p, "USD"))


def usd_vs_average_daily_volume(usd: Sourced[float], p: PriceInput) -> Sourced[float]:
    if usd.state != "ok" or usd.value is None:
        return _missing("unavailable-input", usd.reason or NO_PRICE)
    gone = sum(1 for v in p.volumes_usd if v is None or v <= 0)
    if not p.volumes_usd or gone:
        n = gone or len(p.volumes_usd)
        return _missing("unavailable-input", f"{n} day{'s' if n != 1 else ''} missing" if n else "no volume window")
    mean = sum(p.volumes_usd) / len(p.volumes_usd)
    return Sourced[float](value=usd.value / mean, state="ok", prov=_price_prov(p, "ratio"))


def compute(tokens: str, s: SupplyInput, p: PriceInput) -> tuple[dict[str, Sourced[float]], MeasureInputs]:
    """The four measures of one amount and the input facts they used."""
    usd = usd_value(tokens, p)
    m = {"pct_circulating": pct_circulating(tokens, s), "pct_max_supply": pct_max_supply(tokens, s),
         "usd_value": usd, "usd_vs_average_daily_volume": usd_vs_average_daily_volume(usd, p)}
    supply_used = any(m[k].value is not None for k in ("pct_circulating", "pct_max_supply"))
    adv_ok = m["usd_vs_average_daily_volume"].state == "ok"
    inputs = MeasureInputs(
        supply_date=s.day.isoformat() if supply_used and s.day else None,
        price_usd=p.close_usd if usd.state == "ok" else None,
        price_date=p.price_date.isoformat() if usd.state == "ok" else None,
        venue=p.venue if usd.state == "ok" else None,
        window_start=p.window_start.isoformat() if adv_ok and p.window_start else None,
        window_end=p.window_end.isoformat() if adv_ok and p.window_end else None,
        days_used=len(p.volumes_usd) if adv_ok else None)
    return m, inputs


# --- loaders (read only) --------------------------------------------------------------------------------------------

def _redenominated_without_ratio(coin_id: str) -> bool:
    coin = identity.entry(coin_id)
    return coin is not None and any(r.change == "redenomination" and r.ratio is None for r in coin.lineage)


def load_supply(coin_id: str, now: datetime, *, codec=None, alt_ids: tuple[str, ...] = ()) -> SupplyInput:
    """Supply inputs of one coin from the newest archived snapshot dated on or before `now` (UTC date)."""
    if not sources.permits(SUPPLY_SOURCE, "display"):
        return SupplyInput("unavailable-input", f"supply input source {SUPPLY_SOURCE} not approved")
    if _redenominated_without_ratio(coin_id):
        return SupplyInput("unavailable-input", REDENOM)
    today = now.astimezone(timezone.utc).date()
    days = [d for d in supply_archive.dates(SUPPLY_SOURCE) if d <= today]
    for d in reversed(days):
        raw = supply_archive.read_day(SUPPLY_SOURCE, d).members.get("supply_inputs.json")
        if raw is not None:
            break
    else:
        return SupplyInput("unavailable-input", NO_SNAPSHOT)
    doc = coingecko_store.decode_doc(raw, codec, source_id=SUPPLY_SOURCE)
    if doc.state != "ok":
        return SupplyInput("source-unavailable", doc.reason, day=d)
    rec = next((r for r in doc.value.get("records") or [] if isinstance(r, dict)
                and r.get("coin_id") in (coin_id, *alt_ids)), None)
    if rec is None:
        return SupplyInput("missing", f"{NOT_RETURNED} on {d.isoformat()}", day=d)
    observed = rec.get("observed_at") or rec.get("fetched_at")
    state, reason = "ok", ""
    limit = sources.get(SUPPLY_SOURCE).stale_after_seconds
    basis = coingecko_store.parse_time(observed) if observed else datetime.combine(d, datetime.min.time(),
                                                                                    tzinfo=timezone.utc)
    if limit is not None and (now - basis).total_seconds() > limit:
        state, reason = "stale", f"supply snapshot of {d.isoformat()}"
    return SupplyInput(state, reason, day=d, circulating=rec.get("circulating_supply"),
                       max_supply=rec.get("max_supply"), observed_at=observed, fetched_at=rec.get("fetched_at"))


def load_price(coin_id: str, now: datetime, *, window_days: int = WINDOW_DAYS,
               price_date: date | None = None) -> PriceInput:
    """The close of the stated price date (default: the last completed UTC day) and `window_days` daily US-dollar
    volumes ending the day before it, on the coin's primary daily series."""
    price_date = price_date or (now.astimezone(timezone.utc).date() - timedelta(days=1))
    w0, w1 = price_date - timedelta(days=window_days), price_date - timedelta(days=1)
    s = bar_store.read_usd_bars(coin_id, "1d", pd.Timestamp(w0, tz="UTC"),
                                pd.Timestamp(price_date + timedelta(days=1), tz="UTC"), now=now)
    if s.market is None:
        why = {"no-market-data-source": "no verified market", "identity-unverified": "identity unverified",
               "source-not-approved": "price source not approved"}.get(s.state, s.state.replace("-", " "))
        return PriceInput("unavailable-input", price_date, reason=why)
    f = s.frame.set_index("ts_open") if not s.frame.empty else s.frame
    row = f.loc[pd.Timestamp(price_date, tz="UTC")] if pd.Timestamp(price_date, tz="UTC") in f.index else None
    label = s.prov.source_label if s.prov else s.source_id
    common = dict(source_id=s.source_id, source_label=label, venue=s.prov.venue if s.prov else label,
                  quote=s.market.quote, fx_source_id=s.prov.fx_source_id if s.prov else None,
                  fx_observed_at=s.prov.fx_observed_at if s.prov else None,
                  fetched_at=s.prov.fetched_at if s.prov else None, window_start=w0, window_end=w1)
    vols = []
    for i in range(window_days):
        t = pd.Timestamp(w0 + timedelta(days=i), tz="UTC")
        v = f.loc[t, "volume_usd"] if t in f.index else None
        vols.append(float(v) if v is not None and pd.notna(v) else None)
    if row is None:
        return PriceInput("unavailable-input", price_date, reason=f"no daily bar on {price_date.isoformat()}",
                          volumes_usd=tuple(vols), **common)
    if row["usd_state"] != "ok" or pd.isna(row["close_usd"]):
        return PriceInput("unavailable-input", price_date, reason=f"no conversion bar on {price_date.isoformat()}",
                          volumes_usd=tuple(vols), **common)
    return PriceInput("ok", price_date, close_usd=float(row["close_usd"]), volumes_usd=tuple(vols), **common)
