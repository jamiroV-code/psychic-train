"""Read-only Perp series assembly, validation and marker inputs (RFC-002/S2)."""
from __future__ import annotations

import datetime as dt
import math
import re
import threading
from dataclasses import dataclass, field
from typing import Iterable

import pandas as pd

from api.analytics.chart_health import chart_health_for_status
from api.analytics.perp import markers, reduce, volatility
from api.data import ccxt_adapter
from api.data.perp import daily_store, hl_snapshot, snapshot_scan
from api.data.perp.paths import DAILY_SERIES, EVENT_SERIES, SYMBOLS
from api.models.perp import PerpMarkersResponse, PerpPoint, PerpSeries, PerpSeriesResponse

UTC = dt.timezone.utc
MAX_RANGE_DAYS = 5_000
MAX_SERIES_POINTS = 85_000


class ScanBusyError(Exception):
    """Both bounded S2 scan slots are currently occupied."""


_SCAN_PERMITS = threading.BoundedSemaphore(2)

SERIES_REGISTRY: tuple[tuple[str, str], ...] = (
    ("CCXT", "price"),
    ("Derived", "rv10"), ("Derived", "atr14"), ("Derived", "day_range"),
    ("Derived", "vol_ratio_10_30"), ("Derived", "dist_30d_high"),
    ("Binance", "funding"), ("Binance", "premium"),
    ("Binance", "open_interest"), ("Binance", "long_short_accounts"),
    ("Bybit", "funding"), ("Bybit", "open_interest"),
    ("Hyperliquid", "funding"), ("Hyperliquid", "hl_open_interest"),
    ("Hyperliquid", "hl_premium"), ("Hyperliquid", "hl_impact_spread"),
    ("Hyperliquid", "hl_funding_snapshot"),
)
_SERIES_SET = frozenset(SERIES_REGISTRY)
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
_STALE_AFTER_DAYS = {
    ("CCXT", "price"): 3,
    ("Derived", "rv10"): 3, ("Derived", "atr14"): 3, ("Derived", "day_range"): 3,
    ("Derived", "vol_ratio_10_30"): 3, ("Derived", "dist_30d_high"): 3,
    ("Binance", "funding"): 3, ("Binance", "premium"): 14,
    ("Binance", "open_interest"): 3, ("Binance", "long_short_accounts"): 3,
    ("Bybit", "funding"): 3, ("Bybit", "open_interest"): 3,
    ("Hyperliquid", "funding"): 3, ("Hyperliquid", "hl_open_interest"): 2,
    ("Hyperliquid", "hl_premium"): 2, ("Hyperliquid", "hl_impact_spread"): 2,
    ("Hyperliquid", "hl_funding_snapshot"): 2,
}
_LABELS = {
    ("CCXT", "price"): "Daily close",
    ("Derived", "rv10"): "10-day realised volatility (annualised)",
    ("Derived", "atr14"): "ATR14 / close (%)",
    ("Derived", "day_range"): "Daily range (%)",
    ("Derived", "vol_ratio_10_30"): "RV10 / RV30",
    ("Derived", "dist_30d_high"): "Distance from 30-day high (%)",
    ("Binance", "funding"): "Funding",
    ("Binance", "premium"): "Premium-index kline close",
    ("Binance", "open_interest"): "Open interest",
    ("Binance", "long_short_accounts"): "Long/short accounts",
    ("Bybit", "funding"): "Funding",
    ("Bybit", "open_interest"): "Open interest",
    ("Hyperliquid", "funding"): "Funding",
    ("Hyperliquid", "hl_open_interest"): "Open interest snapshot",
    ("Hyperliquid", "hl_premium"): "Premium snapshot",
    ("Hyperliquid", "hl_impact_spread"): "Impact-price spread (bps)",
    ("Hyperliquid", "hl_funding_snapshot"): "Funding snapshot",
}
_UNITS = {
    ("CCXT", "price"): "USDC",
    ("Derived", "rv10"): "annualized fraction",
    ("Derived", "atr14"): "%",
    ("Derived", "day_range"): "%",
    ("Derived", "vol_ratio_10_30"): "ratio",
    ("Derived", "dist_30d_high"): "%",
    ("Binance", "funding"): "rate",
    ("Binance", "premium"): "index",
    ("Binance", "open_interest"): "base-asset units",
    ("Binance", "long_short_accounts"): "ratio",
    ("Bybit", "funding"): "rate",
    ("Bybit", "open_interest"): "base-asset units",
    ("Hyperliquid", "funding"): "rate",
    ("Hyperliquid", "hl_open_interest"): "base-asset units",
    ("Hyperliquid", "hl_premium"): "rate",
    ("Hyperliquid", "hl_impact_spread"): "bps",
    ("Hyperliquid", "hl_funding_snapshot"): "rate",
}
_DERIVED_SERIES = frozenset({
    ("Derived", "rv10"), ("Derived", "atr14"), ("Derived", "day_range"),
    ("Derived", "vol_ratio_10_30"), ("Derived", "dist_30d_high"),
    ("Hyperliquid", "hl_impact_spread"),
})
_SNAPSHOT_FIELDS = {
    "hl_open_interest": "openInterest",
    "hl_premium": "premium",
    "hl_funding_snapshot": "funding",
}
_SOURCE_LABELS = {
    ("Binance", "funding"): "binance:fapi/v1/fundingRate",
    ("Binance", "premium"): "binance:premiumIndexKlines",
    ("Binance", "open_interest"): "binance:metrics.sum_open_interest",
    ("Binance", "long_short_accounts"): "binance:metrics.count_long_short_ratio",
    ("Bybit", "funding"): "bybit:v5/market/funding/history",
    ("Bybit", "open_interest"): "bybit:v5/market/open-interest",
    ("Hyperliquid", "funding"): "hyperliquid:fundingHistory",
}


