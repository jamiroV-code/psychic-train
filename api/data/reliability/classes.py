"""Series semantic classes (spec b2, plan P10).

Each audited series is one class; every check names the classes it applies to and never touches the others. The
mapping lives on `DatasetSpec.series_classes`: the key is a column (bar frames, ETF flows, LiqTide) or a series id
(one-value feeds such as FRED).
"""
from __future__ import annotations

from typing import Literal, Mapping

SeriesClass = Literal["price_level", "stock_macro", "flow_volume", "rate_bounded", "count_social"]

SERIES_CLASSES: frozenset[str] = frozenset(
    {"price_level", "stock_macro", "flow_volume", "rate_bounded", "count_social"}
)

# Classes a 10^k unit shift is judged on (spec b3). Never volume, funding or flows.
UNIT_SHIFT_CLASSES: frozenset[str] = frozenset({"price_level", "stock_macro"})

BAR_CLASSES: tuple[tuple[str, SeriesClass], ...] = (
    ("open", "price_level"),
    ("high", "price_level"),
    ("low", "price_level"),
    ("close", "price_level"),
    ("volume", "flow_volume"),
)


def validate_series_classes(dataset_id: str, pairs: tuple[tuple[str, str], ...]) -> None:
    """Raise ValueError on an unknown class or a key given twice."""
    seen: set[str] = set()
    for key, cls in pairs:
        if cls not in SERIES_CLASSES:
            raise ValueError(f"Invalid series class {cls!r} for {dataset_id}:{key}")
        if key in seen:
            raise ValueError(f"Series key {key!r} listed twice for {dataset_id}")
        seen.add(key)


def columns_for(dataset_id: str, series_id: str | None = None) -> dict[str, SeriesClass]:
    """Column -> class mapping for one audit context.

    Without `series_id` the dataset's whole mapping (bar or table columns). With it, the class of that one series,
    keyed by `value` (the column of every one-value feed); an unknown series id gives an empty mapping, so no
    class-scoped check runs on it.
    """
    from api.data.dataset_registry import REGISTRY

    if dataset_id not in REGISTRY:
        return {}
    pairs: Mapping[str, SeriesClass] = dict(REGISTRY.get(dataset_id).series_classes)
    if series_id is None:
        return dict(pairs)
    cls = pairs.get(series_id)
    return {"value": cls} if cls is not None else {}
