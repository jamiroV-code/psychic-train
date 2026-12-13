"""Tests for venue status file contract, atomic writer, staleness, and reason builder (WP6 step 51, AC-A10, OT-10)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from api.data import cache
from api.data.attention import venue_status as vs
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


NOW = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)


def _entry(*, written=0, ok=0, skipped=0, fact=0, failed=0, attempted=0, stopped=False, stop_cause=None, samples=None):
    return {
        "written": written,
        "ok": ok,
        "skipped": skipped,
        "fact": fact,
        "failed": failed,
        "attempted": attempted,
        "stopped": stopped,
        "stop_cause": stop_cause,
        "samples": samples or [],
    }


def test_status_file_lists_written_ok_skipped_fact_failed_per_venue():
    vs.write_status(
        {"binance": _entry(written=100, ok=1, skipped=2, fact=3, failed=0, attempted=4)},
        now=NOW,
    )
    doc = vs.read_status()
    assert doc["schema"] == 1
    b = doc["venues"]["binance"]
    for k in ("written", "ok", "skipped", "fact", "failed", "attempted", "stopped", "samples"):
        assert k in b
    assert (b["written"], b["ok"], b["skipped"], b["fact"], b["failed"]) == (100, 1, 2, 3, 0)


def test_up_to_five_sample_errors_with_coin_and_reason():
    samples = [{"coin": f"C{i}", "reason": "fetch-failed: HTTPStatusError HTTP 503"} for i in range(9)]
    vs.write_status({"kraken": _entry(failed=9, attempted=9, samples=samples)}, now=NOW)
    got = vs.read_status()["venues"]["kraken"]["samples"]
    assert len(got) == 5
    assert all(set(s) == {"coin", "reason"} for s in got)


def test_samples_are_redacted():
    samples = [{"coin": "BTC", "reason": "https://secret.example/key?token=abc12345678901234567890"}]
    vs.write_status({"binance": _entry(failed=1, attempted=1, samples=samples)}, now=NOW)
    got = vs.read_status()["venues"]["binance"]["samples"][0]["reason"]
    assert "secret.example" not in got and "abc1234567890" not in got


def test_reason_names_each_failing_venue_with_count():
    venues = {
        "binance": _entry(ok=5, failed=1, attempted=6),
        "kraken": _entry(ok=3, failed=2, attempted=5),
        "coinbase": _entry(ok=5, failed=0, attempted=5),
    }
    reason = vs.build_reason(venues)
    assert reason == "binance: 1 coin, kraken: 2 coins"
    assert "coinbase" not in reason

    prefixed = vs.build_reason(venues, prefix="network_error")
    assert prefixed == "network_error (binance: 1 coin, kraken: 2 coins)"


def test_file_is_written_atomically_to_attention_status(monkeypatch):
    calls = []
    orig = cache._atomic_write_json

    def spy(obj, path):
        calls.append(path)
        return orig(obj, path)

    monkeypatch.setattr(cache, "_atomic_write_json", spy)
    vs.write_status({"binance": _entry(ok=1, attempted=1)}, now=NOW)
    assert calls == [vs.status_path()]
    assert calls[0].parent.name == "_status"
    assert calls[0].parent.parent.name == "attention"


def test_stale_file_over_36_hours_is_reported_stale():
    vs.write_status({"binance": _entry(ok=1, attempted=1)}, now=NOW)
    doc = vs.read_status()
    assert not vs.is_stale(doc, NOW + timedelta(hours=36))
    assert vs.is_stale(doc, NOW + timedelta(hours=36, seconds=1))


def test_schema_field_and_extra_fields_tolerated():
    p = vs.status_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "schema": 1,
        "written_at": "2026-12-08T08:00:00Z",
        "extra_root": "ignored",
        "venues": {"binance": {"written": 0, "ok": 1, "skipped": 0, "fact": 0, "failed": 0,
                               "attempted": 1, "stopped": False, "samples": [], "future": 99}},
    }), encoding="utf-8")
    doc = vs.read_status()
    assert doc is not None and doc["schema"] == 1 and doc["venues"]["binance"]["ok"] == 1


def test_venue_wide_failure_means_every_attempted_coin_failed():
    assert vs.VENUE_WIDE_MIN_ATTEMPTED == 2
    assert vs.is_venue_wide(_entry(failed=2, attempted=2))
    assert not vs.is_venue_wide(_entry(ok=1, failed=2, attempted=3))
    # Skipped/remembered coins do not count in attempted
    assert vs.is_venue_wide(_entry(skipped=10, failed=2, attempted=2))


def test_a_venue_stopped_for_the_run_is_venue_wide():
    assert vs.is_venue_wide(_entry(failed=1, attempted=1, stopped=True, stop_cause="rate limited"))
    assert vs.is_venue_wide(_entry(failed=1, attempted=1, stopped=True, stop_cause="blocked"))
    assert vs.is_venue_wide(_entry(failed=3, attempted=3, stopped=True, stop_cause="network errors"))


def test_one_attempted_coin_failing_is_not_venue_wide():
    assert not vs.is_venue_wide(_entry(failed=1, attempted=1, stopped=False))
    assert vs.is_venue_wide(_entry(failed=2, attempted=2, stopped=False))


def test_status_writer_creates_a_missing_status_folder():
    assert not vs.status_dir().exists()
    vs.write_status({"binance": _entry(ok=1, attempted=1)}, now=NOW)
    assert vs.status_path().is_file()


def test_reason_for_a_venue_wide_failure_names_venue_count_and_cause():
    venues = {
        "kraken": _entry(failed=1, attempted=1, stopped=True, stop_cause="rate limited"),
        "binance": _entry(failed=1, attempted=3, ok=2, stopped=False),
    }
    reason = vs.build_reason(venues)
    assert "kraken: 1 coin, rate limited" in reason
    assert "binance: 1 coin" in reason
