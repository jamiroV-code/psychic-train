"""AC-4 "written to and read back from the store" (Phase 03 Step B9): the golden fixture goes through
`bar_store.write_bars` (Parquet) and `read_usd_bars` (DuckDB) before the analytics run."""
from __future__ import annotations

import pytest

from api.analytics.pair_trading import screen
from api.data.pair_trading import bar_store
from api.tests.pair_trading.fixtures.bars.helpers import install
from api.tests.pair_trading.test_screen_golden import DAY, LAST, NOW, H, registry, universe, write_fixture


@pytest.fixture(autouse=True)
def _fixture(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    install(tmp_path, monkeypatch, registry=registry())
    write_fixture()
    yield
    screen.clear_cache()


def test_store_roundtrip_then_golden_value():
    files = list(bar_store._root().glob("bbb-fixture/binance-spot/BBBUSDT/1h/*.parquet"))
    assert [p.name for p in files] == ["2026.parquet"]
    s = bar_store.read_usd_bars("bbb-fixture", "1h", DAY, LAST + H, now=NOW).frame.set_index("ts_open")
    assert s.loc[DAY, "open"] == 100.0 and s.loc[DAY, "open_usd"] == pytest.approx(100 * 1.000)   # read back
    assert s.loc[LAST, "close_usd"] == pytest.approx(120 * 0.999)
    r = screen.build_screen("day", "1h", "usd", [], NOW, universe=universe())
    line = next(x for x in r.lines if x.coin_id == "bbb-fixture")
    assert line.values[-1] == pytest.approx(120 * 0.999 / (100 * 1.000) - 1, rel=1e-12)   # +19.880%
    assert line.source_id == "binance-spot" and line.market == "BBBUSDT" and line.fx_source_id == "bitstamp-spot"
