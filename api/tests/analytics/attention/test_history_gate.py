"""WP3 Step 27: history-gate arithmetic and live/chart threading (AC-7, FR-7, Pin 2)."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from api.tests.analytics.attention.v3_config import v3_config
from api.analytics.attention import discovery, discovery_history as dh
from api.data.attention import registry, scoring_settings as ss, store
from api.data.attention.types import SourceSeries
from api.tests.analytics.attention import test_weights_v2 as wv2
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)
END = TODAY - timedelta(days=1)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_scoring_minimum_is_10_22_52():
    assert ss.scoring_minimum(7, 7) == 10
    assert ss.scoring_minimum(30, 7) == 22
    assert ss.scoring_minimum(90, 7) == 52


def test_window_plus_7_gives_14_37_90():
    assert ss.gate_points("window_plus:7", 7) == 14
    assert ss.gate_points("window_plus:7", 30) == 37
    assert ss.gate_points("window_plus:7", 90) == 90


@pytest.mark.parametrize("window, gate", [(7, 14), (30, 37), (90, 90)])
def test_contiguous_series_at_the_gate_always_scores(isolated_cache, window, gate):
    for n, expect_ok in ((gate - 1, False), (gate, True), (gate + 1, True)):
        sym = f"C{window}_{n}"
        pts = [(END - timedelta(days=n - 1 - i), float(10 + i)) for i in range(n)]
        store.write_series(SourceSeries("reddit_web", sym, pts), today=TODAY)
        ser = registry.read_series("reddit_web", sym, TODAY, min_days=gate)
        if not expect_ok:
            assert ser.state == "insufficient-history"
        else:
            assert ser.state == "ok"
            c = discovery._source_change(ser.points, END, 7, window, 3)
            assert c is not None


def test_series_of_90_points_scores_at_window_90_with_an_83_day_base():
    pts = [(END - timedelta(days=89 - i), float(10 + i)) for i in range(90)]
    c = discovery._source_change(pts, END, 7, 90, 3)
    assert c is not None


@pytest.mark.parametrize("bad_rule", ["fixed:9", "fixed:51", "window_plus:2"])
def test_a_gate_below_the_scoring_minimum_is_refused(bad_rule):
    with pytest.raises(ValueError):
        ss.validate_source_settings({"reddit": {"history_gate": bad_rule}}, version_name="", recent=7)


def test_v3_default_gate_stays_90_live_and_30_in_history_chart(isolated_cache, monkeypatch):
    # 45 points: below 90 (live default), above 30 (chart default)
    pts = [(END - timedelta(days=44 - i), float(10 + i)) for i in range(45)]
    store.write_series(SourceSeries("reddit_web", "BTC", pts), today=TODAY)
    cfg = v3_config()
    monkeypatch.setattr(discovery, "load_config", lambda *a, **kw: cfg)
    monkeypatch.setattr(discovery, "load_universe_rows", lambda *a, **kw: ([{"id": "bitcoin", "symbol": "BTC", "rank": 1}], TODAY))
    monkeypatch.setattr(discovery, "eligible_discovery_symbols", lambda *a, **kw: ["BTC"])

    # Live read_series with default min_days=None uses 90 -> insufficient-history
    assert registry.read_series("reddit_web", "BTC", TODAY).state == "insufficient-history"
    # History chart _Stored uses min_days=30 -> ok
    st = dh._Stored("reddit_web", "BTC", probed=True, min_days=int(cfg["min_history_days"]))
    assert st.at(END).state == "ok"


def test_build_discovery_threads_window_plus_gate_when_source_settings_present(isolated_cache, monkeypatch):
    # 14 points of wikipedia: fails default 90, passes window_plus:7 at window=7 (gate=14)
    pts = [(END - timedelta(days=13 - i), float(10 + i)) for i in range(14)]
    store.write_series(SourceSeries("wikipedia", "BTC", pts), today=TODAY)
    cfg_base = v3_config()
    cfg = {
        **cfg_base,
        "weights_version": 4,
        "early_sources": ["github_dev", "defillama"],
        "universe_rules": {**cfg_base["universe_rules"], "min_narrative_coins": 1},
        "source_weights": {"wikipedia": 100.0},
        "source_groups": {},
        "source_settings": {"wikipedia": {"history_gate": "window_plus:7"}},
    }
    monkeypatch.setattr(registry, "load_probe_records", lambda *a, **kw: {"wikipedia": {"ok": True}})
    monkeypatch.setattr(discovery, "load_config", lambda *a, **kw: cfg)
    monkeypatch.setattr(discovery, "load_universe_rows", lambda *a, **kw: ([{"id": "bitcoin", "symbol": "BTC", "rank": 1}], TODAY))
    monkeypatch.setattr(discovery, "eligibility", lambda *a, **kw: type(
        "U", (), {
            "eligible": ["BTC"], "rows": [{"id": "bitcoin", "symbol": "BTC", "rank": 1}],
            "out": {}, "venues": {}, "data_suspect": False,
            "volume": {"BTC": 1e8}, "thin": {"BTC": False}, "tradeability": {"BTC": "tradeable"}, "listed_on": {"BTC": ["Binance"]},
        }
    )())
    monkeypatch.setattr(discovery.narratives, "load_narratives", lambda *a, **kw: {
        "as_of": END.isoformat(), "status": "reviewed",
        "narratives": [{"id": "ai", "name": "AI", "coins": [{"symbol": "BTC", "primary": True}]}],
    })
    resp = discovery.build_discovery(7, today=TODAY)
    assert resp.status == "ok" and resp.categories[0].coins[0].symbol == "BTC"


def test_hole_in_last_week_is_missing_not_zero():
    # 14 points total, but a hole inside the last 7 days -> _source_change returns None (missing, never 0)
    pts = [(END - timedelta(days=20 - i), 10.0) for i in range(14)]
    # Shift last point so only 6 points fall in (END-7, END]
    pts = [(END - timedelta(days=20 - i), 10.0) for i in range(8)] + [
        (END - timedelta(days=i), 10.0) for i in range(5, -1, -1)
    ]
    assert len(pts) == 14
    assert discovery._source_change(pts, END, 7, 7, 3) is None


def test_history_chart_defaults_to_min_history_days_when_source_settings_has_no_history_gate(isolated_cache):
    # 45 points of wikipedia: above chart default 30, below live default 90
    pts = [(END - timedelta(days=44 - i), float(10 + i)) for i in range(45)]
    store.write_series(SourceSeries("wikipedia", "BTC", pts), today=TODAY)
    cfg_base = v3_config()
    cfg = {
        **cfg_base,
        "weights_version": 4,
        "early_sources": ["reddit"],
        "source_weights": {"wikipedia": 50.0, "reddit": 50.0},
        "source_groups": {},
        "source_settings": {"reddit": {"breadth_floor": 8}},  # no history_gate on wikipedia!
    }
    stored = {
        ("wikipedia", "BTC"): dh._Stored("wikipedia", "BTC", probed=True, min_days=int(cfg["min_history_days"])),
        ("reddit", "BTC"): dh._Stored("reddit", "BTC", probed=True, min_days=int(cfg["min_history_days"])),
        ("reddit_web", "BTC"): dh._Stored("reddit_web", "BTC", probed=True, min_days=int(cfg["min_history_days"])),
        ("reddit_stream", "BTC"): dh._Stored("reddit_stream", "BTC", probed=True, min_days=int(cfg["min_history_days"])),
        ("reddit_live_browser", "BTC"): dh._Stored("reddit_live_browser", "BTC", probed=True, min_days=int(cfg["min_history_days"])),
        ("reddit_live_gql", "BTC"): dh._Stored("reddit_live_gql", "BTC", probed=True, min_days=int(cfg["min_history_days"])),
    }
    res = dh._score_day("BTC", END, cfg, stored, 7, {})
    assert res is not None and any(s.source == "wikipedia" for s in res[4])
