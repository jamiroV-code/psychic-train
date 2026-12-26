"""Spot volume (Binance, Coinbase, Kraken): parsing, store writes, daily schedule. No network, nothing sleeps."""
from __future__ import annotations

import threading
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from api.data import spot_volume_refresh
from api.data.attention import defillama, registry, spot_volume, store
from api.data.attention.types import SourceSeries

TODAY = date(2026, 10, 31)
DAYS = 100  # completed days returned by the fake venues: above the 90-day Discovery gate


def _epoch(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())


def _days(n: int = DAYS, through: date = TODAY) -> list[date]:
    """n completed days ending yesterday, plus today's partial bar."""
    return [through - timedelta(days=k) for k in range(n, -1, -1)]


def _handler(request: httpx.Request) -> httpx.Response:
    url = request.url
    if url.host == "api.binance.com":
        if url.params["symbol"] != "BTCUSDT":
            return httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})
        bars = [[_epoch(d) * 1000, "1", "1", "1", "1", "5", 0, str(1000.0 + i), 7] for i, d in enumerate(_days())]
        return httpx.Response(200, json=bars)
    if url.host == "api.exchange.coinbase.com":
        if "/BTC-USD/" not in url.path:
            return httpx.Response(404, json={"message": "NotFound"})
        bars = [[_epoch(d), 1, 1, 1, 10.0, 2.0] for d in reversed(_days())]  # newest first, like the API
        return httpx.Response(200, json=bars)
    if url.host == "api.kraken.com":
        if url.params["pair"] != "XBTUSD":
            return httpx.Response(200, json={"error": ["EQuery:Unknown asset pair"]})
        bars = [[_epoch(d), "1", "1", "1", "1", "4.0", "3.0", 9] for d in _days()]
        return httpx.Response(200, json={"error": [], "result": {"XXBTZUSD": bars, "last": _epoch(TODAY)}})
    if url.host == "api.llama.fi":
        return _llama(url)
    return httpx.Response(500)


def _fees_chart(per_day: float, n: int = DAYS) -> dict:
    return {"totalDataChart": [[_epoch(d), per_day] for d in _days(n)]}


def _llama(url: httpx.URL) -> httpx.Response:
    if url.path == "/protocols":
        return httpx.Response(200, json=[
            {"slug": "btc-old", "gecko_id": "bitcoin", "tvl": 9},     # fewer fees than btc-main: not chosen
            {"slug": "btc-main", "gecko_id": "bitcoin", "tvl": 5},
            {"slug": "dead-proto", "gecko_id": "dead-coin", "tvl": 1},  # paid no fees in 30 days
            {"slug": "other", "gecko_id": None, "tvl": 1},
        ])
    if url.path == "/v2/chains":
        return httpx.Response(200, json=[{"name": "Ethereum", "gecko_id": "ethereum"}])
    if url.path == "/lite/protocols2":
        return httpx.Response(200, json={"protocols": [], "parentProtocols": []})
    if url.path == "/summary/fees/btc-old":
        return httpx.Response(200, json=_fees_chart(1.0))
    if url.path == "/summary/fees/btc-main":
        return httpx.Response(200, json=_fees_chart(7.0))
    if url.path == "/summary/fees/dead-proto":
        return httpx.Response(200, json=_fees_chart(0.0))
    if url.path == "/overview/fees/Ethereum":
        return httpx.Response(200, json=_fees_chart(50.0))
    return httpx.Response(404, json={"error": "unknown"})


@pytest.fixture(autouse=True)
def _llama_state(monkeypatch):
    monkeypatch.setattr(defillama, "_directory_cache", None)
    monkeypatch.setattr(defillama, "_ids_cache", {"BTC": "bitcoin", "ETH": "ethereum", "DEAD": "dead-coin"})


@pytest.fixture
def client():
    with httpx.Client(transport=httpx.MockTransport(_handler)) as c:
        yield c