@dataclass(frozen=True)
class _Point:
    value: float | None
    reason: str | None = None
    as_of: dt.datetime | None = None
    origin: str | None = None
    source: str | None = None
    derived: bool = False


@dataclass
class _Loaded:
    points: dict[dt.date, _Point] = field(default_factory=dict)
    evidence_dates: set[dt.date] = field(default_factory=set)
    stale_after_days: int = 3
    source: str | None = None
    status_hint: str | None = None
    reason: str | None = None
    started_from: dt.date | None = None
    first_evidence: dt.date | None = None
    last_evidence: dt.date | None = None
    first_non_null: dt.date | None = None
    forward_from: dt.date | None = None
    summary_complete: bool = False
@dataclass(frozen=True)
class _PriceBundle:
    price: _Loaded
    bars: dict[dt.date, volatility.Bar]
    derived: dict[str, dict[dt.date, reduce.DayValue]]


def utc_now() -> dt.datetime:
    return dt.datetime.now(UTC)


def _format_time(when: dt.datetime | None, *, fixed_six: bool = False) -> str | None:
    if when is None:
        return None
    if fixed_six:
        return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return daily_store.format_utc(when)


def _day_close(day: dt.date) -> dt.datetime:
    return daily_store.day_close(day)


def _parse_date(value: str) -> dt.date:
    if not isinstance(value, str) or _DATE.fullmatch(value) is None:
        raise ValueError("dates must use strict YYYY-MM-DD format")
    try:
        day = dt.date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("invalid calendar date") from exc
    if day.isoformat() != value:
        raise ValueError("invalid calendar date")
    return day


def _validate_identity(symbol: str, venue: str, series_id: str) -> None:
    if symbol not in SYMBOLS or (venue, series_id) not in _SERIES_SET:
        raise ValueError("unknown symbol or venue-qualified series")


