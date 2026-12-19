"""PT-Supply-PIT (UI spec 12 row 12', UI-41; Timetable frozen 5.3.1): the Supply tab values a past unlock through the
timetable's point-in-time path. Golden: equal to Phase 06 `compute()` with the price date the last UTC day completed
at the event's t0. Property: no bar closing after t0 changes it. A future unlock keeps today's close."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import pytest

from api.analytics.pair_trading import supply, timeline_footprint as tf, unlock_measures as um
from api.data.pair_trading import bar_store
from api.tests.pair_trading import timeline_v2_world as w
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, install

NOW = datetime(2026, 12, 15, 6, 0, tzinfo=timezone.utc)
START = date(2026, 9, 1)
CID = "usd-coin-fixture"


@pytest.fixture
def world(tmp_path, monkeypatch):
    install(tmp_path, monkeypatch, registry=json.loads(json.dumps(REGISTRY)))
    w.setup(monkeypatch)
    days = [START + timedelta(days=i) for i in range(105)]
    write({d0: 2.0 + 0.01 * i for i, d0 in enumerate(days)}, {d0: 1_000_000.0 + 1000.0 * i for i, d0 in enumerate(days)})
    w.curated_day(date(2026, 11, 20), {CID: [w.unlock_ev("past", "2026-11-10", tokens="5000000"),
                                            w.unlock_ev("ahead", "2026-12-20", tokens="5000000"),
                                            w.unlock_ev("month", "2026-11", precision="month", end="2026-11-30",
                                                        tokens="5000000")]})
    return days


def write(closes: dict[date, float], volumes: dict[date, float]) -> None:
    rows = [{"ts_open": pd.Timestamp(d0, tz="UTC"), "open": c, "high": c, "low": c, "close": c, "volume_base": 1.0,
             "volume_quote": volumes[d0], "trade_count": 1, "taker_buy_base": None, "fetched_at": pd.Timestamp(NOW),
             "source_id": "binance-spot", "market": "DLXUSD", "quote": "USD"} for d0, c in sorted(closes.items())]
    bar_store.write_bars(CID, "binance-spot", "DLXUSD", "1d", rows, now=NOW)


def _events():
    return {e.event_id: e for e in supply.unlocks(CID, "DLX", NOW).events}


def test_a_past_unlock_equals_compute_at_the_point_in_time_price_date(world):
    ev = _events()["past"]
    assert ev.valued_at_event and ev.inputs.price_date == "2026-11-09"           # t0 10 Nov 00:00 -> D = 9 Nov
    t0 = datetime(2026, 11, 10, tzinfo=timezone.utc)
    ref, inputs = um.compute("5000000", um.load_supply(CID, NOW), um.load_price(CID, t0, price_date=date(2026, 11, 9)))
    assert ev.usd_value.value == ref["usd_value"].value == pytest.approx(5_000_000 * (2.0 + 0.01 * 69))
    assert ev.usd_vs_average_daily_volume.value == ref["usd_vs_average_daily_volume"].value
    assert inputs.window_end == "2026-11-08"
    today, _ = um.compute("5000000", um.load_supply(CID, NOW), um.load_price(CID, NOW))
    assert ev.usd_value.value != today["usd_value"].value                           # not the current-day figure
    assert tf.price_date(int(t0.timestamp() * 1000), int(NOW.timestamp() * 1000)) == date(2026, 11, 9)


def test_future_and_month_dated_unlocks_keep_todays_close(world):
    e = _events()
    assert not e["ahead"].valued_at_event and e["ahead"].inputs.price_date == "2026-12-14"
    assert not e["month"].valued_at_event


@pytest.mark.parametrize("changed", [date(2026, 11, 10), date(2026, 11, 20), date(2026, 12, 10)])
def test_no_bar_closing_after_t0_changes_a_past_valuation(world, changed):
    before = _events()["past"]
    write({changed: 999.0}, {changed: 9e12})                    # the 10 Nov bar closes 11 Nov 00:00, after t0
    after = _events()["past"]
    assert (after.usd_value.value, after.usd_vs_average_daily_volume.value) == (
        before.usd_value.value, before.usd_vs_average_daily_volume.value)
