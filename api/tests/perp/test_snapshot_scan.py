"""Strict bounded S2 snapshot scan contracts; synthetic temporary roots only."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from api.data.perp.paths import hl_snapshot_path
from api.data.perp.snapshot_scan import (
    MAX_CANDIDATE_MONTHS,
    MAX_PHYSICAL_RECORD_BYTES,
    MAX_RAW_BYTES,
    MAX_RECORDS,
    StoreIntegrityError,
    candidate_months,
    scan_snapshots,
)

UTC = dt.timezone.utc
SOURCE = "hyperliquid:metaAndAssetCtxs"


def _row(stamp: str, *, coin: str = "BTC", ctx: dict | None = None, **extra) -> bytes:
    value = {
        "v": 1, "collected_at_utc": stamp, "coin": coin, "source": SOURCE,
        "ctx": ctx if ctx is not None else {
            "openInterest": "10", "premium": "0.001", "funding": "-0.002",
            "impactPxs": ["99", "101"],
        },
    }
    value.update(extra)
    return (json.dumps(value, separators=(",", ":")) + "\n").encode("utf-8")


def _put(month: str, *rows: bytes, coin: str = "BTC") -> Path:
    path = hl_snapshot_path(coin, month)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(rows))
    return path


def _scan(start="2026-01-01", end="2026-01-09", closed=dt.date(2026, 1, 9), coin="BTC"):
    return scan_snapshots(coin, closed, dt.date.fromisoformat(start), dt.date.fromisoformat(end))
def _nested_arrays(levels: int):
    value = []
    for _ in range(levels - 1):
        value = [value]
    return value


def _row_with_depth(array_levels: int) -> bytes:
    context = {
        "openInterest": "10", "premium": "0.001", "funding": "-0.002",
        "impactPxs": ["99", "101"], "ignored": _nested_arrays(array_levels),
    }
    return _row("2026-01-02T23:55:00Z", ctx=context)


def test_json_container_depth_64_is_accepted():
    # The envelope and ctx objects are levels 1 and 2.
    _put("2026-01", _row_with_depth(62))
    assert _scan().series["hl_open_interest"].latest.value == 10.0


def test_json_container_depth_65_is_rejected():
    # The empty innermost array still counts as a container at level 65.
    _put("2026-01", _row_with_depth(63))
    with pytest.raises(StoreIntegrityError):
        _scan()

def test_json_recursion_overflow_is_store_integrity_error():
    nested = b"[" * 1_100 + b"]" * 1_100
    row = (
        b'{"v":1,"collected_at_utc":"2026-01-02T23:55:00Z",'
        b'"coin":"BTC","source":"hyperliquid:metaAndAssetCtxs","ctx":{"ignored":'
        + nested + b"}}\n"
    )
    _put("2026-01", row)
    with pytest.raises(StoreIntegrityError):
        _scan()



def test_candidate_month_count_is_arithmetic_and_bounded():
    months = candidate_months(dt.date(2200, 12, 31))
    assert len(months) == MAX_CANDIDATE_MONTHS == 2_413
    assert months[0] == "2000-01" and months[-1] == "2201-01"
def test_closed_through_beyond_supported_horizon_rejects_before_path_construction(monkeypatch):
    from api.data.perp import snapshot_scan

    def forbidden(*_args, **_kwargs):
        pytest.fail("horizon validation must precede every candidate path check")

    monkeypatch.setattr(snapshot_scan, "hl_snapshot_path", forbidden)
    with pytest.raises(StoreIntegrityError):
        snapshot_scan.scan_snapshots(
            "BTC", dt.date(2201, 1, 1), dt.date(2026, 1, 1), dt.date(2026, 1, 1)
        )


def test_scan_keeps_mixed_timestamp_tie_later_physical_line_and_projects_only():
    _put(
        "2026-01",
        _row("2026-01-02T23:55:00Z", ctx={"openInterest": "10", "premium": "0.1", "funding": "0", "impactPxs": ["99", "101"]}),
        _row("2026-01-02T23:55:00.000000Z", ctx={"openInterest": "11", "premium": "0.2", "funding": "0.3", "impactPxs": ["100", "102"]}),
    )
    result = _scan("2026-01-01", "2026-01-03")
    assert result.projected_days <= 33
    assert result.series["hl_open_interest"].points[dt.date(2026, 1, 2)].value == 11.0
    assert result.series["hl_premium"].latest.as_of_utc == dt.datetime(2026, 1, 2, 23, 55, tzinfo=UTC)
    assert result.series["hl_premium"].points[dt.date(2026, 1, 2)].value == 0.2


def test_exact_midnight_in_next_month_wins_prior_close_day():
    _put("2026-01", _row("2026-01-31T23:55:00.000000Z", ctx={"openInterest": "10", "premium": "0.1", "funding": "0", "impactPxs": ["99", "101"]}))
    _put("2026-02", _row("2026-02-01T00:00:00.000000Z", ctx={"openInterest": "12", "premium": "0.4", "funding": "0.5", "impactPxs": ["100", "104"]}))
    result = scan_snapshots("BTC", dt.date(2026, 2, 1), dt.date(2026, 1, 31), dt.date(2026, 1, 31))
    point = result.series["hl_premium"].points[dt.date(2026, 1, 31)]
    assert point.value == 0.4
    assert point.as_of_utc == dt.datetime(2026, 2, 1, tzinfo=UTC)


@pytest.mark.parametrize("stamp", [
    "2026-01-02T23:55:00.0Z", "2026-01-02T23:55:00.00000Z",
    "2026-01-02T23:55:00.0000000Z", "2026-01-02T23:55:00+00:00",
    "٢٠٢٦-01-02T23:55:00Z",
])
def test_noncanonical_snapshot_timestamp_is_store_integrity_error(stamp):
    _put("2026-01", _row(stamp))
    with pytest.raises(StoreIntegrityError):
        _scan()


@pytest.mark.parametrize("raw", [
    b'{"v":1,"v":1}\n',
    _row("2026-01-02T23:55:00Z", unknown="nope"),
    _row("2026-01-02T23:55:00Z", v=True),
    _row("2026-01-02T23:55:00Z", coin="ETH"),
    _row("2026-01-02T23:55:00Z", source="other"),
    b"{bad json}\n",
])
def test_invalid_envelope_and_json_fail_closed(raw):
    _put("2026-01", raw)
    with pytest.raises(StoreIntegrityError):
        _scan()


def test_selected_invalid_fields_are_input_gaps_and_unknown_ctx_is_discarded():
    _put("2026-01", _row("2026-01-02T23:55:00.000000Z", ctx={
        "openInterest": "0", "premium": None, "funding": "1e101",
        "impactPxs": ["1", 2], "unrelated": {"raw": "discard"},
    }))
    result = _scan()
    assert result.series["hl_open_interest"].points[dt.date(2026, 1, 2)].value is None
    assert result.series["hl_premium"].points[dt.date(2026, 1, 2)].value is None
    assert result.series["hl_funding_snapshot"].points[dt.date(2026, 1, 2)].value is None
    assert result.series["hl_impact_spread"].points[dt.date(2026, 1, 2)].value is None
    assert all("unrelated" not in repr(series) for series in result.series.values())


def test_file_month_mismatch_is_store_integrity_error():
    _put("2026-01", _row("2026-02-01T00:00:00.000000Z"))
    with pytest.raises(StoreIntegrityError):
        _scan()


def test_unterminated_record_counts_once_but_blank_line_is_invalid():
    _put("2026-01", _row("2026-01-02T23:55:00Z").rstrip(b"\n"))
    result = _scan()
    assert result.series["hl_premium"].latest is not None
    path = hl_snapshot_path("BTC", "2026-01")
    path.write_bytes(_row("2026-01-02T23:55:00Z") + b"\n")
    with pytest.raises(StoreIntegrityError):
        _scan()


def test_global_byte_record_and_physical_row_caps_are_exact():
    assert MAX_RAW_BYTES == 256 * 1024 * 1024
    assert MAX_RECORDS == 250_000
    assert MAX_PHYSICAL_RECORD_BYTES == 131_072
    assert MAX_CANDIDATE_MONTHS == 2_413
    raw = _row("2026-01-02T23:55:00Z")
    monkeypatch = pytest.MonkeyPatch()
    try:
        monkeypatch.setattr("api.data.perp.snapshot_scan.MAX_RAW_BYTES", len(raw))
        _put("2026-01", raw)
        _scan()
        monkeypatch.setattr("api.data.perp.snapshot_scan.MAX_RAW_BYTES", len(raw) - 1)
        with pytest.raises(StoreIntegrityError):
            _scan()
    finally:
        monkeypatch.undo()


def test_history_summary_exceeds_projection_without_retaining_full_history():
    first = dt.date(2000, 1, 1)
    count = 5_050
    by_month: dict[str, list[bytes]] = {}
    for offset in range(count):
        day = first + dt.timedelta(days=offset)
        stamp = dt.datetime.combine(day, dt.time(23, 55), UTC).strftime("%Y-%m-%dT%H:%M:%S.000000Z")
        by_month.setdefault(day.strftime("%Y-%m"), []).append(_row(stamp))
    for month, rows in by_month.items():
        _put(month, *rows)
    closed = first + dt.timedelta(days=count - 1)
    result = scan_snapshots("BTC", closed, closed - dt.timedelta(days=2), closed)
    summary = result.series["hl_premium"]
    assert summary.first_non_null == first
    assert summary.latest.date == closed

@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_physical_record_cap_counts_line_ending_and_detects_one_byte_over(ending):
    value = json.loads(_row("2026-01-02T23:55:00Z"))
    value["ctx"]["ignored"] = ""
    base = json.dumps(value, separators=(",", ":")).encode("utf-8")
    padding = MAX_PHYSICAL_RECORD_BYTES - len(base) - len(ending)
    assert padding > 0
    value["ctx"]["ignored"] = "x" * padding
    raw = json.dumps(value, separators=(",", ":")).encode("utf-8") + ending
    assert len(raw) == MAX_PHYSICAL_RECORD_BYTES
    _put("2026-01", raw)
    _scan()
    value["ctx"]["ignored"] += "x"
    too_long = json.dumps(value, separators=(",", ":")).encode("utf-8") + ending
    assert len(too_long) == MAX_PHYSICAL_RECORD_BYTES + 1
    _put("2026-01", too_long)
    with pytest.raises(StoreIntegrityError):
        _scan()


def test_request_byte_cap_reads_only_one_overflow_sentinel(monkeypatch):
    from api.data.perp import snapshot_scan

    _put("2026-01", b"x" * 100)
    original_open_file = snapshot_scan.open_file
    consumed = 0

    class CountingFile:
        def __init__(self, path, mode, root):
            self.context = original_open_file(path, mode, root=root)
            self.stream = None

        def __enter__(self):
            self.stream = self.context.__enter__()
            return self

        def __exit__(self, exc_type, exc, tb):
            return self.context.__exit__(exc_type, exc, tb)

        def readline(self, limit):
            nonlocal consumed
            raw = self.stream.readline(limit)
            consumed += len(raw)
            return raw

    def counted_open_file(path, mode="rb", *, root=None):
        return CountingFile(path, mode, root)

    monkeypatch.setattr(snapshot_scan, "open_file", counted_open_file)
    monkeypatch.setattr(snapshot_scan, "MAX_RAW_BYTES", 3)
    with pytest.raises(StoreIntegrityError):
        _scan()
    assert consumed == 4


def test_global_record_count_cap_rejects_record_beyond_exact_limit(monkeypatch):
    from api.data.perp import snapshot_scan

    row = _row("2026-01-02T23:55:00Z")
    _put("2026-01", row)
    monkeypatch.setattr(snapshot_scan, "MAX_RECORDS", 1)
    _scan()
    _put("2026-01", row, row)
    with pytest.raises(StoreIntegrityError):
        _scan()
