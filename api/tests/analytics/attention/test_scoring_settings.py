"""WP3 Steps 25 & 36: per-source scoring_settings validation, version rules, and thresholds (AC-9, FR-1, FR-5)."""
from __future__ import annotations

from datetime import date

import pytest

from api.analytics.attention import discovery
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _v4_cfg(**overrides) -> dict:
    cfg = discovery.load_config()
    base = {
        **cfg,
        "weights_version": 4,
        "early_sources": ["github_dev", "defillama"],
        "weights_history": [
            {
                "weights_version": 3,
                "until": "2026-12-01",
                "source_weights": dict(cfg["source_weights"]),
                "source_groups": dict(cfg["source_groups"]),
                "early_sources": list(cfg["early_sources"]),
                "fallback_coverage_only": bool(cfg["fallback_coverage_only"]),
            }
        ],
        "source_settings": {
            "reddit": {"smoothing_k": 5.0, "rising_threshold_pct": 35.0, "breadth_floor": 8, "history_gate": "window_plus:7"},
            "trends": {"smoothing_k": 5.0, "history_gate": "fixed:90"},
        },
    }
    base.update(overrides)
    return base


def test_absent_source_settings_equal_todays_defaults():
    from api.data.attention import scoring_settings as ss

    cfg = discovery.load_config()
    s = ss.settings_for(cfg, "reddit")
    assert s == ss.SourceSettings(smoothing_k=0.0, rising_threshold_pct=None, breadth_floor=0, history_gate="fixed:90")
    assert ss.DEFAULTS == s


def test_settings_for_day_reads_the_version_in_force():
    cfg = _v4_cfg()
    discovery.validate_config(cfg)
    old_s = discovery.settings_for_day(cfg, date(2026, 12, 1))
    cur_s = discovery.settings_for_day(cfg, date(2026, 12, 2))
    assert old_s["reddit"].smoothing_k == 0.0 and old_s["reddit"].breadth_floor == 0
    assert cur_s["reddit"].smoothing_k == 5.0 and cur_s["reddit"].breadth_floor == 8


def test_weights_for_day_dict_is_unchanged():
    cfg = _v4_cfg()
    wv = discovery.weights_for_day(cfg, date(2026, 12, 2))
    assert set(wv) == {"weights_version", "source_weights", "source_groups", "early_sources", "fallback_coverage_only"}
    assert "source_settings" not in wv


@pytest.mark.parametrize("bad_settings, match", [
    ({"bogus_src": {"smoothing_k": 1.0}}, "unknown source"),
    ({"reddit": {"unknown_key": 1}}, "unknown key"),
    ({"reddit": {"smoothing_k": -0.1}}, "smoothing_k"),
    ({"reddit": {"smoothing_k": 50.1}}, "smoothing_k"),
    ({"reddit": {"smoothing_k": True}}, "smoothing_k"),
    ({"reddit": {"rising_threshold_pct": 0.5}}, "rising_threshold_pct"),
    ({"reddit": {"rising_threshold_pct": 200.5}}, "rising_threshold_pct"),
    ({"reddit": {"rising_threshold_pct": True}}, "rising_threshold_pct"),
    ({"reddit": {"breadth_floor": 1.5}}, "breadth_floor"),
    ({"reddit": {"breadth_floor": -1}}, "breadth_floor"),
    ({"reddit": {"breadth_floor": True}}, "breadth_floor"),
    ({"reddit": {"breadth_floor": 17}}, "breadth_floor|16"),
    ({"dex_activity": {"breadth_floor": 1}}, "daily_count arrives with P1"),
    ({"trends": {"breadth_floor": 1}}, "breadth_floor|breadth_kind"),
    ({"reddit": {"history_gate": "rolling:10"}}, "history_gate"),
    ({"reddit": {"history_gate": "fixed:51"}}, "scoring minimum|history_gate"),
    ({"exchange_activity": {"smoothing_k": 1.0}}, "exchange_activity"),
])
def test_validation_table(bad_settings, match):
    cfg = _v4_cfg(source_settings=bad_settings)
    with pytest.raises(ValueError, match=match):
        discovery.validate_config(cfg)


def test_early_set_rule_applies_only_to_versions_with_settings():
    cfg = discovery.load_config()
    v3_early = {**cfg, "early_sources": ["trends", "reddit", "xsearch"]}
    discovery.validate_config(v3_early)


