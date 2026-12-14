"""WP4 Step 47: matcher throughput benchmark (H-02, Hybrid, skipped unless MATCHER_BENCH=1)."""
from __future__ import annotations

import os
import time

import pytest

from api.data.attention import coin_matcher as cm
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


@pytest.mark.skipif(os.environ.get("MATCHER_BENCH") != "1", reason="opt-in PC benchmark (MATCHER_BENCH=1)")
def test_matcher_10000_messages_270_coins_under_2s():
    entries = [cm.AliasEntry(f"C{i:03d}", (f"C{i:03d}", f"CoinName{i}"), False, True) for i in range(270)]
    table = cm.AliasTable.from_entries(entries)
    msgs = [f"crypto C{i % 270:03d} message number {i}" for i in range(10000)]
    t0 = time.perf_counter()
    for m in msgs:
        cm.match(table, m)
    elapsed = time.perf_counter() - t0
    assert elapsed < 2.0, f"took {elapsed:.2f}s"
