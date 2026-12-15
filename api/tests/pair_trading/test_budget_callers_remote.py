"""WP5 Step 52: caller-tagged events, usage(), and remote rateLimit counter (AC-6, FR-13)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from api.data.pair_trading import budget
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _write_shares(tmp_path, monkeypatch, hosts: dict):
    p = tmp_path / "shares.json"
    p.write_text(json.dumps({"hosts": hosts}), encoding="utf-8")
    monkeypatch.setattr(budget, "SHARES_PATH", p)


def _row(**overrides) -> dict:
    r = {
        "unit": "weight",
        "share": 100,
        "documented_limit": 100,
        "window_seconds": 3600,
        "limit_ref": "test",
        "added_by": "p0",
        "approval_ref": "test",
        "approved_on": "2026-12-14",
    }
    r.update(overrides)
    return r


def test_events_carry_the_caller_tag(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"github_graphql": _row()})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    assert isinstance(budget.acquire("github_graphql", 3, caller="att_gh", timeout_s=0.1, clock=lambda: t0), budget.Grant)
    state = budget._read("github_graphql")
    assert state["events"] == [[t0, 3, "att_gh"]]


def test_old_two_item_events_still_load_and_count(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"github_graphql": _row()})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    budget._write("github_graphql", {"events": [[t0 - 10, 5]], "month": "2026-12", "month_used": 5})
    assert isinstance(budget.acquire("github_graphql", 2, caller="att_gh", timeout_s=0.1, clock=lambda: t0), budget.Grant)
    u = budget.usage("github_graphql", clock=lambda: t0)
    assert u["used"] == 7 and u["by_caller"]["att_gh"] == 2


def test_usage_by_caller_in_a_window(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"github_graphql": _row()})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    budget.acquire("github_graphql", 4, caller="alice", timeout_s=0.1, clock=lambda: t0)
    budget.acquire("github_graphql", 6, caller="bob", timeout_s=0.1, clock=lambda: t0 + 1)
    u = budget.usage("github_graphql", clock=lambda: t0 + 2)
    assert u["used"] == 10 and u["by_caller"] == {"alice": 4, "bob": 6}


def test_report_remote_remaining_below_weight_refuses_until_reset(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"github_graphql": _row()})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    reset = t0 + 120.0
    budget.report("github_graphql", used_weight_header=None, status=200, clock=lambda: t0, remaining=1, reset_at=reset)
    ref = budget.acquire("github_graphql", 5, caller="att_gh", timeout_s=0.1, clock=lambda: t0 + 10)
    assert isinstance(ref, budget.Refused) and ref.reason == "remote-exhausted" and ref.retry_at == reset


def test_remote_counter_is_ignored_after_its_reset_time(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"github_graphql": _row()})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    reset = t0 + 60.0
    budget.report("github_graphql", used_weight_header=None, status=200, clock=lambda: t0, remaining=0, reset_at=reset)
    g = budget.acquire("github_graphql", 5, caller="att_gh", timeout_s=0.1, clock=lambda: reset + 1)
    assert isinstance(g, budget.Grant)


def test_binance_header_case_insensitive_through_the_pacer(isolated_cache, tmp_path, monkeypatch):
    import httpx
    from api.data.attention import ledger_pacer

    _write_shares(tmp_path, monkeypatch, {"binance_futures_data": _row(share=1000, documented_limit=2400, window_seconds=300)})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    pacer = ledger_pacer.LedgerPacer("binance_futures_data", weight=1, caller="test", clock=lambda: t0)
    resp = httpx.Response(200, headers={"x-mbx-used-weight-1m": "42"})
    pacer.report(resp)
    assert budget.snapshot(clock=lambda: t0)["binance_futures_data"].last_header == 42


def test_report_without_new_arguments_behaves_as_before(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"github_graphql": _row()})
    t0 = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc).timestamp()
    budget.report("github_graphql", used_weight_header=10, status=200, clock=lambda: t0)
    assert budget.snapshot(clock=lambda: t0)["github_graphql"].last_header == 10
