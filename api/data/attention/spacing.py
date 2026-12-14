"""Pure rolling-window spacing state machine (AC-4, FR-12, Pin 1)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

DAY = timedelta(hours=24)


@dataclass(frozen=True)
class SpacedPoint:
    """One rolling-window observation annotated with its spacing decision."""

    window_end: datetime
    value: float
    counted: bool
    segment: int


def counted_points(
    points: Iterable[tuple[datetime, float]],
    *,
    tolerance: timedelta = timedelta(minutes=90),
    max_gap_days: int = 3,
    reanchor_after: int = 3,
) -> list[SpacedPoint]:
    """Classify rolling observations as counted or context-only using duration gaps only."""
    out: list[SpacedPoint] = []
    anchor: datetime | None = None
    run = 0
    segment = 0
    max_gap = DAY * max_gap_days + tolerance
    half_day = timedelta(hours=12)

    for window_end, value in sorted(points, key=lambda item: item[0]):
        if anchor is None:
            segment = 1
            anchor = window_end
            run = 0
            out.append(SpacedPoint(window_end, float(value), True, segment))
            continue

        gap = window_end - anchor
        if gap > max_gap:
            segment += 1
            anchor = window_end
            run = 0
            out.append(SpacedPoint(window_end, float(value), True, segment))
            continue

        if gap < half_day:
            out.append(SpacedPoint(window_end, float(value), False, segment))
            continue

        k = int((gap + half_day) // DAY)
        if 1 <= k <= max_gap_days and abs(gap - DAY * k) <= tolerance:
            anchor = window_end
            run = 0
            out.append(SpacedPoint(window_end, float(value), True, segment))
            continue

        run += 1
        if run >= reanchor_after:
            anchor = window_end
            run = 0
            out.append(SpacedPoint(window_end, float(value), True, segment))
        else:
            out.append(SpacedPoint(window_end, float(value), False, segment))

    return out


def latest_segment(points: Sequence[SpacedPoint]) -> list[SpacedPoint]:
    """Return the counted points belonging to the newest contiguous segment."""
    if not points:
        return []
    last_seg = points[-1].segment
    return [p for p in points if p.segment == last_seg and p.counted]
