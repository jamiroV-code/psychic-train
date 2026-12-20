"""Checked coin identity (contracts REF section 5, AC-3, C-16).

`identity.json` is keyed by the CoinGecko id the universe snapshot row carries, never by ticker. Data attaches to
a coin only through a `markets` row with `status == "verified"`; a ticker-only match is `unverified` and yields no
market and no figure. A renamed coin is one entry with the change in `lineage`; a redenomination without `ratio`
leaves history before the change `identity-unverified`. `multiplier` comes from a venue field, never the symbol
spelling, and `to_coin_units` divides by it so every price is per one coin.

A bad registry row fails loudly with the coin named. An unknown CoinGecko id is not an error: it has no market
(`no-market-data-source`).

The registry path is `PAIR_TRADING_IDENTITY_PATH` when set (read at call time), else the committed file. The
owner-PC probe writes proposals under the cache root and never edits this file.
"""
from __future__ import annotations

import copy
import json
import logging
import os
from datetime import date
from pathlib import Path

from pydantic import ValidationError

from api.data.attention import llm_onboarding_overlay as ov
from api.data.pair_trading import sources
from api.models.pair_trading.common import ValueState
from api.models.pair_trading.universe import CoinIdentity, Market, Registry

logger = logging.getLogger(__name__)

ENV = "PAIR_TRADING_IDENTITY_PATH"
DEFAULT_PATH = Path(__file__).resolve().parent / "identity.json"


class IdentityError(ValueError):
    """The identity registry is invalid; the message names the coin."""


def path() -> Path:
    raw = os.environ.get(ENV)
    return Path(raw) if raw else DEFAULT_PATH


def _validate(doc, known: dict[str, sources.SourceRow] | None = None) -> Registry:
    if not isinstance(doc, dict):
        raise IdentityError("identity: file must be a JSON object")
    known = sources.load() if known is None else known
    for block in ("coins", "references"):
        entries = doc.get(block, {} if block == "references" else None)
        if not isinstance(entries, dict):
            raise IdentityError(f"identity: {block} must be an object keyed by id")
        for cid, raw in entries.items():
            try:
                coin = CoinIdentity.model_validate(raw)
            except ValidationError as exc:
                raise IdentityError(f"identity: coin {cid!r}: {exc.errors()[0]['msg']} "
                                    f"at {'.'.join(map(str, exc.errors()[0]['loc']))}") from exc
            for m in coin.markets:
                if m.source_id not in known:
                    raise IdentityError(f"identity: coin {cid!r}: unknown source_id {m.source_id!r}")
            for r in coin.lineage:
                if r.change == "redenomination" and r.ratio is not None and r.ratio <= 0:
                    raise IdentityError(f"identity: coin {cid!r}: redenomination ratio must be positive")
    try:
        reg = Registry.model_validate(doc)
    except ValidationError as exc:
        raise IdentityError(f"identity: {exc.errors()[0]['msg']} at {'.'.join(map(str, exc.errors()[0]['loc']))}"
                            ) from exc
    seen: dict[str, str] = {}
    for cid, coin in reg.coins.items():
        for key in (cid, *coin.alt_ids):
            if key in seen and seen[key] != cid:
                raise IdentityError(f"identity: coin {cid!r}: id {key!r} already used by {seen[key]!r}")
            seen[key] = cid
    return reg


_LOADED: dict[tuple[Path, tuple[int, int] | None, tuple[int, int] | None], tuple[frozenset[str], Registry]] = {}


def _stat_pair(p: Path) -> tuple[int, int] | None:
    try:
        st = p.stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def registry_stamp() -> tuple:
    """Stat-only stamp covering the active identity file and, on the default path, the approved overlay."""
    p = path()
    ov_stat = None if os.environ.get(ENV) else _stat_pair(ov.approved_path(ov.PAIR_IDENTITY))
    return (str(p), _stat_pair(p), ov_stat)


def _merge_overlay(committed_doc: dict, overlay_doc: dict) -> dict:
    merged = copy.deepcopy(committed_doc)
    coins = merged.get("coins")
    if not isinstance(coins, dict):
        return merged
    alt_ids = {aid for c in coins.values() if isinstance(c, dict) for aid in (c.get("alt_ids") or [])}
    for cid, entry in (overlay_doc.get("entries") or {}).items():
        if cid in alt_ids:
            continue
        if cid in coins:
            existing = coins[cid]
            mkts = existing.setdefault("markets", [])
            have = {(m.get("source_id"), m.get("market")) for m in mkts if isinstance(m, dict)}
            for row in entry.get("markets") or []:
                rk = (row.get("source_id"), row.get("market"))
                if rk not in have:
                    mkts.append(copy.deepcopy(row))
                    have.add(rk)
        else:
            coins[cid] = {
                "symbol": entry["symbol"],
                "alt_ids": [],
                "markets": copy.deepcopy(entry.get("markets") or []),
                "lineage": [],
            }
    return merged


