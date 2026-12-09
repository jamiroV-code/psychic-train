"""Headline store (Phase 05a Step D; CR-P05-5): metadata only, atomic writes, 90-day rolling prune."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from api.data import cache
from api.data.pair_trading import headline_store as hs

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _store_isolated(isolated_cache):
    return isolated_cache


def _iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def _item(iid, seen: datetime, **kw) -> dict:
    base = {"id": iid, "lane": "exchange-announcement", "publisher_id": "bybit-announcements",
            "publisher_label": "Bybit announcements", "title": f"Notice {iid}", "summary": None,
            "source_state": None, "url": f"https://x.example/{iid}", "published_at": _iso(seen),
            "first_seen_at": _iso(seen), "coins": [], "story_id": iid, "other_source_count": 0,
            "is_roundup": False, "event_type": "other", "scope": "coin", "scheduled_for": None, "starts_at": None,
            "ends_at": None}
    base.update(kw)
    return base


def test_files_live_under_the_cache_root(isolated_cache):
    hs.append([_item("a", NOW)])
    assert (isolated_cache / "pair_trading" / "headlines" / "items-2026-12.json").exists()


def test_write_then_read_back_across_the_month_boundary():
    nov, dec = datetime(2026, 11, 30, 23, tzinfo=timezone.utc), datetime(2026, 12, 1, 1, tzinfo=timezone.utc)
    assert hs.append([_item("n", nov), _item("d", dec)]) == 2
    assert [i["id"] for i in hs.read()] == ["n", "d"]
    assert [i["id"] for i in hs.read(since=_iso(dec))] == ["d"]
    assert [i["id"] for i in hs.read(until=_iso(nov))] == ["n"]
    assert hs.get("d")["title"] == "Notice d" and hs.get("zz") is None


def test_second_append_keeps_first_seen_and_updates_only_story_fields():
    hs.append([_item("a", NOW)])
    later = _item("a", NOW + timedelta(hours=2), title="changed", story_id="b", other_source_count=1,
                  source_state="resolved")
    assert hs.append([later]) == 0
    got = hs.get("a")
    assert got["first_seen_at"] == _iso(NOW) and got["title"] == "Notice a"
    assert (got["story_id"], got["other_source_count"], got["source_state"]) == ("b", 1, "resolved")


def test_filters_by_lane_and_coin():
    tag = {"coin_id": "pepe", "symbol": "PEPE", "rule": "cashtag", "matched_text": "$PEPE"}
    hs.append([_item("a", NOW, coins=[tag]), _item("s", NOW, lane="service-status", event_type=None)])
    assert [i["id"] for i in hs.read(lane="service-status")] == ["s"]
    assert [i["id"] for i in hs.read(coin_id="pepe")] == ["a"]


def test_no_body_field_reaches_disk(isolated_cache):
    hs.append([_item("a", NOW, description="FULL BODY TEXT", body="x", summary="excerpt")])
    raw = (isolated_cache / "pair_trading" / "headlines" / "items-2026-12.json").read_text()
    assert "FULL BODY TEXT" not in raw and "excerpt" not in raw
    assert set(json.loads(raw)["items"][0]) == set(hs.FIELDS)


def test_prune_drops_day_91_keeps_day_89_and_the_run_log_too():
    hs.append([_item("old", NOW - timedelta(days=91)), _item("new", NOW - timedelta(days=89))])
    hs.record_run("bybit-announcements", _iso(NOW - timedelta(days=91)), ok=True)
    hs.record_run("bybit-announcements", _iso(NOW - timedelta(days=89)), ok=True)
    assert hs.prune(NOW) == 1
    assert [i["id"] for i in hs.read()] == ["new"]
    assert [r["at"] for r in hs.runs("bybit-announcements")] == [_iso(NOW - timedelta(days=89))]


def test_interrupted_write_keeps_the_old_file(monkeypatch):
    hs.append([_item("a", NOW)])

    def boom(src, dst):
        raise OSError("disk full")

    with monkeypatch.context() as m:
        m.setattr(cache.os, "replace", boom)
        with pytest.raises(OSError):
            hs.append([_item("b", NOW)])
    assert [i["id"] for i in hs.read()] == ["a"]


def test_runs_last_collected_tagging_state_snapshots_and_disable():
    assert hs.last_collected_at() is None and hs.runs("status-kraken") == []
    hs.record_run("status-kraken", "2026-12-09T10:00:00Z", ok=True, items=2)
    hs.record_run("status-kraken", "2026-12-09T10:05:00Z", ok=False, reason="timeout")
    assert hs.last_collected_at() == "2026-12-09T10:00:00Z"
    assert [r["ok"] for r in hs.runs("status-kraken")] == [True, False]
    hs.write_tagging_state("abc", {"pepe": True})
    assert hs.read_tagging_state()["collectable"] == {"pepe": True}
    assert hs.read_snapshot("bybit-spot") is None
    hs.write_snapshot("bybit-spot", {"at": "x", "symbols": {}})
    assert hs.read_snapshot("bybit-spot") == {"at": "x", "symbols": {}}
    assert hs.disabled("status-base") is None
    hs.disable("status-base", "2026-12-09T10:00:00Z", "source_unavailable")
    assert hs.disabled("status-base")["reason"] == "source_unavailable"


# Phase 05b (CR-P05-14, Q-B6): the disabled marker carries `disabled_at` and expires after 24 h.
def test_disabled_marker_expires_after_a_day_and_re_latches():
    hs.disable("gdelt-crypto", _iso(NOW), "rate_limited")
    assert hs.disabled("gdelt-crypto")["disabled_at"] == _iso(NOW)
    assert hs.disabled("gdelt-crypto", now=NOW + timedelta(hours=23, minutes=59))
    assert hs.disabled("gdelt-crypto", now=NOW + timedelta(seconds=hs.DISABLED_RETRY_S)) is None
    assert hs.DISABLED_RETRY_S == 86400
    hs.disable("gdelt-crypto", _iso(NOW + timedelta(days=1)), "rate_limited")      # still bad: latched again
    assert hs.disabled("gdelt-crypto", now=NOW + timedelta(days=1, hours=1))


def test_a_05a_marker_without_disabled_at_expires_from_at():
    p = hs.root() / "disabled" / "status-base.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"at": _iso(NOW), "reason": "source_unavailable"}))
    assert hs.disabled("status-base", now=NOW + timedelta(hours=1))
    assert hs.disabled("status-base", now=NOW + timedelta(days=2)) is None


def test_validators_round_trip_atomically_under_the_cache_root(monkeypatch):
    writes = []
    real = cache._atomic_write_json
    monkeypatch.setattr(cache, "_atomic_write_json", lambda doc, p: (writes.append(p), real(doc, p)))
    assert hs.read_validators("fed-press") == {}
    hs.write_validators("fed-press", {"https://a.example/f": {"etag": '"e"'}})
    assert hs.read_validators("fed-press") == {"https://a.example/f": {"etag": '"e"'}}
    assert writes == [hs.root() / "validators" / "fed-press.json"]
    assert str(writes[0]).startswith(str(cache.cache_root()))
