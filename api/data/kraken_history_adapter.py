"""Kraken long daily spot price history adapter (`lake_kraken_history`, Step F slice F-1 PR 4).

Strict single-source daily OHLCV history for BTC/USD, ETH/BTC, and SOL/USD:
  - Series IDs: `ohlcv:kraken-spot-history:{BTCUSD,ETHBTC,SOLUSD}:1d:{open,high,low,close,volume}`
  - Vintage class: `raw_exchange` (`trading_allowed=True`, never mixed with Binance/CoinMetrics).
  - Historical archive (through `2026-06-30`): extracted from Kraken's 5-part ZIP archive (`part00`..`part04`)
    using the shared ZIP/ZIP64 central directory in the last part and streaming HTTP `Range` requests across
    part boundaries, with a hard 25 MB wire ceiling (checks HTTP 206 and `Content-Length` before reading body,
    aborts immediately if ceiling exceeded or redirected to an unnamed host), ZIP CRC-32 verification per entry,
    and SHA-256 recorded in run metadata.
  - Daily incremental tail (`2026-07-01` onward): fetched through Pair Trading's gated `fx_kraken.fetch_bars`
    client (`kraken-spot` budget & approval gate), dropping unfinished UTC days and zero-trade days.
    On first run (no stored rows yet), all archive and initial API backfill days are written with
    `quality_flag="backfill"` so `availability="exchange_close"` sees the full history; subsequent live runs
    re-read a 7-day tail and write new closed days with `quality_flag="ok"`.
  - Overlap seam verifier (`verify_seam`): always runs before any archive write — checks 90 shared days before
    `2026-06-30` with exact `0.0` diff on OHLC prices and volume within API decimal precision; raises
    `SeamMismatchError` on discrepancy.

Terms: Kraken EEA Terms §11 (16-12-2026) & help page 360047124832 (02-11-2026), private research use only.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import hashlib
import math
import struct
from typing import Any
from urllib.parse import urljoin, urlparse
import zlib

import httpx
import pandas as pd

from api.data import catalog_store as cs
from api.data.freshness_supervisor import DatasetRunResult, JobContext
from api.data.pair_trading import fx_kraken

DATASET_ID = "lake_kraken_history"
PROVIDER = "kraken_spot"
SOURCE_ID = "kraken-spot-history"
SOURCE_VERSION = "kraken-history-v1"
ALLOWED_SOURCE_TAGS = frozenset({SOURCE_ID, fx_kraken.SOURCE})
ARCHIVE_CUTOFF_DAY = date(2026, 6, 30)
API_START_DAY = date(2026, 7, 1)
INCREMENTAL_LOOKBACK_DAYS = 7
MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024  # hard 25 MB ceiling (never download 9.5 GB archive)
_MAX_REDIRECTS = 5

# Read 31-12-26 from https://support.kraken.com/articles/360047124832 (updated 02-11-2026)
ARCHIVE_PART_URLS_DATE = "2026-12-31"
ARCHIVE_PART_URLS: tuple[str, ...] = tuple(
    f"https://assets.kraken.com/marketing/institutions/Kraken_OHLCVT_Full.zip.part{i:02d}"
    for i in range(5)
)
ALLOWED_ARCHIVE_HOSTS: frozenset[str] = frozenset({"assets.kraken.com"})

# (kraken_api_market, catalog_instrument, archive_csv_name, quote_unit)
PAIRS: tuple[tuple[str, str, str, str], ...] = (
    ("XBTUSD", "BTCUSD", "XBTUSD_1440.csv", "USD"),
    ("ETHXBT", "ETHBTC", "ETHXBT_1440.csv", "BTC"),
    ("SOLUSD", "SOLUSD", "SOLUSD_1440.csv", "USD"),
)
PAIR_BY_INSTRUMENT: dict[str, tuple[str, str, str, str]] = {p[1]: p for p in PAIRS}
OHLCV_FIELDS: tuple[str, ...] = ("open", "high", "low", "close", "volume")
SERIES_CLASSES: dict[str, str] = {
    "open": "price_level",
    "high": "price_level",
    "low": "price_level",
    "close": "price_level",
    "volume": "flow_volume",
}


class KrakenHistoryError(RuntimeError):
    """Base error for Kraken history archive/API ingestion."""


class RangeUnsupportedError(KrakenHistoryError):
    """Remote host ignored HTTP Range (e.g. returned HTTP 200 instead of 206), redirected outside allowlist, or exceeded byte ceiling."""


class ArchiveCorruptError(KrakenHistoryError):
    """ZIP structure, central directory, or CRC-32 check failed."""


class SeamMismatchError(KrakenHistoryError):
    """Archive CSV and Kraken OHLC API disagreed on the overlap seam."""


class SourceMixError(KrakenHistoryError):
    """Refused attempt to mix a non-Kraken bar into a Kraken single-source series."""


@dataclass(frozen=True)
class ZipEntry:
    name: str
    compress_type: int
    crc32: int
    compress_size: int
    uncompress_size: int
    local_header_offset: int


class MultiPartZipRangeReader:
    """Reads individual entries out of a split multi-part ZIP/ZIP64 archive via streaming HTTP Range requests.

    Checks status 206 and `Content-Length` BEFORE reading response bytes, enforces a strict cumulative byte
    ceiling (`max_bytes`) while streaming, and allows redirects only to explicitly named hosts.
    """

    def __init__(
        self,
        part_urls: Sequence[str],
        client: httpx.Client,
        *,
        max_bytes: int = MAX_DOWNLOAD_BYTES,
        allowed_hosts: frozenset[str] | None = None,
    ) -> None:
        if not part_urls:
            raise ValueError("part_urls must be non-empty")
        self._urls = tuple(part_urls)
        self._client = client
        self._max_bytes = max_bytes
        if allowed_hosts is not None:
            self._allowed_hosts = frozenset(h.lower() for h in allowed_hosts)
        else:
            self._allowed_hosts = frozenset((urlparse(u).hostname or "").lower() for u in self._urls) | ALLOWED_ARCHIVE_HOSTS
        self.bytes_downloaded = 0
        self._part_sizes: list[int] = []
        self._part_offsets: list[int] = []
        self._total_size = 0
        self._entries: dict[str, ZipEntry] | None = None

    @property
    def part_sizes(self) -> list[int]:
        self._discover_parts()
        return list(self._part_sizes)

    def _stream_get_206(self, url: str, range_header: str) -> tuple[bytes, httpx.Headers]:
        """Stream a single Range GET, following redirects only to `self._allowed_hosts`, enforcing 206 and ceiling before reading."""
        target = url
        for _ in range(_MAX_REDIRECTS + 1):
            host = (urlparse(target).hostname or "").lower()
            if host not in self._allowed_hosts:
                raise RangeUnsupportedError(f"Refused redirect/request to unnamed host {host!r}")
            with self._client.stream("GET", target, headers={"Range": range_header}, follow_redirects=False) as resp:
                if resp.status_code in (301, 302, 303, 307, 308):
                    loc = resp.headers.get("Location")
                    if not loc:
                        raise RangeUnsupportedError(f"Redirect {resp.status_code} without Location for {target}")
                    target = urljoin(target, loc)
                    continue
                if resp.status_code != 206:
                    raise RangeUnsupportedError(f"Expected HTTP 206 Partial Content for {target}, got {resp.status_code}")
                cl_raw = resp.headers.get("Content-Length")
                if cl_raw is not None:
                    try:
                        cl = int(cl_raw)
                    except ValueError as exc:
                        raise ArchiveCorruptError(f"Invalid Content-Length header: {cl_raw!r}") from exc
                    if cl < 0 or self.bytes_downloaded + cl > self._max_bytes:
                        raise RangeUnsupportedError(
                            f"Response Content-Length ({cl} bytes) would exceed hard ceiling {self._max_bytes}"
                        )
                buf = bytearray()
                for chunk in resp.iter_bytes(chunk_size=65536):
                    self.bytes_downloaded += len(chunk)
                    if self.bytes_downloaded > self._max_bytes:
                        raise RangeUnsupportedError(
                            f"Download ceiling exceeded while streaming ({self.bytes_downloaded} > {self._max_bytes})"
                        )
                    buf.extend(chunk)
                return bytes(buf), resp.headers
        raise RangeUnsupportedError(f"Too many redirects for {url}")

    def _discover_parts(self) -> None:
        if self._part_sizes:
            return
        offsets: list[int] = []
        sizes: list[int] = []
        running = 0
        for url in self._urls:
            _, headers = self._stream_get_206(url, "bytes=0-0")
            cr = headers.get("Content-Range", "")
            if "/" not in cr:
                raise RangeUnsupportedError(f"Missing total size in Content-Range header: {cr!r}")
            try:
                total = int(cr.rsplit("/", 1)[1].strip())
            except ValueError as exc:
                raise RangeUnsupportedError(f"Invalid Content-Range header: {cr!r}") from exc
            if total <= 0:
                raise ArchiveCorruptError(f"Non-positive part size for {url}: {total}")
            offsets.append(running)
            sizes.append(total)
            running += total
        self._part_offsets = offsets
        self._part_sizes = sizes
        self._total_size = running

    def read_range(self, global_start: int, length: int) -> bytes:
        """Read `length` bytes starting at `global_start` across one or more archive parts."""
        self._discover_parts()
        if global_start < 0 or length < 0 or global_start + length > self._total_size:
            raise ArchiveCorruptError(
                f"Requested range [{global_start}, {global_start + length}) outside archive size {self._total_size}"
            )
        if length == 0:
            return b""
        if self.bytes_downloaded + length > self._max_bytes:
            raise RangeUnsupportedError(
                f"Range request ({length} bytes) would exceed hard ceiling {self._max_bytes}"
            )

        out = bytearray()
        pos = global_start
        remaining = length
        for url, p_off, p_size in zip(self._urls, self._part_offsets, self._part_sizes):
            p_end = p_off + p_size
            if pos >= p_end:
                continue
            local_start = pos - p_off
            take = min(remaining, p_end - pos)
            local_end = local_start + take - 1
            chunk, _ = self._stream_get_206(url, f"bytes={local_start}-{local_end}")
            if len(chunk) != take:
                raise ArchiveCorruptError(f"Short range read from {url}: got {len(chunk)}, expected {take}")
            out.extend(chunk)
            pos += take
            remaining -= take
            if remaining == 0:
                break
        if remaining != 0:
            raise ArchiveCorruptError(f"Incomplete multi-part range read: {remaining} bytes left")
        return bytes(out)

    def _load_central_directory(self) -> dict[str, ZipEntry]:
        if self._entries is not None:
            return self._entries
        self._discover_parts()
        tail_len = min(self._total_size, 65557)
        tail_start = self._total_size - tail_len
        tail = self.read_range(tail_start, tail_len)
        eocd_pos = tail.rfind(b"PK\x05\x06")
        if eocd_pos < 0 or eocd_pos + 22 > len(tail):
            raise ArchiveCorruptError("ZIP End of Central Directory (EOCD) not found")
        _, _, _, _, total_entries, cd_size, cd_offset, _ = struct.unpack_from("<4sHHHHIIH", tail, eocd_pos)

        # Support ZIP64 (required for > 4 GiB archives like Kraken's 9.5 GB 5-part archive)
        if cd_offset == 0xFFFFFFFF or cd_size == 0xFFFFFFFF or total_entries == 0xFFFF:
            loc_pos = eocd_pos - 20
            if loc_pos < 0 or tail[loc_pos:loc_pos + 4] != b"PK\x06\x07":
                raise ArchiveCorruptError("ZIP64 EOCD locator missing")
            _, _, zip64_eocd_offset, _ = struct.unpack_from("<4sIQI", tail, loc_pos)
            z64 = self.read_range(zip64_eocd_offset, 56)
            if z64[:4] != b"PK\x06\x06":
                raise ArchiveCorruptError("ZIP64 EOCD signature invalid")
            _, _, _, _, _, _, _, total_entries, cd_size, cd_offset = struct.unpack_from("<4sQHHIIQQQQ", z64, 0)

        cd_bytes = self.read_range(cd_offset, cd_size)
        entries: dict[str, ZipEntry] = {}
        cursor = 0
        for _ in range(total_entries):
            if cursor + 46 > len(cd_bytes) or cd_bytes[cursor:cursor + 4] != b"PK\x01\x02":
                raise ArchiveCorruptError("Malformed ZIP Central Directory header")
            (
                _, _, _, _, comp_type, _, _, crc32, comp_size, uncomp_size,
                fname_len, extra_len, comment_len, _, _, _, local_off,
            ) = struct.unpack_from("<4sHHHHHHIIIHHHHHII", cd_bytes, cursor)
            cursor += 46
            name = cd_bytes[cursor:cursor + fname_len].decode("utf-8", errors="replace")
            cursor += fname_len
            extra = cd_bytes[cursor:cursor + extra_len]
            cursor += extra_len + comment_len

            if comp_size == 0xFFFFFFFF or uncomp_size == 0xFFFFFFFF or local_off == 0xFFFFFFFF:
                ex_pos = 0
                while ex_pos + 4 <= len(extra):
                    hid, hlen = struct.unpack_from("<HH", extra, ex_pos)
                    ex_pos += 4
                    if hid == 0x0001:
                        z_pos = ex_pos
                        if uncomp_size == 0xFFFFFFFF:
                            uncomp_size = struct.unpack_from("<Q", extra, z_pos)[0]
                            z_pos += 8
                        if comp_size == 0xFFFFFFFF:
                            comp_size = struct.unpack_from("<Q", extra, z_pos)[0]
                            z_pos += 8
                        if local_off == 0xFFFFFFFF:
                            local_off = struct.unpack_from("<Q", extra, z_pos)[0]
                        break
                    ex_pos += hlen

            entries[name] = ZipEntry(
                name=name,
                compress_type=comp_type,
                crc32=crc32,
                compress_size=comp_size,
                uncompress_size=uncomp_size,
                local_header_offset=local_off,
            )
        self._entries = entries
        return entries

    def list_names(self) -> list[str]:
        return sorted(self._load_central_directory())

    def extract_entry(self, target_name: str) -> tuple[bytes, str]:
        """Extract `target_name` via Range requests, verify ZIP CRC-32, and return `(raw_bytes, sha256_hex)`."""
        entries = self._load_central_directory()
        entry = entries.get(target_name)
        if entry is None:
            matches = [e for k, e in entries.items() if k.rsplit("/", 1)[-1] == target_name]
            if len(matches) != 1:
                raise ArchiveCorruptError(f"Entry {target_name!r} not found uniquely in archive")
            entry = matches[0]

        lfh = self.read_range(entry.local_header_offset, 30)
        if lfh[:4] != b"PK\x03\x04":
            raise ArchiveCorruptError(f"Invalid Local File Header for {entry.name}")
        _, _, _, _, _, _, _, _, _, fname_len, extra_len = struct.unpack_from("<4sHHHHHIIIHH", lfh, 0)
        data_offset = entry.local_header_offset + 30 + fname_len + extra_len
        compressed = self.read_range(data_offset, entry.compress_size)

        if entry.compress_type == 0:
            data = compressed
        elif entry.compress_type == 8:
            try:
                data = zlib.decompress(compressed, -15)
            except zlib.error as exc:
                raise ArchiveCorruptError(f"Deflate decompression failed for {entry.name}: {exc}") from exc
        else:
            raise ArchiveCorruptError(f"Unsupported ZIP compression method {entry.compress_type} for {entry.name}")

        if len(data) != entry.uncompress_size:
            raise ArchiveCorruptError(f"Uncompressed size mismatch for {entry.name}: {len(data)} != {entry.uncompress_size}")
        actual_crc = zlib.crc32(data) & 0xFFFFFFFF
        if actual_crc != entry.crc32:
            raise ArchiveCorruptError(f"CRC-32 mismatch for {entry.name}: {actual_crc:#x} != {entry.crc32:#x}")
        return data, hashlib.sha256(data).hexdigest()


def parse_archive_csv(
    csv_bytes: bytes,
    *,
    instrument: str,
    cutoff_day: date | None = ARCHIVE_CUTOFF_DAY,
) -> pd.DataFrame:
    """Parse Kraken daily OHLCVT CSV (`unix_s,open,high,low,close,volume,trades`).

    Zero-trade rows are dropped (never zero-filled; 2013-2014 gaps stay empty). Rows after `cutoff_day` are dropped.
    """
    if instrument not in PAIR_BY_INSTRUMENT:
        raise ValueError(f"Unknown Kraken history instrument: {instrument!r}")
    rows: list[dict[str, Any]] = []
    seen_ts: set[int] = set()
    for line_no, raw_line in enumerate(csv_bytes.decode("utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(",")]
        if line_no == 1 and parts[0].lower() in ("time", "timestamp", "ts"):
            continue
        if len(parts) < 7:
            raise ArchiveCorruptError(f"{instrument} CSV line {line_no}: expected 7 columns, got {len(parts)}")
        try:
            ts_s = int(parts[0])
            o, h, lo, c, vol = (float(parts[i]) for i in range(1, 6))
            trades = int(parts[6])
        except ValueError as exc:
            raise ArchiveCorruptError(f"{instrument} CSV line {line_no}: non-numeric field") from exc
        if ts_s % 86400 != 0:
            raise ArchiveCorruptError(f"{instrument} CSV line {line_no}: timestamp {ts_s} is not UTC midnight")
        if not all(math.isfinite(x) for x in (o, h, lo, c, vol)):
            raise ArchiveCorruptError(f"{instrument} CSV line {line_no}: non-finite OHLCV")
        if trades <= 0:
            continue  # zero-trade day stays absent (never filled)
        if min(o, h, lo, c) <= 0 or vol < 0 or lo > min(o, c) or h < max(o, c):
            raise ArchiveCorruptError(f"{instrument} CSV line {line_no}: invalid OHLCV bounds")
        dt_utc = datetime.fromtimestamp(ts_s, tz=timezone.utc)
        if cutoff_day is not None and dt_utc.date() > cutoff_day:
            continue
        if ts_s in seen_ts:
            raise ArchiveCorruptError(f"{instrument} CSV line {line_no}: duplicate timestamp {ts_s}")
        seen_ts.add(ts_s)
        rows.append({
            "event_ts_utc": dt_utc,
            "open": o,
            "high": h,
            "low": lo,
            "close": c,
            "volume": vol,
            "source_tag": SOURCE_ID,
        })
    df = pd.DataFrame(rows, columns=["event_ts_utc", "open", "high", "low", "close", "volume", "source_tag"])
    return df.sort_values("event_ts_utc").reset_index(drop=True)


def fetch_api_daily(
    market: str,
    *,
    now_utc: datetime,
    since_day: date | None = API_START_DAY,
    client_factory: Callable[[], httpx.Client] | None = None,
) -> pd.DataFrame:
    """Fetch closed daily bars via Pair Trading's gated `fx_kraken.fetch_bars`, dropping unfinished UTC bars."""
    since_unix = int(datetime(since_day.year, since_day.month, since_day.day, tzinfo=timezone.utc).timestamp()) if since_day else None
    res = fx_kraken.fetch_bars(market, "1d", now=now_utc, since=since_unix, client_factory=client_factory, caller="kraken-history")
    if res.state != "ok":
        raise KrakenHistoryError(f"Kraken API {market} failed ({res.state}): {res.reason}")
    utc_now = now_utc.astimezone(timezone.utc) if now_utc.tzinfo else now_utc.replace(tzinfo=timezone.utc)
    out: list[dict[str, Any]] = []
    for r in res.rows:
        ts_open = r["ts_open"].astimezone(timezone.utc)
        if ts_open + timedelta(days=1) > utc_now:
            continue  # never keep unfinished UTC day
        if since_day is not None and ts_open.date() < since_day:
            continue
        out.append({
            "event_ts_utc": ts_open,
            "open": float(r["open"]),
            "high": float(r["high"]),
            "low": float(r["low"]),
            "close": float(r["close"]),
            "volume": float(r["volume_base"]),
            "source_tag": r.get("source_id", fx_kraken.SOURCE),
        })
    df = pd.DataFrame(out, columns=["event_ts_utc", "open", "high", "low", "close", "volume", "source_tag"])
    return df.sort_values("event_ts_utc").reset_index(drop=True)


