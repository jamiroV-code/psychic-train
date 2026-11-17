"""Per-coin market states, coverage counts and the parity check for `/section`, `/universe`, `/identity`.

Store reads only: the universe snapshot, the narratives file, the identity and source registries and the per-source
status files. No provider is called.
"""
from __future__ import annotations

from datetime import date, datetime

from api.analytics.attention.discovery import eligible_discovery_symbols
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


def _iso(now: datetime) -> str:
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def _prov(source_id: str, label: str, observed_at: str | None, **extra) -> Provenance:
    return Provenance(source_id=source_id, source_label=label, observed_at=observed_at, fetched_at=None, **extra)


def _as_of(pu: universe_data.PairUniverse, labels: dict[str, str]) -> Sourced[str]:
    if pu.as_of:
        return Sourced[str](value=pu.as_of, state="ok", prov=_prov(UNIVERSE_SOURCE, labels[UNIVERSE_SOURCE],
                                                                     pu.as_of))
    if pu.reason == "override":
        return Sourced[str](value=None, state="missing", reason="the list comes from a reference override "
                                                                "with no snapshot date")
    return Sourced[str](value=None, state="missing", reason=f"no universe rows ({pu.reason})")


def _narratives_as_of(pu: universe_data.PairUniverse, labels: dict[str, str]) -> Sourced[str]:
    if pu.memberships is not None:
        return Sourced[str](value=pu.memberships.as_of, state="ok",
                            prov=_prov(NARRATIVES_SOURCE, labels[NARRATIVES_SOURCE], pu.memberships.as_of))
    if pu.narratives_error:
        return Sourced[str](value=None, state="source-unavailable",
                            reason=f"narratives file could not be read ({pu.narratives_error})")
    return Sourced[str](value=None, state="missing", reason="no universe rows")


def _name(row: universe_data.UniverseRow, pu: universe_data.PairUniverse, labels: dict[str, str]) -> Sourced[str]:
    if row.name and pu.as_of:
        return Sourced[str](value=row.name, state="ok", prov=_prov(UNIVERSE_SOURCE, labels[UNIVERSE_SOURCE],
                                                                     pu.as_of))
    return Sourced[str](value=None, state="missing", reason="the snapshot row has no name")


def _rows_for(reg: Registry, coin_id: str | None, source_id: str) -> list[Market]:
    coin = identity.entry(coin_id, reg)
    rows = [m for m in (coin.markets if coin else []) if m.source_id == source_id]
    return sorted(rows, key=lambda m: (_ORDER[m.status], m.valid_to is not None))


def _cell(reg: Registry, coin_id: str | None, source_id: str, label: str) -> UniverseMarket:
    state = identity.state_for(coin_id, source_id, reg)
    rows = _rows_for(reg, coin_id, source_id)
    shown = identity.verified_market(coin_id, source_id, reg) if state == "ok" else None
    return UniverseMarket(source_id=source_id, label=label, kind=shown.kind if shown else None, state=state,
                          registry_status=rows[0].status if rows else None,
                          market=shown.market if shown else None, quote=shown.quote if shown else None,
                          multiplier=shown.multiplier if shown else None)


def _price_source(reg: Registry, coin_id: str | None, price_ids: list[str], labels: dict[str, str]) -> Sourced[str]:
    for sid in price_ids:
        if identity.state_for(coin_id, sid, reg) == "ok":
            m = identity.verified_market(coin_id, sid, reg)
            return Sourced[str](value=f"{labels[sid]} {m.market}", state="ok",
                                prov=_prov(sid, labels[sid], m.evidence.checked_at, venue=labels[sid],
                                           quote=m.quote))
    return Sourced[str](value=None, state="no-market-data-source",
                        reason="no verified market on an approved price source")


def _coverage(cells: list[list[UniverseMarket]], price_ids: list[str], labels: dict[str, str]) -> list[SourceCoverage]:
    out = []
    for i, sid in enumerate(price_ids):
        col = [c[i] for c in cells]
        verified = sum(c.registry_status == "verified" for c in col)
        unverified = sum(c.registry_status in ("unverified", "legacy") for c in col)
        out.append(SourceCoverage(source_id=sid, label=labels[sid], verified=verified, unverified=unverified,
                                  absent=len(col) - verified - unverified, total=len(col)))
    return out


