"""Owner-PC identity probe on recorded response shapes (httpx MockTransport). No network; one opt-in shape pin."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from api.data.pair_trading import identity, sources
from api.scripts import pair_trading_identity_probe as probe

FX = Path(__file__).parent / "fixtures" / "identity" / "probe"
REGISTRY = {"as_of": "2026-11-17", "status": "proposed", "references": {}, "coins": {
    "polygon-ecosystem-token": {"symbol": "POL", "alt_ids": [], "markets": [],
                                "lineage": [{"prior_symbol": "MATIC", "change": "rename", "ratio": None,
                                             "effective_date": None, "evidence": {"ref": "REF 5 rule 7"}}]},
    "shiba-inu": {"symbol": "SHIB", "alt_ids": [], "markets": [], "lineage": []},
    "pump-fun": {"symbol": "PUMP", "alt_ids": [], "markets": [], "lineage": []},
}}


def _fx(name: str) -> dict:
    return json.loads((FX / name).read_text())


class Recorder:
    def __init__(self, rate_limit_host: str | None = None):
        self.calls: list[str] = []
        self.rate_limit_host = rate_limit_host

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = request.url
        self.calls.append(f"{url.host}{url.path}")
        if url.host == self.rate_limit_host:
            return httpx.Response(429, json={"status": "rate limited"})
        if url.host == "api.binance.com":
            return httpx.Response(200, json=_fx("binance_spot_exchangeInfo.json"))
        if url.host == "fapi.binance.com":
            return httpx.Response(200, json=_fx("binance_usdm_exchangeInfo.json"))
        if url.host == "api.bybit.com":
            return httpx.Response(200, json=_fx(f"bybit_{url.params['category']}.json"))
        if url.host == "api.hyperliquid.xyz":
            assert json.loads(request.content) == {"type": "meta"}
            return httpx.Response(200, json=_fx("hyperliquid_meta.json"))
        if url.host == "api.coingecko.com":
            return httpx.Response(200, json=_fx(f"coingecko_{url.path.rsplit('/', 1)[1]}.json"))
        return httpx.Response(404)


@pytest.fixture
def registry(tmp_path, monkeypatch):
    p = tmp_path / "identity-probe.json"
    p.write_text(json.dumps(REGISTRY))
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(p))
    return p


def _run(rec: Recorder):
    return probe.run(factory=lambda: httpx.Client(transport=httpx.MockTransport(rec)), sleep=lambda _s: None)


def test_proposal_and_report_are_written_under_the_cache_root_only(registry, isolated_cache):
    before = hashlib.sha256(registry.read_bytes()).hexdigest()
    rec = Recorder()
    out = _run(rec)
    assert out.is_relative_to(isolated_cache / "pair_trading" / "identity_probe")
    assert sorted(p.name for p in out.iterdir()) == ["proposal.json", "report.md"]
    assert hashlib.sha256(registry.read_bytes()).hexdigest() == before          # never edits the registry
    assert len([c for c in rec.calls if c.startswith("api.coingecko.com")]) == 3
    doc = json.loads((out / "proposal.json").read_text())
    assert doc["status"] == "proposed" and doc["stopped"] is None and doc["refused"] == []
    rows = {c: {(m["source_id"], m["market"]): m for m in v["markets"]} for c, v in doc["coins"].items()}

    pol = rows["polygon-ecosystem-token"]
    assert pol[("binance-spot", "POLUSDT")]["status"] == "verified"           # venue lists it + mapping names it
    assert pol[("binance-spot", "POLUSDT")]["evidence"]["method"] == "third-party-mapping"
    assert pol[("bybit-spot", "POLUSDT")]["status"] == "verified"
    assert pol[("hyperliquid-perp", "POL")]["status"] == "unverified"         # perp: ticker match only
    assert pol[("binance-spot", "MATICUSDT")]["status"] == "legacy"           # lineage prior symbol

    shib = rows["shiba-inu"]
    assert shib[("binance-usdm", "1000SHIBUSDT")]["multiplier"] == 1000
    assert shib[("binance-usdm", "1000SHIBUSDT")]["status"] == "unverified"
    assert shib[("binance-usdm", "1000SHIBUSDT")]["listing_start"] == {
        "date": "2021-05-03", "at": "2021-05-03T00:00:00Z", "basis": "venue-onboard-field"}
    assert shib[("bybit-linear", "SHIB1000USDT")]["multiplier"] == 1000
    assert shib[("binance-usdm", "1000SHIBUSDT")]["flags"] == [probe.MULTIPLIER_FLAG]   # spelling, not a field
    assert shib[("bybit-linear", "SHIB1000USDT")]["flags"] == [probe.MULTIPLIER_FLAG]
    assert shib[("binance-spot", "SHIBUSDT")]["status"] == "verified"
    assert shib[("binance-spot", "SHIBUSDT")]["flags"] == []
    assert ("binance-spot", "SHIBBTC") not in shib and ("binance-usdm", "SHIBUSDT_251226") not in shib

    pump = rows["pump-fun"]
    assert pump[("binance-usdm", "PUMPUSDT")]["status"] == "unverified"       # same ticker, no mapping
    assert ("bybit-linear", "PUMPFUNUSDT") not in pump                        # different base: owner adds by review
    report = (out / "report.md").read_text()
    assert "proposal only" in report and "pump-fun" in report


def test_proposed_rows_are_loadable_by_the_registry_reader(registry, isolated_cache, tmp_path, monkeypatch):
    doc = json.loads((_run(Recorder()) / "proposal.json").read_text())
    candidate = {"as_of": doc["as_of"], "status": "proposed", "references": {},
                 "coins": {cid: {k: v for k, v in c.items() if k in ("symbol", "alt_ids", "markets", "lineage")}
                           for cid, c in doc["coins"].items()}}
    p = tmp_path / "candidate.json"
    p.write_text(json.dumps(candidate))
    monkeypatch.setenv("PAIR_TRADING_IDENTITY_PATH", str(p))
    assert len(identity.load_registry().coins["shiba-inu"].markets) == 3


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

    out = probe.run(factory=factory, sleep=lambda _s: None)
    assert not any(c.startswith("fapi.binance.com") for c in rec.calls)
    assert len(made) == 4                                     # three venue lists + CoinGecko; none for the refused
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
    from datetime import datetime, timezone
    started = datetime(2026, 11, 17, 4, 19, 5, tzinfo=timezone.utc)
    factory = lambda: httpx.Client(transport=httpx.MockTransport(Recorder()))  # noqa: E731
    out = probe.run(factory=factory, sleep=lambda _s: None, started=started)
    assert out == isolated_cache / "pair_trading" / "identity_probe" / "2026-11-17" / "041905"
    with pytest.raises(FileExistsError):
        probe.run(factory=factory, sleep=lambda _s: None, started=started)
    assert json.loads((out / "proposal.json").read_text())["status"] == "proposed"


def test_default_pause_between_coingecko_requests_is_15_seconds(registry, isolated_cache):
    pauses = []
    probe.run(factory=lambda: httpx.Client(transport=httpx.MockTransport(Recorder())), sleep=pauses.append)
    assert pauses == [15.0, 15.0]


@pytest.mark.parametrize("base,expected", [("1000SHIB", ("SHIB", 1000)), ("SHIB1000", ("SHIB", 1000)),
                                           ("kPEPE", ("PEPE", 1000)), ("1000000MOG", ("MOG", 1000000)),
                                           ("POL", ("POL", 1)), ("1INCH", ("1INCH", 1))])
def test_split_multiplier_reads_the_venue_base_field(base, expected):
    assert probe.split_multiplier(base) == expected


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
        assert "onboardDate" in c.get(url).json()["symbols"][0]
    url = probe.VENUE_LISTS["bybit-instruments"][1]
    with gated("bybit-instruments", url) as c:
        row = c.get(url, params={"category": "linear", "limit": 1}).json()["result"]["list"][0]
        assert {"symbol", "baseCoin", "quoteCoin", "status", "launchTime", "contractType"} <= set(row)
    url = probe.VENUE_LISTS["hyperliquid-meta"][1]
    with gated("hyperliquid-meta", url) as c:
        assert "name" in c.post(url, json={"type": "meta"}).json()["universe"][0]
    url = probe.COINGECKO_URL.format(id="bitcoin")
    with gated(probe.COINGECKO, url) as c:
        doc = c.get(url, params={"tickers": "true", "market_data": "false"}).json()
        assert {"base", "target", "market", "coin_id"} <= set(doc["tickers"][0])
