"""Step F slice F-3 PR 2 tests: `/api/war-room` config, cycles, reported-day flow sums, and F-G6 `no_verdict`."""
from __future__ import annotations

from datetime import date, timedelta
import re
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from api.analytics.catalog import registry, sources
from api.analytics.war_room import cycles as war_room_cycles
from api.data import cache, catalog_store as cs, ccxt_adapter, chart_markers, etf_flows_adapter, kraken_history_adapter as kha, treasury_bills_adapter as tba
from api.main import app
from api.models.chart_markers import ChartMarkerCreate
from api.models.war_room import WarRoomConfigResponse, WarRoomCyclesResponse, WarRoomFlowsResponse
from api.tests.pair_trading import no_verdict

PHASE_WORD_RE = re.compile(r"\b(?:base|leg\s*[1-3]|distribution)\b", re.IGNORECASE)
WAR_ROOM_MODELS = (WarRoomConfigResponse, WarRoomCyclesResponse, WarRoomFlowsResponse)
WAR_ROOM_SOURCE_TEXT = frozenset({("ReadOnlyMarker", "label")})
HL_MARKETS = SimpleNamespace(markets={
    "BTC/USDC:USDC": {"swap": True, "active": True, "base": "BTC", "baseName": "BTC", "info": {"name": "BTC"}},
})


@pytest.fixture
def env(isolated_cache, monkeypatch):
    monkeypatch.setattr(ccxt_adapter, "loaded_exchange", lambda: HL_MARKETS)
    sources._kept.clear()
    registry.reset()
    yield isolated_cache
    sources._kept.clear()
    registry.reset()
    cs.let_go()


def _seed_kraken_btc(days_and_closes: list[tuple[str, float]]) -> None:
    df = pd.DataFrame([
        {
            "event_ts_utc": pd.Timestamp(day, tz="UTC"),
            "open": close * 0.99,
            "high": close * 1.01,
            "low": close * 0.98,
            "close": close,
            "volume": 100.0,
            "source_tag": kha.SOURCE_ID,
        }
        for day, close in days_and_closes
    ])
    cs.append_batch(
        "raw_exchange",
        kha.to_lake_rows(df, instrument="BTCUSD", quality_flag="backfill"),
        knowledge_ts_utc=None,
        source_version_base=kha.SOURCE_VERSION,
        run_meta={"dataset_id": kha.DATASET_ID, "provider": kha.PROVIDER},
        series_classes=kha.SERIES_CLASSES,
        series_meta=kha._series_meta(),
    )
    sources._kept.clear()
    registry.reset()


def _seed_hyperliquid_btc(days_and_closes: list[tuple[str, float]]) -> None:
    df = pd.DataFrame([
        {
            "timestamp": pd.Timestamp(day, tz="UTC"),
            "open": close * 0.99,
            "high": close * 1.01,
            "low": close * 0.98,
            "close": close,
            "volume": 50.0,
            "source": "hyperliquid",
        }
        for day, close in days_and_closes
    ])
    cache.write_ohlcv("BTC", "1d", df)
    sources._kept.clear()
    registry.reset()


def _seed_etf_flows(rows: list[tuple[str, float | None, int | None, bool | None]]) -> None:
    df = pd.DataFrame({
        "date": pd.to_datetime([r[0] for r in rows]),
        "net_flow_usd_m": pd.Series([r[1] for r in rows], dtype="float64"),
        "issuers_reported_count": pd.array([r[2] for r in rows], dtype="Int64"),
        "is_provisional": pd.array([r[3] for r in rows], dtype="boolean"),
    })
    path = etf_flows_adapter.cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_to_parquet(df, path)
    sources._kept.clear()
    registry.reset()


def _seed_treasury_bills(rows: list[tuple[str, float | None, str]]) -> None:
    df = pd.DataFrame({
        "series_id": tba.SERIES_ID,
        "event_ts_utc": pd.to_datetime([r[0] for r in rows], utc=True),
        "value": pd.Series([r[1] for r in rows], dtype="float64"),
        "quality_flag": [r[2] for r in rows],
    })
    cs.append_batch(
        "immutable_snapshot",
        df,
        knowledge_ts_utc=None,
        source_version_base=tba.SOURCE_VERSION,
        run_meta={"dataset_id": tba.DATASET_ID, "provider": tba.PROVIDER},
        series_classes={"usd_m": "flow_volume"},
        series_meta={tba.SERIES_ID: {"unit": tba.UNIT, "display_name": tba.DISPLAY_NAME, "copyrighted": False}},
    )
    sources._kept.clear()
    registry.reset()


