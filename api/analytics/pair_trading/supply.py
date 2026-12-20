"""Unlocks, coverage and Timeline events from the curated schedule archive (Phase 06 Stage 2a, S2-C; decisions 6-8,
11, 12, 17; contracts REF 11.4, 12.3, 12.5).

Everything is read from `supply/archive/curated-unlock-schedules/<date>/` (the daily one-shot's members), never
from the repo's curated folder: what the drawer shows is what the archive holds for that date. Events come from the
newest archived snapshot in which the coin's entry was effective; the curation reason comes from the newest archived
manifest. Nothing here writes.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timezone

from api.analytics.pair_trading import coin_list, timeline_footprint, unlock_measures, unlock_revisions
from api.analytics.pair_trading.unlock_revisions import CURATED, RATE_KIND, Snapshot
from api.data.pair_trading import coingecko_store, sources, supply_archive, unlock_schedules
from api.data.pair_trading import supply_borrow_bybit, supply_store, supply_treasury_coingecko   # Phase 06 S2b
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import Provenance, SourceStatus, Sourced
from api.models.pair_trading.events import EventRecord
from api.models.pair_trading.supply import (BorrowSample, CoinCoverage, CurationState, EmissionRate,
                                            NotBuiltFamily, RateIssuance, ScheduleCoverage, SupplyCoverageResponse,
                                            SupplyEvidenceResponse, SupplyRevisionsResponse, SupplyUnlocksResponse,
                                            TreasuryEntry, TreasuryHolding, UnlockEvent)

SUPPLY = unlock_measures.SUPPLY_SOURCE
SUPPLY_SOURCES = (CURATED, SUPPLY, "unlock-page-watch", "xrpl-escrow")
_CURATED_LABEL = unlock_schedules.CURATED_SOURCE[1]


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today(now: datetime) -> date:
    return now.astimezone(timezone.utc).date()


def _start(ev: dict) -> date | None:
    return unlock_schedules._period_start(ev.get("date") or "", ev.get("date_precision") or "")


def _newest_checked(entry: dict | None) -> str | None:
    if not entry:
        return None
    days = [x.get("checked_at") for x in (entry.get("events") or []) + (entry.get("checked_sources") or [])
            if isinstance(x, dict) and isinstance(x.get("checked_at"), str)]
    return max(days) if days else None


def _curation(latest: Snapshot | None, used: Snapshot | None) -> CurationState:
    if not sources.permits(CURATED, "display"):
        return CurationState(reason="source-not-approved", status=None, review_status=None, approved_on=None,
                             batch=None, checked_at=None)
    snap = latest
    row = snap.row if snap else {}
    if not row.get("has_file"):
        reason = "no-file"
    elif not unlock_revisions.effective(snap):
        reason = "awaiting-review"
    else:
        reason = row.get("status") if row.get("status") in (
            "has-schedule", "continuous-emission", "no-schedule-published", "not-yet-researched") else "awaiting-review"
    rv = row.get("review_status")
    return CurationState(reason=reason, status=row.get("status") if row.get("has_file") else None,
                         review_status=rv if rv in ("proposed", "approved") else None,
                         approved_on=row.get("approved_on"), batch=row.get("batch"),
                         checked_at=_newest_checked(snap.entry if snap else None) or (
                             _newest_checked(used.entry) if used else None))


def _coverage(used: Snapshot | None) -> ScheduleCoverage:
    return coverage_of(used, used is not None and sources.permits(CURATED, "display"))


def coverage_of(used: Snapshot | None, permitted: bool) -> ScheduleCoverage:
    """Pure mapper (PVL PV-1): the coverage of the newest effective snapshot, given whether the curated source may
    be displayed."""
    prov = Provenance(source_id=CURATED, source_label=_CURATED_LABEL,
                      observed_at=f"{used.day.isoformat()}T00:00:00Z" if used else None, fetched_at=None)
    if used is None or not permitted:
        return ScheduleCoverage(state="no-schedule-in-source", covered_from=None, covered_to=None, prov=prov)
    status = used.entry.get("status")
    state = {"has-schedule": "has-schedule", "continuous-emission": "zero-events"}.get(status, "no-schedule-in-source")
    spans = [(s, e.get("end") or s.isoformat()) for e in used.entry.get("events") or []
             if e.get("kind") != RATE_KIND and (s := _start(e)) is not None]
    if state == "no-schedule-in-source" or not spans:
        return ScheduleCoverage(state=state, covered_from=None, covered_to=None, prov=prov)
    return ScheduleCoverage(state=state, covered_from=min(s for s, _ in spans).isoformat(),
                            covered_to=max(e for _, e in spans), prov=prov)


def _snaps(coin_id: str, now: datetime) -> tuple[Snapshot | None, Snapshot | None, Snapshot | None]:
    """(latest archived snapshot, newest effective one, first effective one)."""
    snaps = unlock_revisions.snapshots(coin_id, _today(now))
    eff = [s for s in snaps if unlock_revisions.effective(s)]
    return (snaps[-1] if snaps else None, eff[-1] if eff else None, eff[0] if eff else None)


def _supply_record(coin_id: str, now: datetime) -> tuple[dict | None, str]:
    """The coin's record in the newest archived supply snapshot on or before `now` (for rate rows), or a reason."""
    days = [d for d in supply_archive.dates(SUPPLY) if d <= _today(now)]
    if not days:
        return None, ""
    raw = supply_archive.read_day(SUPPLY, days[-1]).members.get("supply_inputs.json")
    if raw is None:
        return None, ""
    doc = coingecko_store.decode_doc(raw, source_id=SUPPLY)
    if doc.state != "ok":
        return None, doc.reason
    rec = next((r for r in doc.value.get("records") or [] if isinstance(r, dict) and r.get("coin_id") == coin_id),
               None)
    return rec, ""


