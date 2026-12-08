"""CoinGecko global figures, row 6 (Phase 08 CG2/CG5). Fake ledger, MockTransport, fake codec; no network."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data.pair_trading import coingecko_client as cg, coingecko_global as gl, coingecko_store as st, sources
from api.tests.pair_trading.cg_fakes import FAKE_KEY, FakeCodec, Ledger, approve, client, ctx

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
BODY = {"data": {"active_cryptocurrencies": 17000, "markets": 1300, "upcoming_icos": 0,
                 "total_market_cap": {"usd": 3.1e12, "eur": 2.9e12}, "total_volume": {"usd": 1.2e11, "btc": 1e6},
                 "market_cap_percentage": {"btc": 56.1, "eth": 12.0},
                 "market_cap_change_percentage_24h_usd": -1.25, "updated_at": 1765281600}}


def clock():
    return NOW.timestamp()


@pytest.fixture(autouse=True)
def _setup(monkeypatch):
    monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())
    approve(gl.SOURCE_ID)


def run(seen, ledger=None, status=200, now=NOW):
    def h(req: httpx.Request):
        seen.append(req.url.path)
        return httpx.Response(status, json=BODY if status == 200 else {"status": {"error_code": 10010}})
    c = ctx(lambda: now.timestamp(), ledger, fetchers={gl.SOURCE_ID: client(h)})
    return gl.collector_jobs()[0].run(c)


def test_job_is_hourly_and_requests_global_once():
    (job,) = gl.collector_jobs()
    assert (job.name, job.cadence_s) == ("coingecko-global", 3600)
    seen, ledger = [], Ledger()
    assert run(seen, ledger).ok and seen == ["/api/v3/global"] and len(ledger.acquired) == 1


def test_projection_drops_every_unlisted_field():
    run([])
    _, got = st.newest(gl.SOURCE_ID)
    v = got.value
    assert set(v) - {"fetched_at"} == {"total_market_cap", "total_volume", "market_cap_percentage",
                                       "market_cap_change_percentage_24h_usd", "active_cryptocurrencies", "markets",
                                       "updated_at"}
    assert v["total_market_cap"] == {"usd": 3.1e12} and v["total_volume"] == {"usd": 1.2e11}
    assert "upcoming_icos" not in json.dumps(v)
    with pytest.raises(ValueError):
        gl.project(b"{}")


def test_copies_older_than_48_hours_are_pruned_newest_never():
    st.write(gl.SOURCE_ID, {"x": 1}, fetched_at=NOW - timedelta(hours=48))
    st.write(gl.SOURCE_ID, {"x": 2}, fetched_at=NOW - timedelta(hours=48, seconds=1))
    run([])
    names = sorted(p.name for p in st.root(gl.SOURCE_ID).iterdir())
    assert names == ["20261207T120000Z.bin", "20261209T120000Z.bin"]


@pytest.mark.parametrize("case,reason", [("key", "Demo key missing"), ("budget", "monthly-budget-reached"),
                                         ("rejected", "Demo key rejected")])
def test_three_failure_reasons(monkeypatch, case, reason):
    seen = []
    if case == "key":
        monkeypatch.delenv(cg.KEY_ENV)
    r = run(seen, Ledger(refuse="monthly-budget-reached") if case == "budget" else None,
            status=403 if case == "rejected" else 200)
    assert not r.ok and r.detail == reason and bool(seen) == (case == "rejected")
    assert sources._read_status(gl.SOURCE_ID)["reason"] == reason
    assert st.newest(gl.SOURCE_ID) is None


def test_stored_bytes_are_not_plain_json():
    run([])
    (f,) = list(st.root(gl.SOURCE_ID).iterdir())
    assert f.read_bytes().startswith(FakeCodec.PREFIX) and b"total_market_cap" not in f.read_bytes()
