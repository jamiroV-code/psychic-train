"""P5 Step 11 (API): GET /api/attention/discovery/calibration through the real FastAPI app (D5-9, AC-15)."""
from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from api.analytics.attention.calibration import report
from api.data import cache
from api.main import app
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_calibration_route_no_data_then_stored_report_with_chart_health(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "data_root", lambda: tmp_path)
    client = TestClient(app)

    r0 = client.get("/api/attention/discovery/calibration")
    assert r0.status_code == 200
    b0 = r0.json()
    assert b0["status"] == "no-data"
    assert b0["chart_health"] is not None
    assert b0["chart_health"]["source"] == "attention_discovery_calibration"

    report.run_calibration(date(2026, 12, 20), force=True)

    r1 = client.get("/api/attention/discovery/calibration")
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["run_date"] == "2026-12-20"
    assert b1["status"] == "diagnostics-only"
    assert b1["canary_status"] == "leak-refused"
    assert b1["m_trials"] == 96
    assert len(b1["horizons"]) == 4
    assert b1["chart_health"] is not None
    assert b1["chart_health"]["source"] == "attention_discovery_calibration"