def _pit_price(coin_id: str, ev: dict, start: date | None, now: datetime, window_days: int,
               cache: dict) -> unlock_measures.PriceInput | None:
    """PT-Supply-PIT (UI-41): a day-precision unlock whose day has begun is valued through the timetable's
    point-in-time path (frozen 5.3.1): `load_price(coin, now = t0, price_date = D)`, t0 the day's 00:00 UTC and D the
    last UTC day completed at or before t0, so no bar closing after t0 is read. Month and quarter dates (no t0) and
    future unlocks keep today's close, labelled with its date. Phase 06 `compute()` is unchanged."""
    if start is None or ev.get("date_precision") != "day":
        return None
    t0 = datetime(start.year, start.month, start.day, tzinfo=timezone.utc)
    if t0 > now:
        return None
    t0_ms = int(t0.timestamp() * 1000)
    now_ms = int(now.timestamp() * 1000)
    d = timeline_footprint.price_date(t0_ms, now_ms - now_ms % timeline_footprint.H_MS)
    if d not in cache:
        cache[d] = unlock_measures.load_price(coin_id, t0, window_days=window_days, price_date=d)
    return cache[d]


def unlocks(coin_id: str | None, symbol: str, now: datetime, *, window_days: int = unlock_measures.WINDOW_DAYS
            ) -> SupplyUnlocksResponse:
    """`coin_id` is None only while the coin list itself is missing: no archived schedule is read."""
    latest, used, first = _snaps(coin_id, now) if coin_id else (None, None, None)
    if not sources.permits(CURATED, "display"):
        used = None
    events: list[UnlockEvent] = []
    rates: list[EmissionRate] = []
    rate_rows: list[RateIssuance] = []
    if used is not None:
        rec_day = used.day.isoformat()
        first_day = first.day if first else None
        evs = used.entry.get("events") or []
        need_measures = any(e.get("kind") != RATE_KIND for e in evs)
        s_in = unlock_measures.load_supply(coin_id, now) if need_measures else None
        p_in = unlock_measures.load_price(coin_id, now, window_days=window_days) if need_measures else None
        pit: dict = {}
        for ev in evs:
            kind = ev.get("kind")
            if kind == RATE_KIND:
                rec, why = _supply_record(coin_id, now)
                fig = unlock_schedules.rate_tokens_per_year(coin_id, ev, rec, now=now, missing_reason=why)
                figure = Sourced[str](value=fig.value, state=fig.state, reason=fig.reason, prov=Provenance(
                    source_id=fig.source_id, source_label=fig.source_label, observed_at=fig.observed_at,
                    fetched_at=fig.fetched_at, unit="tokens per year") if fig.value is not None else None)
                rate_rows.append(RateIssuance(
                    id=f"{coin_id}:{ev['event_id']}", coin_id=coin_id, event_id=ev["event_id"],
                    valid_from=ev["valid_from"], rate_percent=ev.get("rate_percent"), rate_text=ev.get("rate_text"),
                    rate_base=ev["rate_base"], rate_base_text=ev["rate_base_text"],
                    recipient_label=ev.get("recipient_label"), source_url=ev["source_url"],
                    checked_at=ev["checked_at"], schedule_recorded_on=rec_day,
                    issuance_per_year_calculated=figure, label=fig.label))
                continue
            amount = unlock_amount(ev)
            m, inputs = unlock_measures.compute(amount, s_in, p_in)
            if kind == "continuous-emission":
                rates.append(EmissionRate(
                    id=f"{coin_id}:{ev['event_id']}", coin_id=coin_id, event_id=ev["event_id"],
                    tokens_per_year=ev["tokens_per_year"], start=ev.get("date"), end=ev.get("end"),
                    rate_basis=ev.get("rate_basis"), recipient_label=ev.get("recipient_label"),
                    source_url=ev["source_url"], checked_at=ev["checked_at"], schedule_recorded_on=rec_day,
                    inputs=inputs, **m))
                continue
            start = _start(ev)
            at_event = _pit_price(coin_id, ev, start, now, window_days, pit)
            if at_event is not None:                  # PT-Supply-PIT: a past unlock valued as of the event (5.3.1)
                m, inputs = unlock_measures.compute(amount, s_in, at_event)
            events.append(UnlockEvent(
                valued_at_event=at_event is not None,
                id=f"{coin_id}:{ev['event_id']}", coin_id=coin_id, event_id=ev["event_id"], kind=kind,
                kind_text=kind if kind is not None else "as-published", date=ev["date"],
                date_precision=ev["date_precision"], end=ev.get("end"), tokens=ev.get("tokens"),
                tokens_per_year=ev.get("tokens_per_year"), tokens_derivation=ev.get("tokens_derivation"),
                recipient_label=ev.get("recipient_label"), source_url=ev["source_url"],
                source_published_on=ev.get("source_published_on"), checked_at=ev["checked_at"],
                schedule_recorded_on=rec_day,
                reconstructed_from=first_day.isoformat() if first_day and start and start < first_day else None,
                treasury_transfer=ev.get("treasury_transfer"), relocked=ev.get("relocked"),
                flag_basis=ev.get("flag_basis"), flag_source_url=ev.get("flag_source_url"), inputs=inputs, **m))
    events.sort(key=lambda e: (_start({"date": e.date, "date_precision": e.date_precision}) or date.max, e.id))
    return SupplyUnlocksResponse(
        coin_id=coin_id, symbol=symbol, curation=_curation(latest, used), coverage=_coverage(used),
        schedule_recorded_on=used.day.isoformat() if used else None,
        reconstructed_from=first.day.isoformat() if used and first else None, events=events, emission_rates=rates,
        rate_rows=rate_rows, unclassified=sum(1 for e in events if e.kind is None), generated_at=_iso(now),
        sources=status_rows(now, list_missing=coin_id is None))


