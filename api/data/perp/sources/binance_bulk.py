"""Bounded Binance UM daily bulk archives for premium klines and metrics."""
from __future__ import annotations

import csv
import datetime as dt
import io
import stat
import struct
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath

import httpx

from api.data.perp import daily_store
from api.data.perp.sources import transport

BASE_URL = "https://data.binance.vision/data/futures/um"
DATASETS = {"premium": "premiumIndexKlines", "metrics": "metrics"}
MAX_ARCHIVE_BYTES = 8 * 1024 * 1024
MAX_CENTRAL_DIRECTORY_BYTES = 64 * 1024
MAX_MEMBER_BYTES = 32 * 1024 * 1024
MAX_CSV_ROWS = 10_000
MAX_CSV_COLUMNS = 16
MAX_FIELD_BYTES = 4 * 1024
METRICS_COLUMNS = (
    "create_time", "symbol", "sum_open_interest", "sum_open_interest_value",
    "count_toptrader_long_short_ratio", "sum_toptrader_long_short_ratio",
    "count_long_short_ratio", "sum_taker_long_short_vol_ratio",
)
PREMIUM_COLUMNS = (
    "open_time", "open", "high", "low", "close", "volume", "close_time",
    "quote_volume", "count", "taker_buy_volume", "taker_buy_quote_volume", "ignore",
)


@dataclass(frozen=True)
class MetricRecord:
    timestamp: dt.datetime
    open_interest: str | None
    long_short_accounts: str | None
    raw_fields: tuple[str, ...]


@dataclass(frozen=True)
class PremiumRecord:
    timestamp: dt.datetime
    close: str
    close_time: dt.datetime


def _market(symbol: str) -> str | None:
    return {"BTC": "BTCUSDT", "ETH": "ETHUSDT"}.get(symbol)


def _timestamp(text: str) -> dt.datetime:
    if text.isascii() and text.isdigit() and len(text) <= 16:
        return transport.from_ms(int(text))
    raw = text.replace("Z", "+00:00")
    when = dt.datetime.fromisoformat(raw)
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    return when.astimezone(dt.timezone.utc)


def _csv_rows(payload: bytes, expected_columns: tuple[str, ...]) -> list[list[str]]:
    if len(payload) > MAX_MEMBER_BYTES:
        raise ValueError("member-too-large")
    try:
        text = payload.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        rows: list[list[str]] = []
        for row in reader:
            if not row:
                continue
            if len(row) > MAX_CSV_COLUMNS or any(len(field.encode("utf-8")) > MAX_FIELD_BYTES for field in row):
                raise ValueError("csv-field-limit")
            if not rows and tuple(row) == expected_columns:
                continue
            if len(row) != len(expected_columns):
                raise ValueError("csv-column-count")
            rows.append(row)
            if len(rows) > MAX_CSV_ROWS:
                raise ValueError("csv-row-limit")
        return rows
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValueError("invalid-csv") from exc


def parse_metrics_csv(payload: bytes, market: str) -> list[MetricRecord]:
    """Parse positional metrics columns from either headered or headerless data."""
    records: list[MetricRecord] = []
    for fields in _csv_rows(payload, METRICS_COLUMNS):
        if fields[1] != market:
            raise ValueError("metrics-symbol-mismatch")
        try:
            timestamp = _timestamp(fields[0])
            for value in fields[2:]:
                if value:
                    daily_store.parse_number(value)
        except (ValueError, TypeError) as exc:
            raise ValueError("invalid-metrics-row") from exc
        records.append(MetricRecord(timestamp, fields[2] or None, fields[6] or None, tuple(fields)))
    return records


def parse_premium_csv(payload: bytes, market: str) -> list[PremiumRecord]:
    """Parse positional daily premium-index kline columns."""
    del market  # premiumIndexKlines rows do not carry a symbol column.
    records: list[PremiumRecord] = []
    for fields in _csv_rows(payload, PREMIUM_COLUMNS):
        try:
            timestamp = _timestamp(fields[0])
            close = fields[4]
            for index, value in enumerate(fields[1:], start=1):
                if index != 6:
                    daily_store.parse_number(value)
            close_time = _timestamp(fields[6])
        except (ValueError, TypeError) as exc:
            raise ValueError("invalid-premium-row") from exc
        records.append(PremiumRecord(timestamp, close, close_time))
    return records


