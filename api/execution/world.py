"""What the exchange says at one moment, in the words of this program. Pure."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Price:
    mark: float
    oracle: float | None                                             # spot has none
    bid: float | None
    ask: float | None
    t_ms: int


@dataclass(frozen=True)
class Position:
    size: float                                                      # coins, below zero for a short
    entry: float
    isolated: bool = True


@dataclass(frozen=True)
class Resting:
    id: str
    coin: str
    buy: bool
    size: str
    trigger: str


@dataclass(frozen=True)
class Account:
    t_ms: int
    perps_usd: float                                                 # what the perpetual account is worth, open results included
    spot_usd: float                                                  # dollars in the spot pocket
    separate: bool                                                   # two balances, one for each
    positions: Mapping[str, Position] = field(default_factory=dict)
    spot: Mapping[str, float] = field(default_factory=dict)          # coins
    resting: tuple[Resting, ...] = ()                                # the stops that wait at the exchange
