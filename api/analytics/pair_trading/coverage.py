"""`/coverage` (PT-UI-2c1, D-P2c-2 to D-P2c-4; UI spec 7.5): per universe coin, bar coverage per interval of its
primary series against `bar_store` retention, its supply curation and its governance space; per headline family, the
stored items over the headline retention window.

Bar figures come from the series summaries only (`_summary.json`, written with every partition): no bar file is
read. A missing figure is `null` with its state, never 0.
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from api.analytics.pair_trading import governance
from api.analytics.pair_trading import supply as supply_analytics
from api.data.pair_trading import bar_store, identity, sources
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.collection import CoinIntervalBars, CoinSupply, CoverageCoin
from api.models.pair_trading.common import SourceStatus

INTERVALS = bar_store.FETCHED


def _iso(t: pd.Timestamp) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def expected_bars(first: pd.Timestamp, last: pd.Timestamp, now: datetime, interval: str) -> int:
    """Bars on the interval's grid from `max(first, now - retention)` to `last`, both inclusive (1d: from `first`)."""
    step = bar_store.STEP_S[interval]
    keep = bar_store.RETENTION[interval]
    lo = int(first.timestamp()) if keep is None else max(int(first.timestamp()), int((now - keep).timestamp()))
    lo = -(-lo // step) * step                                       # the first grid bar at or after lo
    hi = int(last.timestamp())
    return (hi - lo) // step + 1 if hi >= lo else 0


def summary_stats(coin_id: str, source_id: str, market: str, interval: str
                  ) -> tuple[int, pd.Timestamp, pd.Timestamp, int] | None:
    """(stored bars, first bar, newest bar, gap count) from the series summary, partitions in key order, gaps by
    `bar_store.series_stats`' rule (inside each partition plus one per hole between partitions). None when the
    summary lists no bar."""
    parts = bar_store._load_summary(bar_store.series_dir(coin_id, source_id, market, interval))
    step = bar_store.STEP_S[interval]
    rows = gaps = 0
    lo = hi = None
    for key in sorted(parts):
        e = parts[key]
        if not isinstance(e, dict) or not e.get("rows") or e.get("first") is None or e.get("last") is None:
            continue
        if hi is not None and e["first"] - hi > step:
            gaps += 1
        lo = e["first"] if lo is None else lo
        hi = e["last"]
        rows += int(e["rows"])
        gaps += int(e.get("gaps") or 0)
    if lo is None:
        return None
    return rows, pd.Timestamp(lo, unit="s", tz="UTC"), pd.Timestamp(hi, unit="s", tz="UTC"), gaps


def _interval(cid: str, sid: str, market: str, interval: str, now: datetime) -> CoinIntervalBars:
    keep = bar_store.RETENTION[interval]
    days = keep.days if keep is not None else None
    st = summary_stats(cid, sid, market, interval)
    if st is None:
        return CoinIntervalBars(interval=interval, source_id=sid, state="not-collected-yet", first_bar=None,
                                last_bar=None, stored=None, expected=None, retention_days=days, gap_count=None)
    n, first, last, gaps = st
    return CoinIntervalBars(interval=interval, source_id=sid, state="ok", first_bar=_iso(first), last_bar=_iso(last),
                            stored=n, expected=expected_bars(first, last, now, interval), retention_days=days,
                            gap_count=gaps)


def _no_series_state(coin_id: str | None, reg: identity.Registry, rows: dict) -> str:
    """Why a coin has no primary series, by the bar store's own rule (`bar_store._plan`)."""
    coin = identity.entry(coin_id, reg) if coin_id else None
    if coin is None:
        return "no-market-data-source"
    approved = {s for s in rows if sources.permits(s, "display", rows)}
    unverified = any(m.source_id in approved and m.status in ("unverified", "legacy") for m in coin.markets)
    return "identity-unverified" if unverified else "no-market-data-source"


def coin_bars(coin_id: str | None, symbol: str, now: datetime, reg: identity.Registry, rows: dict
              ) -> tuple[str, str | None, str | None, list[CoinIntervalBars]]:
    """(state, source_id, market, intervals) of one coin's primary series."""
    ps = bar_store.primary_series(coin_id, INTERVALS[0]) if coin_id else None
    if ps is None:
        return _no_series_state(coin_id, reg, rows), None, None, []
    sid, market = ps
    owner = bar_store.series_owner(coin_id, sid, market, reg)
    ivs = [_interval(owner, sid, market, iv, now) for iv in INTERVALS]
    state = "ok" if any(iv.state == "ok" for iv in ivs) else "not-collected-yet"
    return state, sid, market, ivs


def bar_coverage(now: datetime) -> list[CoverageCoin]:
    """Every universe coin in universe order with its primary series' coverage (supply and governance filled by
    the caller)."""
    rows = sources.load()
    reg = identity.load_registry(rows)
    out = []
    for c in universe_data.load(now.date()).coins:
        state, sid, market, ivs = coin_bars(c.coin_id, c.symbol, now, reg, rows)
        out.append(CoverageCoin(coin_id=c.coin_id, symbol=c.symbol, state=state, source_id=sid, market=market,
                                intervals=ivs, supply=None, governance="not-mapped"))
    return out


def supply_by_coin(now: datetime, coins: list[CoverageCoin]) -> tuple[dict[str, CoinSupply], list[SourceStatus]]:
    """Each coin's schedule coverage and curation from `/supply/coverage`'s own function (one rule), and its source
    status rows."""
    resp = supply_analytics.coverage(now, {c.coin_id: c.symbol for c in coins if c.coin_id})
    return ({r.coin_id: CoinSupply(source_id=supply_analytics.CURATED, coverage=r.coverage, curation=r.curation)
             for r in resp.coins}, resp.sources)


def governance_by_coin(coins: list[CoverageCoin]) -> dict[str | None, str]:
    """`mapped` with a verified space in the governance space map, `not-mapped` otherwise; `map-unreadable` for
    every coin when the map cannot be read or parsed (`SpaceMapError` is a `ValueError`)."""
    try:
        m = governance.load_spaces()
    except (OSError, ValueError):
        return {c.coin_id: "map-unreadable" for c in coins}
    return {c.coin_id: "mapped" if c.coin_id and governance.space_for(c.coin_id, m) else "not-mapped" for c in coins}


def coin_rows(now: datetime, coins: list[CoverageCoin]) -> tuple[list[CoverageCoin], list[SourceStatus]]:
    """The bar rows with each coin's supply and governance facts; the supply source status rows."""
    supply, supply_sources = supply_by_coin(now, coins)
    gov = governance_by_coin(coins)
    return ([c.model_copy(update={"supply": supply.get(c.coin_id) if c.coin_id else None,
                                  "governance": gov[c.coin_id]}) for c in coins], supply_sources)
