"""The program's own prices: what Hyperliquid said, one file per coin, and only added to (TS 3.1). It reads nothing of the site.

The first version of a closed day or hour counts for ever, because that is what was decided on. Another version that comes later is kept beside it and
is told: the daily check looks at it. A day that is not there stays a hole, and is never guessed."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
import json
import math
import os
from pathlib import Path
import re
from typing import Literal, NamedTuple

from api.execution import canonical

DAY, HOUR = 86_400_000, 3_600_000
NAME = re.compile(r"[A-Za-z0-9]{1,20}(-spot)?")
Kind = Literal["day", "hour"]
FIELDS: dict[str, tuple[str, ...]] = {"day": ("high", "low", "close", "volume"), "hour": ("rate",)}
STEP = {"day": DAY, "hour": HOUR}


class Difference(NamedTuple):
    coin: str
    kind: str
    t_ms: int
    first: tuple[float, ...]
    later: tuple[float, ...]


class CandlesBroken(RuntimeError):
    """A line in the middle of a file that cannot be read. The last line may be half: then the program died while it was written."""


class Candles:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self._kept: dict[str, dict[str, dict[int, tuple[float, ...]]]] = {}
        self._known: dict[str, set[tuple[str, int, tuple[float, ...]]]] = {}

    def _path(self, coin: str) -> Path:
        """`c_` before it and `_` before a small letter: Windows knows names it does not take (`CON`), and no difference between `btc` and `BTC`."""
        if not NAME.fullmatch(coin):
            raise ValueError(f"not a name of a coin: {coin!r}")
        base, dash, spot = coin.partition("-")
        return self.folder / f"c_{''.join(f'_{x}' if x.islower() else x for x in base)}{dash}{spot}.jsonl"

    def _load(self, coin: str) -> dict[str, dict[int, tuple[float, ...]]]:
        """Reads alone; half a line at the end is passed by."""
        if coin in self._kept:
            return self._kept[coin]
        path, kept, known = self._path(coin), {"day": {}, "hour": {}}, set()
        raw = path.read_bytes() if path.is_file() else b""
        whole = raw.rpartition(b"\n")[0]
        for n, line in enumerate(whole.split(b"\n") if whole else [], 1):
            try:
                kind, t, *values, seen_ms = json.loads(line)
                values = _right(kind, t, values)
                if type(seen_ms) is not int or t + STEP[kind] > seen_ms:
                    raise ValueError
            except (ValueError, TypeError) as e:
                raise CandlesBroken(f"{path.name}, line {n}") from e
            kept[kind].setdefault(t, values)
            known.add((kind, t, values))
        self._kept[coin], self._known[coin] = kept, known
        return kept

    def add(self, coin: str, kind: Kind, rows: Iterable[Sequence[float]], *, seen_ms: int) -> list[Difference]:
        """`rows`: the start of the day or hour, then its values. Only what is closed is taken. What is already there, the same, costs nothing.
        All rows or none: nothing counts before it stands on the disk."""
        kept, known, fresh = self._load(coin), self._known[coin], {}
        for t, *values in rows:
            try:
                new = _right(kind, t, values)
            except (ValueError, TypeError) as e:
                raise ValueError(f"{coin}: a {kind} that cannot be right") from e
            if t + STEP[kind] <= seen_ms and (kind, t, new) not in known:
                fresh[t, new] = None
        if not fresh:
            return []
        self.folder.mkdir(parents=True, exist_ok=True)
        with self._path(coin).open("a+b") as f:
            f.seek(0)
            half = len(f.read().rpartition(b"\n")[2])                # of a program that died while it wrote
            if half:
                f.truncate(f.seek(0, os.SEEK_END) - half)
            f.write("".join(canonical.text([kind, t, *new, seen_ms]) + "\n" for t, new in fresh).encode("ascii"))
            f.flush()
            os.fsync(f.fileno())
        out = []
        for t, new in fresh:
            if t in kept[kind]:
                out.append(Difference(coin, kind, t, kept[kind][t], new))
            kept[kind].setdefault(t, new)
            known.add((kind, t, new))
        return out

    def last(self, coin: str, kind: Kind, before_ms: int, many: int) -> list[tuple[float, ...] | None]:
        """The last `many` days or hours that were closed at `before_ms`, oldest first; None where there is a hole."""
        kept, step = self._load(coin)[kind], STEP[kind]
        end = before_ms // step * step
        return [kept.get(end - k * step) for k in range(many, 0, -1)]


def _right(kind: str, t: int, values: Sequence[float]) -> tuple[float, ...]:
    new = tuple(float(v) for v in values)
    if type(t) is not int or t < 0 or t % STEP[kind] or len(new) != len(FIELDS[kind]) or not all(map(math.isfinite, new)) or kind == "day" and not (0 < new[1] <= new[2] <= new[0] and new[3] >= 0):
        raise ValueError
    return new


def columns(rows: Sequence[tuple[float, ...] | None], kind: Kind) -> Mapping[str, list[float | None]]:
    return {name: [None if r is None else r[i] for r in rows] for i, name in enumerate(FIELDS[kind])}
