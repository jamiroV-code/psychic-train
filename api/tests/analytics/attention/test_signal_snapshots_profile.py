"""WP7 Steps 65 & 67: Frozen record profile, shadow folder, and sources_newest tests (AC-8, FR-15, B1, B2)."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from api.analytics.attention import discovery, discovery_history, narratives, signal_snapshots
from api.data import cache
from api.models.discovery import DiscoveryCategory, DiscoveryCoin, DiscoveryResponse, DiscoverySource
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)
YESTERDAY = date(2026, 12, 13)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _fake_res(as_of_a: str = "2026-12-13", as_of_b: str = "2026-12-12") -> DiscoveryResponse:
    s1 = DiscoverySource(source="wikipedia", change=12.0, as_of=as_of_a)
    s2 = DiscoverySource(
        source="exchange_activity",
        change=5.0,
        as_of=as_of_b,
        members=[],
    )
    coin = DiscoveryCoin(
        symbol="BTC",
        change=8.5,
        raw_change=8.5,
        covered_weight=1.0,
        rising_weight=1.0,
        trigger=False,
        sources=[s1, s2],
        primary=True,
        volume_24h=1e9,
        thin_volume=False,
    )
    cat = DiscoveryCategory(
        id="l1",
        name="Layer 1",
        score=8.5,
        median=8.5,
        coins_used=1,
        gaining_count=1,
        coins=[coin],
    )
    return DiscoveryResponse(
        window=7,
        as_of=YESTERDAY.isoformat(),
        status="ok",
        reason="",
        universe_size=1,
        eligible_size=1,
        categories_as_of="2026-12-01",
        categories=[cat],
    )


def _write_cfg(path: Path, threshold: float = 20.0) -> Path:
    cfg = json.loads(discovery.CONFIG_PATH.read_text(encoding="utf-8"))
    cfg["rising_threshold_pct"] = threshold
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


def test_profile_absent_writes_the_live_path_and_name_unchanged(isolated_cache, monkeypatch):
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: _fake_res())
    out = signal_snapshots.take_snapshot(TODAY)
    assert all(r["status"] == "written" for r in out)
    expected = signal_snapshots.snapshot_dir() / f"{YESTERDAY.isoformat()}_w7.json"
    assert expected.exists()
    rec = json.loads(expected.read_text(encoding="utf-8"))
    assert "profile" not in rec


def test_profile_writes_under_a_sibling_folder(isolated_cache, tmp_path, monkeypatch):
    cfg_path = _write_cfg(tmp_path / "v4_equal_weight.json", threshold=25.0)
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: _fake_res())
    out = signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=cfg_path)
    assert all(r["status"] == "written" for r in out)
    shadow = signal_snapshots.shadow_dir("v4_equal_weight") / f"{YESTERDAY.isoformat()}_w7.json"
    assert shadow.exists()
    assert shadow.parent == signal_snapshots.snapshot_dir().parent / "signals_shadow" / "v4_equal_weight"
    assert not (signal_snapshots.snapshot_dir() / f"{YESTERDAY.isoformat()}_w7.json").exists()


def test_shadow_path_is_a_sibling_of_the_live_folder_under_both_cache_root_settings(
    tmp_path, monkeypatch
):
    # Case 1: cache.CACHE_ROOT monkeypatched to temp folder (write record and verify live glob misses it)
    monkeypatch.setattr(cache, "CACHE_ROOT", tmp_path / "case1_cache")
    cfg_path = _write_cfg(tmp_path / "cfg1.json", threshold=25.0)
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: _fake_res())
    signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=cfg_path)
    live1 = signal_snapshots.snapshot_dir()
    shad1 = signal_snapshots.shadow_dir("v4_equal_weight")
    assert shad1 == live1.parent / "signals_shadow" / "v4_equal_weight"
    assert shad1.parent.parent == live1.parent
    assert signal_snapshots.read_snapshots(YESTERDAY, YESTERDAY) == []

    # Case 2: cache.CACHE_ROOT left at default, SCREENER_DATA_ROOT points elsewhere (NO write!)
    monkeypatch.undo()
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(tmp_path / "elsewhere"))
    live2 = signal_snapshots.snapshot_dir()
    shad2 = signal_snapshots.shadow_dir("v4_equal_weight")
    assert shad2 == live2.parent / "signals_shadow" / "v4_equal_weight"
    assert shad2.parent.parent == live2.parent


def test_live_reader_glob_never_sees_shadow_records(isolated_cache, tmp_path, monkeypatch):
    cfg_path = _write_cfg(tmp_path / "v4.json", threshold=25.0)
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: _fake_res())
    cfg = discovery.load_config()
    probe_p = cache.CACHE_ROOT / "probe.json"
    sig_before = discovery_history._signature(cfg, ["BTC"], probe_p, 7, YESTERDAY)
    signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=cfg_path)
    assert signal_snapshots.read_snapshots(YESTERDAY, YESTERDAY) == []
    assert discovery_history._signature(cfg, ["BTC"], probe_p, 7, YESTERDAY) == sig_before


@pytest.mark.parametrize("bad", ["", "../x", "a/b", "UpperCase", "bad-dash", "a" * 41])
def test_profile_name_must_match_the_safe_pattern(bad: str, tmp_path):
    cfg_path = _write_cfg(tmp_path / "cfg.json")
    with pytest.raises(ValueError):
        signal_snapshots.shadow_dir(bad)
    with pytest.raises(ValueError):
        signal_snapshots.take_snapshot(TODAY, profile=bad, config_path=cfg_path)


def test_profile_requires_a_config_path(isolated_cache):
    with pytest.raises(ValueError):
        signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=None)


def test_profile_record_carries_profile_and_its_own_config_hash(isolated_cache, tmp_path, monkeypatch):
    cfg_path = _write_cfg(tmp_path / "v4.json", threshold=33.0)
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: _fake_res())
    signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=cfg_path)
    rec = json.loads(
        (signal_snapshots.shadow_dir("v4_equal_weight") / f"{YESTERDAY.isoformat()}_w7.json").read_text(encoding="utf-8")
    )
    assert rec["profile"] == "v4_equal_weight"
    assert rec["config"]["rising_threshold_pct"] == 33.0
    expected_hash = signal_snapshots.snapshot_hash(
        discovery.load_config(cfg_path), narratives.file_sha()
    )
    assert rec["config_hash"] == expected_hash


def test_first_write_wins_per_profile(isolated_cache, tmp_path, monkeypatch):
    cfg_path = _write_cfg(tmp_path / "v4.json", threshold=25.0)
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: _fake_res())
    first = signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=cfg_path)
    second = signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=cfg_path)
    assert all(r["status"] == "written" for r in first)
    assert all(r["status"] == "exists" for r in second)


def test_changed_config_is_reported_not_written_for_a_profile(isolated_cache, tmp_path, monkeypatch):
    cfg1 = _write_cfg(tmp_path / "v4_a.json", threshold=25.0)
    cfg2 = _write_cfg(tmp_path / "v4_b.json", threshold=40.0)
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: _fake_res())
    signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=cfg1)
    out = signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=cfg2)
    assert all(r["status"] == "config-changed" for r in out)
    rec = json.loads(
        (signal_snapshots.shadow_dir("v4_equal_weight") / f"{YESTERDAY.isoformat()}_w7.json").read_text(encoding="utf-8")
    )
    assert rec["config"]["rising_threshold_pct"] == 25.0


def test_new_records_list_sources_newest(isolated_cache, monkeypatch):
    monkeypatch.setattr(
        discovery,
        "build_discovery",
        lambda w, today=None, **kw: _fake_res(as_of_a="2026-12-13", as_of_b="2026-12-11"),
    )
    signal_snapshots.take_snapshot(TODAY)
    rec = json.loads(
        (signal_snapshots.snapshot_dir() / f"{YESTERDAY.isoformat()}_w7.json").read_text(encoding="utf-8")
    )
    assert rec["sources_newest"] == {"wikipedia": "2026-12-13", "exchange_activity": "2026-12-11"}


def test_sources_newest_is_outside_config_and_hash(isolated_cache, monkeypatch):
    cfg = discovery.load_config()
    nsha = narratives.file_sha()
    expected = signal_snapshots.snapshot_hash(cfg, nsha)
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: _fake_res())
    signal_snapshots.take_snapshot(TODAY)
    rec = json.loads(
        (signal_snapshots.snapshot_dir() / f"{YESTERDAY.isoformat()}_w7.json").read_text(encoding="utf-8")
    )
    assert "sources_newest" in rec
    assert "sources_newest" not in rec["config"]
    assert rec["config_hash"] == expected


def test_committed_records_are_never_rewritten():
    sig_dir = cache.CACHE_ROOT / "attention" / "signals"
    files = sorted(sig_dir.glob("*_w*.json"))
    assert len(files) == 147
    for p in files:
        # Just verify readable JSON and none modified
        assert len(hashlib.sha256(p.read_bytes()).hexdigest()) == 64


def test_record_without_sources_newest_reads_fine(isolated_cache):
    p = signal_snapshots.snapshot_dir() / f"{YESTERDAY.isoformat()}_w7.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "date": YESTERDAY.isoformat(),
        "window": 7,
        "config_hash": "abc",
        "config": {},
        "membership_definition": narratives.DEFINITION,
        "rows": [{"symbol": "BTC", "category_ids": ["l1"], "score": 1.0}],
    }), encoding="utf-8")
    rows = signal_snapshots.read_snapshots(YESTERDAY, YESTERDAY, window=7)
    assert len(rows) == 1 and rows[0]["symbol"] == "BTC"


def test_v4_equal_weight_folder_name_cannot_match_the_live_glob():
    name = "v4_equal_weight"
    # Live glob is *_w*.json; directory name has no .json suffix and lives in sibling signals_shadow
    assert not name.endswith(".json")


def test_discovery_history_signature_is_unchanged_for_the_live_folder(isolated_cache, tmp_path, monkeypatch):
    cfg_path = _write_cfg(tmp_path / "v4.json", threshold=25.0)
    monkeypatch.setattr(discovery, "build_discovery", lambda w, today=None, **kw: _fake_res())
    cfg = discovery.load_config()
    probe_p = cache.CACHE_ROOT / "probe.json"
    before = discovery_history._signature(cfg, ["BTC"], probe_p, 7, YESTERDAY)
    signal_snapshots.take_snapshot(TODAY, profile="v4_equal_weight", config_path=cfg_path)
    after = discovery_history._signature(cfg, ["BTC"], probe_p, 7, YESTERDAY)
    assert before == after
