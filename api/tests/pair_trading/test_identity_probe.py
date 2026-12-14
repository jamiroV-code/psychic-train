"""Owner-PC identity probe v2 on recorded response shapes (httpx MockTransport). No network; one opt-in shape pin.

Phase 02 Step 0.10 (contracts REF 5 rules 2, 9-12): per-exchange CoinGecko tickers with paging, the Hyperliquid quote
from its contract page, the eligible list as coin set, the perp rules 9 and 10, `differences()` and `apply_approved()`.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from api.data.pair_trading import identity, sources
from api.data.pair_trading.universe import PairUniverse, UniverseRow
from api.models.pair_trading.universe import Evidence
from api.scripts import pair_trading_identity_probe as probe

FX = Path(__file__).parent / "fixtures" / "identity" / "probe"
REGISTRY = {"as_of": "2026-11-17", "status": "proposed", "references": {}, "coins": {
    "polygon-ecosystem-token": {"symbol": "POL", "alt_ids": [], "markets": [],
                                "lineage": [{"prior_symbol": "MATIC", "change": "rename", "ratio": None,
                                             "effective_date": None, "evidence": {"ref": "REF 5 rule 7"}}]},
    "shiba-inu": {"symbol": "SHIB", "alt_ids": [], "markets": [], "lineage": []},
    "pump-fun": {"symbol": "PUMP", "alt_ids": [], "markets": [], "lineage": []},
    "binancecoin": {"symbol": "BNB", "alt_ids": [], "markets": [], "lineage": []},
}}
T0 = "2026-11-19T10:00:05Z"


def _fx(name: str):
    return json.loads((FX / name).read_text())


def _fx_or(name: str, default):
    return _fx(name) if (FX / name).exists() else default


class Recorder:
    """Routes each request to its recorded shape. `override(request)` may answer first (paging, errors)."""

    def __init__(self, rate_limit_host: str | None = None, override=None):
        self.calls: list[str] = []
        self.requests: list[httpx.Request] = []
        self.rate_limit_host = rate_limit_host
        self.override = override

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = request.url
        self.calls.append(f"{url.host}{url.path}")
        self.requests.append(request)
        if url.host == self.rate_limit_host:
            return httpx.Response(429, json={"status": "rate limited"})
        if self.override:
            r = self.override(request)
            if r is not None:
                return r
        p = url.path
        if url.host == "api.binance.com":
            if p == "/api/v3/ticker/price":
                return httpx.Response(200, json=_fx("binance_spot_ticker_price.json"))
            return httpx.Response(200, json=_fx("binance_spot_exchangeInfo.json"))
        if url.host == "fapi.binance.com":
            if p == "/fapi/v1/constituents":
                sym = url.params["symbol"]
                return httpx.Response(200, json=_fx_or(f"binance_usdm_constituents_{sym}.json",
                                                       {"symbol": sym, "time": 0, "constituents": []}))
            if p == "/fapi/v1/premiumIndex":
                return httpx.Response(200, json=_fx("binance_usdm_premiumIndex.json"))
            return httpx.Response(200, json=_fx("binance_usdm_exchangeInfo.json"))
        if url.host == "api.bybit.com":
            if p == "/v5/market/index-price-components":
                name = url.params["indexName"]
                return httpx.Response(200, json=_fx_or(f"bybit_index_components_{name}.json",
                                                       {"retCode": 0, "result": {"indexName": name, "components": []}}))
            if p == "/v5/market/tickers":
                assert url.params["category"] == "spot"
                return httpx.Response(200, json=_fx("bybit_spot_tickers.json"))
            return httpx.Response(200, json=_fx(f"bybit_{url.params['category']}.json"))
        if url.host == "api.hyperliquid.xyz":
            kind = json.loads(request.content)["type"]
            return httpx.Response(200, json=_fx(f"hyperliquid_{kind}.json"))
        if url.host == "api.coingecko.com":
            cid = p.split("/")[-2]
            assert p.endswith("/tickers") and "," not in url.params["exchange_ids"]
            name = f"coingecko_tickers_{cid}_{url.params['exchange_ids']}_{url.params['page']}.json"
            return httpx.Response(200, json=_fx_or(name, {"name": cid, "tickers": []}))
        return httpx.Response(404)


@pytest.fixture
def registry(tmp_path, monkeypatch):
    p = tmp_path / "identity-probe.json"
    p.write_text(json.dumps(REGISTRY))
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(p))
    monkeypatch.delenv(probe.COINGECKO_KEY_ENV, raising=False)       # keyless unless a test sets the key
    return p


def _no_universe(_today):
    return PairUniverse(reason="missing", as_of=None, coins=[], memberships=None)


def _run(rec: Recorder, **kw):
    kw.setdefault("universe_loader", _no_universe)
    return probe.run(factory=lambda: httpx.Client(transport=httpx.MockTransport(rec)), sleep=lambda _s: None, **kw)


def _rows(doc):
    return {c: {(m["source_id"], m["market"]): m for m in v["markets"]} for c, v in doc["coins"].items()}


# --- end to end on recorded shapes -------------------------------------------------------------------------------

def test_proposal_and_report_are_written_under_the_cache_root_only(registry, isolated_cache):
    before = hashlib.sha256(registry.read_bytes()).hexdigest()
    rec = Recorder()
    out = _run(rec)
    assert out.is_relative_to(isolated_cache / "pair_trading" / "identity_probe")
    assert sorted(p.name for p in out.iterdir()) == ["proposal.json", "report.md"]
    assert hashlib.sha256(registry.read_bytes()).hexdigest() == before          # never edits the registry
    assert len([c for c in rec.calls if c.startswith("api.coingecko.com")]) == 8    # 4 coins x 2 exchanges, 1 page
    doc = json.loads((out / "proposal.json").read_text())
    assert doc["status"] == "proposed" and doc["stopped"] is None and doc["refused"] == []
    assert doc["calls"]["api.coingecko.com"] == 8
    assert doc["calls"]["fapi.binance.com"] == 1 + 2 + 1      # exchangeInfo, two constituents, premiumIndex
    rows = _rows(doc)

    pol = rows["polygon-ecosystem-token"]
    assert pol[("binance-spot", "POLUSDT")]["status"] == "verified"           # venue lists it + mapping names it
    assert pol[("binance-spot", "POLUSDT")]["evidence"]["method"] == "third-party-mapping"
    assert pol[("bybit-spot", "POLUSDT")]["status"] == "verified"
    assert pol[("hyperliquid-perp", "POL")]["status"] == "unverified"         # no rule-9 perp for POL
    assert pol[("hyperliquid-perp", "POL")]["quote"] == "USDT"                # rule 11
    assert pol[("binance-spot", "MATICUSDT")]["status"] == "legacy"           # lineage prior symbol

    shib = rows["shiba-inu"]
    assert shib[("binance-spot", "SHIBUSDT")]["status"] == "verified"
    um = shib[("binance-usdm", "1000SHIBUSDT")]
    assert (um["status"], um["multiplier"], um["evidence"]["method"], um["flags"]) == (
        "verified", 1000, "venue-field", [])
    assert um["evidence"]["ref"] == "https://fapi.binance.com/fapi/v1/constituents?symbol=1000SHIBUSDT"
    assert um["listing_start"] == {"date": "2021-05-03", "at": "2021-05-03T00:00:00Z", "basis": "venue-onboard-field"}
    assert um["depends_on"] == [["shiba-inu", "binance-spot", "SHIBUSDT"]]   # linked spot row proposed this run
    bl = shib[("bybit-linear", "SHIB1000USDT")]
    assert (bl["status"], bl["multiplier"], bl["evidence"]["method"]) == ("verified", 1000, "venue-field")
    hl = shib[("hyperliquid-perp", "kSHIB")]
    assert (hl["status"], hl["multiplier"], hl["evidence"]["method"], hl["quote"]) == (
        "verified", 1000, "price-consistency", "USDT")
    assert ["shiba-inu", "binance-spot", "SHIBUSDT"] in hl["depends_on"]
    assert ("binance-spot", "SHIBBTC") not in shib and ("binance-usdm", "SHIBUSDT_251226") not in shib

    pump = rows["pump-fun"]
    assert pump[("binance-usdm", "PUMPUSDT")]["status"] == "unverified"       # constituents name no verified spot
    assert any("no index constituent" in f for f in pump[("binance-usdm", "PUMPUSDT")]["flags"])
    assert ("bybit-linear", "PUMPFUNUSDT") not in pump                        # different base: owner adds by review
    report = (out / "report.md").read_text()
    assert "proposal only" in report and "pump-fun" in report


def test_coin_missing_from_the_coin_detail_list_is_verified_from_the_exchange_list(registry, isolated_cache):
    """BNB shape (real run 2026-11-19): the per-exchange list for `binancecoin` names the coin `bnb`, a second
    CoinGecko id form. The row is verified through that id, which is proposed as an `alt_id` the row depends on."""
    doc = json.loads((_run(Recorder()) / "proposal.json").read_text())
    bnb = _rows(doc)["binancecoin"][("binance-spot", "BNBUSDT")]
    assert (bnb["status"], bnb["evidence"]["method"]) == ("verified", "third-party-mapping")
    assert bnb["depends_on"] == [["binancecoin", "alt_id", "bnb"]]
    assert doc["coins"]["binancecoin"]["alt_ids"] == ["bnb"]
    assert ("binancecoin", "alt_id", "bnb") in [tuple(d["key"]) for d in
                                                 probe.differences(identity.load_registry(), doc)]


def test_second_id_already_used_by_another_coin_is_not_proposed():
    reg = _reg({"binancecoin": ("BNB", []), "bnb": ("BNBX", [])})
    res = _res({"binance-spot-instruments": [_vm("binance-spot", "BNBUSDT", "BNB")]})
    res.mapping = {"binancecoin": [{"base": "BNB", "target": "USDT", "venue": "binance", "coin_id": "bnb"}]}
    prop = probe.propose(reg, res, "2026-11-19")
    assert prop["coins"]["binancecoin"]["alt_ids"] == []
    assert _one(prop, "binancecoin", "binance-spot", "BNBUSDT")["status"] == "unverified"
    assert any("already used by bnb" in f for f in prop["coins"]["binancecoin"]["flags"])


@pytest.mark.parametrize("raw,expected", [("SHIBUSDT*1000", ("SHIBUSDT", 1000)), ("BNBUSDT", ("BNBUSDT", None)),
                                          ("BNBFDUSD*FDUSDUSDT", ("BNBFDUSD*FDUSDUSDT", None))])
def test_binance_constituent_symbol_suffix(raw, expected):
    assert probe.binance_constituent(raw) == expected


def test_paging_reads_the_second_page_of_binance_tickers(registry, isolated_cache):
    filler = [{"base": f"X{i}", "target": "USDT", "market": {"identifier": "binance"}, "coin_id": "binancecoin"}
              for i in range(probe.COINGECKO_PAGE_SIZE)]
    real = _fx("coingecko_tickers_binancecoin_binance_1.json")["tickers"]

    def override(req):
        if req.url.path.endswith("/binancecoin/tickers") and req.url.params["exchange_ids"] == "binance":
            page = int(req.url.params["page"])
            return httpx.Response(200, json={"name": "BNB", "tickers": filler if page == 1 else real})
        return None

    rec = Recorder(override=override)
    doc = json.loads((_run(rec) / "proposal.json").read_text())
    pages = [r.url.params["page"] for r in rec.requests
             if r.url.path.endswith("/binancecoin/tickers") and r.url.params["exchange_ids"] == "binance"]
    assert pages == ["1", "2"]
    assert _rows(doc)["binancecoin"][("binance-spot", "BNBUSDT")]["status"] == "verified"
    assert doc["coins"]["binancecoin"]["mapping_read"] is True


def test_429_on_page_two_stops_the_run(registry, isolated_cache):
    filler = [{"base": "X", "target": "USDT", "market": {"identifier": "binance"}, "coin_id": "x"}] * 100

    def override(req):
        if req.url.host == "api.coingecko.com":
            if req.url.params["page"] == "2":
                return httpx.Response(429)
            return httpx.Response(200, json={"name": "x", "tickers": filler})
        return None

    rec = Recorder(override=override)
    doc = json.loads((_run(rec) / "proposal.json").read_text())
    assert doc["stopped"] == "api.coingecko.com answered 429"
    assert rec.calls[-1].startswith("api.coingecko.com")
    assert len([c for c in rec.calls if c.startswith("api.coingecko.com")]) == 2
    assert all(not c["mapping_read"] for c in doc["coins"].values())


def test_hyperliquid_quote_follows_the_contract_page():
    rows = {m.market: m.quote for m in probe._hyperliquid(_fx("hyperliquid_meta.json"), "ref")}
    assert rows == {"kPEPE": "USDT", "POL": "USDT", "kSHIB": "USDT", "HYPE": "USDC", "PURR": "USDC"}
    assert probe.HL_USDC_PERPS == frozenset({"PURR", "HYPE"})
    assert probe.HL_CONTRACT_SPEC_URL.startswith("https://hyperliquid.gitbook.io/")


def test_eligible_coin_without_a_registry_entry_gets_a_proposed_entry(registry, isolated_cache):
    def loader(_today):
        return PairUniverse(reason="snapshot", as_of="2026-11-11", memberships=None, coins=[
            UniverseRow("SHIB", "shiba-inu", "Shiba Inu", 20), UniverseRow("AVAX", "avalanche-2", "Avalanche", 15),
            UniverseRow("REFX", None, None, 30)])

    rec = Recorder()
    out = _run(rec, universe_loader=loader)
    doc = json.loads((out / "proposal.json").read_text())
    avax = doc["coins"]["avalanche-2"]
    assert avax["symbol"] == "AVAX" and avax["alt_ids"] == [] and avax["proposed_new"] is True
    assert _rows(doc)["avalanche-2"][("bybit-spot", "AVAXUSDT")]["status"] == "verified"
    assert doc["universe"]["new_coins"] == ["avalanche-2"] and doc["universe"]["without_id"] == ["REFX"]
    assert "REFX" not in doc["coins"]
    assert any("/avalanche-2/tickers" in str(r.url) for r in rec.requests)
    report = (out / "report.md").read_text()
    assert "avalanche-2" in report and "REFX" in report


def test_price_reads_crossing_a_minute_are_read_again_once(registry, isolated_cache):
    base = datetime(2026, 11, 19, 10, 0, 58, tzinfo=timezone.utc)
    ticks = iter([base] + [base + timedelta(seconds=s) for s in (0, 1, 2, 3)] + [base + timedelta(seconds=5)] * 99)
    rec = Recorder()
    doc = json.loads((_run(rec, clock=lambda: next(ticks)) / "proposal.json").read_text())
    assert doc["price_reads"]["attempts"] == 2
    assert len({t[:16] for t in doc["price_reads"]["read_at"].values()}) == 1
    assert sum(1 for r in rec.requests if r.url.host == "api.hyperliquid.xyz"
               and json.loads(r.content)["type"] == "metaAndAssetCtxs") == 2


def test_pending_host_is_refused_and_never_requested(registry, isolated_cache, tmp_path, monkeypatch):
    doc = json.loads(sources.DEFAULT_PATH.read_text())
    for r in doc["sources"]:
        if r["id"] == "binance-usdm-instruments":
            r["approval"] = {**r["approval"], "status": "pending", "date": None, "record_ref": None}
    p = tmp_path / "sources-pending.json"
    p.write_text(json.dumps(doc))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))
    rec = Recorder()
    made = []

    def factory():
        made.append(1)
        return httpx.Client(transport=httpx.MockTransport(rec))

    out = probe.run(factory=factory, sleep=lambda _s: None, universe_loader=_no_universe)
    assert not any(c.startswith("fapi.binance.com") for c in rec.calls)
    assert len(made) == 4                                     # three venue hosts + CoinGecko; none for the refused
    assert json.loads((out / "proposal.json").read_text())["refused"] == [
        "binance-usdm-instruments: not approved for collect"]


def test_host_not_on_the_approved_row_is_refused(registry, isolated_cache, monkeypatch):
    monkeypatch.setitem(probe.VENUE_LISTS, "hyperliquid-meta",
                        ("hyperliquid-perp", "https://api.elsewhere.example/info", set()))
    rec = Recorder()
    doc = json.loads((_run(rec) / "proposal.json").read_text())
    assert "hyperliquid-meta: host api.elsewhere.example is not on its approved row" in doc["refused"]
    assert not any("elsewhere" in c for c in rec.calls)


def test_run_stops_at_the_first_429(registry, isolated_cache):
    rec = Recorder(rate_limit_host="api.bybit.com")
    doc = json.loads((_run(rec) / "proposal.json").read_text())
    assert doc["stopped"] == "api.bybit.com answered 429"
    assert rec.calls[-1] == "api.bybit.com/v5/market/instruments-info"
    assert not any(c.startswith(("api.hyperliquid.xyz", "api.coingecko.com")) for c in rec.calls)


def test_coingecko_429_stops_the_coin_loop(registry, isolated_cache):
    rec = Recorder(rate_limit_host="api.coingecko.com")
    doc = json.loads((_run(rec) / "proposal.json").read_text())
    assert doc["stopped"] == "api.coingecko.com answered 429"
    assert len([c for c in rec.calls if c.startswith("api.coingecko.com")]) == 1
    assert all(not c["mapping_read"] for c in doc["coins"].values())


def test_a_rerun_never_overwrites_an_earlier_proposal(registry, isolated_cache):
    started = datetime(2026, 11, 17, 4, 19, 5, tzinfo=timezone.utc)
    factory = lambda: httpx.Client(transport=httpx.MockTransport(Recorder()))  # noqa: E731
    out = probe.run(factory=factory, sleep=lambda _s: None, started=started, universe_loader=_no_universe)
    assert out == isolated_cache / "pair_trading" / "identity_probe" / "2026-11-17" / "041905"
    with pytest.raises(FileExistsError):
        probe.run(factory=factory, sleep=lambda _s: None, started=started, universe_loader=_no_universe)
    assert json.loads((out / "proposal.json").read_text())["status"] == "proposed"


def test_demo_key_goes_only_in_the_coingecko_header_with_a_short_pause(registry, isolated_cache, monkeypatch):
    monkeypatch.setenv(probe.COINGECKO_KEY_ENV, "CG-secret-test-key")
    rec, pauses = Recorder(), []
    out = probe.run(factory=lambda: httpx.Client(transport=httpx.MockTransport(rec)), sleep=pauses.append,
                    universe_loader=_no_universe)
    cg = [r for r in rec.requests if r.url.host == "api.coingecko.com"]
    assert cg and all(r.headers.get("x-cg-demo-api-key") == "CG-secret-test-key" for r in cg)
    assert all("secret" not in str(r.url) for r in rec.requests)                      # never in the query string
    assert not any("x-cg-demo-api-key" in r.headers for r in rec.requests if r.url.host != "api.coingecko.com")
    assert pauses == [probe.KEYED_PAUSE] * 7 and probe.KEYED_PAUSE == 1.5
    for f in out.iterdir():
        assert "CG-secret-test-key" not in f.read_text()                               # never in reports
    assert json.loads((out / "proposal.json").read_text())["coingecko_tickers"]["keyed"] is True


def test_without_the_demo_key_the_pause_stays_15_seconds_and_no_header(registry, isolated_cache, monkeypatch):
    monkeypatch.delenv(probe.COINGECKO_KEY_ENV, raising=False)
    rec, pauses = Recorder(), []
    probe.run(factory=lambda: httpx.Client(transport=httpx.MockTransport(rec)), sleep=pauses.append,
              universe_loader=_no_universe)
    assert pauses == [15.0] * 7
    assert not any("x-cg-demo-api-key" in r.headers for r in rec.requests)


@pytest.mark.parametrize("base,expected", [("1000SHIB", ("SHIB", 1000)), ("SHIB1000", ("SHIB", 1000)),
                                           ("kPEPE", ("PEPE", 1000)), ("1000000MOG", ("MOG", 1000000)),
                                           ("POL", ("POL", 1)), ("1INCH", ("1INCH", 1))])
def test_split_multiplier_reads_the_venue_base_field(base, expected):
    assert probe.split_multiplier(base) == expected


def test_evidence_accepts_price_consistency_and_rejects_unknown_methods():
    assert Evidence(method="price-consistency", ref="x", checked_at="2026-11-19").method == "price-consistency"
    with pytest.raises(ValidationError):
        Evidence(method="guess", ref="x")


# --- rules 9 and 10 on hand-built probe results ------------------------------------------------------------------

def _vm(source_id: str, market: str, base: str, quote: str = "USDT", active: bool = True) -> probe.VenueMarket:
    sym, mult = probe.split_multiplier(base)
    kind = "spot" if source_id.endswith("spot") else "perp"
    return probe.VenueMarket(source_id, market, kind, base, quote, mult, sym, None, f"https://ref/{source_id}",
                             active)


def _spot_row(market: str, source_id: str = "binance-spot", status: str = "verified") -> dict:
    return {"source_id": source_id, "market": market, "kind": "spot", "quote": "USDT", "multiplier": 1,
            "status": status, "evidence": {"method": "third-party-mapping", "ref": "r", "checked_at": "2026-11-17"},
            "listing_start": {"date": None, "at": None, "basis": "unknown"}, "valid_from": None, "valid_to": None,
            "flags": []}


def _reg(coins: dict) -> identity.Registry:
    doc = {"as_of": "2026-11-17", "status": "reviewed", "references": {}, "coins": {
        cid: {"symbol": sym, "alt_ids": [], "markets": rows, "lineage": []} for cid, (sym, rows) in coins.items()}}
    return identity._validate(doc)


def _res(venues: dict, constituents=None, prices=None, read_at=None) -> probe.ProbeResult:
    res = probe.ProbeResult(started_at=T0)
    res.venues = venues
    res.constituents = constituents or {}
    res.prices = prices or {}
    res.price_read_at = read_at or {k: T0 for k in (prices or {})}
    return res


def _one(prop: dict, cid: str, source_id: str, market: str) -> dict:
    return _rows(prop)[cid][(source_id, market)]


SHIB_REG = {"shiba-inu": ("SHIB", [_spot_row("SHIBUSDT"), _spot_row("SHIBUSDC")])}
BIN_SHIB = {"binance-usdm-instruments": [_vm("binance-usdm", "1000SHIBUSDT", "1000SHIB")]}


def _bin_constituents(*entries):
    return {("binance-usdm", "1000SHIBUSDT"): {"ref": "https://fapi/constituents?symbol=1000SHIBUSDT",
                                               "entries": [{"exchange": e, "symbol": s} for e, s in entries]}}


def test_rule9_binance_one_power_of_ten_verifies_with_the_ratio_multiplier():
    res = _res(BIN_SHIB, _bin_constituents(("binance", "SHIBUSDT"), ("okex", "SHIB-USDT")),
               {"binance-usdm": {"1000SHIBUSDT": 0.01002}, "binance-spot": {"SHIBUSDT": 0.00001}})
    row = _one(probe.propose(_reg(SHIB_REG), res, "2026-11-19"), "shiba-inu", "binance-usdm", "1000SHIBUSDT")
    assert (row["status"], row["multiplier"], row["evidence"]["method"], row["flags"]) == (
        "verified", 1000, "venue-field", [])
    assert row["depends_on"] == []                            # linked spot row already reviewed


def test_rule9_binance_two_candidates_or_none_stay_unverified():
    two = _res(BIN_SHIB, _bin_constituents(("binance", "SHIBUSDT"), ("Binance", "SHIBUSDC")),
               {"binance-usdm": {"1000SHIBUSDT": 0.01}, "binance-spot": {"SHIBUSDT": 0.00001, "SHIBUSDC": 0.0001}})
    row = _one(probe.propose(_reg(SHIB_REG), two, "2026-11-19"), "shiba-inu", "binance-usdm", "1000SHIBUSDT")
    assert row["status"] == "unverified" and any("disagree" in f for f in row["flags"])
    none = _res(BIN_SHIB, _bin_constituents(("binance", "SHIBUSDT")),
                {"binance-usdm": {"1000SHIBUSDT": 0.03}, "binance-spot": {"SHIBUSDT": 0.00001}})
    row = _one(probe.propose(_reg(SHIB_REG), none, "2026-11-19"), "shiba-inu", "binance-usdm", "1000SHIBUSDT")
    assert row["status"] == "unverified" and any("no single power of ten" in f for f in row["flags"])
    assert probe.MULTIPLIER_FLAG in row["flags"] and row["multiplier"] == 1000   # spelling kept, flagged


def test_rule9_constituents_naming_another_coin_stay_unverified():
    reg = _reg({**SHIB_REG, "pepe": ("PEPE", [_spot_row("PEPEUSDT")])})
    res = _res(BIN_SHIB, _bin_constituents(("binance", "SHIBUSDT"), ("binance", "PEPEUSDT")),
               {"binance-usdm": {"1000SHIBUSDT": 0.01}, "binance-spot": {"SHIBUSDT": 0.00001}})
    row = _one(probe.propose(reg, res, "2026-11-19"), "shiba-inu", "binance-usdm", "1000SHIBUSDT")
    assert row["status"] == "unverified" and any("another coin: pepe" in f for f in row["flags"])


def test_rule9_binance_constituent_factor_that_disagrees_with_the_ratio_is_a_flag():
    res = _res(BIN_SHIB, {("binance-usdm", "1000SHIBUSDT"): {"ref": "r", "entries": [
                   {"exchange": "binance", "symbol": "SHIBUSDT", "factor": 100}]}},
               {"binance-usdm": {"1000SHIBUSDT": 0.01002}, "binance-spot": {"SHIBUSDT": 0.00001}})
    row = _one(probe.propose(_reg(SHIB_REG), res, "2026-11-19"), "shiba-inu", "binance-usdm", "1000SHIBUSDT")
    assert row["status"] == "unverified" and any("factor 100 disagrees" in f for f in row["flags"])


def test_rule9_spelling_that_disagrees_with_the_ratio_is_a_flag():
    res = _res({"binance-usdm-instruments": [_vm("binance-usdm", "SHIBUSDT", "SHIB")]},
               {("binance-usdm", "SHIBUSDT"): {"ref": "r", "entries": [{"exchange": "binance", "symbol": "SHIBUSDT"}]}},
               {"binance-usdm": {"SHIBUSDT": 0.01}, "binance-spot": {"SHIBUSDT": 0.00001}})
    row = _one(probe.propose(_reg(SHIB_REG), res, "2026-11-19"), "shiba-inu", "binance-usdm", "SHIBUSDT")
    assert row["status"] == "unverified" and any("spelling SHIB disagrees" in f for f in row["flags"])


def test_rule9_reads_in_different_minutes_are_a_flag():
    res = _res(BIN_SHIB, _bin_constituents(("binance", "SHIBUSDT")),
               {"binance-usdm": {"1000SHIBUSDT": 0.01002}, "binance-spot": {"SHIBUSDT": 0.00001}},
               {"binance-usdm": "2026-11-19T10:00:59Z", "binance-spot": "2026-11-19T10:01:00Z"})
    row = _one(probe.propose(_reg(SHIB_REG), res, "2026-11-19"), "shiba-inu", "binance-usdm", "1000SHIBUSDT")
    assert row["status"] == "unverified" and any("same UTC minute" in f for f in row["flags"])


def _bybit(mult: str, exchange: str = "Binance", pair: str = "SHIBUSDT"):
    venues = {"bybit-instruments": [_vm("bybit-linear", "SHIB1000USDT", "SHIB1000")]}
    cons = {("bybit-linear", "SHIB1000USDT"): {"ref": "https://bybit/components?indexName=SHIB1000USDT",
                                               "entries": [{"exchange": exchange, "symbol": pair,
                                                            "multiplier": mult}]}}
    return _res(venues, cons)


def test_rule9_bybit_uses_the_multiplier_field():
    row = _one(probe.propose(_reg(SHIB_REG), _bybit("1000"), "2026-11-19"), "shiba-inu", "bybit-linear",
               "SHIB1000USDT")
    assert (row["status"], row["multiplier"], row["evidence"]["method"]) == ("verified", 1000, "venue-field")


def test_rule9_bybit_multiplier_not_a_power_of_ten_is_a_flag():
    row = _one(probe.propose(_reg(SHIB_REG), _bybit("500"), "2026-11-19"), "shiba-inu", "bybit-linear",
               "SHIB1000USDT")
    assert row["status"] == "unverified" and any("not a power of ten" in f for f in row["flags"])


def test_rule9_bybit_without_a_matching_verified_spot_row_stays_unverified():
    row = _one(probe.propose(_reg(SHIB_REG), _bybit("1000", "GateIO", "SHIB_USDT"), "2026-11-19"), "shiba-inu",
               "bybit-linear", "SHIB1000USDT")
    assert row["status"] == "unverified" and any("no index constituent" in f for f in row["flags"])


def test_rule9_inactive_perpetual_stays_unverified():
    res = _bybit("1000")
    res.venues["bybit-instruments"][0].active = False
    row = _one(probe.propose(_reg(SHIB_REG), res, "2026-11-19"), "shiba-inu", "bybit-linear", "SHIB1000USDT")
    assert row["status"] == "unverified" and any("rule 9.1" in f for f in row["flags"])


def _hl(oracle: float, name: str = "kSHIB", with_rule9: bool = True):
    res = _bybit("1000") if with_rule9 else _res({})
    res.venues["hyperliquid-meta"] = [_vm("hyperliquid-perp", name, name)]
    res.prices = {"hyperliquid-perp": {name: oracle}, "binance-spot": {"SHIBUSDT": 0.00001}}
    res.price_read_at = {"hyperliquid-perp": T0, "binance-spot": T0}
    return res


def test_rule10_price_within_one_percent_with_a_rule9_perp_verifies():
    prop = probe.propose(_reg(SHIB_REG), _hl(0.010095), "2026-11-19")
    row = _one(prop, "shiba-inu", "hyperliquid-perp", "kSHIB")
    assert (row["status"], row["multiplier"], row["evidence"]["method"]) == ("verified", 1000, "price-consistency")
    assert ["shiba-inu", "bybit-linear", "SHIB1000USDT"] in row["depends_on"]   # rule-9 perp proposed this run
    assert "metaAndAssetCtxs" in row["evidence"]["ref"]


def test_rule10_without_a_rule9_perp_stays_unverified_even_with_a_perfect_price():
    row = _one(probe.propose(_reg(SHIB_REG), _hl(0.01, with_rule9=False), "2026-11-19"), "shiba-inu",
               "hyperliquid-perp", "kSHIB")
    assert row["status"] == "unverified" and any("rule 9" in f for f in row["flags"])


def test_rule10_k_prefix_with_another_multiplier_is_a_flag():
    row = _one(probe.propose(_reg(SHIB_REG), _hl(0.00001), "2026-11-19"), "shiba-inu", "hyperliquid-perp", "kSHIB")
    assert row["status"] == "unverified" and any("expected 1000" in f for f in row["flags"])


def test_rule10_price_outside_one_percent_stays_unverified():
    row = _one(probe.propose(_reg(SHIB_REG), _hl(0.0105), "2026-11-19"), "shiba-inu", "hyperliquid-perp", "kSHIB")
    assert row["status"] == "unverified" and any("within 1%" in f for f in row["flags"])


def test_perp_linked_to_a_spot_row_proposed_this_run_carries_the_dependency():
    reg = _reg({"shiba-inu": ("SHIB", [])})
    res = _bybit("1000")
    res.venues["binance-spot-instruments"] = [_vm("binance-spot", "SHIBUSDT", "SHIB")]
    res.mapping = {"shiba-inu": [{"base": "SHIB", "target": "USDT", "venue": "binance", "coin_id": "shiba-inu"}]}
    res.mapping_read = {"shiba-inu"}
    row = _one(probe.propose(reg, res, "2026-11-19"), "shiba-inu", "bybit-linear", "SHIB1000USDT")
    assert row["status"] == "verified" and row["depends_on"] == [["shiba-inu", "binance-spot", "SHIBUSDT"]]


# --- differences and apply_approved ------------------------------------------------------------------------------

def _row(sid, market, status="verified", quote="USDT", mult=1, kind=None, deps=()):
    r = _spot_row(market, sid, status)
    r.update(kind=kind or ("spot" if sid.endswith("spot") else "perp"), quote=quote, multiplier=mult)
    return r


REVIEWED = {"as_of": "2026-11-17", "status": "reviewed", "references": {}, "coins": {
    "shiba-inu": {"symbol": "SHIB", "alt_ids": [], "lineage": [], "markets": [
        _row("binance-spot", "SHIBUSDT"), _row("bybit-spot", "SHIBUSDT", "unverified"),
        _row("hyperliquid-perp", "kSHIB", "unverified", "USDC", 1000),
        _row("binance-usdm", "1000SHIBUSDT", "unverified", mult=1000), _row("bybit-spot", "SHIBUSDC", "unverified")]},
}}


def _proposal():
    shib = [_row("binance-spot", "SHIBUSDT"),
            {**_row("bybit-spot", "SHIBUSDT", "verified")},
            {**_row("hyperliquid-perp", "kSHIB", "unverified", "USDT", 1000)},
            {**_row("binance-usdm", "1000SHIBUSDT", "verified", mult=1000),
             "depends_on": [["shiba-inu", "bybit-spot", "SHIBUSDT"]]},
            {**_row("bybit-linear", "SHIB1000USDT", "verified", mult=1000), "depends_on": []}]
    avax = [_row("bybit-spot", "AVAXUSDT")]
    return {"as_of": "2026-11-19", "status": "proposed",
            "venues_read": ["binance-spot", "binance-usdm", "bybit-spot", "bybit-linear", "hyperliquid-perp"],
            "coins": {"shiba-inu": {"symbol": "SHIB", "alt_ids": [], "lineage": [], "markets": shib,
                                    "flags": [], "mapping_read": True},
                      "avalanche-2": {"symbol": "AVAX", "alt_ids": [], "lineage": [], "markets": avax, "flags": [],
                                      "mapping_read": True, "proposed_new": True}}}


def test_differences_list_every_change_by_key():
    got = [(tuple(d["key"]), d["kind"], d["from"], d["to"]) for d in probe.differences(REVIEWED, _proposal())]
    assert got == [
        (("shiba-inu", "bybit-spot", "SHIBUSDT"), "status-change", "unverified", "verified"),
        (("shiba-inu", "hyperliquid-perp", "kSHIB"), "quote-change", "USDC", "USDT"),
        (("shiba-inu", "binance-usdm", "1000SHIBUSDT"), "status-change", "unverified", "verified"),
        (("shiba-inu", "bybit-linear", "SHIB1000USDT"), "row-added", None, "verified"),
        (("shiba-inu", "bybit-spot", "SHIBUSDC"), "row-removed", "unverified", None),
        (("avalanche-2", None, None), "coin-added", None, "AVAX"),
        (("avalanche-2", "bybit-spot", "AVAXUSDT"), "row-added", None, "verified"),
    ]
    assert probe.differences(identity._validate(REVIEWED), _proposal()) == probe.differences(REVIEWED, _proposal())


def test_report_prints_the_difference_list(registry, isolated_cache):
    doc = json.loads((_run(Recorder()) / "proposal.json").read_text())
    text = probe.report(identity.load_registry(), doc)
    assert "## Differences against the reviewed registry" in text
    assert "shiba-inu / binance-usdm / 1000SHIBUSDT | row-added" in text


def test_apply_approved_writes_only_approved_rows_and_loads(tmp_path, monkeypatch):
    before = json.dumps(REVIEWED, sort_keys=True)
    approved = {("shiba-inu", "hyperliquid-perp", "kSHIB"), ("shiba-inu", "binance-usdm", "1000SHIBUSDT"),
                ("shiba-inu", "bybit-linear", "SHIB1000USDT"), ("avalanche-2", None, None),
                ("avalanche-2", "bybit-spot", "AVAXUSDT")}         # bybit-spot SHIBUSDT rejected, removal rejected
    out = probe.apply_approved(REVIEWED, _proposal(), approved)
    assert json.dumps(REVIEWED, sort_keys=True) == before           # pure: input untouched
    assert out["status"] == "reviewed"
    rows = {(m["source_id"], m["market"]): m for m in out["coins"]["shiba-inu"]["markets"]}
    assert rows[("bybit-spot", "SHIBUSDT")]["status"] == "unverified"       # rejected: unchanged
    assert rows[("binance-usdm", "1000SHIBUSDT")]["status"] == "unverified" # its linked spot row was rejected
    assert rows[("hyperliquid-perp", "kSHIB")]["quote"] == "USDT"
    assert rows[("bybit-linear", "SHIB1000USDT")]["status"] == "verified"
    assert ("bybit-spot", "SHIBUSDC") in rows                                # removal not approved
    assert all("depends_on" not in m for m in rows.values())
    assert set(out["coins"]["avalanche-2"]) == {"symbol", "alt_ids", "markets", "lineage"}
    p = tmp_path / "applied.json"
    p.write_text(json.dumps(out))
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(p))
    reg = identity.load_registry()
    assert reg.status == "reviewed" and len(reg.coins["avalanche-2"].markets) == 1


def test_apply_approved_writes_a_perp_with_its_approved_spot_row_and_skips_an_unapproved_coin():
    approved = {("shiba-inu", "bybit-spot", "SHIBUSDT"), ("shiba-inu", "binance-usdm", "1000SHIBUSDT"),
                ("shiba-inu", "bybit-spot", "SHIBUSDC"), ("avalanche-2", "bybit-spot", "AVAXUSDT")}
    out = probe.apply_approved(REVIEWED, _proposal(), approved)
    rows = {(m["source_id"], m["market"]): m for m in out["coins"]["shiba-inu"]["markets"]}
    assert rows[("binance-usdm", "1000SHIBUSDT")]["status"] == "verified"
    assert ("bybit-spot", "SHIBUSDC") not in rows                            # approved removal
    assert "avalanche-2" not in out["coins"]                                 # coin key not approved


def test_alt_id_difference_gates_the_rows_verified_through_it(tmp_path, monkeypatch):
    reviewed = {"as_of": "2026-11-17", "status": "reviewed", "references": {}, "coins": {
        "binancecoin": {"symbol": "BNB", "alt_ids": [], "lineage": [],
                        "markets": [_row("binance-spot", "BNBUSDT", "unverified")]}}}
    prop = {"as_of": "2026-11-19", "venues_read": ["binance-spot"], "coins": {"binancecoin": {
        "symbol": "BNB", "alt_ids": ["bnb"], "lineage": [], "flags": [], "mapping_read": True,
        "markets": [{**_row("binance-spot", "BNBUSDT"), "depends_on": [["binancecoin", "alt_id", "bnb"]]}]}}}
    kinds = [(tuple(d["key"]), d["kind"]) for d in probe.differences(reviewed, prop)]
    assert kinds == [(("binancecoin", "alt_id", "bnb"), "alt-id-added"),
                     (("binancecoin", "binance-spot", "BNBUSDT"), "status-change")]
    row_only = probe.apply_approved(reviewed, prop, {("binancecoin", "binance-spot", "BNBUSDT")})
    assert row_only["coins"]["binancecoin"]["markets"][0]["status"] == "unverified"
    assert row_only["coins"]["binancecoin"]["alt_ids"] == []
    both = probe.apply_approved(reviewed, prop, {("binancecoin", "binance-spot", "BNBUSDT"),
                                                 ("binancecoin", "alt_id", "bnb")})
    assert both["coins"]["binancecoin"]["alt_ids"] == ["bnb"]
    assert both["coins"]["binancecoin"]["markets"][0]["status"] == "verified"
    p = tmp_path / "applied.json"
    p.write_text(json.dumps(both))
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(p))
    assert identity.entry("bnb", identity.load_registry()).symbol == "BNB"


def test_apply_approved_is_never_called_by_the_probe_run(registry, isolated_cache, monkeypatch):
    monkeypatch.setattr(probe, "apply_approved", lambda *a, **k: pytest.fail("the run must not apply"))
    before = registry.read_bytes()
    _run(Recorder())
    assert registry.read_bytes() == before


@pytest.mark.integration
def test_real_shapes_pin():
    """Opt-in (`-m integration`, owner PC, approved hosts): the fields the probe reads are present. Every client is
    built through the probe's gate (host on the approved row, `sources.gated_client`)."""
    def gated(sid: str, url: str) -> httpx.Client:
        return probe._client(sid, url, lambda: httpx.Client(timeout=20.0))

    url = probe.VENUE_LISTS["binance-spot-instruments"][1]
    with gated("binance-spot-instruments", url) as c:
        assert {"symbol", "status", "baseAsset", "quoteAsset"} <= set(c.get(url).json()["symbols"][0])
    url = probe.VENUE_LISTS["binance-usdm-instruments"][1]
    with gated("binance-usdm-instruments", url) as c:
        assert {"onboardDate", "underlyingType"} <= set(c.get(url).json()["symbols"][0])
        assert "constituents" in c.get(probe.CONSTITUENTS_URL, params={"symbol": "BTCUSDT"}).json()
    url = probe.VENUE_LISTS["bybit-instruments"][1]
    with gated("bybit-instruments", url) as c:
        row = c.get(url, params={"category": "linear", "limit": 1}).json()["result"]["list"][0]
        assert {"symbol", "baseCoin", "quoteCoin", "status", "launchTime", "contractType", "isPreListing"} <= set(row)
        comp = c.get(probe.BYBIT_COMPONENTS_URL, params={"indexName": "BTCUSDT"}).json()["result"]["components"][0]
        assert {"exchange", "spotPair", "multiplier"} <= set(comp)
    url = probe.VENUE_LISTS["hyperliquid-meta"][1]
    with gated("hyperliquid-meta", url) as c:
        meta, ctxs = c.post(url, json={"type": "metaAndAssetCtxs"}).json()
        assert "name" in meta["universe"][0] and "oraclePx" in ctxs[0]
    url = probe.COINGECKO_TICKERS_URL.format(id="bitcoin")
    with gated(probe.COINGECKO, url) as c:
        doc = c.get(url, params={"exchange_ids": "binance", "page": 1}).json()
        assert {"base", "target", "market", "coin_id"} <= set(doc["tickers"][0])


