"""WP1 Step 9: P1a source rows in committed sources.json (FR-18, AC-18)."""

from __future__ import annotations

import pytest

from api.data.pair_trading import sources
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_new_source_rows_are_approved_for_collect_only():
    rows = sources.load()
    expected = {
        "binance-usdm-activity": "fapi.binance.com",
        "hyperliquid-activity": "api.hyperliquid.xyz",
        "dexscreener-pairs": "api.dexscreener.com",
    }
    for sid, host in expected.items():
        assert sid in rows, sid
        row = rows[sid]
        assert host in row.hosts, (sid, row.hosts)
        assert row.approval["status"] == "approved", sid   # owner terms decision 2026-12-20
        assert sources.permits(sid, "collect", rows) is True
        assert sources.permits(sid, "display", rows) is False
    ds = rows["dexscreener-pairs"]
    assert ds.label == "DexScreener token pairs"
    assert ds.family == "activity"
    assert ds.key_required is False
    assert ds.phase == "narrative-p1a"
    assert ds.approval["record_ref"] == "owner-v4-terms-approval-20-12-26"