def _phase_word_problems(payload, schema: str | None = None, schemas: dict[str, dict] | None = None, path: str = "$") -> list[str]:
    schemas = schemas or {}
    out: list[str] = []
    if isinstance(payload, dict):
        props = (schemas.get(schema) or {}).get("properties") or {} if schema else {}
        for k, v in payload.items():
            if schema is not None and (schema, k) in WAR_ROOM_SOURCE_TEXT:
                continue
            out.extend(_phase_word_problems(v, no_verdict._ref_name(props.get(k)), schemas, f"{path}.{k}"))
    elif isinstance(payload, list):
        for i, v in enumerate(payload):
            out.extend(_phase_word_problems(v, schema, schemas, f"{path}[{i}]"))
    elif isinstance(payload, str):
        hits = PHASE_WORD_RE.findall(payload)
        if hits:
            out.append(f"{path}: {payload!r} contains phase words {hits}")
    return out


def _check_fg6_payload(payload: dict, model_cls) -> list[str]:
    schemas = no_verdict.schemas_of(WAR_ROOM_MODELS)
    return (
        no_verdict.payload_problems(payload, model_cls.__name__, schemas, source_text=WAR_ROOM_SOURCE_TEXT)
        + _phase_word_problems(payload, model_cls.__name__, schemas)
    )


def test_btc_cycles_file_note_n3_and_owner_decisions():
    meta = war_room_cycles.load_cycles_config()
    assert meta.heading == "3 cycles: context for the eye, cannot be tested"
    by_id = {c.id: c for c in meta.cycles}
    assert list(by_id) == ["cycle-1", "cycle-2", "cycle-3", "since-last-high"]
    assert by_id["cycle-1"].dates_verified is False
    assert by_id["cycle-2"].dates_verified is False
    assert by_id["cycle-1"].start_value_usd is None and by_id["cycle-1"].end_value_usd is None
    assert by_id["cycle-3"].start_date == "2022-11-21"
    assert by_id["cycle-3"].end_date == "2025-10-06"
    assert by_id["cycle-3"].dates_verified is True
    assert by_id["since-last-high"].label == "Since the last high"
    assert by_id["since-last-high"].anchor_date == "2025-10-06"
    assert by_id["since-last-high"].start_date == "2025-10-07"
    assert by_id["since-last-high"].end_date is None
    assert by_id["since-last-high"].open_ended is True


def test_cycles_endpoint_computes_multiples_preserves_gaps_and_names_since_last_high(env):
    # Seed Kraken bars covering Cycle 3 start (with one gap on 2022-11-23), Cycle 3 end, and days after 2025-10-06.
    _seed_kraken_btc([
        ("2022-11-21", 16000.0),
        ("2022-11-22", 16800.0),
        # 2022-11-23 intentionally missing -> must stay null, never 0
        ("2022-11-24", 17600.0),
        ("2025-10-06", 126000.0),
        ("2025-10-07", 119700.0),
        ("2025-10-08", 113400.0),
    ])
    client = TestClient(app)
    resp = client.get("/api/war-room/cycles")
    assert resp.status_code == 200
    body = resp.json()

    assert body["heading"] == "3 cycles: context for the eye, cannot be tested"
    assert body["price_source"]["exchange"] == "Kraken Spot"
    assert body["price_source"]["is_fallback"] is False
    by_id = {c["id"]: c for c in body["cycles"]}

    # Cycles 1 and 2 have no anchor bar in this fixture -> honestly unavailable
    assert by_id["cycle-1"]["available"] is False
    assert by_id["cycle-2"]["available"] is False

    c3 = by_id["cycle-3"]
    assert c3["available"] is True
    assert c3["start_close"] == pytest.approx(16000.0)
    c3_by_date = {p["date"]: p for p in c3["points"]}
    assert c3_by_date["2022-11-21"] == {"date": "2022-11-21", "day_offset": 0, "close": 16000.0, "multiple": 1.0}
    assert c3_by_date["2022-11-22"]["day_offset"] == 1
    assert c3_by_date["2022-11-22"]["multiple"] == pytest.approx(16800.0 / 16000.0)
    assert c3_by_date["2022-11-23"] == {"date": "2022-11-23", "day_offset": 2, "close": None, "multiple": None}
    assert c3["gap_count"] >= 1

    slh = by_id["since-last-high"]
    assert slh["label"] == "Since the last high"
    assert "cycle 4" not in slh["label"].lower()
    assert slh["available"] is True
    assert slh["start_close"] == pytest.approx(126000.0)
    assert [p["date"] for p in slh["points"]] == ["2025-10-07", "2025-10-08"]
    assert slh["points"][0]["day_offset"] == 1
    assert slh["points"][0]["multiple"] == pytest.approx(119700.0 / 126000.0)
    assert slh["points"][1]["day_offset"] == 2
    assert slh["points"][1]["multiple"] == pytest.approx(113400.0 / 126000.0)

    # Planted mistakes: (1) zero-filling a gap must fail; (2) labelling post-2025-10-06 "Cycle 4" must fail
    planted_zero_gap = {**c3_by_date["2022-11-23"], "close": 0.0, "multiple": 0.0}
    assert planted_zero_gap["close"] != c3_by_date["2022-11-23"]["close"]
    assert "Cycle 4" != slh["label"]


