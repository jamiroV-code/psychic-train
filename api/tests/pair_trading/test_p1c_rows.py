"""Step 2: P1c pending source rows and budget share rows (C-6, C-8, AC-18)."""

from __future__ import annotations

import re

import pytest

from api.data.pair_trading import budget, sources
from api.tests.network_guard import deny_network

P1C_SOURCE_IDS = ("binance-vision-archive", "defillama-dex-volume")
KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


@pytest.mark.parametrize("sid", P1C_SOURCE_IDS, ids=list(P1C_SOURCE_IDS))
def test_p1c_source_rows_are_pending_until_owner_approves(monkeypatch, sid):
    monkeypatch.delenv("PAIR_TRADING_SOURCES_PATH", raising=False)
    rows = sources.load()
    assert sid in rows
    row = rows[sid]
    assert KEBAB_RE.fullmatch(sid)
    assert row.phase == "narrative-p1c"
    assert row.key_required is False
    # OH-P1c-1: owner approved both P1c rows for collect on 2026-12-16.
    assert row.approval["status"] == "approved"
    assert row.approval["date"] == "2026-12-16"
    assert row.approval["record_ref"] == "owner-switch-on-approval-p1c-16-12-26"
    assert sources.permits(sid, "collect", rows) is True
    for action in ("retain", "display", "retain_raw"):
        assert sources.permits(sid, action, rows) is False


def test_p1c_source_rows_name_expected_hosts(monkeypatch):
    monkeypatch.delenv("PAIR_TRADING_SOURCES_PATH", raising=False)
    rows = sources.load()
    assert tuple(rows["binance-vision-archive"].hosts) == ("data.binance.vision",)
    assert tuple(rows["defillama-dex-volume"].hosts) == ("api.llama.fi",)


def test_p1c_budget_rows_match_c6_and_c8():
    rows = budget.load_shares(budget.DEFAULT_SHARES_PATH)
    for host in ("data.binance.vision", "api.llama.fi"):
        assert host in rows
        row = rows[host]
        assert row.added_by == "narrative-p1c"
        assert row.unit == "requests"
        assert row.halt == "utc-day"
        assert len(row.windows) >= 1
        assert row.windows[0].window_seconds == 60
        assert row.windows[0].share == 30
