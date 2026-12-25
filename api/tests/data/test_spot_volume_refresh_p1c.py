"""Step 8 (Option B): `spot_volume_refresh.refresh_once` wires `defillama_dex` next to `defillama` fees."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

import httpx
import pytest

from api.data import spot_volume_refresh
from api.data.attention import defillama, store, web_evidence
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows, set_toggle


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


TODAY = date(2026, 12, 16)


def _ts(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())


def _seed_defillama_map(isolated_cache, mapping: dict) -> None:
    p = defillama.map_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(mapping), encoding="utf-8")


def _make_handler(seen: list[str]):
    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen.append(url)
        if "/summary/fees/uniswap" in url:
            return httpx.Response(
                200,
                json={"totalDataChart": [[_ts(date(2026, 12, 14)), 100.0], [_ts(date(2026, 12, 15)), 120.0]]},
            )
        if "/summary/dexs/uniswap" in url:
            return httpx.Response(
                200,
                json={"totalDataChart": [[_ts(date(2026, 12, 14)), 500000.0], [_ts(date(2026, 12, 15)), 600000.0]]},
            )
        return httpx.Response(404)

    return handler


def test_switch_off_makes_zero_dex_volume_requests_and_fees_unchanged(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["defillama-dex-volume"])
    set_toggle(tmp_path, monkeypatch, [])
    _seed_defillama_map(isolated_cache, {"UNI": {"kind": "protocol", "name": "uniswap", "v": 2}})
    seen: list[str] = []

    with httpx.Client(transport=httpx.MockTransport(_make_handler(seen))) as client:
        out = spot_volume_refresh.refresh_once(["UNI"], today=TODAY, client=client, sleep=lambda _s: None)

    assert not any("/summary/dexs/" in u or "/overview/dexs/" in u for u in seen)
    assert "dex_volume_ctx" not in out
    assert out["defillama"]["written"] == 2
    assert len(store.read_points("defillama", "UNI")) == 2
    assert store.read_points("dex_volume_ctx", "UNI") == []


def test_switch_on_writes_dex_volume_ctx_and_keeps_fees_unchanged(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, ["defillama-dex-volume"])
    set_toggle(tmp_path, monkeypatch, ["attention_dex_volume_ctx"])
    _seed_defillama_map(isolated_cache, {"UNI": {"kind": "protocol", "name": "uniswap", "v": 2}})
    seen: list[str] = []

    with httpx.Client(transport=httpx.MockTransport(_make_handler(seen))) as client:
        out = spot_volume_refresh.refresh_once(["UNI"], today=TODAY, client=client, sleep=lambda _s: None)

    assert any("/summary/fees/uniswap" in u for u in seen)
    assert any("/summary/dexs/uniswap?dataType=dailyVolume" in u for u in seen)
    assert out["defillama"]["written"] == 2
    assert out["dex_volume_ctx"]["written"] == 2
    assert out["dex_volume_ctx"]["ok"] == 1
    assert len(store.read_points("defillama", "UNI")) == 2
    pts = dict(store.read_points("dex_volume_ctx", "UNI"))
    assert pts[date(2026, 12, 14)] == pytest.approx(500000.0)
    assert pts[date(2026, 12, 15)] == pytest.approx(600000.0)
    rows = web_evidence.read_rows("dex_volume_ctx", "UNI")
    assert all(r.method == "defillama-dex-volume" for r in rows.values())
