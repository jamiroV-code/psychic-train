"""WP5 Step 54: per-key isolation, key-name validation, and pruning on write (AC-6, Pin 5)."""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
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


def _row(share: int = 1000, window_seconds: int = 300) -> dict:
    return {
        "unit": "weight",
        "share": share,
        "documented_limit": share,
        "window_seconds": window_seconds,
        "limit_ref": "test",
        "added_by": "p0",
        "approval_ref": "test",
        "approved_on": "2026-12-14",
    }


def test_each_key_has_its_own_state_and_lock_file(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"api.binance.com": _row(), "binance_futures_data": _row()})
    t0 = 1_700_000_000.0
    assert isinstance(budget.acquire("binance_futures_data", 1, caller="t", timeout_s=0.1, clock=lambda: t0), budget.Grant)
    assert (budget._dir() / "binance_futures_data.json").exists()
    assert not (budget._dir() / "api.binance.com.json").exists()


def test_a_held_lock_of_one_key_never_delays_another(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"api.binance.com": _row(), "binance_futures_data": _row()})
    t0 = 1_700_000_000.0
    ready = threading.Event()
    release = threading.Event()

    def hold():
        with budget._Lock("api.binance.com"):
            ready.set()
            release.wait(timeout=5.0)

    th = threading.Thread(target=hold)
    th.start()
    try:
        assert ready.wait(timeout=2.0)
        start = time.perf_counter()
        g = budget.acquire("binance_futures_data", 1, caller="t", timeout_s=0.5, clock=lambda: t0)
        elapsed = time.perf_counter() - start
        assert isinstance(g, budget.Grant) and elapsed < 0.5
    finally:
        release.set()
        th.join(timeout=5.0)


def test_two_processes_on_different_keys_do_not_wait_for_each_other(isolated_cache, tmp_path, monkeypatch):
    shares_path = tmp_path / "shares.json"
    shares_path.write_text(json.dumps({"hosts": {"key_a": _row(), "key_b": _row()}}), encoding="utf-8")
    monkeypatch.setattr(budget, "SHARES_PATH", shares_path)
    child_code = (
        "import os, time; from pathlib import Path; "
        "from api.data.pair_trading import budget; "
        f"budget.SHARES_PATH = Path({str(shares_path)!r}); "
        "t0 = 1700000000.0; "
        "[budget.acquire('key_a', 1, caller='child', timeout_s=1.0, clock=lambda: t0) for _ in range(10)]"
    )
    env = {**__import__("os").environ, "SCREENER_CACHE_ROOT": str(isolated_cache)}
    proc = subprocess.Popen([sys.executable, "-c", child_code], env=env)
    try:
        t0 = 1_700_000_000.0
        for _ in range(10):
            g = budget.acquire("key_b", 1, caller="parent", timeout_s=1.0, clock=lambda: t0)
            assert isinstance(g, budget.Grant)
    finally:
        assert proc.wait(timeout=15) == 0


@pytest.mark.parametrize("bad_key", ["..", ".hidden", "a..b", "a/b", "a\\b", "", "bad key!"])
def test_key_name_must_match_the_safe_pattern(bad_key):
    with pytest.raises(ValueError):
        budget.validate_key_name(bad_key)


def test_every_committed_budget_shares_key_passes_the_key_rule():
    for key in budget.load_shares():
        budget.validate_key_name(key)


def test_pruning_on_write_keeps_the_file_small(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"k": _row(share=1000, window_seconds=300)})
    t0 = 1_700_000_000.0
    for i in range(1000):
        assert isinstance(budget.acquire("k", 1, caller="t", timeout_s=0.1, clock=lambda: t0 + i * 0.1), budget.Grant)
    p = budget._dir() / "k.json"
    assert len(json.loads(p.read_text(encoding="utf-8"))["events"]) <= 1000
    assert p.stat().st_size < 65536

    # Spread 5000 grants over an hour (3600s) with 300s window -> pruned to <= 1000
    for i in range(5000):
        ts = t0 + 400.0 + i * 0.72
        assert isinstance(budget.acquire("k", 1, caller="t", timeout_s=0.1, clock=lambda ts=ts: ts), budget.Grant)
    assert len(json.loads(p.read_text(encoding="utf-8"))["events"]) <= 1000


def test_burst_of_1000_grants_in_5_minutes_is_counted_exactly(isolated_cache, tmp_path, monkeypatch):
    _write_shares(tmp_path, monkeypatch, {"binance_futures_data": _row(share=1000, window_seconds=300)})
    t0 = 1_700_000_000.0
    for i in range(1000):
        assert isinstance(budget.acquire("binance_futures_data", 1, caller="t", timeout_s=0.1, clock=lambda: t0), budget.Grant)
    ref = budget.acquire("binance_futures_data", 1, caller="t", timeout_s=0.0, clock=lambda: t0)
    assert isinstance(ref, budget.Refused) and ref.reason == "share-exhausted"