def _central_directory_size(payload: bytes) -> int:
    signature = bytes((0x50, 0x4B, 0x05, 0x06))
    offset = payload.rfind(signature, max(0, len(payload) - 65_557))
    if offset < 0 or len(payload) - offset < 22:
        raise ValueError("invalid-central-directory")
    sig, disk, start_disk, count_disk, count_total, size, start, comment = struct.unpack_from(
        "<4s4H2LH", payload, offset,
    )
    if (
        sig != signature or disk != 0 or start_disk != 0 or count_disk != count_total
        or count_total == 0xFFFF or size == 0xFFFFFFFF or start == 0xFFFFFFFF
        or offset + 22 + comment != len(payload) or start + size != offset
    ):
        raise ValueError("invalid-central-directory")
    return size


def read_archive(
    payload: bytes,
    expected_member: str,
    *,
    max_archive_bytes: int = MAX_ARCHIVE_BYTES,
    max_central_directory_bytes: int = MAX_CENTRAL_DIRECTORY_BYTES,
    max_member_bytes: int = MAX_MEMBER_BYTES,
) -> bytes:
    """Read the one expected CSV member without extraction and with strict size/path bounds."""
    if len(payload) > max_archive_bytes:
        raise ValueError("archive-too-large")
    if _central_directory_size(payload) > max_central_directory_bytes:
        raise ValueError("central-directory-too-large")
    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            members = archive.infolist()
            if len(members) != 1:
                raise ValueError("member-count")
            info = members[0]
            name = info.filename
            path = PurePosixPath(name)
            mode = info.external_attr >> 16
            kind = stat.S_IFMT(mode)
            if (
                name != expected_member or path.is_absolute() or len(path.parts) != 1
                or "\\" in name or ":" in name or ".." in path.parts
                or info.is_dir() or name.endswith("/")
                or (kind not in (0, stat.S_IFREG))
                or info.flag_bits & 0x1
            ):
                raise ValueError("unsafe-archive-member")
            if info.compress_size > max_archive_bytes or info.file_size > max_member_bytes:
                raise ValueError("member-too-large")
            parts: list[bytes] = []
            size = 0
            with archive.open(info, "r") as source:
                while True:
                    chunk = source.read(min(64 * 1024, max_member_bytes + 1 - size))
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > max_member_bytes:
                        raise ValueError("member-too-large")
                    parts.append(chunk)
            if size != info.file_size:
                raise ValueError("member-size-mismatch")
            return b"".join(parts)
    except ValueError:
        raise
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        raise ValueError("invalid-archive") from exc


