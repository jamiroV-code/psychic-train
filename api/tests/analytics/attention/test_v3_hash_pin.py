"""WP1 Step 7: v3 config and discovery.json parity hash pins (characterisation, AC-1, B9).

Since the v4 switch (2026-12-20) the v3 config lives on as the frozen test fixture `discovery_v3.json`;
these pins now hold that copy byte-identical, so v3 parity tests keep testing the config that scored v3 days.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from api.analytics.attention import discovery, signal_snapshots
from api.tests.analytics.attention.v3_config import V3_PATH, v3_config
from api.tests.network_guard import deny_network

# The v3 config as shipped until 2026-12-19 (now the fixture api/tests/fixtures/discovery_v3.json).
DISCOVERY_JSON_SHA256 = "bc90ac1f6ce6a83e28d04f559c97822ef348f3820320487fc1d1afd78ed3c209"
SHIPPED_CONFIG_HASH = "7da49ef0492edb7e"
SHIPPED_SNAPSHOT_HASH_N = "f7822e5eedc1ab4f"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_discovery_json_bytes_are_pinned():
    path = V3_PATH
    digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert digest == DISCOVERY_JSON_SHA256


def test_config_hash_of_the_shipped_config_is_pinned():
    cfg = v3_config()
    assert signal_snapshots.config_hash(cfg) == SHIPPED_CONFIG_HASH
    assert signal_snapshots.snapshot_hash(cfg, "n") == SHIPPED_SNAPSHOT_HASH_N


def test_v3_config_has_no_source_settings_key():
    cfg = v3_config()
    assert "source_settings" not in cfg
    for ver in cfg.get("weights_history") or ():
        assert "source_settings" not in ver
