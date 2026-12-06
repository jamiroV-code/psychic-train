"""Owner-PC CoinGecko probe (Phase 04 Step C7): paced calls through the client and a ledger, stop at the first
failure, stop rule (a) before any request, and reports without CoinGecko values. Fake transport; no network."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone

import httpx
import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import coingecko_client as cg
from api.data.pair_trading import coingecko_store as st
from api.scripts import pair_trading_probe_activity as probe
from api.tests.pair_trading.cg_fakes import FAKE_KEY, FakeCodec, Ledger, client
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, _m, install
from api.tests.pair_trading.test_activity_coingecko_derivatives import ROW
from api.tests.pair_trading.test_activity_coingecko_tickers import TICKER

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def registry() -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"]["solana"] = {"symbol": "SOL", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "SOLUSDT", "USDT"), _m("binance-spot", "SOLUSDC", "USDC"), _m("bybit-spot", "SOLUSDT", "USDT"),
        _m("binance-usdm", "SOLUSDT", "USDT", kind="perp")]}
    return reg


@pytest.fixture(autouse=True)
def _setup(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())
    install(tmp_path, monkeypatch, registry=registry())
    monkeypatch.setattr(probe.row3, "_universe_ids", lambda today: {"solana", "bitcoin"})
    yield
    screen.clear_cache()


def ctx(handler, sleeps, ledger=None):
    from api.data.pair_trading import collector, sources
    fake = client(handler)
    return collector.Context(clock=lambda: NOW.timestamp(), sleep=sleeps.append, ledger=ledger or Ledger(),
                             permits=sources.permits, record_status=sources.record_status,
                             fetchers={"coingecko-tickers": fake, "coingecko-derivatives": fake})


def tickers_handler(seen, fail_at=None):
    def h(req: httpx.Request):
        seen.append(req)
        if fail_at is not None and len(seen) == fail_at:
            return httpx.Response(429, json={})
        if req.url.path.endswith("/derivatives"):
            return httpx.Response(200, json=[ROW, {**ROW, "symbol": "SOLUSD_PERP"}])
        return httpx.Response(200, json={"tickers": [TICKER] + [{**TICKER, "target": f"X{i}"} for i in range(99)]})
    return h


def test_cg0_paced_counts_and_no_values_in_the_report():
    seen, sleeps = [], []
    doc = probe.cg0(ctx(tickers_handler(seen), sleeps), ["solana", "bitcoin", "ethereum"], month_used=100)
    assert doc["requests"] == 3 and doc["stopped"] is None and len(seen) == 3
    assert sleeps == [2.5, 2.5]                                       # at least 2.5 s between calls
    sol = doc["coins"][0]
    assert sol["tickers_on_page_1"] == 100 and sol["more_pages"] is True and sol["bytes"] > 0
    assert {(v["source_id"], v["quote"], v["on_page_1"]) for v in sol["verified_venues"]} == {
        ("binance-spot", "USDT", True), ("binance-spot", "USDC", False), ("bybit-spot", "USDT", False)}
    assert len(doc["verified_venues_not_on_page_1"]) == 2 + 2        # SOL USDC + Bybit; BTC USDC + Bybit
    text = json.dumps(doc)
    for value in ("0.0147", "1500000", "260000000", "68.1"):
        assert value not in text
    assert all(dict(r.url.params) == {"depth": "true", "dex_pair_format": "symbol", "page": "1"} for r in seen)


def test_cg0_stops_at_the_first_failure():
    seen, sleeps = [], []
    doc = probe.cg0(ctx(tickers_handler(seen, fail_at=2), sleeps), ["solana", "bitcoin", "ethereum"], month_used=0)
    assert doc["stopped"] == {"coin_id": "bitcoin", "reason": "rate-limited"} and len(seen) == 2
    assert len(doc["coins"]) == 1


def test_cg0_ledger_refusal_stops_without_a_request():
    seen = []
    doc = probe.cg0(ctx(tickers_handler(seen), [], Ledger(refuse="share-exhausted")), ["solana"], month_used=0)
    assert doc["stopped"]["reason"] == "rate-limited" and seen == []


def test_stop_rule_a_refuses_before_any_request():
    seen = []
    left = probe.planned_left(NOW)                                    # 8150 x (1.5 days left of 30) = 407.5, up
    assert left == 408
    with pytest.raises(probe.Refused):
        probe.cg0(ctx(tickers_handler(seen), []), ["solana"] * 76, month_used=9500 - left - 75)
    assert seen == []
    assert probe.stop_rule(9500 - left - 76, 76, NOW)["fits"] is True


def test_cg6_field_names_maps_matches_and_unit_sample_on_console_only(capsys):
    seen, sleeps = [], []
    doc = probe.cg6(ctx(tickers_handler(seen), sleeps), "solana", show_unit_sample=True)
    assert doc["requests"] == 2 and sleeps == [2.5]
    assert doc["row2"]["allow_list_missing"] == [] and "trust_score" in doc["row2"]["field_names"]
    assert doc["row2"]["market_identifiers"] == ["binance"]
    r3 = doc["row3"]
    assert r3["rows_on_page_1"] == 2 and r3["more_pages"] is False and r3["matched_verified_perp_rows"] == 1
    assert r3["symbol_forms"] == {"binance_futures": ["SOLUSDT", "SOLUSD_PERP"]} and r3["allow_list_missing"] == []
    assert dict(seen[1].url.params)["coin_ids"] == "solana"
    out = capsys.readouterr().out
    assert "funding_rate=0.005" in out and "0.005" not in json.dumps(doc)


def test_dry_run_sends_nothing(monkeypatch, capsys):
    monkeypatch.setattr(probe, "_universe_ids", lambda: ["solana", "bitcoin"])
    monkeypatch.setattr(cg, "get", lambda *a, **k: pytest.fail("a request in a dry run"))
    assert probe.main(["--cg0", "--dry-run"]) == 0
    assert '"planned_requests": 2' in capsys.readouterr().out
