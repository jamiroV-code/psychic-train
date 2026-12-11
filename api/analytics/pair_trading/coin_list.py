"""A missing coin list as a named state (contracts REF 4, REF 6; Phase 09 R-6).

When the Pair Trading list itself is missing (no universe snapshot rows), a coin-specific request cannot tell whether
the coin belongs to the list, so it is answered (200, the route's own response shape) with the coin's values in one
named state instead of a 404: `not-collected-yet` (reason `REASON`) only while no snapshot file exists;
`source-unavailable` with `unavailable_since` and the reason after a recorded failure of the universe source, and also
when a snapshot file exists but gives no list (unreadable: `UNREADABLE`; no coin left by the eligibility rules:
`EMPTY`; since = the file's write time). Resolved once per request (`resolve`, keyed by the request time and the
files it reads). A symbol absent from an existing list stays a 404 in the routers.
"""
from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import NamedTuple

from pydantic import BaseModel

from api.analytics.attention.universe import load_universe_rows
from api.data.attention import universe_store
from api.data.pair_trading import sources
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import Sourced, ValueState

REASON = "coin list unavailable"
UNREADABLE = "coin list unavailable: the snapshot file gives no coin rows"
EMPTY = "coin list unavailable: no coin passes the list rules on the snapshot"


def missing(pu: universe_data.PairUniverse) -> bool:
    return not pu.coins


def placeholder(symbol: str) -> universe_data.UniverseRow:
    """The requested symbol as a list row without a CoinGecko id (nothing is read for it)."""
    return universe_data.UniverseRow(symbol=symbol, coin_id=None, name=None, market_cap_rank=0)


class ListState(NamedTuple):
    state: str                 # value state: not-collected-yet | source-unavailable
    since: str | None
    reason: str


def _mtime(p) -> int:
    try:
        return p.stat().st_mtime_ns
    except OSError:
        return 0


def resolve(now: datetime) -> ListState:
    """The missing list's state, read once per request: cached on the request time and the files it reads."""
    marks = (_mtime(universe_store._path()), _mtime(sources.status_path(universe_data.UNIVERSE_SOURCE)))
    return _resolve(now, marks)


@lru_cache(maxsize=16)
def _resolve(now: datetime, marks: tuple[int, int]) -> ListState:
    st = sources._read_status(universe_data.UNIVERSE_SOURCE) or {}
    if st.get("unavailable_since"):
        return ListState("source-unavailable", st["unavailable_since"], REASON)
    if not marks[0]:
        return ListState("not-collected-yet", None, REASON)
    since = datetime.fromtimestamp(marks[0] / 1e9, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows, _ = load_universe_rows()
    return ListState("source-unavailable", since, EMPTY if rows else UNREADABLE)


def state(now: datetime) -> tuple[str, str | None]:
    """(value state, unavailable_since) of the missing list."""
    ls = resolve(now)
    return ls.state, ls.since


def named(now: datetime, cls: type[Sourced] = Sourced) -> Sourced:
    ls = resolve(now)
    return cls(value=None, state=ls.state, reason=ls.reason, unavailable_since=ls.since)


def relabel(m: BaseModel, now: datetime, *, skip: tuple[str, ...] = ()) -> BaseModel:
    """`m` with every value-less `Sourced` and every coin-level state (a `ValueState` field) in the named state.
    `sources` and the fields named in `skip` (values about BTC, not the coin) are kept."""
    return _relabel(m, resolve(now), frozenset(skip) | {"sources"})


def _relabel(m, ls: ListState, skip: frozenset[str]):
    if isinstance(m, Sourced):
        return m if m.value is not None else m.model_copy(
            update={"state": ls.state, "reason": ls.reason, "unavailable_since": ls.since, "prov": None})
    if isinstance(m, BaseModel):
        fields = type(m).model_fields
        upd = {k: _relabel(getattr(m, k), ls, frozenset()) for k in fields if k not in skip}
        if "state" in fields and fields["state"].annotation == ValueState:
            upd["state"] = ls.state
            if "reason" in fields:
                upd["reason"] = ls.reason
            if "unavailable_since" in fields:
                upd["unavailable_since"] = ls.since
        return m.model_copy(update=upd)
    if isinstance(m, list):
        return [_relabel(x, ls, skip) for x in m]
    if isinstance(m, dict):
        return {k: _relabel(v, ls, skip) for k, v in m.items()}
    return m
