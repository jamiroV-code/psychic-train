"""What the factor adds to an ordinary result: both legs by themselves, sudden rises against a short, and what the account grew by on average."""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from api.analytics.backtest.engine import Run
from api.analytics.backtest.ledger import COSTS, FUNDING, MICRO
from api.analytics.backtest.market import DAY, Market

JUMP = 0.30
GROUPS = {"price": ("price",), "funding": FUNDING, "costs": COSTS}


def _sides(run: Run) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Per coin the moments of its fills and the side of the position after each."""
    out: dict[str, tuple[list[int], list[float]]] = {}
    for f in run.fills:
        at, size = out.setdefault(f.leg, ([], [0.0]))
        at.append(f.t_ms)
        left = size[-1] + f.size
        size.append(0.0 if abs(left) <= 1e-9 * abs(f.size) else left)
    return {coin: (np.array(at, "int64"), np.sign(size)) for coin, (at, size) in out.items()}


def _side(sides: tuple[np.ndarray, np.ndarray], t: np.ndarray) -> np.ndarray:
    """The position that an entry of `t` belongs to: the one before the fills of that moment, or the one that the first of them opened (it may be
    closed by force in the same hour)."""
    at, side = sides
    first, after = np.searchsorted(at, t, side="left"), np.searchsorted(at, t, side="right")
    return np.where(side[first] != 0, side[first], side[np.minimum(first + 1, after)])


def legs(run: Run, rows: pd.DataFrame, hedge: str | None) -> dict[str, dict[str, float]]:
    """Price, funding and costs of the long and the short leg, in dollars. With a hedge: everything in its coin is the hedge, on whichever side it
    stands, also when that coin belongs to the strongest itself (one position cannot be split), and the rest is long."""
    sides, leg = _sides(run), rows["leg"].astype(str).to_numpy()
    side = np.zeros(len(rows))
    for coin, found in sides.items():
        mine = leg == coin
        side[mine] = _side(found, rows["t_ms"].to_numpy()[mine])
    groups = {"long": side > 0, "short": side < 0} if hedge is None else {"long": leg != hedge, "hedge": leg == hedge}
    micro = rows["micro"].to_numpy("int64")
    out = {}
    for name, mine in groups.items():
        parts = {g: int(micro[mine & rows["kind"].isin(kinds).to_numpy()].sum()) / MICRO for g, kinds in GROUPS.items()}
        out[name] = parts | {"result": sum(parts.values())}
    return out


def jumps(run: Run, market: Market) -> int:
    """Days on which a coin that was short when the day began rose more than 30 %."""
    count = 0
    for coin, found in _sides(run).items():
        close = market.legs[coin].close
        end = close[23::24]
        up = end[1:] / end[:-1] - 1 > JUMP
        begins = market.start + DAY * np.arange(1, len(end), dtype="int64")
        count += int((up & (_side(found, begins) < 0)).sum())
    return count


def growth(days: pd.DataFrame, first: int) -> float | None:
    """The mean logarithmic return, a year: what compounding leaves. None when the account was lost."""
    account = np.r_[float(first), days["account"].to_numpy("float64")]
    return None if (account <= 0).any() else float(np.log(account[1:] / account[:-1]).mean() * 365)


def of_the_decisions(table: pd.DataFrame) -> dict[str, Any]:
    """Sums over all decisions at which something could move."""
    took = table["universe"].sum() + table["not_known_yet"].sum()
    codes = table["code"].dropna().str.split().explode().value_counts()
    return {"decisions_that_moved": len(table), "coins_a_decision": float(table["universe"].mean()), "without_a_number": int(table["without_a_number"].sum()),
            "not_known_yet": int(table["not_known_yet"].sum()), "share_not_known_yet": float(table["not_known_yet"].sum() / took) if took else 0.0,
            **{name: int(table[name].sum()) for name in ("enter", "leave", "flip", "in_band")}, "codes": {c: int(v) for c, v in sorted(codes.items())}}
