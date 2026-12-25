"""Step R R1: the audit on the feeds that send their full history (A19 for FRED, A20 for LSE, the challenge page).

No network: FRED's fetch and LSE's transport are fakes; every write goes to `isolated_cache`.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
import pytest

from api.data import cache, fred_adapter, lse_adapter
from api.data.reliability import audit
from api.data.supervisor_store import SupervisorStore

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
LSE_NOW = pd.Timestamp("2026-10-01T15:00:00Z")
FRED_NOW = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)


# ------------------------------------------------------------------ FRED (A19, soft-403 through the parser)


def _csv(values, start="2026-07-25") -> str:
    dates = pd.date_range(start, periods=len(values), freq="7D")
    lines = ["observation_date,WALCL"] + [f"{d.date()},{v}" for d, v in zip(dates, values)]
    return "\n".join(lines) + "\n"


@pytest.fixture
def fred(isolated_cache, monkeypatch):
    calls: list[str] = []
    body = {"text": _csv(np.linspace(6_600_000, 6_700_000, 16))}

    def fake_fetch(client, series_id):
        calls.append(series_id)
        return body["text"]

    monkeypatch.setattr(fred_adapter, "_fetch_csv_with_backoff", fake_fetch)
    return calls, body


def _age(series_id: str, seconds: float) -> None:
    path = cache.liquidity_series_path(series_id)
    then = time.time() - seconds
    os.utime(path, (then, then))


def test_fred_refused_newest_value_is_stale_byte_identical_and_retried(fred):
    calls, body = fred
    store = SupervisorStore()
    assert fred_adapter.fetch_series("WALCL", store=store, now_utc=FRED_NOW).status == "ok"
    _age("WALCL", 2 * 86400)
    path = cache.liquidity_series_path("WALCL")
    before = path.read_bytes()

    body["text"] = _csv(list(np.linspace(6_600_000, 6_700_000, 16)) + [-1])
    r = fred_adapter.fetch_series("WALCL", store=store, now_utc=FRED_NOW)
    assert r.status == "stale" and path.read_bytes() == before
    r = fred_adapter.fetch_series("WALCL", store=store, now_utc=FRED_NOW)
    assert len(calls) == 3, "the next run asks FRED again"
    assert r.status == "stale"


def test_fred_malformed_old_value_keeps_the_stored_one(fred):
    calls, body = fred
    store = SupervisorStore()
    fred_adapter.fetch_series("WALCL", store=store, now_utc=FRED_NOW)
    _age("WALCL", 2 * 86400)
    stored = cache.read_liquidity_series("WALCL")
    values = list(np.linspace(6_600_000, 6_700_000, 16)) + [6_710_000]
    values[3] = -42
    body["text"] = _csv(values)
    r = fred_adapter.fetch_series("WALCL", store=store, now_utc=FRED_NOW)
    assert r.status == "ok" and len(r.df) == 17
    written = cache.read_liquidity_series("WALCL")
    assert written["value"].iloc[3] == stored["value"].iloc[3]
    assert written["value"].iloc[-1] == 6_710_000


def test_fred_challenge_page_is_kept_once_and_the_file_stays(fred):
    calls, body = fred
    store = SupervisorStore()
    fred_adapter.fetch_series("WALCL", store=store, now_utc=FRED_NOW)
    _age("WALCL", 2 * 86400)
    before = cache.liquidity_series_path("WALCL").read_bytes()
    body["text"] = "<!DOCTYPE html><html><head><title>Just a moment...</title></head></html>"
    with audit.audit_run(store, "fred_liquidity", FRED_NOW):
        r = fred_adapter.fetch_series("WALCL", store=store, now_utc=FRED_NOW)
    assert r.status == "stale"
    assert cache.liquidity_series_path("WALCL").read_bytes() == before
    (entry,) = store.list_quarantine_entries("fred_liquidity")
    assert entry["reason"] == "soft-403"


# ------------------------------------------------------------------ LSE (A20)


@pytest.fixture
def lse(isolated_cache, monkeypatch):
    monkeypatch.setenv("LSE_API_KEY", "LSE_TEST_SENTINEL_KEY_0123456789")
    rows = json.loads((FIXTURES / "lse_candles_synthetic.json").read_text())
    state = {"rows": rows, "requests": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        state["requests"] += 1
        return httpx.Response(200, json=state["rows"])

    return state, httpx.MockTransport(handler)


def _later(hours: int) -> pd.Timestamp:
    return LSE_NOW + pd.Timedelta(hours=hours)


def test_lse_row_without_volume_old_keeps_the_history_readable(lse):
    state, transport = lse
    first = lse_adapter.fetch_equity_ohlcv("SYNTH", "1d", transport=transport, now=LSE_NOW)
    n = len(first.df)
    rows = [dict(r) for r in state["rows"]]
    rows[10]["volume"] = None
    state["rows"] = rows
    r = lse_adapter.fetch_equity_ohlcv("SYNTH", "1d", transport=transport, now=_later(7))
    assert r.status == "ok"
    stored, _ = lse_adapter.read_cache_pair("SYNTH", "1d")
    assert stored is not None and len(stored) == n
    assert stored["volume"].notna().all()


def test_lse_newest_row_without_volume_refuses_the_batch_and_keeps_the_stored_file(lse):
    state, transport = lse
    lse_adapter.fetch_equity_ohlcv("SYNTH", "1d", transport=transport, now=LSE_NOW)
    stored_before, _ = lse_adapter.read_cache_pair("SYNTH", "1d")
    rows = [dict(r) for r in state["rows"]]
    rows[-1]["volume"] = None
    state["rows"] = rows
    r = lse_adapter.fetch_equity_ohlcv("SYNTH", "1d", transport=transport, now=_later(7))
    assert r.reason == "bad-payload"
    stored_after, _ = lse_adapter.read_cache_pair("SYNTH", "1d")
    assert stored_after is not None and len(stored_after) == len(stored_before)
