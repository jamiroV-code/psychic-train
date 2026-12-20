"""WP1 Step 8: tests for the declarative 14-source catalog (FR-5, PL-1)."""
from __future__ import annotations

import pytest

from api.tests.analytics.attention.v3_config import v3_config
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_derived_weighted_sources_equal_todays_tuple_in_order():
    from api.data.attention import source_catalog as sc

    assert sc.V3_SOURCES == (
        "exchange_activity",
        "wikipedia",
        "trends",
        "reddit",
        "xsearch",
        "github_dev",
        "defillama",
    )


def test_derived_default_fetch_side_equals_todays_dict():
    from api.data.attention import source_catalog as sc

    assert sc.default_fetch_side() == {
        "exchange_activity": "github",
        "wikipedia": "github",
        "trends": "github",
        "reddit": "pc_side",
        "xsearch": "pc_side",
        "github_dev": "github",
        "defillama": "github",
    }


def test_derived_source_impls_equal_todays_dict():
    from api.data.attention import source_catalog as sc

    assert sc.source_impls_default() == {
        "xsearch": ("xsearch", "xsearch_web"),
        "reddit": ("reddit", "reddit_web", "reddit_stream", "reddit_live_browser", "reddit_live_gql", "reddit_monid"),
    }


def test_catalog_has_the_seven_later_ids():
    from api.data.attention import source_catalog as sc

    later = {"telegram_channels", "dex_activity", "perp_oi", "news_gov",
             "youtube_channels", "tiktok_rotated", "farcaster"}
    assert set(sc.KNOWN_SOURCES) - set(sc.V3_SOURCES) == later
    assert "perp_positioning" not in sc.KNOWN_SOURCES
    with pytest.raises(KeyError):
        sc.by_id("perp_positioning")


def test_early_eligible_is_exactly_the_seven_phase_1_to_3_slots():
    from api.data.attention import source_catalog as sc

    assert set(sc.EARLY_ELIGIBLE) == {
        "telegram_channels", "dex_activity", "perp_oi", "defillama", "github_dev", "news_gov", "farcaster",
    }


def test_late_sources_are_trends_wikipedia_youtube_tiktok_and_never_early():
    from api.data.attention import source_catalog as sc

    assert set(sc.LATE_SOURCES) == {"trends", "wikipedia", "youtube_channels", "tiktok_rotated"}
    assert not (set(sc.LATE_SOURCES) & set(sc.EARLY_ELIGIBLE))


def test_early_and_late_are_disjoint():
    from api.data.attention import source_catalog as sc

    assert not (set(sc.EARLY_ELIGIBLE) & set(sc.LATE_SOURCES))


def test_every_entry_names_its_stores_and_breadth_kind():
    from api.data.attention import source_catalog as sc

    assert len(sc.CATALOG) == 14
    for entry in sc.CATALOG:
        assert entry.stores, entry.id
        assert entry.breadth_kind in ("voices", "daily_count", None), entry.id
        assert entry.kind in ("slot", "series", "voices", "market"), entry.id


def test_v3_sources_are_always_applicable():
    from api.data.attention import source_catalog as sc

    for entry in sc.CATALOG:
        if entry.in_v3:
            assert entry.applicability == "always", entry.id
        if entry.applicability.startswith("map:"):
            assert entry.id not in sc.V3_SOURCES, entry.id


def test_catalog_module_is_pure():
    from api.data.attention import source_catalog as sc
    from api.tests.tooling_guards import test_pc_collector_guards as guards

    names = {p.name for p in guards.PURE_MODULES}
    assert "source_catalog.py" in names
    assert sc.__file__ is not None


def test_fetch_side_still_accepts_only_the_legacy_set():
    """PL-16: P3 — fetch_side validation keeps the legacy V3_SOURCES set until P3."""
    from api.analytics.attention import discovery

    cfg = v3_config()
    bad_cfg = {**cfg, "fetch_side": {**discovery.DEFAULT_FETCH_SIDE, "news_gov": "github"}}
    with pytest.raises(ValueError, match="fetch_side"):
        discovery.validate_config(bad_cfg)


def test_a_v3_config_naming_a_later_source_is_refused():
    from api.analytics.attention import discovery

    cfg = v3_config()
    bad_cfg = {
        **cfg,
        "source_weights": {**cfg["source_weights"], "news_gov": 0.0},
    }
    with pytest.raises(ValueError, match="source_settings|later source"):
        discovery.validate_config(bad_cfg)


def test_series_names_of_the_shipped_config_are_unchanged():
    from api.analytics.attention import discovery

    cfg = v3_config()
    impls = discovery.source_impls(cfg)
    assert {s: impls[s] for s in discovery.WEIGHTED_SOURCES} == {
        "exchange_activity": ("exchange_activity",),
        "wikipedia": ("wikipedia",),
        "trends": ("trends",),
        "reddit": ("reddit_live_browser", "reddit_live_gql", "reddit_web", "reddit_stream"),
        "xsearch": ("xsearch_web",),
        "github_dev": ("github_dev",),
        "defillama": ("defillama",),
    }