@pytest.mark.parametrize("venue, per_day", [("binance", None), ("coinbase", 20.0), ("kraken", 12.0)])
def test_each_venue_returns_completed_days_only_with_its_quote_volume(client, venue, per_day):
    s = spot_volume.FETCHERS[venue]("BTC", client, TODAY)
    assert (s.state, s.source) == ("ok", spot_volume.STORES[venue])
    assert len(s.points) == DAYS and s.points[-1][0] == TODAY - timedelta(days=1)  # today's partial bar is dropped
    assert all(d < TODAY for d, _ in s.points)
    if per_day is not None:  # coinbase: close * base volume; kraken: vwap * base volume
        assert {v for _, v in s.points} == {per_day}
    else:  # binance: the venue's own quote volume column
        assert s.points[0][1] == 1000.0


@pytest.mark.parametrize("venue", ["binance", "coinbase", "kraken"])
def test_unlisted_coin_is_not_listed_not_an_outage(client, venue):
    s = spot_volume.FETCHERS[venue]("NOPE", client, TODAY)
    assert (s.state, s.reason, s.points) == ("unavailable", "not listed", [])


@pytest.mark.parametrize("venue", ["binance", "coinbase", "kraken"])
def test_provider_failure_is_unavailable_with_class_and_status_never_the_message(venue):
    def boom(request):
        return httpx.Response(451, text="secret-token-in-body")

    with httpx.Client(transport=httpx.MockTransport(boom)) as c:
        s = spot_volume.FETCHERS[venue]("BTC", c, TODAY)
    assert s.state == "unavailable" and s.reason.startswith("fetch-failed: HTTPStatusError HTTP 451")
    assert "secret" not in s.reason


def test_short_history_is_insufficient_not_ok(client):
    s = spot_volume._finish("exchange_volume", "BTC", [(TODAY - timedelta(days=k), 1.0) for k in range(1, 11)], TODAY)
    assert (s.state, s.reason) == ("insufficient-history", "10 days")


# ------------------------------------------------------------- refresh pass

def test_pass_writes_every_venue_then_skips_coins_already_current(isolated_cache, client):
    sleeps: list[float] = []
    first = spot_volume_refresh.refresh_once(["BTC", "NOPE"], today=TODAY, client=client, sleep=sleeps.append)
    for venue in ("binance", "coinbase", "kraken", "defillama"):
        assert first[venue] == {"written": DAYS, "ok": 1, "skipped": 0, "fact": 1, "failed": 0}
    assert len(sleeps) == 8  # one paced request per source and coin

    # The stores now read as ok series without any probe record.
    for store_name in ("exchange_volume", "coinbase_volume", "kraken_volume", "defillama"):
        got = registry.read_series(store_name, "BTC", TODAY, probe_path=isolated_cache / "no-probe.json")
        assert got.state == "ok" and len(got.points) == DAYS

    sleeps.clear()
    again = spot_volume_refresh.refresh_once(["BTC", "NOPE"], today=TODAY, client=client, sleep=sleeps.append)
    for venue in ("binance", "coinbase", "kraken", "defillama"):
        assert again[venue] == {"written": 0, "ok": 0, "skipped": 1, "fact": 1, "failed": 0}
    assert len(sleeps) == 0  # BTC skipped (fresh) and NOPE remembered as a same-day fact


def test_a_stale_store_is_refetched_and_extended(isolated_cache, client):
    old = [(TODAY - timedelta(days=k), 1.0) for k in range(60, 10, -1)]
    store.write_series(spot_volume.SourceSeries("exchange_volume", "BTC", old), today=TODAY)
    out = spot_volume_refresh.refresh_once(["BTC"], today=TODAY, client=client, sleep=lambda s: None)
    assert out["binance"]["skipped"] == 0 and out["binance"]["ok"] == 1
    points = store.read_points("exchange_volume", "BTC")
    assert points[-1][0] == TODAY - timedelta(days=1) and len(points) == DAYS
    assert dict(points)[TODAY - timedelta(days=60)] == 1.0  # first observation wins: the older value is kept


