"""With the research store off, the site is what it was before it existed (Step 1 gate G11)."""
from __future__ import annotations

import datetime as dt

import httpx
import pytest
import requests
import time_machine
from fastapi.testclient import TestClient

from api.data import cache, dataset_registry as dr, freshness_supervisor
from api.main import app

STORE_JOBS = {"lake_ohlcv_mirror", "lake_snapshot_archive", "lake_hl_universe", "lake_fred_alfred",
              "lake_treasury_bills", "lake_kraken_history", "lake_perp_mirror", "lake_maintenance",
              "lake_archive_ingest", "lake_hl_funding_backfill", "lake_xv_binance_usdm", "lake_xv_binance_hourly"}
NOW = dt.datetime(2026, 12, 20, 12, 0, tzinfo=dt.timezone.utc)
OWN_VIEW = {"/api/freshness/summary", "/api/system/status", "/api/war-room/config"}              # these list the datasets themselves


@pytest.fixture(autouse=True)
def quiet(isolated_cache, monkeypatch, tmp_path):
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    monkeypatch.setenv("SCREENER_PERP_ROOT", str(tmp_path / "perp"))
    offline(monkeypatch)
    freshness_supervisor.stop_supervisor()
    yield
    freshness_supervisor.stop_supervisor()


def offline(monkeypatch):
    """A page without a cache asks its provider. Here every provider is down, the same for both sides."""

    def down(self, request, *args, **kwargs):
        raise httpx.ConnectError("offline", request=request)

    async def down_async(self, request):
        raise httpx.ConnectError("offline", request=request)

    def down_requests(self, request, *args, **kwargs):
        raise requests.exceptions.ConnectionError("offline", request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", down)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", down_async)
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", down_requests)


def without_store(monkeypatch):
    before = dr.DatasetRegistry(s for s in dr.REGISTRY.all() if s.dataset_id not in STORE_JOBS)
    for name in ("_specs", "_children", "_topo"):
        monkeypatch.setattr(dr.REGISTRY, name, getattr(before, name))


def page_paths():
    """Every GET route that answers without a path or a required query parameter."""
    return sorted(path for path, verbs in app.openapi()["paths"].items() if "get" in verbs and "{" not in path
                  and path.startswith("/api/") and path not in OWN_VIEW
                  and not any(p.get("required") for p in verbs["get"].get("parameters", [])))


def answers(client, paths):
    with time_machine.travel(NOW, tick=False):
        return {p: (r.status_code, r.content) for p in paths for r in [client.get(p)]}


def test_every_page_answers_byte_for_byte_as_before(monkeypatch):
    paths = page_paths()
    assert len(paths) >= 20
    client = TestClient(app, raise_server_exceptions=False)
    answers(client, paths)                                               # in-process caches are warm for both sides
    now = answers(client, paths)
    with monkeypatch.context() as m:
        without_store(m)
        before = answers(client, paths)
    assert {p for p in paths if now[p] != before[p]} == set()
    assert sum(code == 200 for code, _ in now.values()) >= len(paths) // 2


def test_the_summary_differs_only_in_the_store_and_calls_nothing_degraded(monkeypatch):
    client = TestClient(app)
    with time_machine.travel(NOW, tick=False):
        now = client.get("/api/freshness/summary").json()
        with monkeypatch.context() as m:
            without_store(m)
            before = client.get("/api/freshness/summary").json()
    assert {d for d in now["domains"] if now["domains"][d] != before["domains"][d]} == {"research_lake"}
    top = {k for k in now if k != "domains" and now[k] != before[k]}
    assert top <= {"turned_off_count"}, top
    states = dr.resolve_system_states()
    assert {states[i].state for i in STORE_JOBS} == {"turned_off_manual"}


def test_nothing_of_the_store_appears_on_disk():
    client = TestClient(app, raise_server_exceptions=False)
    for p in (*OWN_VIEW, "/api/screener"):
        client.get(p)
    freshness_supervisor.FreshnessSupervisor()
    root = cache.data_root()
    assert [p for p in ("lake", "backups", "archive/snapshots", "archive/hl_universe", "state/research") if (root / p).exists()] == []