def test_coingecko_requests_go_through_the_ledger(registry, isolated_cache, monkeypatch):
    seen, real = [], probe.budget.acquire
    monkeypatch.setattr(probe.budget, "acquire", lambda host, w, **k: seen.append(host) or real(host, w, **k))
    rec = Recorder()
    _run(rec)
    cg = [h for h in seen if h == "api.coingecko.com"]
    assert cg and len(cg) == len([c for c in rec.calls if c.startswith("api.coingecko.com")])
    assert probe.budget.snapshot()["api.coingecko.com"].month_used == len(cg)


def test_a_ledger_refusal_stops_the_run(registry, isolated_cache, monkeypatch):
    real = probe.budget.acquire
    monkeypatch.setattr(probe.budget, "acquire", lambda host, w, **k: probe.budget.Refused(
        host, "monthly-budget-reached", None) if host == "api.coingecko.com" else real(host, w, **k))
    doc = json.loads((_run(Recorder()) / "proposal.json").read_text())
    assert doc["stopped"] == "ledger refused api.coingecko.com: monthly-budget-reached"


# --- review fixes 2026-11-21 ------------------------------------------------------------------------------------------

def test_a_rejected_demo_key_stops_the_run(registry, isolated_cache, monkeypatch):
    """M1 (REF 16.3): a 401 or 403 from CoinGecko ends the run; no further CoinGecko request."""
    monkeypatch.setenv(probe.COINGECKO_KEY_ENV, "bad-key")
    rec = Recorder(override=lambda req: httpx.Response(401) if req.url.host == "api.coingecko.com" else None)
    doc = json.loads((_run(rec) / "proposal.json").read_text())
    assert doc["stopped"] == "Demo key rejected"
    assert len([c for c in rec.calls if c.startswith("api.coingecko.com")]) == 1


