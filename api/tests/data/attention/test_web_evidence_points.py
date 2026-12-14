"""WP2 Step 15: EvidenceRow extensions, validate_extra, commit_point and batch commit_points (FR-10, P0-3.1a)."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from api.data.attention import store, web_evidence
from api.tests.network_guard import deny_network

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
DAY = date(2026, 12, 13)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_old_evidence_rows_serialise_byte_for_byte_as_before():
    row = web_evidence.EvidenceRow(DAY, 12.5, 4, 24.0, False, False, False, "m1", NOW, False)
    assert row.to_json() == {
        "date": "2026-12-13",
        "value": 12.5,
        "n": 4,
        "span_hours": 24.0,
        "capped": False,
        "pagecap": False,
        "spike": False,
        "method": "m1",
        "collected_at": "2026-12-14T12:00:00+00:00",
        "backfilled": False,
    }


def test_old_sidecar_files_load():
    raw = {
        "date": "2026-12-13",
        "value": 12.5,
        "n": 4,
        "span_hours": 24.0,
        "capped": False,
        "pagecap": False,
        "spike": False,
        "method": "m1",
        "collected_at": "2026-12-14T12:00:00+00:00",
        "backfilled": False,
    }
    row = web_evidence.EvidenceRow.from_json(raw)
    assert row.source == "" and row.extra == {}


def test_row_with_source_and_extra_round_trips():
    extra = {"window_end_utc": "2026-12-13T23:59:59+00:00", "counted": True, "voice_sketch": ["0" * 16]}
    row = web_evidence.EvidenceRow(
        DAY, 10.0, 1, 0.0, False, False, False, "m2", NOW, False,
        source="binance-spot:USDT", extra=extra,
    )
    js = row.to_json()
    assert js["source"] == "binance-spot:USDT" and js["extra"] == extra
    back = web_evidence.EvidenceRow.from_json(js)
    assert back == row


@pytest.mark.parametrize("bad_key", ["author", "user", "username", "author_name", "user_name", "text", "raw_text"])
def test_extra_rejects_author_user_name_text_keys(bad_key):
    with pytest.raises(ValueError):
        web_evidence.validate_extra({bad_key: "x"})


def test_extra_accepts_only_the_allowed_keys():
    valid = {
        "window_end_utc": "2026-12-13T23:59:59+00:00",
        "counted": True,
        "voice_sketch": [f"{i:016x}" for i in range(16)],
        "provider": "binance-spot:USDT",
    }
    assert web_evidence.validate_extra(valid) == valid
    with pytest.raises(ValueError):
        web_evidence.validate_extra({"unknown_key": 1})
    with pytest.raises(ValueError):
        web_evidence.validate_extra({"voice_sketch": [f"{i:016x}" for i in range(17)]})
    with pytest.raises(ValueError):
        web_evidence.validate_extra({"voice_sketch": ["not-hex"]})
    with pytest.raises(ValueError):
        web_evidence.validate_extra({"counted": "yes"})
    with pytest.raises(ValueError):
        web_evidence.validate_extra({"provider": "x" * 41})


def test_commit_point_writes_evidence_before_value(isolated_cache, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("disk crash")

    with monkeypatch.context() as m:
        m.setattr(web_evidence, "_write_value", boom)
        with pytest.raises(RuntimeError, match="disk crash"):
            web_evidence.commit_point("ev_src", "BTC", DAY, 42.0, now=NOW, method="m1")
    assert DAY in web_evidence.read_rows("ev_src", "BTC")
    assert store.read_points("ev_src", "BTC") == []

    assert web_evidence.commit_point("ev_src", "BTC", DAY, 99.0, now=NOW, method="m1")
    assert store.read_points("ev_src", "BTC") == [(DAY, 42.0)]


def test_commit_point_first_write_wins(isolated_cache):
    assert web_evidence.commit_point("ev_src", "BTC", DAY, 10.0, now=NOW, method="m1")
    assert not web_evidence.commit_point("ev_src", "BTC", DAY, 99.0, now=NOW, method="m1")
    assert store.read_points("ev_src", "BTC") == [(DAY, 10.0)]
    assert web_evidence.read_rows("ev_src", "BTC")[DAY].value == 10.0


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1.0, True, False, "10"])
def test_commit_point_refuses_non_finite_negative_or_bool(isolated_cache, bad):
    assert not web_evidence.commit_point("ev_src", "BTC", DAY, bad, now=NOW, method="m1")
    assert web_evidence.read_rows("ev_src", "BTC") == {}
    assert store.read_points("ev_src", "BTC") == []


def test_commit_point_positive_flag_refuses_zero_for_closes(isolated_cache):
    assert not web_evidence.commit_point("close_1d", "BTC", DAY, 0.0, now=NOW, method="m1", positive=True)
    assert web_evidence.commit_point("ev_src", "BTC", DAY, 0.0, now=NOW, method="m1", positive=False)
    assert web_evidence.commit_point("close_1d", "BTC", DAY, 100.5, now=NOW, method="m1", positive=True)


def test_commit_point_flags_backfilled_and_stores_method_and_collected_at(isolated_cache):
    assert web_evidence.commit_point(
        "close_1d", "BTC", DAY, 50000.0, now=NOW, method="close_v1",
        backfilled=True, provider="binance-spot:USDT", positive=True,
    )
    row = web_evidence.read_rows("close_1d", "BTC")[DAY]
    assert row.backfilled is True and row.method == "close_v1"
    assert row.collected_at == NOW and row.source == "binance-spot:USDT"


def test_commit_point_row_defaults_for_non_density_rows(isolated_cache):
    assert web_evidence.commit_point("ev_src", "BTC", DAY, 7.0, now=NOW, method="m1")
    row = web_evidence.read_rows("ev_src", "BTC")[DAY]
    assert row.n == 1 and type(row.n) is int
    assert row.span_hours == 0.0 and type(row.span_hours) is float
    assert row.capped is False and type(row.capped) is bool
    assert row.pagecap is False and type(row.pagecap) is bool
    assert row.spike is False and type(row.spike) is bool


def test_commit_points_batch_writes_sidecar_and_series_once_per_coin(isolated_cache, monkeypatch):
    json_calls = 0
    series_calls = 0
    real_json = web_evidence.cache._atomic_write_json
    real_series = store.write_series

    def spy_json(*args, **kwargs):
        nonlocal json_calls
        json_calls += 1
        return real_json(*args, **kwargs)

    def spy_series(*args, **kwargs):
        nonlocal series_calls
        series_calls += 1
        return real_series(*args, **kwargs)

    monkeypatch.setattr(web_evidence.cache, "_atomic_write_json", spy_json)
    monkeypatch.setattr(store, "write_series", spy_series)

    rows = [(DAY - timedelta(days=i), 100.0 + i, True, "binance-spot:USDT", None) for i in range(120)]
    written = web_evidence.commit_points("close_1d", "BTC", rows, now=NOW, method="close_v1", positive=True)
    assert written == 120
    assert json_calls == 1 and series_calls == 1


def test_commit_points_batch_matches_single_commits(isolated_cache):
    rows = [(DAY - timedelta(days=i), 50.0 + i, i > 0, "binance-spot:USDT", None) for i in range(5)]
    n1 = web_evidence.commit_points("close_1d", "AAA", rows, now=NOW, method="m1", positive=True)
    n2 = sum(
        web_evidence.commit_point("close_1d", "BBB", d, v, now=NOW, method="m1", backfilled=bf, provider=p,
                                  extra=ex, positive=True)
        for d, v, bf, p, ex in rows
    )
    assert n1 == n2 == 5
    assert store.read_points("close_1d", "AAA") == store.read_points("close_1d", "BBB")
    ra = web_evidence.read_rows("close_1d", "AAA")
    rb = web_evidence.read_rows("close_1d", "BBB")
    assert ra == rb


def test_commit_points_seed_of_120_days_for_100_coins_is_one_write_per_coin(isolated_cache, monkeypatch):
    json_calls = 0
    series_calls = 0
    real_json = web_evidence.cache._atomic_write_json
    real_series = store.write_series

    def spy_json(*args, **kwargs):
        nonlocal json_calls
        json_calls += 1
        return real_json(*args, **kwargs)

    def spy_series(*args, **kwargs):
        nonlocal series_calls
        series_calls += 1
        return real_series(*args, **kwargs)

    monkeypatch.setattr(web_evidence.cache, "_atomic_write_json", spy_json)
    monkeypatch.setattr(store, "write_series", spy_series)

    rows = [(DAY - timedelta(days=i), 10.0 + i, True, "binance-spot:USDT", None) for i in range(120)]
    for idx in range(100):
        sym = f"C{idx:03d}"
        assert web_evidence.commit_points("close_1d", sym, rows, now=NOW, method="close_v1", positive=True) == 120
    assert json_calls == 100 and series_calls == 100


def test_no_first_seen_name_anywhere():
    text = Path(web_evidence.__file__).read_text(encoding="utf-8")
    assert "first_seen" not in text


def test_window_end_and_counted_live_in_extra(isolated_cache):
    ok = web_evidence.commit_point(
        "close_1d",
        "AAA",
        DAY,
        10.0,
        now=NOW,
        method="m",
        extra={"window_end_utc": "2026-12-14T06:40:00+00:00", "counted": True},
    )
    assert ok == 1
    rows = web_evidence.read_rows("close_1d", "AAA")
    assert rows[DAY].extra == {"window_end_utc": "2026-12-14T06:40:00+00:00", "counted": True}

    with pytest.raises(ValueError):
        web_evidence.commit_point(
            "close_1d",
            "AAA",
            DAY - timedelta(days=1),
            10.0,
            now=NOW,
            method="m",
            extra={"window_end_utc": "2026-12-14T06:40:00", "counted": True},
        )

    with pytest.raises(ValueError):
        web_evidence.commit_point(
            "close_1d",
            "AAA",
            DAY - timedelta(days=2),
            10.0,
            now=NOW,
            method="m",
            extra={"window_end_utc": "2026-12-14T06:40:00+01:00", "counted": True},
        )