def test_with_settings_early_set_must_be_within_the_seven_slots_and_exclude_late_sources():
    bad_late = _v4_cfg(early_sources=["trends"])
    with pytest.raises(ValueError, match="early_sources"):
        discovery.validate_config(bad_late)

    bad_non_early = _v4_cfg(early_sources=["reddit"])
    with pytest.raises(ValueError, match="early_sources"):
        discovery.validate_config(bad_non_early)

    ok = _v4_cfg(early_sources=["github_dev", "defillama"])
    discovery.validate_config(ok)


def test_with_settings_a_source_in_two_groups_is_refused_and_a_video_group_is_accepted():
    bad_dup = _v4_cfg(source_groups={"g1": ["reddit", "xsearch"], "g2": ["xsearch"]})
    with pytest.raises(ValueError, match="two groups"):
        discovery.validate_config(bad_dup)

    ok_vid = _v4_cfg(
        source_weights={**discovery.load_config()["source_weights"], "youtube_channels": 0.0, "tiktok_rotated": 0.0},
        source_groups={"video": ["youtube_channels", "tiktok_rotated"]},
    )
    discovery.validate_config(ok_vid)


def test_version_4_or_later_requires_source_settings():
    cfg = discovery.load_config()
    bad = {**cfg, "weights_version": 4}
    with pytest.raises(ValueError, match="source_settings"):
        discovery.validate_config(bad)


def test_later_ids_need_source_settings():
    cfg = discovery.load_config()
    bad = {**cfg, "source_weights": {**cfg["source_weights"], "news_gov": 0.0}}
    with pytest.raises(ValueError, match="source_settings"):
        discovery.validate_config(bad)


def test_unknown_top_level_keys_still_refused():
    cfg = discovery.load_config()
    with pytest.raises(ValueError, match="unknown keys"):
        discovery.validate_config({**cfg, "bogus_top_key": 1})


def test_threshold_lookup_falls_back_to_the_global_value():
    cfg = _v4_cfg(source_settings={"reddit": {"rising_threshold_pct": 35.0}})
    s_map = discovery.settings_for_day(cfg, date(2026, 12, 2))
    assert s_map["reddit"].rising_threshold_pct == 35.0
    assert s_map["wikipedia"].rising_threshold_pct is None


def test_35_percent_source_is_not_rising_at_20_percent_while_a_10_percent_source_is():
    from api.models.discovery import DiscoverySource

    found = [
        ("reddit", 50.0, DiscoverySource(source="reddit", change=20.0, as_of="2026-12-13")),
        ("wikipedia", 50.0, DiscoverySource(source="wikipedia", change=20.0, as_of="2026-12-13")),
    ]
    rising = discovery._rising_weight(found, {}, 10.0, {"reddit": 35.0})
    assert rising == 50.0


def test_rising_weight_uses_each_sources_own_threshold():
    from api.models.discovery import DiscoverySource

    found = [
        ("reddit", 40.0, DiscoverySource(source="reddit", change=35.0, as_of="2026-12-13")),
        ("xsearch", 60.0, DiscoverySource(source="xsearch", change=12.0, as_of="2026-12-13")),
    ]
    assert discovery._rising_weight(found, {}, 10.0, {"reddit": 35.0, "xsearch": 15.0}) == 40.0


def test_early_gate_uses_the_early_sources_own_threshold():
    from datetime import timedelta
    from api.data.attention.types import SourceSeries

    end = date(2026, 12, 13)
    pts_20 = [(end - timedelta(days=94 - i), 10.0 + (10.0 if i >= 88 else 0.0)) for i in range(95)]
    cfg = _v4_cfg(
        early_sources=["github_dev"],
        source_weights={"github_dev": 50.0, "wikipedia": 50.0},
        source_groups={},
        source_settings={"github_dev": {"rising_threshold_pct": 35.0}},
        rising_threshold_pct=10.0,
        trigger_pct=50.0,
    )
    data = {
        ("github_dev", "BTC"): SourceSeries("github_dev", "BTC", pts_20, "ok", ""),
        ("wikipedia", "BTC"): SourceSeries("wikipedia", "BTC", pts_20, "ok", ""),
    }
    # github_dev is +100% -> rising; now test +20% (below github_dev's 35% threshold)
    pts_small = [(end - timedelta(days=94 - i), 10.0 + (2.0 if i >= 88 else 0.0)) for i in range(95)]
    data[("github_dev", "BTC")] = SourceSeries("github_dev", "BTC", pts_small, "ok", "")
    res = discovery._coin("BTC", cfg, data, end, 7, 30, 3)
    assert res is not None and res[3] is False  # trigger False because early source github_dev < 35%
