"""CoinGecko categories, row 7 (Phase 08 CG2/CG5). Fake ledger, MockTransport, fake codec; no network."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data.pair_trading import coingecko_categories as cat, coingecko_client as cg, coingecko_store as st, sources
from api.tests.pair_trading.cg_fakes import FAKE_KEY, FakeCodec, Ledger, approve, client, ctx

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
BODY = [{"id": "layer-1", "name": "Layer 1 (L1)", "market_cap": 2.5e12, "market_cap_change_24h": 0.8,
         "content": "long text", "top_3_coins": ["x"], "volume_24h": 9e10, "updated_at": "2026-12-09T11:50:00Z"},
        {"id": "meme-token", "name": "Meme", "market_cap": 6e10, "market_cap_change_24h": -2.1,
         "volume_24h": 4e9, "updated_at": "2026-12-09T11:50:00Z", "top_3_coins_id": ["y"]},
        {"name": "no id"}]


@pytest.fixture(autouse=True)
def _setup(monkeypatch):
    monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())
    approve(cat.SOURCE_ID)


def run(seen, ledger=None, status=200, now=NOW):
    def h(req: httpx.Request):
        seen.append(req.url.path)
        return httpx.Response(status, json=BODY if status == 200 else {"status": {"error_code": 10010}})
    c = ctx(lambda: now.timestamp(), ledger, fetchers={cat.SOURCE_ID: client(h)})
    return cat.collector_jobs()[0].run(c)


def test_projection_keeps_the_allow_list_and_drops_rows_without_an_id():
    seen = []
    assert run(seen).ok and seen == ["/api/v3/coins/categories"]
    _, got = st.newest(cat.SOURCE_ID)
    rows = got.value["rows"]
    assert [r["id"] for r in rows] == ["layer-1", "meme-token"]
    assert set(rows[0]) == {"id", "name", "market_cap", "market_cap_change_24h", "volume_24h", "updated_at"}
    assert "top_3_coins" not in json.dumps(rows) and "content" not in json.dumps(rows)


def test_daily_refresh_checked_hourly_after_23_hours():
    seen = []
    run(seen)
    run(seen, now=NOW + timedelta(hours=23))                    # exactly 23 h: not due
    assert seen == ["/api/v3/coins/categories"]
    run(seen, now=NOW + timedelta(hours=23, seconds=1))
    assert len(seen) == 2


def test_an_unreadable_newest_copy_is_due_at_once(monkeypatch):
    run([])
    from api.tests.pair_trading.cg_fakes import RaisingCodec
    monkeypatch.setattr(st, "DEFAULT_CODEC", RaisingCodec())
    assert cat.due(NOW + timedelta(minutes=5))


def test_copies_older_than_48_hours_are_pruned_newest_never():
    st.write(cat.SOURCE_ID, {"rows": []}, fetched_at=NOW - timedelta(hours=49))
    st.write(cat.SOURCE_ID, {"rows": []}, fetched_at=NOW - timedelta(hours=47))
    run([], now=NOW + timedelta(hours=1))                       # newest is 48 h old here: not 23 h fresh -> fetch
    names = sorted(p.name for p in st.root(cat.SOURCE_ID).iterdir())
    assert names == ["20261207T130000Z.bin", "20261209T130000Z.bin"]


@pytest.mark.parametrize("case,reason", [("key", "Demo key missing"), ("budget", "monthly-budget-reached"),
                                         ("rejected", "Demo key rejected")])
def test_three_failure_reasons(monkeypatch, case, reason):
    seen = []
    if case == "key":
        monkeypatch.delenv(cg.KEY_ENV)
    r = run(seen, Ledger(refuse="monthly-budget-reached") if case == "budget" else None,
            status=403 if case == "rejected" else 200)
    assert not r.ok and r.detail == reason and bool(seen) == (case == "rejected")
    assert sources._read_status(cat.SOURCE_ID)["reason"] == reason
