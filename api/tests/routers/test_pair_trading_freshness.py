"""Phase 3b (RFC-003b) tests for Pair Trading observe-only supervisor & API integration.

Verifies:
- `FreshnessSupervisor` never schedules or executes `observe_only` datasets (`pair_trading`).
- `supervisor_adapters.sync_pair_trading_telemetry` tolerates missing and corrupt telemetry files.
- Error/reason strings are strictly sanitized to closed codes (no `str(exc)`, OS paths,
  `no_verdict` `VALUE_WORDS`/`COMOVE_WORDS`, or `profit`/`loss`).
- `GET /api/freshness/summary` reports `"pair_trading"` with `retry_allowed=False` and
  `retry_blocked_reason == "observe-only"`.
- `POST /api/freshness/retry` returns HTTP `409 Conflict` for `domain="pair_trading"` and
  each `observe_only` `dataset_id`.
- `GET /api/system/status` surfaces `pair_trading` datasets, `pair-collector` heartbeat,
  `pt:*` rolling budgets, and `supply/archive/` telemetry cleanly with zero banned tokens.
- `TelegramNotifier` escalation & daily Brussels digest monitor `pair_trading` without leaks.
- `SCREENER_DATA_ROOT` path convergence across `api/data/pair_trading/*.py`,
  independent `bar_store._connect()`, and launcher `PAIR_TRADING_COINGECKO_DEMO_KEY` scrub.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from api.data import cache, freshness_supervisor, supervisor_adapters
from api.data.dataset_registry import DEFAULT_SPECS, REGISTRY, DatasetRegistry, DatasetSpec, VALID_DOMAINS
from api.data.freshness_supervisor import DatasetRunResult, FreshnessSupervisor
from api.data.pair_trading import (
    bar_store,
    budget as pt_budget,
    coingecko_store,
    collector_heartbeat,
    fx_kraken,
    sources as pt_sources,
    supply_archive,
)
from api.data.supervisor_store import SupervisorStore, iso_z
from api.data.telegram_notifier import TelegramNotifier
from api.main import app
from api.tests.pair_trading import no_verdict as nv

BANNED_WORDS_RE = re.compile(
    r"\b(?:"
    + "|".join(re.escape(w) for w in (*nv.VALUE_WORDS, *nv.COMOVE_WORDS, "profit", "loss"))
    + r")\b",
    re.IGNORECASE,
)
SECRET_TOKEN = "123456789:ABCdefSecretBotTokenXYZ"
SECRET_CHAT = "-1009988776655"


@pytest.fixture(autouse=True)
def _isolate(isolated_cache, tmp_path, monkeypatch):
    prev_levels = {name: logging.getLogger(name).level for name in ("httpx", "httpcore")}
    monkeypatch.setenv("SCREENER_REFRESH_WORKER", "0")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", SECRET_TOKEN)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", SECRET_CHAT)
    freshness_supervisor.stop_supervisor()
    yield tmp_path
    freshness_supervisor.stop_supervisor()
    for name, level in prev_levels.items():
        logging.getLogger(name).setLevel(level)


def test_registry_and_supervisor_never_schedule_observe_only(isolated_cache):
    assert "pair_trading" in VALID_DOMAINS
    pt_specs = REGISTRY.by_domain("pair_trading")
    assert {s.dataset_id for s in pt_specs} == {"pair_trading_collector", "pair_trading_feeds", "pair_trading_supply_archive"}
    assert all(s.recovery_mode == "observe_only" for s in pt_specs)
    assert all(s.retryable_manually is False for s in pt_specs)

    ran: list[str] = []
    store = SupervisorStore()
    now = datetime(2026, 12, 6, 4, 0, tzinfo=timezone.utc)
    handlers = {
        s.dataset_id: (lambda ctx, sid=s.dataset_id: ran.append(sid) or DatasetRunResult(status="current"))
        for s in DEFAULT_SPECS
    }
    sup = FreshnessSupervisor(
        store=store,
        registry=DatasetRegistry(DEFAULT_SPECS),
        handlers=handlers,
        utc_clock=lambda: now,
        mono_clock=lambda: 100.0,
        priority_stagger_seconds=0.0,
    )
    sup.initialize()
    sup.step(wait=True)

    assert "pair_trading_collector" not in ran
    assert "pair_trading_supply_archive" not in ran
    assert sup.enqueue_dataset("pair_trading_collector", force=True) is False
    assert sup.enqueue_dataset("pair_trading_supply_archive", force=True) is False
    assert sup.enqueue_domain("pair_trading", force=True) == []
    assert sup.enqueue_symbol("pair_trading", "BTC", force=True) == []
    sup.step(wait=True)
    assert "pair_trading_collector" not in ran
    assert "pair_trading_supply_archive" not in ran


def test_corrupt_and_missing_pair_trading_telemetry_tolerated_and_sanitized(isolated_cache):
    store = SupervisorStore()
    now = datetime(2026, 12, 6, 4, 0, tzinfo=timezone.utc)

    # 1. Missing files -> clean no-op False
    assert supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=now) is False

    # 2. Corrupt JSON in heartbeat.json, job_runs.json, _status/*.json, _budget/*.json
    pt_root = cache.cache_root() / "pair_trading"
    (pt_root / "_collector").mkdir(parents=True, exist_ok=True)
    (pt_root / "_status").mkdir(parents=True, exist_ok=True)
    (pt_root / "_budget").mkdir(parents=True, exist_ok=True)
    (pt_root / "_collector" / "heartbeat.json").write_text("{truncated json", encoding="utf-8")
    (pt_root / "_collector" / "job_runs.json").write_text("[]", encoding="utf-8")
    (pt_root / "_status" / "binance-spot.json").write_text("not-json!!", encoding="utf-8")
    (pt_root / "_status" / "curated-unlock-schedules.json").write_text("{bad", encoding="utf-8")
    (pt_root / "_budget" / "api.binance.com.json").write_text("{corrupt", encoding="utf-8")

    assert supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=now) is True
    col_state = store.get_dataset_state("pair_trading_collector")
    arc_state = store.get_dataset_state("pair_trading_supply_archive")
    assert col_state is not None and col_state["status"] == "unavailable"
    assert col_state["reason"] == "corrupt_telemetry"
    assert arc_state is not None and arc_state["status"] == "unavailable"
    assert arc_state["reason"] == "corrupt_telemetry"

    # 3. Raw exceptions, OS paths, URLs, secrets, and banned words are strictly mapped to closed codes
    raw_poison = (
        r"RuntimeError at C:\Users\jamir\secret\file.json: bullish buying profit loss "
        f"https://api.telegram.org/bot{SECRET_TOKEN}/sendMessage"
    )
    sanitized = supervisor_adapters.sanitize_pair_trading_reason(raw_poison)
    assert sanitized in supervisor_adapters.PAIR_TRADING_CLOSED_CODES
    assert sanitized == "unknown_error"
    assert "Users" not in sanitized and not BANNED_WORDS_RE.search(sanitized)

    assert supervisor_adapters.sanitize_pair_trading_reason("CoinGecko Demo key not set") == "missing_api_key"
    assert supervisor_adapters.sanitize_pair_trading_reason("HTTP 429 rate-limited") == "rate_limited"
    assert supervisor_adapters.sanitize_pair_trading_reason("monthly-budget-reached") == "monthly_budget_reached"
    assert supervisor_adapters.sanitize_pair_trading_reason("stored CoinGecko file unreadable") == "unreadable_store"


def test_freshness_summary_retry_409_and_system_status_with_pair_trading_telemetry(isolated_cache):
    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    today = now.date()
    yesterday = today - timedelta(days=1)

    # Seed valid Pair Trading collector heartbeat + status + budget + supply archive
    pt_root = cache.cache_root() / "pair_trading"
    (pt_root / "_collector").mkdir(parents=True, exist_ok=True)
    (pt_root / "_status").mkdir(parents=True, exist_ok=True)
    (pt_root / "_budget").mkdir(parents=True, exist_ok=True)

    hb_doc = {
        "pid": 4242,
        "placement": "process",
        "started_at": iso_z(now - timedelta(hours=2)),
        "last_tick": iso_z(now - timedelta(seconds=30)),
        "last_sweep": {"1m": iso_z(now - timedelta(seconds=30))},
        "last_error": {
            "at": iso_z(now - timedelta(seconds=30)),
            "message": r"Traceback C:\secret\collector.py bullish profit loss rate limited 429",
        },
        "last_notice": None,
        "stopped_at": None,
    }
    (pt_root / "_collector" / "heartbeat.json").write_text(json.dumps(hb_doc), encoding="utf-8")
    (pt_root / "_status" / "binance-spot.json").write_text(
        json.dumps({
            "last_success_at": iso_z(now - timedelta(minutes=2)),
            "unavailable_since": None,
            "last_attempt_at": iso_z(now - timedelta(seconds=30)),
            "reason": "",
        }),
        encoding="utf-8",
    )
    (pt_root / "_status" / "bybit-spot.json").write_text(
        json.dumps({
            "last_success_at": iso_z(now - timedelta(minutes=10)),
            "unavailable_since": iso_z(now - timedelta(minutes=5)),
            "last_attempt_at": iso_z(now - timedelta(seconds=30)),
            "reason": r"RuntimeError: C:\Users\jamir\bybit.py aggressive selling loss",
        }),
        encoding="utf-8",
    )
    (pt_root / "_budget" / "api.binance.com.json").write_text(
        json.dumps({"events": [[now.timestamp() - 10, 48]], "month": now.strftime("%Y-%m"), "month_used": 48}),
        encoding="utf-8",
    )
    supply_archive.write_member(
        "curated-unlock-schedules",
        yesterday,
        "universe.json",
        b'{"format":1}\n',
        {},
        run_date=yesterday,
    )
    supply_archive.write_member(
        "curated-unlock-schedules",
        today,
        "universe.json",
        b'{"format":1}\n',
        {},
        run_date=today,
    )

    client = TestClient(app)

    # Stopped supervisor still reports pair_trading as observe-only & POST /retry returns 409 (not 503)
    summary_stopped = client.get("/api/freshness/summary").json()
    pt_dom = summary_stopped["domains"]["pair_trading"]
    assert pt_dom["retry_allowed"] is False
    assert pt_dom["retry_blocked_reason"] == "observe-only"
    assert set(pt_dom["datasets"]) == {"pair_trading_collector", "pair_trading_feeds", "pair_trading_supply_archive"}

    for payload in (
        {"domain": "pair_trading"},
        {"dataset_id": "pair_trading_collector"},
        {"dataset_id": "pair_trading_supply_archive"},
    ):
        resp = client.post("/api/freshness/retry", json=payload)
        assert resp.status_code == 409
        assert resp.json()["detail"]["reason"] == "observe-only"

    # With running supervisor: summary & system/status expose telemetry cleanly without banned/secret text
    store = SupervisorStore()
    sup = FreshnessSupervisor(
        store=store,
        handlers={
            s.dataset_id: (lambda ctx: DatasetRunResult(status="current"))
            for s in DEFAULT_SPECS
            if s.recovery_mode != "observe_only"
        },
        utc_clock=lambda: now,
        initial_delay_seconds=3600.0,
        pair_trading_sync=supervisor_adapters.sync_pair_trading_telemetry,
    )
    sup.start()
    freshness_supervisor.set_supervisor(sup, disabled_reason=None)
    try:
        summary = client.get("/api/freshness/summary").json()
        assert summary["domains"]["pair_trading"]["retry_allowed"] is False
        assert summary["domains"]["pair_trading"]["retry_blocked_reason"] == "observe-only"
        for alert in summary["domains"]["pair_trading"]["alerts"]:
            assert not BANNED_WORDS_RE.search(alert)
            assert "Users" not in alert and "secret" not in alert

        sys_resp = client.get("/api/system/status")
        assert sys_resp.status_code == 200
        sys_body = sys_resp.json()

        hb_names = {h["worker_name"] for h in sys_body["heartbeats"]}
        assert "pair-collector" in hb_names

        ds_map = {d["dataset_id"]: d for d in sys_body["datasets"]}
        pt_col = ds_map["pair_trading_collector"]
        assert pt_col["domain"] == "pair_trading"
        assert pt_col["recovery_mode"] == "observe_only"
        assert pt_col["status"] == "warning"
        assert pt_col["reason"] == "rate_limited"

        pt_arc = ds_map["pair_trading_supply_archive"]
        assert pt_arc["recovery_mode"] == "observe_only"
        assert pt_arc["data_day"] == today.isoformat()
        assert pt_arc["status"] == "current"

        budget_keys = {b["budget_key"] for b in sys_body["rolling_budgets"]}
        assert "pt:api.binance.com" in budget_keys

        serialized = json.dumps(sys_body)
        assert SECRET_TOKEN not in serialized
        assert SECRET_CHAT not in serialized
        assert "api.telegram.org" not in serialized
        assert r"C:\secret" not in serialized
        assert r"C:\Users" not in serialized
        assert not BANNED_WORDS_RE.search(serialized)
    finally:
        freshness_supervisor.stop_supervisor()


def test_telegram_escalation_and_digest_for_pair_trading_without_leaks(isolated_cache):
    now = datetime(2026, 12, 6, 8, 5, tzinfo=timezone.utc)  # 09:05 Brussels (outside quiet hours, after 08:00 digest)
    sent: list[str] = []

    def ok_transport(req: httpx.Request) -> httpx.Response:
        sent.append(json.loads(req.content.decode("utf-8"))["text"])
        return httpx.Response(200, json={"ok": True})

    store = SupervisorStore()
    notifier = TelegramNotifier(
        store,
        bot_token=SECRET_TOKEN,
        chat_id=SECRET_CHAT,
        transport=httpx.MockTransport(ok_transport),
        hysteresis_threshold=1,
    )

    pt_root = cache.cache_root() / "pair_trading"
    (pt_root / "_collector").mkdir(parents=True, exist_ok=True)
    (pt_root / "_collector" / "heartbeat.json").write_text(
        json.dumps({
            "pid": 1111,
            "started_at": iso_z(now - timedelta(hours=1)),
            "last_tick": iso_z(now - timedelta(minutes=20)),
            "last_notice": {"at": iso_z(now), "message": "CoinGecko Demo key missing"},
            "stopped_at": iso_z(now),
        }),
        encoding="utf-8",
    )

    supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=now, notifier=notifier)
    assert len(sent) == 1
    assert "pair_trading_collector" in sent[0]
    assert "missing_api_key" in sent[0]
    assert SECRET_TOKEN not in sent[0] and SECRET_CHAT not in sent[0]

    digest_res = notifier.maybe_send_daily_digest(now_utc=now)
    assert digest_res["sent"] is True
    assert len(sent) == 2
    assert "pair_trading_collector:set-coingecko-key" in sent[1]
    assert not BANNED_WORDS_RE.search(sent[1])
    assert SECRET_TOKEN not in sent[1] and SECRET_CHAT not in sent[1]


def test_pair_trading_screener_data_root_convergence_and_launcher_scrub(tmp_path, monkeypatch):
    # Path convergence under SCREENER_DATA_ROOT without SCREENER_CACHE_ROOT
    monkeypatch.setattr(cache, "CACHE_ROOT", cache.DEFAULT_CACHE_ROOT)
    monkeypatch.delenv("SCREENER_CACHE_ROOT", raising=False)
    data_dir = tmp_path / "external_data"
    monkeypatch.setenv("SCREENER_DATA_ROOT", str(data_dir))
    expected_pt = data_dir.resolve() / "cache" / "pair_trading"

    assert bar_store._root() == expected_pt / "bars"
    assert pt_budget._dir() == expected_pt / "_budget"
    assert coingecko_store.root("coingecko-tickers") == expected_pt / "coingecko" / "coingecko-tickers"
    assert collector_heartbeat._dir() == expected_pt / "_collector"
    assert fx_kraken.manifest_path("USDTUSD") == expected_pt / "_backfill" / "kraken-spot-trades" / "USDTUSD.json"
    assert pt_sources.status_path("binance-spot") == expected_pt / "_status" / "binance-spot.json"
    assert supply_archive.archive_root() == expected_pt / "supply" / "archive"

    # P14: start-api.ps1 & start-web.ps1 scrub PAIR_TRADING_COINGECKO_DEMO_KEY
    repo = Path(__file__).resolve().parents[3]
    for name in ("start-api.ps1", "start-web.ps1"):
        text = (repo / "deploy" / name).read_text(encoding="utf-8")
        assert "Remove-Item Env:PAIR_TRADING_COINGECKO_DEMO_KEY -ErrorAction SilentlyContinue" in text


def test_pair_trading_summary_last_refresh_reflects_collector_and_digest_matches_stale_archive(isolated_cache):
    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    old_archive_day = now.date() - timedelta(days=8)
    collector_tick = now - timedelta(seconds=20)

    pt_root = cache.cache_root() / "pair_trading"
    (pt_root / "_collector").mkdir(parents=True, exist_ok=True)
    (pt_root / "_collector" / "heartbeat.json").write_text(
        json.dumps({
            "pid": 9001,
            "started_at": iso_z(now - timedelta(hours=1)),
            "last_tick": iso_z(collector_tick),
            "last_sweep": {"1m": iso_z(collector_tick)},
            "stopped_at": None,
        }),
        encoding="utf-8",
    )
    supply_archive.write_member(
        "curated-unlock-schedules",
        old_archive_day,
        "universe.json",
        b'{"format":1}\n',
        {},
        run_date=old_archive_day,
    )

    store = SupervisorStore()
    # A mock transport: the fixture sets a bot token, and a test never reaches api.telegram.org (20-12-26).
    notifier = TelegramNotifier(store, hysteresis_threshold=1,
                                transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"ok": True})))
    assert supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=now, notifier=notifier) is True

    client = TestClient(app)
    summary = client.get("/api/freshness/summary").json()
    pt_dom = summary["domains"]["pair_trading"]
    assert pt_dom["last_refresh_utc"] == iso_z(collector_tick)
    assert pt_dom["next_refresh_utc"] is None
    assert "pair_trading_supply_archive:source_stale" in pt_dom["alerts"]

    digest = notifier.build_digest_message(now_utc=now)
    assert "Pair Trading Daily Supply & Unlock Archive" in digest
    assert "source_stale" in digest


def _status(pt_root: Path, sid: str, *, ok_at: datetime | None, down_since: datetime | None = None, reason: str = ""):
    (pt_root / "_status").mkdir(parents=True, exist_ok=True)
    (pt_root / "_status" / f"{sid}.json").write_text(json.dumps({
        "last_success_at": iso_z(ok_at) if ok_at else None,
        "unavailable_since": iso_z(down_since) if down_since else None,
        "last_attempt_at": iso_z(ok_at or down_since), "reason": reason,
    }), encoding="utf-8")


def test_a_refused_news_feed_is_its_own_row_and_never_a_price_collector_fault(isolated_cache):
    """20-12-26, owner: the monitor read "Price & Conversion Collector: rate_limited" while every price source answered;
    the refused source was GDELT news. A source off by choice (`status-optimism`, pending) is no fault anywhere."""
    now = datetime(2026, 12, 20, 7, 20, tzinfo=timezone.utc)
    pt_root = cache.cache_root() / "pair_trading"
    (pt_root / "_collector").mkdir(parents=True, exist_ok=True)
    (pt_root / "_collector" / "heartbeat.json").write_text(json.dumps({
        "pid": 7, "started_at": iso_z(now - timedelta(hours=1)), "last_tick": iso_z(now - timedelta(seconds=20)),
        "last_sweep": {"1m": iso_z(now - timedelta(seconds=20))}, "stopped_at": None}), encoding="utf-8")
    _status(pt_root, "binance-spot", ok_at=now - timedelta(minutes=1))
    _status(pt_root, "kraken-spot", ok_at=now - timedelta(minutes=2))
    _status(pt_root, "rekt-news", ok_at=now - timedelta(minutes=5))
    _status(pt_root, "gdelt-crypto", ok_at=None, down_since=now - timedelta(days=11), reason="HTTP 429 rate limited")
    _status(pt_root, "status-optimism", ok_at=None, down_since=now - timedelta(days=11), reason="unavailable")
    assert pt_sources.load()["status-optimism"].approval["status"] != "approved"

    store = SupervisorStore()
    assert supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=now) is True
    col = store.get_dataset_state("pair_trading_collector")
    feeds = store.get_dataset_state("pair_trading_feeds")
    assert (col["status"], col["reason"]) == ("current", None)
    assert (feeds["status"], feeds["reason"]) == ("warning", "rate_limited")

    _status(pt_root, "gdelt-crypto", ok_at=now - timedelta(minutes=5))
    supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=now)
    feeds = store.get_dataset_state("pair_trading_feeds")
    assert (feeds["status"], feeds["reason"]) == ("current", None)    # the source off by choice keeps it no warning


@pytest.mark.parametrize("missed_days_ago, warns", [(14, False), (8, False), (3, True)])
def test_only_a_recently_missed_archive_day_is_a_fault(isolated_cache, missed_days_ago, warns):
    """20-12-26, owner: 29 Nov-6 Dec were never archived (before the daily task ran) and kept the archive on
    `archive_gap` for ever. An old gap stays recorded; only a day missed in the last week warns."""
    now = datetime(2026, 12, 20, 7, 20, tzinfo=timezone.utc)
    today = now.date()
    first = today - timedelta(days=20)
    for i in range(21):
        d = first + timedelta(days=i)
        if d == today or d == today - timedelta(days=missed_days_ago):
            continue
        supply_archive.write_member("curated-unlock-schedules", d, "universe.json", b'{"format":1}\n', {}, run_date=d)
    store = SupervisorStore()
    supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=now)
    arc = store.get_dataset_state("pair_trading_supply_archive")
    missed = (today - timedelta(days=missed_days_ago)).isoformat()
    assert missed in json.dumps(arc.get("permanent_gaps"))                 # still recorded either way
    assert (arc["status"], arc["reason"]) == (("warning", "archive_gap") if warns else ("current", None))


def test_watcher_review_needed_maps_to_archive_flagged_without_counts():
    """CR-P06-REASON (Q4 option a): the closed code only; counts stay in the status file and the log."""
    for raw in ("3 cited pages changed: review needed", "1 cited pages changed: review needed; 2 refused, 1 failed"):
        assert supervisor_adapters.sanitize_pair_trading_reason(raw) == "archive_flagged"
