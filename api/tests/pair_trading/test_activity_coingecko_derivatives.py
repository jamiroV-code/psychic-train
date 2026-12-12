"""CoinGecko row 3, `coingecko-derivatives` (Phase 04 Step CG5; P04-12, P04-14): one filtered request per page
(`coin_ids` only for coins with a verified perp row), a next page only after a full page of 250, allow-list on disk,
48 h pruning that never removes the newest copy. Fake ledger, MockTransport, fake codec; no network."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import activity_coingecko_derivatives as row3
from api.data.pair_trading import coingecko_client as cg
from api.data.pair_trading import coingecko_store as st
from api.tests.pair_trading.cg_fakes import FAKE_KEY, FakeCodec, client, ctx
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, _m, install

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
SID = "coingecko-derivatives"
# A documented-shape row (docs.coingecko.com /derivatives) with fields outside the allow-list.
FIXTURES = Path(__file__).parent / "fixtures" / "activity" / "coingecko"
ROW = json.loads((FIXTURES / "derivatives.json").read_text())[0]



def registry() -> dict:
    reg = copy.deepcopy(REGISTRY)
    reg["coins"]["solana"] = {"symbol": "SOL", "alt_ids": [], "lineage": [], "markets": [
        _m("binance-spot", "SOLUSDT", "USDT"), _m("binance-usdm", "SOLUSDT", "USDT", kind="perp"),
        _m("hyperliquid-perp", "SOL", "USDC", kind="perp")]}
    reg["coins"]["ethereum"] = {"symbol": "ETH", "alt_ids": [], "lineage": [], "markets": [
        _m("bybit-linear", "ETHUSDT", "USDT", kind="perp", status="unverified")]}
    return reg


def clock():
    return NOW.timestamp()


@pytest.fixture(autouse=True)
def _setup(request, tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    monkeypatch.setattr(row3, "_universe_ids", lambda today: {"solana", "ethereum", "bitcoin"})
    if not request.node.get_closest_marker("integration"):     # the owner-run live pin keeps the real Demo key
        monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())
    install(tmp_path, monkeypatch, registry=registry())
    yield
    screen.clear_cache()


def run(sizes: list[int], seen: list):
    def h(req: httpx.Request):
        seen.append(req)
        page = int(req.url.params["page"])
        n = sizes[page - 1] if page <= len(sizes) else 0
        return httpx.Response(200, json=[{**ROW, "symbol": f"S{page}-{i}"} for i in range(n)])
    return row3.collector_jobs()[0].run(ctx(clock, fetchers={SID: client(h)}))


def test_job_definition():
    (job,) = row3.collector_jobs()
    assert (job.name, job.host, job.cadence_s, job.priority) == (SID, "api.coingecko.com", 14400, 9)


def test_coingecko_params_projection_storage_lines():
    seen = []
    r = run([3], seen)
    assert r.ok and r.requests == 1
    assert dict(seen[0].url.params) == {"coin_ids": "solana", "exchange_ids": "binance_futures,bybit,hyperliquid",
                                        "contract_type": "perpetual", "per_page": "250", "page": "1"}
    assert seen[0].url.path == "/api/v3/derivatives" and seen[0].headers[cg.KEY_HEADER] == FAKE_KEY
    _, got = st.newest(SID)
    t = got.value["tickers"][0]
    assert set(t) == {"market", "exchange_id", "symbol", "index_id", "contract_type", "price", "index", "basis",
                      "funding_rate", "open_interest", "volume_24h", "last_traded_at"}
    assert "coin_id" not in t and "spread" not in t
    raw = next(st.root(SID).iterdir()).read_bytes()
    with pytest.raises(ValueError):
        json.loads(raw)


@pytest.mark.parametrize("sizes,pages", [([250, 249], 2), ([249], 1), ([250, 250, 0], 3)])
def test_a_full_page_asks_for_the_next(sizes, pages):
    seen = []
    run(sizes, seen)
    assert [int(r.url.params["page"]) for r in seen] == list(range(1, pages + 1))
    _, got = st.newest(SID)
    assert len(got.value["tickers"]) == sum(sizes) and got.value["pages"] == pages


def test_a_full_last_page_at_the_cap_is_named_never_trimmed_silently():
    from api.data.pair_trading import sources
    seen = []
    r = run([250] * row3.MAX_PAGES, seen)
    assert len(seen) == row3.MAX_PAGES == 5          # Main 04-12-26: 4 extra pages x 186 = 744 a month at most
    assert r.ok and "page cap" in sources._read_status(SID)["reason"]
    _, got = st.newest(SID)
    assert got.value["capped"] is True and got.value["pages"] == 5


def test_identity_symbol_forms():
    assert row3.identity_symbol("hyperliquid", "SOL-USD") == "SOL"
    assert row3.identity_symbol("hyperliquid", "SOL") is None
    assert row3.identity_symbol("binance_futures", "SOLUSDT") == "SOLUSDT"
    assert row3.identity_symbol("bybit", "SOLUSDT") == "SOLUSDT"


def test_prune_keeps_48h_and_never_the_newest():
    st.write(SID, {"tickers": []}, fetched_at=NOW - timedelta(hours=48))
    st.write(SID, {"tickers": []}, fetched_at=NOW - timedelta(hours=48, seconds=1))
    run([1], [])
    names = sorted(p.name for p in st.root(SID).iterdir())
    assert names == ["20261127T120000Z.bin", "20261129T120000Z.bin"]
    for p in st.root(SID).iterdir():
        p.unlink()
    st.write(SID, {"tickers": []}, fetched_at=NOW - timedelta(days=5))
    assert st.prune(SID, now=NOW) == 0                                      # the newest is never pruned


def test_coin_ids_are_universe_coins_with_a_verified_perp_row(monkeypatch):
    monkeypatch.setattr(row3, "_universe_ids", lambda today: {"bitcoin"})
    seen = []
    r = run([1], seen)
    assert seen == [] and r.detail == "no coin with a verified perp market"


def test_no_coin_with_a_verified_perp_row_sends_nothing(tmp_path, monkeypatch):
    reg = registry()
    for c in reg["coins"].values():
        c["markets"] = [m for m in c["markets"] if m["kind"] != "perp"]
    install(tmp_path, monkeypatch, registry=reg)
    seen = []
    r = run([1], seen)
    assert r.ok and seen == [] and r.detail == "no coin with a verified perp market"


@pytest.mark.integration
def test_live_shape_pin_owner_only():
    """Owner-run (CG6) with the Demo key set: one filtered row-3 call; the allow-listed fields exist."""
    import time

    from api.data.pair_trading import budget, collector
    c = collector.Context(clock=time.time, sleep=time.sleep, ledger=budget)
    r = cg.get(SID, "/derivatives", {**row3.BASE_PARAMS, "coin_ids": "bitcoin", "page": "1"}, ctx=c)
    assert r.ok, r.reason
    rows = json.loads(r.body)
    assert rows and set(row3.FIELDS) <= set(rows[0])