def _validated_range(
    symbol: str,
    start: str | None,
    end: str | None,
    now: dt.datetime | None = None,
) -> tuple[dt.datetime, dt.date, dt.date]:
    if symbol not in SYMBOLS:
        raise ValueError("symbol must be BTC or ETH")
    if (start is None) != (end is None):
        raise ValueError("start and end must be supplied together")
    current = utc_now() if now is None else now
    if current.tzinfo is None:
        raise ValueError("current time must be timezone-aware")
    current = current.astimezone(UTC)
    closed_through = current.date() - dt.timedelta(days=1)
    if start is None:
        last = closed_through
        first = last - dt.timedelta(days=364)
    else:
        assert end is not None
        first, last = _parse_date(start), _parse_date(end)
    if first > last:
        raise ValueError("start must be on or before end")
    if first < dt.date(2000, 1, 1) or last > dt.date(2200, 12, 31):
        raise ValueError("requested dates are outside the supported history range")
    if last > closed_through or closed_through > dt.date(2200, 12, 31):
        raise ValueError("end must be a closed supported UTC date")
    count = (last - first).days + 1
    if count > MAX_RANGE_DAYS or count * len(SERIES_REGISTRY) > MAX_SERIES_POINTS:
        raise ValueError("requested range exceeds the series point limit")
    return current, first, last


