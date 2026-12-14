import json
import re
from datetime import timedelta

from api.data.attention import registry, store
from api.data.attention.types import SourceSeries
from .conftest import TODAY


def _store(n, source="wikipedia"):
    pts = [(TODAY - timedelta(days=n - i), float(i)) for i in range(n)]
    store.write_series(SourceSeries(source, "BTC", pts, "ok", ""), today=TODAY)


def test_registry_maps_sources():
    assert set(registry.FETCHERS) == {"wikipedia", "coingecko", "exchange_volume", "hyperliquid_volume", "trends", "reddit", "xsearch"}


def test_not_probed_without_record(attention_cache, tmp_path):
    _store(100)
    p = tmp_path / "probe.json"
    p.write_text("{}")
    s = registry.read_series("wikipedia", "BTC", today=TODAY, probe_path=p)
    assert s.state == "not-probed" and s.points == []


def test_missing_probe_file_is_not_probed(attention_cache, tmp_path):
    s = registry.read_series("wikipedia", "BTC", today=TODAY, probe_path=tmp_path / "none.json")
    assert s.state == "not-probed"


def test_probed_reads_ok(attention_cache, tmp_path):
    _store(100)
    p = tmp_path / "probe.json"
    p.write_text(json.dumps({"wikipedia": {"ok": True}}))
    s = registry.read_series("wikipedia", "BTC", today=TODAY, probe_path=p)
    assert s.state == "ok" and len(s.points) == 100


def test_probed_short_history(attention_cache, tmp_path):
    _store(10)
    p = tmp_path / "probe.json"
    p.write_text(json.dumps({"wikipedia": {"ok": True}}))
    assert registry.read_series("wikipedia", "BTC", today=TODAY, probe_path=p).state == "insufficient-history"


def test_probed_no_data_unavailable(attention_cache, tmp_path):
    p = tmp_path / "probe.json"
    p.write_text(json.dumps({"wikipedia": {"ok": True}}))
    assert registry.read_series("wikipedia", "ZZZ", today=TODAY, probe_path=p).state == "unavailable"


def test_empty_records_mean_not_probed_for_every_source(attention_cache, tmp_path):
    _store(100)
    p = tmp_path / "probe.json"
    p.write_text("{}")
    for source in set(registry.FETCHERS) - registry.PROBE_EXEMPT:
        assert registry.read_series(source, "BTC", today=TODAY, probe_path=p).state == "not-probed"


def test_ok_record_makes_only_that_source_usable(attention_cache, tmp_path):
    _store(100)
    p = tmp_path / "probe.json"
    p.write_text(json.dumps({"wikipedia": {"state": "ok"}}))
    assert registry.read_series("wikipedia", "BTC", today=TODAY, probe_path=p).state == "ok"
    for source in set(registry.FETCHERS) - {"wikipedia"} - registry.PROBE_EXEMPT:
        assert registry.read_series(source, "BTC", today=TODAY, probe_path=p).state == "not-probed"


def test_unreadable_or_non_dict_records_are_not_probed(attention_cache, tmp_path):
    _store(100)
    p = tmp_path / "probe.json"
    for text in ("not json", "[]", '"x"'):
        p.write_text(text)
        assert registry.load_probe_records(p) == {}
        assert registry.read_series("wikipedia", "BTC", today=TODAY, probe_path=p).state == "not-probed"


def test_shipped_probe_records_contract():
    """Stable contract on the committed seed file (no workflow rewrites it anymore; the PC writes the data-root copy)."""
    states = {"ok", "unavailable", "insufficient-history", "no-article", "capped"}
    data = json.loads(registry.SEED_PROBE_RECORDS_PATH.read_text())
    assert isinstance(data, dict)
    for name, rec in data.items():
        assert name in registry.FETCHERS, name
        assert isinstance(rec, dict), name
        assert rec["state"] in states, (name, rec)
    text = registry.SEED_PROBE_RECORDS_PATH.read_text()
    assert not re.search(r"(?i)secret|token|api[_-]?key|bearer|password", text)
    assert not re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", text)


def test_probe_records_live_under_data_root_and_seed_from_repo_file(isolated_cache, monkeypatch):
    """record_probe target is `<data root>/attention/probe_records.json`; the repo file is the read-only seed."""
    from api.data import cache
    monkeypatch.setattr(registry, "PROBE_RECORDS_PATH", None)
    live = cache.data_root() / "attention" / "probe_records.json"
    assert registry.probe_records_path() == live
    assert registry.SEED_PROBE_RECORDS_PATH not in (live, *live.parents)
    assert not live.exists()
    assert registry.load_probe_records() == json.loads(registry.SEED_PROBE_RECORDS_PATH.read_text())
    live.parent.mkdir(parents=True, exist_ok=True)
    live.write_text('{"wikipedia": {"state": "ok"}}')
    assert registry.load_probe_records() == {"wikipedia": {"state": "ok"}}


def test_reader_makes_no_network(attention_cache, tmp_path, monkeypatch):
    import httpx
    monkeypatch.setattr(httpx.Client, "send", lambda *a, **k: (_ for _ in ()).throw(AssertionError("net")))
    p = tmp_path / "probe.json"
    p.write_text("{}")
    registry.read_series("wikipedia", "BTC", today=TODAY, probe_path=p)


