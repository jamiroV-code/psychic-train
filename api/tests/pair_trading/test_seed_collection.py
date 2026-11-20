"""Collection seed (Phase 02 Step H1): every designed state comes out, and `check()` names one that is removed."""
from __future__ import annotations

import copy
from datetime import datetime, timezone

import pytest

from api.data.pair_trading import budget
from api.scripts.pair_trading_seed import collection, universe


@pytest.fixture
def facts(isolated_cache, monkeypatch):
    monkeypatch.setattr(budget, "SHARES_PATH", budget.DEFAULT_SHARES_PATH)
    today = datetime.now(timezone.utc).date()
    assert universe.check(universe.seed(today)) == []
    return collection.seed(today)


def test_seed_comes_out_as_designed(facts):
    assert collection.check(facts) == []
    assert facts["usd"]["shiba-inu"]["states"] == ["conversion-unavailable", "ok"]


@pytest.mark.parametrize("name,remove", [
    ("missing conversion bar", lambda f: f["usd"]["shiba-inu"].update(states=["ok"])),
    ("two-bar gap", lambda f: f["usd"]["shiba-inu"].update(gaps=0)),
    ("verified coin without bars", lambda f: f.update(no_bars_coin="ok")),
    ("halted host", lambda f: f["budget"]["api.bybit.com"].update(halted=False)),
    ("USDC-quoted coin converted", lambda f: f["usd"]["pepe"].update(fx_source_id=None)),
    ("collector heartbeat", lambda f: f.update(collector="not-started")),
])
def test_check_fails_when_designed_state_removed(facts, name, remove):
    broken = copy.deepcopy(facts)
    remove(broken)
    assert collection.check(broken) == [name]