def verify_seam(
    archive_df: pd.DataFrame,
    api_df: pd.DataFrame,
    *,
    min_shared_days: int = 90,
    volume_decimals: int = 8,
    max_volume_drift_share: float = 0.01,
    max_volume_drift_rel: float = 0.02,
) -> int:
    """Verify exact 0.0 OHLC price match on 100% of shared days and API-precision volume match across the seam.

    Allows at most `max_volume_drift_share` (default 1%, e.g. 1 of 121 days) to have a minor volume drift
    <= `max_volume_drift_rel` (default 2%) while OHLC prices remain exact 0.0 on every shared day.
    """
    merged = archive_df.merge(api_df, on="event_ts_utc", suffixes=("_arch", "_api"))
    if len(merged) < min_shared_days:
        raise SeamMismatchError(f"Overlap seam has only {len(merged)} shared days (need >= {min_shared_days})")
    vol_tol = 10.0 ** (-volume_decimals)
    drifted_days: list[str] = []
    for row in merged.itertuples(index=False):
        day = pd.Timestamp(row.event_ts_utc).date().isoformat()
        for col in ("open", "high", "low", "close"):
            a = float(getattr(row, f"{col}_arch"))
            b = float(getattr(row, f"{col}_api"))
            if abs(a - b) != 0.0:
                raise SeamMismatchError(f"Seam price mismatch on {day} {col}: archive={a} vs api={b}")
        va, vb = float(row.volume_arch), float(row.volume_api)
        scale = max(abs(va), abs(vb), 1e-12)
        eff_tol = max(vol_tol, 1e-6 * scale)
        diff = abs(va - vb)
        if diff > eff_tol:
            rel = diff / scale
            if rel > max_volume_drift_rel:
                raise SeamMismatchError(f"Seam volume mismatch on {day}: archive={va} vs api={vb} (rel={rel:.4%})")
            drifted_days.append(day)
    if len(drifted_days) > max(0, int(len(merged) * max_volume_drift_share)):
        raise SeamMismatchError(f"Seam volume drifted on {len(drifted_days)}/{len(merged)} days: {drifted_days[:5]}")
    return len(merged)


