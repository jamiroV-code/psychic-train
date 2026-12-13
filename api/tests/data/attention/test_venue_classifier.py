"""Table-driven venue answer classifier and fetcher-to-reason contract tests (WP6 step 49, AC-A13, OT-13)."""
from __future__ import annotations

from datetime import date

import httpx
import pytest

from api.data.attention import spot_volume, venue_classifier as vc
from api.data.attention.types import SourceSeries
from api.tests.network_guard import deny_network

TODAY = date(2026, 10, 31)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    deny_network(monkeypatch)


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_kraken_unknown_asset_pair_is_not_listed():
    with _client(lambda r: httpx.Response(200, json={"error": ["EQuery:Unknown asset pair"]})) as c:
        s = spot_volume.fetch_kraken("NOPE", c, TODAY)
    assert s.reason == "not listed"
    assert vc.classify("kraken", s) == (vc.NOT_LISTED, vc.EFFECT_FACT)


@pytest.mark.parametrize("err_str", ["EAPI:Rate limit exceeded", "EService: Throttled"])
def test_kraken_rate_limit_strings_are_rate_limited(err_str):
    with _client(lambda r: httpx.Response(200, json={"error": [err_str]})) as c:
        s = spot_volume.fetch_kraken("ETH", c, TODAY)
    assert vc.classify("kraken", s) == (vc.RATE_LIMITED, vc.EFFECT_VENUE_STOP)


def test_kraken_too_many_requests_is_rate_limited_and_marked_unverified():
    # R-6: EGeneral:Too many requests is unverified against live Kraken, kept in closed list
    assert "EGeneral:Too many requests" in spot_volume.KRAKEN_RATE_LIMIT_STRINGS
    with _client(lambda r: httpx.Response(200, json={"error": ["EGeneral:Too many requests"]})) as c:
        s = spot_volume.fetch_kraken("ETH", c, TODAY)
    assert s.reason == "rate-limited: EGeneral:Too many requests"
    assert vc.classify("kraken", s) == (vc.RATE_LIMITED, vc.EFFECT_VENUE_STOP)


@pytest.mark.parametrize("err_str", [
    "EAPI:Rate limit exceeded",
    "EService: Throttled",
    "EGeneral:Too many requests",  # unverified (R-6)
])
def test_kraken_each_rate_limit_string_through_the_fetcher_gives_its_fixed_reason(err_str):
    with _client(lambda r: httpx.Response(200, json={"error": [f"{err_str} extra-secret-detail"]})) as c:
        s = spot_volume.fetch_kraken("ETH", c, TODAY)
    assert s.reason == f"rate-limited: {err_str}"
    assert "extra-secret-detail" not in s.reason
    assert vc.classify("kraken", s) == (vc.RATE_LIMITED, vc.EFFECT_VENUE_STOP)


def test_kraken_other_error_is_failed_with_the_fixed_reason():
    with _client(lambda r: httpx.Response(200, json={"error": ["EGeneral:Internal error secret=123"]})) as c:
        s = spot_volume.fetch_kraken("ETH", c, TODAY)
    assert s.reason == "fetch-failed: KrakenError"
    cls, effect = vc.classify("kraken", s)
    assert effect == vc.EFFECT_COIN_FAILURE


def test_binance_400_invalid_symbol_is_not_listed():
    with _client(lambda r: httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})) as c:
        s = spot_volume.fetch_binance("NOPE", c, TODAY)
    assert s.reason == "not listed"
    assert vc.classify("binance", s) == (vc.NOT_LISTED, vc.EFFECT_FACT)


def test_binance_400_code_minus_1121_is_not_listed():
    with _client(lambda r: httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})) as c:
        s = spot_volume.fetch_binance("ZZZ", c, TODAY)
    assert s.reason == "not listed"
    assert vc.classify("binance", s) == (vc.NOT_LISTED, vc.EFFECT_FACT)


def test_binance_400_with_another_code_or_a_non_json_body_is_a_named_http_400_failure():
    with _client(lambda r: httpx.Response(400, json={"code": -1100, "msg": "Illegal characters secret"})) as c:
        s1 = spot_volume.fetch_binance("BTC", c, TODAY)
    assert s1.reason == "fetch-failed: HTTPStatusError HTTP 400"
    assert vc.classify("binance", s1)[1] == vc.EFFECT_COIN_FAILURE

    with _client(lambda r: httpx.Response(400, text="<html>bad request secret</html>")) as c:
        s2 = spot_volume.fetch_binance("BTC", c, TODAY)
    assert s2.reason == "fetch-failed: HTTPStatusError HTTP 400"
    assert vc.classify("binance", s2)[1] == vc.EFFECT_COIN_FAILURE


@pytest.mark.parametrize("status", [429, 418])
def test_binance_429_and_418_stop_the_venue(status):
    with _client(lambda r: httpx.Response(status, text="rate limit secret")) as c:
        s = spot_volume.fetch_binance("BTC", c, TODAY)
    assert vc.classify("binance", s) == (vc.RATE_LIMITED, vc.EFFECT_VENUE_STOP)


@pytest.mark.parametrize("status", [429, 418])
def test_binance_429_and_418_through_the_fetcher_are_rate_limited(status):
    with _client(lambda r: httpx.Response(status, text="banned")) as c:
        s = spot_volume.fetch_binance("BTC", c, TODAY)
    assert s.reason == f"fetch-failed: HTTPStatusError HTTP {status}"
    assert vc.classify("binance", s) == (vc.RATE_LIMITED, vc.EFFECT_VENUE_STOP)


