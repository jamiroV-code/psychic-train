"""P5 Step 12: calibration isolation, no-write, no-network, no-prune, no-verdict-word, and config immutability guards."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

from api.tests.network_guard import deny_network

REPO = Path(__file__).resolve().parents[3]
CAL_DIR = REPO / "api" / "analytics" / "attention" / "calibration"

FORBIDDEN_VERDICT_RE = re.compile(r"\b(triggered|confirmed|alpha|signal strength)\b", re.IGNORECASE)
FORBIDDEN_NETWORK_RE = re.compile(r"^\s*(?:import|from)\s+(?:httpx|requests|urllib\.request|socket)\b", re.MULTILINE)
FORBIDDEN_CONFIG_WRITE_RE = re.compile(
    r"(discovery\.json|discovery_v4\.json|discovery_shadow|sources\.json|budget_shares\.json)",
)
FORBIDDEN_IO_RE = re.compile(r"(\bCACHE_ROOT\b|\bos\.replace\(|\.to_parquet\()")
FORBIDDEN_PRUNE_RE = re.compile(r"def\s+prune|trials\.jsonl.*unlink|unlink.*trials\.jsonl", re.IGNORECASE)

# Moved by the owner v4 switch (2026-12-20); the v3 bytes stay pinned on api/tests/fixtures/discovery_v3.json.
DISCOVERY_JSON_SHA256 = "487b8f640603887ac9e4855c994990b7bd0e5656078a50763af5895f2bc86d3f"   # A-VEN-1: EURC, EURCV, SOFID stablecoin; JAAA tokenized fund (owner 2026-12-21)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _cal_files() -> list[Path]:
    return sorted(CAL_DIR.glob("*.py"))


def test_calibration_package_has_no_network_no_cache_root_no_raw_replace_no_parquet():
    files = _cal_files()
    assert len(files) >= 8
    for p in files:
        text = p.read_text(encoding="utf-8")
        assert not FORBIDDEN_NETWORK_RE.search(text), f"{p.name}: forbidden network import"
        assert not FORBIDDEN_IO_RE.search(text), f"{p.name}: forbidden CACHE_ROOT/os.replace/to_parquet"
        assert not FORBIDDEN_CONFIG_WRITE_RE.search(text), f"{p.name}: forbidden config file reference"


def test_calibration_register_is_never_pruned():
    text = (CAL_DIR / "register.py").read_text(encoding="utf-8")
    assert not FORBIDDEN_PRUNE_RE.search(text)


def test_calibration_and_readout_have_no_verdict_words():
    targets = [*_cal_files(), REPO / "web" / "components" / "narrative" / "CalibrationReadout.tsx"]
    for p in targets:
        text = p.read_text(encoding="utf-8")
        # Allow the explicit guard regex literal in report/test docs only; source code must have 0 verdict words
        matches = FORBIDDEN_VERDICT_RE.findall(text)
        assert matches == [], f"{p.name} contains forbidden verdict words: {matches}"


def test_discovery_json_pin_unchanged():
    raw = (REPO / "api" / "data" / "discovery.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == DISCOVERY_JSON_SHA256
