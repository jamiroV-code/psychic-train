"""WP3 Steps 29-31, 33, 39: 7-day union breadth floor and voice_sketch (AC-3, FR-3, Pin 3)."""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone

import pytest

from api.tests.analytics.attention.v3_config import v3_config
from api.analytics.attention import discovery
from api.data.attention import registry, scoring_settings as ss, store, web_evidence
from api.data.attention.types import SourceSeries
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)
END = TODAY - timedelta(days=1)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _hashes(n: int, prefix: str = "a") -> list[str]:
    return [f"{prefix}{i:015x}" for i in range(n)]


def test_7_versus_8_distinct_voices():
    sketches7 = {END - timedelta(days=i): ss.day_sketch([f"{i:016x}"]) for i in range(7)}
    assert ss.union_breadth(sketches7, END) == 7
    sketches8 = {**sketches7, END: ss.day_sketch([f"{0:016x}", f"{99:016x}"])}
    assert ss.union_breadth(sketches8, END) == 8


def test_same_2_voices_on_7_days_is_2_not_14():
    two = _hashes(2)
    sketches = {END - timedelta(days=i): ss.day_sketch(two) for i in range(7)}
    assert ss.union_breadth(sketches, END) == 2


def test_14_different_voices_two_a_day_is_14_not_mean_2():
    sketches = {END - timedelta(days=i): ss.day_sketch(_hashes(2, prefix=f"{i:x}")) for i in range(7)}
    assert ss.union_breadth(sketches, END) == 14


def test_sketch_union_equals_true_union_up_to_floor():
    rng = random.Random(42)
    pool = [f"{i:016x}" for i in range(80)]
    for _ in range(100):
        true_union: set[str] = set()
        sketches: dict[date, list[str]] = {}
        for d in range(7):
            day_set = rng.sample(pool, rng.randint(0, 40))
            true_union.update(day_set)
            sketches[END - timedelta(days=d)] = ss.day_sketch(day_set)
        got = ss.union_breadth(sketches, END)
        for floor in (3, 8):
            assert min(got, floor) == min(len(true_union), floor)


def test_voice_sketch_limit_equals_sketch_k():
    ok = _hashes(ss.SKETCH_K)
    assert web_evidence.validate_extra({"voice_sketch": ok})["voice_sketch"] == ok
    with pytest.raises(ValueError):
        web_evidence.validate_extra({"voice_sketch": _hashes(ss.SKETCH_K + 1)})


def test_floor_above_16_refused_for_voice_sources():
    with pytest.raises(ValueError, match="16"):
        ss.validate_source_settings({"reddit": {"breadth_floor": 17}}, version_name="", recent=7)


def test_floor_above_0_accepted_for_daily_count_and_refused_without_breadth_kind():
    ss.validate_source_settings({"dex_activity": {"breadth_floor": 50}}, version_name="", recent=7)
    with pytest.raises(ValueError, match="breadth_floor"):
        ss.validate_source_settings({"dex_activity": {"breadth_floor": 101}}, version_name="", recent=7)
    with pytest.raises(ValueError, match="breadth_kind"):
        ss.validate_source_settings({"trends": {"breadth_floor": 1}}, version_name="", recent=7)


def _v4_reddit_cfg(floor: int = 8) -> dict:
    cfg = v3_config()
    return {
        **cfg,
        "weights_version": 4,
        "early_sources": ["github_dev", "defillama"],
        "source_weights": {"reddit": 100.0},
        "source_groups": {},
        "source_impl": {"reddit": "reddit_stream"},
        "source_settings": {"reddit": {"breadth_floor": floor}},
    }


def _good_series(symbol: str = "BTC") -> dict:
    pts = [(END - timedelta(days=94 - i), 10.0 + (20.0 if i >= 88 else 0.0)) for i in range(95)]
    return {("reddit_stream", symbol): SourceSeries("reddit_stream", symbol, pts, "ok", "")}


def test_floor_zero_never_reads_evidence_via_gather(monkeypatch):
    cfg = _v4_reddit_cfg(floor=0)
    called = False

    def boom(*args, **kwargs):
        nonlocal called
        called = True
        return 0

    found, not_app, _ = discovery._gather("BTC", cfg, _good_series(), END, 7, 30, 3, breadth=boom)
    assert not called and len(found) == 1 and not not_app


