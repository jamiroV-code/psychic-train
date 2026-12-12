"""CoinGecko row 2, `coingecko-tickers` (Phase 04 Step CG5; P04-12, P04-14): request params, allow-list projection on
disk, newest copy per coin (encrypted), at most 4 coins per hourly tick, failure reasons without a request, and a
failing job never stops the bar sweeps. Fake ledger, MockTransport, fake codec; no network."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import activity_coingecko_tickers as row2
from api.data.pair_trading import coingecko_client as cg
from api.data.pair_trading import coingecko_store as st
from api.data.pair_trading import collector, sources
from api.tests.pair_trading.cg_fakes import FAKE_KEY, FakeCodec, Ledger, client, ctx

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
IDS = [f"coin-{i}" for i in range(6)]
SID = "coingecko-tickers"
# A documented-shape ticker (docs.coingecko.com /coins/{id}/tickers) with fields outside the allow-list.
FIXTURES = Path(__file__).parent / "fixtures" / "activity" / "coingecko"
TICKER = json.loads((FIXTURES / "coins_id_tickers.json").read_text())["tickers"][0]
DEX = {**TICKER, "base": "SOL", "target": "USDC", "market": {"name": "Raydium", "identifier": "raydium"}}


def clock():
    return NOW.timestamp()


@pytest.fixture(autouse=True)
def _setup(request, monkeypatch, isolated_cache):
    screen.clear_cache()
    if not request.node.get_closest_marker("integration"):     # the owner-run live pin keeps the real Demo key
        monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())
    monkeypatch.setattr(row2, "_eligible_ids", lambda today: list(IDS))
    yield
    screen.clear_cache()


def server(seen, status=200):
    def h(req: httpx.Request):
        seen.append(req)
        if status != 200:
            return httpx.Response(status, json={})
        return httpx.Response(200, json={"name": "x", "tickers": [TICKER, DEX]})
    return h


def run(seen, ledger=None, status=200):
    c = ctx(clock, ledger, fetchers={SID: client(server(seen, status))})
    return row2.collector_jobs()[0].run(c)


def test_job_definition():
    (job,) = row2.collector_jobs()
    assert (job.name, job.host, job.cadence_s, job.priority) == (SID, "api.coingecko.com", 3600, 9)


def test_coingecko_params_projection_storage_lines(caplog):
    caplog.set_level(logging.DEBUG)
    seen = []
    r = run(seen)
    assert r.ok and r.requests == 4
    req = seen[0]
    assert req.url.path == "/api/v3/coins/coin-0/tickers"
    assert dict(req.url.params) == {"depth": "true", "dex_pair_format": "symbol", "page": "1"}     # no exchange_ids
    assert req.headers[cg.KEY_HEADER] == FAKE_KEY and FAKE_KEY not in str(req.url)
    assert FAKE_KEY not in caplog.text
    at, got = st.newest_key(SID, "coin-0")
    doc = got.value
    t = doc["tickers"][0]
    assert set(t) == {"market", "base", "target", "coin_id", "target_coin_id", "bid_ask_spread_percentage",
                      "cost_to_move_up_usd", "cost_to_move_down_usd", "volume", "converted_volume", "last_traded_at",
                      "timestamp", "is_stale", "is_anomaly"}
    assert t["market"] == {"identifier": "binance", "name": "Binance"} and t["converted_volume"] == {"usd": 2.6e8}
    assert doc["tickers"][1]["base"] == "SOL" and doc["tickers"][1]["target"] == "USDC"     # DEX keeps its symbols
    raw = next((st.root(SID) / "coin-0").iterdir()).read_bytes()
    for excluded in (b"trust_score", b"trade_url", b"coin_mcap_usd", b"last_fetch_at", b"converted_last"):
        assert excluded not in FakeCodec().decode(raw)
    with pytest.raises(ValueError):
        json.loads(raw)                                                       # not plain JSON on disk
    assert at == NOW


def test_at_most_four_coins_per_tick_unreadable_first_then_older_than_23h():
    for cid in IDS:
        st.replace_newest(SID, cid, {"coin_id": cid, "tickers": []}, fetched_at=NOW - timedelta(hours=1))
    st.replace_newest(SID, "coin-4", {"coin_id": "coin-4", "tickers": []}, fetched_at=NOW - timedelta(hours=30))
    st.replace_newest(SID, "coin-2", {"coin_id": "coin-2", "tickers": []}, fetched_at=NOW - timedelta(hours=23, seconds=1))
    next((st.root(SID) / "coin-5").iterdir()).write_bytes(b"damaged")
    seen = []
    run(seen)
    assert [r.url.path.split("/")[-2] for r in seen] == ["coin-5", "coin-4", "coin-2"]
    for cid in IDS:
        assert len(list((st.root(SID) / cid).iterdir())) == 1                # newest copy only


@pytest.mark.parametrize("setup,reason", [("missing", "Demo key missing"), ("budget", "monthly-budget-reached")])
def test_failure_reasons_send_no_request(monkeypatch, setup, reason):
    if setup == "missing":
        monkeypatch.delenv(cg.KEY_ENV)
    seen = []
    r = run(seen, Ledger(refuse="monthly-budget-reached") if setup == "budget" else None)
    assert not r.ok and r.detail == reason and seen == []
    status = sources._read_status(SID)
    assert status["reason"] == reason and status["unavailable_since"]


def test_key_rejected_stops_after_one_request():
    seen = []
    r = run(seen, status=401)
    assert not r.ok and r.detail == "Demo key rejected" and len(seen) == 1


def test_a_failing_job_does_not_stop_the_bar_sweeps(monkeypatch):
    monkeypatch.delenv(cg.KEY_ENV)
    ran = []
    bar = collector.Job("bars-fake", "api.binance.com", 3600, 20, lambda c: ran.append(1) or collector.JobResult(ok=True))
    out = collector.run_once(NOW.timestamp(), row2.collector_jobs() + [bar], {}, ctx(clock))
    assert [name for name, _ in out] == [SID, "bars-fake"] and ran == [1]
    assert not dict(out)[SID].ok


@pytest.mark.integration
def test_live_shape_pin_owner_only():
    """Owner-run (CG6) with the Demo key set: one row-2 call; the allow-listed paths exist."""
    import time

    from api.data.pair_trading import budget
    c = collector.Context(clock=time.time, sleep=time.sleep, ledger=budget)
    r = cg.get(SID, "/coins/bitcoin/tickers", dict(row2.PARAMS), ctx=c)
    assert r.ok, r.reason
    t = json.loads(r.body)["tickers"][0]
    assert {"market", "base", "target", "bid_ask_spread_percentage", "cost_to_move_up_usd", "cost_to_move_down_usd",
            "converted_volume", "last_traded_at"} <= set(t)
