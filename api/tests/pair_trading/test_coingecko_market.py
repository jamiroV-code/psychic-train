"""`/conditions/market` and `/conditions/aggregate-prices` (Phase 08 CG3/CG5): dated CoinGecko figures, the 24 h
stale line, decrypt failure as `source-unavailable`, aggregate prices for no-market coins only, no mixing with
`/conditions`. Fixed clock, fake codec."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import coingecko_market as cgm
from api.analytics.pair_trading import conditions as cd
from api.analytics.pair_trading import screen
from api.data.pair_trading import coingecko_categories as cat, coingecko_global as gl
from api.data.pair_trading import coingecko_market_chart as mc, coingecko_store as st
from api.data.pair_trading import universe as universe_data
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.main import app
from api.routers.pair_trading import conditions as conditions_router
from api.tests.pair_trading import test_conditions_states as fx
from api.tests.pair_trading.cg_fakes import FakeCodec, RaisingCodec
from api.tests.pair_trading.fixtures.bars.helpers import install

client = TestClient(app)
FETCHED = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
UPDATED = int(FETCHED.timestamp()) - 600                  # CoinGecko's own time, 10 min before the fetch
GLOBAL = {"total_market_cap": {"usd": 3.1e12}, "total_volume": {"usd": 1.2e11},
          "market_cap_percentage": {"btc": 56.1, "eth": 12.0}, "market_cap_change_percentage_24h_usd": -1.25,
          "active_cryptocurrencies": 17000, "markets": 1300, "updated_at": UPDATED}


@pytest.fixture(autouse=True)
def _codec(monkeypatch):
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())
    screen.clear_cache()
    yield
    screen.clear_cache()


def _global_at(now):
    st.write(gl.SOURCE_ID, GLOBAL, fetched_at=FETCHED)
    return cgm.market(now).global_figures


def test_global_figures_are_dated_and_labelled_coingecko():
    g = _global_at(FETCHED)
    v = g.total_market_cap_usd
    assert v.state == "ok" and v.value == 3.1e12 and v.prov.source_id == "coingecko-global"
    assert v.prov.source_label == "CoinGecko global" and v.prov.observed_at == "2026-12-09T11:50:00Z"
    assert v.prov.fetched_at == "2026-12-09T12:00:00Z"
    assert [(s.coin_id, s.share_pct.value) for s in g.market_cap_shares] == [("btc", 56.1), ("eth", 12.0)]


def test_a_figure_exactly_24_hours_old_is_ok_and_one_second_more_is_stale():
    at = datetime.fromtimestamp(UPDATED, tz=timezone.utc)
    assert _global_at(at + timedelta(hours=24)).markets.state == "ok"
    late = _global_at(at + timedelta(hours=24, seconds=1)).markets
    assert late.state == "stale" and late.reason == "CoinGecko value older than 24 h" and late.value == 1300


def test_an_undecryptable_file_is_source_unavailable_never_zero(monkeypatch):
    st.write(gl.SOURCE_ID, GLOBAL, fetched_at=FETCHED)
    st.write(cat.SOURCE_ID, {"rows": []}, fetched_at=FETCHED)
    monkeypatch.setattr(st, "DEFAULT_CODEC", RaisingCodec())
    r = cgm.market(FETCHED)
    for v in (r.global_figures.total_market_cap_usd, r.global_figures.markets, r.categories_state):
        assert v.state == "source-unavailable" and v.value is None
        assert v.reason == "stored CoinGecko file unreadable"
    assert r.categories == []
    assert list(st.root(gl.SOURCE_ID).iterdir())                            # the file stays in place


def test_nothing_stored_reads_not_collected_yet():
    r = cgm.market(FETCHED)
    assert r.global_figures.total_volume_usd.state == "not-collected-yet" and r.categories_state.value is None


def test_categories_are_dated_by_their_own_update_time():
    st.write(cat.SOURCE_ID, {"rows": [{"id": "layer-1", "name": "Layer 1 (L1)", "market_cap": 2.5e12,
                                       "market_cap_change_24h": 0.8, "volume_24h": 9e10,
                                       "updated_at": "2026-12-09T11:50:00Z"},
                                      {"id": "meme-token", "name": "Meme", "market_cap": None,
                                       "market_cap_change_24h": -2.1, "volume_24h": 4e9, "updated_at": None}]},
             fetched_at=FETCHED)
    r = cgm.market(FETCHED + timedelta(hours=1))
    a, b = r.categories
    assert a.category_id == "layer-1" and a.name == "Layer 1 (L1)" and a.market_cap_usd.value == 2.5e12
    assert a.market_cap_usd.prov.observed_at == "2026-12-09T11:50:00Z"
    assert b.market_cap_usd.state == "missing" and b.market_cap_usd.value is None
    assert b.volume_24h_usd.prov.observed_at == "2026-12-09T12:00:00Z"         # no source time: fetch time
    assert r.categories_state.value == 2


def _universe():
    return PairUniverse(reason="snapshot", as_of="2026-12-09", memberships=None, coins=[
        UniverseRow(symbol="BTC", coin_id="bitcoin", name=None, market_cap_rank=1),
        UniverseRow(symbol="NMX", coin_id="nomarket-fixture", name=None, market_cap_rank=2),
        UniverseRow(symbol="UNV", coin_id="unverified-fixture", name=None, market_cap_rank=3)])


def _aggregate(tmp_path, monkeypatch, now):
    install(tmp_path, monkeypatch)
    for cid in ("bitcoin", "nomarket-fixture"):
        mc.store_latest(cid, {"prices": [(int(FETCHED.timestamp() * 1000), 1.25)]}, now=FETCHED)
        mc.store_history(cid, {"prices": [(int((FETCHED - timedelta(days=d)).timestamp() * 1000), 1.0)
                                          for d in (400, 2)], "market_caps": [], "total_volumes": []},
                         now=FETCHED)
    return cgm.aggregate_prices(now, universe=_universe())


def test_aggregate_price_only_for_no_market_coins(tmp_path, monkeypatch):
    r = _aggregate(tmp_path, monkeypatch, FETCHED)
    assert [c.coin_id for c in r.coins] == ["nomarket-fixture"]             # a verified market gets none
    p = r.coins[0].price_usd
    assert p.state == "ok" and p.value == 1.25 and p.prov.source_label == "CoinGecko aggregate"
    assert r.series_kind == "coingecko-aggregate-daily"


def test_latest_price_past_24_hours_is_stale_while_history_stays_dated_history(tmp_path, monkeypatch):
    r = _aggregate(tmp_path, monkeypatch, FETCHED + timedelta(hours=24, seconds=1))
    c = r.coins[0]
    assert c.price_usd.state == "stale" and c.price_usd.value == 1.25
    assert c.history_days == 2 and c.history_first == "2025-11-04" and c.history_last == "2026-12-07"


def test_conditions_numbers_are_unchanged_when_the_aggregate_store_holds_data(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, registry=fx._reg())
    fx._write()
    before = cd.build_conditions("1h", fx.NOW, universe=fx._universe()).model_dump(exclude={"generated_at"})
    screen.clear_cache()
    for cid in ("bitcoin", "a1", "nomarket"):
        mc.store_latest(cid, {"prices": [(int(fx.NOW.timestamp() * 1000), 999.0)]}, now=fx.NOW)
        mc.store_history(cid, {"prices": [(int(fx.NOW.timestamp() * 1000), 999.0)], "market_caps": [],
                               "total_volumes": [(int(fx.NOW.timestamp() * 1000), 1e12)]}, now=fx.NOW)
    after = cd.build_conditions("1h", fx.NOW, universe=fx._universe()).model_dump(exclude={"generated_at"})
    assert after == before


def test_routes_answer_through_the_app(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch)
    monkeypatch.setattr(conditions_router, "_now", lambda: FETCHED)
    monkeypatch.setattr(universe_data, "load", lambda today: _universe())
    st.write(gl.SOURCE_ID, GLOBAL, fetched_at=FETCHED)
    m = client.get("/api/pair-trading/conditions/market")
    assert m.status_code == 200 and m.json()["global_figures"]["markets"]["value"] == 1300
    a = client.get("/api/pair-trading/conditions/aggregate-prices")
    assert a.status_code == 200 and [c["coin_id"] for c in a.json()["coins"]] == ["nomarket-fixture"]
    assert a.json()["coins"][0]["price_usd"]["state"] == "not-collected-yet"
