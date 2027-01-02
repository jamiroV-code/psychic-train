"""What a replay found, in numbers (Step 5 spec (d4), Step F 1.3). Everything comes from the ledger. It describes the past of made-up
or, after Step 6, of counted looks; it is always `hypothetical` and says nothing about proof."""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from api.analytics.backtest.costs import breakeven_bps
from api.analytics.backtest.engine import Run
from api.analytics.backtest.ledger import COSTS, FUNDING, KINDS, MICRO
from api.analytics.backtest.market import DAY

LABEL = "hypothetical"
GROUPS = {"price": ("price",), "funding": FUNDING, "costs": COSTS}


def ledger(run: Run) -> pd.DataFrame:
    rows = run.account.entries
    return pd.DataFrame({"t_ms": np.array([e.t_ms for e in rows], "int64"), "leg": pd.Categorical([e.leg for e in rows]),
                         "kind": pd.Categorical([e.kind for e in rows], categories=KINDS), "micro": np.array([e.micro for e in rows], "int64")})


def by_day(rows: pd.DataFrame, start: int, days: int, first: int) -> pd.DataFrame:
    """Per UTC day what price, funding and costs did, and the account at its end. The hour that ends at midnight belongs to the
    day before it. Whole micro-dollars."""
    day = ((rows["t_ms"].to_numpy() - 1 - start) // DAY).clip(0)
    out = pd.DataFrame({"day": pd.to_datetime(start + np.arange(days) * DAY, unit="ms")})
    for name, kinds in GROUPS.items():
        part = rows["kind"].isin(kinds).to_numpy()
        total = np.zeros(days, "int64")
        np.add.at(total, day[part], rows["micro"].to_numpy()[part])
        out[name] = total
    out["account"] = first + out[list(GROUPS)].sum(axis=1).cumsum()
    return out


def gains(days: pd.DataFrame) -> np.ndarray:
    """What every day brought, in whole micro-dollars, after all costs."""
    return days[list(GROUPS)].to_numpy("int64").sum(axis=1)


def deepest_fall(account: np.ndarray) -> float:
    """The largest loss from a high, as a share of that high."""
    high = np.maximum.accumulate(account)
    return float(np.max((high - account) / high, initial=0.0))


def summary(run: Run, rows: pd.DataFrame, days: pd.DataFrame, hours: int, *, exact: bool) -> dict[str, Any]:
    """`exact`: with a fixed size per trade other costs would not have changed any trade."""
    first, totals = run.account.start, run.account.totals()
    after = first + rows.groupby("t_ms", sort=True)["micro"].sum().cumsum().to_numpy()
    month = days.groupby(days["day"].dt.to_period("M"))["account"].last()
    change = month / np.r_[first, month.to_numpy()[:-1]] - 1
    worst = None if change.empty else {"month": str(change.idxmin()), "change": float(change.min())}
    end, years, closed = run.account.booked / first, len(days) / 365.25, run.account.counts["liquidations"]
    traded = sum(abs(f.size) * f.price for f in run.fills)
    even = breakeven_bps(totals["price"], sum(totals[k] for k in FUNDING), traded)
    return {
        "account_start": first / MICRO, "account_end": run.account.booked / MICRO, "change": end - 1,
        "growth_a_year": end ** (1 / years) - 1 if end > 0 else -1.0,
        "price": totals["price"] / MICRO, "funding": sum(totals[k] for k in FUNDING) / MICRO, "costs": sum(totals[k] for k in COSTS) / MICRO,
        "kinds": {k: v / MICRO for k, v in totals.items()},
        "deepest_fall": deepest_fall(np.r_[first, after]), "worst_month": worst,
        "traded": traded, "turnover_a_year": traded / (first / MICRO) / years, "fills": len(run.fills),
        "time_in_market": run.held / hours, "average_exposure": run.exposure, "ruined": run.ruined,
        "breakeven_bps": even, "breakeven_is": "path-dependent" if closed else "exact" if exact else "first-order",
        "liquidated_on": sorted({str(pd.Timestamp(t - 1, unit="ms").date()) for t in run.account.liquidated}),
        "counts": {k: int(v) for k, v in sorted(run.account.counts.items()) if v}, "marks": sorted(run.marks),
    }
