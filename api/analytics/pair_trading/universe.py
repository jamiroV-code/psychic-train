"""Per-coin market states, coverage counts and the parity check for `/section`, `/universe`, `/identity`.

Store reads only: the universe snapshot, the narratives file, the identity and source registries and the per-source
status files. No provider is called. The source registry is loaded once per request and passed to every gate check,
so one response reads one file state.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from api.analytics.attention.discovery import eligible_discovery_symbols
from api.analytics.pair_trading import coin_list, headlines
from api.data.pair_trading import identity, sources
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import Provenance, SourceStatus, Sourced
from api.models.pair_trading.universe import (IdentityMarket, IdentityResponse, Market, Parity, Registry,
                                              SectionResponse, SourceCoverage, UniverseCoin, UniverseMarket,
                                              UniverseNarrative, UniverseResponse)

PRICE_FAMILY = "bars"
UNIVERSE_SOURCE = "attention-universe"
NARRATIVES_SOURCE = "attention-narratives"
_ORDER = {"verified": 0, "unverified": 1, "legacy": 2, "none": 3}


@dataclass
class _Ctx:
    """Everything one request reads once."""
    pu: universe_data.PairUniverse
    reg: Registry
    rows: dict[str, sources.SourceRow]
    labels: dict[str, str]
    price_ids: list[str]
    down: dict[str, SourceStatus] = field(default_factory=dict)   # status rows reading `unavailable`, by source

    def state(self, coin_id: str | None, source_id: str):
        return identity.state_for(coin_id, source_id, self.reg, rows=self.rows)


def _context(today: date) -> _Ctx:
    rows = sources.load()
    return _Ctx(pu=universe_data.load(today), reg=identity.load_registry(rows), rows=rows,
                labels={sid: r.label for sid, r in rows.items()},
                price_ids=[sid for sid, r in rows.items() if r.family == PRICE_FAMILY])


def _iso(now: datetime) -> str:
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def _prov(source_id: str, label: str, observed_at: str | None, **extra) -> Provenance:
    return Provenance(source_id=source_id, source_label=label, observed_at=observed_at, fetched_at=None, **extra)


def _fed(ctx: _Ctx, source_id: str, v: Sourced) -> Sourced:
    """A value fed by `source_id`, following its status row (REF 4): after a recorded failure a carried value reads
    `source-unavailable` with the row's `unavailable_since` and reason, keeping its last good value and date."""
    row = ctx.down.get(source_id)
    if row is None or v.state != "ok":
        return v
    return v.model_copy(update={"state": "source-unavailable", "unavailable_since": row.unavailable_since,
                                "reason": row.reason or "source failed"})


def _as_of(ctx: _Ctx) -> Sourced[str]:
    pu = ctx.pu
    if pu.as_of:
        return _fed(ctx, UNIVERSE_SOURCE, Sourced[str](value=pu.as_of, state="ok", prov=_prov(
            UNIVERSE_SOURCE, ctx.labels[UNIVERSE_SOURCE], pu.as_of)))
    if pu.reason == "override":
        return Sourced[str](value=None, state="missing", reason="the list comes from a reference override "
                                                                "with no snapshot date")
    return Sourced[str](value=None, state="missing", reason=f"no universe rows ({pu.reason})")


def _eligible_count(ctx: _Ctx) -> Sourced[int]:
    if ctx.pu.as_of and ctx.pu.coins:
        return _fed(ctx, UNIVERSE_SOURCE, Sourced[int](value=len(ctx.pu.coins), state="ok", prov=_prov(
            UNIVERSE_SOURCE, ctx.labels[UNIVERSE_SOURCE], ctx.pu.as_of)))
    return Sourced[int](value=None, state="missing", reason=_as_of(ctx).reason or "the snapshot list is empty")