def revisions(coin_id: str | None, symbol: str, now: datetime) -> SupplyRevisionsResponse:
    """Every revision over the coin's effective archived days and the days the comparison could not use (none while
    the coin list is missing: `coin_id` None)."""
    h = unlock_revisions.history(coin_id, now) if coin_id and sources.permits(CURATED, "display") else None
    return SupplyRevisionsResponse(
        coin_id=coin_id, symbol=symbol,
        first_effective_on=h.first_effective_on.isoformat() if h and h.first_effective_on else None,
        last_archive_on=h.last_archive_on.isoformat() if h and h.last_archive_on else None,
        revisions=h.revisions if h else [], gaps=h.gaps if h else [], generated_at=_iso(now),
        sources=status_rows(now, list_missing=coin_id is None))


def _coins(now: datetime) -> list[str]:
    days = unlock_revisions.archive_days(_today(now))
    return sorted(unlock_revisions.manifest(days[-1])) if days else []


def schedule_coverage(now: datetime | None = None) -> dict[str, ScheduleCoverage]:
    """REF 11.4: one `ScheduleCoverage` per coin listed in the newest archived manifest."""
    now = now or datetime.now(timezone.utc)
    return {cid: _coverage(_snaps(cid, now)[1]) for cid in _coins(now)}


def curation(coin_id: str, now: datetime) -> CurationState:
    latest, used, _ = _snaps(coin_id, now)
    return _curation(latest, used)


def coverage(now: datetime, symbols: dict[str, str]) -> SupplyCoverageResponse:
    """Every coin of the newest archived manifest with its coverage state and curation reason, groups by name."""
    rows = []
    for cid in _coins(now):
        latest, used, _ = _snaps(cid, now)
        rows.append(CoinCoverage(coin_id=cid, symbol=symbols.get(cid), coverage=_coverage(used),
                                 curation=_curation(latest, used)))
    days = unlock_revisions.archive_days(_today(now))
    group = lambda st: [r.coin_id for r in rows if r.coverage.state == st]   # noqa: E731
    return SupplyCoverageResponse(
        coins=rows, has_schedule=group("has-schedule"), zero_events=group("zero-events"),
        no_schedule_in_source=group("no-schedule-in-source"),
        archive_from=days[0].isoformat() if days else None, archive_to=days[-1].isoformat() if days else None,
        generated_at=_iso(now), sources=status_rows(now))


