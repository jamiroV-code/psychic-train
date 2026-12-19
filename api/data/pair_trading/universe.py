"""The section's coin list: exactly the narrative page's eligible list for the same snapshot (AC-2, decision D-1).

Built only from the narrative path's own public functions, with the same arguments `build_discovery` uses:
`load_universe_rows()`, `eligibility(load_config(), rows, today=today)` and
`narratives.memberships(eligible, min_narrative_coins(cfg), load_narratives())`. No second eligibility rule and no
exchange filter. Eligibility also reads the onboarding settings and ledger, so the rows are never re-filtered here:
the CoinGecko id, name and position are looked up in `u.rows` (which carries exit-band members under `enforce`).

Missing cases stay distinct: no universe rows gives an empty list with the loader's reason; a narratives file that
fails to load lists the coins with narratives unavailable; a `reference` override gives symbol-only rows (no id,
no snapshot date).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from functools import lru_cache

from api.analytics.attention import discovery, narratives
from api.analytics.attention.discovery import eligibility, load_config, min_narrative_coins
from api.analytics.attention import universe as attention_universe
from api.analytics.attention.universe import load_universe_rows
from api.data.attention import universe_store


@dataclass(frozen=True)
class UniverseRow:
    symbol: str
    coin_id: str | None
    name: str | None
    market_cap_rank: int


@dataclass
class PairUniverse:
    reason: str                                   # loader reason: snapshot | override | reference-missing
    as_of: str | None                             # snapshot date; None when missing or under an override
    coins: list[UniverseRow]                      # the eligible list, universe order
    memberships: narratives.Memberships | None    # None when the narratives file failed to load
    narratives_error: str | None = None


def load(today: date) -> PairUniverse:
    rows, reason = load_universe_rows()
    if not rows:
        return PairUniverse(reason=reason, as_of=None, coins=[], memberships=None)
    cfg = load_config()
    u = eligibility(cfg, rows, today=today)
    position = {r["symbol"]: i for i, r in enumerate(rows, 1)}
    by_symbol = {str(r["symbol"]).upper(): r for r in u.rows}
    coins = []
    for s in u.eligible:
        r = by_symbol[s]
        rank = r.get("rank")
        rank = rank if isinstance(rank, int) and not isinstance(rank, bool) else position[s]
        cid, name = r.get("id"), r.get("name")
        coins.append(UniverseRow(symbol=s, coin_id=cid if isinstance(cid, str) and cid else None,
                                 name=name if isinstance(name, str) and name.strip() else None,
                                 market_cap_rank=rank))
    snap = universe_store.read_latest() if reason == "snapshot" else None
    as_of = snap.get("date") if isinstance(snap, dict) and isinstance(snap.get("date"), str) else None
    try:
        nm = narratives.memberships(u.eligible, min_narrative_coins(cfg), narratives.load_narratives())
        err = None
    except (OSError, ValueError) as exc:
        nm, err = None, f"{type(exc).__name__}"
    return PairUniverse(reason=reason, as_of=as_of, coins=coins, memberships=nm, narratives_error=err)


UNIVERSE_SOURCE = "attention-universe"
NARRATIVES_SOURCE = "attention-narratives"


def internal_success(pu: PairUniverse | None = None) -> dict[str, str | None]:
    """Last success of the two sources this site does not fetch, as `load` dates them: the snapshot date (None
    without snapshot rows or under an override) and the narratives file date (None without a list or when the file
    fails to load). From `pu` when the caller loaded the list; else read here without the eligibility pass."""
    if pu is not None:
        return {UNIVERSE_SOURCE: pu.as_of,
                NARRATIVES_SOURCE: pu.memberships.as_of if pu.memberships is not None else None}
    marks = _marks()
    out = dict(_internal_success(marks))
    if _marks() != marks:                # written while it was read (background threads read too): the new content
        _internal_success.cache_clear()  # must not stay remembered under the old marks
    return out


def _marks() -> tuple[int, ...]:
    """Write times of the files the list is built from: snapshot store (index 0), list config, eligibility config
    (`discovery.json`) and narratives file; a change to any of them invalidates the cached reads."""
    return tuple(_mtime(p) for p in (universe_store._path(), attention_universe.UNIVERSE_PATH, discovery.CONFIG_PATH,
                                     narratives.NARRATIVES_PATH))


def _mtime(p) -> int:
    try:
        return p.stat().st_mtime_ns
    except OSError:
        return 0


@lru_cache(maxsize=4)
def _internal_success(marks: tuple[int, ...]) -> tuple[tuple[str, str | None], ...]:
    """Read once per state of the three files (list config, snapshot store, narratives file)."""
    return tuple(_read_internal_success().items())


def _read_internal_success() -> dict[str, str | None]:
    rows, reason = load_universe_rows()
    if not rows:
        return {UNIVERSE_SOURCE: None, NARRATIVES_SOURCE: None}
    snap = universe_store.read_latest() if reason == "snapshot" else None
    as_of = snap.get("date") if isinstance(snap, dict) and isinstance(snap.get("date"), str) else None
    try:
        narr = narratives.load_narratives()["as_of"]
    except (OSError, ValueError):
        narr = None
    return {UNIVERSE_SOURCE: as_of, NARRATIVES_SOURCE: narr}


UNREADABLE = "unreadable_store"     # closed reason codes (status row and values alike)
EMPTY = "source_unavailable"


def list_failure(today: date) -> tuple[str, str] | None:
    """(since, reason code) when a snapshot file exists but gives no list: unreadable or no row (`UNREADABLE`), or no
    coin kept by the list rules (`EMPTY`); since = the file's write time. None otherwise (no file: not collected)."""
    return _list_failure(today, _marks())


@lru_cache(maxsize=4)
def _list_failure(today: date, marks: tuple[int, ...]) -> tuple[str, str] | None:
    if not marks[0]:
        return None
    since = datetime.fromtimestamp(marks[0] / 1e9, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows, _ = load_universe_rows()
    if not rows:
        return since, UNREADABLE
    return (since, EMPTY) if not load(today).coins else None
