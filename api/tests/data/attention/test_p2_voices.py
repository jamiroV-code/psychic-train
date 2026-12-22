"""WP2 Steps 6, 7, 8: YouTube & Farcaster overlays, pure parsers, and collectors (D2-5, D2-6, D2-8, D2-9)."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import (
    llm_onboarding_overlay as ov,
    source_halt,
    store,
    voice_lists,
    web_evidence,
)
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows

TODAY = date(2026, 12, 16)
YESTERDAY = date(2026, 12, 15)
NOW = datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc)
SEEDS_DIR = Path(__file__).resolve().parents[3] / "data" / "attention" / "list_seeds"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _yt_entries(n: int) -> dict:
    out = {}
    for i in range(n):
        cid = f"UCchannel{i:012d}"
        out[cid] = {
            "label": f"YT Channel {i}",
            "kind": "research",
            "niche": "crypto research",
            "terms_host": "youtube.com",
            "proposal_id": "yt-20261216",
            "decided_at": "2026-12-16T00:00:00Z",
            "canary": i < 2,
            "uploads_playlist_id": f"UUchannel{i:012d}" if i > 0 else "",
        }
    return out


def _fc_entries(n: int) -> dict:
    out = {}
    for i in range(n):
        cid = f"fc-chan-{i}"
        out[cid] = {
            "label": f"FC Channel {i}",
            "kind": "research",
            "niche": "crypto research",
            "terms_host": "neynar.com",
            "proposal_id": "fc-20261216",
            "decided_at": "2026-12-16T00:00:00Z",
            "canary": i < 2,
        }
    return out


def _seed_overlay(tmp_path, monkeypatch, filename: str, entries: dict) -> None:
    root = tmp_path / "approved_ov"
    root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(ov, "approved_dir", lambda: root)
    ov.reset_caches()
    doc = {"schema": ov.SCHEMAS[filename], "entries": entries}
    ov.validate(filename, doc)
    (root / filename).write_text(json.dumps(doc), encoding="utf-8")


def test_step6_overlays_bounds_empty_seeds_and_xk_refusal():
    assert ov.YOUTUBE_CHANNELS == "youtube_channels.json"
    assert ov.FARCASTER_CHANNELS == "farcaster_channels.json"
    assert ov.YOUTUBE_CHANNELS in ov.FILES
    assert ov.FARCASTER_CHANNELS in ov.FILES

    # Seeds exist and validate. YouTube holds the 64 channels verified 18-12-26 (P5 D5-10, Gemini round 2);
    # Farcaster holds 16 verified channels. Provenance (proposal_id, decided_at) is added when the owner approves the card.
    yt_seed = json.loads((SEEDS_DIR / "youtube_channels.seed.json").read_text(encoding="utf-8"))
    fc_seed = json.loads((SEEDS_DIR / "farcaster_channels.seed.json").read_text(encoding="utf-8"))
    assert len(yt_seed["entries"]) == 64
    assert sum(1 for e in yt_seed["entries"].values() if e.get("canary")) == 3
    assert len(fc_seed["entries"]) == 16
    assert sum(1 for e in fc_seed["entries"].values() if e.get("canary")) == 3
    approved = {"schema": yt_seed["schema"], "entries": {
        cid: {**e, "proposal_id": "test-batch", "decided_at": "2026-12-18T00:00:00+00:00"}
        for cid, e in yt_seed["entries"].items()}}
    ov.validate(ov.YOUTUBE_CHANNELS, approved)
    ov.validate(ov.FARCASTER_CHANNELS, {"schema": fc_seed["schema"], "entries": {
        cid: {**e, "proposal_id": "test-batch", "decided_at": "2026-12-18T00:00:00+00:00"}
        for cid, e in fc_seed["entries"].items()}})

    # Disallowed project/exchange kinds refused (xk).
    bad_yt = {"schema": ov.SCHEMAS[ov.YOUTUBE_CHANNELS], "entries": {**_yt_entries(2)}}
    bad_yt["entries"]["UCchannel000000000000"]["kind"] = "project"
    with pytest.raises(ValueError, match="xk"):
        ov.validate(ov.YOUTUBE_CHANNELS, bad_yt)

    bad_fc = {"schema": ov.SCHEMAS[ov.FARCASTER_CHANNELS], "entries": {**_fc_entries(2)}}
    bad_fc["entries"]["fc-chan-0"]["kind"] = "exchange"
    with pytest.raises(ValueError, match="xk"):
        ov.validate(ov.FARCASTER_CHANNELS, bad_fc)

    # Bounds 80 and 20 enforced.
    with pytest.raises(ValueError, match="max size"):
        ov.validate(ov.YOUTUBE_CHANNELS, {"schema": ov.SCHEMAS[ov.YOUTUBE_CHANNELS], "entries": _yt_entries(81)})
    with pytest.raises(ValueError, match="max size"):
        ov.validate(ov.FARCASTER_CHANNELS, {"schema": ov.SCHEMAS[ov.FARCASTER_CHANNELS], "entries": _fc_entries(21)})


def test_step7_yt_and_fc_pure_parsers():
    from api.data.attention import fc_parse, yt_parse

    pl = yt_parse.parse_uploads_playlist(
        {"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU12345"}}}]}
    )
    assert pl == "UU12345"

    vids, cutoff = yt_parse.parse_playlist_items(
        {
            "items": [
                {"contentDetails": {"videoId": "v1", "videoPublishedAt": "2026-12-15T12:00:00Z"}},
                {"contentDetails": {"videoId": "v2", "videoPublishedAt": "2026-12-14T23:00:00Z"}},
            ]
        },
        target_day=YESTERDAY,
    )
    assert vids == [("v1", YESTERDAY)]
    assert cutoff is True

    casts, next_cur, fc_cut = fc_parse.parse_channel_feed(
        {
            "casts": [
                {"timestamp": "2026-12-15T10:00:00Z", "author": {"fid": 42}, "text": "Bullish $ETH today"},
                {"timestamp": "2026-12-14T22:00:00Z", "author": {"fid": 99}, "text": "Yesterday"},
            ],
            "next": {"cursor": "cur-2"},
        },
        channel_id="fc-chan-0",
        target_day=YESTERDAY,
    )
    assert len(casts) == 1
    assert casts[0].fid == "42"
    assert fc_cut is True
    assert next_cur == "cur-2"


def test_step8_youtube_happy_path_no_search_list_and_quota_cap(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import youtube_channels

    monkeypatch.setenv("NARRATIVE_YOUTUBE_KEY", "fake-yt-key-0001")
    approve_rows(tmp_path, monkeypatch, ["youtube-data-api"])
    _seed_overlay(tmp_path, monkeypatch, ov.YOUTUBE_CHANNELS, _yt_entries(20))
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen.append(url)
        assert "search" not in url
        if "/channels" in url:
            return httpx.Response(
                200,
                json={"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UUchannel000000000000"}}}]},
            )
        if "/playlistItems" in url:
            return httpx.Response(
                200,
                json={
                    "items": [
                        {"contentDetails": {"videoId": "vid-btc", "videoPublishedAt": "2026-12-15T14:00:00Z"}}
                    ]
                },
            )
        if "/videos" in url:
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "vid-btc",
                            "snippet": {
                                "title": "Bitcoin $BTC breakout analysis",
                                "description": "Deep dive on $BTC",
                                "publishedAt": "2026-12-15T14:00:00Z",
                            },
                        }
                    ]
                },
            )
        return httpx.Response(404)

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        line = youtube_channels.run(
            ["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1},
        )

    assert "ok" in line
    assert "fake-yt-key-0001" not in line
    assert not any("search" in u for u in seen)
    assert not any("key=" in u for u in seen)
    pts = dict(store.read_points("youtube_channels", "BTC"))
    assert pts[YESTERDAY] > 0
    rows = web_evidence.read_rows("youtube_channels", "BTC")
    assert rows[YESTERDAY].backfilled is False
    # The day is complete: the 05:30 retry pass reads nothing.
    from api.data.attention import voice_commit
    assert voice_commit.read_completeness("youtube_channels", YESTERDAY)["day_written"] is True
    seen_retry: list[str] = []
    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen_retry.append(str(r.url)), handler(r))[1])) as client:
        assert youtube_channels.run(
            ["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1},
        ) == "ok day=done written=0"
    assert seen_retry == []
    voice_commit.completeness_path("youtube_channels", YESTERDAY).unlink()
    # N-3: second run reuses cached uploads_playlist_id and skips /channels.
    seen_second: list[str] = []
    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen_second.append(str(r.url)), handler(r))[1])) as client:
        youtube_channels.run(
            ["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1},
        )
    assert not any("/channels" in u for u in seen_second)


@pytest.mark.parametrize("code", [402, 403], ids=["http-402", "http-403"])
def test_step8_farcaster_402_or_403_returns_skipped_plan(isolated_cache, tmp_path, monkeypatch, code):
    from api.data.attention import farcaster

    monkeypatch.setenv("NARRATIVE_NEYNAR_KEY", "fake-neynar-key-01")
    approve_rows(tmp_path, monkeypatch, ["neynar"])
    _seed_overlay(tmp_path, monkeypatch, ov.FARCASTER_CHANNELS, _fc_entries(10))

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(code))) as client:
        line = farcaster.run(
            ["ETH"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"ETH": 1},
        )

    assert "skipped plan" in line
    assert "fake-neynar-key-01" not in line


def test_step8_farcaster_happy_path_hashes_fid_and_discards_text(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import farcaster

    monkeypatch.setenv("NARRATIVE_NEYNAR_KEY", "fake-neynar-key-02")
    approve_rows(tmp_path, monkeypatch, ["neynar"])
    _seed_overlay(tmp_path, monkeypatch, ov.FARCASTER_CHANNELS, _fc_entries(10))

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "casts": [
                    {"timestamp": "2026-12-15T11:00:00Z", "author": {"fid": 1001}, "text": "Watching $ETH closely"},
                    {"timestamp": "2026-12-15T12:00:00Z", "author": {"fid": 1002}, "text": "Also bullish $ETH"},
                ],
                "next": {"cursor": None},
            },
        )

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        line = farcaster.run(
            ["ETH"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"ETH": 1},
        )

    assert "ok" in line
    pts = dict(store.read_points("farcaster", "ETH"))
    assert pts[YESTERDAY] > 0
    rows = web_evidence.read_rows("farcaster", "ETH")
    assert rows[YESTERDAY].backfilled is False
    # Raw text never stored in evidence.
    raw = json.dumps(rows[YESTERDAY].to_json())
    assert "Watching" not in raw and "1001" not in raw
    # The day is complete: the 05:30 retry pass reads nothing.
    calls: list[str] = []
    with httpx.Client(transport=httpx.MockTransport(lambda r: (calls.append(str(r.url)), handler(r))[1])) as client:
        assert farcaster.run(
            ["ETH"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"ETH": 1},
        ) == "ok day=done written=0"
    assert calls == []


def test_step8_youtube_and_farcaster_missing_key_or_below_bar_make_zero_requests(
    isolated_cache, tmp_path, monkeypatch
):
    from api.data.attention import farcaster, youtube_channels

    approve_rows(tmp_path, monkeypatch, ["youtube-data-api", "neynar"])
    seen: list[str] = []
    clock = FakeClock(NOW.timestamp())

    monkeypatch.delenv("NARRATIVE_YOUTUBE_KEY", raising=False)
    monkeypatch.delenv("NARRATIVE_NEYNAR_KEY", raising=False)
    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(str(r.url)), httpx.Response(200))[1])) as client:
        assert "skipped key" in youtube_channels.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
        assert "skipped key" in farcaster.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})

    # With keys set but empty lists -> list-below-bar, zero requests.
    monkeypatch.setenv("NARRATIVE_YOUTUBE_KEY", "fake-yt-key-0002")
    monkeypatch.setenv("NARRATIVE_NEYNAR_KEY", "fake-neynar-key-03")
    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(str(r.url)), httpx.Response(200))[1])) as client:
        assert "skipped list-below-bar" in youtube_channels.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
        assert "skipped list-below-bar" in farcaster.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})
    assert seen == []


@pytest.mark.parametrize("mode", ["below-90", "canary-missed"], ids=["below-90", "canary-missed"])
def test_b1_youtube_writes_zero_points_below_90_or_canary_missed(isolated_cache, tmp_path, monkeypatch, mode):
    from api.data.attention import voice_commit, youtube_channels

    monkeypatch.setenv("NARRATIVE_YOUTUBE_KEY", "fake-yt-key-b1")
    approve_rows(tmp_path, monkeypatch, ["youtube-data-api"])
    _seed_overlay(tmp_path, monkeypatch, ov.YOUTUBE_CHANNELS, _yt_entries(20))

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "/channels" in url:
            return httpx.Response(200, json={"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UUchannel000000000000"}}}]})
        if "/playlistItems" in url:
            if mode == "below-90" and any(f"UUchannel{i:012d}" in url for i in range(15, 20)):
                return httpx.Response(500)
            if mode == "canary-missed" and ("UUchannel000000000000" in url or "UUchannel000000000001" in url):
                return httpx.Response(500)
            return httpx.Response(200, json={"items": [{"contentDetails": {"videoId": "vid-btc", "videoPublishedAt": "2026-12-15T14:00:00Z"}}]})
        if "/videos" in url:
            return httpx.Response(200, json={"items": [{"id": "vid-btc", "snippet": {"title": "$BTC", "description": "$BTC", "publishedAt": "2026-12-15T14:00:00Z"}}]})
        return httpx.Response(404)

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        youtube_channels.run(["BTC"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"BTC": 1})

    assert store.read_points("youtube_channels", "BTC") == []
    comp = voice_commit.read_completeness("youtube_channels", YESTERDAY)
    assert comp is not None
    assert comp["day_written"] is False


@pytest.mark.parametrize("mode", ["below-90", "canary-missed"], ids=["below-90", "canary-missed"])
def test_b1_farcaster_writes_zero_points_below_90_or_canary_missed(isolated_cache, tmp_path, monkeypatch, mode):
    from api.data.attention import farcaster, voice_commit

    monkeypatch.setenv("NARRATIVE_NEYNAR_KEY", "fake-neynar-b1")
    approve_rows(tmp_path, monkeypatch, ["neynar"])
    _seed_overlay(tmp_path, monkeypatch, ov.FARCASTER_CHANNELS, _fc_entries(10))

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if mode == "below-90" and ("fc-chan-8" in url or "fc-chan-9" in url):
            return httpx.Response(500)
        if mode == "canary-missed" and ("fc-chan-0" in url or "fc-chan-1" in url):
            return httpx.Response(500)
        return httpx.Response(
            200,
            json={
                "casts": [{"timestamp": "2026-12-15T11:00:00Z", "author": {"fid": 1001}, "text": "$ETH"}],
                "next": {"cursor": None},
            },
        )

    clock = FakeClock(NOW.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        farcaster.run(["ETH"], client, TODAY, clock.sleep, clock=clock, now=NOW, universe_counts={"ETH": 1})

    assert store.read_points("farcaster", "ETH") == []
    comp = voice_commit.read_completeness("farcaster", YESTERDAY)
    assert comp is not None
    assert comp["day_written"] is False
