"""The slow mix (Step 6 plan, D1): the yardstick a strategy is held against. It holds on every day the average of what the strategy held on all
days before that day, from the start of the history, in the same coins and with the same costs.

It may look at nothing later: a mix made of the tested days themselves knows how those days ended, and then a strategy that bets against the trend
without any skill passes 18 times in 100 at a line of 10."""
from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np

from api.analytics.backtest.market import DAY

HOURS = 24


class Positions:
    """What a replay held, per coin and UTC day, as a part of the money: long minus short, all strategies together. It is the `watch` of a run.
    `reference`: the fixed size in dollars; None when the size moves along with the account."""

    def __init__(self, start: int, days: int, reference: float | None) -> None:
        self.start, self.days, self.reference = start, days, reference
        self.held: dict[str, np.ndarray] = {}

    def __call__(self, t: int, book: Mapping[str, float], account: float) -> None:
        money, day = account if self.reference is None else self.reference, (t - self.start) // DAY
        if money > 0:
            for leg, usd in book.items():
                self.held.setdefault(leg.split("/")[-1], np.zeros(self.days))[day] += usd / money / HOURS

    def average(self) -> dict[str, float]:
        """Over the whole period: the constant mix, which describes and decides nothing."""
        return {coin: float(held.sum() / self.days) for coin, held in sorted(self.held.items())}

    def before(self, moments: Sequence[int]) -> list[dict[str, float]]:
        """For every decision the average of the days before its own day; on the first day nothing is known."""
        at = (np.asarray(moments, "int64") - self.start) // DAY
        sums = {coin: np.r_[0.0, np.cumsum(held)] for coin, held in sorted(self.held.items())}
        return [{coin: float(total[d] / d) if d else 0.0 for coin, total in sums.items()} for d in at.tolist()]
