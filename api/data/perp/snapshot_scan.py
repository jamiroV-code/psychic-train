"""Strict bounded reader for RFC-002 S2 Hyperliquid snapshot history."""
from __future__ import annotations

import datetime as dt
import email.utils
import json
import math
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from api.analytics.perp import volatility
from api.data.perp.paths import hl_snapshot_path, perp_root
from api.data.perp.securefs import PathIntegrityError, open_file

UTC = dt.timezone.utc
MAX_RAW_BYTES = 256 * 1024 * 1024
MAX_RECORDS = 250_000
MAX_PHYSICAL_RECORD_BYTES = 131_072
MAX_CANDIDATE_MONTHS = 2_413
MAX_CLOSE_DATES_PER_MONTH = 32
CLOSE_WINDOW_MINUTES = 60
_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{6})?Z\Z")
_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")
_HTTP_DATE = re.compile(r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun), [0-9]{2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) [0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2} GMT\Z")
_SERIES_FIELDS = {
    "hl_open_interest": "openInterest",
    "hl_premium": "premium",
    "hl_funding_snapshot": "funding",
    "hl_impact_spread": "impactPxs",
}


class StoreIntegrityError(Exception):
    """An S2 snapshot store failed strict validation or a hard resource cap."""


@dataclass(frozen=True)
class SnapshotPoint:
    date: dt.date
    value: float | None
    as_of_utc: dt.datetime
    source: str = "hyperliquid:metaAndAssetCtxs"
    origin: str = "derived"


@dataclass
class ScanSeries:
    points: dict[dt.date, SnapshotPoint] = field(default_factory=dict)
    first_non_null: dt.date | None = None
    latest: SnapshotPoint | None = None
    latest_evidence: SnapshotPoint | None = None
    first_evidence: dt.date | None = None
    last_evidence: dt.date | None = None
    forward_from: dt.date | None = None

@dataclass
class ScanResult:
    series: dict[str, ScanSeries]
    projected_days: int


@dataclass(frozen=True)
class _Candidate:
    instant: dt.datetime
    physical_line: int
    values: dict[str, float | None]


def candidate_months(closed_through: dt.date) -> list[str]:
    """Months from the supported history floor through the close-midnight lookahead."""
    if closed_through < dt.date(2000, 1, 1) or closed_through > dt.date(2200, 12, 31):
        raise StoreIntegrityError("snapshot-horizon")
    last = closed_through + dt.timedelta(days=1)
    count = (last.year - 2000) * 12 + last.month
    if count > MAX_CANDIDATE_MONTHS:
        raise StoreIntegrityError("snapshot-month-limit")
    return [f"{year:04d}-{month:02d}" for year in range(2000, last.year + 1)
            for month in range(1, 13)
            if (year > 2000 or month >= 1) and (year, month) <= (last.year, last.month)]


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise StoreIntegrityError("snapshot-duplicate-key")
        value[key] = item
    return value


def _reject_constant(_value: str) -> None:
    raise StoreIntegrityError("snapshot-json-constant")


def _depth(value: Any, level: int = 1) -> None:
    if isinstance(value, dict):
        if level > 64:
            raise StoreIntegrityError("snapshot-json-depth")
        for item in value.values():
            _depth(item, level + 1)
    elif isinstance(value, list):
        if level > 64:
            raise StoreIntegrityError("snapshot-json-depth")
        for item in value:
            _depth(item, level + 1)

def _timestamp(value: object) -> dt.datetime:
    if not isinstance(value, str) or _STAMP.fullmatch(value) is None:
        raise StoreIntegrityError("snapshot-timestamp")
    try:
        if len(value) == 20:
            parsed = dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        else:
            parsed = dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError as exc:
        raise StoreIntegrityError("snapshot-timestamp") from exc
    return parsed.replace(tzinfo=UTC)


