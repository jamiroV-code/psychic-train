"""Step 5: owner-run `backfill_oi_archive.py` script tests (C-5)."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from api.data.attention import universe_store
from api.data.perp.sources.binance_bulk import METRICS_COLUMNS
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _seed_universe(isolated_cache, symbols: list[str], day: date) -> None:
    rows = [{"id": f"coin-{i}", "symbol": s, "rank": i + 1} for i, s in enumerate(symbols)]
    universe_store.write_snapshot(day.isoformat(), rows)


def _seed_binance_markets(isolated_cache, day: date, perp_symbols: list[str]) -> None:
    mdir = isolated_cache / "attention" / "markets" / "binance"
    mdir.mkdir(parents=True, exist_ok=True)
    doc = {
        "venue": "binance",
        "as_of": day.isoformat(),
        "status": "ok",
        "markets": [{"symbol": s, "kind": "perp", "volume_24h": 1_000_000.0} for s in perp_symbols],
    }
    (mdir / f"{day.isoformat()}.json").write_text(json.dumps(doc), encoding="utf-8")


def _metrics_zip(member: str, market: str, day: date) -> bytes:
    buf = io.StringIO()
    buf.write(",".join(METRICS_COLUMNS) + "\n")
    start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    for i in range(205):
        ts = start + timedelta(minutes=5 * i)
        buf.write(f"{ts.strftime('%Y-%m-%d %H:%M:%S')},{market},100.0,5000000.0,1.0,1.0,1.0,1.0\n")
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(member, buf.getvalue().encode("utf-8"))
    return zbuf.getvalue()


def test_dry_run_prints_plan_and_makes_zero_requests(isolated_cache, tmp_path, monkeypatch, capsys):
    from api.scripts import backfill_oi_archive

    today = date(2026, 12, 5)
    _seed_universe(isolated_cache, ["BTC", "PEPE"], today)
    _seed_binance_markets(isolated_cache, today, ["BTC", "1000PEPE"])
    approve_rows(tmp_path, monkeypatch, [])
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(200, content=b"")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        code = backfill_oi_archive.main(
            ["--symbols", "BTC,PEPE", "--days", "10", "--dry-run"],
            client=client,
            today=today,
        )

    assert code == 0
    assert seen == []
    out = capsys.readouterr().out
    assert "coin=BTC status=dry-run" in out
    assert "coin=PEPE status=dry-run" in out
    assert "total: coins=2" in out


def test_missing_universe_snapshot_refuses_with_nonzero_exit(isolated_cache, tmp_path, monkeypatch, capsys):
    from api.scripts import backfill_oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(200, content=b"")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        code = backfill_oi_archive.main(
            ["--symbols", "BTC", "--days", "5"],
            client=client,
            today=date(2026, 12, 5),
        )

    assert code == 2
    assert seen == []
    out = capsys.readouterr().out
    assert "stopped=no-universe" in out


def test_live_run_prints_fixed_tokens_and_returns_zero(isolated_cache, tmp_path, monkeypatch, capsys):
    from api.scripts import backfill_oi_archive

    today = date(2026, 12, 3)
    _seed_universe(isolated_cache, ["BTC"], today)
    _seed_binance_markets(isolated_cache, today, ["BTC"])
    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "BTCUSDT-metrics-2026-12-01.zip" in url:
            return httpx.Response(
                200,
                content=_metrics_zip("BTCUSDT-metrics-2026-12-01.csv", "BTCUSDT", date(2026, 12, 1)),
            )
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        code = backfill_oi_archive.main(
            ["--symbols", "BTC", "--days", "2"],
            client=client,
            today=today,
        )

    assert code == 0
    out = capsys.readouterr().out
    assert "coin=BTC status=ok" in out
    assert "written=1" in out
    assert "total: coins=1" in out
    assert "stopped=none" in out


def test_unapproved_source_returns_nonzero_exit(isolated_cache, tmp_path, monkeypatch, capsys):
    from api.scripts import backfill_oi_archive

    today = date(2026, 12, 3)
    _seed_universe(isolated_cache, ["BTC"], today)
    _seed_binance_markets(isolated_cache, today, ["BTC"])
    approve_rows(tmp_path, monkeypatch, [])

    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(200))) as client:
        code = backfill_oi_archive.main(
            ["--symbols", "BTC", "--days", "2"],
            client=client,
            today=today,
        )

    assert code == 2
    out = capsys.readouterr().out
    assert "stopped=unapproved" in out
