"""What a trade costs (Step 5 spec (d1)): fees, spread, the six cost cells, breakeven."""
from __future__ import annotations

from collections.abc import Sequence
import json
import math
from pathlib import Path
from typing import NamedTuple

# The lowest tier, without discounts. Hyperliquid: read at the source on 30-12-26. Binance (contracts in USDT): the table of today for
# all years; until some day after the middle of 2022 a taker paid 0.04 percent, and that day is not known.
FEES = {("hyperliquid", "perp", "taker"): 0.00045, ("hyperliquid", "perp", "maker"): 0.00015,
        ("hyperliquid", "spot", "taker"): 0.0007, ("hyperliquid", "spot", "maker"): 0.0004,
        ("binance", "perp", "taker"): 0.0005, ("binance", "perp", "maker"): 0.0002}
IMPACT_NOTIONAL = {"BTC": 20_000.0, "ETH": 20_000.0}                 # the size for which the exchange measures the spread
IMPACT_NOTIONAL_OTHERS = 6_000.0
PRIOR_PATH = Path(__file__).with_name("spread_prior.json")
PRIOR = json.loads(PRIOR_PATH.read_text(encoding="utf-8"))
FACTOR_PATH = Path(__file__).with_name("xs_factor") / "constants.json"
FACTOR = json.loads(FACTOR_PATH.read_text(encoding="utf-8"))


class Cell(NamedTuple):
    """`times` multiplies the measured spread. A maker order is taken to fill at the reference price: it pays no spread, so
    its three cells are equal. Whether it would have been filled is not modelled. `half`: half of every order as maker, half as taker."""
    role: str
    times: float

    def fee(self, market: str = "perp", venue: str = "hyperliquid") -> float:
        if self.role == "half":
            maker = FACTOR["maker_share"]
            return (1 - maker) * FEES[venue, market, "taker"] + maker * FEES[venue, market, "maker"]
        return FEES[venue, market, self.role]

    def slip(self, spread_bps: float) -> float:
        """Half the spread, as a share of the price."""
        part = {"taker": 1.0, "half": 1 - FACTOR["maker_share"], "maker": 0.0}[self.role]
        return part * self.times * spread_bps / 2 / 10_000


CELLS = tuple(Cell(role, times) for role in ("taker", "maker") for times in (1.0, 1.5, 2.0))
FACTOR_CELLS = tuple(Cell(role, times) for role in ("taker", "half") for times in (1.0, 1.5, 2.0))
HEADLINE = CELLS[0]


def measured(kind: str) -> bool:
    """Everything that a description of this kind pays was measured. The factor has a mark of its own. A strategy book takes the table for days without a measured one, and that table is a guess
    until it is held against 30 days of contexts and frozen."""
    return FACTOR["measured"] and PRIOR["frozen"] if kind == "xs_factor" else kind != "strategy_book" or PRIOR["frozen"]


def prior_spread_bps(daily_notional: float) -> float:
    """For a day without a measured spread: a careful guess by how much a coin trades a day (mark `assumed-spread`)."""
    if not math.isfinite(daily_notional) or daily_notional < 0:
        raise ValueError("The daily notional must be a number from zero on")
    return 2 * next(row["half_spread_bps"] for row in PRIOR["table"] if daily_notional >= row["from_usd_a_day"])


def day_spread_bps(hours: Sequence[float]) -> float | None:
    """The middle value of the hours of one closed day, None without any."""
    good = sorted(v for v in hours if v is not None and math.isfinite(v))
    if not good:
        return None
    half = len(good) // 2
    return good[half] if len(good) % 2 else (good[half - 1] + good[half]) / 2


def over_impact(coin: str, notional: float) -> bool:
    """The trade is larger than the size the spread was measured for; it is counted, not calculated further."""
    return abs(notional) > IMPACT_NOTIONAL.get(coin, IMPACT_NOTIONAL_OTHERS)


def breakeven_bps(price_micro: int, funding_micro: int, traded_usd: float) -> float | None:
    """Costs of a round trip at which nothing would be left, with the fills as they are. First order: with a growing
    account other costs would also change every later size. None when nothing was traded."""
    return None if not traded_usd else 10_000 * (price_micro + funding_micro) / 1_000_000 / (traded_usd / 2)