def _narratives_as_of(ctx: _Ctx) -> Sourced[str]:
    pu = ctx.pu
    if pu.memberships is not None:
        return _fed(ctx, NARRATIVES_SOURCE, Sourced[str](value=pu.memberships.as_of, state="ok", prov=_prov(
            NARRATIVES_SOURCE, ctx.labels[NARRATIVES_SOURCE], pu.memberships.as_of)))
    if pu.narratives_error:
        return Sourced[str](value=None, state="source-unavailable",
                            reason=f"narratives file could not be read ({pu.narratives_error})")
    return Sourced[str](value=None, state="missing", reason="no universe rows")


def _name(row: universe_data.UniverseRow, ctx: _Ctx) -> Sourced[str]:
    if row.name and ctx.pu.as_of:
        return _fed(ctx, UNIVERSE_SOURCE, Sourced[str](value=row.name, state="ok", prov=_prov(
            UNIVERSE_SOURCE, ctx.labels[UNIVERSE_SOURCE], ctx.pu.as_of)))
    return Sourced[str](value=None, state="missing", reason="the snapshot row has no name")


def _rows_for(ctx: _Ctx, coin_id: str | None, source_id: str) -> list[Market]:
    coin = identity.entry(coin_id, ctx.reg)
    rows = [m for m in (coin.markets if coin else []) if m.source_id == source_id]
    return sorted(rows, key=lambda m: (m.valid_to is not None, _ORDER[m.status]))


def _cell(ctx: _Ctx, coin_id: str | None, source_id: str) -> UniverseMarket:
    state = ctx.state(coin_id, source_id)
    rows = _rows_for(ctx, coin_id, source_id)
    shown = identity.verified_market(coin_id, source_id, ctx.reg) if state == "ok" else None
    return UniverseMarket(source_id=source_id, label=ctx.labels[source_id], kind=shown.kind if shown else None,
                          state=state, registry_status=rows[0].status if rows else None,
                          market=shown.market if shown else None, quote=shown.quote if shown else None,
                          multiplier=shown.multiplier if shown else None)


def _price_source(ctx: _Ctx, coin_id: str | None) -> Sourced[str]:
    for sid in ctx.price_ids:
        if ctx.state(coin_id, sid) == "ok":
            m = identity.verified_market(coin_id, sid, ctx.reg)
            label = ctx.labels[sid]
            return Sourced[str](value=f"{label} {m.market}", state="ok",
                                prov=_prov(sid, label, m.evidence.checked_at, venue=label, quote=m.quote))
    return Sourced[str](value=None, state="no-market-data-source",
                        reason="no verified market on an approved price source")


def _registry_coverage(ctx: _Ctx) -> list[SourceCoverage]:
    out = []
    for sid in ctx.price_ids:
        verified = unverified = 0
        for row in ctx.pu.coins:
            if identity.verified_market(row.coin_id, sid, ctx.reg) is not None:
                verified += 1
            elif _rows_for(ctx, row.coin_id, sid):
                unverified += 1
        total = len(ctx.pu.coins)
        out.append(SourceCoverage(source_id=sid, label=ctx.labels[sid], verified=verified, unverified=unverified,
                                  absent=total - verified - unverified, total=total))
    return out


def _statuses(ctx: _Ctx, now: datetime) -> list[SourceStatus]:
    """`covered` for a price source is the number of coins whose cell is shown (state ok: approved for display and a
    current verified market), the same count in every response. Read once per request; the rows reading
    `unavailable` are kept on `ctx` for the values the two list sources feed (`_fed`), so build them first."""
    pu = ctx.pu
    total = len(pu.coins)
    covered = {sid: sum(ctx.state(r.coin_id, sid) == "ok" for r in pu.coins) for sid in ctx.price_ids}
    covered[UNIVERSE_SOURCE] = total if pu.as_of else 0
    covered[NARRATIVES_SOURCE] = total if pu.memberships else 0
    out = sources.status_rows(total=total, covered=covered, now=now,
                              internal_success=universe_data.internal_success(pu), rows=ctx.rows)
    ctx.down = {r.source_id: r for r in out if r.state == "unavailable" and r.unavailable_since}
    return out


