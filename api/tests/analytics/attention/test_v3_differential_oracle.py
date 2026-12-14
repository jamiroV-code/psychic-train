"""WP3 Step 32a: differential oracle against frozen v3 _coin (AC-1, P0-1.8)."""
from __future__ import annotations

import hashlib
import random
from datetime import date, timedelta
from pathlib import Path

import pytest

from api.analytics.attention import discovery
from api.data.attention.types import SourceSeries
from api.models.discovery import DiscoverySource
from api.tests.analytics.attention import v3_oracle
from api.tests.network_guard import deny_network

ORACLE_SHA256 = "0bf5805c35fb20df97f752dafdeab01204bc43a563281cbeff1eec1c9e4bc8de"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_oracle_file_is_the_base_text():
    path = Path(v3_oracle.__file__)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == ORACLE_SHA256


def _synth_world(rng: random.Random):
    end = date(2026, 12, 13)
    window = rng.choice((7, 30, 90))
    recent = 7
    max_lag = 3
    all_srcs = list(v3_oracle.WEIGHTED_SOURCES)
    chosen = rng.sample(all_srcs, rng.randint(1, len(all_srcs)))
    weights = {s: float(rng.choice((0, 10, 15, 20, 25))) for s in chosen}
    if sum(weights.values()) <= 0:
        weights[chosen[0]] = 20.0
    groups = {"g1": rng.sample(chosen, min(2, len(chosen)))} if rng.random() < 0.5 else {}
    early = [rng.choice(chosen)] if rng.random() < 0.5 else []
    fb_cov = rng.choice((True, False))

    cfg = {
        "weights_version": 3,
        "source_weights": weights,
        "source_groups": groups,
        "early_sources": early,
        "fallback_coverage_only": fb_cov,
        "exchange_sub_weights": {"binance": 40, "coinbase": 25, "kraken": 15, "hyperliquid": 20},
        "rising_threshold_pct": rng.choice((10.0, 25.0)),
        "trigger_pct": 60.0,
        "min_covered_weight": rng.choice((0.0, 40.0)),
        "x_discovery_mode": rng.choice(("window", "rotation")),
        "x_rotation_points": 3,
        "x_rotation_max_lag_days": 7,
        "source_impl": (
            {"reddit": rng.choice((["reddit_web", "reddit"], ["reddit_stream", "reddit"])),
             "xsearch": rng.choice((["xsearch_web", "xsearch"], ["xsearch"]))}
            if rng.random() < 0.5 else {}
        ),
        "weights_history": [
            {
                "weights_version": 2,
                "until": "2026-12-01",
                "source_weights": weights,
                "source_groups": {},
                "early_sources": [],
                "fallback_coverage_only": not fb_cov,
            }
        ],
    }
    scored_day = end if rng.random() < 0.8 else date(2026, 11, 20)
    data: dict[tuple[str, str], SourceSeries] = {}
    stores = [
        "wikipedia", "trends", "reddit", "reddit_web", "reddit_stream",
        "xsearch", "xsearch_web", "github_dev", "defillama",
        "exchange_volume", "coinbase_volume", "kraken_volume", "hyperliquid_volume", "coingecko",
    ]
    for st in stores:
        lag = rng.randint(0, 4)
        pts = []
        base_mode = rng.choice(("pos", "zero", "neg"))
        for i in range(110):
            d = scored_day - timedelta(days=109 - i + lag)
            if rng.random() < 0.08:
                continue
            if base_mode == "zero" and i < 100:
                val = 0.0
            elif base_mode == "neg" and i < 100:
                val = -1.0
            else:
                val = rng.uniform(1.0, 100.0)
            pts.append((d, val))
        state = rng.choice(("ok", "ok", "ok", "insufficient-history", "unavailable"))
        data[(st, "BTC")] = SourceSeries(st, "BTC", pts, state, "")
    frozen = (
        {"trends": DiscoverySource(source="trends", change=round(rng.uniform(-50, 150), 2), as_of=scored_day.isoformat())}
        if rng.random() < 0.35 else None
    )
    return cfg, data, scored_day, recent, window, max_lag, frozen


def test_oracle_and_live_agree_over_synthetic_worlds():
    rng = random.Random(20261214)
    for _ in range(500):
        cfg, data, day, recent, window, max_lag, frozen = _synth_world(rng)
        exp = v3_oracle._coin("BTC", cfg, data, day, recent, window, max_lag, frozen)
        got = discovery._coin("BTC", cfg, data, day, recent, window, max_lag, frozen)
        if exp is None:
            assert got is None
        else:
            assert got is not None
            assert got[:4] == exp[:4] and got[5] == exp[5]
            assert len(got[4]) == len(exp[4])
            for g_src, e_src in zip(got[4], exp[4]):
                assert (g_src.source, g_src.change, g_src.as_of, g_src.coverage_only) == (
                    e_src.source, e_src.change, e_src.as_of, e_src.coverage_only,
                )


def test_worlds_set_no_new_keys():
    rng = random.Random(99)
    cfg, data, day, recent, window, max_lag, frozen = _synth_world(rng)
    res = discovery._coin("BTC", cfg, data, day, recent, window, max_lag, frozen)
    if res is not None:
        for s in res[4]:
            assert set(s.model_dump()) == {"source", "change", "as_of", "members", "coverage_only"}


def test_oracle_agrees_after_wp1_to_wp8():
    rng = random.Random(20261214)
    for _ in range(500):
        cfg, data, day, recent, window, max_lag, frozen = _synth_world(rng)
        settings = discovery.settings_for_day(cfg, day)
        assert all(
            s.smoothing_k == 0.0 and s.rising_threshold_pct is None and s.breadth_floor == 0 and s.history_gate == "fixed:90"
            for s in settings.values()
        )
        exp = v3_oracle._coin("BTC", cfg, data, day, recent, window, max_lag, frozen)
        got = discovery._coin(
            "BTC",
            cfg,
            data,
            day,
            recent,
            window,
            max_lag,
            frozen,
            breadth=lambda src, sym, d: None,
            applicable=lambda src, sym: True,
        )
        if exp is None:
            assert got is None
        else:
            assert got is not None
            assert got[:4] == exp[:4] and got[5] == exp[5]
            assert [(s.source, s.change, s.as_of, s.coverage_only) for s in got[4]] == [
                (s.source, s.change, s.as_of, s.coverage_only) for s in exp[4]
            ]
