"""A missing coin list as a named state (contracts REF 4, REF 6; Phase 09 R-6).

When the Pair Trading list itself is missing (no universe snapshot rows), a coin-specific request cannot tell whether
the coin belongs to the list, so it is answered (200, the route's own response shape) with the coin's values in one
named state instead of a 404: `not-collected-yet` while nothing was ever collected, `source-unavailable` with
`unavailable_since` after a recorded failure of the universe source, each with the reason `REASON`. The state is read
from the universe source's status row (the one status-row builder, `sources.status_rows`), so the values and the row
agree. A symbol absent from an existing list stays a 404 in the routers.
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from api.data.pair_trading import sources
from api.data.pair_trading import universe as universe_data
from api.models.pair_trading.common import Sourced, ValueState

REASON = "coin list unavailable"


def missing(pu: universe_data.PairUniverse) -> bool:
    return not pu.coins


def placeholder(symbol: str) -> universe_data.UniverseRow:
    """The requested symbol as a list row without a CoinGecko id (nothing is read for it)."""
    return universe_data.UniverseRow(symbol=symbol, coin_id=None, name=None, market_cap_rank=0)


def state(now: datetime) -> tuple[str, str | None]:
    """(value state, unavailable_since) from the universe source's status row."""
    rows = sources.load()
    row = rows.get(universe_data.UNIVERSE_SOURCE)
    if row is None:
        return "not-collected-yet", None
    (st,) = sources.status_rows(total=0, covered={}, now=now, rows={row.id: row})
    return ("source-unavailable", st.unavailable_since) if st.state == "unavailable" else ("not-collected-yet", None)


def named(now: datetime, cls: type[Sourced] = Sourced) -> Sourced:
    st, since = state(now)
    return cls(value=None, state=st, reason=REASON, unavailable_since=since)


def relabel(m: BaseModel, now: datetime, *, skip: tuple[str, ...] = ()) -> BaseModel:
    """`m` with every value-less `Sourced` and every coin-level state (a `ValueState` field) in the named state.
    `sources` and the fields named in `skip` (values about BTC, not the coin) are kept."""
    st, since = state(now)
    return _relabel(m, st, since, frozenset(skip) | {"sources"})


def _relabel(m, st: str, since: str | None, skip: frozenset[str]):
    if isinstance(m, Sourced):
        return m if m.value is not None else m.model_copy(
            update={"state": st, "reason": REASON, "unavailable_since": since, "prov": None})
    if isinstance(m, BaseModel):
        fields = type(m).model_fields
        upd = {k: _relabel(getattr(m, k), st, since, frozenset()) for k in fields if k not in skip}
        if "state" in fields and fields["state"].annotation == ValueState:
            upd["state"] = st
            if "reason" in fields:
                upd["reason"] = REASON
            if "unavailable_since" in fields:
                upd["unavailable_since"] = since
        return m.model_copy(update=upd)
    if isinstance(m, list):
        return [_relabel(x, st, since, skip) for x in m]
    if isinstance(m, dict):
        return {k: _relabel(v, st, since, skip) for k, v in m.items()}
    return m
