"""Several coins on one signal, with a hedge (G14, P18)."""
from __future__ import annotations

import json
import random

import numpy as np
import pandas as pd
import pytest

from api.analytics.backtest import basket, compass, run as runs, spec as specs
from api.analytics.backtest.costs import HEADLINE
from api.analytics.backtest.ledger import MICRO
from api.analytics.pair_trading.co_movement import co_movement_stats
from api.analytics.transforms.pipeline import Step, as_of_transformed
from api.data import catalog_store as cs
from api.scripts import made_up_store as made
from api.tests.analytics.backtest.conftest import copy_of, reading
from api.tests.analytics.backtest.test_engine import H, MIN, amounts, go, hours
from api.tests.analytics.backtest.test_fast_path import a_spec, files

DAILY = "ohlcv:hyperliquid-perp-all:{}:1d:close"
LEGS = [dict(instrument="ETH", weight=0.75), dict(instrument="SOL", weight=-0.25)]
PAIR = dict(series=DAILY.format("ETH"), max_age_hours=48, steps=[
    dict(op="spread", params=dict(hedge_ratio=1.0), inputs=dict(x=DAILY.format("BTC"))), dict(op="rolling_zscore", params=dict(w=10)),
    dict(op="threshold_band", params=dict(entry=1.0, exit=0.3))])


def a_basket(cutoff, **change):
    """`a_spec` with two coins and BTC against them. SOL misses an hour on 12 June, so it starts the day after."""
    base = a_spec(cutoff).model_dump(mode="json")
    base = {k: v for k, v in base.items() if k not in ("instrument", "signal_lane")}
    base |= dict(kind="basket", period=dict(start="2026-06-13", end="2026-06-26"), legs=LEGS, hedge=dict(instrument="BTC", window_days=30), signal=dict(lane="ltf"))
    return specs.parse(json.dumps(base | change))


# --- which part of the account ----------------------------------------------------------------------------------------------

def test_the_parts_add_up_to_the_exposure_hedge_included():
    spec = a_basket(1, sizing=dict(gross_exposure=1.5, mode="compounding"))
    got = basket.shares(spec, 1.0, 0.8)
    assert got == pytest.approx({"ETH": 1.5 / 1.8 * 0.75, "SOL": -1.5 / 1.8 * 0.25, "BTC": -0.8 * 1.5 / 1.8})
    rng = random.Random(1)
    for _ in range(1000):
        side, b = rng.uniform(-1, 1), rng.uniform(-3, 3)
        parts = basket.shares(spec, side, b)
        assert sum(map(abs, parts.values())) == pytest.approx(1.5 * abs(side))
        assert parts["BTC"] == pytest.approx(-b * side * 1.5 / (1 + abs(b)))
    assert set(basket.shares(spec, 1.0, None).values()) == {0.0}
    assert set(basket.shares(a_basket(1, short_policy="flat"), -1.0, 0.8).values()) == {0.0}
    assert basket.shares(a_basket(1, hedge=None), -1.0, None) == {"ETH": -1.125, "SOL": 0.375}


def test_the_beta_is_the_one_of_pair_trading(made_up):
    times = [pd.Timestamp("2026-06-13T00:10Z"), pd.Timestamp("2026-06-20T00:04Z"), pd.Timestamp("2026-06-20T00:10Z")]
    with reading(made_up):
        cutoff = runs.data.newest_run()
        got = basket.movement(a_basket(cutoff), times)
        stored = cs.latest([DAILY.format(c) for c in ("ETH", "SOL", "BTC")])
        closes = {c: stored[stored["series_id"] == DAILY.format(c)].set_index("event_ts_utc")["value"] for c in ("ETH", "SOL", "BTC")}
        gone = basket.movement(a_basket(cutoff, legs=[LEGS[0], dict(instrument="GONE", weight=0.25)]), times)
    for i, day in ((0, "2026-06-12"), (2, "2026-06-19")):
        days = pd.date_range(end=pd.Timestamp(day, tz="UTC"), periods=31, freq="D")
        r = {c: np.log(v.reindex(days).to_numpy()[1:] / v.reindex(days).to_numpy()[:-1]) for c, v in closes.items()}
        assert got[i].value == 0.75 * co_movement_stats(r["ETH"], r["BTC"], 1).beta - 0.25 * co_movement_stats(r["SOL"], r["BTC"], 1).beta
        assert got[i].at == pd.Timestamp(day, tz="UTC") + pd.Timedelta(days=1, minutes=5, seconds=30)
    assert got[1].value is None                                      # at 00:04 the day before is not stored yet
    assert [g.value for g in gone] == [None] * 3                     # one coin without a beta leaves the whole basket without


