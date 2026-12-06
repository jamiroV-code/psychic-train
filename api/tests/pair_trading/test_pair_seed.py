"""Pair seed (Phase 04 Step F1): every designed state comes out, the facts the earlier E2E specs read are equal with
and without the Phase 04 call (F20), and `check()` names a state that is removed. Fake codec for CoinGecko files."""
from __future__ import annotations

import copy
from datetime import datetime, timezone

import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import budget, coingecko_store
from api.scripts.pair_trading_seed import collection, universe
from api.scripts.pair_trading_seed import pair as pair_seed
from api.scripts.pair_trading_seed import screen as screen_seed
from api.tests.pair_trading.cg_fakes import FakeCodec


@pytest.fixture(scope="module")
def seeded_facts(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    from api.data import cache
    from api.data.pair_trading import identity, sources
    root = tmp_path_factory.mktemp("seed-pair")
    mp.setattr(cache, "CACHE_ROOT", root)
    cache.bootstrap_cache_dirs()
    mp.setenv(identity.ENV, str(root / "identity.json"))
    mp.setenv(sources.ENV, str(root / "sources.json"))
    mp.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    mp.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    screen.clear_cache()
    today = datetime.now(timezone.utc).date()
    facts = {"universe": universe.seed(today)}
    facts["collection"] = collection.seed(today)
    facts["screen"] = screen_seed.seed(today, facts)
    without = pair_seed.guarded(facts)
    facts["pair"] = pair_seed.seed(today, facts)
    facts["without"] = without
    yield facts
    screen.clear_cache()
    mp.undo()


@pytest.fixture(autouse=True)
def _isolated(isolated_cache):
    yield


def test_seed_check_and_guarded_facts(seeded_facts):
    f = seeded_facts
    assert pair_seed.check(f["pair"]) == []
    assert f["pair"]["guarded_before"] == f["without"]
    assert f["pair"]["guarded_after"] == f["without"]                 # equal with and without the Phase 04 call
    two = f["pair"]["two_quote"]
    assert two["long"] == "AVAX" and two["short"] == "HBAR"
    assert two["fraction_0.5"] == pytest.approx(0.5 * two["long_change"] - 0.5 * two["short_change"])
    assert f["pair"]["gap"]["bars"] == 2 and f["pair"]["written"]["usdc-usd/15m"] > 0


@pytest.mark.parametrize("name,remove", [
    ("guarded earlier facts unchanged", lambda f: f["guarded_after"]["screen"].update(drawn=0)),
    ("designed gap band", lambda f: f["analytics"].update(gap_starts=[])),
    ("anchor-not-covered pair", lambda f: f["analytics"].update(not_covered=["ok", ""])),
    ("not-enough-history leg", lambda f: f["analytics"].update(short_history=["ok", "ok"])),
    ("15m inset", lambda f: f["analytics"].update(inset_values=0)),
    ("stale CoinGecko copy", lambda f: f["analytics"].update(short_rows=[])),
    ("unmatched derivative (identity-unverified)",
     lambda f: f["analytics"].update(rows=[r for r in f["analytics"]["rows"] if r[5] != "identity-unverified"])),
])
def test_check_fails_when_designed_state_removed(seeded_facts, name, remove):
    broken = copy.deepcopy(seeded_facts["pair"])
    remove(broken)
    assert pair_seed.check(broken) == [name]