def test_a_stop_event_ends_the_coin_loop_and_pulse_runs_per_coin(registry, isolated_cache):
    """M3: the collector's stop reaches the probe; the heartbeat pulse runs per coin."""
    import threading
    stop, pulses = threading.Event(), []

    def pulse():
        pulses.append(1)
        if len(pulses) == 2:
            stop.set()

    rec = Recorder()
    doc = json.loads((_run(rec, stop=stop, pulse=pulse) / "proposal.json").read_text())
    assert doc["stopped"] == "stopped by the collector"
    assert len([c for c in rec.calls if c.startswith("api.coingecko.com")]) == 4     # two coins x two exchanges


def test_every_venue_request_goes_through_the_ledger_with_its_weight(registry, isolated_cache, monkeypatch):
    """L4 / O-19: api.binance.com, api.bybit.com, fapi.binance.com, api.hyperliquid.xyz and api.coingecko.com."""
    seen, real = [], probe.budget.acquire
    monkeypatch.setattr(probe.budget, "acquire", lambda host, w, **k: seen.append((host, w)) or real(host, w, **k))
    rec = Recorder()
    _run(rec)
    assert len(seen) == len(rec.calls)
    w = {}
    for host, weight in seen:
        w.setdefault(host, set()).add(weight)
    assert w["api.binance.com"] == {20, 4} and w["fapi.binance.com"] == {1, 2, 10}
    assert w["api.hyperliquid.xyz"] == {20} and w["api.bybit.com"] == {1} and w["api.coingecko.com"] == {1}