def _parity(ctx: _Ctx) -> Parity:
    ref, count = len(eligible_discovery_symbols()), len(ctx.pu.coins)
    if ctx.pu.reason != "snapshot" or count == 0:
        return Parity(narrative_eligible_count=ref, count=count, match=False,
                      reason=f"no snapshot list to compare ({ctx.pu.reason})" if ctx.pu.reason != "snapshot"
                      else "the snapshot list is empty")
    return Parity(narrative_eligible_count=ref, count=count, match=ref == count)


def build_universe(today: date, now: datetime) -> UniverseResponse:
    ctx = _context(today)
    statuses = _statuses(ctx, now)
    nm = ctx.pu.memberships
    coins = []
    for row in ctx.pu.coins:
        entry = identity.entry(row.coin_id, ctx.reg)
        coins.append(UniverseCoin(
            coin_id=row.coin_id, symbol=row.symbol, name=_name(row, ctx), market_cap_rank=row.market_cap_rank,
            narratives=[nid for nid, members in nm.visible.items() if row.symbol in members] if nm else [],
            primary_narrative=(nm.primary.get(row.symbol) if nm and nm.primary.get(row.symbol) in nm.visible
                               else None),
            unassigned=bool(nm) and row.symbol in nm.unassigned,
            price_source=_price_source(ctx, row.coin_id),
            markets=[_cell(ctx, row.coin_id, sid) for sid in ctx.price_ids],
            lineage=entry.lineage if entry else []))
    narr = ([UniverseNarrative(id=nid, name=nm.names[nid], count=len(members)) for nid, members in nm.visible.items()]
            if nm else [])
    return UniverseResponse(
        generated_at=_iso(now), sources=statuses, as_of=_as_of(ctx),
        narratives_as_of=_narratives_as_of(ctx), count=len(coins), coins=coins, narratives=narr,
        coverage_by_source=_registry_coverage(ctx), parity=_parity(ctx))


def build_section(today: date, now: datetime) -> SectionResponse:
    ctx = _context(today)
    statuses = _statuses(ctx, now)
    return SectionResponse(generated_at=_iso(now), sources=statuses, universe_as_of=_as_of(ctx),
                           eligible_count=_eligible_count(ctx), identity_status=ctx.reg.status,
                           headlines_24h=headlines.stored_count(now))


def _identity_market(ctx: _Ctx, coin_id: str | None, m: Market) -> IdentityMarket:
    if m.status == "verified" and m.valid_to is None:
        state = ctx.state(coin_id, m.source_id)
    else:
        state = "no-market-data-source" if m.status == "none" else "identity-unverified"
    shown = m.status == "verified"
    return IdentityMarket(source_id=m.source_id, label=ctx.labels[m.source_id], state=state,
                          registry_status=m.status, kind=m.kind, quote=m.quote,
                          market=m.market if shown else None, multiplier=m.multiplier if shown else None,
                          evidence=m.evidence, listing_start=m.listing_start, valid_from=m.valid_from,
                          valid_to=m.valid_to, flags=m.flags)


def build_identity(symbol: str, today: date, now: datetime) -> IdentityResponse | None:
    """None when the symbol is not in an existing list (the router answers 404). Without a list the response names
    the missing list (`coin_list`): no CoinGecko id, the name in the named state, no market rows."""
    ctx = _context(today)
    if coin_list.missing(ctx.pu):
        return IdentityResponse(generated_at=_iso(now), sources=_statuses(ctx, now), coin_id=None, symbol=symbol,
                                name=coin_list.named(now, Sourced[str]), alt_ids=[],
                                identity_status=ctx.reg.status, markets=[], lineage=[])
    row = next((r for r in ctx.pu.coins if r.symbol == symbol), None)
    if row is None:
        return None
    entry = identity.entry(row.coin_id, ctx.reg)
    statuses = _statuses(ctx, now)
    return IdentityResponse(generated_at=_iso(now), sources=statuses, coin_id=row.coin_id,
                            symbol=row.symbol, name=_name(row, ctx), alt_ids=entry.alt_ids if entry else [],
                            identity_status=ctx.reg.status,
                            markets=[_identity_market(ctx, row.coin_id, m) for m in (entry.markets if entry else [])],
                            lineage=entry.lineage if entry else [])
