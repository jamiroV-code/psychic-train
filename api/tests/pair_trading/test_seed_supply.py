"""Supply seed (Phase 06 S2-H1/H3): every designed state comes out, the earlier E2E facts are unchanged, and `check()`
names a designed state that is removed. Fake codec for the CoinGecko supply member."""
from __future__ import annotations

import copy
from datetime import datetime, timezone

import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import budget, coingecko_store
from api.scripts.pair_trading_seed import collection, universe
from api.scripts.pair_trading_seed import pair as pair_seed
from api.scripts.pair_trading_seed import screen as screen_seed
from api.scripts.pair_trading_seed import supply as supply_seed
from api.tests.pair_trading.cg_fakes import FakeCodec


class _NoDpapi(FakeCodec):
    """The real codec off Windows for the supply member: DPAPI is not there. (The Phase 04 seed's own off-Windows
    branch reads `os.name`, so its CoinGecko copies keep the fake codec here.)"""
    def encode(self, data: bytes) -> bytes:
        if b'"dated-history"' in data:
            raise OSError("DPAPI is not available")
        return super().encode(data)


def _seed_all(tmp_path_factory, name: str, codec, on_windows: bool):
    mp = pytest.MonkeyPatch()
    from api.data import cache
    from api.data.pair_trading import identity, sources
    root = tmp_path_factory.mktemp(name)
    mp.setattr(cache, "CACHE_ROOT", root)
    cache.bootstrap_cache_dirs()
    mp.setenv(identity.ENV, str(root / "identity.json"))
    mp.setenv(sources.ENV, str(root / "sources.json"))
    mp.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    mp.setattr(coingecko_store, "DEFAULT_CODEC", codec)
    mp.setattr(supply_seed, "ON_WINDOWS", on_windows)
    screen.clear_cache()
    today = datetime.now(timezone.utc).date()
    facts = {"universe": universe.seed(today)}
    facts["collection"] = collection.seed(today)
    facts["screen"] = screen_seed.seed(today, facts)
    facts["pair"] = pair_seed.seed(today, facts)
    facts["supply"] = supply_seed.seed(today, facts)
    facts["root"] = root
    return facts, mp


@pytest.fixture(scope="module")
def seeded_facts(tmp_path_factory):
    facts, mp = _seed_all(tmp_path_factory, "seed-supply", FakeCodec(), True)
    yield facts
    screen.clear_cache()
    mp.undo()


@pytest.fixture(autouse=True)
def _isolated(isolated_cache):
    yield


def test_every_designed_state_comes_out(seeded_facts):
    f = seeded_facts["supply"]
    assert supply_seed.check(f) == []
    assert f["gap"]["days"] == 8 and f["fil"]["usd_value"] > 0


@pytest.mark.parametrize("path,value,name", [
    (("analytics", "kinds"), ["one-off", "step-change"], "each kind and as published"),
    (("analytics", "revisions"), ["added", "moved", "resized"], "all four revision kinds"),
    (("analytics", "gaps"), [], "archive gap"),
    (("analytics", "curation", "LTC"), "has-schedule", "one coin per curation reason"),
    (("analytics", "qnt"), ["unavailable-input", "ok"], "one window day missing (QNT)"),
    (("analytics", "fil", "usd_value"), ["ok", 20_000_000.0], "FIL event with all four measures equal to the hand figures"),
    (("guarded_after",), {}, "guarded earlier facts unchanged"),
])
def test_check_names_a_removed_state(seeded_facts, path, value, name):
    f = copy.deepcopy(seeded_facts["supply"])
    node = f
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = value
    assert supply_seed.check(f) == [name]



def test_off_windows_without_dpapi_the_supply_day_is_skipped_and_check_passes(tmp_path_factory):
    """CI (Linux): the DPAPI codec raises; no CoinGecko value is written in clear text and the curated, revision and
    gap states still come out."""
    facts, mp = _seed_all(tmp_path_factory, "seed-supply-nodpapi", _NoDpapi(), False)
    try:
        f = facts["supply"]
        assert f["supply_seeded"] is False and supply_seed.check(f) == []
        assert not list((facts["root"] / "pair_trading" / "supply" / "archive" / "coingecko-supply").rglob("*.json"))
    finally:
        screen.clear_cache()
        mp.undo()