def _server_date(value: object) -> None:
    if not isinstance(value, str) or _HTTP_DATE.fullmatch(value) is None:
        raise StoreIntegrityError("snapshot-server-date")
    try:
        parsed = email.utils.parsedate_to_datetime(value)
        if parsed.tzinfo is None or parsed.utcoffset() != dt.timedelta(0):
            raise ValueError
        if email.utils.format_datetime(parsed, usegmt=True) != value:
            raise ValueError
    except (TypeError, ValueError, OverflowError) as exc:
        raise StoreIntegrityError("snapshot-server-date") from exc


def _decimal(value: object, *, positive: bool) -> float | None:
    if not isinstance(value, str) or len(value) > 128 or not value.isascii() or _DECIMAL.fullmatch(value) is None:
        return None
    try:
        number = Decimal(value)
        exponent_match = re.search(r"[eE]([+-]?\d+)\Z", value)
        exponent = int(exponent_match.group(1)) if exponent_match else 0
    except (InvalidOperation, ValueError, OverflowError):
        return None
    if not number.is_finite() or abs(exponent) > 100:
        return None
    if number != 0 and not (Decimal("1e-100") <= abs(number) <= Decimal("1e100")):
        return None
    if positive and number <= 0:
        return None
    result = float(number)
    return result if math.isfinite(result) else None


def _validate_envelope(raw: bytes, coin: str, month: str) -> tuple[dt.datetime, dict[str, float | None]]:
    try:
        row = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_reject_constant)
        _depth(row)
    except StoreIntegrityError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError, TypeError) as exc:
        raise StoreIntegrityError("snapshot-json") from exc
    if not isinstance(row, dict):
        raise StoreIntegrityError("snapshot-envelope")
    if set(row) not in ({"v", "collected_at_utc", "coin", "source", "ctx"},
                        {"v", "collected_at_utc", "coin", "source", "ctx", "server_date"}):
        raise StoreIntegrityError("snapshot-envelope")
    if type(row.get("v")) is not int or row["v"] != 1:
        raise StoreIntegrityError("snapshot-envelope")
    if row.get("coin") != coin or row.get("source") != "hyperliquid:metaAndAssetCtxs":
        raise StoreIntegrityError("snapshot-envelope")
    instant = _timestamp(row.get("collected_at_utc"))
    if instant.strftime("%Y-%m") != month:
        raise StoreIntegrityError("snapshot-month-mismatch")
    if "server_date" in row:
        _server_date(row["server_date"])
    context = row.get("ctx")
    if not isinstance(context, dict):
        raise StoreIntegrityError("snapshot-context")
    values: dict[str, float | None] = {}
    for series_id, key in _SERIES_FIELDS.items():
        item = context.get(key)
        if series_id == "hl_impact_spread":
            if isinstance(item, list) and len(item) == 2:
                prices = [_decimal(price, positive=True) for price in item]
                values[series_id] = (
                    volatility.impact_price_spread(item) if all(price is not None for price in prices) else None
                )
            else:
                values[series_id] = None
        else:
            values[series_id] = _decimal(item, positive=series_id == "hl_open_interest")
    return instant, values


def _month_last(year: int, month: int) -> dt.date:
    if month == 12:
        return dt.date(year, 12, 31)
    return dt.date(year, month + 1, 1) - dt.timedelta(days=1)