def test_provider_failures_are_counted_failed_and_stop_event_ends_the_pass(isolated_cache):
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))) as c:
        out = spot_volume_refresh.refresh_once(["BTC", "ETH"], today=TODAY, client=c, sleep=lambda s: None)
        assert all(v["failed"] == 2 and v["ok"] == 0 for v in out.values())
        stop = threading.Event()
        stop.set()
        stopped = spot_volume_refresh.refresh_once(["BTC"], today=TODAY, client=c, sleep=lambda s: None, stopping=stop)
        assert all(sum(v.values()) == 0 for v in stopped.values())


# ------------------------------------------------------------- schedule

def test_next_run_is_the_next_daily_slot_or_an_hour_after_a_failure():
    at = lambda h, m: datetime(2026, 10, 31, h, m, tzinfo=timezone.utc)  # noqa: E731
    assert spot_volume_refresh.next_run_after(at(0, 10), retry=False) == at(0, 40)
    assert spot_volume_refresh.next_run_after(at(0, 41), retry=False) == at(0, 40) + timedelta(days=1)
    assert spot_volume_refresh.next_run_after(at(9, 0), retry=True) == at(10, 0)


def test_worker_pass_reports_retry_only_when_a_venue_failed(isolated_cache):
    now = datetime(2026, 10, 31, 12, 0, tzinfo=timezone.utc)
    ok = spot_volume_refresh.SpotVolumeWorker(
        clock=lambda: now, sleep=lambda s: None, symbols=lambda: ["BTC"],
        client_factory=lambda: httpx.Client(transport=httpx.MockTransport(_handler)))
    assert ok.run_pass() is False and ok.passes == 1

    bad = spot_volume_refresh.SpotVolumeWorker(  # ETH is not stored yet, so it is fetched (and the venue is down)
        clock=lambda: now, sleep=lambda s: None, symbols=lambda: ["ETH"],
        client_factory=lambda: httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))))
    assert bad.run_pass() is True


def test_env_switches_turn_the_worker_off():
    assert spot_volume_refresh.enabled_from_env({}) is True
    assert spot_volume_refresh.enabled_from_env({"SPOT_VOLUME_REFRESH": "0"}) is False
    assert spot_volume_refresh.enabled_from_env({"SCREENER_REFRESH_WORKER": "0"}) is False


# ------------------------------------------------------------- DefiLlama fees

def test_defillama_picks_the_candidate_with_most_recent_fees_and_remembers_it(isolated_cache, client):
    s = defillama.fetch_series("BTC", client, TODAY)
    assert s.state == "ok" and {v for _, v in s.points} == {7.0} and len(s.points) == DAYS
    assert defillama._read_map()["BTC"] == {"kind": "protocol", "name": "btc-main", "v": 2}

    # The saved choice is used from now on, even if another candidate would win today.
    defillama._save_choice("BTC", {"kind": "protocol", "name": "btc-old", "v": 2})
    assert {v for _, v in defillama.fetch_series("BTC", client, TODAY).points} == {1.0}


def test_defillama_matches_a_chain_on_its_gecko_id(isolated_cache, client):
    s = defillama.fetch_series("ETH", client, TODAY)
    assert s.state == "ok" and {v for _, v in s.points} == {50.0}
    assert defillama._read_map()["ETH"] == {"kind": "chain", "name": "Ethereum", "v": 2}


@pytest.mark.parametrize("sym", ["DEAD", "UNMAPPED"])
def test_defillama_coin_without_fees_is_no_protocol_not_an_outage(isolated_cache, client, sym):
    s = defillama.fetch_series(sym, client, TODAY)
    assert (s.state, s.reason, s.points) == ("unavailable", "no protocol", [])
    assert defillama._read_map()[sym] == {"none": True, "checked": TODAY.isoformat(), "v": 2}  # asked again in 7 days