def _statuses(pu: universe_data.PairUniverse, covered: dict[str, int], now: datetime) -> list[SourceStatus]:
    total = len(pu.coins)
    internal = {UNIVERSE_SOURCE: pu.as_of,
                NARRATIVES_SOURCE: pu.memberships.as_of if pu.memberships is not None else None}
    return sources.status_rows(total=total, covered={**covered, UNIVERSE_SOURCE: total if pu.as_of else 0,
                                                     NARRATIVES_SOURCE: total if pu.memberships else 0},
                               now=now, internal_success=internal)


def _context():
    rows = sources.load()
    labels = {sid: r.label for sid, r in rows.items()}
    price_ids = [sid for sid, r in rows.items() if r.family == PRICE_FAMILY]
    return identity.load_registry(), labels, price_ids


def build_universe(today: date, now: datetime) -> UniverseResponse:
    pu = universe_data.load(today)
    reg, labels, price_ids = _context()
    nm = pu.memberships
    coins, cells = [], []
    for row in pu.coins:
        coin_cells = [_cell(reg, row.coin_id, sid, labels[sid]) for sid in price_ids]
        cells.append(coin_cells)
        entry = identity.entry(row.coin_id, reg)
        coins.append(UniverseCoin(
            coin_id=row.coin_id, symbol=row.symbol, name=_name(row, pu, labels),
            market_cap_rank=row.market_cap_rank,
            narratives=[nid for nid, members in nm.visible.items() if row.symbol in members] if nm else [],
            primary_narrative=(nm.primary.get(row.symbol) if nm and nm.primary.get(row.symbol) in nm.visible
                               else None),
            unassigned=bool(nm) and row.symbol in nm.unassigned,
            price_source=_price_source(reg, row.coin_id, price_ids, labels),
            markets=coin_cells, lineage=entry.lineage if entry else []))
    narr = ([UniverseNarrative(id=nid, name=nm.names[nid], count=len(members)) for nid, members in nm.visible.items()]
            if nm else [])
    coverage = _coverage(cells, price_ids, labels)
    parity_ref = len(eligible_discovery_symbols())
    return UniverseResponse(
        generated_at=_iso(now), sources=_statuses(pu, {c.source_id: c.verified for c in coverage}, now),
        as_of=_as_of(pu, labels), narratives_as_of=_narratives_as_of(pu, labels), count=len(coins), coins=coins,
        narratives=narr, coverage_by_source=coverage,
        parity=Parity(narrative_eligible_count=parity_ref, count=len(coins), match=parity_ref == len(coins)))


def build_section(today: date, now: datetime) -> SectionResponse:
    pu = universe_data.load(today)
    reg, labels, price_ids = _context()
    covered = {sid: sum(identity.verified_market(r.coin_id, sid, reg) is not None for r in pu.coins)
               for sid in price_ids}
    return SectionResponse(generated_at=_iso(now), sources=_statuses(pu, covered, now),
                           universe_as_of=_as_of(pu, labels), eligible_count=len(pu.coins),
                           identity_status=reg.status)


def build_identity(symbol: str, today: date, now: datetime) -> IdentityResponse | None:
    """None when the symbol is not in the list (the router answers 404)."""
    pu = universe_data.load(today)
    row = next((r for r in pu.coins if r.symbol == symbol), None)
    if row is None:
        return None
    reg, labels, price_ids = _context()
    entry = identity.entry(row.coin_id, reg)
    covered = {sid: sum(identity.verified_market(r.coin_id, sid, reg) is not None for r in pu.coins)
               for sid in price_ids}
    markets = [IdentityMarket(source_id=m.source_id, label=labels[m.source_id],
                              state=(identity.state_for(row.coin_id, m.source_id, reg)
                                     if m.status == "verified" and m.valid_to is None else
                                     "identity-unverified" if m.status in ("unverified", "legacy") else
                                     "no-market-data-source"),
                              row=m)
               for m in (entry.markets if entry else [])]
    return IdentityResponse(generated_at=_iso(now), sources=_statuses(pu, covered, now), coin_id=row.coin_id,
                            symbol=row.symbol, name=_name(row, pu, labels), alt_ids=entry.alt_ids if entry else [],
                            identity_status=reg.status, markets=markets, lineage=entry.lineage if entry else [])