def _numeric(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _valid_ohlc(open_: float | None, high: float | None, low: float | None, close: float | None) -> bool:
    values = (open_, high, low, close)
    if any(value is None or not 1e-100 <= value <= 1e100 for value in values):
        return False
    assert high is not None and low is not None and open_ is not None and close is not None
    return low <= min(open_, close) <= max(open_, close) <= high


def _price_bundle(symbol: str, closed_through: dt.date) -> _PriceBundle:
    with ccxt_adapter.cached_reads_only(enqueue_refresh=False):
        result = ccxt_adapter.fetch_ohlcv(symbol, "1d")
    fallback_source = result.source or "hyperliquid:ccxt-ohlcv"
    loaded = _Loaded(
        stale_after_days=_STALE_AFTER_DAYS[("CCXT", "price")],
        source=fallback_source,
        status_hint="stale" if result.status == "stale" else None,
        reason="cache-unavailable" if result.status in {"unavailable", "bad_symbol"} else None,
    )
    bar_rows: list[tuple[dt.datetime, float, float, float]] = []
    source_ranges: dict[str, tuple[dt.date, dt.date]] = {}
    if not result.df.empty:
        for row in result.df.itertuples(index=False):
            try:
                stamp = row.timestamp.to_pydatetime() if hasattr(row.timestamp, "to_pydatetime") else row.timestamp
                if not isinstance(stamp, dt.datetime) or stamp.tzinfo is None:
                    continue
                stamp = stamp.astimezone(UTC)
                day = stamp.date()
                if day > closed_through:
                    continue
                row_source = getattr(row, "source", None)
                point_source = row_source if isinstance(row_source, str) and row_source else fallback_source
                date_range = source_ranges.get(point_source)
                source_ranges[point_source] = (
                    (day, day) if date_range is None
                    else (min(date_range[0], day), max(date_range[1], day))
                )
                open_ = _numeric(getattr(row, "open", None))
                high, low, close = (
                    _numeric(getattr(row, name, None)) for name in ("high", "low", "close")
                )
                if not _valid_ohlc(open_, high, low, close):
                    loaded.points[day] = _Point(
                        None, "input-gap", as_of=_day_close(day), source=point_source,
                    )
                    loaded.evidence_dates.add(day)
                    continue
                assert high is not None and low is not None and close is not None
                loaded.points[day] = _Point(
                    close, as_of=_day_close(day), origin="cache", source=point_source,
                )
                loaded.evidence_dates.add(day)
                bar_rows.append((stamp, high, low, close))
            except (AttributeError, TypeError, ValueError):
                continue
    if len(source_ranges) == 1:
        loaded.source = next(iter(source_ranges))
    elif len(source_ranges) > 1:
        loaded.source = "; ".join(
            f"{name} ({first.isoformat()} to {last.isoformat()})"
            for name, (first, last) in sorted(source_ranges.items())
        )
    bars = volatility.closed_bars(bar_rows, closed_through + dt.timedelta(days=1))
    return _PriceBundle(loaded, bars, volatility.derive(bars))


def _daily_loaded(venue: str, symbol: str, series_id: str, now: dt.datetime) -> _Loaded:
    read = daily_store.read_daily(venue, symbol, series_id, now)
    integrity_problems = {
        daily_store.PROBLEM_MALFORMED_DAILY,
        daily_store.textlog.PROBLEM_TORN_LINE,
        daily_store.textlog.PROBLEM_READ_DENIED,
    }
    if read.invalid_rows or any(problem in integrity_problems for problem in read.problems):
        raise daily_store.StoreIntegrityError("daily-integrity")
    loaded = _Loaded(
        stale_after_days=_STALE_AFTER_DAYS[(venue, series_id)],
        source=_SOURCE_LABELS[(venue, series_id)],
        reason="store-data-problem" if read.problems else None,
    )
    for day, row in read.rows.items():
        loaded.points[day] = _Point(
            _numeric(row.value), as_of=row.as_of, origin=row.origin, source=loaded.source,
        )
        loaded.evidence_dates.add(day)
    for day in read.conflicts:
        if day not in read.rows:
            loaded.points[day] = _Point(None, "conflicting-source-rows", source=loaded.source)
            loaded.evidence_dates.add(day)
    return loaded


def _funding_loaded(venue: str, symbol: str) -> _Loaded:
    read = daily_store.read_events(venue, symbol)
    integrity_problems = {
        daily_store.PROBLEM_MALFORMED_EVENT,
        daily_store.textlog.PROBLEM_TORN_LINE,
        daily_store.textlog.PROBLEM_READ_DENIED,
    }
    if any(problem in integrity_problems for problem in read.problems):
        raise daily_store.StoreIntegrityError("event-integrity")
    reduced = reduce.funding_daily(read.events, reduce.EXPECTED_PER_DAY[venue])
    loaded = _Loaded(
        stale_after_days=_STALE_AFTER_DAYS[(venue, "funding")],
        source=_SOURCE_LABELS[(venue, "funding")],
        reason="store-data-problem" if read.problems or reduced.problems else None,
    )
    for event in read.events:
        loaded.evidence_dates.add(reduce.event_day(event.time))
    for day, value in reduced.days.items():
        loaded.points[day] = _Point(
            value.value, value.reason, value.as_of, value.origin, loaded.source,
        )
    return loaded


def _scan_snapshots(
    symbol: str, closed_through: dt.date, start: dt.date, end: dt.date,
) -> snapshot_scan.ScanResult:
    if not _SCAN_PERMITS.acquire(blocking=False):
        raise ScanBusyError("snapshot scan capacity is occupied")
    try:
        return snapshot_scan.scan_snapshots(symbol, closed_through, start, end)
    finally:
        _SCAN_PERMITS.release()


def _snapshot_loaded(
    symbol: str, series_id: str, scan_result: snapshot_scan.ScanResult,
) -> _Loaded:
    summary = scan_result.series[series_id]
    loaded = _Loaded(
        stale_after_days=_STALE_AFTER_DAYS[("Hyperliquid", series_id)],
        source="hyperliquid:metaAndAssetCtxs",
        first_evidence=summary.first_evidence,
        last_evidence=summary.last_evidence,
        first_non_null=summary.first_non_null,
        forward_from=summary.forward_from,
        summary_complete=True,
    )
    for day, point in summary.points.items():
        loaded.evidence_dates.add(day)
        loaded.points[day] = _Point(
            point.value, None if point.value is not None else "input-gap",
            point.as_of_utc, point.origin, point.source,
            series_id == "hl_impact_spread",
        )
    for point in (summary.latest_evidence, summary.latest):
        if point is not None:
            loaded.evidence_dates.add(point.date)
            loaded.points[point.date] = _Point(
                point.value, None if point.value is not None else "input-gap",
                point.as_of_utc, point.origin, point.source,
                series_id == "hl_impact_spread",
            )
    if loaded.first_evidence is not None:
        loaded.evidence_dates.add(loaded.first_evidence)
    if loaded.last_evidence is not None:
        loaded.evidence_dates.add(loaded.last_evidence)
    return loaded


def _load_one(
    symbol: str,
    venue: str,
    series_id: str,
    now: dt.datetime,
    closed_through: dt.date,
    price_bundle: _PriceBundle | None = None,
    snapshot_result: snapshot_scan.ScanResult | None = None,
) -> _Loaded:
    _validate_identity(symbol, venue, series_id)
    if venue == "CCXT":
        assert price_bundle is not None
        return price_bundle.price
    if venue == "Derived":
        assert price_bundle is not None
        source = price_bundle.price
        loaded = _Loaded(
            stale_after_days=_STALE_AFTER_DAYS[(venue, series_id)],
            source="derived:ccxt:ohlcv",
            status_hint=source.status_hint,
            reason=source.reason,
            evidence_dates=set(source.evidence_dates),
            started_from=min(price_bundle.derived[series_id], default=None),
        )
        days = price_bundle.derived[series_id]
        for day, value in days.items():
            source_point = source.points.get(day)
            invalid_input = (
                value.value is None
                and value.reason == "input-gap"
                and source_point is not None
                and source_point.reason == "input-gap"
            )
            loaded.points[day] = _Point(
                value.value, value.reason,
                source_point.as_of if invalid_input else _day_close(day),
                "derived",
                source_point.source if invalid_input else loaded.source,
                True,
            )
        return loaded
    if (venue, series_id) in EVENT_SERIES:
        return _funding_loaded(venue, symbol)
    if (venue, series_id) in DAILY_SERIES:
        return _daily_loaded(venue, symbol, series_id, now)
    if snapshot_result is None:
        snapshot_result = _scan_snapshots(
            symbol, closed_through, dt.date(2000, 1, 1), closed_through,
        )
    return _snapshot_loaded(symbol, series_id, snapshot_result)


def _status(loaded: _Loaded, closed_through: dt.date) -> tuple[str, str | None, dt.date | None]:
    latest = loaded.last_evidence
    if latest is None or latest > closed_through:
        latest = max((day for day in loaded.evidence_dates if day <= closed_through), default=None)
    if latest is None:
        return "unavailable", loaded.reason or "source-not-collected", None
    if loaded.status_hint == "stale" or latest < closed_through - dt.timedelta(days=loaded.stale_after_days):
        return "stale", "source-data-is-stale", latest
    return "ok", loaded.reason, latest


def _make_series(
    venue: str,
    series_id: str,
    loaded: _Loaded,
    grid: list[dt.date],
    closed_through: dt.date,
    display_only: bool,
) -> PerpSeries:
    status, reason, latest = _status(loaded, closed_through)
    first_evidence = loaded.first_evidence
    if first_evidence is None:
        first_evidence = min(
            (day for day in loaded.evidence_dates if day <= closed_through), default=None,
        )
    last_evidence = loaded.last_evidence
    if last_evidence is None:
        last_evidence = max(
            (day for day in loaded.evidence_dates if day <= closed_through), default=None,
        )
    first_day = loaded.started_from if venue == "Derived" else first_evidence
    derived_series = (venue, series_id) in _DERIVED_SERIES
    points: list[PerpPoint] = []
    previous_missing = False
    for day in grid:
        point = loaded.points.get(day)
        history_started = bool(loaded.evidence_dates) or first_day is not None
        if (
            point is None
            or day > closed_through
            or (point.value is None and (first_day is None or day < first_day))
        ):
            if not history_started:
                reason_for_day = "no-data"
                missing = True
            elif first_day is None or day < first_day:
                reason_for_day = "not-started"
                missing = False
            elif venue == "Derived" and (last_evidence is None or day <= last_evidence):
                reason_for_day = "input-gap"
                missing = True
            elif (
                last_evidence is not None
                and day > last_evidence
                and (closed_through - last_evidence).days <= loaded.stale_after_days
            ):
                reason_for_day = "awaiting-collection"
                missing = False
            else:
                reason_for_day = "no-data"
                missing = True
            value = None
            as_of = None
            origin = None
            source = None
            derived = derived_series
        else:
            value = point.value
            if value is None:
                reason_for_day = point.reason or ("input-gap" if point.derived else "no-data")
                missing = reason_for_day not in {"not-started", "awaiting-collection"}
                origin = None
            else:
                reason_for_day = None
                missing = False
                origin = point.origin
            as_of = point.as_of
            source = point.source or loaded.source
            derived = point.derived
        gap_before = value is not None and previous_missing
        points.append(PerpPoint(
            date=day.isoformat(), value=value, missing=missing, reason=reason_for_day,
            gap_before=gap_before, as_of_utc=_format_time(
                as_of, fixed_six=loaded.source == "hyperliquid:metaAndAssetCtxs",
            ), origin=origin,
            source=source, derived=derived,
        ))
        previous_missing = missing

    backfill_from = min(
        (
            day for day, point in loaded.points.items()
            if day <= closed_through and point.value is not None and point.origin == "backfill"
        ),
        default=None,
    )
    latest_present = max(
        (day for day, point in loaded.points.items() if day <= closed_through and point.value is not None),
        default=None,
    )
    latest_point = loaded.points.get(latest_present) if latest_present is not None else None
    forward_from = loaded.forward_from if loaded.summary_complete else None
    if not loaded.summary_complete and latest_point is not None and latest_point.origin == "forward":
        forward_from = latest_present
        cursor = latest_present
        while True:
            previous_day = cursor - dt.timedelta(days=1)
            previous_point = loaded.points.get(previous_day)
            if (
                previous_point is None
                or previous_point.value is None
                or previous_point.origin != "forward"
            ):
                break
            forward_from = previous_day
            cursor = previous_day
    as_of = (
        _format_time(
            latest_point.as_of,
            fixed_six=loaded.source == "hyperliquid:metaAndAssetCtxs",
        )
        if latest_point is not None else None
    )
    series_source = (latest_point.source or loaded.source) if latest_point is not None else None
    last_closed = latest_present.isoformat() if latest_present else None
    return PerpSeries(
        id=series_id, venue=venue, label=_LABELS[(venue, series_id)],
        unit=_UNITS[(venue, series_id)], derived=derived_series,
        display_only=display_only, status=status, reason=reason,
        source=series_source,
        as_of_utc=as_of, last_closed_date=last_closed,
        staleness_limit_days=loaded.stale_after_days,
        backfill_from=backfill_from.isoformat() if backfill_from else None,
        forward_from=forward_from.isoformat() if forward_from else None,
        points=points,
        chart_health=chart_health_for_status(
            status,
            source=series_source or loaded.source,
            as_of=last_closed,
            fetched_at=as_of,
            reason=reason,
            dataset_id="perp_positioning",
        ),
    )


def build_series_response(
    symbol: str,
    start: str | None = None,
    end: str | None = None,
) -> PerpSeriesResponse:
    """Validate the entire request before any cache or store path is read."""
    now, first, last = _validated_range(symbol, start, end)
    closed_through = now.date() - dt.timedelta(days=1)
    grid = [first + dt.timedelta(days=offset) for offset in range((last - first).days + 1)]
    snapshot_result = _scan_snapshots(symbol, closed_through, first, last)
    price_bundle = _price_bundle(symbol, closed_through)
    loaded_series = [
        _load_one(symbol, venue, series_id, now, closed_through, price_bundle, snapshot_result)
        for venue, series_id in SERIES_REGISTRY
    ]
    output = [
        _make_series(
            venue, series_id, loaded, grid, closed_through, display_only=symbol == "ETH",
        )
        for (venue, series_id), loaded in zip(SERIES_REGISTRY, loaded_series, strict=True)
    ]
    first_values = [
        loaded.first_non_null
        if loaded.first_non_null is not None
        else min((day for day, point in loaded.points.items() if point.value is not None), default=None)
        for loaded in loaded_series
    ]
    history_from = min((day for day in first_values if day is not None), default=None)
    server_iso = daily_store.format_utc(now)
    if not output or all(s.status == "unavailable" for s in output):
        agg_status = "unavailable"
    elif any(s.status != "ok" for s in output):
        agg_status = "warning"
    else:
        agg_status = "ok"
    return PerpSeriesResponse(
        server_time=server_iso, symbol=symbol, display_only=symbol == "ETH",
        closed_through=closed_through.isoformat(),
        history_from=history_from.isoformat() if history_from else None,
        grid_dates=[day.isoformat() for day in grid], series=output,
        chart_health=chart_health_for_status(
            agg_status,
            source="perp_positioning",
            as_of=closed_through.isoformat(),
            fetched_at=server_iso,
            dataset_id="perp_positioning",
        ),
    )


def build_markers_response(
    symbol: str,
    venue: str,
    series_id: str,
    rule: str,
    start: str | None = None,
    end: str | None = None,
) -> PerpMarkersResponse:
    now, first, last = _validated_range(symbol, start, end)
    _validate_identity(symbol, venue, series_id)
    if rule not in markers.RULES:
        raise ValueError("unknown marker rule")
    closed_through = now.date() - dt.timedelta(days=1)
    price_bundle = _price_bundle(symbol, closed_through) if venue in {"CCXT", "Derived"} else None
    loaded = _load_one(symbol, venue, series_id, now, closed_through, price_bundle)
    values = {day: point.value for day, point in loaded.points.items() if point.value is not None}
    result = markers.compute(values, rule)
    marked = [day.isoformat() for day in result.dates if first <= day <= last]
    sufficient = result.insufficient_before
    if sufficient is not None and sufficient < first:
        sufficient = first
    if sufficient is not None and sufficient > last:
        sufficient = None
    return PerpMarkersResponse(
        series_id=series_id, venue=venue, rule=rule, window_days=markers.WINDOW_DAYS,
        min_present=markers.MIN_PRESENT, threshold=markers.THRESHOLDS[rule], dates=marked,
        insufficient_before=sufficient.isoformat() if sufficient else None,
    )


def closed_daily_frame(
    symbol: str,
    series_refs: Iterable[tuple[str, str]],
    end_day: dt.date | None = None,
) -> pd.DataFrame:
    """Full closed-day frame with venue-qualified `(venue, series_id)` columns."""
    refs = tuple(series_refs)
    if symbol not in SYMBOLS:
        raise ValueError("symbol must be BTC or ETH")
    if any(not isinstance(ref, tuple) or len(ref) != 2 for ref in refs):
        raise ValueError("series references must be (venue, series_id) pairs")
    for venue, series_id in refs:
        _validate_identity(symbol, venue, series_id)
    now = utc_now()
    closed_through = now.date() - dt.timedelta(days=1)
    end = closed_through if end_day is None else end_day
    if end > closed_through:
        raise ValueError("end_day must be closed")
    price_bundle = _price_bundle(symbol, closed_through) if any(v in {"CCXT", "Derived"} for v, _ in refs) else None
    loaded = [_load_one(symbol, venue, sid, now, closed_through, price_bundle) for venue, sid in refs]
    all_days = [day for item in loaded for day in item.evidence_dates]
    first = min(all_days, default=end)
    grid = [first + dt.timedelta(days=i) for i in range(max(0, (end - first).days + 1))]
    columns = {
        (venue, sid): [item.points.get(day).value if day in item.points else float("nan") for day in grid]
        for (venue, sid), item in zip(refs, loaded)
    }
    index = pd.DatetimeIndex([pd.Timestamp(day, tz="UTC") for day in grid], name="date")
    frame = pd.DataFrame(columns, index=index)
    frame.columns = pd.MultiIndex.from_tuples(refs, names=("venue", "series_id"))
    return frame
