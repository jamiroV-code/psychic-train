"""TT-50 (Timetable v2 Slice 5): on the Pair page, the compact timetable's L1 (`pair-ratio`, `100 x R_t / R_anchor`)
at the default anchor equals the Pair chart's ratio change (`R_k / R_0 - 1`) at the last bar, at the Pair page's tf.
Both routes read the same stored bars (the Phase 04 golden store); nothing is recomputed here beyond the unit change."""
from __future__ import annotations

from datetime import datetime

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.analytics.pair_trading import pair as pair_analytics
from api.analytics.pair_trading import screen
from api.analytics.pair_trading import timeline_context as tc
from api.data.pair_trading import coingecko_store
from api.main import app
from api.routers.pair_trading import pair as pair_router
from api.routers.pair_trading import timeline as timeline_router
from api.tests.pair_trading.cg_fakes import FakeCodec
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_pair_golden import NOW, path, registry, universe, write, write_fx

client = TestClient(app)
LEGS = {"long": "LGT", "short": "SHC"}
MONTH = pd.Timestamp("2026-11-01T00:00", tz="UTC")
N = 18 * 24 + 12                                     # 2026-11-01 00:00 .. 2026-11-19 11:00 opens; newest close 12:00


@pytest.fixture(autouse=True)
def _store(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    tc.TILES.clear(); tc.BARS.clear()
    monkeypatch.setattr(pair_router, "_now", lambda: NOW)
    monkeypatch.setattr(timeline_router, "_now", lambda: NOW)
    monkeypatch.setattr(pair_analytics.universe_data, "load", lambda _today: universe())
    monkeypatch.setattr(coingecko_store, "DEFAULT_CODEC", FakeCodec())
    install(tmp_path, monkeypatch, registry=registry())
    # Hourly bars from the month's start (the default anchor, `month`) to the golden clock's newest close.
    write("long-usdt", path(100, 120, n=N), t0=MONTH)
    write("short-usdc", path(50, 45, n=N), t0=MONTH)
    write_fx("usdt-usd", {N - 1: (1.0, 0.999)}, n=N, t0=MONTH)
    write_fx("usdc-usd", {N - 1: (1.0, 1.001)}, n=N, t0=MONTH)
    yield
    screen.clear_cache()
    tc.TILES.clear(); tc.BARS.clear()


def _tile(iso: str, tf: str) -> str:
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if tf == "1h":
        y, w, _ = d.isocalendar()
        return f"{y}-W{w:02d}"
    return f"{d.year}-{d.month:02d}"


def test_l1_at_the_default_anchor_equals_the_pair_charts_ratio_change_at_the_last_bar():
    pair = client.get("/api/pair-trading/pair", params={**LEGS, "tf": "1h"})
    assert pair.status_code == 200, pair.text
    p = pair.json()
    assert p["ratio_change"]["state"] == "ok" and p["anchor_resolved"]["requested"] == "month"
    last = p["ratio"]["times"][-1]
    ctx = client.get("/api/pair-trading/timeline/context",
                     params={"channels": "pair-ratio", "tf": "1h", "tile": _tile(last, "1h"), **LEGS})
    assert ctx.status_code == 200, ctx.text
    c = ctx.json()
    assert c["anchor_resolved"]["instant"] == p["anchor_resolved"]["instant"]   # the same default anchor
    line = c["channels"][0]["lines"][0]
    priced = [t for t, v in zip(line["times"], line["values"]) if v is not None]
    assert priced and priced[-1] == last                                         # the same last joined bar
    l1 = line["values"][line["times"].index(last)]
    assert l1 / 100 - 1 == pytest.approx(p["ratio_change"]["value"], rel=1e-9, abs=1e-12)