def to_lake_rows(
    df: pd.DataFrame,
    *,
    instrument: str,
    quality_flag: str = "ok",
) -> pd.DataFrame:
    """Convert validated Kraken daily bars into long-format `catalog_store` rows, refusing any non-Kraken source."""
    if instrument not in PAIR_BY_INSTRUMENT:
        raise ValueError(f"Unknown Kraken history instrument: {instrument!r}")
    if df.empty:
        return pd.DataFrame(columns=list(cs.COLUMNS))
    if "source_tag" in df.columns:
        bad_sources = sorted({str(s) for s in df["source_tag"].dropna().unique() if str(s) not in ALLOWED_SOURCE_TAGS})
        if bad_sources:
            raise SourceMixError(f"Refused mixing non-Kraken source(s) {bad_sources} into {SOURCE_ID}:{instrument}")
    parts: list[pd.DataFrame] = []
    for field in OHLCV_FIELDS:
        parts.append(pd.DataFrame({
            "series_id": f"ohlcv:{SOURCE_ID}:{instrument}:1d:{field}",
            "event_ts_utc": pd.to_datetime(df["event_ts_utc"], utc=True),
            "value": df[field].astype("float64"),
            "quality_flag": quality_flag,
        }))
    return pd.concat(parts, ignore_index=True)


