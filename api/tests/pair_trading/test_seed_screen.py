"""Screen seed (Phase 03 Steps E1, CM9): every designed state comes out, Phase 01 facts are guarded, and `check()`
names a state that is removed."""
from __future__ import annotations

import copy
from datetime import datetime, timezone

import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import bar_store, budget
from api.scripts.pair_trading_seed import collection, universe
from api.scripts.pair_trading_seed import screen as screen_seed


@pytest.fixture(scope="module")
def seeded_facts(tmp_path_factory):
    """One seed for the module (it writes ~45k bars): a module-scoped redirect of the cache and registries."""
    mp = pytest.MonkeyPatch()
    from api.data import cache
    from api.data.pair_trading import identity, sources
    root = tmp_path_factory.mktemp("seed-screen")
    mp.setattr(cache, "CACHE_ROOT", root)
    cache.bootstrap_cache_dirs()
    mp.setenv(identity.ENV, str(root / "identity.json"))
    mp.setenv(sources.ENV, str(root / "sources.json"))
    mp.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    screen.clear_cache()
    today = datetime.now(timezone.utc).date()
    facts = {"universe": universe.seed(today)}
    assert universe.check(facts["universe"]) == []
    facts["collection"] = collection.seed(today)
    phase02_shib = bar_store.read_bars("shiba-inu", "1m", *_today_span(today))
    facts["screen"] = screen_seed.seed(today, facts)
    facts["shib_after"] = bar_store.read_bars("shiba-inu", "1m", *_today_span(today))
    facts["shib_before"] = phase02_shib
    yield facts
    screen.clear_cache()
    mp.undo()


def _today_span(today):
    import pandas as pd
    t = pd.Timestamp(today, tz="UTC")
    return t, t + pd.Timedelta(days=1)


@pytest.fixture(autouse=True)
def _isolated(isolated_cache):
    yield


def test_seed_check_names_missing_state_and_guards_phase01_facts(seeded_facts):
    f = seeded_facts
    assert screen_seed.check(f["screen"], f["universe"]) == []
    assert f["screen"]["phase01_before"] == f["screen"]["phase01_after"]
    assert f["universe"]["count"] == len(universe.ROWS) + len(screen_seed.COINS)
    assert f["shib_after"].gaps == f["shib_before"].gaps and len(f["shib_after"].frame) == len(f["shib_before"].frame)


@pytest.mark.parametrize("name,remove", [
    ("late-start coin", lambda f: f["screen"]["own_start"].pop("LTC")),
    ("anchor-not-covered coin (listing unknown)", lambda f: f["screen"]["states"].update(ZEC="ok")),
    ("conversion-unavailable coin", lambda f: f["screen"]["anchor_b_states"].update(HBAR="ok")),
    ("identity-unverified coin", lambda f: f["screen"]["states"].update(XMR="ok")),
    ("gapped coin", lambda f: f["screen"]["gap_nulls"].update(BCH=0)),
    ("clipped outlier coin", lambda f: f["screen"]["max"].update(ZRO=0.1)),
    ("co-movement not-enough-history (575/720)", lambda f: f["co_movement"]["rows"]["ADA"].update(state="ok")),
    ("manifest value (US dollars)", lambda f: f["screen"].update(usd=0.5)),
    ("Phase 01 facts unchanged", lambda f: f["phase01_after"].update(unassigned_count=9)),
])
def test_check_fails_when_designed_state_removed(seeded_facts, name, remove):
    broken = copy.deepcopy(seeded_facts["screen"])
    remove(broken)
    assert screen_seed.check(broken) == [name]
