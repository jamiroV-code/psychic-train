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
    assert len(rows) == 8 and len(seen) == 7                  # 05b Q-B7: status-optimism pending, nothing sent
    assert ledger.hosts.count("api.bybit.com") == 2 and len(set(ledger.hosts)) == 6
    assert any("category=linear" in u for u in seen) and not any("category=spot" in u for u in seen)
    opt = next(r for r in rows if r["source"] == "status-optimism")
    assert (opt["requests"], opt["reason"]) == (0, "source_not_approved")
    assert all(r["status"] == 200 and r["body_keys"] == ["unexpected"] and r["format_ok"] is False
               for r in rows if r is not opt)


def test_refuses_the_real_cache_root_and_a_missing_copy(tmp_path):
    with pytest.raises(SystemExit, match="REFUSING"):
        probe.main(["--cache-root", str(Path(probe.__file__).resolve().parents[2] / "api" / "data" / "cache")])
    with pytest.raises(SystemExit, match="REFUSING"):
        probe.main(["--cache-root", str(tmp_path / "missing")])


def test_05b_probe_one_call_per_05b_source_no_store_and_no_ua_in_output(monkeypatch, isolated_cache):
    from api.data.pair_trading import headlines_feeds as hf
    monkeypatch.setenv(hf.UA_ENV, "ProbeTest/1.0 contact-redacted")
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, content=b"<rss><channel/></rss>")

    ledger = Ledger()
    rows = probe.run_05b(collector.Context(ledger=ledger),
                         client_factory=lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    assert [r["source"] for r in rows] == list(probe.PROBE_05B)
    assert len(seen) == len(rows) == 12 and ledger.hosts.count("github.com") == 1
    assert {r["source"]: r["format_ok"] for r in rows}["fed-press"] is True
    assert {r["source"]: r["format_ok"] for r in rows}["gdelt-crypto"] is False          # RSS is not GDELT JSON
    assert "ProbeTest" not in repr(rows)
    assert not (isolated_cache / "pair_trading" / "headlines").exists()
