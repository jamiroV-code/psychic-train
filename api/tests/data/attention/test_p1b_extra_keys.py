"""WP1 step 12: P1b voice extra keys in web_evidence.validate_extra (FR-10, FR-2)."""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timezone

import pytest

from api.data.attention import registry, web_evidence
from api.tests.network_guard import deny_network
from api.tests.p1b_support import p1b_env  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")

NEW_KEYS = ("voices", "top3_share", "mentions", "listed", "reached", "views", "reactions")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_new_extra_keys_accept_the_right_values_only():
    good = {
        "voices": 10,
        "top3_share": 0.35,
        "mentions": 18,
        "listed": 37,
        "reached": 35,
        "views": 12000,
        "reactions": 450,
    }
    out = web_evidence.validate_extra(good)
    assert out == good

    for bad in (
        {"voices": -1},
        {"voices": True},
        {"voices": 1.5},
        {"mentions": -1},
        {"views": "100"},
        {"reactions": -5},
        {"top3_share": -0.01},
        {"top3_share": 1.01},
        {"top3_share": float("nan")},
        {"top3_share": float("inf")},
        {"listed": 0},
        {"listed": -1},
        {"reached": -1},
        {"listed": 10, "reached": 11},
    ):
        with pytest.raises(ValueError):
            web_evidence.validate_extra(bad)


@pytest.mark.parametrize("key", NEW_KEYS, ids=list(NEW_KEYS))
def test_new_keys_pass_the_forbidden_substring_rule(key):
    for sub in ("author", "user", "name", "text"):
        assert sub not in key.lower()


def test_voice_sketch_still_validates_beside_the_new_keys():
    sketch = [f"{i:016x}" for i in range(16)]
    out = web_evidence.validate_extra({"voices": 16, "mentions": 20, "voice_sketch": sketch})
    assert out["voice_sketch"] == sketch


def test_old_rows_serialise_byte_for_byte_as_before():
    row = web_evidence.EvidenceRow(
        date(2026, 12, 14),
        42.0,
        1,
        0.0,
        False,
        False,
        False,
        "test-method",
        datetime(2026, 12, 15, 0, 30, tzinfo=timezone.utc),
        False,
        source="binance",
        extra={"base_oi": 100.0, "scale": 1.0},
    )
    d1 = json.dumps(row.to_json(), sort_keys=True)
    rt = web_evidence.EvidenceRow.from_json(json.loads(d1))
    assert json.dumps(rt.to_json(), sort_keys=True) == d1


def test_commit_points_writes_a_voice_row_with_all_extras_and_the_strict_reader_returns_it():
    day = date(2026, 12, 14)
    now = datetime(2026, 12, 15, 0, 30, tzinfo=timezone.utc)
    extra = {
        "voices": 10,
        "top3_share": 0.3,
        "mentions": 12,
        "listed": 37,
        "reached": 35,
        "views": 5000,
        "reactions": 200,
        "voice_sketch": [f"{i:016x}" for i in range(10)],
    }
    n = web_evidence.commit_points(
        "telegram_channels",
        "BTC",
        [(day, 7.0, False, "telegram", extra)],
        now=now,
        method="tg-preview-1d",
        positive=True,
    )
    assert n == 1
    series = registry.read_series("telegram_channels", "BTC", date(2026, 12, 15), min_days=1)
    assert series.state == "ok"
    assert series.points == [(day, 7.0)]
    ev = web_evidence.read_rows("telegram_channels", "BTC")[day]
    assert ev.extra["voices"] == 10
    assert ev.extra["reached"] == 35
    assert math.isclose(ev.extra["top3_share"], 0.3)
