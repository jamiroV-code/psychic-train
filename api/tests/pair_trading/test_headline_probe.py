"""Owner-PC probe (Phase 05a Step K): one read-only call per 05a host on a data copy, 8 in total; zero network here."""
from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from api.data.pair_trading import budget, collector
from api.scripts import pair_trading_probe_headlines as probe


class Ledger:
    def __init__(self):
        self.hosts = []

    def acquire(self, host, weight, *, caller, timeout_s, clock=None, sleep=None):
        self.hosts.append(host)
        return budget.Grant(host, weight, caller, 0.0)

    def report(self, host, *, used_weight_header, status, clock=None):
        pass


def test_eight_calls_one_per_host_through_the_ledger():
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(200, json={"unexpected": True})

    ledger = Ledger()
    rows = probe.run(collector.Context(ledger=ledger),
                     client_factory=lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    assert len(rows) == len(seen) == 8
    assert ledger.hosts.count("api.bybit.com") == 2 and len(set(ledger.hosts)) == 7
    assert any("category=linear" in u for u in seen) and not any("category=spot" in u for u in seen)
    assert all(r["status"] == 200 and r["body_keys"] == ["unexpected"] and r["format_ok"] is False for r in rows)


def test_refuses_the_real_cache_root_and_a_missing_copy(tmp_path):
    with pytest.raises(SystemExit, match="REFUSING"):
        probe.main(["--cache-root", str(Path(probe.__file__).resolve().parents[2] / "api" / "data" / "cache")])
    with pytest.raises(SystemExit, match="REFUSING"):
        probe.main(["--cache-root", str(tmp_path / "missing")])
