"""WP1 Step 10: P1a web_evidence extra keys and signed funding mode (FR-10, FR-12)."""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

import pytest

from api.data.attention import store, web_evidence
from api.tests.network_guard import deny_network

DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 15, 7, 40, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_new_extra_keys_accept_finite_numbers_only():
    valid = {
        "base_oi": 1234.5,
        "scale": 1000.0,
        "buy_share": 0.55,
        "liquidity_usd": 250_000.0,
        "pools": 3,
        "buys": 100,
        "sells": 80,
        "pools_capped": False,
    }
    assert web_evidence.validate_extra(valid) == valid

    for bad in (
        {"base_oi": -1.0},
        {"base_oi": float("nan")},
        {"base_oi": float("inf")},
        {"base_oi": "10"},
        {"base_oi": True},
        {"scale": 0.0},
        {"scale": -10.0},
        {"buy_share": -0.01},
        {"buy_share": 1.01},
        {"liquidity_usd": -1.0},
        {"pools": -1},
        {"pools": True},
        {"buys": -1},
        {"sells": "5"},
        {"pools_capped": 1},
    ):
        with pytest.raises(ValueError):
            web_evidence.validate_extra(bad)


def test_forbidden_substring_rule_still_applies():
    for bad in ("author_id", "username", "pool_name", "raw_text"):
        with pytest.raises(ValueError):
            web_evidence.validate_extra({bad: 1})


def test_old_rows_serialise_byte_for_byte_as_before():
    row = web_evidence.EvidenceRow(DAY, 10.0, 1, 24.0, False, False, False, "m", NOW, False)
    d = row.to_json()
    assert "source" not in d and "extra" not in d


def test_commit_points_signed_stores_a_negative_value_only_when_signed(isolated_cache):
    n = web_evidence.commit_points(
        "funding_binance",
        "BTC",
        [(DAY, -0.00025, False, "binance-usdm", None)],
        now=NOW,
        method="binance-premium",
        signed=True,
    )
    assert n == 1
    assert store.read_points("funding_binance", "BTC") == [(DAY, -0.00025)]


def test_commit_points_unsigned_default_still_refuses_negative(isolated_cache):
    n = web_evidence.commit_points(
        "perp_oi_binance",
        "BTC",
        [(DAY, -5.0, False, "binance-usdm", None)],
        now=NOW,
        method="binance-oi",
    )
    assert n == 0
    assert store.read_points("perp_oi_binance", "BTC") == []


def test_negative_funding_value_is_restored_after_a_crash(isolated_cache, monkeypatch):
    # First call writes evidence row, then crashes before writing value parquet
    orig_write = web_evidence._write_value

    def crash(*a, **kw):
        raise OSError("disk hiccup")

    monkeypatch.setattr(web_evidence, "_write_value", crash)
    with pytest.raises(OSError):
        web_evidence.commit_point(
            "funding_hyperliquid", "BTC", DAY, -0.00015,
            now=NOW, method="hl-ctx", provider="hyperliquid-perp", signed=True,
        )
    assert DAY in web_evidence.read_rows("funding_hyperliquid", "BTC")
    assert store.read_points("funding_hyperliquid", "BTC") == []

    monkeypatch.setattr(web_evidence, "_write_value", orig_write)
    ok = web_evidence.commit_point(
        "funding_hyperliquid", "BTC", DAY, -0.00015,
        now=NOW, method="hl-ctx", provider="hyperliquid-perp", signed=True,
    )
    assert ok is True
    assert store.read_points("funding_hyperliquid", "BTC") == [(DAY, -0.00015)]


def test_a_never_zero_rule(isolated_cache):
    # positive=True stores refuse 0; signed=True stores 0
    assert web_evidence.commit_point(
        "perp_oi_binance", "BTC", DAY, 0.0, now=NOW, method="m", positive=True
    ) is False
    assert store.read_points("perp_oi_binance", "BTC") == []
    assert web_evidence.commit_point(
        "funding_binance", "BTC", DAY, 0.0, now=NOW, method="m", signed=True
    ) is True
    assert store.read_points("funding_binance", "BTC") == [(DAY, 0.0)]
