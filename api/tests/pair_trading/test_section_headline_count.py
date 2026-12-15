"""`/section` `headlines_24h` (PT-UI-2a D-P2-7, P2a-6): the shell's one-line count is computed in Python from the
headline store. Items with `first_seen_at` in `(now - 24 h, now]`, every lane, round-ups included; lanes collected of
lanes approved from the runs of the approved sources; a failure is a named state with no value, never 0."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import headlines as hl
from api.data.pair_trading import headline_store as hs
from api.main import app
from api.routers.pair_trading import universe as universe_router
from api.tests.pair_trading.conftest import REAL_SOURCES

NOW = datetime(2026, 12, 1, 0, 30, tzinfo=timezone.utc)      # the window starts on 30 November
H = timedelta(hours=1)
M = timedelta(minutes=1)


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture(autouse=True)
def registry(isolated_cache, tmp_path, monkeypatch):
    """Every headline source approved except `snapshot-governance` (a not-approved source the count ignores)."""
    doc = json.loads(REAL_SOURCES.read_text(encoding="utf-8"))
    for r in doc["sources"]:
        if r["id"] in hl.HEADLINE_SOURCES:
            r["approval"] = ({"status": "pending", "date": None, "record_ref": None,
                              "scope": {"collect": False, "retain": False, "display": False, "retain_raw": False}}
                             if r["id"] == "snapshot-governance" else
                             {"status": "approved", "date": "2026-11-17", "record_ref": "test fixture",
                              "scope": {"collect": True, "retain": True, "display": True, "retain_raw": False}})
    path = tmp_path / "sources-count.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(path))
    return path


def _item(iid: str, seen: datetime, lane: str = "publisher", roundup: bool = False) -> dict:
    return {"id": iid, "lane": lane, "publisher_id": "gdelt-crypto", "publisher_label": "GDELT", "title": f"T {iid}",
            "source_state": None, "url": f"https://x.example/{iid}", "published_at": _iso(seen - 2 * H),
            "first_seen_at": _iso(seen), "coins": [], "story_id": iid, "other_source_count": 0, "is_roundup": roundup,
            "event_type": None, "scope": "market-wide", "scheduled_for": None, "starts_at": None, "ends_at": None}


def _run(sid: str, at: datetime, ok: bool = True) -> None:
    hs.record_run(sid, _iso(at), ok=ok, reason="" if ok else "timeout")


def test_window_edges_month_boundary_and_roundups():
    hs.append([
        _item("in-edge", NOW - 23 * H - 59 * M),            # 23 h 59 min ago: in
        _item("out-edge", NOW - 24 * H - M),                # 24 h 01 min ago: out
        _item("nov", NOW - 3 * H, lane="official"),        # 30 November: the window crosses the month boundary
        _item("dec", NOW - 10 * M, roundup=True),           # a round-up counts
        _item("now", NOW),                                  # the window's end is included
        _item("later", NOW + M),                            # after now: out
    ])
    _run("gdelt-crypto", NOW - 2 * H)
    c = hl.stored_count(NOW)
    assert (c.stored.state, c.stored.value) == ("ok", 4)
    assert (c.window_start, c.window_end) == ("2026-11-30T00:30:00Z", "2026-12-01T00:30:00Z")
    assert c.stored.prov is not None and c.stored.prov.source_id == "gdelt-crypto"
    assert c.stored.prov.observed_at == _iso(NOW - 2 * H)


def test_count_opens_only_the_month_files_the_window_touches(monkeypatch):
    hs.append([_item("old", datetime(2026, 9, 15, tzinfo=timezone.utc)), _item("new", NOW - H)])
    opened: list[str] = []
    real = hs._items
    monkeypatch.setattr(hs, "_items", lambda p: opened.append(p.name) or real(p))
    assert hs.count_first_seen(_iso(NOW - 24 * H), _iso(NOW)) == 1
    assert opened == ["items-2026-11.json", "items-2026-12.json"]


def test_partial_lanes_state_collected_of_approved():
    _run("gdelt-crypto", NOW - H)                           # publisher
    _run("sec-press", NOW - 30 * H)                         # official: only before the window
    _run("bybit-announcements", NOW - 5 * H, ok=False)      # exchange: a failed run does not count
    c = hl.stored_count(NOW)
    assert (c.lanes_collected, c.lanes_approved) == (1, 5)
    assert (c.stored.state, c.stored.value) == ("ok", 0)    # a served ok 0 only when a lane was collected


def test_a_not_approved_source_is_ignored():
    _run("snapshot-governance", NOW - H)                    # protocol lane, but this source is not approved
    c = hl.stored_count(NOW)
    assert c.lanes_collected == 0 and c.stored.value is None


def test_every_lane_failed_reads_source_unavailable_with_no_value():
    hs.append([_item("a", NOW - H)])
    _run("gdelt-crypto", NOW - 40 * H)
    _run("rekt-news", NOW - 30 * H)
    _run("gdelt-crypto", NOW - 2 * H, ok=False)
    c = hl.stored_count(NOW)
    assert (c.stored.state, c.stored.value) == ("source-unavailable", None)
    assert c.stored.unavailable_since == _iso(NOW - 30 * H)
    assert c.lanes_collected == 0


def test_never_collected_reads_the_never_collected_state_with_no_value():
    c = hl.stored_count(NOW)
    assert (c.stored.state, c.stored.value, c.lanes_collected) == ("not-collected-yet", None, 0)


def test_section_route_serves_the_count(monkeypatch):
    monkeypatch.setattr(universe_router, "_now", lambda: NOW)
    hs.append([_item("a", NOW - H)])
    _run("gdelt-crypto", NOW - H)
    body = TestClient(app).get("/api/pair-trading/section").json()
    h = body["headlines_24h"]
    assert h["stored"]["value"] == 1 and h["stored"]["state"] == "ok"
    assert (h["lanes_collected"], h["lanes_approved"]) == (1, 5)
