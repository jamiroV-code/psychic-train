"""Phase 09 R-5 and R-6 (contracts REF 4, REF 6, AC-20) through the real app.

R-5: the two coin-list sources (`attention-universe`, `attention-narratives`) read the same status row on every route
that lists them: `ok` with the snapshot date, `unavailable` with `unavailable_since`, the last success and the reason
after a recorded failure, `not-collected-yet` only when nothing exists.
R-6: with the universe snapshot store missing, every coin-specific request answers 200 in its own shape and names the
missing list; a symbol absent from an existing list stays a 404.
"""
from __future__ import annotations

from datetime import date, datetime, time, timezone

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import coin_list
from api.analytics.pair_trading import screen as screen_analytics
from api.data.attention import universe_store
from api.data.pair_trading import sources
from api.main import app
from api.routers.pair_trading import conditions, headlines, pair, screen, supply, timeline
from api.routers.pair_trading import universe as universe_router
from api.tests.pair_trading.conftest import ROWS, SNAPSHOT_DATE

client = TestClient(app)
NOW = datetime.combine(date.fromisoformat(SNAPSHOT_DATE), time(23, 0), tzinfo=timezone.utc)
FAILED_AT = "2026-11-16T20:00:00Z"
INTERNAL = ("attention-universe", "attention-narratives")
P = "/api/pair-trading"
ROUTES = [f"{P}/section", f"{P}/universe", f"{P}/identity?symbol=SHIB", f"{P}/screen", f"{P}/screen/co-movement",
          f"{P}/screen/co-movement/grid?symbol=SHIB", f"{P}/pair?long=SHIB&short=PEPE",
          f"{P}/pair/activity?long=SHIB&short=PEPE", f"{P}/pair/context?long=SHIB&short=PEPE", f"{P}/conditions",
          f"{P}/conditions/market", f"{P}/conditions/aggregate-prices", f"{P}/timeline",
          f"{P}/evidence?long=SHIB&short=PEPE"]
COIN_ROUTES = [f"{P}/identity?symbol=SHIB", f"{P}/pair?long=SHIB&short=PEPE", f"{P}/pair/activity?long=SHIB&short=PEPE",
               f"{P}/pair/context?long=SHIB&short=PEPE", f"{P}/screen/co-movement?with=SHIB",
               f"{P}/screen/co-movement/grid?symbol=SHIB", f"{P}/supply/unlocks?coin=SHIB",
               f"{P}/supply/unlocks/revisions?coin=SHIB", f"{P}/supply/evidence?coin=SHIB",
               f"{P}/headlines?coin=SHIB", f"{P}/headlines?long=SHIB&short=PEPE",
               f"{P}/timeline?long=SHIB&short=PEPE", f"{P}/evidence?long=SHIB&short=PEPE"]
ROW_KEYS = ("state", "last_success_at", "unavailable_since", "reason")


@pytest.fixture
def fixed_now(seeded, monkeypatch):
    for mod in (conditions, headlines, pair, screen, supply, timeline, universe_router):
        monkeypatch.setattr(mod, "_now", lambda: NOW)
    screen_analytics.clear_cache()
    yield
    screen_analytics.clear_cache()


def _drop_list():
    universe_store._path().unlink()


def _fail_list():
    for sid in INTERNAL:
        sources.record_status(sid, ok=False, at=FAILED_AT, reason="OSError reading the snapshot")


def _rows(url: str) -> dict[str, dict]:
    r = client.get(url)
    assert r.status_code == 200, (url, r.status_code, r.text[:300])
    return {s["source_id"]: {k: s[k] for k in ROW_KEYS} for s in r.json()["sources"] if s["source_id"] in INTERNAL}


