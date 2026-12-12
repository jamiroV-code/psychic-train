"""CoinGecko coin profile, row 4 (Phase 06 Stage 1, S1-CG2/CG4). Fake ledger, MockTransport, fake codec."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data.pair_trading import coingecko_client as cg, coingecko_coin_profile as cp, coingecko_store as st
from api.tests.pair_trading.cg_fakes import FAKE_KEY, FakeCodec, Ledger, approve, client, ctx

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
IDS = [f"coin-{i}" for i in range(6)]


def clock():
    return NOW.timestamp()


@pytest.fixture(autouse=True)
def _setup(request, monkeypatch):
    if not request.node.get_closest_marker("integration"):     # the owner-run live pin keeps the real Demo key
        monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())
    monkeypatch.setattr(cp, "_eligible_ids", lambda today: list(IDS))
    approve("coingecko-coin-profile")


def server(seen, status=200):
    def h(req: httpx.Request):
        cid = req.url.path.rsplit("/", 1)[-1]
        seen.append(cid)
        if status != 200:
            return httpx.Response(status, json={})
        return httpx.Response(200, json={"id": cid, "symbol": "x", "trust_score": "green", "sentiment_votes_up": 9,
                                         "links": {"homepage": [f"https://{cid}.test"], "twitter_screen_name": "t",
                                                   "whitepaper": "w", "blockchain_site": [], "repos_url": {}},
                                         "platforms": {}, "detail_platforms": {}, "categories": ["c"],
                                         "last_updated": "2026-11-27T11:00:00Z", "description": {"en": "long"}})
    return h


def run(seen, ledger=None, status=200):
    c = ctx(clock, ledger, fetchers={"coingecko-coin-profile": client(server(seen, status))})
    return cp.collector_jobs()[0].run(c)


def test_job_definition():
    (job,) = cp.collector_jobs()
    assert (job.name, job.host, job.cadence_s, job.priority) == ("coingecko-coin-profile", "api.coingecko.com",
                                                                  3600, 9)


def test_at_most_four_coins_per_run_missing_first_then_oldest_and_resume():
    st.replace_newest("coingecko-coin-profile", "coin-0", {"id": "coin-0"}, fetched_at=NOW - timedelta(hours=30))
    st.replace_newest("coingecko-coin-profile", "coin-1", {"id": "coin-1"}, fetched_at=NOW - timedelta(hours=1))
    st.replace_newest("coingecko-coin-profile", "coin-2", {"id": "coin-2"}, fetched_at=NOW - timedelta(hours=40))
    seen = []
    r = run(seen)
    assert r.ok and seen == ["coin-3", "coin-4", "coin-5", "coin-2"]
    seen2 = []
    run(seen2)
    assert seen2 == ["coin-0"]                                  # coin-1 is younger than 23 h
    for cid in IDS:
        assert len(list((st.root("coingecko-coin-profile") / cid).iterdir())) == 1


def test_profile_keeps_only_the_allow_list_on_disk():
    seen = []
    run(seen)
    _, got = st.newest_key("coingecko-coin-profile", "coin-0")
    v = got.value
    assert set(v) - {"fetched_at"} == {"id", "symbol", "platforms", "detail_platforms", "links", "categories",
                                       "last_updated"}
    assert set(v["links"]) == {"homepage", "blockchain_site", "whitepaper", "repos_url"}
    assert "trust_score" not in json.dumps(v) and "sentiment" not in json.dumps(v)


def test_undecryptable_profile_is_refetched_first_and_replaced():
    for cid in IDS:
        st.replace_newest("coingecko-coin-profile", cid, {"id": cid}, fetched_at=NOW - timedelta(hours=1))
    bad = next((st.root("coingecko-coin-profile") / "coin-3").iterdir())
    bad.write_bytes(b"damaged")
    seen = []
    run(seen)
    assert seen == ["coin-3"]
    assert st.newest_key("coingecko-coin-profile", "coin-3")[1].state == "ok"


def test_ledger_refusal_ends_the_run():
    seen = []
    r = run(seen, Ledger(refuse="share-exhausted"))
    assert not r.ok and seen == [] and r.detail == "rate-limited"


@pytest.mark.parametrize("status,reason", [(401, "Demo key rejected"), (429, "rate-limited")])
def test_key_rejected_or_429_stops_the_job(status, reason):
    seen = []
    r = run(seen, status=status)
    assert not r.ok and seen == ["coin-0"] and r.detail == reason


def test_missing_key_no_request(monkeypatch):
    monkeypatch.delenv(cg.KEY_ENV)
    seen = []
    r = run(seen)
    assert not r.ok and r.detail == "Demo key missing" and seen == []


def test_partial_success_reason_names_coins_and_reasons_only():
    from api.data.pair_trading import sources

    def h(req: httpx.Request):
        cid = req.url.path.rsplit("/", 1)[-1]
        if cid == "coin-1":
            return httpx.Response(500, json={})
        if cid == "coin-2":
            raise httpx.ConnectError(f"boom {req.url} {req.headers.get(cg.KEY_HEADER)}")
        return server([])(req)
    c = ctx(clock, None, fetchers={"coingecko-coin-profile": client(h)})
    r = cp.collector_jobs()[0].run(c)
    reason = sources._read_status("coingecko-coin-profile")["reason"]
    assert r.ok and reason == "coin-1: HTTP 500; coin-2: request failed: ConnectError"            # T-P06-1
    assert FAKE_KEY not in reason and "http" not in reason.lower().replace("http 500", "")


@pytest.mark.integration
def test_live_shape_pin_owner_only():
    """Owner-run (S1-H3) with the Demo key set: one `/coins/{id}` call; the allow-listed paths exist."""
    import time

    from api.data.pair_trading import budget, collector
    c = collector.Context(clock=time.time, sleep=time.sleep, ledger=budget)
    r = cg.get("coingecko-coin-profile", "/coins/bitcoin", dict(cp.PARAMS), ctx=c)
    assert r.ok, r.reason
    doc = json.loads(r.body)
    assert {"id", "symbol", "platforms", "links", "categories", "last_updated"} <= set(doc)
    assert {"homepage", "blockchain_site", "whitepaper", "repos_url"} <= set(doc["links"])
