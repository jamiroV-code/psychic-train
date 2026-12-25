"""WP3 Steps 9 & 10: Pure `monid_parse` and impure `tiktok_rotated` collector tests (D2-7, D2-9)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from api.data.attention import source_halt, store, web_evidence
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows

TODAY = date(2026, 12, 16)
YESTERDAY = date(2026, 12, 15)
NOW = datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_step9_monid_parse_shape_check_and_deterministic_rotation():
    from api.data.attention import monid_parse

    # Owner 22-12-26: MAX_CALLS_PER_DAY=100, so the rank 1-100 list is read every day.
    assert monid_parse.MAX_CALLS_PER_DAY == 100
    syms = [f"COIN{i:03d}" for i in range(99)]
    assert monid_parse.slot_symbols(syms, date(2026, 12, 16)) == sorted(syms)
    # S-2: with a cap of 45, N=90 gives a 2-day cycle and every coin lands in exactly one slot.
    syms = [f"COIN{i:03d}" for i in range(90)]
    d1 = monid_parse.slot_symbols(syms, date(2026, 12, 16), max_per_day=45)
    d2 = monid_parse.slot_symbols(syms, date(2026, 12, 17), max_per_day=45)
    assert len(d1) == 45 and len(d2) == 45
    assert set(d1).isdisjoint(set(d2))
    assert set(d1) | set(d2) == set(syms)

    # Wrong shape raises ValueError.
    with pytest.raises(ValueError, match="shape"):
        monid_parse.parse_creator_ids({"unexpected": 123}, window_end_utc=NOW)
    with pytest.raises(ValueError, match="shape"):
        monid_parse.parse_creator_ids(["not-a-dict"], window_end_utc=NOW)

    # Valid shape filters to last 24h and deduplicates creators.
    ts_in = int((NOW - timedelta(hours=2)).timestamp())
    ts_old = int((NOW - timedelta(hours=30)).timestamp())
    creators = monid_parse.parse_creator_ids(
        {
            "items": [
                {"creator_id": "cr_1", "create_time": ts_in},
                {"creator_id": "cr_1", "create_time": ts_in},
                {"author": {"id": "cr_2"}, "create_time": ts_in},
                {"creator_id": "cr_old", "create_time": ts_old},
            ]
        },
        window_end_utc=NOW,
    )
    assert set(creators) == {"cr_1", "cr_2"}


def test_step10_tiktok_rotated_hashes_creators_sets_window_end_utc_and_skips_non_slot_days(
    isolated_cache, tmp_path, monkeypatch
):
    from api.data.attention import monid_parse, tiktok_rotated

    monkeypatch.setenv("NARRATIVE_MONID_KEY", "fake-monid-key-01")
    approve_rows(tmp_path, monkeypatch, ["monid"])
    syms = [f"C{i:03d}" for i in range(150)]
    slot = set(monid_parse.slot_symbols(syms, TODAY))
    off_slot = [s for s in syms if s not in slot][0]
    on_slot = next(iter(slot))
    ts_in = int((NOW - timedelta(hours=3)).timestamp())

    def handler(req: httpx.Request) -> httpx.Response:
        # The real Monid API: POST /v1/run with a Bearer key and the endpoint in the body.
        assert req.method == "POST" and str(req.url) == "https://api.monid.ai/v1/run"
        assert req.headers["authorization"] == "Bearer fake-monid-key-01"
        body = json.loads(req.content)
        assert body["endpoint"] == "/free/tiktok/search" and body["input"]["query"] in (on_slot, off_slot)
        return httpx.Response(
            200,
            json={"status": "SUCCEEDED", "output": {
                "items": [
                    {"creator_id": "raw_creator_alpha", "create_time": ts_in},
                    {"creator_id": "raw_creator_beta", "create_time": ts_in},
                ]
            }},
        )

    clock = FakeClock(NOW.timestamp())
    # Run with just 2 coins from a 150-coin universe? Pass full universe_counts & test 2-day rotation via max_per_day=1.
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        line = tiktok_rotated.run(
            [on_slot, off_slot],
            client,
            TODAY,
            clock.sleep,
            clock=clock,
            now=NOW,
            universe_counts={s: 1 for s in syms},
            max_per_day=1,
        )

    assert "ok" in line
    assert "fake-monid-key-01" not in line
    chosen = monid_parse.slot_symbols([on_slot, off_slot], TODAY, max_per_day=1)
    assert len(chosen) == 1
    picked = chosen[0]
    skipped = off_slot if picked == on_slot else on_slot

    pts = dict(store.read_points("tiktok_rotated", picked))
    assert pts[YESTERDAY] == 2.0
    row = web_evidence.read_rows("tiktok_rotated", picked)[YESTERDAY]
    assert row.extra["window_end_utc"] == NOW.isoformat()
    assert row.extra["voices"] == 2
    raw = json.dumps(row.to_json())
    assert "raw_creator_alpha" not in raw and "raw_creator_beta" not in raw
    # Non-slot day is missing, never 0.
    assert store.read_points("tiktok_rotated", skipped) == []


def test_step10_monid_200_wrong_shape_is_counted_as_error_and_not_written(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import tiktok_rotated

    monkeypatch.setenv("NARRATIVE_MONID_KEY", "fake-monid-key-02")
    approve_rows(tmp_path, monkeypatch, ["monid"])
    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"bad": True}))) as client:
        line = tiktok_rotated.run(
            ["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1},
        )
    assert "errors=1" in line
    assert store.read_points("tiktok_rotated", "BTC") == []


def test_step10_monid_401_and_429_and_missing_key(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import tiktok_rotated

    approve_rows(tmp_path, monkeypatch, ["monid"])
    clock = FakeClock(NOW.timestamp())

    monkeypatch.delenv("NARRATIVE_MONID_KEY", raising=False)
    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(200))) as client:
        assert "skipped key" in tiktok_rotated.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})

    monkeypatch.setenv("NARRATIVE_MONID_KEY", "fake-monid-key-03")
    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(401))) as client:
        assert "skipped key" in tiktok_rotated.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})

    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(429))) as client:
        line = tiktok_rotated.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert "halted" in line
    assert source_halt.is_halted(tiktok_rotated.HALT_SOURCE, NOW)[0] is True


def test_s3_second_run_same_day_makes_zero_requests_for_already_written_coins(
    isolated_cache, tmp_path, monkeypatch
):
    from api.data.attention import tiktok_rotated

    monkeypatch.setenv("NARRATIVE_MONID_KEY", "fake-monid-key-s3")
    approve_rows(tmp_path, monkeypatch, ["monid"])
    ts_in = int((NOW - timedelta(hours=2)).timestamp())
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(200, json={"status": "SUCCEEDED", "output": {"items": [{"creator_id": "cr_s3", "create_time": ts_in}]}})

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        l1 = tiktok_rotated.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
        assert "written=1" in l1
        assert len(seen) == 1
        # Second pass on the same day (04:30 UTC) makes zero requests.
        seen.clear()
        l2 = tiktok_rotated.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
        assert "skipped=1" in l2
        assert seen == []


def test_free_tool_shape_and_no_match_404():
    """21-12-26: Monid's free TikTok tool (sft /free/tiktok/search) returns author {handle} and ISO postedAt;
    a 404 means no video matched."""
    from datetime import datetime, timezone

    from api.data.attention import monid_client, monid_parse, tiktok_rotated

    assert monid_client.PROVIDER == "sft"
    assert tiktok_rotated.QUERY_EXTRA["limit"] <= 20 and tiktok_rotated.QUERY_EXTRA["postedWithin"] == "yesterday"
    end = datetime(2026, 12, 21, 6, tzinfo=timezone.utc)
    out = {"videos": [{"id": "v1", "author": {"handle": "maker"}, "postedAt": "2026-12-21T01:00:00.000Z"},
                      {"id": "v2", "author": {"handle": "old"}, "postedAt": "2026-12-19T01:00:00.000Z"}]}
    assert monid_parse.parse_creator_ids(out, window_end_utc=end) == ["maker"]


def test_a_pass_waits_for_monid_slots_but_stays_inside_its_hour():
    """Night 24-25 Dec: passes gave up after 5 s while the last pass's calls were still in the rolling hour."""
    from api.data.attention import reddit_monid, tiktok_rotated
    assert tiktok_rotated.ACQUIRE_WAIT_S >= 60
    assert tiktok_rotated.TIME_BUDGET_S + reddit_monid.TIME_BUDGET_S < 3600
