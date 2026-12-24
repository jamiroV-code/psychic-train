"""WP0 Step 2: P2 registration, pending sources.json rows, budget rows, StoreSpecs, DatasetSpecs, switches, panel."""

from __future__ import annotations

import json
from datetime import date

import pytest

from api.analytics.attention import sources as panel_sources
from api.data import dataset_registry as dr, freshness_supervisor
from api.data.attention import registry, source_catalog
from api.data.pair_trading import budget, sources as pt_sources
from api.scripts import social_gate
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows, set_toggle

P2_SOURCE_IDS = ("github-graphql", "youtube-data-api", "neynar", "monid")
P2_STORES = ("github_dev_ev", "youtube_channels", "farcaster", "tiktok_rotated")
P2_SYSTEMS = (
    ("attention_github_dev", "github-graphql", "github_graphql"),
    ("attention_youtube_channels", "youtube-data-api", "youtube"),
    ("attention_farcaster", "neynar", "neynar"),
    ("attention_tiktok_rotated", "monid", "monid"),
)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


@pytest.mark.parametrize("sid", P2_SOURCE_IDS, ids=list(P2_SOURCE_IDS))
def test_p2_source_rows_are_approved_for_collect_only_and_key_required(monkeypatch, sid):
    monkeypatch.delenv("PAIR_TRADING_SOURCES_PATH", raising=False)
    rows = pt_sources.load()
    assert sid in rows
    row = rows[sid]
    assert row.phase == "narrative-p2"
    assert row.key_required is True
    # Owner terms decision 2026-12-20 (v4 switch): collect only.
    assert row.approval["status"] == "approved"
    assert row.approval["record_ref"] == "owner-v4-terms-approval-20-12-26"
    assert pt_sources.permits(sid, "collect", rows) is True
    for action in ("retain", "display", "retain_raw"):
        assert pt_sources.permits(sid, action, rows) is False


def test_p2_budget_rows_have_required_windows_and_halt():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    gh = rows["github_graphql"]
    assert (gh.added_by, gh.unit, gh.halt) == ("narrative-p2", "weight", "utc-day")
    assert (gh.windows[0].window_seconds, gh.windows[0].share) == (3600, 4000)

    yt = rows["youtube"]
    assert (yt.added_by, yt.unit, yt.halt) == ("narrative-p2", "weight", "utc-day")
    assert (yt.windows[0].window_seconds, yt.windows[0].share) == (60, 1000)
    assert (yt.windows[1].calendar, yt.windows[1].share, yt.windows[1].documented_limit) == ("utc-day", 2000, 10000)

    nn = rows["neynar"]
    assert (nn.added_by, nn.unit, nn.halt) == ("narrative-p2", "requests", "utc-day")
    assert (nn.windows[0].window_seconds, nn.windows[0].share) == (60, 30)

    mn = rows["monid"]
    assert (mn.added_by, mn.unit, mn.halt) == ("narrative-p2", "requests", "utc-day")
    assert (mn.windows[0].window_seconds, mn.windows[0].share) == (3600, 40)  # 24-12-26: 5 under Monid's 45-50 an hour
    assert (mn.windows[1].calendar, mn.windows[1].share) == ("utc-day", 190)  # owner 22-12-26: ~5% under 200


@pytest.mark.parametrize("store_name", P2_STORES, ids=list(P2_STORES))
def test_p2_store_specs_are_evidence_required_and_probe_exempt(store_name):
    assert registry.is_evidence_required(store_name) is True
    assert registry.is_probe_exempt(store_name) is True


def test_p2_catalog_entries_have_pc_side_fetch_side():
    assert source_catalog.by_id("youtube_channels").fetch_side == "pc_side"
    assert source_catalog.by_id("farcaster").fetch_side == "pc_side"
    assert source_catalog.by_id("tiktok_rotated").fetch_side == "pc_side"


@pytest.mark.parametrize("sys_id,src_id,bkey", P2_SYSTEMS, ids=[s[0] for s in P2_SYSTEMS])
def test_p2_dataset_specs_disabled_and_gated(tmp_path, monkeypatch, sys_id, src_id, bkey):
    spec = dr.REGISTRY.get(sys_id)
    assert spec is not None
    assert spec.enabled is False
    assert spec.is_credential_gated is True
    assert spec.recovery_mode == "observe_only"
    assert spec.handler_id == ""
    assert spec.budget_key == bkey
    sup = freshness_supervisor.FreshnessSupervisor()
    assert sys_id not in sup._handlers

    approve_rows(tmp_path, monkeypatch, [src_id], status="pending")
    toggles = set_toggle(tmp_path, monkeypatch, [sys_id])
    # Pending terms row keeps gate closed even when toggled on.
    assert social_gate.source_enabled(sys_id, toggles_path=toggles)[0] is False

    approve_rows(tmp_path, monkeypatch, [src_id])
    assert social_gate.source_enabled(sys_id, toggles_path=toggles)[0] is True


def test_p2_panel_rows_off_by_default(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, [])
    set_toggle(tmp_path, monkeypatch, [])
    resp = panel_sources.build_sources(date(2026, 12, 16))
    ids = [r.id for r in resp.sources]
    assert set(P2_STORES) <= set(ids)   # sorted by weight since the v4 switch
    for sid in P2_STORES:
        row = next(r for r in resp.sources if r.id == sid)
        # Since the v4 switch (2026-12-20) a P2 source is weighted: one row, its v4 weight, still switched off.
        assert row.kind == "weighted"
        assert row.weight == row.v4_weight and row.weight > 0
        assert row.state == "switched-off"  # P3 AC-16 panel states (pin move)


def test_s4_utf8_bom_system_toggles_enables_switch(tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["github-graphql"])
    toggles = tmp_path / "system_toggles.json"
    # PowerShell 5 Set-Content -Encoding UTF8 writes a UTF-8 BOM prefix.
    toggles.write_bytes(b"\xef\xbb\xbf" + json.dumps({"attention_github_dev": True}).encode("utf-8"))
    enabled, _ = social_gate.source_enabled("attention_github_dev", toggles_path=toggles)
    assert enabled is True


def test_v4_panel_drops_switched_off_collectors_and_sorts_by_weight(isolated_cache, tmp_path, monkeypatch):
    """Owner 20-12-26: once v4 is live the old Reddit and X rows leave the panel; scored rows come first, heaviest first."""
    approve_rows(tmp_path, monkeypatch, [])
    set_toggle(tmp_path, monkeypatch, [])
    resp = panel_sources.build_sources(date(2026, 12, 21))
    ids = [r.id for r in resp.sources]
    assert "reddit" not in ids and "xsearch" not in ids
    kinds = [r.kind for r in resp.sources]
    n = kinds.count("weighted")
    assert kinds[:n] == ["weighted"] * n
    weights = [r.weight for r in resp.sources[:n]]
    assert weights == sorted(weights, reverse=True)
    assert resp.collector is None   # the X/Reddit collector box leaves with its rows
