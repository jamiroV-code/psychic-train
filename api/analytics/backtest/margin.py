"""Maintenance margin and the price at which a position is closed by force (Step 5 spec (d3)), own margin per position.

The table comes from Hyperliquid's own answers in our archive (`api/scripts/margin_tiers.py`), with the day from which it held.
Per name a list of `[from, [[notional, highest leverage], ...]]`. Before the first answer the oldest table is used, and said."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import datetime as dt
import json
import math
from pathlib import Path
from typing import Any, NamedTuple

PATH = Path(__file__).with_name("margin_tiers.json")
UNKNOWN_LEVERAGE = 3.0
BACKDATED, ASSUMED = "tier-table-backdated", "assumed-margin-tier"


class Tier(NamedTuple):
    start: float                        # dollars from which it holds
    leverage: float
    rate: float                         # maintenance margin as a share of the position: half of what is needed to open
    deduction: float                    # makes the margin run on without a jump at `start`


def tiers(table: Sequence[Sequence[float]]) -> tuple[Tier, ...]:
    out: list[Tier] = []
    for start, leverage in table:
        rate = 0.5 / leverage
        before = out[-1] if out else None
        if (start != 0) if before is None else (start <= before.start or leverage >= before.leverage):
            raise ValueError("Tiers start at zero, go up in size and down in leverage")
        out.append(Tier(float(start), float(leverage), rate, 0.0 if before is None else before.deduction + start * (rate - before.rate)))
    if not out:
        raise ValueError("A table has at least one tier")
    return tuple(out)


def maintenance(table: Sequence[Tier], notional: float) -> float:
    tier = next(t for t in reversed(table) if notional >= t.start)
    return notional * tier.rate - tier.deduction


def liquidation_price(size: float, entry: float, margin: float, table: Sequence[Tier]) -> float:
    """Where the position is worth its maintenance margin: a long at or below it, a short at or above it is closed. Below
    zero for a long that cannot be liquidated."""
    side, n = (1 if size > 0 else -1), abs(size)
    for tier, after in zip(table, (*table[1:], None)):
        price = (side * entry - (margin + tier.deduction) / n) / (side - tier.rate)
        if after is None or n * price < after.start:
            break
    return price


class TierBook:
    def __init__(self, doc: Mapping[str, Any]) -> None:
        self._names = {name: [(int(start), tiers(table)) for start, table in entries] for name, entries in doc["names"].items()}
        for name, entries in self._names.items():
            if not entries or any(b[0] <= a[0] for a, b in zip(entries, entries[1:])):
                raise ValueError(f"{name}: the tables must follow each other in time")

    @classmethod
    def load(cls, path: Path = PATH) -> TierBook:
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def at(self, name: str, t_ms: int) -> tuple[tuple[Tier, ...], str | None]:
        """The table that held at that moment, and a mark when it is not known for certain."""
        entries = self._names.get(name)
        if entries is None:
            return tiers([[0, UNKNOWN_LEVERAGE]]), ASSUMED
        if t_ms < entries[0][0]:
            return entries[0][1], BACKDATED
        return next(table for start, table in reversed(entries) if t_ms >= start), None

    def highest(self, name: str, day: dt.date) -> float:
        """The most leverage the exchange allowed for a small position on that day."""
        return self.at(name, int(dt.datetime.combine(day, dt.time(), dt.timezone.utc).timestamp() * 1000))[0][0].leverage

    def until(self, name: str, t_ms: int) -> float:
        """The moment after `t_ms` at which another table begins to hold; infinite when none does."""
        return next((start for start, _ in self._names.get(name, ())[1:] if start > t_ms), math.inf)
