"""`/collection` (Phase 02 Step G1): coverage, gaps, conversion coverage, budget use and collector state.

Read from the bar store's per-series summaries (never the bar files themselves), the ledger snapshot and the collector
heartbeat only; no provider call inside the request. `sources[]` counts, per source, the coins (bar sources) or
reference ids (conversion sources) with at least one stored bar.
A source with no stored bar reads `not-collected-yet`, never zero; a failed source keeps its last good bar time with
`unavailable_since`; a halted host shows its halt end.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from api.data.pair_trading import bar_store, budget, collector_heartbeat, identity, sources, usd_conversion
from api.models.pair_trading.collection import (CollectionResponse, CollectorStatus, ConversionCoverage, HostUse,
                                                IntervalCoverage, SourceCollection)
from api.models.pair_trading.common import Provenance, SourceStatus, Sourced

INTERVALS = bar_store.FETCHED


def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _status(row: sources.SourceRow, now: datetime) -> SourceStatus:
    return sources.status_rows(total=0, covered={}, now=now, rows={row.id: row})[0]


def _value_state(st: SourceStatus) -> tuple[str, str | None]:
    """The value state carried by a stored figure of this source: dated last good data when it failed."""
    if st.state == "unavailable":
        return "source-unavailable", st.unavailable_since
    if st.state == "stale":
        return "stale", None
    return "ok", None


def _interval(row: sources.SourceRow, st: SourceStatus, interval: str, series: list[tuple[str, str]],
              total: int, stored: set[str]) -> IntervalCoverage:
    """Coverage of one interval; adds the ids with stored bars to `stored`."""
    stats = {}
    for cid, market in series:
        s = bar_store.series_stats(cid, row.id, market, interval)
        if s is not None:
            stats[(cid, market)] = s
    stored.update(cid for cid, _ in stats)
    covered = len({cid for cid, _ in stats})
    if not stats:
        missing = Sourced(value=None, state="not-collected-yet", reason="no bars stored yet")
        return IntervalCoverage(interval=interval, covered=0, total=total, first_bar=missing, last_bar=missing,
                                gap_count=Sourced(value=None, state="not-collected-yet", reason="no bars stored yet"))
    first = min(s[0] for s in stats.values())
    last = max(s[1] for s in stats.values())
    state, since = _value_state(st)
    prov = Provenance(source_id=row.id, source_label=row.label, venue=row.label, observed_at=_iso(last),
                      fetched_at=st.last_success_at)
    kw = {"state": state, "prov": prov, "unavailable_since": since}
    return IntervalCoverage(interval=interval, covered=covered, total=total,
                            first_bar=Sourced(value=_iso(first), **kw), last_bar=Sourced(value=_iso(last), **kw),
                            gap_count=Sourced(value=sum(s[2] for s in stats.values()), **kw))


def _bar_sources(reg, rows, now, stored: dict[str, set[str]]) -> list[SourceCollection]:
    out = []
    for sid, row in rows.items():
        if row.family != "bars":
            continue
        st = _status(row, now)
        series = [(cid, m.market) for cid, c in reg.coins.items() for m in c.markets
                  if m.source_id == sid and m.status == "verified" and m.valid_to is None]
        total = len({cid for cid, _ in series})
        approved = sources.permits(sid, "display", rows)
        got = stored.setdefault(sid, set())
        out.append(SourceCollection(
            source_id=sid, label=row.label, state=st.state, last_success_at=st.last_success_at,
            unavailable_since=st.unavailable_since,
            intervals=[_interval(row, st, iv, series if approved else [], total, got) for iv in INTERVALS]))
    return out


def _conversion(reg, rows, now, stored: dict[str, set[str]], served: dict[str, set[str]]
                ) -> list[ConversionCoverage]:
    out = []
    for quote, ref in usd_conversion.REFERENCE_FOR_QUOTE.items():
        entry = reg.references.get(ref)
        m = next((x for x in (entry.markets if entry else []) if x.status == "verified" and x.valid_to is None
                  and sources.permits(x.source_id, "display", rows)), None)
        if m is None:
            missing = Sourced(value=None, state="identity-unverified", reason=f"no verified conversion for {quote}")
            out.append(ConversionCoverage(quote=quote, reference_id=ref, source_id=None, market=None, intervals=[
                IntervalCoverage(interval=iv, covered=0, total=1, first_bar=missing, last_bar=missing,
                                 gap_count=missing) for iv in INTERVALS]))
            continue
        row = rows[m.source_id]
        st = _status(row, now)
        served.setdefault(m.source_id, set()).add(ref)
        got = stored.setdefault(m.source_id, set())
        folder = bar_store.series_owner(ref, m.source_id, m.market, reg)       # a coin's series when it is one
        out.append(ConversionCoverage(quote=quote, reference_id=ref, source_id=m.source_id, market=m.market,
                                      intervals=[_interval(row, st, iv, [(folder, m.market)], 1, got)
                                                 for iv in INTERVALS]))
    return out


def _budget(now: datetime) -> list[HostUse]:
    out = []
    for host, b in budget.snapshot(clock=lambda: now.timestamp()).items():
        out.append(HostUse(host=host, unit=b.unit, share=b.share, window_seconds=b.window_seconds, used=b.used,
                           halted_until=_iso(pd.Timestamp(b.halted_until, unit="s", tz="UTC")) if b.halted_until
                           else None, last_status=b.last_status, month_share=b.month_share,
                           month_used=b.month_used))
    return out


def _collector(now: datetime) -> CollectorStatus:
    s = collector_heartbeat.state(now)
    def line(x) -> str | None:
        return f"{x['at']}: {x['message']}" if isinstance(x, dict) else None
    return CollectorStatus(state=s["state"], placement=s.get("placement"), last_tick=s.get("last_tick"),
                           last_sweep=s.get("last_sweep") or {}, last_error=line(s.get("last_error")),
                           last_notice=line(s.get("last_notice")))


def build_collection(now: datetime | None = None) -> CollectionResponse:
    now = now or datetime.now(timezone.utc)
    rows = sources.load()
    reg = identity.load_registry(rows)
    stored: dict[str, set[str]] = {}
    served: dict[str, set[str]] = {}
    bar_sources = _bar_sources(reg, rows, now, stored)
    conversion = _conversion(reg, rows, now, stored, served)
    statuses = []
    for s in sources.status_rows(total=len(reg.coins), covered={k: len(v) for k, v in stored.items()}, now=now,
                                 rows=rows):
        if s.family == "conversion":                # counted against the reference ids it serves, not the coins
            s = s.model_copy(update={"total": len(served.get(s.source_id, ()))})
        if s.family in ("bars", "conversion"):
            statuses.append(s)
    return CollectionResponse(generated_at=_iso(now), sources=statuses, bar_sources=bar_sources,
                              conversion=conversion, budget=_budget(now), collector=_collector(now))