def test_defillama_outage_is_reported_and_not_remembered(isolated_cache):
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))) as c:
        s = defillama.fetch_series("BTC", c, TODAY)
    assert s.state == "unavailable" and s.reason.startswith("fetch-failed: HTTPStatusError HTTP 503")
    assert "BTC" not in defillama._read_map()


# --- venue pacing and IPv4 client factory (WP6 step 53, AC-A11, OT-11) --------------------------------------------

def test_pause_is_never_below_declared_pace_per_venue(isolated_cache, client):
    sleeps: list[float] = []
    spot_volume_refresh.refresh_once(["BTC"], today=TODAY, client=client, sleep=sleeps.append)
    expected = [pace for _, (_, _, pace) in spot_volume_refresh.SOURCES.items()]
    assert sleeps == expected


def test_kraken_pause_is_at_least_1_2_seconds():
    assert spot_volume.PACE_SECONDS["kraken"] >= 1.2
    assert spot_volume_refresh.SOURCES["kraken"][2] >= 1.2


def test_sequential_one_call_at_a_time(isolated_cache):
    in_flight = 0
    max_in_flight = 0

    def tracked(request: httpx.Request) -> httpx.Response:
        nonlocal in_flight, max_in_flight
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        try:
            return _handler(request)
        finally:
            in_flight -= 1

    with httpx.Client(transport=httpx.MockTransport(tracked)) as c:
        spot_volume_refresh.refresh_once(["BTC", "NOPE"], today=TODAY, client=c, sleep=lambda s: None)
    assert max_in_flight == 1


def test_transport_pins_ipv4_local_address(monkeypatch):
    from api.data.attention import venue_client

    recorded: list[dict] = []
    mock_transport = httpx.MockTransport(lambda r: httpx.Response(200))

    def fake_transport(**kw):
        recorded.append(kw)
        return mock_transport

    monkeypatch.setattr(venue_client.httpx, "HTTPTransport", fake_transport)
    with venue_client.make_client() as c:
        assert c._transport is mock_transport
        assert c.follow_redirects is True
    assert recorded == [{"local_address": "0.0.0.0"}]


def test_proxy_environment_variables_are_ignored_with_custom_transport(monkeypatch):
    from api.data.attention import venue_client

    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    mock_transport = httpx.MockTransport(lambda r: httpx.Response(200, text="ok"))
    monkeypatch.setattr(venue_client.httpx, "HTTPTransport", lambda **kw: mock_transport)
    with venue_client.make_client() as c:
        assert c._transport is mock_transport
        assert c._mounts == {}



def test_kraken_invalid_asset_pair_is_not_listed():
    """Kraken answers "EQuery:Invalid asset pair" for a known base without a USD pair (HTX, live 20-12-26)."""
    def h(request):
        return httpx.Response(200, json={"error": ["EQuery:Invalid asset pair"]})

    with httpx.Client(transport=httpx.MockTransport(h)) as c:
        s = spot_volume.fetch_kraken("HTX", c, TODAY)
    assert (s.state, s.reason, s.points) == ("unavailable", "not listed", [])


def test_defillama_candidate_server_error_is_no_protocol_and_asked_again(isolated_cache, monkeypatch):
    """DefiLlama answers 500 for a chain it has no fees for (Bittensor EVM, live 20-12-26): a fact, not a failed coin,
    and not remembered, so a passing 5xx can't hide the coin for good."""
    monkeypatch.setattr(defillama, "_ids_cache", {"TAO": "bittensor"})

    def h(request):
        if request.url.path == "/protocols":
            return httpx.Response(200, json=[{"slug": "bittensor", "gecko_id": "bittensor", "tvl": 1}])
        if request.url.path == "/v2/chains":
            return httpx.Response(200, json=[{"name": "Bittensor EVM", "gecko_id": "bittensor"}])
        if request.url.path == "/summary/fees/bittensor":
            return httpx.Response(400, json={"error": "no adapter"})
        return httpx.Response(500, text="Internal server error")

    with httpx.Client(transport=httpx.MockTransport(h)) as c:
        s = defillama.fetch_series("TAO", c, TODAY)
    assert (s.state, s.reason) == ("unavailable", "no protocol")
    assert "TAO" not in defillama._read_map()


