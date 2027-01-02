"""The form of the program's own prices: which numbers a day and an hour have. Pure; the file on the disk is `candles.py`."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal, Protocol

DAY, HOUR = 86_400_000, 3_600_000
Kind = Literal["day", "hour"]
FIELDS: dict[str, tuple[str, ...]] = {"day": ("high", "low", "close", "volume"), "hour": ("rate",)}
STEP = {"day": DAY, "hour": HOUR}


class Kept(Protocol):
    def last(self, coin: str, kind: Kind, before_ms: int, many: int) -> list[tuple[float, ...] | None]: ...


def columns(rows: Sequence[tuple[float, ...] | None], kind: Kind) -> Mapping[str, list[float | None]]:
    return {name: [None if r is None else r[i] for r in rows] for i, name in enumerate(FIELDS[kind])}