# --- finish plan RC-1, contract C4 -------------------------------------------------------------------------------

def test_live_methods_are_reddit_pc_stores_after_the_feeds():
    assert registry.SOURCE_IMPLS["reddit"] == ("reddit", "reddit_web", "reddit_stream", "reddit_live_browser",
                                               "reddit_live_gql")
    assert registry.SOURCE_IMPLS["xsearch"] == ("xsearch", "xsearch_web")
    assert {"reddit_live_browser", "reddit_live_gql"} <= registry.PC_STORES <= registry.PROBE_EXEMPT


def test_known_lag_default_one_for_every_source():
    for s in ("wikipedia", "xsearch_web", "reddit_stream", "reddit_live_browser", "reddit_live_gql"):
        assert registry.known_lag_days(s) == 1


def _live_point(source, day, collected, value=4.0, backfilled=False):
    from datetime import datetime, time, timezone

    from api.data.attention import density, web_evidence
    now = datetime.combine(collected, time(1), tzinfo=timezone.utc)
    web_evidence.commit_day(source, "SOL", day, density.DayResult(value, int(value), 24.0, False, False),
                            canary_ok=True, trailing_median=None, now=now, method="m", backfilled=backfilled)


def test_known_at_time_honours_the_lag_map_for_live_stores(attention_cache, monkeypatch):
    src = "reddit_live_browser"
    d1, d2, d3 = (TODAY - timedelta(days=k) for k in (5, 4, 3))
    _live_point(src, d1, d1 + timedelta(days=1))  # known on D+1
    _live_point(src, d2, d2 + timedelta(days=2))  # collected late
    _live_point(src, d3, d3 + timedelta(days=1), backfilled=True)
    s = registry.read_series(src, "SOL", today=TODAY, known_at_time=True)
    assert [d for d, _ in s.points] == [d1]
    monkeypatch.setitem(registry.KNOWN_LAG_DAYS, src, 2)
    s = registry.read_series(src, "SOL", today=TODAY, known_at_time=True)
    assert [d for d, _ in s.points] == [d1, d2]
    assert registry.read_series(src, "SOL", today=TODAY).state == "insufficient-history"  # no probe record needed


def test_scorer_reads_only_counted_points_of_the_newest_segment(attention_cache, monkeypatch):
    from datetime import datetime, timezone

    from api.data.attention import web_evidence

    t0 = datetime(2026, 12, 1, 6, 40, tzinfo=timezone.utc)
    # Segment 1 (2 points), then 4-day gap -> Segment 2 (2 points, plus 1 context-only point)
    times_vals = [
        (t0, 1.0),
        (t0 + timedelta(days=1), 2.0),
        (t0 + timedelta(days=6), 10.0),          # new segment 2
        (t0 + timedelta(days=7, hours=3), 11.0), # out-of-band context only (stored counted=True to prove recompute!)
        (t0 + timedelta(days=8), 12.0),          # k=2 from day 6 -> counted
    ]
    pts = [(t.date(), v) for t, v in times_vals]
    ev_rows = {
        t.date(): web_evidence.EvidenceRow(
            date=t.date(),
            value=v,
            n=1,
            span_hours=24.0,
            capped=False,
            pagecap=False,
            spike=False,
            method="m",
            collected_at=t,
            backfilled=False,
            extra={"window_end_utc": t.isoformat(), "counted": True},
        )
        for t, v in times_vals
    }
    monkeypatch.setattr(registry, "read_series", lambda source, sym, today, min_days=None: type(
        "_S", (), {"points": pts, "state": "ok", "as_of": pts[-1][0], "source": source, "counts_from": None}
    )())
    monkeypatch.setattr(web_evidence, "read_rows", lambda source, sym: ev_rows)

    out = registry.rolling_points("test_rolling", "SOL", (t0 + timedelta(days=8)).date())
    assert out == [((t0 + timedelta(days=6)).date(), 10.0), ((t0 + timedelta(days=8)).date(), 12.0)]


def test_a_series_without_window_end_is_refused_for_rolling_stores(attention_cache, monkeypatch):
    from datetime import datetime, timezone

    import pytest

    from api.data.attention import web_evidence

    t0 = datetime(2026, 12, 1, 6, 40, tzinfo=timezone.utc)
    pts = [(t0.date(), 1.0)]
    ev_rows = {
        t0.date(): web_evidence.EvidenceRow(
            date=t0.date(),
            value=1.0,
            n=1,
            span_hours=24.0,
            capped=False,
            pagecap=False,
            spike=False,
            method="m",
            collected_at=t0,
            backfilled=False,
            extra={},
        )
    }
    monkeypatch.setattr(registry, "read_series", lambda source, sym, today, min_days=None: type(
        "_S", (), {"points": pts, "state": "ok", "as_of": pts[-1][0], "source": source, "counts_from": None}
    )())
    monkeypatch.setattr(web_evidence, "read_rows", lambda source, sym: ev_rows)

    with pytest.raises(ValueError, match="window_end_utc"):
        registry.rolling_points("test_rolling", "SOL", t0.date())


def test_existing_hyperliquid_volume_is_not_touched():
    spec = next(s for s in registry.STORE_SPECS if s.name == "hyperliquid_volume")
    assert spec.kind != "rolling"
