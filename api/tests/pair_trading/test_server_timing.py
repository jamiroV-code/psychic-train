"""`Server-Timing` middleware (T1a-12; slice spec 4.11): W3C grammar, exactly `snap` (with `desc="g<gen>"`),
`slice`, `facets`, `ser`, `tot` in that order on the snapshot routes, names clean of no-verdict words,
`Timing-Allow-Origin` only for a configured origin (with `Vary: Origin`), CORS preflight unchanged apart from the
timing headers."""
from __future__ import annotations

import re

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from api.main import app
from api.middleware import server_timing
from api.middleware.server_timing import ServerTimingMiddleware
from api.tests.pair_trading import no_verdict as nv

# W3C Server Timing: metric *( OWS ";" OWS param ), param = token "=" ( token / quoted-string )
TOKEN = r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+"
METRIC = re.compile(rf"^({TOKEN})((?:\s*;\s*{TOKEN}=(?:{TOKEN}|\"[^\"]*\"))*)$")
ORIGIN = "http://localhost:3000"


def _metrics(header: str) -> list[tuple[str, dict[str, str]]]:
    out = []
    for part in header.split(","):
        m = METRIC.match(part.strip())
        assert m, part
        params = dict(re.findall(rf";\s*({TOKEN})=({TOKEN}|\"[^\"]*\")", m.group(2)))
        out.append((m.group(1), params))
    return out


@pytest.fixture
def client(seeded):
    return TestClient(app)


@pytest.mark.parametrize("path,params", [("/api/pair-trading/timeline", {"v": 2}),
                                         ("/api/pair-trading/timeline/events", {"ids": "x"}),
                                         ("/api/pair-trading/timeline/ledger", {})])
def test_snapshot_routes_send_exactly_the_five_metrics_in_order(client, path, params):
    r = client.get(path, params=params)
    assert r.status_code == 200
    metrics = _metrics(r.headers["server-timing"])
    assert [n for n, _ in metrics] == ["snap", "slice", "facets", "ser", "tot"]
    for name, p in metrics:
        assert float(p["dur"]) >= 0
        assert set(p) == ({"dur", "desc"} if name == "snap" else {"dur"})
    assert re.fullmatch(r'"g\d+"', metrics[0][1]["desc"])
    gen = r.json()["snapshot_gen"]
    assert metrics[0][1]["desc"] == f'"g{gen}"'
    for h in nv.RESPONSE_HEADERS:                                   # T1a-13: header values pass the word lists
        assert not nv.hits(r.headers.get(h, ""), nv.VALUE_WORDS), h


def test_other_routes_send_total_time_only(client):
    r = client.get("/api/health")
    assert [n for n, _ in _metrics(r.headers["server-timing"])] == ["tot"]


def test_timing_allow_origin_echoes_a_configured_origin_only(client):
    r = client.get("/api/health", headers={"Origin": ORIGIN})
    assert r.headers["timing-allow-origin"] == ORIGIN and "Origin" in r.headers["vary"]
    r = client.get("/api/health", headers={"Origin": "http://elsewhere.example"})
    assert "timing-allow-origin" not in r.headers
    r = client.get("/api/health")
    assert "timing-allow-origin" not in r.headers


def test_cors_preflight_is_unchanged_apart_from_the_timing_headers():
    def build(with_timing: bool) -> FastAPI:
        a = FastAPI()
        a.add_middleware(CORSMiddleware, allow_origins=[ORIGIN], allow_methods=["GET"], allow_headers=["Content-Type"])
        if with_timing:
            a.add_middleware(ServerTimingMiddleware, origins=[ORIGIN])

        @a.get("/x")
        def x() -> dict:
            return {}
        return a
    h = {"Origin": ORIGIN, "Access-Control-Request-Method": "GET"}
    plain = TestClient(build(False)).options("/x", headers=h)
    timed = TestClient(build(True)).options("/x", headers=h)
    assert timed.status_code == plain.status_code == 200
    strip = lambda r: {k: v for k, v in r.headers.items() if k not in ("server-timing", "timing-allow-origin")}  # noqa
    assert strip(timed) == strip(plain) and timed.content == plain.content
    assert timed.headers["timing-allow-origin"] == ORIGIN


def test_phase_and_generation_are_no_ops_outside_a_request():
    with server_timing.phase("slice"):
        pass
    server_timing.set_generation(3)


# --- PT-UI-2b1 D-P2b-7: the Screen routes ---------------------------------------------------------------------

def test_screen_events_sends_the_timetable_s_five_metrics(client):
    r = client.get("/api/pair-trading/screen/events", params={"start": "2026-11-01", "end": "2026-11-16"})
    assert r.status_code == 200
    metrics = _metrics(r.headers["server-timing"])
    assert [n for n, _ in metrics] == ["snap", "slice", "facets", "ser", "tot"]
    assert metrics[0][1]["desc"] == f'"g{r.json()["snapshot_gen"]}"'


@pytest.mark.parametrize("path,params", [("/api/pair-trading/screen", {"anchor": "week"}),
                                         ("/api/pair-trading/screen/co-movement", {})])
def test_screen_routes_send_read_and_compute_on_a_miss_and_compute_on_a_hit(client, path, params):
    from api.analytics.pair_trading import screen as screen_analytics
    screen_analytics.clear_cache()
    miss = client.get(path, params=params)
    assert miss.status_code == 200
    m = _metrics(miss.headers["server-timing"])
    assert [n for n, _ in m] == ["read", "compute", "tot"]
    dur = {n: float(p["dur"]) for n, p in m}
    assert 0 <= dur["read"] <= dur["compute"] <= dur["tot"]
    hit = client.get(path, params=params)
    assert [n for n, _ in _metrics(hit.headers["server-timing"])] == ["compute", "tot"]
    for h in nv.RESPONSE_HEADERS:
        assert not nv.hits(miss.headers.get(h, ""), nv.VALUE_WORDS), h
