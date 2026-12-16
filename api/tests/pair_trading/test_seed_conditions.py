"""Conditions seed (Phase 08 Step D1): every designed state comes out, the earlier E2E facts are unchanged, `check()`
names a designed state that is removed, and off Windows the CoinGecko copies are skipped (never in clear text)."""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone

import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import budget, coingecko_store
from api.scripts.pair_trading_seed import collection, universe
from api.scripts.pair_trading_seed import conditions as conditions_seed
from api.scripts.pair_trading_seed import pair as pair_seed
from api.scripts.pair_trading_seed import screen as screen_seed
from api.scripts.pair_trading_seed import supply as supply_seed
from api.tests.pair_trading.cg_fakes import FakeCodec, RaisingCodec


class _NoDpapi(RaisingCodec):
    """DPAPI absent (Linux CI): every encryption fails."""
    def encode(self, data: bytes) -> bytes:
        raise OSError("DPAPI is not available")


def _seed_all(tmp_path_factory, name: str, on_windows: bool):
    mp = pytest.MonkeyPatch()
    from api.data import cache
    from api.data.pair_trading import identity, sources
    root = tmp_path_factory.mktemp(name)
    mp.setattr(cache, "CACHE_ROOT", root)
    cache.bootstrap_cache_dirs()
    mp.setenv(identity.ENV, str(root / "identity.json"))
    mp.setenv(sources.ENV, str(root / "sources.json"))
    mp.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    mp.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    mp.setattr(supply_seed, "ON_WINDOWS", True)
    screen.clear_cache()
    today = datetime.now(timezone.utc).date()
    facts = {"universe": universe.seed(today)}
    facts["collection"] = collection.seed(today)
    facts["screen"] = screen_seed.seed(today, facts)
    facts["pair"] = pair_seed.seed(today, facts)
    facts["supply"] = supply_seed.seed(today, facts)
    if not on_windows:
        mp.setattr(coingecko_store, "DEFAULT_CODEC", _NoDpapi())
    mp.setattr(conditions_seed, "ON_WINDOWS", on_windows)
    facts["conditions"] = conditions_seed.seed(today, facts)
    facts["root"] = root
    return facts, mp


@pytest.fixture(scope="module")
def seeded_facts(tmp_path_factory):
    facts, mp = _seed_all(tmp_path_factory, "seed-conditions", True)
    yield facts
    screen.clear_cache()
    mp.undo()


@pytest.fixture(autouse=True)
def _isolated(isolated_cache):
    yield


def test_every_designed_state_comes_out(seeded_facts):
    f = seeded_facts["conditions"]
    assert conditions_seed.check(f) == []
    assert f["coingecko_seeded"] is True and f["btc_1h"]["bars"] == 200 and f["rewritten_bars"] == 21


@pytest.mark.parametrize("path,value,name", [
    (("analytics", "btc", "1h"), ["ok", 123.0, None], "BTC 1h average equal to the hand figure"),
    (("analytics", "btc", "1d"), ["ok", 1.0, "x"], "short interval reads not-enough-history"),
    (("analytics", "share_left_out"), {"identity-unverified": 1, "no-market-data-source": 1},
     "a coin left out by a gap"),
    (("analytics", "without_trade_count"), 0, "a coin without trade count"),
    (("analytics", "aggregate"), [["TRX", "ok", 1.0], ["QZX", "ok", 1.0]],
     "aggregate price for the no-market coin only"),
    (("guarded_after",), {}, "guarded earlier facts unchanged"),
])
def test_check_names_a_removed_state(seeded_facts, path, value, name):
    f = copy.deepcopy(seeded_facts["conditions"])
    node = f
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = value
    assert conditions_seed.check(f) == [name]


class _NextHour(datetime):
    """The wall clock one hour later: the chain crossed an hour boundary after the screen seed wrote its bars."""
    @classmethod
    def now(cls, tz=None):
        return datetime.now(tz) + timedelta(hours=1)


def test_a_chain_that_crosses_the_hour_still_comes_out_as_designed(tmp_path_factory, monkeypatch):
    monkeypatch.setattr(pair_seed, "datetime", _NextHour)
    monkeypatch.setattr(conditions_seed, "datetime", _NextHour)
    facts, mp = _seed_all(tmp_path_factory, "seed-conditions-next-hour", True)
    try:
        assert pair_seed.check(facts["pair"]) == []
        assert conditions_seed.check(facts["conditions"]) == []
        assert facts["conditions"]["rewritten_bars"] == 21
    finally:
        screen.clear_cache()
        mp.undo()


def test_off_windows_without_dpapi_the_coingecko_copies_are_skipped_and_check_passes(tmp_path_factory):
    facts, mp = _seed_all(tmp_path_factory, "seed-conditions-nodpapi", False)
    try:
        f = facts["conditions"]
        assert f["coingecko_seeded"] is False and conditions_seed.check(f) == []
        cg = facts["root"] / "pair_trading" / "coingecko"
        assert not list((cg / "coingecko-global").glob("*.bin")) if (cg / "coingecko-global").exists() else True
    finally:
        screen.clear_cache()
        mp.undo()
