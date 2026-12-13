"""Tests for the daily pass record, key registry, and sweeps storage (AC-A1)."""
from __future__ import annotations

import json

import pytest

from api.data import cache
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_record as rec_mod
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)


def _sample_record(day: str = "2026-12-08", outcome: str = "ran", **kw) -> dict:
    base = {
        "day": day,
        "started_at": f"{day}T07:50:00Z",
        "ended_at": f"{day}T07:51:00Z",
        "outcome": outcome,
        "ledger_day": day,
        "ledger_stale": False,
        "attempt": 1,
        "counts": rec_mod.derive_counts([]),
        "skip_counts": {},
        "candidates": [],
        "stops": [],
        "error": None,
    }
    base.update(kw)
    return base


def test_record_schema_and_history_cap():
    for i in range(35):
        day = f"2026-11-{(i % 28) + 1:02d}"
        rec_mod.write_record(_sample_record(day=day, attempt=(i % 2) + 1))
    doc = rec_mod.read_record()
    assert doc["schema"] == 1
    assert doc["last"]["day"] == "2026-11-07"
    assert len(doc["history"]) == rec_mod.HISTORY_CAP == 30
    assert doc["history"][-1] == doc["last"]
    assert "sweeps" in doc


def test_counts_are_derived_from_entries():
    candidates = [
        {"symbol": "AAA", "stage": "coin", "outcome": "coin:sent", "skip_key": None, "detail": ""},
        {"symbol": "BBB", "stage": "coin", "outcome": "coin:queued_quiet", "skip_key": None, "detail": ""},
        {"symbol": "CCC", "stage": "coin", "outcome": "coin:not_due", "skip_key": None, "detail": ""},
        {"symbol": "DDD", "stage": "coin", "outcome": "coin:held_trends", "skip_key": "coin:held_trends", "detail": ""},
        {"symbol": "EEE", "stage": "coin", "outcome": "coin:invalid", "skip_key": "coin:invalid", "detail": "V1"},
        {"symbol": "FFF", "stage": "coin", "outcome": "skipped", "skip_key": "coin:already_placed", "detail": ""},
    ]
    counts = rec_mod.derive_counts(candidates)
    assert counts == {
        "checked": 6,
        "created": 5,
        "sent": 1,
        "queued": 2,
        "held": 1,
        "invalid": 1,
    }


@pytest.mark.parametrize("outcome", [
    "ran",
    "mode_off",
    "paused",
    "no_provider",
    "ledger_not_ready",
    "ledger_stale",
    "error",
])
def test_every_outcome_value_is_representable(outcome):
    rec = _sample_record(outcome=outcome)
    rec_mod.write_record(rec)
    doc = rec_mod.read_record()
    assert doc["last"]["outcome"] == outcome


def test_record_tolerates_extra_fields_on_read():
    path = rec_mod.record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = {
        "schema": 1,
        "extra_top": "ignored",
        "last": {**_sample_record(), "future_field": 123},
        "history": [{**_sample_record(), "another_extra": True}],
        "sweeps": {"day": "2026-12-08", "entries": [], "extra_sweep": "ok"},
    }
    path.write_text(json.dumps(raw), encoding="utf-8")
    doc = rec_mod.read_record()
    assert doc["schema"] == 1
    assert doc["last"]["day"] == "2026-12-08"
    assert len(doc["history"]) == 1


def test_record_write_is_atomic_and_survives_unreadable_file(monkeypatch):
    path = rec_mod.record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not valid json", encoding="utf-8")
    assert rec_mod.read_record()["last"] is None

    calls = []
    orig = cache._atomic_write_json

    def spy(obj, p):
        calls.append(p)
        return orig(obj, p)

    monkeypatch.setattr(cache, "_atomic_write_json", spy)
    rec_mod.write_record(_sample_record(day="2026-12-09"))
    assert calls == [path]
    assert rec_mod.read_record()["last"]["day"] == "2026-12-09"


def test_unknown_key_is_rejected_by_registry():
    assert not rec_mod.K.is_valid("coin:totally_made_up")
    assert not rec_mod.K.is_valid("")
    with pytest.raises(ValueError):
        rec_mod.K.require("coin:totally_made_up")


def test_sweeps_list_is_capped_at_50_and_resets_on_a_new_day():
    entries = [{"at": f"2026-12-08T08:{i:02d}:00Z", "key": "deliver:new", "id": f"r{i}", "detail": ""} for i in range(60)]
    rec_mod.append_sweeps("2026-12-08", entries)
    doc = rec_mod.read_record()
    assert doc["sweeps"]["day"] == "2026-12-08"
    assert len(doc["sweeps"]["entries"]) == 50
    assert doc["sweeps"]["entries"][0]["id"] == "r10"
    assert doc["sweeps"]["entries"][-1]["id"] == "r59"

    # Empty append does not write
    rec_mod.append_sweeps("2026-12-09", [])
    assert rec_mod.read_record()["sweeps"]["day"] == "2026-12-08"

    # New day resets the list
    rec_mod.append_sweeps("2026-12-09", [{"at": "2026-12-09T08:00:00Z", "key": "deliver:new", "id": "n1", "detail": ""}])
    doc2 = rec_mod.read_record()
    assert doc2["sweeps"]["day"] == "2026-12-09"
    assert [e["id"] for e in doc2["sweeps"]["entries"]] == ["n1"]


def test_sweeps_are_written_through_the_same_atomic_path(monkeypatch):
    calls = []
    orig = cache._atomic_write_json

    def spy(obj, p):
        calls.append(p)
        return orig(obj, p)

    monkeypatch.setattr(cache, "_atomic_write_json", spy)
    rec_mod.append_sweeps("2026-12-08", [{"at": "2026-12-08T08:00:00Z", "key": "sweep:expired", "id": "e1", "detail": ""}])
    assert calls == [rec_mod.record_path()]


def test_run_error_builder_never_raises():
    assert rec_mod.K.run_error(ValueError("boom")) == "run:error:ValueError"
    assert rec_mod.K.run_error("RuntimeError") == "run:error:RuntimeError"
    assert rec_mod.K.run_error("bad!@#name-123") == "run:error:badname123"
    assert rec_mod.K.run_error("!!!---") == "run:error:Exception"
    assert rec_mod.K.run_error("") == "run:error:Exception"
    assert rec_mod.K.run_error(None) == "run:error:Exception"
    long_name = "A" * 100
    assert rec_mod.K.run_error(long_name) == f"run:error:{'A' * 60}"
    assert rec_mod.K.is_valid(rec_mod.K.run_error(KeyError("x")))


def test_record_write_creates_a_missing_state_folder():
    state_dir = ov.state_dir()
    assert not state_dir.exists()
    rec_mod.write_record(_sample_record())
    assert rec_mod.record_path().is_file()


def test_stuck_keys_are_declared_in_the_registry():
    expected = {
        "coin:blocking_held",
        "coin:blocking_needs_naming",
        "coin:blocking_failed",
        "coin:expired_twice",
    }
    assert set(rec_mod.STUCK_KEYS) == expected
    for key in rec_mod.STUCK_KEYS:
        assert rec_mod.K.is_valid(key)

