"""MF-1a archive-only Hyperliquid capture: bars, funding, hourly contexts (no network)."""
from __future__ import annotations

import gzip
import hashlib
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from api.data import dataset_registry, hl_archive, hl_ctx_hourly_adapter, hl_funding_all_adapter, hl_perp_bars_adapter
from api.data import supervisor_adapters

UTC = timezone.utc
H = 3_600_000
NOW = datetime(2026, 12, 21, 16, 1, 30, tzinfo=UTC)
NOW_MS = int(NOW.timestamp() * 1000)
STEPS = {"1h": H, "4h": 4 * H, "1d": 24 * H}


def free_bucket() -> hl_archive.WeightBucket:
    return hl_archive.WeightBucket(per_minute=10**9, burst=10**9, sleep=lambda _s: None)


class FakeHL:
    """Serves meta, candleSnapshot (with an optional page cap), fundingHistory and metaAndAssetCtxs."""

    def __init__(self, *, first_bar_ms: int = 0, page_cap: int = 5000, delisted_bars: bool = False):
        self.calls: list[dict] = []
        self.first_bar_ms = first_bar_ms
        self.page_cap = page_cap
        self.delisted_bars = delisted_bars
        self.fail: dict[str, int] = {}  # coin -> HTTP status to return

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.calls.append(body)
        kind = body["type"]
        if kind == "meta":
            if body.get("dex") == "xyz":
                return httpx.Response(200, json={"universe": [{"name": "xyz:AAPL"}, {"name": "xyz:MSFT"}]})
            return httpx.Response(200, json={"universe": [
                {"name": "BTC", "szDecimals": 5}, {"name": "OLD", "isDelisted": True}]})
        if kind == "metaAndAssetCtxs":
            if "ctx" in self.fail:
                return httpx.Response(self.fail["ctx"])
            return httpx.Response(200, json=[{"universe": [{"name": "BTC"}]}, [{"openInterest": "1.0"}]])
        if kind == "candleSnapshot":
            req = body["req"]
            if req["coin"] in self.fail:
                return httpx.Response(self.fail[req["coin"]])
            if req["coin"] == "OLD" and not self.delisted_bars:
                return httpx.Response(200, json=[])
            step = STEPS[req["interval"]]
            first = max(req["startTime"], self.first_bar_ms, req["endTime"] - 5000 * step)
            t = -(-first // step) * step
            out = []
            while t <= req["endTime"] and len(out) < self.page_cap:
                out.append({"t": t, "T": t + step - 1, "s": req["coin"], "i": req["interval"],
                            "o": "1", "h": "2", "l": "0.5", "c": "1.5", "v": "10", "n": 3})
                t += step
            return httpx.Response(200, json=out)
        if kind == "fundingHistory":
            if body["coin"] in self.fail:
                return httpx.Response(self.fail[body["coin"]])
            t = -(-body["startTime"] // H) * H + 76
            out = []
            while t <= body["endTime"] and len(out) < 500:
                out.append({"coin": body["coin"], "fundingRate": "0.0000125", "premium": "0.0", "time": t})
                t += H
            return httpx.Response(200, json=out)
        return httpx.Response(400)

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handler)


def read_archive(dataset: str) -> list[dict]:
    lines = []
    for path in sorted((hl_archive.archive_root() / dataset).rglob("*.jsonl.gz")):
        side = json.loads(path.with_name(path.name + ".sha256.json").read_text())
        data = path.read_bytes()
        assert side["sha256"] == hashlib.sha256(data).hexdigest()
        rows = [json.loads(x) for x in gzip.decompress(data).splitlines()]
        assert side["records"] == len(rows)
        lines.extend(rows)
    return lines


def bars(fake: FakeHL, now=NOW, **kw):
    kw.setdefault("bucket", free_bucket())
    kw.setdefault("tickers", {"AAPL"})
    kw.setdefault("memory", lambda: None)
    return hl_perp_bars_adapter.run(now, transport=fake.transport, sleep=lambda _s: None, **kw)


def test_next_slot():
    assert hl_archive.next_slot(NOW, timedelta(hours=4), timedelta(minutes=1)) == datetime(2026, 12, 21, 20, 1, tzinfo=UTC)
    at = datetime(2026, 12, 21, 16, 1, tzinfo=UTC)
    assert hl_archive.next_slot(at, timedelta(hours=4), timedelta(minutes=1)) == datetime(2026, 12, 21, 20, 1, tzinfo=UTC)
    late = datetime(2026, 12, 21, 23, 59, tzinfo=UTC)
    assert hl_archive.next_slot(late, timedelta(hours=1), timedelta(minutes=3)) == datetime(2026, 12, 22, 0, 3, tzinfo=UTC)


def test_bucket_paces_and_halves_on_penalty():
    t = [0.0]
    slept: list[float] = []

    def sleep(s):
        slept.append(s)
        t[0] += s

    b = hl_archive.WeightBucket(per_minute=300, burst=60, clock=lambda: t[0], sleep=sleep)
    b.acquire(60)
    b.acquire(20)  # 20 weight at 5/s = 4 s
    assert sum(slept) == pytest.approx(4.0)
    b.penalize()
    assert b.rate_per_second() == pytest.approx(2.5)
    t[0] += hl_archive.PENALTY_SECONDS
    assert b.rate_per_second() == pytest.approx(5.0)


def test_bars_first_run_backfills_window_and_sets_cursors(isolated_cache):
    fake = FakeHL(first_bar_ms=NOW_MS - 400 * 24 * H)
    s = bars(fake)
    assert s.status == "current" and not s.more_pending
    assert s.expiry_utc == datetime(2026, 12, 21, 20, 1, tzinfo=UTC)
    candle_reqs = [c["req"] for c in fake.calls if c["type"] == "candleSnapshot"]
    coins = {r["coin"] for r in candle_reqs}
    assert coins == {"BTC", "OLD", "xyz:AAPL"}  # MSFT is not on the equities list
    one_h = next(r for r in candle_reqs if r["coin"] == "BTC" and r["interval"] == "1h")
    assert one_h["startTime"] == NOW_MS - 5000 * H and one_h["endTime"] == NOW_MS
    assert next(r for r in candle_reqs if r["coin"] == "BTC" and r["interval"] == "1d")["startTime"] == 0
    cur = hl_archive.Cursors(hl_perp_bars_adapter.DATASET).values
    assert cur["1h|BTC"] == datetime(2026, 12, 21, 15, tzinfo=UTC).timestamp() * 1000  # 16:00 bar still open
    assert cur["4h|BTC"] == datetime(2026, 12, 21, 12, tzinfo=UTC).timestamp() * 1000
    assert cur["1d|BTC"] == datetime(2026, 12, 20, tzinfo=UTC).timestamp() * 1000
    assert cur["1h|OLD"] == -1  # delisted, nothing served: asked once
    rows = read_archive(hl_perp_bars_adapter.DATASET)
    assert {r["request"]["type"] for r in rows} == {"meta", "candleSnapshot"}
    assert s.records == len(rows) and s.last_bar_utc == "2026-12-21T16:00:00Z"


def test_bars_forward_run_fetches_from_cursor_and_skips_unclosed(isolated_cache):
    fake = FakeHL(first_bar_ms=NOW_MS - 30 * 24 * H)
    bars(fake)
    fake.calls.clear()
    later = NOW + timedelta(hours=4)  # 20:01: new 4h and 1h bars, no new 1d bar
    s = bars(fake, now=later)
    reqs = [c["req"] for c in fake.calls if c["type"] == "candleSnapshot"]
    assert {(r["coin"], r["interval"]) for r in reqs} == {("BTC", "4h"), ("BTC", "1h"), ("xyz:AAPL", "4h"), ("xyz:AAPL", "1h")}
    btc_1h = next(r for r in reqs if r["coin"] == "BTC" and r["interval"] == "1h")
    assert btc_1h["startTime"] == int(datetime(2026, 12, 21, 16, tzinfo=UTC).timestamp() * 1000)
    assert hl_archive.Cursors(hl_perp_bars_adapter.DATASET).get("1h|BTC") == int(
        datetime(2026, 12, 21, 19, tzinfo=UTC).timestamp() * 1000)
    assert s.status == "current"
    # Same hour twice never overwrites: write-once suffixes.
    bars(fake, now=later + timedelta(minutes=5))
    names = sorted(p.name for p in (hl_archive.archive_root() / "lake_hl_perp_bars").rglob("20*.jsonl.gz"))
    assert names == ["20.1.jsonl.gz", "20.jsonl.gz"]


def test_bars_pages_when_response_is_capped(isolated_cache):
    fake = FakeHL(first_bar_ms=NOW_MS - 100 * 24 * H, page_cap=500)
    bars(fake, tickers=set())
    btc_1h = [c["req"] for c in fake.calls if c["type"] == "candleSnapshot" and c["req"]["coin"] == "BTC"
              and c["req"]["interval"] == "1h"]
    assert len(btc_1h) == 5  # 2,400 hourly bars at 500 per page
    assert hl_archive.Cursors(hl_perp_bars_adapter.DATASET).get("1h|BTC") == int(
        datetime(2026, 12, 21, 15, tzinfo=UTC).timestamp() * 1000)


def test_bars_budget_yields_and_resumes(isolated_cache):
    fake = FakeHL(first_bar_ms=NOW_MS - 10 * 24 * H)
    ticks = iter([0.0, 0.0] + [hl_archive.RUN_BUDGET_SECONDS + 1.0] * 100)
    s = bars(fake, mono=lambda: next(ticks))
    assert s.more_pending and s.status == "current"
    assert s.expiry_utc == NOW + timedelta(seconds=60)
    done = hl_archive.Cursors(hl_perp_bars_adapter.DATASET).values
    assert list(done) == ["4h|BTC"]  # one series archived, then the budget ran out
    s2 = bars(fake)
    assert not s2.more_pending and "1d|xyz:AAPL" in hl_archive.Cursors(hl_perp_bars_adapter.DATASET).values


def test_bars_429_halves_bucket_ends_run_and_keeps_progress(isolated_cache):
    fake = FakeHL(first_bar_ms=NOW_MS - 10 * 24 * H)
    fake.fail["OLD"] = 429
    bucket = free_bucket()
    s = bars(fake, bucket=bucket)
    assert (s.status, s.reason) == ("warning", "rate_limited")
    assert s.next_attempt_utc == NOW + timedelta(minutes=10)
    assert bucket.rate_per_second() < 10**9 / 60
    assert hl_archive.Cursors(hl_perp_bars_adapter.DATASET).get("4h|BTC") is not None
    result = supervisor_adapters._hl_archive_result(s)
    assert result.skip_breaker and result.status == "warning"


def test_bars_partial_and_total_failures(isolated_cache):
    fake = FakeHL(first_bar_ms=NOW_MS - 10 * 24 * H)
    fake.fail["xyz:AAPL"] = 503
    s = bars(fake)
    assert (s.status, s.reason) == ("warning", "partial_fetch_failure")
    assert hl_archive.Cursors(hl_perp_bars_adapter.DATASET).get("4h|xyz:AAPL") is None
    fake.fail["xyz:AAPL"] = 422
    s = bars(fake)
    assert s.status == "current" and s.rejected


def test_bars_meta_failure_is_unavailable_and_low_memory_defers(isolated_cache):
    def down(_r):
        raise httpx.ConnectError("down")

    s = hl_perp_bars_adapter.run(NOW, transport=httpx.MockTransport(down), sleep=lambda _s: None,
                                 bucket=free_bucket(), tickers=set(), memory=lambda: None)
    assert (s.status, s.reason) == ("unavailable", "network_error")
    fake = FakeHL()
    s = bars(fake, memory=lambda: 400 * 1024**2)
    assert (s.status, s.reason) == ("warning", "low-memory-deferred") and not fake.calls
    s = bars(fake, memory=lambda: 1100 * 1024**2)  # the owner PC's usual free memory must not defer
    assert s.status == "current" and fake.calls


def test_funding_forward_capture_pages_and_skips_delisted(isolated_cache):
    fake = FakeHL()
    kw = dict(transport=fake.transport, sleep=lambda _s: None, bucket=free_bucket(), tickers={"AAPL"},
              memory=lambda: None)
    s = hl_funding_all_adapter.run(NOW, **kw)
    reqs = [c for c in fake.calls if c["type"] == "fundingHistory"]
    assert {r["coin"] for r in reqs} == {"BTC", "xyz:AAPL"}
    assert reqs[0]["startTime"] == NOW_MS - 7 * 24 * H
    assert s.status == "current" and s.expiry_utc == datetime(2026, 12, 21, 16, 35, tzinfo=UTC)
    newest = datetime(2026, 12, 21, 16, tzinfo=UTC).timestamp() * 1000 + 76
    assert hl_archive.Cursors(hl_funding_all_adapter.DATASET).get("BTC") == newest
    fake.calls.clear()
    hl_funding_all_adapter.run(NOW + timedelta(minutes=10), **kw)
    assert not [c for c in fake.calls if c["type"] == "fundingHistory"]  # nothing new yet
    later = NOW + timedelta(days=30)  # 720 hourly payments: two pages
    hl_funding_all_adapter.run(later, **kw)
    btc = [c for c in fake.calls if c["type"] == "fundingHistory" and c["coin"] == "BTC"]
    assert len(btc) == 2 and btc[0]["startTime"] == newest + 1


def test_ctx_hourly_archives_both_dexes(isolated_cache):
    fake = FakeHL()
    s = hl_ctx_hourly_adapter.run(NOW, transport=fake.transport, bucket=free_bucket(), sleep=lambda _s: None)
    assert s.status == "current" and s.records == 2
    assert s.expiry_utc == datetime(2026, 12, 21, 17, 3, tzinfo=UTC)
    rows = read_archive(hl_ctx_hourly_adapter.DATASET)
    assert [r["request"] for r in rows] == [{"type": "metaAndAssetCtxs"}, {"type": "metaAndAssetCtxs", "dex": "xyz"}]
    path = next((hl_archive.archive_root() / "lake_hl_ctx_hourly").rglob("*.jsonl.gz"))
    assert path.relative_to(hl_archive.archive_root()).as_posix() == "lake_hl_ctx_hourly/2026/2026-12-21/16.jsonl.gz"
    fake.fail["ctx"] = 503
    s = hl_ctx_hourly_adapter.run(NOW, transport=fake.transport, bucket=free_bucket(), sleep=lambda _s: None)
    assert s.status == "unavailable" and s.next_attempt_utc == NOW + timedelta(minutes=5)


def test_registry_and_handlers_wired():
    specs = {s.dataset_id: s for s in dataset_registry.REGISTRY.all() if s.domain == "research_lake"}
    # Pin move (Step V V-0a, 25-12-26): the option-marks archive shares the research_lake domain.
    assert set(specs) == {"lake_hl_perp_bars", "lake_hl_funding_all", "lake_hl_ctx_hourly", "direction_option_marks"}
    assert all(s.enabled and s.serves_sections == ("/system",) for s in specs.values())
    handlers = supervisor_adapters.build_default_handlers()
    assert all(handlers[s.handler_id] for s in specs.values())
