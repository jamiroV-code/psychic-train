"""WP0 Step 2: v4 config, four shadow profiles, and AC-9 validator refusals."""
from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path

import pytest

from api.analytics.attention import discovery
from api.data.attention import source_catalog
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)

DATA_DIR = Path(discovery.__file__).resolve().parents[2] / "data"
V4_PATH = DATA_DIR / "discovery_v4.json"
SHADOW_DIR = DATA_DIR / "discovery_shadow"
SHADOW_PROFILES = ("v4_live", "v4_challenger_bayes", "v4_equal_weight", "v4_early_only")

EXPECTED_V4_WEIGHTS = {
    "telegram_channels": 16,
    "dex_activity": 14,
    "perp_oi": 12,
    "exchange_activity": 10,
    "defillama": 8,
    "github_dev": 8,
    "news_gov": 8,
    "trends": 5,
    "wikipedia": 4,
    "farcaster": 4,
    "youtube_channels": 3,
    "tiktok_rotated": 2,
    "reddit": 6,   # Q6 B (owner 20-12-26): Reddit through Monid
    "xsearch": 0,
}

EXPECTED_EARLY = [
    "telegram_channels",
    "dex_activity",
    "perp_oi",
    "defillama",
    "github_dev",
    "news_gov",
    "farcaster",
]



def test_discovery_v4_loads_and_matches_b6():
    cfg = discovery.load_config(V4_PATH)
    assert cfg["weights_version"] == 4
    assert cfg["source_weights"] == EXPECTED_V4_WEIGHTS
    assert sum(cfg["source_weights"].values()) == 100
    assert cfg["source_groups"] == {
        "search": ["trends", "wikipedia"],
        "video": ["youtube_channels", "tiktok_rotated"],
    }
    assert cfg["early_sources"] == EXPECTED_EARLY
    assert cfg["fallback_coverage_only"] is True
    assert discovery.source_impls(cfg)["github_dev"] == ("github_dev_ev",)
    assert discovery.source_impls(cfg)["perp_oi"] == ("perp_oi_binance", "perp_oi_hyperliquid", "perp_oi_cex")
    assert discovery.source_impls(cfg)["telegram_channels"] == ("telegram_channels",)
    assert discovery.source_impls(cfg)["news_gov"] == ("news_gov",)
    assert discovery.source_impls(cfg)["dex_activity"] == ("dex_activity",)


@pytest.mark.parametrize("profile", SHADOW_PROFILES, ids=SHADOW_PROFILES)
def test_shadow_profile_loads_and_matches_d3_3(profile):
    path = SHADOW_DIR / f"{profile}.json"
    assert path.exists(), f"missing shadow profile config {path}"
    cfg = discovery.load_config(path)
    v4 = discovery.load_config(V4_PATH)
    assert cfg["weights_version"] == 4
    assert cfg["source_settings"] == v4["source_settings"]
    if profile == "v4_live":
        assert cfg["source_weights"] == v4["source_weights"]
    elif profile == "v4_equal_weight":
        # Equal weights at the same total as v4 (covered weight is absolute and the floor is 30;
        # weight 1 each would cap covered weight at 12, so the profile could never flag).
        active = [w for w in v4["source_weights"].values() if w > 0]
        eq_mean = round(sum(active) / len(active), 4)
        for k, w in v4["source_weights"].items():
            assert cfg["source_weights"][k] == pytest.approx(eq_mean if w > 0 else 0, abs=1e-4)
        assert sum(cfg["source_weights"].values()) >= cfg["min_covered_weight"]
    elif profile == "v4_early_only":
        for k, w in v4["source_weights"].items():
            assert cfg["source_weights"][k] == (w if k in EXPECTED_EARLY else 0)
    elif profile == "v4_challenger_bayes":
        active = [w for w in v4["source_weights"].values() if w > 0]
        eq_mean = sum(active) / len(active)
        for k, w in v4["source_weights"].items():
            expected = round(0.5 * w + 0.5 * eq_mean, 4) if w > 0 else 0
            assert cfg["source_weights"][k] == pytest.approx(expected, abs=1e-4)


def test_shipped_discovery_json_is_v4_with_v3_until_the_switch_day():
    """Owner switch 2026-12-20: discovery.json is discovery_v4.json with v3 scoring every day up to 2026-12-19."""
    shipped = json.loads((DATA_DIR / "discovery.json").read_text())
    v4 = json.loads(V4_PATH.read_text())
    assert shipped["weights_version"] == 4 and shipped["source_weights"] == EXPECTED_V4_WEIGHTS
    assert [(h["weights_version"], h["until"]) for h in shipped["weights_history"]] == [
        (1, "2026-10-21"), (2, "2026-10-26"), (3, "2026-12-19")]
    v4["weights_history"][-1]["until"] = "2026-12-19"
    assert shipped == v4
    cfg = discovery.load_config()
    assert discovery.weights_for_day(cfg, date(2026, 12, 19))["weights_version"] == 3
    assert discovery.weights_for_day(cfg, date(2026, 12, 20))["weights_version"] == 4


@pytest.mark.parametrize(
    "mutator, match",
    [
        (lambda c: c["source_weights"].__setitem__("unknown_src", 5), "unknown key"),
        (lambda c: c["source_groups"].__setitem__("dup", ["trends"]), "two groups"),
        (lambda c: c.__setitem__("early_sources", ["exchange_activity"]), "EARLY_ELIGIBLE"),
        (lambda c: c.__setitem__("early_sources", ["trends"]), "late source"),
        (lambda c: c.__setitem__("early_sources", ["youtube_channels"]), "late source"),
        (lambda c: c["source_settings"]["telegram_channels"].__setitem__("smoothing_k", 51), "smoothing_k"),
        (lambda c: c["source_settings"]["telegram_channels"].__setitem__("rising_threshold_pct", 201), "rising_threshold_pct"),
        (lambda c: c["source_settings"]["dex_activity"].__setitem__("breadth_floor", 101), "breadth_floor"),
        (lambda c: c["source_settings"]["telegram_channels"].__setitem__("end_date", "not-a-date"), "end_date"),
    ],
    ids=[
        "unknown-source",
        "overlapping-groups",
        "early-outside-seven",
        "late-trends-in-early",
        "late-youtube-in-early",
        "k-out-of-range",
        "threshold-out-of-range",
        "floor-out-of-range",
        "bad-end-date",
    ],
)
def test_ac9_validator_refusals(mutator, match):
    cfg = copy.deepcopy(discovery.load_config(V4_PATH))
    mutator(cfg)
    with pytest.raises(ValueError, match=match):
        discovery.validate_config(cfg)


def test_end_date_valid_in_v4_settings():
    cfg = copy.deepcopy(discovery.load_config(V4_PATH))
    cfg["source_settings"]["farcaster"]["end_date"] = "2026-12-31"
    validated = discovery.validate_config(cfg)
    assert discovery.settings_for_day(validated, discovery.date(2026, 12, 17))["farcaster"].end_date == discovery.date(2026, 12, 31)
