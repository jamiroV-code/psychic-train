"""WP1 Step 7: v3 config and discovery.json parity hash pins (characterisation, AC-1, B9).

P3 moves this pin together with the v4 discovery.json edit (PL-16).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from api.analytics.attention import discovery, signal_snapshots
from api.tests.network_guard import deny_network

# P3 moves this pin together with the v4 discovery.json edit (PL-16).
DISCOVERY_JSON_SHA256 = "bc90ac1f6ce6a83e28d04f559c97822ef348f3820320487fc1d1afd78ed3c209"
SHIPPED_CONFIG_HASH = "7da49ef0492edb7e"
SHIPPED_SNAPSHOT_HASH_N = "f7822e5eedc1ab4f"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_discovery_json_bytes_are_pinned():
    path = Path(discovery.__file__).resolve().parents[2] / "data" / "discovery.json"
    digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert digest == DISCOVERY_JSON_SHA256


def test_config_hash_of_the_shipped_config_is_pinned():
    cfg = discovery.load_config()
    assert signal_snapshots.config_hash(cfg) == SHIPPED_CONFIG_HASH
    assert signal_snapshots.snapshot_hash(cfg, "n") == SHIPPED_SNAPSHOT_HASH_N


def test_shipped_config_has_no_source_settings_key():
    cfg = discovery.load_config()
    assert "source_settings" not in cfg
    for ver in cfg.get("weights_history") or ():
        assert "source_settings" not in ver
