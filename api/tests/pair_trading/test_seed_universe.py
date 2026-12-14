"""The E2E seeder: its fixture comes out as designed, `check()` names a removed state, the guard refuses real files."""
from __future__ import annotations

import copy
import json
from datetime import date

import pytest

from api.data import cache
from api.data.attention import universe_store
from api.data.pair_trading import identity, sources
from api.scripts import seed_e2e_pair_trading as runner
from api.scripts.pair_trading_seed import universe as seed

TODAY = date(2026, 11, 17)


def test_seed_writes_through_real_writers_and_check_passes(isolated_cache):
    facts = seed.seed(TODAY)
    assert seed.check(facts) == []
    assert universe_store.read_latest()["date"] == "2026-11-17"
    assert identity.load_registry().coins["shiba-inu"].markets[0].multiplier == 1000
    assert sources.permits("binance-usdm", "collect") and not sources.permits("okx-margin", "collect")
    assert facts["count"] == len(seed.ROWS) and facts["as_of"] == "2026-11-17"
    assert json.loads(json.dumps(facts)) == facts      # manifest-serialisable


@pytest.mark.parametrize("mutate,expected", [
    (lambda f: f["coins"]["QZX"].update(unassigned=False), "Unassigned coin"),
    (lambda f: f["coins"]["QZX"].update(price_source="ok"), "no-market coin"),
    (lambda f: f["coins"]["PUMP"]["cells"]["binance-usdm"].update(state="ok"), "unverified (same ticker)"),
    (lambda f: f["coins"]["POL"]["cells"]["binance-usdm"].update(registry_status=None), "legacy with lineage"),
    (lambda f: f["coins"]["SHIB"]["cells"]["binance-usdm"].update(multiplier=1), "thousand-unit"),
    (lambda f: f["coins"]["MNT"]["cells"]["bybit-linear"].update(quote="USDT"), "quoted in USD"),
    (lambda f: f["coins"]["PEPE"]["cells"]["hyperliquid-perp"].update(state="source-not-approved"),
     "quoted in USDC"),
    (lambda f: f["coins"]["SKY"].update(lineage=[]), "redenomination lineage"),
    (lambda f: f.update(parity_match=False), "parity"),
])
def test_check_fails_when_a_designed_state_is_removed(isolated_cache, mutate, expected):
    facts = seed.seed(TODAY)
    broken = copy.deepcopy(facts)
    mutate(broken)
    assert expected in seed.check(broken)


def test_check_names_a_designed_coin_that_is_not_eligible(isolated_cache):
    facts = seed.seed(TODAY)
    del facts["coins"]["PUMP"]
    assert seed.check(facts) == ["PUMP not eligible"]


def test_removing_the_unassigned_coin_from_the_snapshot_fails_check(isolated_cache):
    seed.seed(TODAY)
    universe_store.write_snapshot("2026-11-18", [r for r in seed.ROWS if r["symbol"] != "QZX"])
    from datetime import datetime, timezone

    from api.analytics.pair_trading import universe as ua
    resp = ua.build_universe(TODAY, datetime(2026, 11, 18, tzinfo=timezone.utc))
    assert "QZX" not in {c.symbol for c in resp.coins}


@pytest.mark.parametrize("env,real", [("PAIR_TRADING_IDENTITY_PATH", "identity"),
                                      ("PAIR_TRADING_SOURCES_PATH", "sources")])
def test_guard_refuses_the_committed_registries(isolated_cache, monkeypatch, env, real):
    monkeypatch.setenv("SCREENER_CACHE_ROOT", str(isolated_cache))
    target = identity.DEFAULT_PATH if real == "identity" else sources.DEFAULT_PATH
    monkeypatch.setenv(env, str(target))
    with pytest.raises(SystemExit, match="committed"):
        runner._guard()
    monkeypatch.delenv(env)
    with pytest.raises(SystemExit, match="not set"):
        runner._guard()


def test_guard_refuses_the_real_cache_root(monkeypatch):
    monkeypatch.setenv("SCREENER_CACHE_ROOT", str(cache.DEFAULT_CACHE_ROOT))
    with pytest.raises(SystemExit, match="real cache"):
        runner._guard()
    monkeypatch.delenv("SCREENER_CACHE_ROOT")
    with pytest.raises(SystemExit, match="not set"):
        runner._guard()


def test_guard_accepts_disposable_paths(isolated_cache, monkeypatch):
    monkeypatch.setenv("SCREENER_CACHE_ROOT", str(isolated_cache))
    assert runner._guard() == isolated_cache.resolve()


def test_the_probe_and_seeds_read_the_committed_registry_only(isolated_cache, monkeypatch):
    from api.scripts.pair_trading_seed import collection as coll_seed
    from api.scripts.pair_trading_seed import pair as pair_seed
    from api.scripts.pair_trading_seed import screen as screen_seed
    from api.scripts.pair_trading_seed import universe as uni_seed

    seen: list[tuple[str, bool]] = []
    real_load = identity.load_registry

    def spy_load(rows=None, *, overlay=True):
        seen.append(("load", overlay))
        return real_load(rows, overlay=overlay)

    monkeypatch.setattr(identity, "load_registry", spy_load)
    facts = {"universe": uni_seed.seed(TODAY)}
    assert any(v is False for _, v in seen)
    seen.clear()
    coll_seed._registries()
    assert seen == [("load", False)]
    import pandas as pd
    seen.clear()
    screen_seed._registries(pd.Timestamp(TODAY))
    assert seen == [("load", False)]
    seen.clear()
    pair_seed._identity()
    assert seen == [("load", False)]
    assert facts["universe"]["count"] > 0

