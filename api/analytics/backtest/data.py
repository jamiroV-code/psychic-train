"""The only way from the research store into a replay (Step 5 spec (b), plan P7). Two doors that cannot be confused:

- `decision_frame`: what was known at one moment. Open on every store: it gives what a page can show too.
- `outcome_frame`: what really happened, also after a decision. **Locked on real prices** without a token of the ledger: a result
  that is seen before it is counted makes every later test worthless. A store of made-up prices opens without one."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
import pandas as pd

from api.analytics.backtest.spec import SpecError
from api.data import catalog_store as cs, trial_ledger

Availability = Literal["observed", "exchange_close"]
MARK, MADE_UP = "FIXTURE", "made_up_store@"


@dataclass(frozen=True, eq=False)
class _Frame:
    """`rows`: `series_id, event_ts_utc, value, quality_flag`, one row per series and moment."""
    rows: pd.DataFrame
    ingest_cutoff: int

    def series(self, series_id: str) -> pd.Series:
        """The values that are there, by the moment they are about."""
        part = self.rows[(self.rows["series_id"] == series_id) & self.rows["value"].notna()]
        return pd.Series(part["value"].to_numpy("float64"), index=pd.DatetimeIndex(part["event_ts_utc"]).tz_convert("UTC"))


@dataclass(frozen=True, eq=False)
class DecisionFrame(_Frame):
    t0: pd.Timestamp

    @property
    def known(self) -> pd.Timestamp | None:
        """When the last of these rows became known; never after `t0`."""
        return None if self.rows.empty else self.rows["effective_ts"].max()


@dataclass(frozen=True, eq=False)
class OutcomeFrame(_Frame):
    """Only `outcome_frame` makes one, and the engine takes nothing else for its prices."""


def decision_frame(series_ids: Iterable[str], t0: Any, *, ingest_cutoff: int, start: Any = None,
                   availability: Availability = "observed") -> DecisionFrame:
    rows = cs.as_of(series_ids, t0, ingest_cutoff=ingest_cutoff, start=start, availability=availability, output="arrow").to_pandas()
    return DecisionFrame(rows, ingest_cutoff, pd.Timestamp(t0))


class History:
    """All that `decision_frame` could give for these series up to one moment, read once (the fast path of a replay)."""
    def __init__(self, rows: pd.DataFrame, ingest_cutoff: int) -> None:
        self.cutoff, self.rows = ingest_cutoff, rows.reset_index(drop=True)
        self._event, self._known = (rows[c].to_numpy("datetime64[ns]").astype("int64") for c in ("event_ts_utc", "effective_ts"))
        self._key = rows["series_id"].astype("category").cat.codes.to_numpy()
        self._there = rows["quality_flag"].ne("absent").to_numpy()

    def at(self, t0: pd.Timestamp, *, start: pd.Timestamp | None = None, series_ids: Iterable[str] | None = None) -> DecisionFrame:
        """The same rows as `decision_frame(...)` at `t0`."""
        mask = (self._known <= t0.value) & (self._event <= t0.value)
        if start is not None:
            mask &= self._event >= start.value
        if series_ids is not None:
            mask &= self.rows["series_id"].isin(list(series_ids)).to_numpy()
        at = np.flatnonzero(mask)                                    # in order of key and moment of knowing: the last of a key counts
        last = np.r_[(self._key[at[1:]] != self._key[at[:-1]]) | (self._event[at[1:]] != self._event[at[:-1]]), True] if len(at) else np.empty(0, bool)
        at = at[last]
        return DecisionFrame(self.rows.iloc[at[self._there[at]]].reset_index(drop=True), self.cutoff, t0)


def history(series_ids: Iterable[str], until: Any, *, ingest_cutoff: int, start: Any = None, availability: Availability = "observed") -> History:
    return History(cs.versions(series_ids, until, ingest_cutoff=ingest_cutoff, start=start, availability=availability), ingest_cutoff)


def outcome_frame(series_ids: Iterable[str], start: Any, end: Any, *, ingest_cutoff: int, token: str | None = None) -> OutcomeFrame:
    """The newest value up to `ingest_cutoff` of every moment from `start` to `end`."""
    may_look(token)
    return OutcomeFrame(cs.latest(series_ids, start=start, end=end, ingest_cutoff=ingest_cutoff), ingest_cutoff)


def in_ms(known: pd.Series) -> np.ndarray:
    """A moment of knowing in whole milliseconds, rounded up: what came half a millisecond after a decision came after it."""
    return -(-known.to_numpy("datetime64[ns]").astype("int64") // 1_000_000)


def there(series_ids: Iterable[str]) -> set[str]:
    """Which of these the store knows by name."""
    with cs.reader() as con:
        return set(series_ids) & {r[0] for r in con.execute("SELECT series_id FROM lake.series_registry").fetchall()}


def interval(series_id: str) -> str:
    """The step of a series, from its name."""
    return cs.parse_series_id(series_id)["interval"]


def may_look(token: str | None, spec_sha256: str | None = None) -> None:
    """The lock. `token`: of the job whose look stands in the ledger (`experiments_queue.looking`), for as long as that job runs, in its own thread
    and for its own description."""
    if not (trial_ledger.admitted(token, spec_sha256) or made_up()):
        raise SpecError("needs-trial-ledger", "results on real prices open only for a try that is registered and counted")


def made_up() -> bool:
    """A store of made-up prices. The mark alone is not enough: a copy of the real store with a mark put in by hand holds real loads."""
    if (cs.lake_root() / MARK).is_file():
        with cs.reader() as con:
            loads, real = con.execute("SELECT count(*), count(*) FILTER (NOT starts_with(source_version, ?)) FROM lake.ingest_runs",
                                      [MADE_UP]).fetchall()[0]
        return bool(loads and not real)
    return False


def newest_run() -> int:
    """The highest `ingest_cutoff` that exists."""
    with cs.reader() as con:
        return con.execute("SELECT coalesce(max(run_seq), 0) FROM lake.ingest_runs").fetchall()[0][0]


# For the canary (`test_backtest_canary.py`), like the ones of the store itself.
CAUSAL_READERS = {"decision_frame": decision_frame, "history": history}
