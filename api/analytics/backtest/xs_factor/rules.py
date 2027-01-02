"""Which versions of the factor exist. Six, and six that each leave one part of the first out. Nothing else can be asked: a free grid would find
a lucky past."""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from api.models.direction import StrictModel

MEASURE_DAYS = {"px_to_high_28d": 28}                                # the one measure without a lookback of its own


class Factor(StrictModel):
    """`size`: the most traded coins that take part. `hysteresis`: in at the highest fifth, out below the highest 30 % (short: mirrored).
    `dead_zone`: a change of weight below this is left. `skip_days`: the newest days that the return leaves out."""
    size: Literal["all", "top25", "top50"]
    measure: Literal["ret", "px_to_high_28d"]
    lookback_days: Literal[7, 14] | None
    skip_days: Literal[0, 1] | None
    lambda_carry: float
    short: Literal["q1", "none"]
    hedge: Literal["none", "btc_beta"]
    weights: Literal["inv_vol_uncapped", "inv_vol_capped"]
    rebalance: Literal["weekly_saturday", "tranches_7"]
    hysteresis: bool
    dead_zone: float = Field(ge=0)

    @model_validator(mode="after")
    def registered(self):
        if self not in _known():
            raise ValueError("Not one of the registered versions")
        return self

    @property
    def days(self) -> int:
        """How far back the measure looks."""
        return MEASURE_DAYS.get(self.measure, self.lookback_days)

    @property
    def most(self) -> float:
        """The largest weight of one coin in its leg."""
        return 0.25 if self.size == "top25" else 0.15

    @property
    def name(self) -> str:
        return next(name for name, factor in _ALL.items() if factor == self)


_M0 = dict(size="all", measure="ret", lookback_days=7, skip_days=0, lambda_carry=0.0, short="q1", hedge="none", weights="inv_vol_uncapped",
           rebalance="weekly_saturday", hysteresis=False, dead_zone=0.0)
_M1 = dict(size="top25", measure="ret", lookback_days=14, skip_days=1, lambda_carry=0.25, short="q1", hedge="none", weights="inv_vol_capped",
           rebalance="tranches_7", hysteresis=True, dead_zone=0.015)
REGISTERED = {"M0-7": _M0, "M0-14": _M0 | dict(lookback_days=14), "M1": _M1, "M1-T50": _M1 | dict(size="top50"),
              "M2": _M1 | dict(short="none", hedge="btc_beta"), "M3": _M1 | dict(measure="px_to_high_28d", lookback_days=None, skip_days=None)}
WITHOUT = {"M1-no-skip": _M1 | dict(skip_days=0), "M1-no-carry": _M1 | dict(lambda_carry=0.0), "M1-no-buffer": _M1 | dict(hysteresis=False),
           "M1-weekly": _M1 | dict(rebalance="weekly_saturday"), "M1-no-dead-zone": _M1 | dict(dead_zone=0.0), "M1-no-cap": _M1 | dict(weights="inv_vol_uncapped")}
_ALL = {name: Factor.model_construct(**fields) for name, fields in (REGISTERED | WITHOUT).items()}


def _known() -> list[Factor]:
    return list(_ALL.values())
