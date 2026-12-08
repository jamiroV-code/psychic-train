"""CoinGecko market chart, row 5 (Phase 08 CG2/CG5). Fake ledger, MockTransport, fake codec; no network."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data.pair_trading import coingecko_client as cg, coingecko_market_chart as mc, coingecko_store as st
from api.scripts import pair_trading_coingecko_backfill as backfill
from api.tests.pair_trading.cg_fakes import FAKE_KEY, FakeCodec, Ledger, approve, client, ctx

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
IDS = ["coin-a", "coin-b", "nomkt-1", "nomkt-2"]
DAY_MS = 86_400_000
D0 = int(datetime(2026, 12, 7, tzinfo=timezone.utc).timestamp() * 1000)


def clock():
    return NOW.timestamp()


@pytest.fixture(autouse=True)
def _setup(monkeypatch):
    monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())
    monkeypatch.setattr(mc, "eligible_ids", lambda today: list(IDS))
    monkeypatch.setattr(mc, "no_market", lambda cid: cid.startswith("nomkt"))
    approve(mc.SOURCE_ID)


def body(days=3):
    pts = [D0 + i * DAY_MS for i in range(days - 1)] + [D0 + (days - 2) * DAY_MS + 3_600_000 * 11]
    return {"prices": [[t, 100.0 + i] for i, t in enumerate(pts)],
            "market_caps": [[t, 1e9 + i] for i, t in enumerate(pts)],
            "total_volumes": [[t, 5e6 + i] for i, t in enumerate(pts)], "trust_score": "green", "extra": [1]}


def server(seen, status=200, payload=None):
    def h(req: httpx.Request):
        seen.append((req.url.path, dict(req.url.params)))
        if status != 200:
            return httpx.Response(status, json={"status": {"error_code": 10002}})
        return httpx.Response(200, json=payload or body())
    return h


def run(seen, ledger=None, status=200):
    c = ctx(clock, ledger, fetchers={mc.SOURCE_ID: client(server(seen, status))})
    return mc.collector_jobs()[0].run(c)


def test_job_definition():
    (job,) = mc.collector_jobs()
    assert (job.name, job.host, job.cadence_s) == ("coingecko-market-chart", "api.coingecko.com", 3600)


def test_projection_keeps_only_the_three_lists():
    p = mc.project(json.dumps(body()))
    assert set(p) == {"prices", "market_caps", "total_volumes"}
    assert p["prices"][0] == (D0, 100.0)
    with pytest.raises(ValueError):
        mc.project(b"[]")


def test_one_request_per_run_latest_for_no_market_coins_first_then_history():
    seen, ledger = [], Ledger()
    r = run(seen, ledger)
    assert r.ok and r.requests == 1 and len(ledger.acquired) == 1
    assert seen == [("/api/v3/coins/nomkt-1/market_chart", {"vs_currency": "usd", "days": "2",
                                                              "interval": "daily"})]
    run(seen)
    assert seen[-1][0] == "/api/v3/coins/nomkt-2/market_chart"
    run(seen)                                                    # both latest prices fresh: history next
    assert seen[-1] == ("/api/v3/coins/coin-a/market_chart", {"vs_currency": "usd", "days": "365",
                                                               "interval": "daily"})
    assert st.newest_key(mc.SOURCE_ID, "latest.coin-a") is None  # a coin with a market gets no latest price


def test_latest_price_is_the_newest_point_with_its_time():
    seen = []
    run(seen)
    at, got = st.newest_key(mc.SOURCE_ID, "latest.nomkt-1")
    v = got.value
    assert v["price_usd"] == 102.0 and v["observed_at"] == "2026-12-08T11:00:00Z"
    assert v["series_kind"] == "coingecko-aggregate-daily" and at == NOW
    assert "trust_score" not in json.dumps(v) and "market_caps" not in v


def test_history_is_dated_kept_and_merged_by_date():
    c = ctx(clock, fetchers={mc.SOURCE_ID: client(server([]))})
    mc.store_history("coin-a", {"prices": [(D0 - 5 * DAY_MS, 90.0)], "market_caps": [], "total_volumes": []},
                     now=NOW - timedelta(days=40))
    mc.fetch("coin-a", "history", ctx=c, now=NOW)
    _, got = st.newest_key(mc.SOURCE_ID, "history.coin-a")
    recs = got.value["records"]
    assert got.value["kind"] == "dated-history"
    assert [r["date"] for r in recs] == ["2026-12-02", "2026-12-07", "2026-12-08"]       # the older date is kept
    assert all(r["label"] == "via CoinGecko" for r in recs)
    assert recs[-1] == {"date": "2026-12-08", "price_usd": 102.0, "market_cap_usd": 1e9 + 2, "volume_usd": 5e6 + 2,
                        "label": "via CoinGecko"}
    assert len(list((st.root(mc.SOURCE_ID) / "history.coin-a").iterdir())) == 1         # newest copy only


def test_history_due_missing_first_then_older_than_30_days():
    for cid, age in (("coin-a", 31), ("coin-b", 29)):
        st.replace_newest(mc.SOURCE_ID, f"history.{cid}", {"records": []}, fetched_at=NOW - timedelta(days=age))
    assert mc.history_due(IDS, NOW) == ["nomkt-1", "nomkt-2", "coin-a"]


def test_history_due_refreshes_the_oldest_copy_first():
    for cid, age in (("coin-a", 31), ("coin-b", 45)):
        st.replace_newest(mc.SOURCE_ID, f"history.{cid}", {"records": []}, fetched_at=NOW - timedelta(days=age))
    assert mc.history_due(["coin-a", "coin-b"], NOW) == ["coin-b", "coin-a"]


def test_latest_due_after_23_hours():
    st.replace_newest(mc.SOURCE_ID, "latest.nomkt-1", {"price_usd": 1}, fetched_at=NOW - timedelta(hours=22))
    st.replace_newest(mc.SOURCE_ID, "latest.nomkt-2", {"price_usd": 1}, fetched_at=NOW - timedelta(hours=23, seconds=1))
    assert mc.latest_due(["nomkt-1", "nomkt-2"], NOW) == ["nomkt-2"]


@pytest.mark.parametrize("case,reason", [("key", "Demo key missing"), ("budget", "monthly-budget-reached"),
                                         ("rejected", "Demo key rejected")])
def test_three_failure_reasons(monkeypatch, case, reason):
    from api.data.pair_trading import sources
    seen = []
    if case == "key":
        monkeypatch.delenv(cg.KEY_ENV)
    r = run(seen, Ledger(refuse="monthly-budget-reached") if case == "budget" else None,
            status=403 if case == "rejected" else 200)
    assert not r.ok and r.detail == reason
    assert bool(seen) == (case == "rejected")                    # no request without a key or a ledger grant
    assert sources._read_status(mc.SOURCE_ID)["reason"] == reason


def test_stored_bytes_are_not_plain_json():
    run([])
    (f,) = list((st.root(mc.SOURCE_ID) / "latest.nomkt-1").iterdir())
    raw = f.read_bytes()
    assert raw.startswith(FakeCodec.PREFIX) and b"price_usd" not in raw


def test_backfill_paces_requests_and_stops_on_a_refusal():
    seen, sleeps = [], []
    c = ctx(clock, fetchers={mc.SOURCE_ID: client(server(seen))})
    c.sleep = sleeps.append
    assert backfill.run(c, out=lambda *_: None) == 0
    assert [p for p, _ in seen] == [f"/api/v3/coins/{cid}/market_chart" for cid in IDS]
    assert all(q["days"] == "365" for _, q in seen) and sleeps == [1.5] * 3
    seen.clear()
    assert backfill.run(c, out=lambda *_: None) == 0 and seen == []          # nothing due on a rerun
    for cid in IDS:
        st.replace_newest(mc.SOURCE_ID, f"history.{cid}", {"records": []}, fetched_at=NOW - timedelta(days=31))
    c2 = ctx(clock, Ledger(refuse="monthly-budget-reached"), fetchers={mc.SOURCE_ID: client(server(seen))})
    assert backfill.run(c2, out=lambda *_: None) == 3 and seen == []


def test_backfill_dry_run_sends_nothing():
    seen, lines = [], []
    c = ctx(clock, fetchers={mc.SOURCE_ID: client(server(seen))})
    assert backfill.run(c, dry_run=True, out=lines.append) == 0
    assert seen == [] and lines[0] == "4 coin(s) due for the 365-day history"
