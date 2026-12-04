"""Phase 3 tests for /api/freshness/summary, /api/freshness/retry, legacy bridges, and X-Freshness-* headers."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api.data import (
    cache,
    direction_store,
    equities_refresh,
    equities_store,
    freshness_supervisor,
    refresh_worker,
    watchlist as watchlist_store,
)
from api.data.circuit_breaker import CircuitBreaker
from api.data.dataset_registry import REGISTRY, VALID_DOMAINS, DatasetSpec
from api.data.freshness_supervisor import DatasetRunResult, FreshnessSupervisor
from api.data.supervisor_store import SupervisorStore, iso_z
from api.main import app


@pytest.fixture(autouse=True)
def _isolate_env(isolated_cache, tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    monkeypatch.setenv("SCREENER_EQUITIES_PATH", str(tmp_path / "equities.json"))
    monkeypatch.setenv("SCREENER_LAYOUT_PATH", str(tmp_path / "layout.json"))
    monkeypatch.setattr(watchlist_store, "DEFAULT_WATCHLIST_PATH", tmp_path / "watchlist.json")
    monkeypatch.setenv("SCREENER_DIRECTION_DB_PATH", str(tmp_path / "direction" / "history.sqlite3"))
    freshness_supervisor.stop_supervisor()
    refresh_worker.stop_worker()
    equities_refresh.stop_worker()
    yield tmp_path
    freshness_supervisor.stop_supervisor()
    refresh_worker.stop_worker()
    equities_refresh.stop_worker()


def _make_running_supervisor(now: datetime, *, handlers=None) -> FreshnessSupervisor:
    store = SupervisorStore()
    sup = FreshnessSupervisor(
        store=store,
        handlers=handlers or {s.dataset_id: (lambda ctx: DatasetRunResult(status="current")) for s in REGISTRY.all()},
        utc_clock=lambda: now,
        initial_delay_seconds=3600.0,
        heartbeat_interval_seconds=15.0,
    )
    sup.start()
    freshness_supervisor.set_supervisor(sup, disabled_reason=None)
    refresh_worker.install_supervisor_bridge(sup)
    equities_refresh.install_supervisor_bridge(sup)
    return sup


def test_summary_stopped_and_expired_heartbeat_states():
    client = TestClient(app)
    stopped = client.get("/api/freshness/summary")
    assert stopped.status_code == 200
    body = stopped.json()
    assert "revision" not in body
    assert body["freshness_revision"] == 1
    assert body["supervisor_alive"] is False
    assert body["status"] == "fail"
    assert body["global_banner"] == "supervisor_stopped"
    assert set(body["domains"]) == set(VALID_DOMAINS)

    # Running supervisor with healthy heartbeat and all current datasets -> pass / ok
    now = datetime.now(timezone.utc)
    sup = _make_running_supervisor(now)
    try:
        for spec in REGISTRY.all():
            sup.store.upsert_dataset_state(
                dataset_id=spec.dataset_id,
                domain=spec.domain,
                recovery_mode=spec.recovery_mode,
                status="current",
                last_success_utc=iso_z(now),
                next_refresh_utc=iso_z(now + timedelta(minutes=15)),
                now_utc=now,
            )
        with sup._lock:
            sup._p1_passed.update(s.dataset_id for s in REGISTRY.all() if s.priority == 1)
            sup._bootstrapping = False

        ok_resp = client.get("/api/freshness/summary").json()
        assert ok_resp["supervisor_alive"] is True
        assert ok_resp["status"] == "pass"
        assert ok_resp["global_banner"] == "ok"
        assert ok_resp["supervisor_heartbeat_at"] is not None

        # Simulate expired supervisor heartbeat (> 90s old) -> fail / supervisor_stopped
        stale_ts = iso_z(now - timedelta(seconds=120))
        sup.store.upsert_heartbeat(
            worker_name="freshness-supervisor",
            pid=1234,
            started_at_utc=stale_ts,
            last_tick_utc=stale_ts,
            last_tick_mono=1.0,
            bootstrapping=False,
        )
        expired = client.get("/api/freshness/summary").json()
        assert expired["supervisor_alive"] is False
        assert expired["supervisor"]["state"] == "heartbeat_expired"
        assert expired["status"] == "fail"
        assert expired["global_banner"] == "supervisor_stopped"
    finally:
        freshness_supervisor.stop_supervisor()


def test_retry_validation_locks_cooldown_and_202():
    client = TestClient(app)

    # 415 non-JSON
    r415 = client.post("/api/freshness/retry", content="domain=screener", headers={"Content-Type": "text/plain"})
    assert r415.status_code == 415

    # 422 query params / missing target / unknown enum / domain mismatch
    assert client.post("/api/freshness/retry?domain=screener", json={"domain": "screener"}).status_code == 422
    assert client.post("/api/freshness/retry", json={}).status_code == 422
    assert client.post("/api/freshness/retry", json={"domain": "bogus"}).status_code == 422
    assert client.post("/api/freshness/retry", json={"dataset_id": "nope"}).status_code == 422
    assert client.post("/api/freshness/retry", json={"domain": "equities", "dataset_id": "btc_1d"}).status_code == 422

    # 503 when supervisor stopped
    assert client.post("/api/freshness/retry", json={"domain": "screener"}).status_code == 503

    # 409 on locked rolling budget (bg-etf)
    now = datetime.now(timezone.utc)
    sup = _make_running_supervisor(now)
    try:
        sup.store.reserve_budget("bg-etf", 86400, 1, now_utc=now)
        r409_budget = client.post("/api/freshness/retry", json={"dataset_id": "htf_evidence"})
        assert r409_budget.status_code == 409
        assert r409_budget.json()["detail"]["reason"] == "budget_locked"
        assert r409_budget.json()["detail"]["budget_unlock_utc"] is not None

        # 409 on credential / geo-blocked action_required
        sup.store.upsert_dataset_state(
            dataset_id="equities_bars",
            domain="equities",
            recovery_mode="backfillable",
            status="unavailable",
            reason="auth_error",
            action_required="set-api-key",
            now_utc=now,
        )
        r409_auth = client.post("/api/freshness/retry", json={"domain": "equities"})
        assert r409_auth.status_code == 409
        assert r409_auth.json()["detail"]["action_required"] == "set-api-key"

        # 409 on non-retryable forward-only spec
        non_retry_spec = DatasetSpec(
            dataset_id="narrative_proxies",
            domain="narrative",
            provider="narrative",
            recovery_mode="forward_only",
            calendar_profile="daily_utc_window",
            freshness_ttl_seconds=3600,
            stale_after_seconds=86400,
            proactive_lead_seconds=60,
            priority=3,
            retryable_manually=False,
        )
        orig_get = REGISTRY.get
        orig_by_domain = REGISTRY.by_domain
        try:
            REGISTRY._specs["narrative_proxies"] = non_retry_spec  # type: ignore[index]
            r409_nr = client.post("/api/freshness/retry", json={"dataset_id": "narrative_proxies"})
            assert r409_nr.status_code == 409
            assert r409_nr.json()["detail"]["reason"] == "forward_only_non_retryable"
        finally:
            REGISTRY._specs["narrative_proxies"] = orig_get("narrative_proxies") if "narrative_proxies" in orig_by_domain("narrative")[0].dataset_id else non_retry_spec
            # Restore original immutable spec cleanly
            from api.data.dataset_registry import DEFAULT_SPECS
            for s in DEFAULT_SPECS:
                if s.dataset_id == "narrative_proxies":
                    REGISTRY._specs["narrative_proxies"] = s

        # 429 on open circuit breaker
        cb = CircuitBreaker(sup.store, failure_threshold=1, cooldown_seconds=300.0)
        cb.record_failure("growthepie", "http_5xx", now_utc=now)
        r429_br = client.post("/api/freshness/retry", json={"dataset_id": "onchain_growth"})
        assert r429_br.status_code == 429
        assert r429_br.json()["detail"]["reason"] == "circuit_open"

        # 202 accepted + concurrent atomic SQLite cooldown check-and-set -> 429
        results: list[int] = []
        lock = threading.Lock()
        barrier = threading.Barrier(4)

        def worker():
            barrier.wait()
            resp = client.post("/api/freshness/retry", json={"dataset_id": "btc_1d"})
            with lock:
                results.append(resp.status_code)

        threads = [threading.Thread(target=worker) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert results.count(202) == 1
        assert results.count(429) == 3

        # Single accepted 202 includes freshness_revision, in_flight, and X-Freshness-* headers
        ok_resp = client.post("/api/freshness/retry", json={"dataset_id": "eth_1d"})
        assert ok_resp.status_code == 202
        ok_body = ok_resp.json()
        assert ok_body["accepted"] is True
        assert ok_body["in_flight"] is True
        assert ok_body["enqueued"] == ["eth_1d"]
        assert isinstance(ok_body["freshness_revision"], int)
        assert ok_resp.headers["X-Freshness-Revision"] == str(ok_body["freshness_revision"])
        assert ok_resp.headers["X-Freshness-In-Flight"] == "true"

        # Legacy POST /api/refresh/now & POST /api/equities/refresh cannot bypass guards
        assert client.post("/api/equities/refresh").status_code == 409
        assert client.post("/api/refresh/now").status_code == 202
        assert client.post("/api/refresh/now").status_code == 429
    finally:
        freshness_supervisor.stop_supervisor()


def test_mutations_emit_freshness_headers_preserve_json_and_cors_exposes_them():
    now = datetime.now(timezone.utc)
    enqueued_calls: list[tuple] = []
    sup = _make_running_supervisor(now)
    orig_enqueue_sym = sup.enqueue_symbol
    orig_enqueue_ds = sup.enqueue_dataset

    def spy_sym(*a, **kw):
        enqueued_calls.append(("sym", a, kw))
        return orig_enqueue_sym(*a, **kw)

    def spy_ds(*a, **kw):
        enqueued_calls.append(("ds", a, kw))
        return orig_enqueue_ds(*a, **kw)

    sup.enqueue_symbol = spy_sym  # type: ignore[method-assign]
    sup.enqueue_dataset = spy_ds  # type: ignore[method-assign]

    client = TestClient(app)
    try:
        origin = {"Origin": "http://localhost:3000"}

        r_wl = client.post("/api/watchlist", json={"symbol": "BTC"}, headers=origin)
        assert r_wl.status_code == 200
        assert r_wl.json() == {"coins": ["BTC"]}
        assert "X-Freshness-Revision" in r_wl.headers
        assert r_wl.headers["X-Freshness-In-Flight"] == "true"
        assert "X-Freshness-Revision" in r_wl.headers.get("access-control-expose-headers", "")
        assert "X-Freshness-In-Flight" in r_wl.headers.get("access-control-expose-headers", "")

        r_lay = client.post(
            "/api/layout/crypto",
            json={
                "revision": 0,
                "groups": [
                    {"id": "main", "name": "Main", "coins": ["BTC"]},
                    {"id": "ai", "name": "AI", "coins": []},
                ],
                "hidden_lines": [],
            },
            headers=origin,
        )
        assert r_lay.status_code == 200
        assert "X-Freshness-Revision" in r_lay.headers

        r_basket = client.post("/api/narrative/baskets/ai/coins", json={"symbol": "BTC"}, headers=origin)
        assert r_basket.status_code == 200
        assert r_basket.json() == {"symbol": "BTC", "basket": "AI", "previous_basket": None}
        assert "X-Freshness-Revision" in r_basket.headers

        r_eq = client.post("/api/equities", json={"symbol": "AAPL"}, headers=origin)
        assert r_eq.status_code == 200
        assert r_eq.json() == {"tickers": ["AAPL"]}
        assert "X-Freshness-Revision" in r_eq.headers

        r_eq_del = client.delete("/api/equities/AAPL", headers=origin)
        assert r_eq_del.status_code == 200
        assert r_eq_del.json() == {"tickers": []}
        assert "X-Freshness-Revision" in r_eq_del.headers

        r_wl_del = client.delete("/api/watchlist/BTC", headers=origin)
        assert r_wl_del.status_code == 200
        assert r_wl_del.json() == {"coins": [], "affected_baskets": ["AI"]}
        assert "X-Freshness-Revision" in r_wl_del.headers

        r_dir = client.post("/api/direction/refresh", json={"expected_revision": "empty"}, headers=origin)
        assert r_dir.status_code == 200
        assert set(r_dir.json()) == {"revision", "appended"}
        assert "X-Freshness-Revision" in r_dir.headers

        assert any(call[0] == "sym" and call[1] == ("screener", "BTC") for call in enqueued_calls)
        assert any(call[0] == "ds" and call[1] == ("equities_bars",) for call in enqueued_calls)
        assert any(call[0] == "ds" and call[1] == ("attention_discovery",) for call in enqueued_calls)
        assert any(call[0] == "ds" and call[1] == ("direction_workbench",) for call in enqueued_calls)
    finally:
        freshness_supervisor.stop_supervisor()