# --- the engine with more than one coin ----------------------------------------------------------------------------------

def test_all_the_money_may_be_used_hedge_included():
    spec = a_basket(1, sizing=dict(gross_exposure=2.0, mode="compounding"), margin=dict(mode="isolated", leverage=2.0))
    for b in (0.3, 0.8, 1.7, -0.6, *np.random.default_rng(2).uniform(-2, 2, 200)):
        parts = basket.shares(spec, 1.0, b)
        world = {name: hours([p] * 5) for name, p in (("ETH", 3017.3), ("SOL", 151.7), ("BTC", 61003.1))}
        run = go(world, [5 * MIN], lambda k, e: {n: s * e for n, s in parts.items()}, leverage=2.0, cell=HEADLINE)
        opened = [f for f in run.fills if f.t_ms == H]
        assert sum(abs(f.size) * f.price for f in opened) == pytest.approx(20_000) and run.account.counts["margin-capped"] == 0
        assert next(f.size * f.price for f in opened if f.leg == "BTC") == pytest.approx(-b * 2.0 / (1 + abs(b)) * 10_000)


def test_what_becomes_smaller_goes_first():
    """All money is in Y. X wants half of it: that money comes free in the same hour."""
    wants = [{"X": 0.0, "Y": 10_000.0}, {"X": 5_000.0, "Y": 5_000.0}]
    run = go({"X": hours([100.0] * 30), "Y": hours([50.0] * 30)}, [5 * MIN, 24 * H + 5 * MIN], lambda k, e: wants[k])
    assert [(f.t_ms // H, f.leg, f.size) for f in run.fills[:3]] == [(1, "Y", 200.0), (25, "Y", -100.0), (25, "X", 50.0)]
    assert run.account.counts["margin-capped"] == 0


def test_one_liquidated_coin_closes_all():
    """X falls through its limit in the third hour. Y is sold when that hour closes, pays its funding, and nothing opens again before
    the next decision."""
    world = {"X": hours([100.0] * 8, low={2: 40.0}), "Y": hours([50, 50, 50, 55, 60, 60, 60, 60], rate=0.001)}
    run = go(world, [5 * MIN], lambda k, e: {"X": 5_000.0, "Y": -5_000.0}, leverage=2.0, together=True)
    assert [(f.t_ms // H, f.leg, round(f.size, 6)) for f in run.fills] == [(1, "X", 50.0), (1, "Y", -100.0), (2, "X", -50.0), (3, "Y", 100.0)]
    assert run.fills[-1].price == 55.0 and run.held == 2
    assert amounts(run, "funding_hl")[-1] == (3, "funding_hl", 5_500_000)
    of_y = run.account.totals("Y")
    assert (of_y["price"], of_y["funding_hl"]) == (-500 * MICRO, 10_500_000)
    alone = go(world, [5 * MIN], lambda k, e: {"X": 5_000.0, "Y": -5_000.0}, leverage=2.0)
    assert alone.fills[-1].t_ms // H == 8


def test_a_basket_of_three_with_orders_that_wait():
    """A liquidation also takes away the parts of an order that were still to come."""
    from api.analytics.backtest.spec import Execution
    world = {"X": hours([100.0] * 12, low={3: 40.0}), "Y": hours([50.0] * 12), "BTC": hours([1000.0] * 12)}
    run = go(world, [5 * MIN], lambda k, e: {"X": 4_000.0, "Y": 3_000.0, "BTC": -3_000.0}, leverage=2.0, together=True,
             execution=Execution(mode="twap", twap_bars=6, latency_bars=0))
    assert max(f.t_ms // H for f in run.fills) == 4 and not any(p.size for p in run.account.positions.values())


# --- a position from a stored series ---------------------------------------------------------------------------------------

def test_a_stored_series_is_asked_as_it_was_known(made_up):
    """Equal to the reader of Step 2, which asks the store again for every moment."""
    times = [pd.Timestamp(d, tz="UTC") + pd.Timedelta(minutes=10) for d in pd.date_range("2026-04-01", "2026-06-26", freq="3D")]
    with reading(made_up):
        cutoff = runs.data.newest_run()
        spec = a_basket(cutoff, signal=PAIR, direction_config=None)
        got = basket.positions(spec.signal, times, ingest_cutoff=cutoff)
        chain = [Step(s.op, s.params, s.inputs) for s in spec.signal.steps]
        for t, answer in zip(times, got):
            rows = as_of_transformed([DAILY.format("ETH"), DAILY.format("BTC")], t, chain=chain, ingest_cutoff=cutoff, availability="exchange_close")
            assert answer.value == rows["value"].iloc[-1] and answer.at <= t
        assert {a.value for a in got} >= {-1.0, 1.0}
        old = spec.signal.model_copy(update={"max_age_hours": 24})   # yesterday's bar began more than a day ago
        assert [a.value for a in basket.positions(old, times[-2:], ingest_cutoff=cutoff)] == [None, None]


@pytest.mark.parametrize(("change", "code"), [
    ({"signal": {**PAIR, "series": "position:mine:ETH:1d:value"}}, "unknown-series"),
    ({"signal": {**PAIR, "steps": []}}, "position-out-of-range"),
    ({"signal": {**PAIR, "steps": [dict(op="rolling_zscore", params=dict(w=1))]}}, "invalid-params"),
    ({"signal": {**PAIR, "steps": [dict(op="spread", params=dict(hedge_ratio=1.0))]}}, "role-missing"),
    ({"legs": [LEGS[0], dict(instrument="DOGE", weight=0.25)]}, "no-hl-perp")])
def test_what_is_refused_reads_no_price(made_up, tmp_path, monkeypatch, change, code):
    monkeypatch.setattr(runs.market, "outcome_frame", lambda *a, **k: pytest.fail("a price was read"))
    with reading(made_up), pytest.raises(specs.SpecError) as e:
        cutoff = runs.data.newest_run()
        runs.run(a_basket(cutoff, **({"direction_config": None, "signal": PAIR} | change)), tmp_path / "x")
    assert e.value.code == code


# --- whole replays ----------------------------------------------------------------------------------------------------------

def test_a_whole_basket_is_the_same_bytes_on_both_paths(made_up, tmp_path):
    with reading(made_up):
        spec = a_basket(runs.data.newest_run())
        got = runs.run(spec, tmp_path / "quick")
        runs.run(spec, tmp_path / "slow", walk=compass.Compass)
    assert files(tmp_path / "quick") == files(tmp_path / "slow")
    decided = pd.read_parquet(tmp_path / "quick" / "decisions.parquet")
    held = decided[decided["signal"].fillna(0) != 0]
    assert len(held) > 3 and np.allclose(held.filter(like="share_").abs().sum(axis=1).astype(float), 1.5)
    assert np.allclose((held["share_BTC"] + held["beta"] * (held["share_ETH"] / 0.75)).astype(float), 0)
    assert set(got["yardsticks"]) == {"always-on", "constant-mix", "slow-mix"} and got["results"]["taker-1x"]["fills"] > 6
    ledger = pd.read_parquet(tmp_path / "quick" / "ledger.parquet")
    assert set(ledger["leg"]) == {"ETH", "SOL", "BTC"}
    assert ledger["micro"].sum() / MICRO == pytest.approx(got["results"]["taker-1x"]["account_end"] - 10_000)


def test_without_a_beta_nothing_is_held(made_up, tmp_path):
    with reading(made_up):
        got = runs.run(a_basket(runs.data.newest_run(), legs=[LEGS[0], dict(instrument="GONE", weight=0.25)], degraded_policy="hold"), tmp_path / "x")
    assert got["results"]["taker-1x"]["fills"] == 0 and got["without_a_beta"] == got["decisions"] == 14


@pytest.mark.parametrize("signal", [{}, {"signal": PAIR, "direction_config": None}], ids=["a lane", "a series"])
def test_later_rows_change_no_earlier_entry(made_up, tmp_path, signal):
    t = pd.Timestamp("2026-06-20T07:00Z")
    changed = copy_of(made_up, tmp_path / "copy")
    with made.opened(changed), cs._writer() as con:
        for table in cs.OBS_TABLES.values():
            con.execute(f"UPDATE lake.{table} SET value = value * 1.7 WHERE event_ts_utc >= TIMESTAMPTZ '{t.isoformat()}'")
            con.execute(f"UPDATE lake.{table} SET value = value * 1.7 WHERE event_ts_utc = TIMESTAMPTZ '2026-06-20T00:00Z' AND series_id LIKE '%:1d:%'")
    parts = []
    for folder, name in ((made_up, "one"), (changed, "two")):
        with reading(folder):
            runs.run(a_basket(runs.data.newest_run(), **signal), tmp_path / name)
        rows = pd.read_parquet(tmp_path / name / "ledger.parquet")
        parts.append((rows[rows["t_ms"] < t.value // 1_000_000].reset_index(drop=True), rows["micro"].sum()))
    pd.testing.assert_frame_equal(parts[0][0], parts[1][0])
    assert len(parts[0][0]) > 50 and parts[0][1] != parts[1][1]