def test_config_single_source_price_priority_fallback_badges_and_markers(env):
    client = TestClient(app)

    # 1. Empty store -> price_source unavailable, off context series state honest unavailable reasons
    r_empty = client.get("/api/war-room/config")
    assert r_empty.status_code == 200
    empty = r_empty.json()
    assert empty["price_source"]["available"] is False
    assert empty["price_source"]["unavailable_reason"]
    ctx_empty = {c["id"]: c for c in empty["context_series"]}
    for bv in ("mvrv", "mvrv_z", "sth_realized_price", "sth_sopr_24h"):
        assert ctx_empty[bv]["mutable_warning"] is True
        assert ctx_empty[bv]["badge"] == "changes its history, for the eye only"
    assert "score" not in ctx_empty["mvrv_z"]["label"].lower()
    for off_id in ("baa10y", "vix_3m", "treasury_bills_4w", "treasury_bills_13w", "option_skew_iv", "open_interest_coin"):
        assert ctx_empty[off_id]["available"] is False
        assert ctx_empty[off_id]["unavailable_reason"]

    # 2. Only Hyperliquid BTC cached -> named single-source fallback (never stitched)
    _seed_hyperliquid_btc([("2025-10-05", 120000.0), ("2025-10-06", 126000.0), ("2025-10-07", 121000.0)])
    chart_markers.create_chart_marker(
        ChartMarkerCreate(revision=0, wall_time="2025-10-06T00:00:00", zone="UTC", label="owner distribution note")
    )
    r_fb = client.get("/api/war-room/config")
    assert r_fb.status_code == 200
    fb = r_fb.json()
    assert fb["price_source"]["available"] is True
    assert fb["price_source"]["is_fallback"] is True
    assert fb["price_source"]["exchange"] == "Hyperliquid Perp"
    assert fb["price_source"]["ohlc_group_1d"] == "ohlcv:hyperliquid-perp:BTC:1d"
    assert len(fb["user_markers"]) == 1
    assert fb["user_markers"][0]["label"] == "owner distribution note"

    # 3. Kraken added alongside Hyperliquid -> Kraken wins cleanly, exposes derived 1w group, never merges Hyperliquid
    _seed_kraken_btc([("2022-11-21", 16000.0), ("2025-10-06", 126000.0)])
    r_kr = client.get("/api/war-room/config")
    assert r_kr.status_code == 200
    kr = r_kr.json()
    assert kr["price_source"]["available"] is True
    assert kr["price_source"]["is_fallback"] is False
    assert kr["price_source"]["exchange"] == "Kraken Spot"
    assert kr["price_source"]["ohlc_group_1d"] == "ohlcv:kraken-spot-history:BTCUSD:1d"
    assert kr["price_source"]["ohlc_group_1w"] == "ohlcv:kraken-spot-history:BTCUSD:1w"
    assert kr["price_source"]["first_date"] == "2022-11-21"
    assert kr["price_source"]["last_date"] == "2025-10-06"  # strictly Kraken's last bar, NOT Hyperliquid's 2025-10-07!