def test_missing_sketch_is_low_breadth_not_a_pass_via_gather():
    cfg = _v4_reddit_cfg(floor=8)
    found, _, _ = discovery._gather("BTC", cfg, _good_series(), END, 7, 30, 3, breadth=lambda *a: 0)
    assert len(found) == 1 and found[0][2].state == "low-breadth"


def test_breadth_ignores_backfilled_and_late_sketches_via_gather(isolated_cache):
    cfg = _v4_reddit_cfg(floor=8)
    # 7 clean hashes + 1 backfilled hash + 1 late hash -> clean union is 7 (< 8) -> low-breadth
    for i in range(7):
        d = END - timedelta(days=i)
        now = datetime(d.year, d.month, d.day, 12, 0, tzinfo=timezone.utc) + timedelta(days=1)
        bf = i == 0
        if i == 1:
            now = now + timedelta(days=5)  # late (> known_lag_days=1)
        extra = {"voice_sketch": [f"{i:016x}", f"{i + 20:016x}"]} if i < 2 else {"voice_sketch": [f"{i:016x}"]}
        web_evidence.commit_point("reddit_stream", "BTC", d, 10.0, now=now, method="m1", backfilled=bf, extra=extra)

    found, _, _ = discovery._gather("BTC", cfg, _good_series(), END, 7, 30, 3, breadth=discovery._breadth_for_day)
    assert len(found) == 1 and found[0][2].state == "low-breadth"


def test_breadth_for_day_ignores_days_without_stored_values(isolated_cache):
    from api.data.attention import store

    # Write 8 distinct hashes on END, then remove END's stored value from parquet -> breadth must be 0
    d = END
    now = datetime(d.year, d.month, d.day, 12, 0, tzinfo=timezone.utc) + timedelta(days=1)
    sketches = [f"{i:016x}" for i in range(8)]
    web_evidence.commit_point("reddit_stream", "BTC", d, 10.0, now=now, method="m1", extra={"voice_sketch": sketches})
    assert discovery._breadth_for_day("reddit_stream", "BTC", END) == 8
    store.store_path("reddit_stream", "BTC").unlink()
    assert discovery._breadth_for_day("reddit_stream", "BTC", END) == 0


def test_breadth_window_anchors_to_newest_point_date_when_stale(isolated_cache):
    cfg = _v4_reddit_cfg(floor=8)
    stale_end = END - timedelta(days=2)
    pts = [(stale_end - timedelta(days=i), float(10 + i)) for i in range(95, -1, -1)]
    data = {("reddit_stream", "BTC"): SourceSeries("reddit_stream", "BTC", pts, "ok", "")}
    # Place 8 distinct voices on stale_end - 6 (inside 7d of stale_end, outside 7d of END!)
    d_old = stale_end - timedelta(days=6)
    now = datetime(d_old.year, d_old.month, d_old.day, 12, 0, tzinfo=timezone.utc) + timedelta(days=1)
    web_evidence.commit_point(
        "reddit_stream", "BTC", d_old, 10.0, now=now, method="m1",
        extra={"voice_sketch": [f"{i:016x}" for i in range(8)]},
    )
    found, _, _ = discovery._gather("BTC", cfg, data, END, 7, 30, 3, breadth=discovery._breadth_for_day)
    assert len(found) == 1 and found[0][2].state is None


def test_below_floor_is_listed_but_adds_nothing_to_covered_or_rising_via_aggregate():
    cfg = _v4_reddit_cfg(floor=8)
    cfg = {**cfg, "source_weights": {"reddit": 50.0, "wikipedia": 50.0}}
    wv = discovery.weights_for_day(cfg, END)
    found = [
        ("reddit", 50.0, discovery.DiscoverySource(source="reddit", change=200.0, as_of=END.isoformat(), state="low-breadth")),
        ("wikipedia", 50.0, discovery.DiscoverySource(source="wikipedia", change=20.0, as_of=END.isoformat())),
    ]
    agg = discovery._aggregate(found, [], wv, discovery.aggregate_view(cfg, END))
    assert agg is not None
    assert agg.covered == 50.0 and agg.rising == 50.0 and agg.change == 20.0
    assert len(agg.sources) == 2 and agg.sources[0].state == "low-breadth"
