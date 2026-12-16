"""Pure parser for Binance Vision USD-M metrics archives (P1c, C-1, C-2).

Imports only the bounded zip/CSV parsers from `binance_bulk` (never perp transport,
cache, or collector). No network I/O.
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from datetime import date

from api.data.attention import perp_symbols
from api.data.perp.sources.binance_bulk import (
    MAX_MEMBER_BYTES,
    METRICS_COLUMNS,
    parse_metrics_csv,
    read_archive,
)

MIN_ROWS_PER_DAY = 200


@dataclass(frozen=True)
class ArchiveDay:
    day: date
    oi_usd: float
    base_oi: float
    scale: int
    row_count: int


def _scale_from_market(market: str) -> int:
    upper = str(market).strip().upper()
    native = upper[:-4] if upper.endswith("USDT") else upper
    return perp_symbols.scale_for(native)


def _filter_market_csv(payload: bytes, market: str) -> bytes:
    """Keep header and rows matching `market`; ignore rows belonging to other symbols."""
    if len(payload) > MAX_MEMBER_BYTES:
        raise ValueError("member-too-large")
    try:
        text = payload.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        first = True
        for row in reader:
            if not row:
                continue
            if first and tuple(row) == METRICS_COLUMNS:
                writer.writerow(row)
                first = False
                continue
            first = False
            if len(row) == len(METRICS_COLUMNS) and row[1] != market:
                continue
            writer.writerow(row)
        return out.getvalue().encode("utf-8")
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValueError("invalid-csv") from exc


def parse_metrics_days(
    payload: bytes,
    market: str,
    *,
    scale: int | None = None,
    min_rows: int = MIN_ROWS_PER_DAY,
) -> list[ArchiveDay]:
    """Parse Binance metrics CSV bytes into closed daily OI snapshots for `market`."""
    filtered = _filter_market_csv(payload, market)
    records = parse_metrics_csv(filtered, market)
    resolved_scale = _scale_from_market(market) if scale is None else int(scale)
    if resolved_scale <= 0:
        raise ValueError("invalid-scale")

    by_day: dict[date, list] = {}
    for rec in records:
        by_day.setdefault(rec.timestamp.date(), []).append(rec)

    out: list[ArchiveDay] = []
    for day in sorted(by_day):
        day_records = by_day[day]
        if len(day_records) < min_rows:
            continue
        last = max(day_records, key=lambda r: r.timestamp)
        raw_base = last.raw_fields[2]
        raw_val = last.raw_fields[3]
        if not raw_base or not raw_val:
            raise ValueError("missing-oi-field")
        try:
            base_raw = float(raw_base)
            oi_usd = float(raw_val)
        except ValueError as exc:
            raise ValueError("invalid-oi-number") from exc
        if not math.isfinite(base_raw) or base_raw < 0:
            raise ValueError("invalid-base-oi")
        if not math.isfinite(oi_usd) or oi_usd <= 0:
            raise ValueError("invalid-oi-usd")
        out.append(
            ArchiveDay(
                day=day,
                oi_usd=oi_usd,
                base_oi=base_raw * resolved_scale,
                scale=resolved_scale,
                row_count=len(day_records),
            )
        )
    return out


def parse_archive_zip(
    archive_bytes: bytes,
    expected_member: str,
    market: str,
    *,
    scale: int | None = None,
    min_rows: int = MIN_ROWS_PER_DAY,
) -> list[ArchiveDay]:
    """Read a bounded metrics zip via `binance_bulk.read_archive` and parse daily OI."""
    csv_bytes = read_archive(archive_bytes, expected_member)
    return parse_metrics_days(csv_bytes, market, scale=scale, min_rows=min_rows)
