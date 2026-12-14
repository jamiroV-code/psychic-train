"""WP2 Step 19: sources panel state mapping for no-evidence and not-applicable (AC-7)."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from api.analytics.attention import sources as sources_mod
from api.data.attention import registry, store
from api.data.attention.types import SourceSeries
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_no_evidence_series_reads_as_missing_not_zero(isolated_cache, monkeypatch):
    spec = registry.StoreSpec("ev_panel_src", evidence_required=True, probe_exempt=True, kind="pc")
    monkeypatch.setattr(registry, "STORE_SPECS", (*registry.STORE_SPECS, spec))
    store.write_series(SourceSeries("ev_panel_src", "BTC", [(TODAY - timedelta(days=1), 42.0)]), today=TODAY)

    ser = sources_mod._Series("ev_panel_src", ["BTC"], TODAY, max_lag=3)
    state, note, reason = sources_mod._state("ev_panel_src", ser, probed=True, x_live=False)
    assert state == "unavailable"
    assert reason == "no_evidence"
    assert ser.no_evidence is True and not ser.usable


def test_existing_panel_rows_are_unchanged(isolated_cache):
    ser = sources_mod._Series("trends", ["BTC"], TODAY, max_lag=3)
    assert sources_mod._state("trends", ser, probed=False, x_live=False) == (
        "not-probed", "not probed yet", "not_probed",
    )
    assert sources_mod._state("trends", ser, probed=True, x_live=False) == (
        "unavailable", "no stored data", "no_stored_data",
    )
    assert sources_mod._state("xsearch", ser, probed=True, x_live=False) == (
        "off", "X search is off (X_LIVE not set): dry run only", "x_live_off",
    )