def _stat_key(p: Path) -> tuple[int, int] | None:
    try:
        st = os.stat(p)
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size


def load_registry(rows: dict[str, sources.SourceRow] | None = None, *, overlay: bool = True) -> Registry:
    """The validated registry, kept per path, the committed file's and the overlay file's (mtime_ns, size) and the
    known source ids: a request reads two stats, and a changed file is read and validated again."""
    p = path()
    use_overlay = overlay and not os.environ.get(ENV)
    ov_key = _stat_key(ov.approved_path(ov.PAIR_IDENTITY)) if use_overlay else None
    key = (p, _stat_key(p), ov_key)
    known = sources.load() if rows is None else rows
    hit = _LOADED.get(key) if key[1] is not None else None
    if hit is not None and hit[0] == frozenset(known):
        return hit[1]
    try:
        doc = json.loads(p.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise IdentityError(f"identity: cannot read {p}: {exc}") from exc
    if len(_LOADED) > 8:
        _LOADED.clear()
    reg: Registry | None = None
    if use_overlay and ov_key is not None:
        try:
            ov_doc = ov.read_approved(ov.PAIR_IDENTITY)
            if ov_doc and ov_doc.get("entries"):
                reg = _validate(_merge_overlay(doc, ov_doc), known)
        except Exception as exc:  # noqa: BLE001 - overlay failure never breaks the committed registry
            logger.warning("identity: overlay merge skipped (%s); using committed registry", type(exc).__name__)
    if reg is None:
        reg = _validate(doc, known)
    _LOADED[key] = (frozenset(known), reg)
    return reg


def _entry(reg: Registry, coin_id: str | None) -> CoinIdentity | None:
    if not coin_id:
        return None
    if coin_id in reg.coins:
        return reg.coins[coin_id]
    if coin_id in reg.references:
        return reg.references[coin_id]
    for coin in reg.coins.values():
        if coin_id in coin.alt_ids:
            return coin
    return None


def entry(coin_id: str | None, reg: Registry | None = None) -> CoinIdentity | None:
    """The registry entry for a CoinGecko id (or one of its `alt_ids`, or a reference id); None when unknown."""
    return _entry(reg or load_registry(), coin_id)


def _current(m: Market) -> bool:
    return m.valid_to is None


def markets_for(coin_id: str | None, family: str, reg: Registry | None = None,
                rows: dict[str, sources.SourceRow] | None = None) -> list[Market]:
    coin = entry(coin_id, reg)
    if coin is None:
        return []
    fam = {sid for sid, row in (sources.load() if rows is None else rows).items() if row.family == family}
    return [m for m in coin.markets if m.source_id in fam]


def verified_market(coin_id: str | None, source_id: str, reg: Registry | None = None) -> Market | None:
    coin = entry(coin_id, reg)
    if coin is None:
        return None
    return next((m for m in coin.markets if m.source_id == source_id and m.status == "verified" and _current(m)),
                None)


def state_for(coin_id: str | None, source_id: str, reg: Registry | None = None, *, action: str = "display",
              rows: dict[str, sources.SourceRow] | None = None) -> ValueState:
    """Current state of this coin on this source. Approval first: a source not approved for `action` (the page
    shows data, so `display` by default) gives no data at all."""
    if not sources.permits(source_id, action, rows):
        return "source-not-approved"
    coin = entry(coin_id, reg)
    if coin is None:
        return "no-market-data-source"
    if verified_market(coin_id, source_id, reg) is not None:
        return "ok"
    rows = [m for m in coin.markets if m.source_id == source_id]
    if any(m.status in ("unverified", "legacy") for m in rows):
        return "identity-unverified"
    return "no-market-data-source"


def history_state(coin_id: str | None, source_id: str, day: date, reg: Registry | None = None, *,
                  action: str = "display", rows: dict[str, sources.SourceRow] | None = None) -> ValueState:
    """State of a past day. A redenomination without `ratio` leaves every day before the change unverified; when the
    change date is not recorded, no past day can be placed after it, so all history reads unverified."""
    reg = reg or load_registry(rows)
    now = state_for(coin_id, source_id, reg, action=action, rows=rows)
    if now != "ok":
        return now
    for r in entry(coin_id, reg).lineage:
        if r.change == "redenomination" and r.ratio is None:
            if r.effective_date is None or day < date.fromisoformat(r.effective_date):
                return "identity-unverified"
    return now


def to_coin_units(price: float, market: Market) -> float:
    """Venue price -> price of one coin (a 1000-unit market quotes 1000 coins)."""
    return price / market.multiplier
