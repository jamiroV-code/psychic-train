"""Prices and sizes that the exchange takes, worked out with exact decimals. Pure.

Hyperliquid: a whole price is always good; another one has at most five figures that count, and at most 6 (perpetuals) or 8 (spot) places behind the
point, less the places of the size of that coin. What opens is cut off and what reduces is rounded up: both leave less. Measured again on the practice network in Step 10."""
from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR, ROUND_UP, Decimal

FIGURES = 5
PLACES = {"perp": 6, "spot": 8}


def exact(x: float | str | Decimal) -> Decimal:
    return x if isinstance(x, Decimal) else Decimal(repr(x) if isinstance(x, float) else x)


def _step(x: Decimal, size_decimals: int, market: str) -> Decimal:
    """The distance between two good prices around `x`."""
    places = min(FIGURES - 1 - x.adjusted(), PLACES[market] - size_decimals)
    return Decimal(1).scaleb(-max(places, 0))


def _snap(x: float | Decimal, size_decimals: int, market: str, how: str) -> Decimal:
    x = exact(x)
    if not x > 0:
        raise ValueError("a price lies above zero")
    return (x / (step := _step(x, size_decimals, market))).to_integral_value(how) * step


def floor_price(x: float | Decimal, size_decimals: int, market: str = "perp") -> Decimal:
    return _snap(x, size_decimals, market, ROUND_FLOOR)


def ceil_price(x: float | Decimal, size_decimals: int, market: str = "perp") -> Decimal:
    return _snap(x, size_decimals, market, ROUND_CEILING)


def _size(x: float | Decimal, size_decimals: int) -> Decimal:
    """Without the last digits of a subtraction (0.7 - 1.0 is not quite -0.3): they would make it a whole step more or less."""
    return abs(exact(round(x, size_decimals + 9) if isinstance(x, float) else x))


def cut_size(x: float | Decimal, size_decimals: int) -> Decimal:
    return _size(x, size_decimals).quantize(Decimal(1).scaleb(-size_decimals), ROUND_DOWN)


def part_of(x: float | Decimal, held: float | Decimal, size_decimals: int) -> Decimal:
    """The size that takes `x` away from what is held: a step more rather than one too few, and never more than there is."""
    return min(_size(x, size_decimals).quantize(Decimal(1).scaleb(-size_decimals), ROUND_UP), cut_size(held, size_decimals))


def text(x: Decimal) -> str:
    """As the exchange writes it: no zeros at the end, no powers."""
    out = format(x, "f")
    return out.rstrip("0").rstrip(".") if "." in out else out
