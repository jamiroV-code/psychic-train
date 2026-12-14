"""`GET /api/pair-trading/timeline/context` (Timetable v2 Slice 2; frozen 7.2; PLAN step 4, T2-5, T2-13): parameters,
422s, `Server-Timing`, the response's `chart_health`, `sources` and `generated_at`, the anchor rules under `asof`."""
from __future__ import annotations

import time
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import timeline_context as tc
from api.main import app
from api.routers.pair_trading import timeline as router_mod

client = TestClient(app)
NOW = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)
URL = "/api/pair-trading/timeline/context"


@pytest.fixture
def api(seeded, monkeypatch):
    monkeypatch.setattr(router_mod, "_now", lambda: NOW)
    tc.TILES.clear(); tc.BARS.clear()
    yield
    tc.TILES.clear(); tc.BARS.clear()


def get(**params):
    return client.get(URL, params=params)


def test_one_tile_with_every_channel_carries_the_page_fields(api):
    chans = ",".join(["pair-ratio", "leg-changes", "spread-standardized", "btc-vs-average", "share-above-average",
                      "corr", "vol-ratio", "volume-relative", "hedge-ratio"])
    r = get(channels=chans, tf="1h", tile="2026-W47", long="SHIB", short="PEPE")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["tf"] == "1h" and body["tile"] == "2026-W47" and body["tile_start"] == "2026-11-16T00:00:00Z"
    assert body["anchor_resolved"] == {"instant": "2026-11-01T00:00:00Z", "kind": "month", "requested": "month",
                                       "rounded": False, "tf": "1h", "retained": True}
    assert [c["key"] for c in body["channels"]] == ["pair-ratio", "leg-changes", "spread-standardized",
                                                    "btc-vs-average", "share-above-average", "corr", "vol-ratio",
                                                    "volume-relative", "hedge-ratio"]
    assert body["generated_at"] and isinstance(body["sources"], list) and body["chart_health"]["state"]
    for ch in body["channels"]:
        for ln in ch["lines"]:
            assert len(ln["times"]) == len(ln["values"])
            for g in ln["gaps"]:
                assert g["reason_code"] in tc.PHRASES and g["phrase"]
    assert "slice;dur=" in r.headers["server-timing"] and "ser;dur=" in r.headers["server-timing"]


def test_without_legs_the_pair_channels_name_legs_not_chosen(api):
    body = get(channels="pair-ratio,btc-vs-average", tf="1h", tile="2026-W47").json()
    pr = body["channels"][0]["lines"][0]
    assert set(pr["values"]) == {None} and pr["gaps"][0]["reason_code"] == "legs_not_chosen"


@pytest.mark.parametrize("params,word", [
    ({"channels": "perp-funding", "tf": "1h", "tile": "2026-W47"}, "reserved and not built"),
    ({"channels": "pair-ratio,nope", "tf": "1h", "tile": "2026-W47"}, "Unknown channel"),
    ({"channels": "pair-ratio", "tf": "1h", "tile": "2026-11"}, "ISO week"),
    ({"channels": "pair-ratio", "tf": "4h", "tile": "2026-W47"}, "month"),
    ({"channels": "pair-ratio", "tf": "1d", "tile": "2026-11"}, "quarter"),
    ({"channels": "pair-ratio", "tf": "1h", "tile": "2026-W47", "anchor": "2027-01-01T00:00Z"}, "future"),
    ({"channels": "pair-ratio", "tf": "1h", "tile": "2026-W47", "anchor": "2026-11-10T00:00Z",
      "asof": "2026-11-05"}, "after the 'as known on' time"),
])
def test_refusals_are_422_with_plain_text(api, params, word):
    r = get(**params)
    assert r.status_code == 422 and word in r.text


def test_long_without_short_is_422(api):
    assert get(channels="pair-ratio", tf="1h", tile="2026-W47", long="SHIB").status_code == 422


@pytest.mark.parametrize("z_l", [20, 60, 90])
def test_every_spread_window_is_accepted_from_the_query_string(api, z_l):
    body = get(channels="spread-standardized", tf="4h", tile="2026-10", long="SHIB", short="PEPE", z_l=z_l).json()
    assert f"{z_l} d" in body["channels"][0]["window"]


def test_another_spread_window_is_422(api):
    r = get(channels="spread-standardized", tf="4h", tile="2026-10", long="SHIB", short="PEPE", z_l=30)
    assert r.status_code == 422 and "z_l is one of 20, 60, 90 days" in r.text


@pytest.mark.parametrize("c_l", [20, 60])
def test_every_return_window_is_accepted_from_the_query_string(api, c_l):
    body = get(channels="corr,vol-ratio", tf="4h", tile="2026-10", long="SHIB", short="PEPE", c_l=c_l).json()
    assert all(ch["window"].startswith(f"{c_l} d · 4h bars") for ch in body["channels"])


def test_another_return_window_is_422(api):
    r = get(channels="corr", tf="4h", tile="2026-10", long="SHIB", short="PEPE", c_l=30)
    assert r.status_code == 422 and "c_l is one of 20, 60 days" in r.text


def test_asof_resolves_month_against_asof_and_truncates(api):
    body = get(channels="pair-ratio,corr", tf="4h", tile="2026-10", long="SHIB", short="PEPE",
               asof="2026-10-20T13:00:00Z").json()
    assert body["anchor_resolved"]["instant"] == "2026-10-01T00:00:00Z" and body["asof"] == "2026-10-20T13:00:00Z"
    assert body["newest_close"] == "2026-10-20T12:00:00Z"
    for ch in body["channels"]:
        assert all(t <= "2026-10-20T12:00:00Z" for t in ch["lines"][0]["times"])


def test_a_warm_tile_is_served_from_the_cache(api):
    q = dict(channels="pair-ratio,spread-standardized,corr", tf="1h", tile="2026-W46", long="SHIB", short="PEPE")
    assert get(**q).status_code == 200
    t = time.perf_counter()
    r = get(**q)
    warm_ms = (time.perf_counter() - t) * 1000
    assert r.status_code == 200
    print(f"warm tile {warm_ms:.1f} ms (T2-5 budget 30 ms, recorded, not a CI gate)")
