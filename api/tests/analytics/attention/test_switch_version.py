"""WP1 Step 5: pure discovery.switch_version(cfg, new_version, last_day) (FR-9, AC-9)."""
from __future__ import annotations

import copy
from datetime import date, timedelta
from pathlib import Path

import pytest

from api.tests.analytics.attention.v3_config import v3_config
from api.analytics.attention import discovery
from api.data.attention.types import SourceSeries
from api.tests.network_guard import deny_network

V4_PATH = Path(discovery.__file__).resolve().parents[2] / "data" / "discovery_v4.json"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _v4_version_payload() -> dict:
    v4 = discovery.load_config(V4_PATH)
    return {
        "weights_version": v4["weights_version"],
        **{k: v4[k] for k in discovery.VERSION_KEYS if k in v4},
    }


def test_switch_version_is_pure_and_moves_v3_into_weights_history():
    v3 = v3_config()
    v3_before = copy.deepcopy(v3)
    last_day = date(2026, 12, 20)

    switched = discovery.switch_version(v3, _v4_version_payload(), last_day)

    assert v3 == v3_before
    assert switched["weights_version"] == 4
    assert switched["weights_history"][-1]["weights_version"] == 3
    assert switched["weights_history"][-1]["until"] == "2026-12-20"
    assert switched["weights_history"][-1]["source_weights"] == v3["source_weights"]

    assert discovery.weights_for_day(switched, date(2026, 12, 20))["weights_version"] == 3
    assert discovery.weights_for_day(switched, date(2026, 12, 21))["weights_version"] == 4
    assert discovery.has_source_settings_for_day(switched, date(2026, 12, 20)) is False
    assert discovery.has_source_settings_for_day(switched, date(2026, 12, 21)) is True


def test_switch_version_keeps_past_days_scored_identically():
    v3 = v3_config()
    last_day = date(2026, 12, 20)
    switched = discovery.switch_version(v3, _v4_version_payload(), last_day)

    start = last_day - timedelta(days=95)
    pts = [(start + timedelta(days=i), 100.0 + (20.0 if i >= 89 else 0.0)) for i in range(96)]
    data = {}
    for s in discovery.series_names(switched):
        data[(s, "BTC")] = SourceSeries(s, "BTC", pts if s in ("trends", "wikipedia") else [], "ok" if s in ("trends", "wikipedia") else "unavailable")

    before = discovery._coin("BTC", v3, data, last_day, 7, 30, 3)
    after = discovery._coin("BTC", switched, data, last_day, 7, 30, 3)
    assert before == after
    assert before is not None and before[5] == 3


def test_switch_version_refuses_invalid_new_version_or_bad_last_day():
    v3 = v3_config()
    bad_ver = _v4_version_payload()
    bad_ver["weights_version"] = 3
    with pytest.raises(ValueError):
        discovery.switch_version(v3, bad_ver, date(2026, 12, 20))

    bad_early = _v4_version_payload()
    bad_early["early_sources"] = ["trends"]
    with pytest.raises(ValueError, match="late source"):
        discovery.switch_version(v3, bad_early, date(2026, 12, 20))

    with pytest.raises(ValueError, match="until must be after"):
        discovery.switch_version(v3, _v4_version_payload(), date(2026, 10, 26))