def dated_unlock(ev: Mapping) -> bool:
    """A curated row the Timeline draws as a dated unlock: not a rate row, not a continuous emission."""
    return ev.get("kind") not in (RATE_KIND, "continuous-emission")


def unlock_amount(ev: Mapping) -> str | None:
    """The amount the size measures use: the stated tokens, else the yearly amount."""
    return ev.get("tokens") or ev.get("tokens_per_year")


def unlock_record(coin_id: str, ev: Mapping, *, size: Sourced[float] | None, revision: str | None,
                  recorded_on: str) -> EventRecord | None:
    """Pure mapper (PVL PV-1): one curated event row to its Timeline `EventRecord`, None when its date does not parse.
    `ev` holds the curated fields `event_id`, `date`, `date_precision`, `end`, `source_published_on` and
    `checked_at`; `recorded_on` is the archive day of the snapshot used. `unlock_events` and the Timetable v2 read
    model (which reads each archive file once) both build their records here."""
    s = _start(ev)
    if s is None:
        return None
    return EventRecord(
        id=f"{coin_id}:{ev['event_id']}", kind="unlock", coin_id=coin_id,
        date_precision=ev["date_precision"], start=s.isoformat(), end=ev.get("end"),
        announced_at=ev.get("source_published_on"), scheduled_for=s.isoformat(), observed_at=ev["checked_at"],
        size=size, size_measure="pct_circulating", revision=revision,
        prov=Provenance(source_id=CURATED, source_label=_CURATED_LABEL, observed_at=f"{recorded_on}T00:00:00Z",
                        fetched_at=None))


def unlock_events(coin_ids, start: str, end: str, *, now: datetime | None = None) -> list[EventRecord]:
    """Dated unlock events overlapping `[start, end]` (REF 11.4): ids equal `/supply/unlocks` ids; size =
    `pct_circulating` with its named state; `revision` = the newest revision recorded for that id."""
    now = now or datetime.now(timezone.utc)
    lo, hi = date.fromisoformat(start), date.fromisoformat(end)
    out = []
    for cid in coin_ids:
        r = unlocks(cid, cid, now)
        latest_change = unlock_revisions.newest_changes(unlock_revisions.history(cid, now).revisions)
        for e in r.events:
            s = _start({"date": e.date, "date_precision": e.date_precision})
            last = date.fromisoformat(e.end) if e.end else s
            if s is None or last < lo or s > hi:
                continue
            out.append(unlock_record(cid, {"event_id": e.event_id, "date": e.date, "date_precision": e.date_precision,
                                           "end": e.end, "source_published_on": e.source_published_on,
                                           "checked_at": e.checked_at},
                                     size=e.pct_circulating, revision=latest_change.get(e.id),
                                     recorded_on=e.schedule_recorded_on))
    return out


def status_rows(now: datetime, *, list_missing: bool = False) -> list[SourceStatus]:
    """The four archive sources' status rows; `covered` = coins with an effective entry on the newest day. While the
    coin list itself is missing the universe source's row is listed too (the named state, `coin_list`)."""
    days = unlock_revisions.archive_days(_today(now))
    man = unlock_revisions.manifest(days[-1]) if days else {}
    wanted = (*SUPPLY_SOURCES, universe_data.UNIVERSE_SOURCE) if list_missing else SUPPLY_SOURCES
    rows = {sid: r for sid, r in sources.load().items() if sid in wanted}
    covered = {CURATED: sum(1 for r in man.values() if r.get("effective"))}
    return sources.status_rows(total=len(man), covered=covered, now=now, rows=rows)



# --- Phase 06 Stage 2b (S2-F1): supply evidence -------------------------------------------------------------------

BORROW_LABEL = "Bybit hourly borrow rate (No VIP)"
CAP_LABEL = "per-account borrow cap"
EVIDENCE_SOURCES = (supply_borrow_bybit.SOURCE_ID, supply_treasury_coingecko.SOURCE_ID)
NOT_BUILT = ("staking", "exchange-balances", "labelled-transfers", "buyback-burn")   # CR-P06-2B: no approved source


def _code(raw: str | None) -> str | None:
    if not raw:
        return None
    from api.data.supervisor_adapters import sanitize_pair_trading_reason
    return sanitize_pair_trading_reason(raw)


def _num(v) -> float | None:
    try:
        return float(v) if v is not None and not isinstance(v, bool) else None
    except (TypeError, ValueError):
        return None


