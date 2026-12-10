"""CoinGecko market figures for the Screen view (Phase 08 CG3; contracts REF 16.1, 16.3, 16.4).

Reads `coingecko_store` only (no provider call): row 6 global figures and row 7 category figures for
`/conditions/market`, row 5's aggregate daily price for `/conditions/aggregate-prices`. Every figure is dated and
labelled with its CoinGecko source. A current value older than 24 h reads `stale` (`CoinGecko value older than
24 h`; exactly 24 h is still `ok`); a stored file that fails to decrypt reads `source-unavailable` (`stored
CoinGecko file unreadable`) with value `None`, never 0. Row 5's dated history is counted as history and never aged.

The aggregate price is listed only for coins whose state is `no-market-data-source`; it is never read by
`read_bars` / `read_usd_bars` and never feeds a ratio, return or condition number.
"""
from __future__ import annotations

from datetime import datetime, timezone

from api.data.pair_trading import coingecko_categories, coingecko_global, coingecko_market_chart, coingecko_store
from api.data.pair_trading import sources
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import Provenance, Sourced
from api.models.pair_trading.conditions import (AggregatePrice, AggregatePricesResponse, CategoryFigures,
                                                ConditionsMarketResponse, GlobalFigures, MarketShare)

NOT_IN_RESPONSE = "not in the CoinGecko response"


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _time(v) -> str | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return coingecko_store.iso(datetime.fromtimestamp(v, tz=timezone.utc))
    if isinstance(v, str) and v:
        try:
            return coingecko_store.iso(coingecko_store.parse_time(v))
        except ValueError:
            return None
    return None


class _Doc:
    """The newest stored copy of one row: its value, or the missing state every figure of it reads. `since` is the
    source's recorded failure time: a stored figure then reads `source-unavailable`, keeping its dated value (REF 4)."""

    def __init__(self, source_id: str, got, rows, since: str | None = None):
        self.source_id, self.since = source_id, since
        self.label = rows[source_id].label if source_id in rows else source_id
        self.doc, self.state, self.reason = None, "not-collected-yet", "no CoinGecko copy stored yet"
        if got is not None:
            _, s = got
            if s.state == "ok":
                self.doc, self.state, self.reason = s.value, "ok", ""
            else:
                self.state, self.reason = s.state, s.reason

    def figure(self, value, observed_at: str | None, unit: str, now: datetime) -> Sourced[float]:
        if self.doc is None:
            return Sourced(value=None, state=self.state, reason=self.reason)
        v = _num(value)
        if v is None:
            return Sourced(value=None, state="missing", reason=NOT_IN_RESPONSE)
        fetched = self.doc.get("fetched_at")
        prov = {"observed_at": observed_at, "fetched_at": fetched}
        state, reason = coingecko_store.age_state(prov, now)
        if self.since:
            state, reason = "source-unavailable", "source failed"
        return Sourced(value=v, state=state, reason=reason, unavailable_since=self.since,
                       prov=Provenance(source_id=self.source_id, source_label=self.label,
                                       observed_at=observed_at or fetched, fetched_at=fetched, unit=unit))


def _status(now: datetime, rows) -> tuple[list, dict[str, str]]:
    """The status rows (read once per request) and each failed source's `unavailable_since`."""
    st = sources.status_rows(total=0, covered={}, now=now, rows=rows)
    return st, {x.source_id: x.unavailable_since for x in st if x.state == "unavailable" and x.unavailable_since}


def market(now: datetime) -> ConditionsMarketResponse:
    rows = sources.load()
    st, since = _status(now, rows)
    g = _Doc(coingecko_global.SOURCE_ID, coingecko_store.newest(coingecko_global.SOURCE_ID), rows,
             since.get(coingecko_global.SOURCE_ID))
    d = g.doc or {}
    at = _time(d.get("updated_at"))
    shares = d.get("market_cap_percentage") if isinstance(d.get("market_cap_percentage"), dict) else {}
    figures = GlobalFigures(
        total_market_cap_usd=g.figure((d.get("total_market_cap") or {}).get("usd"), at, "USD", now),
        total_volume_usd=g.figure((d.get("total_volume") or {}).get("usd"), at, "USD", now),
        market_cap_change_24h_pct=g.figure(d.get("market_cap_change_percentage_24h_usd"), at, "percent", now),
        active_cryptocurrencies=g.figure(d.get("active_cryptocurrencies"), at, "coins", now),
        markets=g.figure(d.get("markets"), at, "markets", now),
        market_cap_shares=[MarketShare(coin_id=k, share_pct=g.figure(v, at, "percent", now))
                           for k, v in shares.items() if isinstance(k, str)])
    c = _Doc(coingecko_categories.SOURCE_ID, coingecko_store.newest(coingecko_categories.SOURCE_ID), rows,
             since.get(coingecko_categories.SOURCE_ID))
    cats = []
    for r in (c.doc or {}).get("rows") or []:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str):
            continue
        rat = _time(r.get("updated_at"))
        cats.append(CategoryFigures(
            category_id=r["id"], name=r.get("name") if isinstance(r.get("name"), str) else None,
            market_cap_usd=c.figure(r.get("market_cap"), rat, "USD", now),
            market_cap_change_24h_pct=c.figure(r.get("market_cap_change_24h"), rat, "percent", now),
            volume_24h_usd=c.figure(r.get("volume_24h"), rat, "USD", now)))
    count = c.figure(len(cats), None, "categories", now) if c.doc is not None else c.figure(None, None, "", now)
    return ConditionsMarketResponse(global_figures=figures, categories=cats, categories_state=count,
                                    generated_at=coingecko_store.iso(now), sources=st)


def aggregate_prices(now: datetime, *, universe: universe_data.PairUniverse | None = None) -> AggregatePricesResponse:
    rows = sources.load()
    st, since = _status(now, rows)
    pu = universe if universe is not None else universe_data.load(now.date())
    sid = coingecko_market_chart.SOURCE_ID
    failed = since.get(sid)
    out = []
    for coin in pu.coins:
        if not coin.coin_id or not coingecko_market_chart.no_market(coin.coin_id):
            continue
        latest = _Doc(sid, coingecko_store.newest_key(sid, coingecko_market_chart.LATEST_KEY + coin.coin_id), rows,
                      failed)
        doc = latest.doc or {}
        price = latest.figure(doc.get("price_usd"), _time(doc.get("observed_at")), "USD", now)
        hist = _Doc(sid, coingecko_store.newest_key(sid, coingecko_market_chart.HISTORY_KEY + coin.coin_id), rows,
                    failed)
        recs = [r for r in (hist.doc or {}).get("records") or [] if isinstance(r, dict) and r.get("date")]
        out.append(AggregatePrice(coin_id=coin.coin_id, symbol=coin.symbol, price_usd=price,
                                  history_days=len(recs), history_first=recs[0]["date"] if recs else None,
                                  history_last=recs[-1]["date"] if recs else None))
    return AggregatePricesResponse(series_kind=coingecko_market_chart.SERIES_KIND, coins=out,
                                   generated_at=coingecko_store.iso(now), sources=st)