def test_etf_reported_day_sums_handle_weekends_holidays_provisional_and_planted_gaps(env):
    # 16 business days across weekends AND a Wednesday holiday (2026-01-14 absent): sums must NOT be empty!
    biz_days: list[str] = []
    d = date(2026, 1, 5)  # Monday
    while len(biz_days) < 16:
        if d.weekday() < 5 and d != date(2026, 1, 14):  # skip weekends + mid-week holiday
            biz_days.append(d.isoformat())
        d += timedelta(days=1)

    rows = [
        (day, float(10 * (i + 1)), 10 if i < 14 else 8, i >= 14)
        for i, day in enumerate(biz_days)
    ]
    _seed_etf_flows(rows)
    client = TestClient(app)

    # Config exposes Farside provisional metadata
    cfg = client.get("/api/war-room/config").json()
    ctx = {c["id"]: c for c in cfg["context_series"]}
    assert ctx["etf_flows_5d"]["available"] is True
    assert ctx["etf_flows_5d"]["provisional_days_count"] == 2
    assert ctx["etf_flows_5d"]["latest_issuers_reported_count"] == 8
    assert ctx["etf_flows_5d"]["latest_is_provisional"] is True
    assert "provisional" in ctx["etf_flows_5d"]["badge"].lower()
    assert "reported days" in ctx["etf_flows_5d"]["label"].lower()

    # 5 reported days sum
    r5 = client.get("/api/war-room/flows", params={"series": "etf_flows", "window": 5})
    assert r5.status_code == 200
    f5 = r5.json()
    assert f5["available"] is True
    assert "reported days" in f5["label"].lower()
    assert f5["window_reported_days"] == 5
    pts5 = f5["points"]
    assert all(p["sum_value"] is None and p["reported_days"] == i + 1 for i, p in enumerate(pts5[:4]))
    # Index 4 = 5th reported day: 10+20+30+40+50 = 150
    assert pts5[4]["sum_value"] == pytest.approx(150.0)
    assert pts5[4]["reported_days"] == 5
    assert pts5[4]["gap"] is False
    # Window spanning the weekend + Wednesday holiday (index 8) still produces exact sum
    assert pts5[8]["sum_value"] == pytest.approx(sum(10 * (j + 1) for j in range(4, 9)))
    assert pts5[8]["reported_days"] == 5
    assert pts5[8]["gap"] is False
    # Provisional trailing days flagged on the window without dropping the sum
    assert pts5[-1]["is_provisional"] is True
    assert pts5[-1]["issuers_reported_count"] == 8
    assert pts5[-1]["window_has_provisional"] is True

    # 14 reported days sum (spans 2 weekends + 1 mid-week holiday)
    r14 = client.get("/api/war-room/flows", params={"series": "etf_flows", "window": 14})
    assert r14.status_code == 200
    f14 = r14.json()
    assert "reported days" in f14["label"].lower()
    assert f14["points"][13]["sum_value"] == pytest.approx(sum(10 * (j + 1) for j in range(14)))
    assert f14["points"][13]["reported_days"] == 14
    assert f14["points"][13]["gap"] is False

    # Planted mistake 1: missing reported day value (NaN) inside the sequence -> affected sums MUST be empty
    gapped_rows = list(rows)
    gapped_rows[6] = (gapped_rows[6][0], None, 0, False)
    _seed_etf_flows(gapped_rows)
    fg = client.get("/api/war-room/flows", params={"series": "etf_flows", "window": 5}).json()
    for idx in range(6, 11):
        assert fg["points"][idx]["sum_value"] is None, f"expected None at idx={idx}"
        assert fg["points"][idx]["gap"] is True
        assert fg["points"][idx]["reported_days"] < 5
    # Once the missing day leaves the 5-day window (idx=11), the sum recovers
    assert fg["points"][11]["sum_value"] == pytest.approx(sum(10 * (j + 1) for j in range(7, 12)))
    assert fg["points"][11]["reported_days"] == 5
    assert fg["points"][11]["gap"] is False

    # Planted mistake 2: multi-day outage (> 5 calendar days missing) -> affected sums MUST be empty
    outage_rows = [r for i, r in enumerate(rows) if i not in (6, 7, 8, 9, 10)]  # drops a whole business week
    _seed_etf_flows(outage_rows)
    fo = client.get("/api/war-room/flows", params={"series": "etf_flows", "window": 5}).json()
    # Crossing the 9-day calendar hole at index 6 makes windows at 6..9 empty
    assert fo["points"][6]["sum_value"] is None
    assert fo["points"][6]["gap"] is True
    assert fo["points"][6]["reported_days"] < 5

    # Invalid window -> 422
    assert client.get("/api/war-room/flows", params={"series": "etf_flows", "window": 7}).status_code == 422