def test_binance_451_is_blocked():
    with _client(lambda r: httpx.Response(451, text="restricted region")) as c:
        s = spot_volume.fetch_binance("BTC", c, TODAY)
    assert vc.classify("binance", s) == (vc.BLOCKED, vc.EFFECT_VENUE_STOP)


def test_coinbase_404_is_not_listed():
    with _client(lambda r: httpx.Response(404, json={"message": "NotFound"})) as c:
        s = spot_volume.fetch_coinbase("NOPE", c, TODAY)
    assert s.reason == "not listed"
    assert vc.classify("coinbase", s) == (vc.NOT_LISTED, vc.EFFECT_FACT)


def test_coinbase_400_is_a_named_failure():
    with _client(lambda r: httpx.Response(400, json={"message": "bad param"})) as c:
        s = spot_volume.fetch_coinbase("BTC", c, TODAY)
    assert s.reason == "fetch-failed: HTTPStatusError HTTP 400"
    assert vc.classify("coinbase", s)[1] == vc.EFFECT_COIN_FAILURE


def test_coinbase_429_is_rate_limited():
    with _client(lambda r: httpx.Response(429, text="slow down")) as c:
        s = spot_volume.fetch_coinbase("BTC", c, TODAY)
    assert vc.classify("coinbase", s) == (vc.RATE_LIMITED, vc.EFFECT_VENUE_STOP)


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_5xx_is_server_error(status):
    s = SourceSeries("exchange_volume", "BTC", [], "unavailable", f"fetch-failed: HTTPStatusError HTTP {status}")
    assert vc.classify("binance", s) == (vc.SERVER_ERROR, vc.EFFECT_COIN_FAILURE)


@pytest.mark.parametrize("exc_cls", [httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError])
def test_timeout_and_connect_error_are_network_error(exc_cls):
    def boom(r):
        raise exc_cls("secret-host-ip")

    with _client(boom) as c:
        s = spot_volume.fetch_binance("BTC", c, TODAY)
    assert vc.classify("binance", s) == (vc.NETWORK_ERROR, vc.EFFECT_COIN_FAILURE)


def test_defillama_empty_is_empty_fact():
    s = SourceSeries("defillama", "BTC", [], "unavailable", "empty response")
    assert vc.classify("defillama", s) == (vc.NOT_LISTED, vc.EFFECT_FACT)


def test_defillama_4xx_is_a_fact_and_5xx_is_server_error():
    for status in (400, 404, 429):
        s = SourceSeries("defillama", "BTC", [], "unavailable", f"fetch-failed: HTTPStatusError HTTP {status}")
        assert vc.classify("defillama", s) == (vc.NOT_LISTED, vc.EFFECT_FACT)
    s500 = SourceSeries("defillama", "BTC", [], "unavailable", "fetch-failed: HTTPStatusError HTTP 503")
    assert vc.classify("defillama", s500) == (vc.SERVER_ERROR, vc.EFFECT_COIN_FAILURE)


def test_status_is_parsed_from_fetch_failed_reason_text():
    assert vc.parse_http_status("fetch-failed: HTTPStatusError HTTP 429") == 429
    assert vc.parse_http_status("fetch-failed: HTTPStatusError HTTP 503") == 503
    assert vc.parse_http_status("fetch-failed: ConnectTimeout") is None


def test_btc_asked_as_xbt_and_doge_as_xdg_on_kraken():
    seen = []

    def h(r):
        seen.append(r.url.params["pair"])
        return httpx.Response(200, json={"error": ["EQuery:Unknown asset pair"]})

    with _client(h) as c:
        s_btc = spot_volume.fetch_kraken("BTC", c, TODAY)
        s_doge = spot_volume.fetch_kraken("DOGE", c, TODAY)
        s_eth = spot_volume.fetch_kraken("ETH", c, TODAY)
    assert seen == ["XBTUSD", "XDGUSD", "ETHUSD"]
    assert (s_btc.symbol, s_doge.symbol, s_eth.symbol) == ("BTC", "DOGE", "ETH")


def test_unknown_exception_class_is_a_coin_level_failure_named_by_class():
    s = SourceSeries("exchange_volume", "BTC", [], "unavailable", "fetch-failed: WeirdCustomError")
    cls, effect = vc.classify("binance", s)
    assert effect == vc.EFFECT_COIN_FAILURE
    assert "WeirdCustomError" in s.reason


def test_no_reason_or_sample_ever_contains_a_raw_provider_message():
    secret = "SUPER_SECRET_PROVIDER_BODY_999"
    with _client(lambda r: httpx.Response(400, json={"code": -9999, "msg": secret})) as c:
        assert secret not in spot_volume.fetch_binance("BTC", c, TODAY).reason
    with _client(lambda r: httpx.Response(400, text=secret)) as c:
        assert secret not in spot_volume.fetch_coinbase("BTC", c, TODAY).reason
    with _client(lambda r: httpx.Response(200, json={"error": [f"EGeneral:{secret}"]})) as c:
        assert secret not in spot_volume.fetch_kraken("BTC", c, TODAY).reason
