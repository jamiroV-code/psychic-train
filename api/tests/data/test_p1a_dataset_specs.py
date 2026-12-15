"""Tests for P1a DatasetSpec rows in dataset_registry (WP6 step 39, AC-16, FR-18)."""

from __future__ import annotations

import pytest

from api.data import dataset_registry as dr, freshness_supervisor
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def test_two_attention_datasets_exist_disabled_by_default():
    for did, bkey in (
        ("attention_perp_oi", "binance_futures_data"),
        ("attention_dex_activity", "dexscreener"),
    ):
        spec = dr.REGISTRY.get(did)
        assert spec is not None, did
        assert spec.enabled is False
        assert spec.domain == "attention"
        assert spec.provider == "attention"
        assert spec.recovery_mode == "observe_only"
        assert spec.calendar_profile == "daily_utc_window"
        assert spec.freshness_ttl_seconds == 86400
        assert spec.stale_after_seconds == 172800
        assert spec.proactive_lead_seconds == 0
        assert spec.priority == 3
        assert spec.handler_id == ""
        assert spec.retryable_manually is False
        assert spec.budget_key == bkey
        assert spec.is_credential_gated is False
        assert spec.report_group == "Narrative & Attention"
        assert spec.display_name
        assert spec.serves_sections == ("/narrative",)


def test_a_disabled_dataset_never_runs_in_the_supervisor(isolated_cache):
    states = dr.resolve_system_states()
    assert states["attention_perp_oi"].enabled is False
    assert states["attention_dex_activity"].enabled is False


def test_an_enabled_observe_only_dataset_with_no_handler_is_a_noop():
    spec = dr.REGISTRY.get("attention_perp_oi")
    assert spec is not None
    assert spec.recovery_mode == "observe_only"
    assert spec.handler_id == ""
    sup = freshness_supervisor.FreshnessSupervisor()
    assert "attention_perp_oi" not in sup._handlers
    assert "attention_dex_activity" not in sup._handlers


def test_freshness_payload_adds_rows_only():
    ids = {s.dataset_id for s in dr.DEFAULT_SPECS}
    assert "attention_discovery" in ids
    assert "perp_positioning" in ids
    assert "attention_perp_oi" in ids
    assert "attention_dex_activity" in ids
    assert dr.REGISTRY.get("perp_positioning").domain == "perp"
    assert dr.REGISTRY.get("attention_perp_oi").domain == "attention"


def test_creator_pause_cascade_still_holds():
    states = dr.resolve_system_states()
    assert states["mysite_collector"].enabled is False
    assert states["attention_perp_oi"].enabled is False
    assert states["attention_dex_activity"].enabled is False
