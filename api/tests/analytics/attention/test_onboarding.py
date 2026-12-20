"""T223 O6: read-only onboarding rows from an isolated cache, no provider calls."""
import socket

import httpx
import pytest

from api.analytics.attention import onboarding
from api.data.attention import coin_ledger, onboarding_store as ob


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("onboarding must not reach the network")
    monkeypatch.setattr(socket.socket, "connect", boom)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", boom)


def test_no_ledger_and_corrupt_ledger(isolated_cache):
    assert onboarding.build().status == "no-ledger"
    ob.ledger_path().parent.mkdir(parents=True, exist_ok=True)
    ob.ledger_path().write_text("{broken")
    assert onboarding.build().status == "corrupt"
    assert ob.ledger_path().read_text() == "{broken"


def test_fixture_rows_names_pending_missing_proposals_and_no_writes(isolated_cache):
    led = coin_ledger.empty()
    led["last_advanced_date"] = "2026-11-01"
    led["coins"]["new"] = coin_ledger._entry({"symbol": "ZZNEW"}, "2026-11-01", state="watching", count=3)
    led["coins"]["new"]["class_evidence"] = {"reason": "no categories"}
    ob.write_ledger(led)
    ob.write_json("wiki_articles_auto.json", {"entries": {"ZZNEW": {"title": "New Coin"}}})
    ob.write_json("pending.json", {"coins": {"ZZNEW": {"trends": {"reason": "volume history 20 of 66 days", "evidence": {}}}}})
    ob.write_json("narrative_proposals.json", {"coins": {"ZZNEW": [{"narrative": "defi", "category": "cat"}]}})
    before = {p: p.read_bytes() for p in ob.root().rglob("*.json")}
    payload = onboarding.build().model_dump(by_alias=True)
    assert payload["mode"] == "shadow" and payload["as_of"] == "2026-11-01"
    row = payload["coins"][0]
    assert (row["symbol"], row["state"], row["days_in_top100"], row["class"]) == ("ZZNEW", "watching", 3, "unknown")
    assert row["sources"]["wikipedia"] == {"state": "name", "value": "New Coin", "reason": ""}
    assert row["sources"]["trends"]["state"] == "pending"
    assert row["sources"]["reddit_x"]["value"] is None
    assert row["sources"]["reddit_x"]["state"] == "missing"
    assert row["pending"][0]["source"] == "trends" and row["proposal"][0]["narrative"] == "defi"
    assert before == {p: p.read_bytes() for p in ob.root().rglob("*.json")}


def test_nothing_pending_is_an_empty_list(isolated_cache):
    led = coin_ledger.empty()
    led["coins"]["new"] = coin_ledger._entry({"symbol": "ZZNEW"}, "2026-11-01", state="inactive", count=0)
    ob.write_ledger(led)
    assert onboarding.build().coins[0].pending == []


def test_owner_view_filter_rank_days_and_telegram(isolated_cache, monkeypatch):
    # Owner view 20-12-26: universe count, filter outcome, rank, days in the universe, Telegram rated/pending.
    monkeypatch.setattr(onboarding, "_universe_view", lambda: ({"ZZIN", "BTC"}, {"ZZOUT": ("stablecoin", "stablecoin")},
                                                              {"BTC": 1, "ZZIN": 40, "ZZOUT": 55}))
    led = coin_ledger.empty()
    led["last_advanced_date"] = "2026-12-20"
    led["coins"]["a"] = coin_ledger._entry({"symbol": "ZZIN"}, "2026-11-01", state="member", count=20)
    led["coins"]["b"] = coin_ledger._entry({"symbol": "ZZOUT"}, "2026-12-01", state="watching", count=3)
    led["coins"]["c"] = coin_ledger._entry({"symbol": "ZZGONE"}, "2026-10-01", state="inactive", count=0)
    ob.write_ledger(led)
    res = onboarding.build()
    assert res.universe_count == 2
    rows = {c.symbol: c for c in res.coins}
    probation = res.probation_days
    assert (rows["ZZIN"].filter, rows["ZZIN"].rank, rows["ZZIN"].days_in_universe) == (
        "approved", 40, 20 - probation + 1)
    assert (rows["ZZOUT"].filter, rows["ZZOUT"].filter_reason, rows["ZZOUT"].days_in_universe) == (
        "rejected", "stablecoin", None)
    assert rows["ZZGONE"].filter == "not-in-snapshot"
    # No bot record: a watching coin waits for the bot, older coins count as rated.
    assert (rows["ZZOUT"].telegram, rows["ZZIN"].telegram, rows["ZZGONE"].telegram) == ("pending", "rated", "rated")
