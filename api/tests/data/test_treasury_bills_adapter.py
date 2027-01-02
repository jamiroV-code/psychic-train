"""Step F slice F-1 PR 3: US Treasury Bills net issuance (`lake_treasury_bills`).

Proves:
- Exact math: `Issues(Regular Series) + Issues(Cash Management Series) - Redemptions`, negative `Issues` corrections
  accepted (`-13`, `-5`), corrupt/null amounts and incomplete days rejected (never substituting `0`).
- Missing calendar days (weekends/holidays) stay absent (never `0`).
- Publication clock: 16:00 `America/New_York` on the next US business day in both EST (21:00 UTC) and EDT (20:00 UTC);
  Friday's value is not known before Monday 16:00 NY.
- Single vintage class `immutable_snapshot` (F1): backfill rows carry `quality_flag="backfill"` and
  `knowledge_ts_utc = commit time` so `as_of` 1 day before first download returns 0 rows, `as_of` 1 minute after
  returns full history, and `latest` returns full history; subsequent live daily capture writes `quality_flag="ok"`.
- Step 2 catalog exposure (`trading_allowed=True`, `immutable_snapshot`) + causal 4-week (20d) and 13-week (65d)
  rolling sums via `rolling_sum`.
- Off by default in `dataset_registry.py` (`enabled=False`), zero live network calls.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import httpx
import numpy as np
import pandas as pd
import pytest

from api.analytics.catalog import registry, sources
from api.analytics.transforms.base import Frame
from api.analytics.transforms.causal import rolling
from api.data import catalog_store as cs, treasury_bills_adapter as tba
from api.data.dataset_registry import REGISTRY
from api.data.freshness_supervisor import JobContext


def _dts_day(day: str, regular: str, cash_mgmt: str | None, redemptions: str) -> list[dict]:
    rows = [
        {
            "record_date": day,
            "transaction_type": "Issues",
            "security_market": "Marketable",
            "security_type": "Bills",
            "security_type_desc": "Regular Series",
            "transaction_today_amt": regular,
        },
        {
            "record_date": day,
            "transaction_type": "Redemptions",
            "security_market": "Marketable",
            "security_type": "Bills",
            "security_type_desc": "null",
            "transaction_today_amt": redemptions,
        },
    ]
    if cash_mgmt is not None:
        rows.insert(1, {
            "record_date": day,
            "transaction_type": "Issues",
            "security_market": "Marketable",
            "security_type": "Bills",
            "security_type_desc": "Cash Management Series",
            "transaction_today_amt": cash_mgmt,
        })
    return rows


def test_parse_net_issuance_math_negative_corrections_and_rejects_corrupt():
    records = [
        *_dts_day("2026-12-22", "292196", "40000", "312801"),  # 292196 + 40000 - 312801 = +19395
        *_dts_day("2026-12-23", "-5", "0", "100"),             # negative Issues correction: -105
        *_dts_day("2026-12-28", "-13", None, "200"),           # negative Issues (-13), no CMB row: -213
    ]
    df = tba.parse_net_issuance(records)
    assert df["record_date"].tolist() == ["2026-12-22", "2026-12-23", "2026-12-28"]
    assert df["net_issuance_usd_m"].tolist() == [19395.0, -105.0, -213.0]
    # Missing days (2026-12-24..2026-12-27) stay absent, never 0
    assert "2026-12-25" not in set(df["record_date"])

    # Corrupt / null amount is rejected (never substituted with 0)
    with pytest.raises(tba.PullError, match="null transaction_today_amt"):
        tba.parse_net_issuance(_dts_day("2026-12-22", "null", "0", "100"))
    with pytest.raises(tba.PullError, match="non-numeric"):
        tba.parse_net_issuance(_dts_day("2026-12-22", "N/A", "0", "100"))

    # Missing Redemptions row is rejected (never substituted with 0)
    only_issues = [r for r in _dts_day("2026-12-22", "100", "0", "50") if r["transaction_type"] == "Issues"]
    with pytest.raises(tba.PullError, match="incomplete Bills DTS day"):
        tba.parse_net_issuance(only_issues)


def test_publication_clock_friday_to_monday_est_and_edt():
    # Winter (EST = UTC-5): Friday 2026-01-09 -> Monday 2026-01-12 16:00 EST = 21:00 UTC
    assert tba.publication_ts_utc("2026-01-09") == datetime(2026, 1, 12, 21, 0, tzinfo=timezone.utc)
    # Summer (EDT = UTC-4): Friday 2026-07-10 -> Monday 2026-07-13 16:00 EDT = 20:00 UTC
    assert tba.publication_ts_utc("2026-07-10") == datetime(2026, 7, 13, 20, 0, tzinfo=timezone.utc)
    # Weekday Mon -> Tue
    assert tba.publication_ts_utc("2026-07-13") == datetime(2026, 7, 14, 20, 0, tzinfo=timezone.utc)

    # to_rows drops Friday's row at Monday 20:59 UTC (EST) and admits it at 21:00 UTC
    daily = pd.DataFrame([{"record_date": "2026-01-09", "net_issuance_usd_m": 500.0}])
    before = tba.to_rows(daily, now_utc=datetime(2026, 1, 12, 20, 59, tzinfo=timezone.utc), is_backfill=False)
    at_pub = tba.to_rows(daily, now_utc=datetime(2026, 1, 12, 21, 0, tzinfo=timezone.utc), is_backfill=False)
    assert before.empty
    assert len(at_pub) == 1
    assert at_pub["quality_flag"].iloc[0] == "ok"


def test_immutable_snapshot_backfill_then_live_as_of_and_catalog_rolling_sums(tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path))
    monkeypatch.setattr(sources, "_kept", {})
    registry.reset()

    # Build 70 business days of synthetic DTS data so both 20d (4w) and 65d (13w) rolling sums are non-empty
    bdays = pd.bdate_range("2026-01-05", periods=70)
    page1_records: list[dict] = []
    for i, ts in enumerate(bdays[:-1]):
        page1_records.extend(_dts_day(ts.date().isoformat(), str(1000 + i * 10), "50", "900"))
    live_day = bdays[-1].date().isoformat()
    live_records = _dts_day(live_day, "2000", "100", "1500")  # net = +600

    # 1. Backfill run (clock = 2026-05-01 12:00 UTC, well after first 69 business days)
    t_backfill = datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(cs, "_now", lambda: pd.Timestamp(t_backfill))
    # The store of the site: it is full, and has never heard of this dataset.
    cs.append_batch("raw_exchange", pd.DataFrame({"series_id": ["ohlcv:test:BTC:1d:close"], "event_ts_utc": [pd.Timestamp("2026-01-01", tz="UTC")], "value": [1.0], "quality_flag": ["ok"]}),
                    knowledge_ts_utc=None, source_version_base="test", run_meta={"dataset_id": "lake_test"})

    def backfill_handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": page1_records, "meta": {"total-pages": 1, "total-count": len(page1_records)}})

    spec = REGISTRY.get(tba.DATASET_ID)
    assert spec.enabled is False  # ships OFF by default

    res1 = tba.run(
        JobContext(tba.DATASET_ID, spec, None, t_backfill),
        transport=httpx.MockTransport(backfill_handler),
        sleep=lambda _: None,
    )
    assert res1.status == "ok" and res1.updated is True

    # Single vintage class `immutable_snapshot`:
    # - as_of 1 day before first download returns 0 rows
    # - as_of 1 minute after first download returns all 69 backfill rows
    # - latest returns all 69 rows
    before_dl = cs.as_of([tba.SERIES_ID], t_backfill - timedelta(days=1))
    after_dl = cs.as_of([tba.SERIES_ID], t_backfill + timedelta(minutes=1))
    lat = cs.latest([tba.SERIES_ID])
    assert before_dl.empty
    assert len(after_dl) == 69
    assert set(after_dl["quality_flag"]) == {"backfill"}
    assert len(lat) == 69

    # 2. Live daily run: before live_day's publication instant -> 0 new rows; after -> inserted with quality_flag="ok"
    pub_live = tba.publication_ts_utc(live_day)
    t_early = pub_live - timedelta(minutes=1)
    monkeypatch.setattr(cs, "_now", lambda: pd.Timestamp(t_early))

    def live_handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": live_records, "meta": {"total-pages": 1, "total-count": len(live_records)}})

    res_early = tba.run(
        JobContext(tba.DATASET_ID, spec, None, t_early),
        transport=httpx.MockTransport(live_handler),
        sleep=lambda _: None,
    )
    assert res_early.status == "ok" and res_early.updated is False
    assert len(cs.latest([tba.SERIES_ID])) == 69

    t_live = pub_live + timedelta(minutes=5)
    monkeypatch.setattr(cs, "_now", lambda: pd.Timestamp(t_live))
    res_live = tba.run(
        JobContext(tba.DATASET_ID, spec, None, t_live),
        transport=httpx.MockTransport(live_handler),
        sleep=lambda _: None,
    )
    assert res_live.status == "ok" and res_live.updated is True
    lat2 = cs.latest([tba.SERIES_ID])
    assert len(lat2) == 70
    assert lat2.iloc[-1]["quality_flag"] == "ok"
    assert lat2.iloc[-1]["value"] == pytest.approx(600.0)

    # 3. Step 2 catalog lists it as immutable_snapshot, trading_allowed=True, USD millions
    registry.reset()
    listed = {s.series_id: s for s in registry.list_series(domain="regime", limit=200).series}
    meta = listed[tba.SERIES_ID]
    assert meta.vintage_class == "immutable_snapshot"
    assert meta.trading_allowed is True
    assert meta.unit == "USD millions"

    # 4. Causal 4-week (20 business days) and 13-week (65 business days) rolling sums via catalog transform
    vals = lat2["value"].to_numpy(dtype=float)
    t_ms = (pd.DatetimeIndex(lat2["event_ts_utc"]).asi8 // 1_000_000).astype(np.int64)
    frame = Frame(t_ms, 86_400_000, {"value": vals}, 252.0)
    sum_4w = rolling.run_sum({"x": frame}, rolling.Window(w=20)).fields["sum"]
    sum_13w = rolling.run_sum({"x": frame}, rolling.Window(w=65)).fields["sum"]
    assert np.isnan(sum_4w[18]) and sum_4w[19] == pytest.approx(vals[:20].sum())
    assert np.isnan(sum_13w[63]) and sum_13w[64] == pytest.approx(vals[:65].sum())
    assert sum_13w[-1] == pytest.approx(vals[-65:].sum())


    # 5. Later correction to an already-stored day keeps the new value beside the old one with its own arrival time
    corrected_records = _dts_day(live_day, "2050", "100", "1500")  # net = +650 (was +600)
    t_corr = t_live + timedelta(days=1)
    monkeypatch.setattr(cs, "_now", lambda: pd.Timestamp(t_corr))
    res_corr = tba.run(
        JobContext(tba.DATASET_ID, spec, None, t_corr),
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={
            "data": corrected_records, "meta": {"total-pages": 1, "total-count": len(corrected_records)},
        })),
        sleep=lambda _: None,
    )
    assert res_corr.status == "ok" and res_corr.updated is True
    # Point-in-time before correction still sees +600; after correction (and latest) sees +650
    before_corr = cs.as_of([tba.SERIES_ID], t_live + timedelta(minutes=1))
    after_corr = cs.as_of([tba.SERIES_ID], t_corr + timedelta(minutes=1))
    assert before_corr.iloc[-1]["value"] == pytest.approx(600.0)
    assert after_corr.iloc[-1]["value"] == pytest.approx(650.0)
    assert cs.latest([tba.SERIES_ID]).iloc[-1]["value"] == pytest.approx(650.0)


def test_store_read_error_stops_without_fetching_or_writing(tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path))
    # Create a catalog file so _latest_stored_day asks the store
    cat = cs.lake_root() / "catalog.sqlite3"
    cat.parent.mkdir(parents=True, exist_ok=True)
    cat.write_bytes(b"")

    monkeypatch.setattr(cs, "series_state", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("store busy")))
    http_called: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        http_called.append(str(req.url))
        return httpx.Response(200, json={"data": [], "meta": {"total-pages": 0, "total-count": 0}})

    spec = REGISTRY.get(tba.DATASET_ID)
    res = tba.run(
        JobContext(tba.DATASET_ID, spec, None, datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)),
        transport=httpx.MockTransport(handler),
        sleep=lambda _: None,
    )
    assert res.status == "unavailable"
    assert res.updated is False
    assert http_called == []


def test_pagination_truncation_missing_meta_and_http_errors():
    seen_pages: list[str] = []
    p1 = _dts_day("2026-12-22", "100", "20", "50")
    p2 = _dts_day("2026-12-23", "200", "0", "150")
    total = len(p1) + len(p2)

    def paged_handler(req: httpx.Request) -> httpx.Response:
        page = req.url.params.get("page[number]", "1")
        seen_pages.append(page)
        if page == "1":
            return httpx.Response(200, json={"data": p1, "meta": {"total-pages": 2, "total-count": total}})
        return httpx.Response(200, json={"data": p2, "meta": {"total-pages": 2, "total-count": total}})

    with tba.FiscalDataClient(transport=httpx.MockTransport(paged_handler), sleep=lambda _: None) as client:
        rows, sha = client.fetch_pages(tba.DTS_ENDPOINT, filter_expr="security_type:eq:Bills")
    assert seen_pages == ["1", "2"]
    assert len(sha) == 64
    df = tba.parse_net_issuance(rows)
    assert df["net_issuance_usd_m"].tolist() == [70.0, 50.0]

    # Cut-off answer (one record fewer than meta.total-count) is refused
    with tba.FiscalDataClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"data": p1, "meta": {"total-pages": 1, "total-count": len(p1) + 1}})),
        sleep=lambda _: None,
    ) as client:
        with pytest.raises(tba.PullError, match="record count mismatch"):
            client.fetch_pages(tba.DTS_ENDPOINT, filter_expr="x")

    # Missing meta object is refused
    with tba.FiscalDataClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"data": p1})),
        sleep=lambda _: None,
    ) as client:
        with pytest.raises(tba.PullError, match="missing 'meta'"):
            client.fetch_pages(tba.DTS_ENDPOINT, filter_expr="x")

    with tba.FiscalDataClient(transport=httpx.MockTransport(lambda req: httpx.Response(429)), sleep=lambda _: None) as client:
        with pytest.raises(tba.RateLimited):
            client.fetch_pages(tba.DTS_ENDPOINT, filter_expr="x")

    with tba.FiscalDataClient(transport=httpx.MockTransport(lambda req: httpx.Response(503)), sleep=lambda _: None) as client:
        with pytest.raises(tba.PullError, match="HTTP 503"):
            client.fetch_pages(tba.DTS_ENDPOINT, filter_expr="x")