def _break_list(case: str) -> str:
    """An existing snapshot file that gives no list; returns its write time (the expected `unavailable_since`)."""
    path = universe_store._path()
    if case == "unreadable":
        path.write_text("{not json", encoding="utf-8")
    else:                                          # only a stablecoin: the list rules keep none
        path.unlink()                              # (A-VEN-1: a zero-volume coin now stays in, tagged not_listed)
        universe_store.write_snapshot(SNAPSHOT_DATE, [r for r in ROWS if r["symbol"] == "USDC"])
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.mark.parametrize("case", ["ok", "recorded-failure", "nothing", "unreadable", "no-eligible-coin"])
def test_coin_list_rows_are_the_same_on_every_route(fixed_now, case):
    broken_since = None
    if case == "recorded-failure":
        _fail_list()
    elif case == "nothing":
        _drop_list()
    elif case in ("unreadable", "no-eligible-coin"):
        broken_since = _break_list(case)
    per_route = {url: _rows(url) for url in ROUTES}
    for url, rows in per_route.items():
        assert set(rows) == set(INTERNAL), url
    first = per_route[ROUTES[0]]
    assert {url: rows for url, rows in per_route.items() if rows != first} == {}, first
    uni = first["attention-universe"]
    if case == "ok":
        assert (uni["state"], uni["last_success_at"], uni["unavailable_since"]) == ("ok", SNAPSHOT_DATE, None)
        assert first["attention-narratives"]["state"] == "ok"
    elif case == "recorded-failure":
        for sid in INTERNAL:
            assert first[sid]["state"] == "unavailable" and first[sid]["unavailable_since"] == FAILED_AT
            assert first[sid]["reason"]
        assert uni["last_success_at"] == SNAPSHOT_DATE
    elif case == "nothing":
        assert {sid: first[sid]["state"] for sid in INTERNAL} == dict.fromkeys(INTERNAL, "not-collected-yet")
    else:
        want = coin_list.UNREADABLE if case == "unreadable" else coin_list.EMPTY
        assert (uni["state"], uni["unavailable_since"], uni["reason"]) == ("unavailable", broken_since, want)


def _named(node) -> bool:
    """Some value-state field of the payload (outside `sources`) names the missing list."""
    if isinstance(node, dict):
        if node.get("reason") == coin_list.REASON or node.get("reason") == "narrative-list-unavailable":
            return True
        return any(_named(v) for k, v in node.items() if k != "sources")
    if isinstance(node, list):
        return any(_named(v) for v in node)
    return False


@pytest.mark.parametrize("failed", [False, True], ids=["nothing", "recorded-failure"])
@pytest.mark.parametrize("url", COIN_ROUTES)
def test_missing_coin_list_is_a_named_state(fixed_now, url, failed):
    _drop_list()
    if failed:
        _fail_list()
    r = client.get(url)
    assert r.status_code == 200, (url, r.text[:300])
    body = r.json()
    uni = next(s for s in body["sources"] if s["source_id"] == "attention-universe")
    if failed:
        assert (uni["state"], uni["unavailable_since"]) == ("unavailable", FAILED_AT)
    else:
        assert (uni["state"], uni["unavailable_since"]) == ("not-collected-yet", None)
    if "/supply/evidence" in url:                  # closed reason codes: the families carry the named state
        want = "source-unavailable" if failed else "not-collected-yet"
        assert {f["state"] for f in body["borrow"] + body["treasury"]} == {want}
        return
    no_value_field = ("/supply/unlocks" in url or "/timeline" in url or "/headlines?long" in url
                      or "co-movement?with" in url)
    assert no_value_field or _named(body), body


def test_a_list_written_while_it_is_read_is_not_remembered_as_the_missing_list(fixed_now, monkeypatch):
    """19-12-26, CI: the Timeline writer thread noted "no snapshot file", the file was written, and its date was then
    remembered for "no snapshot file": later requests without a list read `ok`."""
    from api.data.pair_trading import universe as universe_data
    real, snapshot = universe_data.load_universe_rows, universe_store._path().read_text(encoding="utf-8")

    def written_meanwhile(*a, **kw):
        universe_store._path().write_text(snapshot, encoding="utf-8")
        return real(*a, **kw)

    _drop_list()
    universe_data._internal_success.cache_clear()
    with monkeypatch.context() as m:
        m.setattr(universe_data, "load_universe_rows", written_meanwhile)
        assert universe_data.internal_success()["attention-universe"] == SNAPSHOT_DATE
    _drop_list()
    assert universe_data.internal_success() == dict.fromkeys(INTERNAL)


@pytest.mark.parametrize("url", [u.replace("SHIB", "NOTALISTEDCOIN") for u in COIN_ROUTES])
def test_unknown_coin_in_an_existing_list_stays_404(fixed_now, url):
    r = client.get(url)
    assert r.status_code == 404, (url, r.status_code, r.text[:200])
    assert "is not in the Pair Trading list" in r.json()["detail"]


@pytest.mark.parametrize("case", ["unreadable", "no-eligible-coin"])
@pytest.mark.parametrize("url", [f"{P}/identity?symbol=SHIB", f"{P}/pair?long=SHIB&short=PEPE",
                                 f"{P}/pair/context?long=SHIB&short=PEPE", f"{P}/evidence?long=SHIB&short=PEPE"])