# --- parent groups and re-checks (narrative coverage, 25-12-26) ---------------------------------------------------

def _parent_handler(seen: list[str], lite_status: int = 200):
    """Shapes as DefiLlama served them to the owner's PC on 25-12-26: the parent's gecko_id sits only in
    /lite/protocols2, children name the parent slug, and the plain parent slug's fees cover every child."""
    def h(request):
        path = request.url.path
        seen.append(path)
        if path == "/protocols":
            return httpx.Response(200, json=[
                {"slug": "aave-v3", "gecko_id": None, "parentProtocol": "parent#aave", "parentProtocolSlug": "aave",
                 "tvl": 9},
                {"slug": "aave-v2", "gecko_id": "aave", "parentProtocol": "parent#aave", "parentProtocolSlug": "aave",
                 "tvl": 1},
                {"slug": "uniswap-v3", "gecko_id": None, "parentProtocol": "parent#uniswap",
                 "parentProtocolSlug": "uniswap", "tvl": 5},
                {"slug": "sky-lending", "gecko_id": None, "parentProtocol": "parent#maker",
                 "parentProtocolSlug": "sky", "tvl": 5},
            ])
        if path == "/v2/chains":
            return httpx.Response(200, json=[])
        if path == "/lite/protocols2":
            if lite_status != 200:
                return httpx.Response(lite_status)
            return httpx.Response(200, json={"protocols": [], "parentProtocols": [
                {"id": "parent#aave", "name": "Aave", "gecko_id": "aave"},
                {"id": "parent#uniswap", "name": "Uniswap", "gecko_id": "uniswap"},
                {"id": "parent#maker", "name": "Sky", "gecko_id": "sky"},
                {"id": "parent#nogecko", "name": "No gecko"},
            ]})
        if path == "/summary/fees/aave":
            return httpx.Response(200, json=_fees_chart(80.0))
        if path == "/summary/fees/aave-v2":
            return httpx.Response(200, json=_fees_chart(0.1))
        if path == "/summary/fees/uniswap":
            return httpx.Response(200, json=_fees_chart(50.0))
        if path == "/summary/fees/sky":
            return httpx.Response(200, json=_fees_chart(30.0))
        return httpx.Response(404)
    return h


@pytest.fixture
def parent_ids(monkeypatch):
    monkeypatch.setattr(defillama, "_ids_cache", {"AAVE": "aave", "UNI": "uniswap", "SKY": "sky"})


def test_defillama_reads_the_parent_group_when_only_the_parent_has_the_gecko_id(isolated_cache, parent_ids):
    with httpx.Client(transport=httpx.MockTransport(_parent_handler([]))) as c:
        uni, sky = defillama.fetch_series("UNI", c, TODAY), defillama.fetch_series("SKY", c, TODAY)
    assert uni.state == "ok" and {v for _, v in uni.points} == {50.0}
    assert sky.state == "ok" and {v for _, v in sky.points} == {30.0}  # parent#maker: slug from its children
    assert defillama._read_map()["SKY"] == {"kind": "protocol", "name": "sky", "v": 2}


def test_defillama_parent_beats_an_old_child_and_an_old_saved_choice_is_resolved_once(isolated_cache, parent_ids):
    defillama._save_choice("AAVE", {"kind": "protocol", "name": "aave-v2"})  # saved before parents were read
    seen: list[str] = []
    with httpx.Client(transport=httpx.MockTransport(_parent_handler(seen))) as c:
        s = defillama.fetch_series("AAVE", c, TODAY)
        assert {v for _, v in s.points} == {80.0} and len(s.points) == DAYS  # whole history replaced
        assert defillama._read_map()["AAVE"] == {"kind": "protocol", "name": "aave", "v": 2}
        seen.clear()
        defillama.fetch_series("AAVE", c, TODAY)
    assert seen == ["/summary/fees/aave"]  # resolved once, then the saved choice is used


