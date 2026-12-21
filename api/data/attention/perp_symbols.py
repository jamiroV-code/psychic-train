"""Pure symbol resolution and scale mapping for perp OI collectors (FR-4, catch 3).

P-06 note: P-06 not run yet; shipped assumption is that Binance `sumOpenInterest`
is reported in contract units, so `base_oi = sumOpenInterest * scale`.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from api.data import cache
from api.data.attention import tradeable_markets as tm

P06_SCALE_UNIT_NOTE = (
    "P-06 not run; shipped assumption: Binance sumOpenInterest is in contract "
    "units (base_oi = sumOpenInterest * scale)"
)

# Explicit reviewed scale table covering every key in tradeable_markets.ALIASES.
SCALE: dict[str, int] = {
    "KPEPE": 1000,
    "KSHIB": 1000,
    "KBONK": 1000,
    "KFLOKI": 1000,
    "KNEIRO": 1000,
    "KLUNC": 1000,
    "1000PEPE": 1000,
    "1000SHIB": 1000,
    "1000BONK": 1000,
    "1000FLOKI": 1000,
    "1000LUNC": 1000,
    "1000SATS": 1000,
    "1000RATS": 1000,
    "1000CAT": 1000,
    "1000CHEEMS": 1000,
    "1000XEC": 1000,
    "1MBABYDOGE": 1_000_000,
    "1000000MOG": 1_000_000,
}


@dataclass(frozen=True)
class Resolved:
    native: str
    scale: int
    note: str = ""


def scale_for(native: str) -> int:
    """Return the unit multiplier for a venue contract name (1 for unscaled)."""
    return SCALE.get(str(native).strip().upper(), 1)


def binance_candidates(universe_sym: str, usdt_symbols: Iterable[str]) -> list[str]:
    """Return matching Binance USD-M contract bases for `universe_sym`.

    Never synthesizes `<sym>USDT` for a scaled coin; only matches names present
    in `usdt_symbols`.
    """
    target = tm.canonical(universe_sym)
    out: list[str] = []
    seen: set[str] = set()
    for raw in usdt_symbols:
        s = str(raw).strip().upper()
        if not s:
            continue
        if s.endswith("USDT"):
            base = s[:-4]
        elif s.endswith("USDC") or s.endswith("BUSD"):
            continue
        else:
            base = s
        if not base:
            continue
        if tm.canonical(base) == target and base not in seen:
            seen.add(base)
            out.append(base)
    return out


def hyperliquid_candidates(universe_sym: str, names: Iterable[str]) -> list[str]:
    """Return matching Hyperliquid universe names for `universe_sym`."""
    target = tm.canonical(universe_sym)
    out: list[str] = []
    seen: set[str] = set()
    for raw in names:
        name = str(raw).strip()
        if not name:
            continue
        key = name.upper()
        if tm.canonical(name) == target and key not in seen:
            seen.add(key)
            out.append(name)
    return out


def resolve_status(universe_sym: str, venue: str, listed: Iterable[str]) -> tuple[Resolved | None, str]:
    """Resolve `universe_sym` on `venue` and return `(Resolved | None, 'ok' | 'unlisted' | 'ambiguous')`."""
    v = venue.strip().lower()
    if v == "binance":
        cands = binance_candidates(universe_sym, listed)
    elif v == "hyperliquid":
        cands = hyperliquid_candidates(universe_sym, listed)
    else:
        raise ValueError(f"unsupported perp venue: {venue!r}")
    if len(cands) == 0:
        return None, "unlisted"
    if len(cands) > 1:
        return None, "ambiguous"
    native = cands[0]
    scale = scale_for(native)
    return Resolved(native=native, scale=scale, note="scaled" if scale > 1 else "plain"), "ok"


def resolve(universe_sym: str, venue: str, listed: Iterable[str]) -> Resolved | None:
    """Resolve `universe_sym` on `venue` against `listed`; None if absent or ambiguous."""
    res, _ = resolve_status(universe_sym, venue, listed)
    return res


def perp_markets(venue: str, today: date) -> dict[str, list[str]] | None:
    """Canonical symbol -> the venue's own perp symbols (e.g. FLOKI -> ["1000FLOKI"]) from the newest fresh `ok`
    venue list dated <= `today`. None when the venue list is missing, failed, unreadable, or stale."""
    vdir = cache.cache_root().joinpath(*tm.MARKETS_DIR, venue)
    if not vdir.is_dir():
        return None
    candidates: list[tuple[date, Path]] = []
    for p in vdir.glob("*.json"):
        try:
            d = date.fromisoformat(p.stem)
        except ValueError:
            continue
        if d <= today:
            candidates.append((d, p))
    if not candidates:
        return None
    _, newest_path = max(candidates, key=lambda item: item[0])
    try:
        doc = json.loads(newest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or doc.get("status") != "ok":
        return None
    try:
        as_of = date.fromisoformat(str(doc.get("as_of", "")))
    except ValueError:
        return None
    age = (today - as_of).days
    if age < 0 or age > tm.STALE_AFTER_DAYS:
        return None
    out: dict[str, list[str]] = {}
    for row in doc.get("markets") or ():
        if isinstance(row, dict) and row.get("kind") == "perp":
            sym = str(row.get("symbol") or "").strip()
            if sym:
                raws = out.setdefault(tm.canonical(sym), [])
                if sym not in raws:
                    raws.append(sym)
    return out


def perp_names(venue: str, today: date) -> frozenset[str] | None:
    """Return canonical perp symbols from the newest fresh `ok` venue list dated <= `today`.

    Returns None when the venue list is missing, failed, unreadable, or stale.
    """
    markets = perp_markets(venue, today)
    return None if markets is None else frozenset(markets)


def not_applicable(sym: str, today: date) -> bool | None:
    """Return True iff both Binance and Hyperliquid fresh lists exist and neither lists a perp for `sym`.

    Returns None (unknown) if either venue list is missing, failed, or stale.
    """
    bn = perp_names("binance", today)
    hl = perp_names("hyperliquid", today)
    if bn is None or hl is None:
        return None
    target = tm.canonical(sym)
    return target not in bn and target not in hl