def scan_snapshots(coin: str, closed_through: dt.date, start: dt.date, end: dt.date) -> ScanResult:
    """Validate each bounded physical record; retain only summaries and requested projection."""
    if coin not in {"BTC", "ETH"} or start > end or start.year < 2000 or end > closed_through:
        raise StoreIntegrityError("snapshot-query")
    months = candidate_months(closed_through)
    first_projected = max(dt.date(2000, 1, 1), start - dt.timedelta(days=30))
    projected_days = (end - first_projected).days + 1
    summaries = {series_id: ScanSeries() for series_id in _SERIES_FIELDS}
    forward_start: dict[str, dt.date | None] = {key: None for key in _SERIES_FIELDS}
    previous_day: dict[str, dt.date | None] = {key: None for key in _SERIES_FIELDS}
    total_bytes = 0
    total_records = 0
    physical_line = 0
    pending_day: dt.date | None = None
    pending: _Candidate | None = None
    projection_start = first_projected

    def merge(left: _Candidate | None, right: _Candidate | None) -> _Candidate | None:
        if right is None:
            return left
        if left is None or (right.instant, right.physical_line) >= (left.instant, left.physical_line):
            return right
        return left

    def process(day: dt.date, candidate: _Candidate | None) -> None:
        for series_id, summary in summaries.items():
            if candidate is None:
                forward_start[series_id] = None
                previous_day[series_id] = day
                continue
            if summary.first_evidence is None:
                summary.first_evidence = day
            summary.last_evidence = day
            point = SnapshotPoint(
                day, candidate.values[series_id], candidate.instant,
                origin="derived" if series_id == "hl_impact_spread" else "forward",
            )
            summary.latest_evidence = point
            if point.value is None:
                forward_start[series_id] = None
            else:
                if summary.first_non_null is None:
                    summary.first_non_null = day
                summary.latest = point
                if previous_day[series_id] != day - dt.timedelta(days=1) or forward_start[series_id] is None:
                    forward_start[series_id] = day
                summary.forward_from = forward_start[series_id]
            if first_projected <= day <= end:
                summary.points[day] = point
            previous_day[series_id] = day

    for month in months:
        year, month_number = (int(part) for part in month.split("-"))
        first_day = dt.date(year, month_number, 1)
        last_day = _month_last(year, month_number)
        candidates: dict[dt.date, _Candidate] = {}
        path = hl_snapshot_path(coin, month)
        try:
            with open_file(path, "rb", root=perp_root()) as stream:
                while True:
                    read_limit = min(
                        MAX_PHYSICAL_RECORD_BYTES + 1,
                        MAX_RAW_BYTES - total_bytes + 1,
                    )
                    raw = stream.readline(read_limit)
                    if not raw:
                        break
                    total_bytes += len(raw)
                    total_records += 1
                    physical_line += 1
                    if total_bytes > MAX_RAW_BYTES:
                        raise StoreIntegrityError("snapshot-byte-limit")
                    if total_records > MAX_RECORDS:
                        raise StoreIntegrityError("snapshot-record-limit")
                    if len(raw) > MAX_PHYSICAL_RECORD_BYTES:
                        raise StoreIntegrityError("snapshot-physical-record-limit")
                    record = raw[:-1] if raw.endswith(b"\n") else raw
                    if record.endswith(b"\r"):
                        record = record[:-1]
                    if not record:
                        raise StoreIntegrityError("snapshot-blank-record")
                    instant, values = _validate_envelope(record, coin, month)
                    close_day = instant.date() - dt.timedelta(days=1) if instant.time() == dt.time(0) else instant.date()
                    close_start = dt.datetime.combine(close_day, dt.time(23), UTC)
                    close_end = dt.datetime.combine(close_day + dt.timedelta(days=1), dt.time(0), UTC)
                    if close_day < dt.date(2000, 1, 1) or close_day > closed_through:
                        continue
                    if not close_start < instant <= close_end:
                        continue
                    candidate = _Candidate(instant, physical_line, values)
                    if close_day not in candidates and len(candidates) >= MAX_CLOSE_DATES_PER_MONTH:
                        raise StoreIntegrityError("snapshot-close-date-limit")
                    candidates[close_day] = merge(candidates.get(close_day), candidate)
        except FileNotFoundError:
            pass
        except PathIntegrityError as exc:
            raise StoreIntegrityError("snapshot-path") from exc
        except StoreIntegrityError:
            raise
        except OSError as exc:
            raise StoreIntegrityError("snapshot-read") from exc

        if pending_day is not None:
            pending = merge(pending, candidates.get(pending_day))
            process(pending_day, pending)
            pending_day = None
            pending = None
        day = first_day
        while day < last_day and day <= closed_through:
            if day >= dt.date(2000, 1, 1):
                process(day, candidates.get(day))
            day += dt.timedelta(days=1)
        if last_day <= closed_through and last_day >= dt.date(2000, 1, 1):
            pending_day = last_day
            pending = candidates.get(last_day)
        if first_day > closed_through:
            break

    if pending_day is not None and pending_day <= closed_through:
        process(pending_day, pending)
    return ScanResult(summaries, projected_days)