def _month_dates(first: dt.date, last: dt.date):
    day = first.replace(day=1)
    while day <= last:
        next_month = (day.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        yield day, next_month - dt.timedelta(days=1)
        day = next_month


def _url(kind: str, market: str, day: dt.date, monthly: bool) -> tuple[str, str]:
    dataset = DATASETS[kind]
    suffix = day.strftime("%Y-%m" if monthly else "%Y-%m-%d")
    prefix = f"{market}-1d" if kind == "premium" else f"{market}-{dataset}"
    filename = f"{prefix}-{suffix}.csv"
    cadence = "monthly" if monthly else "daily"
    path = f"{BASE_URL}/{cadence}/{dataset}/{market}"
    if kind == "premium":
        path += "/1d"
    return f"{path}/{filename[:-4]}.zip", filename


async def _get_archive(
    client: httpx.AsyncClient,
    kind: str,
    market: str,
    day: dt.date,
    *,
    monthly: bool,
    sleep: transport.Sleeper | None,
    on_page: transport.PageHook | None,
    utc_clock: transport.ReceiptClock | None,
) -> tuple[bytes | None, str, list[str], dt.datetime | None]:
    url, filename = _url(kind, market, day, monthly)
    fetched = await transport.request(client, "GET", url, sleep=sleep, utc_clock=utc_clock)
    if on_page is not None and not on_page():
        return None, "failed", [transport.PROBLEM_LOCK_LOST], None
    if fetched.status == "not-found":
        return None, "not-found", [], None
    if fetched.status != "ok":
        return None, "failed", fetched.problems or ["archive-unavailable"], None
    if fetched.received_at_utc is None:
        return None, "failed", ["invalid-receipt-clock"], None
    try:
        return read_archive(fetched.body, filename), "ok", [], fetched.received_at_utc
    except ValueError as exc:
        return None, "failed", [str(exc)], None


async def _fetch(
    kind: str,
    symbol: str,
    first_day: dt.date,
    last_day: dt.date,
    *,
    client: httpx.AsyncClient,
    sleep: transport.Sleeper | None,
    on_page: transport.PageHook | None,
    utc_clock: transport.ReceiptClock | None,
) -> transport.SourceResult:
    market = _market(symbol)
    if market is None or first_day > last_day:
        return transport.unavailable(["unknown-symbol-or-range"])
    records: list = []
    page_receipts: list[dt.datetime] = []
    pages = 0
    parse = parse_metrics_csv if kind == "metrics" else parse_premium_csv
    try:
        for month_start, month_end in _month_dates(first_day, last_day):
            payload, status, problems, receipt = await _get_archive(
                client, kind, market, month_start, monthly=True, sleep=sleep,
                on_page=on_page, utc_clock=utc_clock,
            )
            pages += 1
            if status == "failed":
                return transport.unavailable(problems, pages)
            if status == "ok":
                page_receipts.append(receipt)
                month_records = parse(payload, market)
                if any(not month_start <= record.timestamp.date() <= month_end for record in month_records):
                    return transport.unavailable(["row-outside-archive"], pages)
                records.extend(record for record in month_records
                               if first_day <= record.timestamp.date() <= last_day)
                continue
            day = max(first_day, month_start)
            end = min(last_day, month_end)
            while day <= end:
                payload, status, problems, receipt = await _get_archive(
                    client, kind, market, day, monthly=False, sleep=sleep,
                    on_page=on_page, utc_clock=utc_clock,
                )
                pages += 1
                if status == "failed":
                    return transport.unavailable(problems, pages)
                if status == "ok":
                    page_receipts.append(receipt)
                    day_records = parse(payload, market)
                    if any(record.timestamp.date() != day for record in day_records):
                        return transport.unavailable(["row-outside-archive"], pages)
                    records.extend(day_records)
                day += dt.timedelta(days=1)
    except ValueError as exc:
        return transport.unavailable([str(exc)], pages)
    except Exception:
        return transport.unavailable(["invalid-bulk-data"], pages)
    records.sort(key=lambda record: record.timestamp)
    return transport.SourceResult(transport.STATUS_OK, records, [], pages, page_receipts)


async def fetch_metrics(
    symbol: str,
    first_day: dt.date,
    last_day: dt.date,
    *,
    client: httpx.AsyncClient,
    sleep: transport.Sleeper | None = None,
    on_page: transport.PageHook | None = None,
    utc_clock: transport.ReceiptClock | None = None,
) -> transport.SourceResult:
    """Fetch metrics rows, exhausting monthly/daily archive requests before return."""
    return await _fetch(
        "metrics", symbol, first_day, last_day, client=client, sleep=sleep,
        on_page=on_page, utc_clock=utc_clock,
    )


async def fetch_premium(
    symbol: str,
    first_day: dt.date,
    last_day: dt.date,
    *,
    client: httpx.AsyncClient,
    sleep: transport.Sleeper | None = None,
    on_page: transport.PageHook | None = None,
    utc_clock: transport.ReceiptClock | None = None,
) -> transport.SourceResult:
    """Fetch daily premium-index kline rows; a missing archive is a gap, not a failure."""
    return await _fetch(
        "premium", symbol, first_day, last_day, client=client, sleep=sleep,
        on_page=on_page, utc_clock=utc_clock,
    )
