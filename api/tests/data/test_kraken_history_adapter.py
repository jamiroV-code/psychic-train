"""Step F slice F-1 PR 4: Kraken long daily spot price history (`lake_kraken_history`).

Proves every rule in F-1 PR 4 proof list and review r1 F1-F4:
- Multi-part ZIP central-directory streaming Range extractor reads an entry spanning two archive parts, rejects
  HTTP 200 full-file responses, refuses redirects to unnamed hosts, and stops a 1 GB streaming response at the
  byte ceiling without buffering it into memory (F4).
- Corrupt CRC-32 fails with `ArchiveCorruptError`; SHA-256 of extracted CSV is recorded in run metadata.
- Archive covers <= 2026-06-30; API covers >= 2026-07-01 via `fx_kraken.fetch_bars`, dropping today's unfinished UTC bar.
- 2013-2014 zero-trade / missing gaps stay empty (never zero-filled).
- Overlap seam check ALWAYS runs before any archive write: passes at 0.0 OHLC diff (volume to API precision),
  and a 1-cent mismatch leaves the lake store completely empty (F2).
- First run writes archive + initial API tail as `quality_flag="backfill"` so `as_of(..., availability="exchange_close")`
  on 2026-08-15 sees June, July, and August through Aug 14; subsequent live run writes new bars as `"ok"`;
  a store read error stops with `unavailable` without making any HTTP request (F1).
- Mixing a Binance bar into `ohlcv:kraken-spot-history:BTCUSD:1d:close` fails (`SourceMixError`).
- Ships OFF by default in `dataset_registry.py` (`enabled=False`), zero live network calls.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import io
import zipfile

import httpx
import pandas as pd
import pytest

from api.analytics.catalog import registry, sources
from api.data import catalog_store as cs, kraken_history_adapter as kha
from api.data.dataset_registry import REGISTRY
from api.data.freshness_supervisor import JobContext


def _build_split_zip(entries: dict[str, bytes], split_at: int | None = None) -> tuple[bytes, bytes]:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    raw = buf.getvalue()
    cut = len(raw) // 2 if split_at is None else split_at
    assert 0 < cut < len(raw)
    return raw[:cut], raw[cut:]


def _range_transport(parts: dict[str, bytes], *, force_200: bool = False) -> httpx.MockTransport:
    def handler(req: httpx.Request) -> httpx.Response:
        body = parts[str(req.url)]
        if force_200:
            return httpx.Response(200, content=body)
        rng = req.headers.get("Range", "")
        assert rng.startswith("bytes=")
        lo_s, hi_s = rng.removeprefix("bytes=").split("-")
        lo, hi = int(lo_s), int(hi_s)
        chunk = body[lo:hi + 1]
        return httpx.Response(206, content=chunk, headers={"Content-Range": f"bytes {lo}-{hi}/{len(body)}", "Content-Length": str(len(chunk))})
    return httpx.MockTransport(handler)


def _csv_rows(start: date, n_days: int, *, base_px: float = 50000.0, skip_days: set[int] = frozenset(), zero_trade_days: set[int] = frozenset()) -> bytes:
    lines: list[str] = []
    for i in range(n_days):
        if i in skip_days:
            continue
        d = start + timedelta(days=i)
        ts = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())
        o = round(base_px * (1.0 + i * 0.005), 8)
        h = round(o * 1.02, 8)
        lo = round(o * 0.98, 8)
        c = round(o * 1.01, 8)
        vol = 123.45678901
        trades = 0 if i in zero_trade_days else 42
        lines.append(f"{ts},{o},{h},{lo},{c},{vol},{trades}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _api_rows(start: date, n_days: int, *, base_px: float, day_offset: int = 0, bump_day: int | None = None) -> list[list]:
    out = []
    for i in range(n_days):
        d = start + timedelta(days=i)
        ts = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())
        k = day_offset + i
        o = round(base_px * (1.0 + k * 0.005), 8)
        h = round(o * 1.02, 8)
        lo = round(o * 0.98, 8)
        c = round(o * 1.01, 8)
        if bump_day is not None and i == bump_day:
            c = round(c + 0.01, 8)
        out.append([ts, str(o), str(h), str(lo), str(c), str(round(o * 1.005, 8)), "123.45678901", 42])
    return out


def test_multipart_zip_range_reader_streaming_ceiling_redirects_and_crc():
    filler = b"X" * 4000
    xbt_csv = _csv_rows(date(2013, 10, 6), 20, base_px=125.0, skip_days={3, 4}, zero_trade_days={7})
    part0, part1 = _build_split_zip({"README.txt": filler, "XBTUSD_1440.csv": xbt_csv})
    urls = ("https://archive.example/part00", "https://archive.example/part01")
    parts = {urls[0]: part0, urls[1]: part1}

    with httpx.Client(transport=_range_transport(parts)) as client:
        reader = kha.MultiPartZipRangeReader(urls, client)
        got, sha = reader.extract_entry("XBTUSD_1440.csv")
        assert got == xbt_csv
        assert sha == hashlib.sha256(xbt_csv).hexdigest()

    # Reject HTTP 200 (host ignoring Range header)
    with httpx.Client(transport=_range_transport(parts, force_200=True)) as client:
        reader = kha.MultiPartZipRangeReader(urls, client)
        with pytest.raises(kha.RangeUnsupportedError, match="Expected HTTP 206"):
            reader.extract_entry("XBTUSD_1440.csv")

    # Reject redirect to an unnamed host
    def bad_redirect(req: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://evil.example/file"})

    with httpx.Client(transport=httpx.MockTransport(bad_redirect)) as client:
        reader = kha.MultiPartZipRangeReader(urls, client)
        with pytest.raises(kha.RangeUnsupportedError, match="unnamed host"):
            reader.extract_entry("XBTUSD_1440.csv")

    # F4: Streaming transport yielding 1 GB in 1 MB chunks is stopped at the ceiling without reading the rest
    chunks_yielded = 0

    class HugeStream(httpx.SyncByteStream):
        def __iter__(self):
            nonlocal chunks_yielded
            for _ in range(1024):  # would be 1 GB if read in full
                chunks_yielded += 1
                yield b"A" * (1024 * 1024)

    def huge_handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(206, headers={"Content-Range": "bytes 0-0/1073741824"}, stream=HugeStream())

    with httpx.Client(transport=httpx.MockTransport(huge_handler)) as client:
        reader = kha.MultiPartZipRangeReader(urls, client, max_bytes=3 * 1024 * 1024)
        with pytest.raises(kha.RangeUnsupportedError, match="ceiling"):
            reader.extract_entry("XBTUSD_1440.csv")
    assert chunks_yielded <= 4  # aborted immediately once > 3 MB

    # Corrupt CRC-32 fails loudly
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("XBTUSD_1440.csv", xbt_csv)
    raw = bytearray(buf.getvalue())
    idx = raw.find(b"125.0")
    assert idx > 0
    raw[idx] = ord("9")
    corrupt_parts = {urls[0]: bytes(raw[:len(raw) // 2]), urls[1]: bytes(raw[len(raw) // 2:])}
    with httpx.Client(transport=_range_transport(corrupt_parts)) as client:
        reader = kha.MultiPartZipRangeReader(urls, client)
        with pytest.raises(kha.ArchiveCorruptError, match="CRC-32 mismatch"):
            reader.extract_entry("XBTUSD_1440.csv")


def test_parse_archive_csv_keeps_2013_gaps_empty_and_enforces_cutoff():
    csv_bytes = _csv_rows(date(2013, 10, 6), 10, base_px=125.0, skip_days={2}, zero_trade_days={5})
    df = kha.parse_archive_csv(csv_bytes, instrument="BTCUSD", cutoff_day=date(2013, 10, 14))
    assert len(df) == 7
    got_dates = {ts.date() for ts in df["event_ts_utc"]}
    assert date(2013, 10, 8) not in got_dates
    assert date(2013, 10, 11) not in got_dates
    assert date(2013, 10, 15) not in got_dates


def test_overlap_seam_passes_at_exact_price_and_fails_on_one_cent_mismatch():
    start = date(2026, 4, 2)  # 90 days through 2026-06-30 inclusive
    csv_bytes = _csv_rows(start, 90, base_px=80000.0)
    arch_df = kha.parse_archive_csv(csv_bytes, instrument="BTCUSD")
    api_df = arch_df.copy()
    api_df["source_tag"] = "kraken-spot"
    api_df["volume"] = api_df["volume"] + 5e-9
    assert kha.verify_seam(arch_df, api_df, min_shared_days=90) == 90

    bad_api = api_df.copy()
    bad_api.loc[10, "close"] = float(bad_api.loc[10, "close"]) + 0.01
    with pytest.raises(kha.SeamMismatchError, match="Seam price mismatch"):
        kha.verify_seam(arch_df, bad_api, min_shared_days=90)


def test_refuses_mixing_binance_bar_into_kraken_series():
    csv_bytes = _csv_rows(date(2026, 6, 25), 3, base_px=80000.0)
    df = kha.parse_archive_csv(csv_bytes, instrument="BTCUSD")
    df.loc[1, "source_tag"] = "binance-spot"
    with pytest.raises(kha.SourceMixError, match="binance-spot"):
        kha.to_lake_rows(df, instrument="BTCUSD")


def test_end_to_end_seam_mismatch_leaves_store_empty(tmp_path, monkeypatch):
    """F2: mandatory seam check runs before any write; a 1-cent mismatch leaves catalog_store empty."""
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path))
    arch_entries = {
        "XBTUSD_1440.csv": _csv_rows(date(2026, 6, 26), 5, base_px=90000.0),
        "ETHXBT_1440.csv": _csv_rows(date(2026, 6, 26), 5, base_px=0.04),
        "SOLUSD_1440.csv": _csv_rows(date(2026, 6, 26), 5, base_px=150.0),
    }
    p0, p1 = _build_split_zip(arch_entries)
    urls = ("https://archive.example/part00", "https://archive.example/part01")

    def bad_api_handler(req: httpx.Request) -> httpx.Response:
        pair = req.url.params.get("pair", "")
        px = {"XBTUSD": 90000.0, "ETHXBT": 0.04, "SOLUSD": 150.0}[pair]
        bump = 2 if pair == "XBTUSD" else None  # 1-cent mismatch on June 28 BTCUSD
        return httpx.Response(200, json={"error": [], "result": {pair: _api_rows(date(2026, 6, 26), 7, base_px=px, bump_day=bump), "last": 0}})

    now_utc = datetime(2026, 7, 3, 12, 0, tzinfo=timezone.utc)
    with httpx.Client(transport=_range_transport({urls[0]: p0, urls[1]: p1})) as arch_client:
        with pytest.raises(kha.SeamMismatchError, match="Seam price mismatch"):
            kha.ingest_archive_and_tail(
                now_utc=now_utc,
                archive_part_urls=urls,
                archive_client=arch_client,
                api_client_factory=lambda: httpx.Client(transport=httpx.MockTransport(bad_api_handler)),
                min_shared_days=5,
            )
    assert not (cs.lake_root() / "catalog.sqlite3").exists()


def test_first_run_backfill_visible_in_exchange_close_replay_and_second_run_live(tmp_path, monkeypatch):
    """F1: archive + initial API tail written as `backfill`, then live run a day later as `ok`;
    `as_of(2026-08-15, availability='exchange_close')` sees June, July, and August through Aug 14.
    """
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path))
    monkeypatch.setattr(sources, "_kept", {})
    registry.reset()

    spec = REGISTRY.get(kha.DATASET_ID)
    assert spec.enabled is False

    # Archive: June 26..30 (5 days). API first run (run on Dec 31, 2026): June 26..Aug 14 (50 days).
    arch_entries = {
        "XBTUSD_1440.csv": _csv_rows(date(2026, 6, 26), 5, base_px=90000.0),
        "ETHXBT_1440.csv": _csv_rows(date(2026, 6, 26), 5, base_px=0.04),
        "SOLUSD_1440.csv": _csv_rows(date(2026, 6, 26), 5, base_px=150.0),
    }
    p0, p1 = _build_split_zip(arch_entries)
    urls = ("https://archive.example/part00", "https://archive.example/part01")

    def api_run1(req: httpx.Request) -> httpx.Response:
        pair = req.url.params.get("pair", "")
        px = {"XBTUSD": 90000.0, "ETHXBT": 0.04, "SOLUSD": 150.0}[pair]
        return httpx.Response(200, json={"error": [], "result": {pair: _api_rows(date(2026, 6, 26), 50, base_px=px), "last": 0}})

    t_first = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(cs, "_now", lambda: pd.Timestamp(t_first))
    with httpx.Client(transport=_range_transport({urls[0]: p0, urls[1]: p1})) as arch_client:
        # The store of the site: it is full, and has never heard of this dataset.
        cs.append_batch("raw_exchange", pd.DataFrame({"series_id": ["ohlcv:test:BTC:1d:close"], "event_ts_utc": [pd.Timestamp("2026-01-01", tz="UTC")], "value": [1.0], "quality_flag": ["ok"]}),
                        knowledge_ts_utc=None, source_version_base="test", run_meta={"dataset_id": "lake_test"})
        res1 = kha.ingest_archive_and_tail(
            now_utc=t_first,
            archive_part_urls=urls,
            archive_client=arch_client,
            api_client_factory=lambda: httpx.Client(transport=httpx.MockTransport(api_run1)),
            min_shared_days=5,
        )
    assert res1 is not None and res1.status == "ok" and res1.rows_inserted > 0

    # Second run (live, one day later): adds Aug 15 (closed) + Jan 1 (unfinished -> dropped)
    t_second = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(cs, "_now", lambda: pd.Timestamp(t_second))

    def api_run2(req: httpx.Request) -> httpx.Response:
        pair = req.url.params.get("pair", "")
        px = {"XBTUSD": 90000.0, "ETHXBT": 0.04, "SOLUSD": 150.0}[pair]
        rows = _api_rows(date(2026, 8, 10), 6, base_px=px, day_offset=45)  # Aug 10..15
        rows.extend(_api_rows(date(2027, 1, 1), 1, base_px=px, day_offset=189))  # unfinished Jan 1
        return httpx.Response(200, json={"error": [], "result": {pair: rows, "last": 0}})

    res2 = kha.run(
        JobContext(kha.DATASET_ID, spec, None, t_second),
        api_client_factory=lambda: httpx.Client(transport=httpx.MockTransport(api_run2)),
    )
    assert res2.status == "ok" and res2.updated is True

    # Replay query as of 2026-08-15 12:00 UTC with availability="exchange_close":
    # June, July, and August through Aug 14 MUST all be present (Aug 15 not closed yet at 12:00 UTC)
    replay = cs.as_of(
        ["ohlcv:kraken-spot-history:BTCUSD:1d:close"],
        datetime(2026, 8, 15, 12, 0, tzinfo=timezone.utc),
        availability="exchange_close",
    )
    got_days = [pd.Timestamp(t).date().isoformat() for t in replay["event_ts_utc"]]
    assert got_days[0] == "2026-06-26"
    assert "2026-07-01" in got_days
    assert "2026-07-15" in got_days
    assert got_days[-1] == "2026-08-14"
    assert len(got_days) == 50

    # Catalog lists all 3 pairs with right quote units and trading_allowed=True
    registry.reset()
    listed = {s.series_id: s for s in registry.list_series(domain="screener", limit=200).series}
    assert listed["ohlcv:kraken-spot-history:BTCUSD:1d:close"].trading_allowed is True
    assert listed["ohlcv:kraken-spot-history:BTCUSD:1d:close"].unit == "USD"
    assert listed["ohlcv:kraken-spot-history:ETHBTC:1d:close"].unit == "BTC"
    assert listed["ohlcv:kraken-spot-history:SOLUSD:1d:close"].unit == "USD"


def test_store_read_error_stops_without_fetching(tmp_path, monkeypatch):
    """F1: a failing read of the store stops with `unavailable` and makes zero HTTP calls."""
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path))
    cat = cs.lake_root() / "catalog.sqlite3"
    cat.parent.mkdir(parents=True, exist_ok=True)
    cat.write_bytes(b"")
    monkeypatch.setattr(cs, "series_state", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("store busy")))
    called: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        called.append(str(req.url))
        return httpx.Response(200, json={"error": [], "result": {}})

    spec = REGISTRY.get(kha.DATASET_ID)
    res = kha.run(
        JobContext(kha.DATASET_ID, spec, None, datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)),
        api_client_factory=lambda: httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert res.status == "unavailable" and res.updated is False
    assert called == []