def test_owner_rejected_keys_are_marked_previously_rejected_not_new():
    """L6: a key rejected by a recorded owner decision stays visible, marked, and is never a new difference."""
    reviewed = {"as_of": "2026-11-19", "status": "reviewed", "references": {}, "coins": {
        "bitcoin": {"symbol": "BTC", "alt_ids": [], "lineage": [],
                    "markets": [_row("binance-spot", "BTCUSD", "unverified", quote="USD"),
                                _row("binance-spot", "BTCUSDT", "unverified")]}}}
    prop = {"as_of": "2026-11-26", "venues_read": ["binance-spot"], "coins": {"bitcoin": {
        "symbol": "BTC", "alt_ids": [], "lineage": [], "flags": [], "mapping_read": True,
        "markets": [_row("binance-spot", "BTCUSD", "verified", quote="USD"), _row("binance-spot", "BTCUSDT")]}}}
    diffs = {tuple(d["key"]): d for d in probe.differences(reviewed, prop)}
    usd = diffs[("bitcoin", "binance-spot", "BTCUSD")]
    assert usd["previously_rejected"]["date"] == "2026-11-19" and "0.10f" in usd["previously_rejected"]["decision"]
    assert "previously_rejected" not in diffs[("bitcoin", "binance-spot", "BTCUSDT")]
    text = probe.report(identity._validate(reviewed), {**prop, "probe_started_at": "x", "stopped": None,
                                                       "refused": [], "errors": []})
    assert "## Differences against the reviewed registry (1 new" in text and "Previously rejected" in text
    out = probe.apply_approved(reviewed, prop, set())
    assert out["coins"]["bitcoin"]["markets"][0]["status"] == "unverified"        # never auto-applied


def test_a_keyless_401_stops_with_the_status_not_a_key_rejection(registry, isolated_cache, monkeypatch):
    """Re-check Low 2: no key was sent, so the reason names the status; the run still stops."""
    monkeypatch.delenv(probe.COINGECKO_KEY_ENV, raising=False)
    rec = Recorder(override=lambda req: httpx.Response(403) if req.url.host == "api.coingecko.com" else None)
    doc = json.loads((_run(rec) / "proposal.json").read_text())
    assert doc["stopped"] == "api.coingecko.com answered 403"
    assert len([c for c in rec.calls if c.startswith("api.coingecko.com")]) == 1


def test_the_probe_and_seeds_read_the_committed_registry_only(registry, isolated_cache, monkeypatch):
    seen_overlay: list[bool] = []
    real_load = identity.load_registry

    def spy_load(rows=None, *, overlay=True):
        seen_overlay.append(overlay)
        return real_load(rows, overlay=overlay)

    monkeypatch.setattr(identity, "load_registry", spy_load)
    rec = Recorder()
    _run(rec)
    assert seen_overlay and all(v is False for v in seen_overlay)