def test_defillama_old_bare_none_is_resolved_again_and_a_new_none_waits_7_days(isolated_cache, parent_ids):
    defillama._save_choice("UNI", None)  # the old "none" saved before parents were read
    defillama._save_choice("NOPE", {"none": True, "checked": (TODAY - timedelta(days=6)).isoformat(), "v": 2})
    seen: list[str] = []
    with httpx.Client(transport=httpx.MockTransport(_parent_handler(seen))) as c:
        assert defillama.fetch_series("UNI", c, TODAY).state == "ok"
        seen.clear()
        assert defillama.fetch_series("NOPE", c, TODAY).reason == "no protocol"
        assert seen == []  # checked 6 days ago: not asked yet
        later = TODAY + timedelta(days=1)
        assert defillama.fetch_series("NOPE", c, later).reason == "no protocol"
    assert defillama._read_map()["NOPE"] == {"none": True, "checked": later.isoformat(), "v": 2}
    assert defillama.saved_choice("NOPE") is None


def test_defillama_without_the_parent_list_still_resolves_children(isolated_cache, parent_ids):
    with httpx.Client(transport=httpx.MockTransport(_parent_handler([], lite_status=503))) as c:
        s = defillama.fetch_series("AAVE", c, TODAY)
    assert s.state == "ok" and {v for _, v in s.points} == {0.1}
    assert "v" not in defillama._read_map()["AAVE"]  # not final: resolved again once the parent list answers


# --- replace-history for DefiLlama (26-12-26: AAVE kept its old small v2 fees and the new parent fees were appended) --

def test_replace_history_corrects_stored_days_and_never_shrinks_much(isolated_cache):
    old = [(TODAY - timedelta(days=k), 1.0) for k in range(20, 0, -1)]
    assert store.write_series(SourceSeries("defillama", "AAVE", old, "ok"), today=TODAY) == 20
    new = [(d, 100.0) for d, _ in old]
    assert store.write_series(SourceSeries("defillama", "AAVE", new, "ok"), today=TODAY, mode="replace-history") == 20
    assert {v for _, v in store.read_points("defillama", "AAVE")} == {100.0}
    # Same pull again: nothing changed, file still rewritten (so the refresh reads the coin once a day).
    assert store.write_series(SourceSeries("defillama", "AAVE", new, "ok"), today=TODAY, mode="replace-history") == 0
    # A cut-off answer (half the days) or a bad value never replaces.
    assert store.write_series(SourceSeries("defillama", "AAVE", new[10:], "ok"), today=TODAY,
                              mode="replace-history") == 0
    assert store.write_series(SourceSeries("defillama", "AAVE", new[:-1] + [(new[-1][0], float("nan"))], "ok"),
                              today=TODAY, mode="replace-history") == 0
    assert len(store.read_points("defillama", "AAVE")) == 20


def test_refresh_rereads_a_current_defillama_coin_once_a_day_and_replaces_revised_days(isolated_cache, client,
                                                                                     monkeypatch):
    stale = [(d, 2.0) for d in [TODAY - timedelta(days=k) for k in range(DAYS, 0, -1)]]
    store.write_series(SourceSeries("defillama", "BTC", stale, "ok"), today=TODAY)  # current, but revised since
    import os
    path = store.store_path("defillama", "BTC")
    os.utime(path, (0, 0))  # written on an earlier day
    defillama._save_choice("BTC", {"kind": "protocol", "name": "btc-main", "v": 2})
    first = spot_volume_refresh.refresh_once(["BTC"], today=TODAY, client=client, sleep=lambda _s: None)
    assert first["defillama"]["ok"] == 1 and first["defillama"]["written"] > 0
    assert {v for _, v in store.read_points("defillama", "BTC")} == {7.0}
    again = spot_volume_refresh.refresh_once(["BTC"], today=TODAY, client=client, sleep=lambda _s: None)
    assert again["defillama"]["skipped"] == 1  # read once per UTC day