def _series_meta() -> dict[str, dict[str, Any]]:
    meta: dict[str, dict[str, Any]] = {}
    for _, instrument, _, quote in PAIRS:
        for field in OHLCV_FIELDS:
            unit = "base units" if field == "volume" else quote
            meta[f"ohlcv:{SOURCE_ID}:{instrument}:1d:{field}"] = {
                "unit": unit,
                "display_name": f"{instrument} {field}, 1d bars (kraken spot history)",
                "copyrighted": False,
            }
    return meta


def _latest_stored_day(instrument: str) -> date | None:
    """Return newest stored date for `instrument`, or None ONLY when no lake store or no rows exist yet.

    Any store read error propagates (never treated as first run).
    """
    newest = cs.series_state(DATASET_ID)["last_event"].get(f"ohlcv:{SOURCE_ID}:{instrument}:1d:close")
    return None if pd.isna(newest) else pd.Timestamp(newest).tz_convert("UTC").date()


def inspect_archive_and_seam(
    *,
    now_utc: datetime,
    archive_part_urls: Sequence[str] = ARCHIVE_PART_URLS,
    archive_client: httpx.Client | None = None,
    api_client_factory: Callable[[], httpx.Client] | None = None,
    pairs: Sequence[tuple[str, str, str, str]] = PAIRS,
    min_shared_days: int = 90,
    allowed_hosts: frozenset[str] | None = None,
) -> dict[str, Any]:
    """Read-only inspection: extracts the archive CSVs by Range, checks the overlap seam against Kraken's API, writes nothing."""
    owns = archive_client is None
    client = archive_client or httpx.Client(timeout=30.0, follow_redirects=False)
    try:
        reader = MultiPartZipRangeReader(archive_part_urls, client, allowed_hosts=allowed_hosts)
        part_sizes = reader.part_sizes
        entry_count = len(reader.list_names())
        pair_reports: dict[str, dict[str, Any]] = {}
        for market, instrument, csv_name, _ in pairs:
            raw_csv, sha = reader.extract_entry(csv_name)
            arch_df = parse_archive_csv(raw_csv, instrument=instrument, cutoff_day=ARCHIVE_CUTOFF_DAY)
            zero_trade = sum(
                1 for ln in raw_csv.decode("utf-8").splitlines()
                if (p := [x.strip() for x in ln.split(",")]) and len(p) >= 7 and p[6] == "0"
            )
            overlap_since = ARCHIVE_CUTOFF_DAY - timedelta(days=max(min_shared_days + 30, 120))
            api_full = fetch_api_daily(market, now_utc=now_utc, since_day=overlap_since, client_factory=api_client_factory)
            shared = verify_seam(arch_df, api_full, min_shared_days=min_shared_days)
            api_tail = api_full[api_full["event_ts_utc"].dt.date >= API_START_DAY]
            pair_reports[instrument] = {
                "csv_name": csv_name,
                "sha256": sha,
                "archive_days": len(arch_df),
                "zero_trade_days": zero_trade,
                "archive_first": arch_df["event_ts_utc"].iloc[0].date().isoformat() if not arch_df.empty else None,
                "archive_last": arch_df["event_ts_utc"].iloc[-1].date().isoformat() if not arch_df.empty else None,
                "seam_shared_days": shared,
                "api_tail_days": len(api_tail),
                "api_tail_last": api_tail["event_ts_utc"].iloc[-1].date().isoformat() if not api_tail.empty else None,
            }
        return {
            "part_sizes": part_sizes,
            "total_archive_bytes": sum(part_sizes),
            "zip_entries": entry_count,
            "bytes_downloaded": reader.bytes_downloaded,
            "pairs": pair_reports,
        }
    finally:
        if owns:
            client.close()


