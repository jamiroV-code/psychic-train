"""A failed source's values read `source-unavailable` on every route (REF 4, REF 8.6, REF 16.3, AC-20).

On the seeded stack: after a recorded success then a recorded failure of the conversion source (`kraken-spot`) or a
CoinGecko row source, every value that depends on it keeps its last good value and date and reads
`source-unavailable` with `unavailable_since`, never `ok`; a recorded success again gives back the same response.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import screen
from api.data.pair_trading import sources
from api.main import app
from api.tests.pair_trading.test_seed_conditions import _seed_all

client = TestClient(app)
P = "/api/pair-trading"
FX = "kraken-spot"
# `/timeline` no longer embeds the conditions figures (Timetable v2 Slice 1b, D1b-1): the page reads `/conditions`.
FX_ROUTES = ["/screen", "/screen/co-movement", "/screen/co-movement/grid?symbol=AVAX",
             "/pair/context?long=AVAX&short=HBAR", "/conditions"]
CG = {"coingecko-global": "/conditions/market", "coingecko-categories": "/conditions/market",
      "coingecko-market-chart": "/conditions/aggregate-prices"}
VOLATILE = {"generated_at", "as_of"}  # times of the request itself


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    facts, mp = _seed_all(tmp_path_factory, "seed-source-unavailable", True)
    yield facts
    screen.clear_cache()
    mp.undo()


@pytest.fixture(autouse=True)
def _on_stack(stack, monkeypatch):
    """The per-test isolation points at a fresh cache; read the seeded stack instead."""
    from api.data import cache
    from api.data.pair_trading import identity
    monkeypatch.setattr(cache, "CACHE_ROOT", stack["root"])
    monkeypatch.setenv(identity.ENV, str(stack["root"] / "identity.json"))
    monkeypatch.setenv(sources.ENV, str(stack["root"] / "sources.json"))
    screen.clear_cache()
    yield
    screen.clear_cache()


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _get(path: str) -> dict:
    r = client.get(P + path)
    assert r.status_code == 200, (path, r.text)
    return r.json()


def _strip(node):
    if isinstance(node, dict):
        return {k: _strip(v) for k, v in node.items() if k not in VOLATILE and k != "sources"}
    if isinstance(node, list):
        return [_strip(x) for x in node]
    return node


def _values(node, hit):
    """Every value envelope (`state` + `value` + `prov`) whose provenance `hit` names, and every screen line."""
    if isinstance(node, dict):
        prov = node.get("prov")
        if "state" in node and isinstance(prov, dict) and hit(prov):
            yield node
        elif "values" in node and "fx_source_id" in node and hit({"fx_source_id": node["fx_source_id"]}):
            yield node
        for v in node.values():
            yield from _values(v, hit)
    elif isinstance(node, list):
        for v in node:
            yield from _values(v, hit)


def _fx(prov: dict) -> bool:
    return FX in (prov.get("fx_source_id") or "")


def _carries(v: dict) -> bool:
    return v.get("value") is not None or any(x is not None for x in v.get("values") or [])


def _record(sid: str, ok: bool, at: datetime) -> None:
    sources.record_status(sid, ok=ok, at=_iso(at))
    screen.clear_cache()


def test_failed_conversion_source_marks_every_converted_value(stack):
    now = datetime.now(timezone.utc)
    _record(FX, True, now - timedelta(hours=2))
    ok = {p: _get(p) for p in FX_ROUTES}
    for p, body in ok.items():
        assert not [v for v in _values(body, _fx) if v["state"] == "source-unavailable"], p
    since = _iso(now - timedelta(hours=1))
    _record(FX, False, now - timedelta(hours=1))
    try:
        for p in FX_ROUTES:
            got = [v for v in _values(_get(p), _fx) if _carries(v)]
            assert got, f"{p}: no converted value found"
            for v in got:
                assert v["state"] == "source-unavailable" and v["unavailable_since"] == since, (p, v)
                assert v.get("prov") is None or v["prov"]["observed_at"], (p, v)
    finally:
        _record(FX, True, now - timedelta(hours=2))
    for p, body in ok.items():
        assert _strip(_get(p)) == _strip(body), p


@pytest.mark.parametrize("sid", sorted(CG))
def test_failed_coingecko_source_marks_its_figures(stack, sid):
    if not stack["conditions"]["coingecko_seeded"]:
        pytest.skip("CoinGecko copies are not seeded off Windows")
    now = datetime.now(timezone.utc)
    path = CG[sid]
    _record(sid, True, now - timedelta(hours=2))
    ok = _get(path)
    mine = lambda prov: prov.get("source_id") == sid  # noqa: E731
    assert not [v for v in _values(ok, mine) if v["state"] == "source-unavailable"]
    since = _iso(now - timedelta(hours=1))
    _record(sid, False, now - timedelta(hours=1))
    try:
        got = [v for v in _values(_get(path), mine) if v["value"] is not None]
        assert got, f"{sid}: no stored figure found"
        for v in got:
            assert v["state"] == "source-unavailable" and v["unavailable_since"] == since, v
            assert v["prov"]["observed_at"], v
    finally:
        _record(sid, True, now - timedelta(hours=2))
    assert _strip(_get(path)) == _strip(ok)
