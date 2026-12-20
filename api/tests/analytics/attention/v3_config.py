"""The weights-v3 discovery config as it shipped until the v4 switch (until 2026-12-19).

Tests that exercise v3 behaviour (parity, the v3-to-v4 switch, "a v3 config may not name a later source") load
this frozen copy instead of the shipped `api/data/discovery.json`, which is v4 since the switch.
"""
from __future__ import annotations

from pathlib import Path

from api.analytics.attention import discovery

V3_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "discovery_v3.json"


def v3_config() -> dict:
    return discovery.load_config(V3_PATH)
