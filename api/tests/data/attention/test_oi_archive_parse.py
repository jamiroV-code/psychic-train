"""Step 3: pure Binance Vision metrics archive parser tests (C-1, C-2)."""

from __future__ import annotations

import io
import zipfile
from datetime import date, datetime, timedelta, timezone

import pytest

from api.data.perp.sources.binance_bulk import METRICS_COLUMNS
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _make_metrics_csv(rows: list[tuple[str, ...]], *, header: bool = True) -> bytes:
    buf = io.StringIO()
    if header:
        buf.write(",".join(METRICS_COLUMNS) + "\n")
    for r in rows:
        buf.write(",".join(r) + "\n")
    return buf.getvalue().encode("utf-8")


def _zip_member(name: str, payload: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(name, payload)
    return buf.getvalue()


def _day_rows(
    day: date,
    market: str,
    count: int,
    *,
    last_oi: str = "12345.5",
    last_oi_val: str = "9876543.25",
    other_oi: str = "100.0",
    other_oi_val: str = "50000.0",
) -> list[tuple[str, ...]]:
    start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    out: list[tuple[str, ...]] = []
    for i in range(count):
        ts = start + timedelta(minutes=5 * i)
        oi = last_oi if i == count - 1 else other_oi
        oi_val = last_oi_val if i == count - 1 else other_oi_val
        out.append((
            ts.strftime("%Y-%m-%d %H:%M:%S"),
            market,
            oi,
            oi_val,
            "1.1",
            "1.2",
            "1.3",
            "1.4",
        ))
    return out


def test_day_value_is_last_row_before_midnight():
    from api.data.attention import oi_archive_parse

    d1 = date(2026, 10, 1)
    d2 = date(2026, 10, 2)
    rows = _day_rows(d1, "BTCUSDT", 288, last_oi="500.0", last_oi_val="42000000.5")
    rows += _day_rows(d2, "BTCUSDT", 200, last_oi="510.0", last_oi_val="43000000.0")
    raw_zip = _zip_member("BTCUSDT-metrics-2026-10.csv", _make_metrics_csv(rows))

    days = oi_archive_parse.parse_archive_zip(raw_zip, "BTCUSDT-metrics-2026-10.csv", "BTCUSDT")
    assert len(days) == 2
    assert days[0].day == d1
    assert days[0].oi_usd == pytest.approx(42000000.5)
    assert days[0].base_oi == pytest.approx(500.0)
    assert days[0].scale == 1
    assert days[0].row_count == 288
    assert days[1].day == d2
    assert days[1].oi_usd == pytest.approx(43000000.0)
    assert days[1].row_count == 200


def test_day_with_199_rows_is_skipped():
    from api.data.attention import oi_archive_parse

    rows = _day_rows(date(2026, 10, 3), "ETHUSDT", 199)
    raw_zip = _zip_member("ETHUSDT-metrics-2026-10-03.csv", _make_metrics_csv(rows))

    days = oi_archive_parse.parse_archive_zip(raw_zip, "ETHUSDT-metrics-2026-10-03.csv", "ETHUSDT")
    assert days == []


def test_alias_market_1000pepe_computes_base_oi_and_scale():
    from api.data.attention import oi_archive_parse

    rows = _day_rows(date(2026, 10, 4), "1000PEPEUSDT", 210, last_oi="2500.0", last_oi_val="7500000.0")
    raw_zip = _zip_member("1000PEPEUSDT-metrics-2026-10-04.csv", _make_metrics_csv(rows))

    days = oi_archive_parse.parse_archive_zip(raw_zip, "1000PEPEUSDT-metrics-2026-10-04.csv", "1000PEPEUSDT")
    assert len(days) == 1
    assert days[0].scale == 1000
    assert days[0].base_oi == pytest.approx(2_500_000.0)
    assert days[0].oi_usd == pytest.approx(7_500_000.0)


@pytest.mark.parametrize(
    "bad_oi,bad_val",
    [
        ("NaN", "1000.0"),
        ("100.0", "Infinity"),
        ("-5.0", "1000.0"),
        ("100.0", "-1.0"),
        ("100.0", "0.0"),
    ],
    ids=["nan-base", "inf-val", "neg-base", "neg-val", "zero-val"],
)
def test_non_finite_or_negative_values_are_refused(bad_oi, bad_val):
    from api.data.attention import oi_archive_parse

    rows = _day_rows(date(2026, 10, 5), "SOLUSDT", 205, last_oi=bad_oi, last_oi_val=bad_val)
    raw_zip = _zip_member("SOLUSDT-metrics-2026-10-05.csv", _make_metrics_csv(rows))

    with pytest.raises(ValueError):
        oi_archive_parse.parse_archive_zip(raw_zip, "SOLUSDT-metrics-2026-10-05.csv", "SOLUSDT")


def test_rows_of_other_symbols_are_ignored():
    from api.data.attention import oi_archive_parse

    d = date(2026, 10, 6)
    btc_rows = _day_rows(d, "BTCUSDT", 200, last_oi="300.0", last_oi_val="25000000.0")
    eth_rows = _day_rows(d, "ETHUSDT", 25, last_oi="999.0", last_oi_val="99999999.0")
    raw_zip = _zip_member("BTCUSDT-metrics-2026-10-06.csv", _make_metrics_csv(eth_rows + btc_rows))

    days = oi_archive_parse.parse_archive_zip(raw_zip, "BTCUSDT-metrics-2026-10-06.csv", "BTCUSDT")
    assert len(days) == 1
    assert days[0].day == d
    assert days[0].oi_usd == pytest.approx(25000000.0)
    assert days[0].row_count == 200