def ingest_archive_and_tail(
    *,
    now_utc: datetime,
    archive_part_urls: Sequence[str] | None = None,
    archive_client: httpx.Client | None = None,
    api_client_factory: Callable[[], httpx.Client] | None = None,
    pairs: Sequence[tuple[str, str, str, str]] = PAIRS,
    min_shared_days: int = 90,
    allowed_hosts: frozenset[str] | None = None,
) -> cs.RunResult | None:
    """Ingest optional archive range extraction (<= 2026-06-30) and daily API tail (>= 2026-07-01) into `catalog_store`.

    - First run (no stored rows yet): writes both archive AND initial API tail as `quality_flag="backfill"` so
      `availability="exchange_close"` sees every historical day.
    - Subsequent runs: fetches a 7-day incremental tail and writes new closed bars as `quality_flag="ok"`.
    - Whenever `archive_part_urls` is provided, overlap seam verification ALWAYS runs for every pair BEFORE
      anything is written to `catalog_store`.
    """
    # Check stored state FIRST so a broken/busy store stops before any HTTP call
    last_days: dict[str, date | None] = {instrument: _latest_stored_day(instrument) for _, instrument, _, _ in pairs}

    all_frames: list[pd.DataFrame] = []
    csv_sha256: dict[str, str] = {}
    seam_days: dict[str, int] = {}
    bytes_downloaded = 0

    if archive_part_urls:
        owns = archive_client is None
        client = archive_client or httpx.Client(timeout=30.0, follow_redirects=False)
        try:
            reader = MultiPartZipRangeReader(archive_part_urls, client, allowed_hosts=allowed_hosts)
            for market, instrument, csv_name, _ in pairs:
                raw_csv, sha = reader.extract_entry(csv_name)
                csv_sha256[csv_name] = sha
                arch_df = parse_archive_csv(raw_csv, instrument=instrument, cutoff_day=ARCHIVE_CUTOFF_DAY)
                # Mandatory overlap seam check BEFORE any write
                overlap_since = ARCHIVE_CUTOFF_DAY - timedelta(days=max(min_shared_days + 30, 120))
                api_full = fetch_api_daily(market, now_utc=now_utc, since_day=overlap_since, client_factory=api_client_factory)
                seam_days[instrument] = verify_seam(arch_df, api_full, min_shared_days=min_shared_days)
                if not arch_df.empty:
                    all_frames.append(to_lake_rows(arch_df, instrument=instrument, quality_flag="backfill"))
                api_tail = api_full[api_full["event_ts_utc"].dt.date >= API_START_DAY]
                tail_flag = "backfill" if last_days[instrument] is None else "ok"
                if not api_tail.empty:
                    all_frames.append(to_lake_rows(api_tail, instrument=instrument, quality_flag=tail_flag))
            bytes_downloaded = reader.bytes_downloaded
        finally:
            if owns:
                client.close()
    else:
        for market, instrument, _, _ in pairs:
            last = last_days[instrument]
            is_first = last is None
            since = API_START_DAY if is_first else max(API_START_DAY, last - timedelta(days=INCREMENTAL_LOOKBACK_DAYS))
            api_df = fetch_api_daily(market, now_utc=now_utc, since_day=since, client_factory=api_client_factory)
            if not api_df.empty:
                all_frames.append(to_lake_rows(api_df, instrument=instrument, quality_flag="backfill" if is_first else "ok"))

    if not all_frames:
        return None
    combined = pd.concat(all_frames, ignore_index=True)
    return cs.append_batch(
        "raw_exchange",
        combined,
        knowledge_ts_utc=None,
        source_version_base=SOURCE_VERSION,
        run_meta={
            "dataset_id": DATASET_ID,
            "provider": PROVIDER,
            "archive_csv_sha256": csv_sha256,
            "archive_bytes_downloaded": bytes_downloaded,
            "seam_shared_days": seam_days,
        },
        series_classes=SERIES_CLASSES,
        series_meta=_series_meta(),
    )


def run(
    ctx: JobContext,
    *,
    api_client_factory: Callable[[], httpx.Client] | None = None,
) -> DatasetRunResult:
    """Supervisor entry point for daily Kraken tail updates (archive extraction is explicit/one-time)."""
    try:
        result = ingest_archive_and_tail(now_utc=ctx.now_utc, api_client_factory=api_client_factory)
    except KrakenHistoryError as exc:
        return DatasetRunResult(status="unavailable", reason=str(exc), error_code="kraken_history_error", updated=False)
    except Exception as exc:  # noqa: BLE001 - fail closed on store read error without fetching
        return DatasetRunResult(status="unavailable", reason=f"store_error: {type(exc).__name__}: {exc}", error_code="lake_read_error", updated=False)
    if result is None:
        return DatasetRunResult(status="ok", reason="no_new_closed_bars", updated=False)
    return DatasetRunResult(
        status="ok" if result.status == "ok" else "degraded",
        reason=f"inserted={result.rows_inserted} seen={result.rows_seen}",
        updated=result.rows_inserted > 0,
    )
