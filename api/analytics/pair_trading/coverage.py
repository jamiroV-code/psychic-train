"""`/coverage` (PT-UI-2c1, D-P2c-2 to D-P2c-4; UI spec 7.5): per universe coin, bar coverage per interval of its
primary series against `bar_store` retention, its supply curation and its governance space; per headline family, the
stored items over the headline retention window.

Bar figures come from the series summaries only (`_summary.json`, written with every partition): no bar file is
read. A missing figure is `null` with its state, never 0.
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from api.analytics.pair_trading import governance, screen_events, timeline_select, timeline_wire
from api.analytics.pair_trading import screen as screen_analytics
from api.analytics.pair_trading import supply as supply_analytics
from api.analytics.pair_trading import timeline as v1
from api.analytics.pair_trading.timeline_index import KINDS, IndexSnapshot, StatusOverlay, iso_ms
from api.data.pair_trading import bar_store, headline_store, identity, sources
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.collection import (CoinIntervalBars, CoinSupply, CoverageCoin, CoverageFamily,
                                                CoverageResponse)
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


def summary_stats(coin_id: str, source_id: str, market: str, interval: str, cutoff: int | None = None
                  ) -> tuple[int, pd.Timestamp, pd.Timestamp, int] | None:
    """(stored bars, first bar, newest bar, gap count) from the series summary, partitions in key order, gaps by
    `bar_store.series_stats`' rule (inside each partition plus one per hole between partitions). None when the
    summary lists no bar. With `cutoff` (epoch s, the retention window's start) bars before it are left out, as
    `expected_bars` leaves them out: a partition wholly before it adds no bar, and one that straddles it at most the
    grid bars from the cutoff to its last bar; the first bar and the gaps stay those of everything stored (19-12-26: bars older than the window, stored until the next
    clean-up, printed 45,778 stored of 44,639 expected)."""
    parts = bar_store._load_summary(bar_store.series_dir(coin_id, source_id, market, interval))
    step = bar_store.STEP_S[interval]
    rows = gaps = 0
    lo = hi = None
    for key in sorted(parts):
        e = parts[key]
        if not isinstance(e, dict) or not e.get("rows") or e.get("first") is None or e.get("last") is None:
            continue
        n = int(e["rows"])
        if cutoff is not None and e["first"] < cutoff:
            start = -(-cutoff // step) * step
            n = 0 if e["last"] < start else min(n, (e["last"] - start) // step + 1)
        if hi is not None and e["first"] - hi > step:
            gaps += 1
        lo = e["first"] if lo is None else lo
        hi = e["last"]
        rows += n
        gaps += int(e.get("gaps") or 0)
    if lo is None:
        return None
    return rows, pd.Timestamp(lo, unit="s", tz="UTC"), pd.Timestamp(hi, unit="s", tz="UTC"), gaps


def _interval(cid: str, sid: str, market: str, interval: str, now: datetime) -> CoinIntervalBars:
    keep = bar_store.RETENTION[interval]
    days = keep.days if keep is not None else None
    st = summary_stats(cid, sid, market, interval,
                       cutoff=int((now - keep).timestamp()) if keep is not None else None)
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


_VOTE = KINDS.index("governance-vote")


def headline_families(snap: IndexSnapshot, status: StatusOverlay | None, now: datetime
                      ) -> tuple[list[CoverageFamily], list[dict], int, int]:
    """Stored headlines per family (the 2b1 family rule, `screen_events.FAMILY_SOURCES`) over the headline retention
    window `[now - KEEP_DAYS, now]` (the snapshot's `retention_cutoff_ms` rule, taken at the request's clock so the
    window does not move with a snapshot rebuild): the timetable's overlap rule, the newest version of each item,
    votes left out, each item once (the snapshot's `family` facet, not per tagged coin). A family with no `ok` or
    `stale` source is `null`, never 0. Returns (families, their source status rows, window start ms, end ms)."""
    hi = int(now.timestamp() * 1000)
    lo = hi - headline_store.KEEP_DAYS * 86_400_000
    pos = timeline_select.window(snap, lo, hi)
    pos = pos[timeline_select.known_mask(snap, pos, None) & (snap.kind[pos] != _VOTE)]
    counts = timeline_select.facet_counts(snap, pos)["family"]
    wanted = {s for ss in screen_events.FAMILY_SOURCES.values() for s in ss}
    rows = timeline_wire.status_rows(snap, status, now, total=len(snap.universe.coins), wanted=wanted)
    state = {r["source_id"]: v1.SOURCE_STATE[r["state"]] for r in rows}
    out = []
    for f, ss in screen_events.FAMILY_SOURCES.items():
        counted = any(state.get(s) in screen_events.COUNTED_STATES for s in ss)
        out.append(CoverageFamily(family=f, sources=[s for s in ss if s in state],
                                  states=[state[s] for s in ss if s in state], counted=counted,
                                  count=counts.get(f, 0) if counted else None))
    return out, rows, lo, hi


def build_coverage(snap: IndexSnapshot, status: StatusOverlay | None, now: datetime) -> CoverageResponse:
    """The `/coverage` body. The bar part is cached like `/screen` (store token; keyed to the minute, since
    `expected` moves with the retention window); supply, governance and the headline families are read per request."""
    minute = now.replace(second=0, microsecond=0)
    bars = screen_analytics.cached(("coverage", minute.isoformat()), INTERVALS, lambda: bar_coverage(now))
    coins, supply_sources = coin_rows(now, bars)
    families, family_rows, lo, hi = headline_families(snap, status, now)
    rows = sources.load()
    covered: dict[str, int] = {}
    for c in coins:
        if c.state == "ok" and c.source_id:
            covered[c.source_id] = covered.get(c.source_id, 0) + 1
    bar_rows = sources.status_rows(total=len(coins), covered=covered, now=now,
                                   rows={sid: r for sid, r in rows.items() if r.family == "bars"})
    seen: set[str] = set()
    statuses = []
    for s in [*bar_rows, *supply_sources, *(SourceStatus(**r) for r in family_rows)]:
        if s.source_id not in seen:
            seen.add(s.source_id)
            statuses.append(s)
    return CoverageResponse(generated_at=_iso(pd.Timestamp(now)), sources=statuses, coins=coins,
                            headline_families=families, window_from=iso_ms(lo), window_to=iso_ms(hi))
