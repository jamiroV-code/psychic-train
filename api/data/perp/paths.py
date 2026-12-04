"""Perp data paths. The root is read at call time so tests can redirect it.

History paths (RFC-002) are built only from allow-listed identities: a symbol,
venue or series id that is not in the sets below raises `ValueError` before any
path exists, so request or CLI text can never become part of a path (VA-7).
"""
from __future__ import annotations

import os
from pathlib import Path

from api.data import cache

SYMBOLS = ("BTC", "ETH")
# Stored history series, keyed by the venue-qualified identity `(venue, series_id)`.
EVENT_SERIES = frozenset({("Binance", "funding"), ("Bybit", "funding"), ("Hyperliquid", "funding")})
DAILY_SERIES = frozenset({
    ("Binance", "premium"),
    ("Binance", "open_interest"),
    ("Binance", "long_short_accounts"),
    ("Bybit", "open_interest"),
})


def perp_root() -> Path:
    """Resolve the configured root, refusing noncanonical roots inside checkout."""
    raw = os.environ.get("SCREENER_PERP_ROOT")
    if raw:
        root = Path(raw)
    elif os.environ.get("SCREENER_DATA_ROOT") and cache._same_path(cache.CACHE_ROOT, cache.DEFAULT_CACHE_ROOT):
        root = cache.data_root() / "perp"
    else:
        root = cache.cache_root() / "perp"
    checkout = Path(__file__).resolve().parents[3]
    resolved = root.resolve()
    canonical_default = (cache.DEFAULT_CACHE_ROOT / "perp").resolve()
    try:
        resolved.relative_to(checkout)
    except ValueError:
        return root
    if resolved != canonical_default:
        raise ValueError("Perp root inside repository checkout is not allowed")
    return root


def hl_snapshot_path(coin: str, month: str) -> Path:
    """Monthly Hyperliquid snapshot file: `<root>/hl_snapshot/<COIN>/<YYYY-MM>.jsonl`."""
    return perp_root() / "hl_snapshot" / coin.upper() / f"{month}.jsonl"


def _check(symbol: str, venue: str, series_id: str, allowed: frozenset[tuple[str, str]]) -> None:
    if symbol not in SYMBOLS or (venue, series_id) not in allowed:
        raise ValueError("unknown perp series identity")


def events_dir(venue: str, symbol: str) -> Path:
    """Folder of one venue's funding event files: `<root>/events/<venue>/<SYMBOL>/funding`."""
    _check(symbol, venue, "funding", EVENT_SERIES)
    return perp_root() / "events" / venue.lower() / symbol / "funding"


def events_path(venue: str, symbol: str, year: int) -> Path:
    """Yearly funding event file: `<root>/events/<venue>/<SYMBOL>/funding/<YYYY>.csv`."""
    if isinstance(year, bool) or not isinstance(year, int) or not 2000 <= year <= 2200:
        raise ValueError("invalid event year")
    return events_dir(venue, symbol) / f"{year:04d}.csv"


def daily_path(venue: str, symbol: str, series_id: str) -> Path:
    """Daily series file: `<root>/daily/<venue>/<SYMBOL>/<series>.csv`."""
    _check(symbol, venue, series_id, DAILY_SERIES)
    return perp_root() / "daily" / venue.lower() / symbol / f"{series_id}.csv"
