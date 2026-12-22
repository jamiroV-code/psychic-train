"""WP5 Step 13: P3+P4 verdict-word, G-UI subpath, router contract, and discovery.json immutability guards."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

from api.analytics.attention import discovery
from api.tests.network_guard import deny_network

REPO = Path(__file__).resolve().parents[3]
# Moved by the owner v4 switch (2026-12-20); the v3 bytes stay pinned on api/tests/fixtures/discovery_v3.json.
DISCOVERY_JSON_SHA256 = "487b8f640603887ac9e4855c994990b7bd0e5656078a50763af5895f2bc86d3f"   # A-VEN-1: EURC, EURCV, SOFID stablecoin; JAAA tokenized fund (owner 2026-12-21)

FORBIDDEN_VERDICT_RE = re.compile(r"\b(triggered|confirmed|alpha|signal strength)\b", re.IGNORECASE)

NEW_P3P4_FILES = (
    "api/analytics/attention/readiness.py",
    "api/analytics/attention/context_metrics.py",
    "api/analytics/attention/mindshare_v2.py",
    "web/components/narrative/ReadinessBlock.tsx",
    "web/components/narrative/ContextColumns.tsx",
    "web/components/narrative/MindshareTab.tsx",
    "web/islands/mindshare-v2.svelte",
)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


@pytest.mark.parametrize("relpath", NEW_P3P4_FILES, ids=NEW_P3P4_FILES)
def test_new_p3p4_files_contain_no_verdict_words(relpath):
    text = (REPO / relpath).read_text(encoding="utf-8")
    matches = FORBIDDEN_VERDICT_RE.findall(text)
    assert matches == [], f"{relpath} contains forbidden verdict words: {matches}"


def test_mindshare_v2_island_uses_subpath_import_and_scale_utc():
    src = (REPO / "web/islands/mindshare-v2.svelte").read_text(encoding="utf-8")
    assert 'from "layerchart/svg"' in src
    assert 'from "layerchart"' not in src
    assert "scaleUtc" in src


def test_discovery_json_remains_byte_identical():
    raw = (REPO / "api/data/discovery.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == DISCOVERY_JSON_SHA256
    assert discovery.load_config()["weights_version"] == 4   # owner switch 2026-12-20