def test_treasury_bills_reported_day_sums_and_planted_missing_row(env):
    client = TestClient(app)

    # Absent lake -> honestly unavailable
    r_none = client.get("/api/war-room/flows", params={"series": "treasury_bills", "window": 5})
    assert r_none.status_code == 200
    assert r_none.json()["available"] is False
    assert r_none.json()["points"] == []
    assert "lake_treasury_bills" in r_none.json()["unavailable_reason"]

    # Seed 22 business days (with one mid-week holiday skipped, and one missing-flagged day at idx=10)
    days: list[str] = []
    d = date(2026, 2, 2)  # Monday
    while len(days) < 22:
        if d.weekday() < 5 and d != date(2026, 2, 16):  # skip weekends + Presidents' Day
            days.append(d.isoformat())
        d += timedelta(days=1)

    rows = [
        (day, None if i == 10 else 100.0, "missing" if i == 10 else ("backfill" if i < 15 else "ok"))
        for i, day in enumerate(days)
    ]
    _seed_treasury_bills(rows)

    r5 = client.get("/api/war-room/flows", params={"series": "treasury_bills", "window": 5})
    assert r5.status_code == 200
    body = r5.json()
    assert body["available"] is True
    assert body["has_backfill"] is True
    assert "reported days" in body["label"].lower()
    assert body["points"][4]["sum_value"] == pytest.approx(500.0)
    assert body["points"][4]["reported_days"] == 5
    # Planted missing row at idx=10 empties windows 10..14
    for idx in range(10, 15):
        assert body["points"][idx]["sum_value"] is None
        assert body["points"][idx]["gap"] is True
        assert body["points"][idx]["reported_days"] < 5
    # Clean again at idx=15
    assert body["points"][15]["sum_value"] == pytest.approx(500.0)
    assert body["points"][15]["reported_days"] == 5

    # 20 reported days (~4 weeks) window also supported
    r20 = client.get("/api/war-room/flows", params={"series": "treasury_bills", "window": 20})
    assert r20.status_code == 200
    assert r20.json()["window_reported_days"] == 20
    assert "reported days" in r20.json()["label"].lower()


def test_fg6_no_verdict_and_phase_words_clean_plus_planted_violations(env):
    # 1. Schema gate over all /api/war-room response models
    schemas = no_verdict.schemas_of(WAR_ROOM_MODELS)
    assert no_verdict.schema_problems(schemas, exceptions={}, source_text=WAR_ROOM_SOURCE_TEXT) == []

    # 2. Live responses from seeded data (including a user marker containing "distribution" -> allowed via source_text)
    _seed_kraken_btc([("2022-11-21", 16000.0), ("2025-10-06", 126000.0), ("2025-10-07", 120000.0)])
    _seed_etf_flows([("2026-01-05", 10.0, 10, False), ("2026-01-06", 20.0, 9, True)])
    chart_markers.create_chart_marker(
        ChartMarkerCreate(revision=0, wall_time="2025-10-06T00:00:00", zone="UTC", label="owner distribution leg 1 base")
    )
    client = TestClient(app)

    cfg = client.get("/api/war-room/config").json()
    cyc = client.get("/api/war-room/cycles").json()
    flw = client.get("/api/war-room/flows", params={"series": "etf_flows", "window": 5}).json()

    assert _check_fg6_payload(cfg, WarRoomConfigResponse) == []
    assert _check_fg6_payload(cyc, WarRoomCyclesResponse) == []
    assert _check_fg6_payload(flw, WarRoomFlowsResponse) == []

    # 3. Planted violations MUST fail red
    planted_phase = {**cyc, "heading": "Cycle 3 distribution phase"}
    assert _check_fg6_payload(planted_phase, WarRoomCyclesResponse), "planted 'distribution' must fail F-G6"

    planted_score = {**cfg, "context_series": [{**cfg["context_series"][0], "label": "MVRV Z-score"}]}
    assert _check_fg6_payload(planted_score, WarRoomConfigResponse), "planted 'Z-score' must fail F-G6"
