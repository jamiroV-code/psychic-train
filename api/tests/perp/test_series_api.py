"""Perp series and markers HTTP contracts; all fixtures use isolated temporary roots."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.analytics.perp import series
from api.data import cache, ccxt_adapter
from api.data.perp import daily_store, hl_snapshot, textlog
from api.data.perp.paths import perp_root
from api.main import app
from api.models.perp import PerpSeriesResponse

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 1, 10, 12, tzinfo=UTC)
SERIES_KEYS = {
    "id", "venue", "label", "unit", "derived", "display_only", "status", "reason",
    "source", "as_of_utc", "last_closed_date", "staleness_limit_days",
    "backfill_from", "forward_from", "points", "chart_health",
}
RESPONSE_KEYS = {"server_time", "symbol", "display_only", "closed_through", "history_from", "grid_dates", "series", "chart_health"}
POINT_KEYS = {
    "date", "value", "missing", "reason", "gap_before", "as_of_utc", "origin",
    "source", "derived",
}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(series, "utc_now", lambda: NOW)
    with TestClient(app) as test_client:
        yield test_client


def _daily(venue, symbol, series_id, rows):
    return daily_store.append_daily(venue, symbol, series_id, rows, NOW)


def _write_snapshots(rows):
    lock_path = perp_root() / "_locks" / "hl-snapshot"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with textlog.locked(lock_path) as handle:
        for stamp, ctx in rows:
            result = hl_snapshot.SnapshotResult(
                status="ok", collected_at_utc=stamp.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                coins={"BTC": dict(ctx), "ETH": dict(ctx)}, problems=[],
            )
            assert hl_snapshot.write_snapshot(result, handle, [])[0] == 2


def _write_ohlcv(days, fetched_at):
    rows = []
    for item in days:
        day, *values = item
        if len(values) == 1:
            close = values[0]
            open_, high, low = close, close + 1, close - 1
        elif len(values) == 4:
            open_, high, low, close = values
        else:
            raise AssertionError("OHLC rows require close or open/high/low/close")
        rows.append({
            "timestamp": pd.Timestamp(dt.datetime.combine(day, dt.time(), UTC)),
            "open": open_, "high": high, "low": low, "close": close,
            "volume": 1, "source": "fixture-cache",
        })
    cache.write_ohlcv("BTC", "1d", pd.DataFrame(rows), fetched_at=pd.Timestamp(fetched_at))


def test_series_contract_gaps_provenance_and_eth_display_only(client):
    days = [dt.date(2026, 1, d) for d in (1, 2, 3, 6, 7, 8)]
    _daily("Binance", "BTC", "premium", [(day, str(index + 1), 1) for index, day in enumerate(days)])
    response = client.get("/api/perp/series", params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-08"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == RESPONSE_KEYS
    assert all(set(item) == SERIES_KEYS for item in body["series"])
    assert body["symbol"] == "BTC" and body["display_only"] is False
    premium = next(item for item in body["series"] if (item["venue"], item["id"]) == ("Binance", "premium"))
    points = {point["date"]: point for point in premium["points"]}
    assert set(points["2026-01-01"]) == POINT_KEYS
    assert points["2026-01-04"]["value"] is None and points["2026-01-04"]["missing"] is True
    assert points["2026-01-05"]["reason"] == "no-data"
    assert points["2026-01-06"]["gap_before"] is True
    assert points["2026-01-01"]["origin"] in {"forward", "backfill"}
    assert premium["backfill_from"] or premium["forward_from"]

    eth = client.get("/api/perp/series", params={"symbol": "ETH", "start": "2026-01-01", "end": "2026-01-08"}).json()
    assert eth["display_only"] is True
    assert all(item["display_only"] is True for item in eth["series"])


def test_forward_from_tracks_only_newest_uninterrupted_forward_run(client):
    daily_store.append_daily(
        "Binance", "BTC", "premium",
        [(dt.date(2026, 1, 3), "3", 1)],
        dt.datetime(2026, 1, 5, 12, tzinfo=UTC),
    )
    _daily(
        "Binance", "BTC", "premium",
        [
            (dt.date(2026, 1, 6), "6", 1),
            (dt.date(2026, 1, 8), "8", 1),
            (dt.date(2026, 1, 9), "9", 1),
        ],
    )
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-09"},
    )
    assert response.status_code == 200
    premium = next(
        item for item in response.json()["series"]
        if (item["venue"], item["id"]) == ("Binance", "premium")
    )
    points = {point["date"]: point for point in premium["points"]}
    assert points["2026-01-03"]["origin"] == "forward"
    assert points["2026-01-06"]["origin"] == "backfill"
    assert points["2026-01-08"]["origin"] == points["2026-01-09"]["origin"] == "forward"
    assert premium["backfill_from"] == "2026-01-06"
    assert premium["forward_from"] == "2026-01-08"


def test_venue_qualified_funding_series_do_not_collide(client):
    day = dt.date(2026, 1, 5)
    events = [(dt.datetime(2026, 1, 5, 8, tzinfo=UTC), "0.1"),
              (dt.datetime(2026, 1, 5, 16, tzinfo=UTC), "0.2"),
              (dt.datetime(2026, 1, 6, 0, tzinfo=UTC), "0.3")]
    daily_store.append_events("Binance", "BTC", events, NOW)
    daily_store.append_events("Bybit", "BTC", [(t, str(float(rate) * 10)) for t, rate in events], NOW)
    body = client.get("/api/perp/series", params={"symbol": "BTC", "start": day.isoformat(), "end": day.isoformat()}).json()
    rows = {(item["venue"], item["id"]): item for item in body["series"]}
    assert rows[("Binance", "funding")]["points"][0]["value"] == pytest.approx(0.6)
    assert rows[("Bybit", "funding")]["points"][0]["value"] == pytest.approx(6.0)


def test_hyperliquid_event_premium_never_populates_snapshot_series(client):
    event_time = dt.datetime(2026, 1, 8, 8, tzinfo=UTC)
    daily_store.append_events("Hyperliquid", "BTC", [(event_time, "0.01", "0.8765")], NOW)
    snap_time = dt.datetime(2026, 1, 9, 23, 55, tzinfo=UTC)
    _write_snapshots([(snap_time, {"openInterest": "10", "premium": "0.1234", "impactPxs": ["99.95", "100.05"], "funding": "0.001"})])
    body = client.get("/api/perp/series", params={"symbol": "BTC", "start": "2026-01-08", "end": "2026-01-09"}).json()
    rows = {(item["venue"], item["id"]): item for item in body["series"]}
    premium = rows[("Hyperliquid", "hl_premium")]["points"][-1]
    spread = rows[("Hyperliquid", "hl_impact_spread")]["points"][-1]
    assert premium["value"] == pytest.approx(0.1234)
    assert premium["as_of_utc"] == "2026-01-09T23:55:00.000000Z"
    assert spread["value"] == pytest.approx(10.0)
    assert spread["origin"] == "derived" and spread["derived"] is True
    assert spread["source"] == "hyperliquid:metaAndAssetCtxs"
    assert "0.8765" not in response_text(body)


def response_text(body):
    import json
    return json.dumps(body)


def test_bybit_oi_keeps_raw_midnight_as_of_and_maps_previous_utc_day(client):
    day = dt.date(2026, 1, 7)
    raw = dt.datetime(2026, 1, 8, tzinfo=UTC)
    _daily("Bybit", "BTC", "open_interest", [(day, "123.4500", raw, 1)])
    body = client.get("/api/perp/series", params={"symbol": "BTC", "start": day.isoformat(), "end": day.isoformat()}).json()
    point = next(item for item in body["series"] if (item["venue"], item["id"]) == ("Bybit", "open_interest"))["points"][0]
    assert point["value"] == pytest.approx(123.45)
    assert point["as_of_utc"] == "2026-01-08T00:00:00Z"


def test_markers_have_exact_allowlist_and_use_qualified_identity(client):
    marker_day = dt.date(2026, 1, 9)
    start = marker_day - dt.timedelta(days=90)
    values = [(start + dt.timedelta(days=i), str(i + 1), 1) for i in range(90)]
    _daily("Binance", "BTC", "premium", values + [(marker_day, "9", 1)])
    response = client.get("/api/perp/markers", params={
        "symbol": "BTC", "venue": "Binance", "series_id": "premium",
        "rule": "percentile_low", "start": marker_day.isoformat(), "end": marker_day.isoformat(),
    })
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"series_id", "venue", "rule", "window_days", "min_present", "threshold", "dates", "insufficient_before"}
    assert body["dates"] == [marker_day.isoformat()]
    assert body["window_days"] == 180 and body["min_present"] == 90 and body["threshold"] == 0.1


def test_invalid_queries_reject_before_any_store_path_is_constructed(client, monkeypatch):
    calls = []
    monkeypatch.setattr(daily_store, "daily_path", lambda *args: calls.append(args) or (_ for _ in ()).throw(AssertionError("path built")))
    invalid = [
        ("/api/perp/series", {"symbol": "DOGE"}),
        ("/api/perp/series", {"symbol": "BTC", "start": "2026-02-30", "end": "2026-03-01"}),
        ("/api/perp/series", {"symbol": "BTC", "start": "2026-01-01"}),
        ("/api/perp/series", {"symbol": "BTC", "start": "2025-01-01", "end": "2026-01-10"}),
        ("/api/perp/markers", {"symbol": "BTC", "venue": "Bybit", "series_id": "premium", "rule": "percentile_low"}),
        ("/api/perp/markers", {"symbol": "BTC", "venue": "Binance", "series_id": "funding", "rule": "returns"}),
    ]
    for path, params in invalid:
        assert client.get(path, params=params).status_code == 422
    assert calls == []


def test_total_point_cap_rejects_before_any_path_construction_or_open(client, monkeypatch):
    monkeypatch.setattr(series, "MAX_SERIES_POINTS", len(series.SERIES_REGISTRY) * 2 - 1)
    calls = []

    def forbidden(*args, **kwargs):
        calls.append(args)
        raise AssertionError("store or cache access before point-cap rejection")

    monkeypatch.setattr(daily_store, "daily_path", forbidden)
    monkeypatch.setattr(cache, "ohlcv_path", forbidden)
    monkeypatch.setattr(series, "_load_one", forbidden)
    monkeypatch.setattr(Path, "open", forbidden)
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert response.status_code == 422
    assert calls == []


def test_price_reader_does_not_fetch_queue_refresh_or_write_cache(client, monkeypatch, isolated_cache):
    queued = []
    ccxt_adapter.set_refresh_hook(lambda *args: queued.append(args))
    monkeypatch.setattr(ccxt_adapter, "_exchange", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("exchange touched")))
    path = cache.ohlcv_path("BTC", "1d")
    assert not path.exists()
    response = client.get("/api/perp/series", params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"})
    assert response.status_code == 200
    assert queued == [] and not path.exists()
    ccxt_adapter.set_refresh_hook(None)


def test_response_models_forbid_unexpected_keys():
    with pytest.raises(Exception):
        PerpSeriesResponse.model_validate({
            "server_time": "2026-01-10T00:00:00Z", "symbol": "BTC", "display_only": False,
            "closed_through": "2026-01-09", "history_from": None,
            "grid_dates": [], "series": [], "unexpected": True,
        })

def test_response_models_forbid_unexpected_series_and_point_keys():
    point = {
        "date": "2026-01-09", "value": None, "missing": False,
        "reason": "not-started", "gap_before": False, "as_of_utc": None,
        "origin": None, "source": None, "derived": False,
    }
    series_payload = {
        "id": "premium", "venue": "Binance", "label": "Premium",
        "unit": "index", "derived": False, "display_only": False,
        "status": "unavailable", "reason": "source-not-collected",
        "source": "binance:premiumIndexKlines", "as_of_utc": None,
        "last_closed_date": None, "staleness_limit_days": 14,
        "backfill_from": None, "forward_from": None, "points": [point],
    }
    response = {
        "server_time": "2026-01-10T12:00:00Z", "symbol": "BTC",
        "display_only": False, "closed_through": "2026-01-09", "history_from": None,
        "grid_dates": ["2026-01-09"], "series": [series_payload],
    }
    with pytest.raises(Exception):
        PerpSeriesResponse.model_validate({
            **response, "series": [{**series_payload, "unexpected": True}],
        })
    with pytest.raises(Exception):
        PerpSeriesResponse.model_validate({
            **response,
            "series": [{**series_payload, "points": [{**point, "unexpected": True}]}],
        })

    with pytest.raises(Exception):
        PerpSeriesResponse.model_validate({
            **response,
            "series": [{**series_payload, "points": [{**point, "origin": "forward"}]}],
        })


def test_unavailable_and_stale_sources_still_return_a_series_response(client):
    daily_store.append_events(
        "Binance", "BTC", [(dt.datetime(2025, 12, 31, 8, tzinfo=UTC), "0.001")], NOW,
    )
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-09", "end": "2026-01-09"},
    )
    assert response.status_code == 200
    rows = {(item["venue"], item["id"]): item for item in response.json()["series"]}
    stale = rows[("Binance", "funding")]
    unavailable = rows[("Bybit", "open_interest")]
    assert stale["status"] == "stale" and stale["reason"] == "source-data-is-stale"
    assert stale["points"][0]["reason"] == "no-data" and stale["points"][0]["missing"] is True
    assert unavailable["status"] == "unavailable"
    assert unavailable["points"][0]["reason"] == "no-data"
    assert unavailable["points"][0]["missing"] is True


def test_points_distinguish_not_started_gaps_and_awaiting_collection(client):
    days = [dt.date(2026, 1, 3), dt.date(2026, 1, 7)]
    _daily("Binance", "BTC", "premium", [(day, str(index + 1), 1) for index, day in enumerate(days)])
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-09"},
    )
    assert response.status_code == 200
    premium = next(
        item for item in response.json()["series"]
        if (item["venue"], item["id"]) == ("Binance", "premium")
    )
    points = {point["date"]: point for point in premium["points"]}
    for day in ("2026-01-01", "2026-01-02"):
        assert points[day]["reason"] == "not-started"
        assert points[day]["missing"] is False and points[day]["origin"] is None
    assert points["2026-01-04"]["reason"] == "no-data"
    assert points["2026-01-04"]["missing"] is True and points["2026-01-04"]["origin"] is None
    assert points["2026-01-07"]["gap_before"] is True
    for day in ("2026-01-08", "2026-01-09"):
        assert points[day]["reason"] == "awaiting-collection"
        assert points[day]["missing"] is False and points[day]["origin"] is None


def test_derived_points_distinguish_warmup_input_gap_and_awaiting(client, monkeypatch):
    monkeypatch.setattr(ccxt_adapter, "_now", lambda: pd.Timestamp(NOW))
    _write_ohlcv(
        [(dt.date(2026, 1, 5), 100.0), (dt.date(2026, 1, 8), 101.0)],
        NOW,
    )
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-09"},
    )
    assert response.status_code == 200
    day_range = next(
        item for item in response.json()["series"]
        if (item["venue"], item["id"]) == ("Derived", "day_range")
    )
    points = {point["date"]: point for point in day_range["points"]}
    assert points["2026-01-01"]["reason"] == "not-started"
    assert points["2026-01-01"]["missing"] is False and points["2026-01-01"]["origin"] is None
    assert points["2026-01-06"]["reason"] == "input-gap"
    assert points["2026-01-06"]["missing"] is True and points["2026-01-06"]["origin"] is None
    assert points["2026-01-09"]["reason"] == "awaiting-collection"
    assert points["2026-01-09"]["missing"] is False and points["2026-01-09"]["origin"] is None


def test_flat_31_close_ratio_marks_first_computable_undefined_point_as_input_gap(
    client, monkeypatch,
):
    current = dt.datetime(2026, 2, 1, 12, tzinfo=UTC)
    monkeypatch.setattr(series, "utc_now", lambda: current)
    monkeypatch.setattr(ccxt_adapter, "_now", lambda: pd.Timestamp(current))
    first_day = dt.date(2026, 1, 1)
    days = [first_day + dt.timedelta(days=offset) for offset in range(31)]
    _write_ohlcv([(day, 100.0) for day in days], current)

    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": first_day.isoformat(), "end": days[-1].isoformat()},
    )
    assert response.status_code == 200
    ratio = next(
        item for item in response.json()["series"]
        if (item["venue"], item["id"]) == ("Derived", "vol_ratio_10_30")
    )
    points = {point["date"]: point for point in ratio["points"]}
    for day in ("2026-01-01", "2026-01-30"):
        assert points[day]["reason"] == "not-started"
        assert points[day]["missing"] is False
    first_computable = points["2026-01-31"]
    assert first_computable["value"] is None
    assert first_computable["reason"] == "input-gap"
    assert first_computable["missing"] is True


def test_stale_present_price_cache_is_read_only_and_uses_cache_origin(
    client, monkeypatch, isolated_cache,
):
    monkeypatch.setattr(ccxt_adapter, "_now", lambda: pd.Timestamp(NOW))
    day = dt.date(2026, 1, 4)
    _write_ohlcv([(day, 100.0)], dt.datetime(2026, 1, 4, tzinfo=UTC))
    parquet = cache.ohlcv_path("BTC", "1d")
    metadata = cache.ohlcv_meta_path("BTC", "1d")
    before = tuple((path.read_bytes(), path.stat().st_mtime_ns) for path in (parquet, metadata))
    queued = []
    monkeypatch.setattr(ccxt_adapter, "_refresh_hook", lambda *args: queued.append(args))
    exchange_calls = []

    def unexpected_exchange(*args, **kwargs):
        exchange_calls.append((args, kwargs))
        raise AssertionError("exchange touched")

    monkeypatch.setattr(ccxt_adapter, "_exchange", unexpected_exchange)
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": day.isoformat(), "end": day.isoformat()},
    )
    assert response.status_code == 200
    price = next(
        item for item in response.json()["series"]
        if (item["venue"], item["id"]) == ("CCXT", "price")
    )
    point = price["points"][0]
    assert price["status"] == "stale"
    assert price["backfill_from"] is None and price["forward_from"] is None
    assert point["value"] == pytest.approx(100.0) and point["origin"] == "cache"
    assert point["reason"] is None and point["source"] == "fixture-cache" and point["as_of_utc"] is not None
    assert price["source"] == "fixture-cache"
    assert queued == [] and exchange_calls == []
    assert tuple((path.read_bytes(), path.stat().st_mtime_ns) for path in (parquet, metadata)) == before
def test_history_from_is_global_and_request_range_independent(client):
    earliest = dt.date(2020, 1, 2)
    later = dt.date(2025, 12, 30)
    _daily("Binance", "BTC", "premium", [(later, "1", 1)])
    _write_snapshots([(
        dt.datetime.combine(earliest + dt.timedelta(days=1), dt.time(0), UTC),
        {"openInterest": "10", "premium": "0.5", "funding": "0.001", "impactPxs": ["99", "101"]},
    )])

    first = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-09"},
    ).json()
    second = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2025-12-20", "end": "2025-12-31"},
    ).json()

    assert first["history_from"] == second["history_from"] == earliest.isoformat()
    order = [(item["venue"], item["id"]) for item in first["series"]]
    assert order.index(("Hyperliquid", "hl_premium")) > order.index(("Binance", "premium"))


def test_empty_store_returns_unavailable_no_data_points_with_null_provenance(client):
    body = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    ).json()
    assert body["history_from"] is None
    assert len(body["series"]) == 17
    for item in body["series"]:
        assert item["status"] == "unavailable"
        assert item["source"] is None
        assert item["as_of_utc"] is None
        assert item["last_closed_date"] is None
        for point in item["points"]:
            assert point["value"] is None
            assert point["missing"] is True
            assert point["reason"] == "no-data"
            assert point["gap_before"] is False
            assert point["as_of_utc"] is None
            assert point["source"] is None
            assert point["origin"] is None


def test_exact_5000_day_range_returns_85000_points(client):
    last = dt.date(2026, 1, 9)
    first = last - dt.timedelta(days=4_999)
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": first.isoformat(), "end": last.isoformat()},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["grid_dates"]) == 5_000
    assert sum(len(item["points"]) for item in body["series"]) == 85_000


def test_5001_day_range_and_invalid_query_fail_before_path_construction(client, monkeypatch):
    def touched(*args, **kwargs):
        pytest.fail("filesystem path constructed before request validation")

    monkeypatch.setattr(daily_store, "daily_path", touched)
    from api.data.perp import snapshot_scan

    last = dt.date(2026, 1, 9)
    monkeypatch.setattr(snapshot_scan, "hl_snapshot_path", touched)
    monkeypatch.setattr(ccxt_adapter, "fetch_ohlcv", touched)
    first = last - dt.timedelta(days=5_000)
    too_wide = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": first.isoformat(), "end": last.isoformat()},
    )
    assert too_wide.status_code == 422
    assert too_wide.json() == {"detail": "perp_invalid_query"}
    invalid = client.get("/api/perp/series", params={"symbol": "DOGE"})
    assert invalid.status_code == 422
    assert invalid.json() == {"detail": "perp_invalid_query"}

    non_ascii_date = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "٢٠٢٦-01-01", "end": "2026-01-02"},
    )
    assert non_ascii_date.status_code == 422
    assert non_ascii_date.json() == {"detail": "perp_invalid_query"}


def test_missing_store_is_200_corrupt_store_is_atomic_sanitized_503(client):
    missing = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert missing.status_code == 200
    missing_body = missing.json()
    assert missing_body["history_from"] is None
    assert all(
        point["value"] is None
        for item in missing_body["series"]
        for point in item["points"]
    )
    path = daily_store.daily_path("Binance", "BTC", "premium")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("corrupt raw path sentinel and numeric sentinel\n", encoding="utf-8")
    corrupt = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert corrupt.status_code == 503
    assert corrupt.json() == {"detail": "perp_store_unavailable"}
    assert "sentinel" not in corrupt.text


def test_api_corrupt_snapshot_store_returns_atomic_sanitized_503(client):
    path = hl_snapshot.hl_snapshot_path("BTC", "2026-01")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not-json PATH_SENTINEL VALUE_SENTINEL\n")
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert response.status_code == 503
    assert response.json() == {"detail": "perp_store_unavailable"}
    assert "PATH_SENTINEL" not in response.text
    assert "VALUE_SENTINEL" not in response.text
    assert "not-json" not in response.text


def test_api_snapshot_json_depth_65_is_sanitized_store_failure(client):
    nested = []
    for _ in range(62):
        nested = [nested]
    envelope = {
        "v": 1, "collected_at_utc": "2026-01-02T23:55:00Z",
        "coin": "BTC", "source": "hyperliquid:metaAndAssetCtxs",
        "ctx": {
            "openInterest": "10", "premium": "0.001", "funding": "-0.002",
            "impactPxs": ["99", "101"], "ignored": nested,
        },
    }
    path = hl_snapshot.hl_snapshot_path("BTC", "2026-01")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(envelope, separators=(",", ":")) + "\n", encoding="utf-8")

    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert response.status_code == 503
    assert response.json() == {"detail": "perp_store_unavailable"}
    assert "ignored" not in response.text

def test_api_torn_csv_returns_atomic_sanitized_store_unavailable(client):
    path = daily_store.daily_path("Binance", "BTC", "premium")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"2026-01-01,1,2026-01-02T00:00:00Z,forward,1\npartial raw value sentinel"
    )
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert response.status_code == 503
    assert response.json() == {"detail": "perp_store_unavailable"}
    assert "sentinel" not in response.text


def test_api_event_enumeration_failure_returns_sanitized_store_unavailable(client, monkeypatch):
    from api.data.perp import securefs

    folder = daily_store.events_dir("Binance", "BTC")
    folder.mkdir(parents=True, exist_ok=True)
    original = securefs.iterdir

    def denied(path, *, root):
        if Path(path) == folder:
            raise securefs.PathIntegrityError("enumeration sentinel")
        return original(path, root=root)

    monkeypatch.setattr(securefs, "iterdir", denied)
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert response.status_code == 503
    assert response.json() == {"detail": "perp_store_unavailable"}
    assert "sentinel" not in response.text


def test_api_uses_one_strict_snapshot_scan_for_all_four_series(client, monkeypatch):
    from api.data.perp import snapshot_scan

    calls = []
    original = snapshot_scan.scan_snapshots

    def count(*args, **kwargs):
        calls.append((args, kwargs))
        return original(*args, **kwargs)

    monkeypatch.setattr(snapshot_scan, "scan_snapshots", count)
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert response.status_code == 200
    assert len(calls) == 1


def test_testclient_fixture_disables_workers_before_and_after_lifespan(monkeypatch):
    import os
    from api.data import attention_pc_refresh, equities_refresh, refresh_worker

    assert os.environ["SCREENER_REFRESH_WORKER"] == "0"
    assert os.environ["SCREENER_ATTENTION_PC_WORKER"] == "0"
    assert refresh_worker.current_worker() is None
    assert equities_refresh.current_worker() is None
    assert attention_pc_refresh.current_worker() is None
    with TestClient(app):
        assert refresh_worker.current_worker() is None
        assert equities_refresh.current_worker() is None
        assert attention_pc_refresh.current_worker() is None
    assert refresh_worker.current_worker() is None
    assert equities_refresh.current_worker() is None
    assert attention_pc_refresh.current_worker() is None

def test_snapshot_scan_admission_rejects_third_without_scanning_or_early_release(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    entered = [Event(), Event()]
    release = Event()
    scans = []

    from api.data.perp import snapshot_scan
    original = snapshot_scan.scan_snapshots

    def blocked(*args, **kwargs):
        index = len(scans)
        scans.append(index)
        entered[index].set()
        assert release.wait(timeout=10)
        return original(*args, **kwargs)

    monkeypatch.setattr(snapshot_scan, "scan_snapshots", blocked)
    args = ("BTC", "2026-01-01", "2026-01-02")
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(series.build_series_response, *args)
        second = pool.submit(series.build_series_response, *args)
        assert entered[0].wait(timeout=5) and entered[1].wait(timeout=5)
        assert first.cancel() is False
        with pytest.raises(series.ScanBusyError):
            series.build_series_response(*args)
        assert len(scans) == 2
        release.set()
        first.result(timeout=10)
        second.result(timeout=10)


def test_cancelled_async_request_retains_scan_permit_until_thread_finishes(monkeypatch):
    import asyncio
    import threading
    from contextlib import suppress
    from api.data.perp import snapshot_scan

    entered = [threading.Event(), threading.Event()]
    finished = [threading.Event(), threading.Event()]
    release = threading.Event()
    count_lock = threading.Lock()
    count = 0
    original = snapshot_scan.scan_snapshots

    def blocked(*args, **kwargs):
        nonlocal count
        with count_lock:
            index = count
            count += 1
        if index >= 2:
            return original(*args, **kwargs)
        entered[index].set()
        try:
            assert release.wait(timeout=10)
            return original(*args, **kwargs)
        finally:
            finished[index].set()

    monkeypatch.setattr(snapshot_scan, "scan_snapshots", blocked)

    async def scenario():
        args = ("BTC", "2026-01-01", "2026-01-02")
        first = asyncio.create_task(asyncio.to_thread(series.build_series_response, *args))
        second = asyncio.create_task(asyncio.to_thread(series.build_series_response, *args))
        assert await asyncio.to_thread(entered[0].wait, 5)
        assert await asyncio.to_thread(entered[1].wait, 5)
        first.cancel()
        with suppress(asyncio.CancelledError):
            await first
        with pytest.raises(series.ScanBusyError):
            await asyncio.to_thread(series.build_series_response, *args)
        assert count == 2
        release.set()
        await second
        assert await asyncio.to_thread(finished[0].wait, 5)
        assert await asyncio.to_thread(finished[1].wait, 5)
        date = dt.date(2026, 1, 9)
        for _ in range(100):
            try:
                scan = await asyncio.to_thread(series._scan_snapshots, "BTC", date, date, date)
                break
            except series.ScanBusyError:
                await asyncio.sleep(0.01)
        else:
            pytest.fail("scan permits were not released after the underlying worker finished")
        assert isinstance(scan, snapshot_scan.ScanResult)

    asyncio.run(scenario())


def test_snapshot_scan_permit_is_released_after_error(monkeypatch):
    from api.data.perp import snapshot_scan

    original = snapshot_scan.scan_snapshots
    calls = 0

    def fail_once(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise snapshot_scan.StoreIntegrityError("synthetic")
        return original(*args, **kwargs)

    monkeypatch.setattr(snapshot_scan, "scan_snapshots", fail_once)
    date = dt.date(2026, 1, 9)
    with pytest.raises(snapshot_scan.StoreIntegrityError):
        series._scan_snapshots("BTC", dt.date(2026, 1, 9), date, date)
    assert isinstance(series._scan_snapshots("BTC", date, date, date), snapshot_scan.ScanResult)


def test_api_scan_busy_is_not_a_success_or_empty_series(client, monkeypatch):
    def busy(*_args, **_kwargs):
        raise series.ScanBusyError("synthetic")

    monkeypatch.setattr(series, "_scan_snapshots", busy)
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert response.status_code == 503
    assert response.json() == {"detail": "perp_scan_busy"}
def test_fixed_six_snapshot_round_trip_preserves_s1_and_s2_provenance(client):
    from api.data.perp import snapshot_scan

    day = dt.date(2026, 1, 9)
    stamp = dt.datetime(2026, 1, 9, 23, 55, tzinfo=UTC)
    ctx = {
        "openInterest": "10",
        "premium": "0.25",
        "funding": "0.001",
        "impactPxs": ["99", "101"],
    }
    _write_snapshots([(stamp, ctx)])
    path = hl_snapshot.hl_snapshot_path("BTC", "2026-01")
    assert "2026-01-09T23:55:00.000000Z" in path.read_text(encoding="utf-8")
    assert hl_snapshot.close_value("BTC", day, "premium") == "0.25"
    strict = snapshot_scan.scan_snapshots("BTC", day, day, day)
    assert strict.series["hl_premium"].points[day].value == 0.25
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": day.isoformat(), "end": day.isoformat()},
    )
    assert response.status_code == 200
    premium = next(item for item in response.json()["series"] if item["id"] == "hl_premium")
    assert premium["points"][0]["value"] == 0.25
    assert premium["points"][0]["source"] == "hyperliquid:metaAndAssetCtxs"
    assert premium["points"][0]["as_of_utc"] == "2026-01-09T23:55:00.000000Z"
def test_api_same_instant_mixed_timestamp_tie_selects_later_physical_line(client):
    import json

    day = dt.date(2026, 1, 9)
    path = hl_snapshot.hl_snapshot_path("BTC", "2026-01")
    path.parent.mkdir(parents=True, exist_ok=True)
    base = {
        "v": 1,
        "coin": "BTC",
        "source": "hyperliquid:metaAndAssetCtxs",
        "ctx": {"premium": "0.11", "openInterest": "10", "funding": "0.001", "impactPxs": ["99", "101"]},
    }
    first = {
        **base,
        "collected_at_utc": "2026-01-09T23:55:00Z",
        "server_date": "Mon, 05 Jan 2026 00:00:00 GMT",
    }
    later = {
        **base,
        "collected_at_utc": "2026-01-09T23:55:00.000000Z",
        "server_date": "Tue, 06 Jan 2026 00:00:00 GMT",
        "ctx": {**base["ctx"], "premium": "0.22"},
    }
    path.write_bytes(
        (json.dumps(first, separators=(",", ":")) + "\n"
         + json.dumps(later, separators=(",", ":")) + "\n").encode("utf-8")
    )

    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": day.isoformat(), "end": day.isoformat()},
    )
    assert response.status_code == 200
    point = next(item for item in response.json()["series"] if item["id"] == "hl_premium")["points"][0]
    assert point["date"] == day.isoformat()
    assert point["value"] == 0.22
    assert point["source"] == "hyperliquid:metaAndAssetCtxs"
    assert dt.datetime.fromisoformat(point["as_of_utc"].replace("Z", "+00:00")) == dt.datetime(
        2026, 1, 9, 23, 55, tzinfo=UTC
    )
def test_daily_differing_repeat_keeps_first_api_value(client):
    day = dt.date(2026, 1, 5)
    path = daily_store.daily_path("Binance", "BTC", "premium")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "2026-01-05,1,2026-01-06T00:00:00Z,backfill,1\n"
        "2026-01-05,2,2026-01-06T00:00:00Z,backfill,1\n",
        encoding="utf-8",
    )
    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": day.isoformat(), "end": day.isoformat()},
    )
    assert response.status_code == 200
    item = next(
        row for row in response.json()["series"]
        if (row["venue"], row["id"]) == ("Binance", "premium")
    )
    assert item["points"][0]["value"] == 1.0
    assert item["points"][0]["origin"] == "backfill"


def test_absent_bounds_default_to_last_365_days_and_one_sided_bounds_reject_pre_filesystem(
    client, monkeypatch,
):
    from api.data.perp import snapshot_scan

    response = client.get("/api/perp/series", params={"symbol": "BTC"})
    assert response.status_code == 200
    body = response.json()
    expected_end = NOW.date() - dt.timedelta(days=1)
    expected_start = expected_end - dt.timedelta(days=364)
    assert body["closed_through"] == expected_end.isoformat()
    assert body["grid_dates"] == [
        (expected_start + dt.timedelta(days=offset)).isoformat()
        for offset in range(365)
    ]

    markers = {
        "symbol": "BTC", "venue": "Binance", "series_id": "premium",
        "rule": "percentile_low",
    }
    marker_response = client.get("/api/perp/markers", params=markers)
    assert marker_response.status_code == 200

    def forbidden(*_args, **_kwargs):
        pytest.fail("filesystem or cache access before one-sided-range rejection")

    monkeypatch.setattr(daily_store, "daily_path", forbidden)
    monkeypatch.setattr(snapshot_scan, "hl_snapshot_path", forbidden)
    monkeypatch.setattr(cache, "ohlcv_path", forbidden)
    monkeypatch.setattr(ccxt_adapter, "fetch_ohlcv", forbidden)
    monkeypatch.setattr(Path, "open", forbidden)
    requests = [
        ("/api/perp/series", {"symbol": "BTC", "start": "2026-01-01"}),
        ("/api/perp/series", {"symbol": "BTC", "end": "2026-01-02"}),
        ("/api/perp/markers", {**markers, "start": "2026-01-01"}),
        ("/api/perp/markers", {**markers, "end": "2026-01-02"}),
    ]
    for path, params in requests:
        response = client.get(path, params=params)
        assert response.status_code == 422
        assert response.json() == {"detail": "perp_invalid_query"}

def test_api_malformed_unterminated_snapshot_returns_sanitized_503(client):
    path = hl_snapshot.hl_snapshot_path("BTC", "2026-01")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'{"v":1,"private":"UNTERMINATED_SNAPSHOT_SENTINEL"')

    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-02"},
    )
    assert response.status_code == 503
    assert response.json() == {"detail": "perp_store_unavailable"}
    assert "UNTERMINATED_SNAPSHOT_SENTINEL" not in response.text


def test_price_and_derived_series_reject_invalid_ohlc_and_accept_extreme_valid_bars(
    client, monkeypatch,
):
    current = dt.datetime(2026, 2, 1, 12, tzinfo=UTC)
    monkeypatch.setattr(series, "utc_now", lambda: current)
    monkeypatch.setattr(ccxt_adapter, "_now", lambda: pd.Timestamp(current))
    invalid_values = [
        ("open", float("nan")), ("open", 0.0), ("open", 1e-101), ("open", 1e101),
        ("open", 98.0), ("open", 102.0),
        ("high", float("inf")), ("high", 0.0), ("high", 1e-101),
        ("high", 1e101), ("high", 99.0),
        ("low", float("-inf")), ("low", 0.0), ("low", 1e-101),
        ("low", 1e101), ("low", 100.5),
        ("close", float("nan")), ("close", 0.0), ("close", 1e-101),
        ("close", 1e101), ("close", 98.0), ("close", 102.0),
    ]
    rows = [(dt.date(2026, 1, 1), 100.0, 101.0, 99.0, 100.0)]
    invalid_days = []
    for index, (field, value) in enumerate(invalid_values, start=2):
        day = dt.date(2026, 1, index)
        ohlc = {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0}
        ohlc[field] = value
        rows.append((day, ohlc["open"], ohlc["high"], ohlc["low"], ohlc["close"]))
        invalid_days.append(day)
    extreme_days = (dt.date(2026, 1, 24), dt.date(2026, 1, 25))
    rows.extend(
        (day, value, value, value, value)
        for day, value in zip(extreme_days, (1e-100, 1e100), strict=True)
    )
    _write_ohlcv(rows, current)

    response = client.get(
        "/api/perp/series",
        params={"symbol": "BTC", "start": "2026-01-01", "end": "2026-01-25"},
    )
    assert response.status_code == 200
    items = {
        (item["venue"], item["id"]): item for item in response.json()["series"]
    }
    prices = {point["date"]: point for point in items[("CCXT", "price")]["points"]}
    day_ranges = {point["date"]: point for point in items[("Derived", "day_range")]["points"]}
    for day in invalid_days:
        expected_as_of = (day + dt.timedelta(days=1)).isoformat() + "T00:00:00Z"
        for point in (prices[day.isoformat()], day_ranges[day.isoformat()]):
            assert point["value"] is None
            assert point["reason"] == "input-gap"
            assert point["missing"] is True
            assert point["source"] == "fixture-cache"
            assert point["as_of_utc"] == expected_as_of
            assert point["origin"] is None
    for day, value in zip(extreme_days, (1e-100, 1e100), strict=True):
        assert prices[day.isoformat()]["value"] == value
        assert day_ranges[day.isoformat()]["value"] == 0.0
