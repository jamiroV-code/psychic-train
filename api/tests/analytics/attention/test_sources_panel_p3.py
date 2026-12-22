"""WP2 Step 6: Sources panel states & metadata (D3-6, AC-16, FR-20, T-24, T-27)."""
from __future__ import annotations

import copy
import json
from datetime import UTC, date, datetime, timedelta

import pytest

from api.analytics.attention import discovery, sources as src
from api.data import cache
from api.data.attention import store, web_evidence
from api.data.attention.types import SourceSeries
from api.scripts import social_gate
from api.tests.analytics.attention.conftest import TODAY
from api.tests.analytics.attention.test_discovery import END, put_change, world
from api.tests.network_guard import deny_network

COINS = {"A": 5e7, "B": 5e7, "C": 5e7}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


@pytest.fixture
def live(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.delenv("X_LIVE", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("NEYNAR_API_KEY", raising=False)
    monkeypatch.delenv("MONID_API_KEY", raising=False)
    world(tmp_path, monkeypatch, COINS, cats={"ai": list(COINS)})
    src.clear_cache()
    return tmp_path


def _row(res, sid):
    return next(r for r in res.sources if r.id == sid)


def test_v3_rows_and_summary_unchanged_with_v4_weights_attached(live):
    for s in "ABC":
        put_change("wikipedia", s, 2.0, 1.0, days=130)
    res = src.build_sources(TODAY)
    wiki = _row(res, "wikipedia")
    assert wiki.state == "ok"
    assert wiki.weight == 25
    assert wiki.v3_weight == 25
    assert wiki.v4_weight == 4
    assert res.live_sources == 1
    assert res.live_weight == 25


def test_switched_off_and_key_present_is_bool_only(live, monkeypatch):
    secret = "ghp_SUPERSECRETVALUE_DO_NOT_LEAK_12345"
    monkeypatch.setenv("NARRATIVE_GITHUB_TOKEN", secret)
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid: (False, "disabled by owner"))
    res = src.build_sources(TODAY)
    gh = _row(res, "github_dev_ev")
    assert gh.state == "switched-off"
    assert gh.reason == "switched_off"
    assert gh.switch_enabled is False
    assert gh.key_present is True
    assert _row(res, "youtube_channels").key_present is None   # not in this process: unknown, not "missing"
    assert gh.v4_weight == 8
    dumped = json.dumps(res.model_dump())
    assert secret not in dumped


def test_young_missing_partial_not_applicable_and_low_breadth_states(live, monkeypatch):
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid: (True, ""))
    # 1. missing: no data for perp_oi
    res0 = src.build_sources(TODAY)
    assert _row(res0, "perp_oi").state == "missing"

    # 2. young: 10 days of data (< 37 day gate for window_plus:7 at window=30)
    def _commit_days(source_name: str, sym: str, pts, *, method: str, src_tag: str, extra: dict):
        for d, v in pts:
            ts = datetime(d.year, d.month, d.day, 12, 0, tzinfo=UTC) + timedelta(days=1)
            web_evidence.commit_points(
                source_name, sym, [(d, v, False, src_tag, extra)], now=ts, method=method
            )

    start_young = TODAY - timedelta(days=10)
    pts_young = [(start_young + timedelta(days=i), 10.0) for i in range(10)]
    _commit_days("perp_oi_binance", "A", pts_young, method="binance-oi", src_tag="binance", extra={})
    res1 = src.build_sources(TODAY)
    assert _row(res1, "perp_oi").state == "young"
    assert _row(res1, "perp_oi").reason == "young"

    # 3. low-breadth: telegram_channels has 45 days of ok data, but voice_sketch has < 8 voices
    start_ok = TODAY - timedelta(days=45)
    pts_ok = [(start_ok + timedelta(days=i), 20.0) for i in range(45)]
    _commit_days(
        "telegram_channels",
        "A",
        pts_ok,
        method="tg-preview",
        src_tag="tg",
        extra={"voice_sketch": ["0123456789abcdef", "fedcba9876543210"]},
    )
    res2 = src.build_sources(TODAY)
    assert _row(res2, "telegram_channels").state == "low-breadth"
    assert _row(res2, "telegram_channels").reason == "low_breadth"

    # 4. partial: 1 of 3 coins ok (< 90%)
    _commit_days("perp_oi_binance", "A", pts_ok, method="binance-oi", src_tag="binance", extra={})
    res3 = src.build_sources(TODAY)
    assert _row(res3, "perp_oi").state == "partial"

    # 4b. A-VEN-1: coins with no perp market cannot have OI, so they leave the coverage count
    from api.data.attention import perp_symbols
    monkeypatch.setattr(perp_symbols, "not_applicable", lambda sym, today: sym in ("B", "C"))
    assert _row(src.build_sources(TODAY), "perp_oi").state == "ok"
    monkeypatch.setattr(perp_symbols, "not_applicable", lambda sym, today: sym == "B")
    assert _row(src.build_sources(TODAY), "perp_oi").state == "partial"
    monkeypatch.setattr(perp_symbols, "not_applicable", lambda sym, today: None)

    # 5. not-applicable via completeness file with coins_eligible=0
    comp_dir = cache.CACHE_ROOT / "attention" / "dex_activity" / "_meta" / "_completeness"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / f"{END.isoformat()}.json").write_text(
        json.dumps({"coins_ok": 0, "coins_eligible": 0, "status": "ok"}), encoding="utf-8"
    )
    res4 = src.build_sources(TODAY)
    assert _row(res4, "dex_activity").state == "not-applicable"


def test_ended_source_after_end_date_and_excluded_from_covered_weight(live, monkeypatch):
    v4 = copy.deepcopy(discovery.load_config(discovery.V4_CONFIG_PATH))
    v4["source_settings"]["farcaster"]["end_date"] = (END - timedelta(days=1)).isoformat()
    monkeypatch.setattr(src, "_load_v4_config_safe", lambda: v4)
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid: (True, ""))

    res = src.build_sources(TODAY)
    fc = _row(res, "farcaster")
    assert fc.state == "ended"
    assert fc.reason == "ended"
    assert fc.end_date == (END - timedelta(days=1)).isoformat()

    # In discovery._gather (on a v4 date > 2026-12-15), after end_date the source leaves covered weight;
    # on or before end_date it stays
    v4_day = date(2026, 12, 20)
    v4_gather = copy.deepcopy(v4)
    v4_gather["source_settings"]["farcaster"]["end_date"] = (v4_day - timedelta(days=1)).isoformat()
    start = v4_day - timedelta(days=45)
    pts = [(start + timedelta(days=i), 10.0 + i) for i in range(46)]
    data = {("farcaster", "A"): SourceSeries("farcaster", "A", pts, "ok")}
    for s in discovery.series_names(v4_gather):
        data.setdefault((s, "A"), SourceSeries(s, "A", [], "unavailable"))
    found_after, _, _ = discovery._gather("A", v4_gather, data, v4_day, 7, 30, 3)
    assert all(s != "farcaster" for s, _, _ in found_after)
    found_on, _, _ = discovery._gather("A", v4_gather, data, v4_day - timedelta(days=1), 7, 30, 3)
    assert any(s == "farcaster" for s, _, _ in found_on)
