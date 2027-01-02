"""What was known of many series at each decision, without reading the store again for every one of them.

One table per kind of step. A value that was known at the first decision that could use it stands in the table; what came later, or was corrected,
is kept beside it with the decision from which it counts. So a window of one series is a view of the table, except for the few series with a late
value: those are copied. Six hundred coins over seven years take some hundred megabytes, where a copy per decision would take many gigabytes."""
from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

import numpy as np
import pandas as pd

from api.analytics.backtest.data import history, in_ms

MINUTE = 60_000
AT_ONCE = 80                                                         # series per question to the store


class _Late(NamedTuple):
    row: int
    at: int
    from_decision: int
    value: float
    known: int


class Table:
    """Series of one kind of step. `start` and `step`: of the grid, in ms. `times`: the decisions. A place counts one minute after its step is over."""

    def __init__(self, names: Sequence[str], start: int, step: int, times: np.ndarray) -> None:
        self.names = {name: i for i, name in enumerate(names)}
        self.start, self.step, self.times = start // step * step, step, times
        size = (int(times[-1]) - self.start) // step + 1
        self.value = np.full((len(names), size), np.nan)
        self.when = np.full(size, -1, "int64")
        self._late: dict[int, list[_Late]] = {}
        self._all: list[_Late] = []
        self._arrays: tuple[np.ndarray, ...] | None = None

    @property
    def axis(self) -> np.ndarray:
        return self.start + self.step * np.arange(self.value.shape[1], dtype="int64")

    def read(self, *, ingest_cutoff: int) -> Table:
        """Everything that was known at the last decision."""
        names, last = list(self.names), pd.Timestamp(int(self.times[-1]), unit="ms", tz="UTC")
        for i in range(0, len(names), AT_ONCE):
            rows = history(names[i:i + AT_ONCE], last, ingest_cutoff=ingest_cutoff, start=pd.Timestamp(self.start, unit="ms", tz="UTC"), availability="exchange_close").rows
            for name, part in rows.groupby("series_id", sort=False, observed=True):
                self._put(str(name), part)
        self._late = {}
        for x in sorted(self._all, key=lambda x: (x.from_decision, x.known)):
            self._late.setdefault(x.row, []).append(x)
        self._arrays = tuple(np.array([getattr(x, f) for x in self._all], "int64") for f in ("at", "from_decision", "known")) + (np.isfinite([x.value for x in self._all]),) if self._all else None
        self.value.setflags(write=False)                             # a window is a view: nobody may change what another decision reads
        return self

    def _put(self, name: str, rows: pd.DataFrame) -> None:
        row = self.names[name]
        at, when = rows["event_ts_utc"].to_numpy("datetime64[ms]").astype("int64"), in_ms(rows["effective_ts"])
        value = np.where(rows["quality_flag"].eq("absent").to_numpy(), np.nan, rows["value"].to_numpy("float64"))
        order = np.argsort(when, kind="stable")
        at, when, value = at[order], when[order], value[order]
        if ((at - self.start) % self.step).any():
            raise ValueError(f"{name} has a row between two places of its grid")
        place = (at - self.start) // self.step
        first = np.searchsorted(self.times, at + self.step + MINUTE)                      # the first decision that could use it
        knows = np.searchsorted(self.times, when)                                                  # the first that did
        ok = (place >= 0) & (place < self.value.shape[1]) & (first < len(self.times))
        early = ok & (knows <= first)
        newest = np.flatnonzero(early)[::-1]                         # of several versions in time only the newest
        newest = newest[np.unique(place[newest], return_index=True)[1]]
        self.value[row, place[newest]] = value[newest]
        there_is = newest[np.isfinite(value[newest])]                # what was taken back says nothing
        np.maximum.at(self.when, place[there_is], when[there_is])
        for j in np.flatnonzero(ok & ~early & (knows < len(self.times))):
            self._all.append(_Late(row, int(place[j]), int(knows[j]), float(value[j]), int(when[j])))

    def closed(self, k: int) -> int:
        """The newest place that was over at decision `k`."""
        return (int(self.times[k]) - MINUTE - self.step - self.start) // self.step

    def window(self, name: str, k: int, last: int, size: int) -> np.ndarray:
        """The `size` places up to `last`, as they were known at decision `k`. NaN for a name that the store does not have."""
        if last > self.closed(k) or last - size + 1 < 0:
            raise ValueError(f"places {last - size + 1} to {last} are not all over at decision {k}")
        row = self.names.get(name)
        if row is None:
            return np.full(size, np.nan)
        out, first = self.value[row, last - size + 1:last + 1], last - size + 1
        late = [x for x in self._late.get(row, ()) if x.from_decision <= k and first <= x.at <= last]
        if late:
            out = out.copy()
            for x in late:
                out[x.at - first] = x.value
        return out

    def known(self, k: int, last: int, size: int) -> int | None:
        """When the newest row of these places became known, over all series. A row that was taken back or replaced later may still count: never
        earlier than what was used, and never after the decision."""
        first = max(last - size + 1, 0)
        newest = int(self.when[first:min(last, self.closed(k)) + 1].max(initial=-1))
        if self._arrays is not None:
            at, since, when, there_is = self._arrays
            mine = when[(since <= k) & (at >= first) & (at <= last) & there_is]
            newest = max(newest, int(mine.max(initial=-1)))
        return None if newest < 0 else newest