def _list_state(now: datetime) -> tuple[str, str | None]:
    """A family's state while the coin list itself is missing (`coin_list`): the coin cannot be looked up."""
    state, _ = coin_list.state(now)
    return state, "source_unavailable" if state == "source-unavailable" else None


def _borrow(coin_id: str | None, now: datetime) -> BorrowSample:
    sid = supply_borrow_bybit.SOURCE_ID
    base = dict(venue_id=sid, label=BORROW_LABEL, cap_label=CAP_LABEL, sample_date=None, fetched_at=None,
                last_good_date=None, borrowable=None, hourly_borrow_rate=None, per_account_borrow_cap=None)
    if not sources.permits(sid, "display"):
        return BorrowSample(state="not-approved", reason="source_not_approved", **base)
    if coin_id is None:
        state, reason = _list_state(now)
        return BorrowSample(state=state, reason=reason, **base)
    got = supply_store.latest(sid)
    status = sources._read_status(sid) or {}
    if status.get("unavailable_since"):
        return BorrowSample(state="source-unavailable", reason=_code(status.get("reason")) or "source_unavailable",
                            **{**base, "last_good_date": got[0].isoformat() if got else None})
    if got is None:
        return BorrowSample(state="not-collected-yet", **base)
    day, doc = got
    dated = {**base, "sample_date": day.isoformat(), "fetched_at": doc.get("fetched_at")}
    row = next((r for r in doc.get("rows") or [] if isinstance(r, dict) and r.get("coin_id") == coin_id), None)
    if row is None:
        return BorrowSample(state="not-covered", **dated)
    limit = sources.get(sid).stale_after_seconds
    fetched = doc.get("fetched_at")
    stale = bool(limit and fetched and (now - coingecko_store.parse_time(fetched)).total_seconds() > limit)
    return BorrowSample(state="stale" if stale else "ok", reason="source_stale" if stale else None,
                        **{**dated, "borrowable": row.get("borrowable") if isinstance(row.get("borrowable"), bool)
                           else None, "hourly_borrow_rate": _num(row.get("hourlyBorrowRate")),
                           "per_account_borrow_cap": _num(row.get("maxBorrowingAmount"))})


def _treasury(coin_id: str | None, now: datetime) -> list[TreasuryHolding]:
    tr = supply_treasury_coingecko
    if not sources.permits(tr.SOURCE_ID, "display"):
        return [TreasuryHolding(entity=e, state="not-approved", reason="source_not_approved", fetched_at=None,
                                label=coingecko_store.LABEL, page_limit=tr.PARAMS["per_page"], total_holdings=None,
                                entries=[]) for e in tr.ENTITIES]
    if coin_id is None:
        state, reason = _list_state(now)
        return [TreasuryHolding(entity=e, state=state, reason=reason, fetched_at=None, label=coingecko_store.LABEL,
                                page_limit=tr.PARAMS["per_page"], total_holdings=None, entries=[])
                for e in tr.ENTITIES]
    out = []
    for h in tr.holdings(coin_id, now):
        entries = [TreasuryEntry(**{k: e.get(k) for k in tr.ENTRY_FIELDS}) for e in h["entries"]
                   if isinstance(e.get("name"), str)]
        out.append(TreasuryHolding(entity=h["entity"], state=h["state"], reason=_code(h["reason"]),
                                   fetched_at=h["fetched_at"], label=h["label"], page_limit=tr.PARAMS["per_page"],
                                   total_holdings=_num(h["total_holdings"]), entries=entries))
    return out


def evidence(coin_id: str | None, symbol: str, now: datetime) -> SupplyEvidenceResponse:
    """Borrow (Bybit), treasury (CoinGecko row 8) and the families not built, each dated or a named state. `coin_id`
    is None only while the coin list itself is missing."""
    wanted = (*EVIDENCE_SOURCES, universe_data.UNIVERSE_SOURCE) if coin_id is None else EVIDENCE_SOURCES
    rows = {sid: r for sid, r in sources.load().items() if sid in wanted}
    borrow = _borrow(coin_id, now)
    treasury = _treasury(coin_id, now)
    covered = {supply_borrow_bybit.SOURCE_ID: int(borrow.state in ("ok", "stale")),
               supply_treasury_coingecko.SOURCE_ID: int(any(t.state in ("ok", "stale") for t in treasury))}
    return SupplyEvidenceResponse(
        coin_id=coin_id, symbol=symbol, borrow=[borrow], treasury=treasury,
        not_built=[NotBuiltFamily(family=f, state="not-built", reason="no-approved-source") for f in NOT_BUILT],
        generated_at=_iso(now), sources=sources.status_rows(total=1, covered=covered, now=now, rows=rows))
