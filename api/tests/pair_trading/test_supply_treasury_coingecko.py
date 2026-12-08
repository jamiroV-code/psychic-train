"""CoinGecko public treasury, row 8 (Phase 06 Stage 2b, S2-CG). Fake ledger, MockTransport, fake codec; no network."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data.pair_trading import coingecko_client as cg, coingecko_store as st
from api.data.pair_trading import supply_treasury_coingecko as tr
from api.tests.pair_trading.cg_fakes import FAKE_KEY, FakeCodec, Ledger, RaisingCodec, approve, client, ctx, set_pending

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)


def body(entity="companies", n=2):
    return {"total_holdings": 1000.5, "total_value_usd": 9e10, "market_cap_dominance": 3.2,
            entity: [{"name": f"Holder {i}", "symbol": f"H{i}" if i else None, "country": "US",
                      "total_holdings": 500 - i, "total_entry_value_usd": 1e9, "total_current_value_usd": 5e10,
                      "percentage_of_total_supply": 2.4} for i in range(n)]}


@pytest.fixture(autouse=True)
def _setup(monkeypatch):
    monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())
    approve(tr.SOURCE_ID)
    monkeypatch.setattr(tr, "_eligible_ids", lambda today: ["bitcoin", "ethereum", "dogecoin"])


def handler(seen, status_for=None):
    def h(req: httpx.Request):
        seen.append((req.url.path, dict(req.url.params)))
        entity, _, coin = req.url.path.split("/")[-3:]
        status = (status_for or {}).get((entity, coin), 200)
        if status != 200:
            return httpx.Response(status, json={"error": "not found"})
        return httpx.Response(200, json=body(entity))
    return h


def run(seen, ledger=None, now=NOW, status_for=None):
    c = ctx(lambda: now.timestamp(), ledger, fetchers={tr.SOURCE_ID: client(handler(seen, status_for))})
    return tr.collector_jobs()[0].run(c)


def test_one_page_per_candidate_coin_and_entity_with_the_allow_list():
    seen = []
    res = run(seen)
    assert res.ok and res.requests == 4
    assert sorted(p for p, _ in seen) == ["/api/v3/companies/public_treasury/bitcoin",
                                          "/api/v3/companies/public_treasury/ethereum",
                                          "/api/v3/governments/public_treasury/bitcoin",
                                          "/api/v3/governments/public_treasury/ethereum"]
    assert all(q == {"per_page": "250"} for _, q in seen)
    _, got = st.newest_key(tr.SOURCE_ID, "bitcoin__companies")
    doc = got.value
    assert doc["total_holdings"] == 1000.5 and doc["covered"] is True
    assert set(doc["entries"][0]) == {"name", "symbol", "country", "total_holdings", "total_entry_value_usd",
                                      "percentage_of_total_supply"}
    text = json.dumps(doc)
    assert "total_value_usd\"" not in text and "market_cap_dominance" not in text and "total_current" not in text


def test_never_more_than_ten_calls_a_run(monkeypatch):
    monkeypatch.setattr(tr, "CANDIDATES", ("bitcoin", "ethereum", "solana", "binancecoin", "ripple", "cardano"))
    monkeypatch.setattr(tr, "_eligible_ids", lambda today: list(tr.CANDIDATES))
    seen = []
    res = run(seen)
    assert len(seen) == res.requests == tr.MAX_CALLS == 10


def test_daily_by_hourly_check():
    seen = []
    run(seen)
    run(seen, now=NOW + timedelta(hours=23))
    assert len(seen) == 4
    run(seen, now=NOW + timedelta(hours=23, seconds=1))
    assert len(seen) == 8


def test_unlisted_coin_is_stored_as_not_covered_never_zero():
    seen = []
    run(seen, status_for={("governments", "ethereum"): 404})
    out = tr.holdings("ethereum", NOW)
    gov = next(h for h in out if h["entity"] == "governments")
    assert gov["state"] == "not-covered" and gov["total_holdings"] is None and gov["entries"] == []
    comp = next(h for h in out if h["entity"] == "companies")
    assert comp["state"] == "ok" and comp["fetched_at"] == "2026-12-09T12:00:00Z" and comp["label"] == "via CoinGecko"


def test_not_a_candidate_reads_as_not_covered_and_nothing_stored_reads_as_not_collected_yet():
    assert {h["state"] for h in tr.holdings("dogecoin", NOW)} == {"not-covered"}
    assert {h["state"] for h in tr.holdings("bitcoin", NOW)} == {"not-collected-yet"}


def test_ok_up_to_24h_stale_one_second_later():
    run([])
    assert {h["state"] for h in tr.holdings("bitcoin", NOW + timedelta(hours=24))} == {"ok"}
    assert {h["state"] for h in tr.holdings("bitcoin", NOW + timedelta(hours=24, seconds=1))} == {"stale"}


def test_decrypt_failure_is_source_unavailable(monkeypatch):
    run([])
    monkeypatch.setattr(st, "DEFAULT_CODEC", RaisingCodec())
    out = tr.holdings("bitcoin", NOW)
    assert {h["state"] for h in out} == {"source-unavailable"} and all(h["total_holdings"] is None for h in out)


def test_bytes_on_disk_are_not_plain_json():
    run([])
    files = list(st.root(tr.SOURCE_ID).rglob("*.bin"))
    assert files and all(f.read_bytes().startswith(FakeCodec.PREFIX) for f in files)
    for f in files:
        with pytest.raises(ValueError):
            json.loads(f.read_bytes())


@pytest.mark.parametrize("ledger_refuse", ["halted", "monthly-budget-reached"])
def test_refused_grant_sends_nothing_and_records_the_reason(ledger_refuse):
    seen = []
    res = run(seen, ledger=Ledger(refuse=ledger_refuse))
    assert seen == [] and not res.ok and res.requests == 0


def test_not_approved_or_no_key_sends_nothing(monkeypatch):
    seen = []
    set_pending(tr.SOURCE_ID)
    assert not run(seen).ok and seen == []
    approve(tr.SOURCE_ID)
    monkeypatch.delenv(cg.KEY_ENV)
    res = run(seen)
    assert seen == [] and res.detail == cg.KEY_MISSING


def test_429_stops_the_run_at_the_first_refusal():
    seen = []
    res = run(seen, status_for={("companies", "bitcoin"): 429})
    assert len(seen) == 1 and not res.ok and res.detail == cg.RATE_LIMITED


@pytest.mark.skipif(sys.platform != "win32", reason="real DPAPI exists only on Windows")
def test_real_dpapi_round_trip(monkeypatch):
    monkeypatch.setattr(st, "DEFAULT_CODEC", None)
    run([])
    assert {h["state"] for h in tr.holdings("bitcoin", NOW)} == {"ok"}


def test_empty_list_is_not_covered_and_an_unreadable_copy_is_due_again(monkeypatch):
    def empty(req: httpx.Request):
        entity = req.url.path.split("/")[-3]
        return httpx.Response(200, json={"total_holdings": 0, entity: []})
    c = ctx(lambda: NOW.timestamp(), None, fetchers={tr.SOURCE_ID: client(empty)})
    tr.collector_jobs()[0].run(c)
    assert {h["state"] for h in tr.holdings("bitcoin", NOW)} == {"not-covered"}
    assert tr.due(["bitcoin"], NOW + timedelta(hours=1)) == []
    monkeypatch.setattr(st, "DEFAULT_CODEC", RaisingCodec())
    assert tr.due(["bitcoin"], NOW + timedelta(hours=1)) == [("bitcoin", "companies"), ("bitcoin", "governments")]


@pytest.mark.parametrize("status", [500, 503])
def test_server_error_is_not_cached_as_not_covered_and_is_retried_next_hour(status):
    seen = []
    res = run(seen, status_for={("governments", "bitcoin"): status})
    assert not any(h["state"] == "not-covered" for h in tr.holdings("bitcoin", NOW))
    assert res.ok and res.errors == [f"bitcoin:governments: HTTP {status}"]
    assert ("bitcoin", "governments") in tr.due(["bitcoin"], NOW + timedelta(hours=1))


def test_transport_failure_is_not_cached_as_not_covered():
    def boom(req: httpx.Request):
        raise httpx.ConnectError("x", request=req)
    c = ctx(lambda: NOW.timestamp(), None, fetchers={tr.SOURCE_ID: client(boom)})
    res = tr.collector_jobs()[0].run(c)
    assert not res.ok and {h["state"] for h in tr.holdings("bitcoin", NOW)} == {"not-collected-yet"}
