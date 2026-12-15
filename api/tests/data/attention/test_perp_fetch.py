"""Tests for api.data.attention.perp_fetch (WP2 steps 17-18, AC-6, AC-19)."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import source_halt
from api.data.pair_trading import budget, sources
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _approved_sources(tmp_path, monkeypatch, *, approve: bool = True):
    rows = json.loads(Path(sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in rows.get("sources", []):
        if row.get("id") in ("binance-usdm-activity", "hyperliquid-activity"):
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = bool(approve)
            if approve:
                row["approval"] = {
                    "status": "approved",
                    "date": "2026-12-14",
                    "scope": scope,
                    "record_ref": "test-approval",
                }
            else:
                row["approval"] = {
                    "status": "pending",
                    "date": None,
                    "scope": scope,
                    "record_ref": None,
                }
    p = tmp_path / "sources.json"
    p.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def _ts(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)


# --- Parse tests ---


def test_parse_open_interest_hist_reads_value_and_base():
    from api.data.attention import perp_fetch

    today = date(2026, 12, 15)
    payload = [
        {"symbol": "BTCUSDT", "sumOpenInterest": "100000.5", "sumOpenInterestValue": "9500000000.25", "timestamp": _ts(date(2026, 12, 14))},
        {"symbol": "BTCUSDT", "sumOpenInterest": "99000.0", "sumOpenInterestValue": "9400000000.0", "timestamp": _ts(date(2026, 12, 13))},
    ]
    out = perp_fetch.parse_open_interest_hist(payload, today)
    assert out == {
        date(2026, 12, 14): (9500000000.25, 100000.5),
        date(2026, 12, 13): (9400000000.0, 99000.0),
    }


def test_row_dated_today_is_dropped():
    from api.data.attention import perp_fetch

    today = date(2026, 12, 15)
    payload = [
        {"symbol": "BTCUSDT", "sumOpenInterest": "100.0", "sumOpenInterestValue": "1000.0", "timestamp": _ts(today)},
        {"symbol": "BTCUSDT", "sumOpenInterest": "90.0", "sumOpenInterestValue": "900.0", "timestamp": _ts(date(2026, 12, 14))},
    ]
    out = perp_fetch.parse_open_interest_hist(payload, today)
    assert list(out.keys()) == [date(2026, 12, 14)]


@pytest.mark.parametrize("offset,expected_day", [(0, date(2026, 12, 14)), (1, date(2026, 12, 13))])
def test_day_offset_constant_shifts_the_date_by_one(offset, expected_day):
    from api.data.attention import perp_fetch

    today = date(2026, 12, 15)
    payload = [
        {"symbol": "BTCUSDT", "sumOpenInterest": "100.0", "sumOpenInterestValue": "1000.0", "timestamp": _ts(date(2026, 12, 14))},
    ]
    out = perp_fetch.parse_open_interest_hist(payload, today, day_offset=offset)
    assert list(out.keys()) == [expected_day]


def test_malformed_row_is_skipped_not_zero():
    from api.data.attention import perp_fetch

    today = date(2026, 12, 15)
    payload = [
        {"symbol": "BTCUSDT", "sumOpenInterest": "bad", "sumOpenInterestValue": "1000.0", "timestamp": _ts(date(2026, 12, 14))},
        {"symbol": "BTCUSDT", "sumOpenInterest": "100.0", "sumOpenInterestValue": "0", "timestamp": _ts(date(2026, 12, 13))},
        {"symbol": "BTCUSDT", "sumOpenInterest": "100.0", "sumOpenInterestValue": "NaN", "timestamp": _ts(date(2026, 12, 12))},
        {"symbol": "BTCUSDT", "sumOpenInterest": "50.0", "sumOpenInterestValue": "500.0", "timestamp": _ts(date(2026, 12, 11))},
    ]
    out = perp_fetch.parse_open_interest_hist(payload, today)
    assert out == {date(2026, 12, 11): (500.0, 50.0)}


def test_taker_ratio_and_long_short_ratio_parse():
    from api.data.attention import perp_fetch

    today = date(2026, 12, 15)
    taker_payload = [
        {"buySellRatio": "1.15", "buyVol": "100", "sellVol": "87", "timestamp": _ts(date(2026, 12, 14))},
        {"buySellRatio": "0", "timestamp": _ts(date(2026, 12, 13))},
    ]
    ls_payload = [
        {"symbol": "BTCUSDT", "longShortRatio": "1.42", "longAccount": "0.58", "shortAccount": "0.42", "timestamp": _ts(date(2026, 12, 14))},
    ]
    assert perp_fetch.parse_ratio_hist(taker_payload, today, value_key="buySellRatio") == {date(2026, 12, 14): 1.15}
    assert perp_fetch.parse_ratio_hist(ls_payload, today, value_key="longShortRatio") == {date(2026, 12, 14): 1.42}


def test_premium_index_gives_usdt_symbols_and_funding():
    from api.data.attention import perp_fetch

    payload = [
        {"symbol": "BTCUSDT", "lastFundingRate": "-0.00012", "markPrice": "95000"},
        {"symbol": "1000PEPEUSDT", "lastFundingRate": "0.0003", "markPrice": "0.02"},
        {"symbol": "BTCUSDC", "lastFundingRate": "0.0001"},
        {"symbol": "ETHUSDT", "lastFundingRate": "not-a-num"},
    ]
    out = perp_fetch.parse_premium_index(payload)
    assert out == {"BTCUSDT": -0.00012, "1000PEPEUSDT": 0.0003, "ETHUSDT": None}


# --- Fetch tests ---


def test_every_request_goes_through_the_pacer_and_is_counted_including_empty_answers(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=[], headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        out = perp_fetch.fetch_oi_hist("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None)
    assert out == {}
    assert budget.usage("binance_futures_data")["used"] == 1


def test_futures_data_uses_key_binance_futures_data_weight_1(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=[], headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        perp_fetch.fetch_oi_hist("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None)
        perp_fetch.fetch_taker_ratio("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None)
        perp_fetch.fetch_long_short_ratio("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None)
    assert budget.usage("binance_futures_data")["used"] == 3
    assert budget.usage("fapi.binance.com")["used"] == 0


def test_premium_index_uses_key_fapi_weight_10_and_reads_the_used_weight_header(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    payload = [{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}]
    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            json=payload,
            headers={"content-type": "application/json", "X-MBX-USED-WEIGHT-1m": "42"},
        )
    )
    with httpx.Client(transport=transport) as client:
        out = perp_fetch.fetch_premium_index(client=client, sleep=lambda _: None)
    assert out == {"BTCUSDT": 0.0001}
    assert budget.usage("fapi.binance.com")["used"] == perp_fetch.PREMIUM_WEIGHT


def test_418_stops_the_source_and_writes_the_halt_marker(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    transport = httpx.MockTransport(lambda req: httpx.Response(418, text="teapot"))
    with httpx.Client(transport=transport) as client:
        with pytest.raises(perp_fetch.SourceStopped) as ei:
            perp_fetch.fetch_oi_hist("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None, now=now)
    assert ei.value.reason == "http-418"
    halted, reason = source_halt.is_halted("perp_oi", now=now)
    assert halted is True
    assert reason == "http-418"


def test_429_on_futures_data_stops_the_source(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    transport = httpx.MockTransport(lambda req: httpx.Response(429, text="rate limited"))
    with httpx.Client(transport=transport) as client:
        with pytest.raises(perp_fetch.SourceStopped) as ei:
            perp_fetch.fetch_oi_hist("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None, now=now)
    assert ei.value.reason == "http-429"
    halted, _ = source_halt.is_halted("perp_oi", now=now)
    assert halted is True


@pytest.mark.parametrize("status", [418, 429])
def test_418_and_429_make_exactly_one_request_and_no_sleep(isolated_cache, tmp_path, monkeypatch, status):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    calls = []
    sleeps = []

    def handler(req):
        calls.append(str(req.url))
        return httpx.Response(status, text="stop")

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        with pytest.raises(perp_fetch.SourceStopped):
            perp_fetch.fetch_oi_hist("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=sleeps.append)
    assert len(calls) == 1
    assert sleeps == []


def test_ledger_refused_is_a_stop_not_a_crash(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    # Halt the ledger key first
    budget.report("binance_futures_data", used_weight_header=None, status=429)
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        with pytest.raises(perp_fetch.SourceStopped) as ei:
            perp_fetch.fetch_oi_hist("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None)
    assert ei.value.reason == "budget"
    assert calls == []


def test_used_weight_above_80_percent_of_2400_stops_the_run(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            json=[{"symbol": "BTCUSDT", "lastFundingRate": "0.0001"}],
            headers={"content-type": "application/json", "X-MBX-USED-WEIGHT-1m": "1921"},
        )
    )
    with httpx.Client(transport=transport) as client:
        with pytest.raises(perp_fetch.SourceStopped) as ei:
            perp_fetch.fetch_premium_index(client=client, sleep=lambda _: None)
    assert ei.value.reason == "budget"


def test_a_200_with_the_wrong_shape_counts_as_failure_not_zero(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"error": "unexpected"}, headers={"content-type": "application/json"})
    )
    with httpx.Client(transport=transport) as client:
        out = perp_fetch.fetch_oi_hist("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None)
    assert out is None


def test_host_gate_refusal_makes_no_request(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=False)
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        out = perp_fetch.fetch_oi_hist("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None)
    assert out is None
    assert calls == []


def test_user_agent_is_the_honest_one(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    seen_ua = []

    def handler(req):
        seen_ua.append(req.headers.get("user-agent"))
        return httpx.Response(200, json=[], headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        perp_fetch.fetch_oi_hist("BTCUSDT", 2, date(2026, 12, 15), client=client, sleep=lambda _: None)
    assert seen_ua == [perp_fetch.USER_AGENT]
    assert "Mozilla" not in perp_fetch.USER_AGENT


def test_time_budget_returns_partial_and_continues(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import perp_fetch

    _approved_sources(tmp_path, monkeypatch, approve=True)
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        with pytest.raises(perp_fetch.SourceStopped) as ei:
            perp_fetch.fetch_oi_hist(
                "BTCUSDT",
                2,
                date(2026, 12, 15),
                client=client,
                sleep=lambda _: None,
                deadline=100.0,
                monotonic=lambda: 100.5,
            )
    assert ei.value.reason == "budget"
    assert calls == []


def test_p06_documented_sample_shape_and_shipped_defaults():
    """Step 26: P-06 not run yet; pin shipped defaults and documented one-row sample shape."""
    from api.data.attention import perp_fetch, perp_symbols

    assert perp_fetch.BINANCE_OI_DAY_OFFSET == 0
    assert perp_fetch.PREMIUM_WEIGHT == 10
    assert "P-06 not run" in perp_symbols.P06_SCALE_UNIT_NOTE
    sample_row = {
        "symbol": "1000PEPEUSDT",
        "sumOpenInterest": "123456.0",
        "sumOpenInterestValue": "2469120.0",
        "timestamp": _ts(date(2026, 12, 14)),
    }
    parsed = perp_fetch.parse_open_interest_hist([sample_row], date(2026, 12, 15))
    assert parsed == {date(2026, 12, 14): (2469120.0, 123456.0)}
