"""Step 4: Binance Vision OI archive backfill fetch & commit tests (C-1..C-6, AC-6, AC-7, B5)."""

from __future__ import annotations

import io
import zipfile
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from api.data.attention import registry, source_halt, store, web_evidence
from api.data.perp.sources.binance_bulk import MAX_ARCHIVE_BYTES, METRICS_COLUMNS
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _metrics_zip(member: str, market: str, days: list[date], *, oi: str = "100.0", oi_val: str = "5000000.0") -> bytes:
    buf = io.StringIO()
    buf.write(",".join(METRICS_COLUMNS) + "\n")
    for d in days:
        start = datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
        for i in range(205):
            ts = start + timedelta(minutes=5 * i)
            buf.write(f"{ts.strftime('%Y-%m-%d %H:%M:%S')},{market},{oi},{oi_val},1.0,1.0,1.0,1.0\n")
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(member, buf.getvalue().encode("utf-8"))
    return zbuf.getvalue()


def test_pending_row_makes_zero_requests(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, [])
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(200, content=b"")

    clock = FakeClock()
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = oi_archive.backfill(
            ["BTC"],
            today=date(2026, 12, 16),
            now=clock.utc(),
            days=30,
            client=client,
            universe_counts={"BTC": 1},
            listed_markets=["BTCUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )
    assert res.stopped == "unapproved"
    assert seen == []


def test_approved_row_fetches_monthly_then_daily_and_excludes_from_clean_rows(
    isolated_cache, tmp_path, monkeypatch
):
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    seen: list[str] = []
    today = date(2026, 12, 4)

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen.append(url)
        for d in (date(2026, 11, 29), date(2026, 11, 30), date(2026, 12, 1)):
            tok = f"1000PEPEUSDT-metrics-{d.isoformat()}"
            if f"/daily/metrics/1000PEPEUSDT/{tok}.zip" in url:
                body = _metrics_zip(f"{tok}.csv", "1000PEPEUSDT", [d], oi="2000.0", oi_val="9000000.0")
                return httpx.Response(200, content=body)
        return httpx.Response(404)

    clock = FakeClock(datetime(2026, 12, 4, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = oi_archive.backfill(
            ["PEPE"],
            today=today,
            now=clock.utc(),
            days=5,
            client=client,
            universe_counts={"PEPE": 1},
            listed_markets=["1000PEPEUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )

    assert res.stopped == "none"
    assert res.total_written == 3
    # R-1: Binance Vision has no monthly metrics archives; crossing a month boundary uses daily only.
    assert not any("/monthly/" in u for u in seen)
    assert any("/daily/metrics/1000PEPEUSDT/1000PEPEUSDT-metrics-2026-11-29.zip" in u for u in seen)
    assert any("/daily/metrics/1000PEPEUSDT/1000PEPEUSDT-metrics-2026-11-30.zip" in u for u in seen)
    assert any("/daily/metrics/1000PEPEUSDT/1000PEPEUSDT-metrics-2026-12-01.zip" in u for u in seen)

    rows = web_evidence.read_rows("perp_oi_binance", "PEPE")
    assert set(rows) == {date(2026, 11, 29), date(2026, 11, 30), date(2026, 12, 1)}
    for r in rows.values():
        assert r.backfilled is True
        assert r.method == "binance-metrics-archive"
        assert r.extra["scale"] == 1000
        assert r.extra["base_oi"] > 0
    # AC-7 / B5: backfilled rows are excluded by registry.clean_rows.
    assert registry.clean_rows("perp_oi_binance", "PEPE") == {}


def test_backfill_stops_before_first_live_point_and_never_overwrites(
    isolated_cache, tmp_path, monkeypatch
):
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    now = datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc)
    # Seed an existing backfilled point on 12-03 and a live point on 12-05.
    web_evidence.commit_point(
        "perp_oi_binance", "BTC", date(2026, 12, 3), 111111.0,
        now=now, method="binance-metrics-archive", backfilled=True, provider="binance-vision",
        extra={"base_oi": 10.0, "scale": 1}, positive=True,
    )
    web_evidence.commit_point(
        "perp_oi_binance", "BTC", date(2026, 12, 5), 222222.0,
        now=datetime(2026, 12, 6, 1, 0, tzinfo=timezone.utc),
        method="binance-fapi", backfilled=False, provider="binance",
        extra={"base_oi": 20.0, "scale": 1}, positive=True,
    )

    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen.append(url)
        for day_num in (2, 3, 4, 5):
            token = f"BTCUSDT-metrics-2026-12-0{day_num}"
            if token in url:
                return httpx.Response(
                    200,
                    content=_metrics_zip(
                        f"{token}.csv", "BTCUSDT", [date(2026, 12, day_num)], oi="50.0", oi_val="999999.0"
                    ),
                )
        return httpx.Response(404)

    clock = FakeClock(now.timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = oi_archive.backfill(
            ["BTC"],
            today=date(2026, 12, 10),
            now=clock.utc(),
            days=8,
            client=client,
            universe_counts={"BTC": 1},
            listed_markets=["BTCUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )

    assert res.stopped == "none"
    # Never requests 2026-12-05 or later.
    assert not any("2026-12-05" in u for u in seen)
    pts = dict(store.read_points("perp_oi_binance", "BTC"))
    # Existing points untouched (first-write-wins), new days 12-02 and 12-04 filled.
    assert pts[date(2026, 12, 3)] == pytest.approx(111111.0)
    assert pts[date(2026, 12, 5)] == pytest.approx(222222.0)
    assert pts[date(2026, 12, 2)] == pytest.approx(999999.0)
    assert pts[date(2026, 12, 4)] == pytest.approx(999999.0)
    assert set(registry.clean_rows("perp_oi_binance", "BTC")) == {date(2026, 12, 5)}


@pytest.mark.parametrize(
    "counts",
    [None, {"DUP": 2}],
    ids=["none-universe", "shared-ticker"],
)
def test_shared_ticker_or_none_universe_counts_makes_zero_requests(
    isolated_cache, tmp_path, monkeypatch, counts
):
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(200, content=b"")

    clock = FakeClock()
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        oi_archive.backfill(
            ["DUP"],
            today=date(2026, 12, 16),
            now=clock.utc(),
            days=10,
            client=client,
            universe_counts=counts,
            listed_markets=["DUPUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )
    assert seen == []


def test_404_month_is_skipped_quietly(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    today = date(2026, 12, 3)

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "2026-10" in url or "2026-11" in url:
            return httpx.Response(404)
        if "2026-12-01" in url:
            return httpx.Response(
                200,
                content=_metrics_zip("SOLUSDT-metrics-2026-12-01.csv", "SOLUSDT", [date(2026, 12, 1)]),
            )
        return httpx.Response(404)

    clock = FakeClock(datetime(2026, 12, 3, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = oi_archive.backfill(
            ["SOL"],
            today=today,
            now=clock.utc(),
            days=45,
            client=client,
            universe_counts={"SOL": 1},
            listed_markets=["SOLUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )
    assert res.stopped == "none"
    assert res.total_written == 1
    assert res.coins[0].errors == 0


@pytest.mark.parametrize("code", [418, 429], ids=["http-418", "http-429"])
def test_418_or_429_stops_and_halts(isolated_cache, tmp_path, monkeypatch, code):
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(code)

    clock = FakeClock(datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = oi_archive.backfill(
            ["BTC", "ETH"],
            today=date(2026, 12, 10),
            now=clock.utc(),
            days=10,
            client=client,
            universe_counts={"BTC": 1, "ETH": 1},
            listed_markets=["BTCUSDT", "ETHUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )
    assert res.stopped == f"http-{code}"
    assert len(seen) == 1
    halted, reason = source_halt.is_halted(oi_archive.HALT_SOURCE, clock.utc())
    assert halted is True
    assert reason == f"http-{code}"


def test_oversized_archive_rejected_by_read_archive_caps(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    oversized = b"x" * (MAX_ARCHIVE_BYTES + 1)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=oversized)

    clock = FakeClock(datetime(2026, 12, 3, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = oi_archive.backfill(
            ["BTC"],
            today=date(2026, 12, 3),
            now=clock.utc(),
            days=2,
            client=client,
            universe_counts={"BTC": 1},
            listed_markets=["BTCUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )
    assert res.stopped == "none"
    assert res.total_written == 0
    assert res.coins[0].errors >= 1
    assert store.read_points("perp_oi_binance", "BTC") == []


def test_coin_with_no_live_point_leaves_yesterday_for_live_collector(
    isolated_cache, tmp_path, monkeypatch
):
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    today = date(2026, 12, 10)
    yesterday = date(2026, 12, 9)
    two_days_ago = date(2026, 12, 8)
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen.append(url)
        if "2026-12-08" in url:
            return httpx.Response(
                200,
                content=_metrics_zip("BTCUSDT-metrics-2026-12-08.csv", "BTCUSDT", [two_days_ago]),
            )
        if "2026-12-09" in url:
            return httpx.Response(
                200,
                content=_metrics_zip("BTCUSDT-metrics-2026-12-09.csv", "BTCUSDT", [yesterday]),
            )
        return httpx.Response(404)

    clock = FakeClock(datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = oi_archive.backfill(
            ["BTC"],
            today=today,
            now=clock.utc(),
            days=3,
            client=client,
            universe_counts={"BTC": 1},
            listed_markets=["BTCUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )

    assert res.stopped == "none"
    assert not any("2026-12-09" in u for u in seen)
    rows_after_backfill = web_evidence.read_rows("perp_oi_binance", "BTC")
    assert two_days_ago in rows_after_backfill
    assert yesterday not in rows_after_backfill

    # A later live commit for D-1 lands cleanly with backfilled=False.
    written = web_evidence.commit_points(
        "perp_oi_binance",
        "BTC",
        [(yesterday, 6_000_000.0, False, "binance", {"base_oi": 120.0, "scale": 1})],
        now=clock.utc(),
        method="binance-fapi",
        positive=True,
    )
    assert written == 1
    rows_after_live = web_evidence.read_rows("perp_oi_binance", "BTC")
    assert rows_after_live[yesterday].backfilled is False
    assert set(registry.clean_rows("perp_oi_binance", "BTC")) == {yesterday}


def test_s5_35_planned_requests_wait_once_with_zero_budget_refusals(
    isolated_cache, tmp_path, monkeypatch
):
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    today = date(2026, 12, 16)
    # 5 coins x 7 daily files (2026-12-08..2026-12-14) = 35 planned requests (> 30/min share).
    syms = ["AAA", "BBB", "CCC", "DDD", "EEE"]
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(404)

    clock = FakeClock(datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = oi_archive.backfill(
            syms,
            today=today,
            now=clock.utc(),
            days=8,
            client=client,
            universe_counts={s: 1 for s in syms},
            listed_markets=[f"{s}USDT" for s in syms],
            clock=clock,
            sleep=clock.sleep,
        )

    assert res.stopped == "none"
    assert len(seen) == 35
    assert len(clock.slept) >= 1


def test_s5_rerun_after_full_fill_and_known_404_makes_zero_requests(
    isolated_cache, tmp_path, monkeypatch
):
    import json
    from api.data.attention import oi_archive

    approve_rows(tmp_path, monkeypatch, ["binance-vision-archive"])
    today = date(2026, 12, 16)
    # Seed a legacy monthly entry in _oi_archive_404.json to verify it is ignored.
    p404 = oi_archive._known_404_path()
    p404.parent.mkdir(parents=True, exist_ok=True)
    p404.write_text(json.dumps({"BTCUSDT": ["2026-11"]}), encoding="utf-8")

    # Days: 12-06 (old, >7d before 12-16 -> 404 cached), 12-07..12-13 (200), 12-14 (recent, <=7d -> 404 NOT cached).
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen.append(url)
        if "2026-12-06" in url or "2026-12-14" in url:
            return httpx.Response(404)
        for day_num in range(7, 14):
            tok = f"BTCUSDT-metrics-2026-12-{day_num:02d}"
            if tok in url:
                return httpx.Response(
                    200,
                    content=_metrics_zip(f"{tok}.csv", "BTCUSDT", [date(2026, 12, day_num)]),
                )
        return httpx.Response(404)

    clock = FakeClock(datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        r1 = oi_archive.backfill(
            ["BTC"],
            today=today,
            now=clock.utc(),
            days=10,
            client=client,
            universe_counts={"BTC": 1},
            listed_markets=["BTCUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )
    assert r1.stopped == "none"
    assert r1.total_written == 7
    assert len(seen) == 9  # 12-06..12-14

    # Re-run: 12-06 (old 404) is cached & skipped, 12-07..12-13 are stored & skipped,
    # ONLY 12-14 (recent 404 within 7 days of today) is retried!
    seen.clear()
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        r2 = oi_archive.backfill(
            ["BTC"],
            today=today,
            now=clock.utc(),
            days=10,
            client=client,
            universe_counts={"BTC": 1},
            listed_markets=["BTCUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )
    assert r2.stopped == "none"
    assert len(seen) == 1
    assert "2026-12-14" in seen[0]

    # Once 12-14 is filled too, a third run makes ZERO requests.
    web_evidence.commit_point(
        "perp_oi_binance", "BTC", date(2026, 12, 14), 5_000_000.0,
        now=clock.utc(), method="binance-metrics-archive", backfilled=True,
        provider="binance-vision", extra={"base_oi": 100.0, "scale": 1}, positive=True,
    )
    seen.clear()
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        r3 = oi_archive.backfill(
            ["BTC"],
            today=today,
            now=clock.utc(),
            days=10,
            client=client,
            universe_counts={"BTC": 1},
            listed_markets=["BTCUSDT"],
            clock=clock,
            sleep=clock.sleep,
        )
    assert r3.stopped == "none"
    assert r3.total_planned == 0
    assert seen == []
