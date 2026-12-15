"""WP8 Step 74: refresh_attention close_archive runner tests (AC-13)."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from api.data.attention import close_archive
from api.scripts import refresh_attention
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_close_archive_step_prints_one_fixed_token_line(isolated_cache, monkeypatch, capsys):
    monkeypatch.setattr(
        close_archive,
        "archive_day",
        lambda today, symbols=None, now=None, **kw: {
            "written": 3,
            "tiers": {"ohlcv": 2, "pair_bars": 1, "fetch": 0},
            "missing": ["ZZZ"],
            "notes": [],
        },
    )
    monkeypatch.setattr(
        close_archive,
        "coverage_report",
        lambda day, horizons=(3, 7, 14, 30), **kw: {
            "horizons": {3: {"covered": 9, "total": 10}},
            "live_share": 1.0,
            "missing_symbols": ["ZZZ"],
            "tiers": {},
        },
    )
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as client:
        rc = refresh_attention.main(["--sources", "close_archive"], client=client, today=TODAY, sleep=lambda _: None)
    assert rc == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 1
    assert out[0] == "close_archive: written 3 rows, tiers ohlcv=2 pair=1 fetch=0, missing=1, coverage h3=90%"


def test_a_failing_tier_never_changes_the_exit_code(isolated_cache, monkeypatch, capsys):
    def boom(*a, **kw):
        raise RuntimeError("tier exploded")

    monkeypatch.setattr(close_archive, "archive_day", boom)
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as client:
        rc = refresh_attention.main(["--sources", "close_archive"], client=client, today=TODAY, sleep=lambda _: None)
    assert rc == 0
    out = capsys.readouterr().out
    assert "close_archive: unavailable error RuntimeError" in out


def test_dry_run_line(isolated_cache, capsys):
    rc = refresh_attention.main(["--dry-run", "--sources", "close_archive"], today=TODAY, sleep=lambda _: None)
    assert rc == 0
    assert "close_archive: dry run, nothing fetched or written" in capsys.readouterr().out


def test_unknown_source_name_still_refused(isolated_cache, capsys):
    rc = refresh_attention.main(["--sources", "does_not_exist"], today=TODAY, sleep=lambda _: None)
    assert rc == 1
    assert "unknown source" in capsys.readouterr().err


def test_close_archive_runner_passes_coin_ids_and_universe_counts(isolated_cache, monkeypatch):
    from api.data.attention import universe_store

    universe_store.write_snapshot(
        TODAY.isoformat(),
        [
            {"id": "bitcoin", "symbol": "btc", "name": "Bitcoin"},
            {"id": "solana", "symbol": "sol", "name": "Solana"},
            {"id": "dup-one", "symbol": "dup", "name": "Dup One"},
            {"id": "dup-two", "symbol": "dup", "name": "Dup Two"},
        ],
    )
    captured: dict = {}

    def spy_archive(today, symbols=None, now=None, **kw):
        captured.update(kw)
        return {"written": 0, "tiers": {"ohlcv": 0, "pair_bars": 0, "fetch": 0}, "missing": [], "notes": []}

    monkeypatch.setattr(close_archive, "archive_day", spy_archive)
    monkeypatch.setattr(
        close_archive,
        "coverage_report",
        lambda day, horizons=(3, 7, 14, 30), **kw: {"horizons": {3: {"covered": 0, "total": 0}}},
    )
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))) as client:
        rc = refresh_attention.main(["--sources", "close_archive"], client=client, today=TODAY, sleep=lambda _: None)
    assert rc == 0
    assert captured["coin_ids"]["BTC"] == "bitcoin"
    assert captured["coin_ids"]["SOL"] == "solana"
    assert "DUP" not in captured["coin_ids"]
    assert captured["universe_counts"]["SOL"] == 1
    assert captured["universe_counts"]["DUP"] == 2
