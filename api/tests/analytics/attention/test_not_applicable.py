"""WP3 Steps 31-33, 39: low-breadth and not-applicable states (AC-3, T-04, X-1)."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from api.tests.analytics.attention.v3_config import v3_config
from api.analytics.attention import discovery
from api.data.attention.types import SourceSeries
from api.models.discovery import DiscoveryCoin, DiscoverySource
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)
END = TODAY - timedelta(days=1)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _v4_cfg(**overrides) -> dict:
    cfg = v3_config()
    base = {
        **cfg,
        "weights_version": 4,
        "early_sources": ["github_dev", "defillama"],
        "source_weights": {"reddit": 50.0, "wikipedia": 50.0},
        "source_groups": {},
        "source_impl": {"reddit": "reddit_stream"},
        "source_settings": {"reddit": {"breadth_floor": 8}},
    }
    base.update(overrides)
    return base


def _ok_series(store_name: str, symbol: str = "BTC", val: float = 30.0) -> SourceSeries:
    pts = [(END - timedelta(days=94 - i), 10.0 + (val if i >= 88 else 0.0)) for i in range(95)]
    return SourceSeries(store_name, symbol, pts, "ok", "")


def test_low_breadth_source_is_listed_with_its_change_and_state_via_gather():
    cfg = _v4_cfg()
    data = {("reddit_stream", "BTC"): _ok_series("reddit_stream"), ("wikipedia", "BTC"): _ok_series("wikipedia")}
    found, not_app, _ = discovery._gather("BTC", cfg, data, END, 7, 30, 3, breadth=lambda *a: 3)
    by_src = {s: row for s, _, row in found}
    assert by_src["reddit"].state == "low-breadth" and by_src["reddit"].change > 0
    assert by_src["wikipedia"].state is None
    assert not not_app


def test_low_breadth_adds_nothing_to_covered_rising_or_score_via_aggregate():
    cfg = _v4_cfg()
    wv = discovery.weights_for_day(cfg, END)
    found = [
        ("reddit", 50.0, DiscoverySource(source="reddit", change=500.0, as_of=END.isoformat(), state="low-breadth")),
        ("wikipedia", 50.0, DiscoverySource(source="wikipedia", change=20.0, as_of=END.isoformat())),
    ]
    agg = discovery._aggregate(found, [], wv, discovery.aggregate_view(cfg, END))
    assert agg is not None
    assert agg.covered == 50.0 and agg.rising == 50.0 and agg.change == 20.0


def test_not_applicable_leaves_the_coverage_denominator_via_aggregate():
    cfg = _v4_cfg(source_weights={"dex_activity": 40.0, "wikipedia": 60.0}, source_settings={})
    wv = discovery.weights_for_day(cfg, END)
    found = [("wikipedia", 60.0, DiscoverySource(source="wikipedia", change=20.0, as_of=END.isoformat()))]
    agg = discovery._aggregate(found, [("dex_activity", 40.0)], wv, discovery.aggregate_view(cfg, END))
    assert agg is not None
    assert agg.covered == 60.0
    assert agg.applicable_weight == 60.0
    assert agg.not_applicable == ["dex_activity"]


def test_not_applicable_is_never_listed_as_a_number_or_zero_via_aggregate():
    cfg = _v4_cfg(source_weights={"dex_activity": 40.0, "wikipedia": 60.0}, source_settings={})
    wv = discovery.weights_for_day(cfg, END)
    found = [("wikipedia", 60.0, DiscoverySource(source="wikipedia", change=20.0, as_of=END.isoformat()))]
    agg = discovery._aggregate(found, [("dex_activity", 40.0)], wv, discovery.aggregate_view(cfg, END))
    assert agg is not None
    assert [s.source for s in agg.sources] == ["wikipedia"]
    assert "dex_activity" in agg.not_applicable


def test_provider_outage_reads_missing_not_not_applicable_via_gather():
    cfg = _v4_cfg(source_weights={"dex_activity": 40.0, "wikipedia": 60.0}, source_settings={})
    data = {
        ("dex_activity", "BTC"): SourceSeries("dex_activity", "BTC", [], "unavailable", "outage"),
        ("wikipedia", "BTC"): _ok_series("wikipedia"),
    }
    found, not_app, _ = discovery._gather("BTC", cfg, data, END, 7, 30, 3, applicable=lambda src, sym: True)
    assert not not_app
    assert [s for s, _, _ in found] == ["wikipedia"]


def test_only_low_breadth_sources_gives_none_via_aggregate():
    cfg = _v4_cfg(source_weights={"reddit": 100.0})
    wv = discovery.weights_for_day(cfg, END)
    found = [
        ("reddit", 100.0, DiscoverySource(source="reddit", change=50.0, as_of=END.isoformat(), state="low-breadth")),
    ]
    assert discovery._aggregate(found, [], wv, discovery.aggregate_view(cfg, END)) is None


def test_not_applicable_source_makes_zero_ledger_requests_via_gather():
    cfg = _v4_cfg(source_weights={"dex_activity": 40.0, "wikipedia": 60.0}, source_settings={})
    ledger_calls = 0

    class _NoCallDict(dict):
        def get(self, key, default=None):
            nonlocal ledger_calls
            if key[0] == "dex_activity":
                ledger_calls += 1
            return super().get(key, default)

    data = _NoCallDict({("wikipedia", "BTC"): _ok_series("wikipedia")})
    found, not_app, _ = discovery._gather("BTC", cfg, data, END, 7, 30, 3, applicable=lambda src, sym: False)
    assert ledger_calls == 0
    assert not_app == [("dex_activity", 40.0)]
    assert [s for s, _, _ in found] == ["wikipedia"]


def test_v3_coin_never_calls_the_applicability_or_breadth_callbacks_via_gather():
    cfg = v3_config()
    data = {(s, "BTC"): _ok_series(s) for s in discovery.series_names(cfg)}

    def boom(*args, **kwargs):
        raise AssertionError("v3 must never call breadth or applicable")

    found, not_app, _ = discovery._gather("BTC", cfg, data, END, 7, 30, 3, breadth=boom, applicable=boom)
    assert not not_app and len(found) > 0


def test_state_key_is_absent_from_rows_when_default():
    assert "state" in DiscoverySource.model_fields
    s_default = DiscoverySource(source="wikipedia", change=10.0, as_of=END.isoformat()).model_dump()
    assert "state" not in s_default
    s_lb = DiscoverySource(source="reddit", change=10.0, as_of=END.isoformat(), state="low-breadth").model_dump()
    assert s_lb["state"] == "low-breadth"

    c_default = DiscoveryCoin(
        symbol="BTC", change=10.0, raw_change=10.0, covered_weight=50.0, rising_weight=50.0,
        trigger=True, sources=[],
    ).model_dump()
    assert "not_applicable" not in c_default and "applicable_weight" not in c_default