def test_a_snapshot_file_that_gives_no_list_is_source_unavailable_not_not_collected(fixed_now, url, case):
    """A store that exists but gives no list is a failure, never `not-collected-yet` (that is: no file at all)."""
    since = _break_list(case)
    body = client.get(url).json()
    uni = next(s for s in body["sources"] if s["source_id"] == "attention-universe")
    want = coin_list.UNREADABLE if case == "unreadable" else coin_list.EMPTY
    assert (uni["state"], uni["unavailable_since"], uni["reason"]) == ("unavailable", since, want)
    states = set()

    def walk(node):
        if isinstance(node, dict):
            if node.get("state") in ("not-collected-yet", "source-unavailable") and "source_id" not in node:
                states.add((node["state"], node.get("reason")))
                if "unavailable_since" in node:
                    assert node["unavailable_since"] == since, node
            for k, v in node.items():
                if k != "sources":
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(body)
    assert states and all(s == "source-unavailable" for s, _ in states), states
    if "/evidence" not in url:                     # evidence blocks carry closed reason codes
        assert ("source-unavailable", want) in states


def test_an_eligibility_config_change_is_not_served_from_the_cache(seeded, tmp_path, monkeypatch):
    """The list-failure read is cached on its files; the eligibility config (`discovery.json`) is one of them."""
    import os
    import shutil

    from api.analytics.attention import discovery
    from api.data.pair_trading import universe as universe_data
    cfg = tmp_path / "discovery.json"
    shutil.copyfile(discovery.CONFIG_PATH, cfg)
    monkeypatch.setattr(discovery, "CONFIG_PATH", cfg)
    today = NOW.date()
    assert universe_data.list_failure(today) is None
    empty = universe_data.PairUniverse(reason="snapshot", as_of=SNAPSHOT_DATE, coins=[], memberships=None)
    monkeypatch.setattr(universe_data, "load", lambda _today: empty)   # the new rules keep no coin
    st = cfg.stat()
    os.utime(cfg, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
    assert universe_data.list_failure(today)[1] == coin_list.EMPTY


def _fed_values(sid: str) -> list[tuple[str, dict]]:
    """Every value the source feeds on the routes that serve it (R-7)."""
    sec, uni = client.get(f"{P}/section").json(), client.get(f"{P}/universe").json()
    ident = client.get(f"{P}/identity?symbol=SHIB").json()
    if sid == "attention-narratives":
        return [("universe.narratives_as_of", uni["narratives_as_of"])]
    return ([("section.universe_as_of", sec["universe_as_of"]), ("section.eligible_count", sec["eligible_count"]),
             ("universe.as_of", uni["as_of"]), ("identity.name", ident["name"])]
            + [(f"universe.coins[{c['symbol']}].name", c["name"]) for c in uni["coins"]])


@pytest.mark.parametrize("sid", INTERNAL)
def test_values_of_a_list_source_follow_its_status_row(fixed_now, sid):
    """R-7 (REF 4, AC-20): after success then a recorded failure every value the source feeds reads
    `source-unavailable` with the row's `unavailable_since`, keeping its last good value and date; a new success
    returns them to `ok`."""
    sources.record_status(sid, ok=True, at="2026-11-16T10:00:00Z")
    good = _fed_values(sid)
    assert good and all(v["state"] == "ok" and v["value"] is not None for _, v in good), good
    sources.record_status(sid, ok=False, at=FAILED_AT, reason="OSError reading the snapshot")
    for url in (f"{P}/section", f"{P}/universe", f"{P}/identity?symbol=SHIB"):
        row = _rows(url)[sid]
        assert (row["state"], row["unavailable_since"]) == ("unavailable", FAILED_AT), (url, row)
    down = _fed_values(sid)
    assert [k for k, _ in down] == [k for k, _ in good]
    for (k, b), (_, v) in zip(good, down):
        assert (v["state"], v["unavailable_since"], v["value"]) == ("source-unavailable", FAILED_AT, b["value"]), k
        assert v["prov"]["observed_at"] == b["prov"]["observed_at"] and v["reason"], k
    if sid == "attention-narratives":
        ev = client.get(f"{P}/evidence?long=SHIB&short=PEPE").json()
        assert {(leg["narrative"]["state"], leg["narrative"]["unavailable_since"], leg["narrative"]["reason"])
                for leg in ev["legs"]} == {("source-unavailable", FAILED_AT, "narrative-list-unavailable")}
    sources.record_status(sid, ok=True, at="2026-11-16T22:00:00Z")
    assert all(v["state"] == "ok" and v["unavailable_since"] is None for _, v in _fed_values(sid))
