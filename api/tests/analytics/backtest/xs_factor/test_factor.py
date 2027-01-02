"""The momentum factor on made-up prices. Hand-made tables for the rules; a store of fourteen coins for the whole road."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from api.analytics.backtest import campaigns, clock, costs, engine, market, run as runs, spec as specs
from api.analytics.backtest.ledger import Account
from api.analytics.backtest.spec import SpecError
from api.analytics.backtest.xs_factor import panel, report, weights
from api.analytics.backtest.xs_factor.rules import REGISTERED, WITHOUT
from api.data import catalog_store as cs
from api.scripts import made_up_store as made
from api.tests.analytics.backtest.conftest import copy_of, reading

HOUR, DAY = pd.Timedelta(hours=1), pd.Timedelta(days=1)
START, HOURS_FROM, LIVE, END = (pd.Timestamp(d, tz="UTC") for d in ("2026-01-01", "2026-04-20", "2026-06-08", "2026-06-15"))
COINS = ["BTC", *(f"C{i:02d}" for i in range(1, 15))]
GONE, YOUNG, LATE_BAR = "C13", "C14", ("C05", pd.Timestamp("2026-06-09T12:00Z"))
GONE_AT, LISTED = pd.Timestamp("2026-05-20T08:00Z"), pd.Timestamp("2026-03-10", tz="UTC")
CORRECTED = ("C03", pd.Timestamp("2026-06-08T08:00Z"))
PERIOD = dict(start="2026-04-01", end="2026-06-14")


def _prices():
    """Every coin with its hours: open, high, low, close, volume, and what an hour of holding cost."""
    rng = np.random.default_rng(7)
    grid = pd.date_range(START, END, freq="h", inclusive="left")
    common = rng.normal(0, 0.004, len(grid))
    for i, coin in enumerate(COINS):
        drift = 0.0 if coin == "BTC" else (i - 7) * 8e-5             # strong and weak coins
        close = (100.0 + i) * np.exp(np.cumsum(common + rng.normal(drift, 0.004 + 0.0004 * i, len(grid))))
        bars = pd.DataFrame({"open": np.r_[close[0], close[:-1]], "close": close, "volume": rng.lognormal(8 - i / 4, 0.3, len(grid))}, index=grid)
        bars["high"], bars["low"] = bars[["open", "close"]].max(axis=1) * 1.002, bars[["open", "close"]].min(axis=1) * 0.998
        bars = bars[:GONE_AT - HOUR] if coin == GONE else bars[LISTED:] if coin == YOUNG else bars
        yield coin, bars, pd.Series(rng.normal(1e-5, 2e-5, len(bars)), bars.index)


HOW = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}


def _store(folder):
    raw, how = {}, HOW
    for coin, bars, paid in _prices():
        for field in how:
            raw[f"ohlcv:hyperliquid-perp-all:{coin}:1h:{field}"] = bars[field][HOURS_FROM:]
            for step, name in (("4h", "4h"), ("1D", "1d")):
                raw[f"ohlcv:hyperliquid-perp-all:{coin}:{name}:{field}"] = bars[field].resample(step).agg(how[field])
        raw[f"funding:hyperliquid-perp-all:{coin}:1h:rate"] = paid
    now = cs._now
    with made.opened(folder):
        cs.lake_root().mkdir(parents=True)
        (cs.lake_root() / made.MARK).write_text("made up\n", encoding="utf-8")

        def put(rows, at):
            cs._now = lambda: at
            done = cs.append_batch("raw_exchange", rows, knowledge_ts_utc=None, source_version_base=f"{made.MADE_UP}7", run_meta={"dataset_id": made.DATASET})
            assert not done.rows_refused
        try:
            put(made._batch(raw, None, LIVE, "backfill"), LIVE + pd.Timedelta(minutes=5))
            for at in pd.date_range(LIVE, END - 4 * HOUR, freq="4h"):                                # every four hours what closed
                rows = made._batch(raw, at, at + 4 * HOUR, "ok")
                day = rows["series_id"].str.contains(":1d:")
                rows = rows[~day]
                if at.hour == 20:
                    rows = pd.concat([rows, made._batch({s: v for s, v in raw.items() if ":1d:" in s}, at.normalize(), at.normalize() + DAY, "ok")])
                late = rows["series_id"].str.startswith(f"ohlcv:hyperliquid-perp-all:{LATE_BAR[0]}:4h:") & (rows["event_ts_utc"] == LATE_BAR[1])
                put(rows[~late], at + 4 * HOUR + pd.Timedelta(minutes=6))
                if late.any():
                    put(rows[late], at + 7 * HOUR)
            sid = f"ohlcv:hyperliquid-perp-all:{CORRECTED[0]}:4h:close"
            put(pd.DataFrame({"series_id": [sid], "event_ts_utc": [CORRECTED[1]], "value": [raw[sid][CORRECTED[1]] * 1.10], "quality_flag": ["ok"]}), CORRECTED[1] + pd.Timedelta(days=3))
        finally:
            cs._now = now
    return folder


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    return _store(tmp_path_factory.mktemp("factor") / "store")


def a_factor(name="M1", cutoff=10**6, **change):
    fields = (REGISTERED | WITHOUT)[name]
    at = "01:00:00" if fields["rebalance"] == "weekly_saturday" else "17:00:00"
    base = dict(v=1, kind="xs_factor", period=PERIOD, venue="hyperliquid", decision_time=at, execution=dict(mode="next_open", latency_bars=0), margin=dict(mode="isolated", leverage=2.0),
                sizing=dict(gross_exposure=1.0, mode="fixed_notional"), initial_equity=10_000.0, ingest_cutoff=cutoff, coins=COINS, factor=fields)
    return specs.parse(json.dumps(base | change))


def times_of(spec):
    return [pd.Timestamp(int(t), unit="ms", tz="UTC") for t in clock.decisions(spec.period, spec.decision_time)]


# ---------------------------------------------------------------- which versions exist

def test_only_the_registered_versions_exist():
    assert {n: a_factor(n).factor.name for n in (*REGISTERED, *WITHOUT)} == {n: n for n in (*REGISTERED, *WITHOUT)}
    assert len({specs.digest(a_factor(n)) for n in (*REGISTERED, *WITHOUT)}) == 12
    for change in (dict(lookback_days=7), dict(lambda_carry=0.3), dict(dead_zone=0.01), dict(size="top50", hedge="btc_beta"), dict(skip_days=None)):
        with pytest.raises(SpecError, match="validation-error"):
            a_factor(factor=REGISTERED["M1"] | change)
    for change in (dict(decision_time="16:00:00"), dict(margin=dict(mode="isolated", leverage=3.0)), dict(sizing=dict(gross_exposure=0.5, mode="fixed_notional")),
                   dict(execution=dict(mode="next_open", latency_bars=1)), dict(venue="binance"), dict(coins=COINS[1:] * 2)):
        with pytest.raises(SpecError, match="validation-error"):
            a_factor(**change)


# ---------------------------------------------------------------- places, buffer, weights

def test_out_first_and_then_in():
    """Ten coins. In at the highest fifth, kept to 0.70; a coin that falls from the top to the bottom turns in one step."""
    coins = [f"c{i}" for i in range(10)]
    share = np.arange(10) / 9
    fifth = np.minimum(5, 1 + (5 * np.arange(10)) // 9).astype(float)
    inside = np.ones(10, bool)
    got = weights.members({}, inside, fifth, share, coins, buffer=True, shorts=True)
    assert got == {"c0": -1, "c1": -1, "c8": 1, "c9": 1}
    before = {"c7": 1, "c6": 1, "c2": -1, "c3": -1, "c0": 1, "c9": -1}
    got = weights.members(before, inside, fifth, share, coins, buffer=True, shorts=True)
    assert got == {"c0": -1, "c1": -1, "c2": -1, "c7": 1, "c8": 1, "c9": 1}                            # c6 (0.67) and c3 (0.33) left; c0 and c9 turned
    assert weights.members(before, inside, fifth, share, coins, buffer=False, shorts=False) == {"c8": 1, "c9": 1}
    inside[9] = False
    assert "c9" not in weights.members({"c9": 1}, inside, fifth, share, coins, buffer=True, shorts=True)


def test_a_place_of_a_fifth_is_no_way_in():
    """Of eleven coins the third from below stands at 0.20 and in the second fifth."""
    from api.analytics.transforms.causal.xs import cross
    x = np.arange(11.0)[None]
    inside = np.ones((1, 11), bool)
    share, fifth = cross.pct_rank(x, inside, cross.PctRank()).fields["share"][0], cross.quantile_bin(x, inside, cross.QuantileBin()).fields["bin"][0]
    assert share[2] == 0.2 and "c2" not in weights.members({}, inside[0], fifth, share, [f"c{i}" for i in range(11)], buffer=True, shorts=True)


def test_weights_keep_their_limit():
    rng = np.random.default_rng(1)
    for _ in range(300):
        vol = rng.lognormal(0, 1.2, rng.integers(1, 30))
        most = float(rng.choice([0.15, 0.25]))
        w, limit = weights.inverse(vol, most)
        assert abs(w.sum() - 1) <= 1e-12 and (w >= 0).all() and (w <= limit + 1e-12).all() and limit == max(most, 1 / len(vol))
        free = w < limit - 1e-12
        if free.sum() > 1:                                           # the others keep their proportions
            ratio = w[free] * vol[free]
            np.testing.assert_allclose(ratio, ratio[0])
    np.testing.assert_allclose(weights.inverse(np.array([1.0, 2.0, 4.0]), None)[0], [4 / 7, 2 / 7, 1 / 7])
    np.testing.assert_allclose(weights.inverse(np.array([1.0, 10.0, 10.0, 10.0, 20.0]), 0.25)[0], [0.25, 0.75 * 2 / 7, 0.75 * 2 / 7, 0.75 * 2 / 7, 0.75 / 7])


def by_hand(spec, raw, *, vol=None, inside=None, days=None):
    """Scores of made-up numbers: one row per decision."""
    from api.analytics.transforms.causal.xs import cross
    raw = np.asarray(raw, float)
    inside = np.ones(raw.shape, bool) if inside is None else inside
    k, n = raw.shape
    return panel.Scores(tuple(spec.coins), inside, raw, cross.pct_rank(raw, inside, cross.PctRank()).fields["share"], cross.quantile_bin(raw, inside, cross.QuantileBin()).fields["bin"],
                        np.ones(raw.shape) if vol is None else vol, np.full(raw.shape, 100.0), np.zeros(k, int), np.full((k, 91, n), np.nan) if days is None else days, [None] * k, np.zeros(k, int))


def moments_of(spec):
    return clock.decisions(spec.period, spec.decision_time).tolist()


def test_three_saturdays_by_hand():
    """M0: the fifth that rose most against the fifth that fell most, new every Saturday at 01:00, half the money on each side."""
    spec = a_factor("M0-7", coins=COINS[:10], period=dict(start="2026-04-03", end="2026-04-19"))
    up, down = np.arange(10.0), np.arange(10.0)[::-1]
    raw = [up] * 17
    raw[8] = down                                                    # Saturday 11 April
    vol = np.ones((17, 10))
    vol[:, 9] = 3.0                                                  # the wildest coin gets a quarter of its leg
    got = weights.targets(spec, moments_of(spec), by_hand(spec, raw, vol=vol))
    assert [k for k, g in enumerate(got) if g] == [1, 8, 15]
    first = {COINS[0]: -0.25, COINS[1]: -0.25, COINS[8]: 0.375, COINS[9]: 0.125}
    assert got[1].weights == pytest.approx(first) and got[15].weights == pytest.approx(first)
    assert got[8].weights == pytest.approx({COINS[0]: 0.25, COINS[1]: 0.25, COINS[8]: -0.375, COINS[9]: -0.125})
    assert (got[8].table["enter"], got[8].table["leave"], got[8].table["flip"]) == (0, 0, 4)


def test_seven_parts_of_the_same_are_one_book_and_come_one_by_one():
    spec = a_factor(coins=COINS[:10], period=dict(start="2026-04-01", end="2026-04-10"))
    got = weights.targets(spec, moments_of(spec), by_hand(spec, [np.arange(10.0)] * 10))
    whole = {COINS[0]: -0.25, COINS[1]: -0.25, COINS[8]: 0.25, COINS[9]: 0.25}
    for k, target in enumerate(got):
        part = min(k + 1, 7) / 7
        assert target.weights == pytest.approx({c: w * part for c, w in whole.items()}) and target.table["formed"] == min(k + 1, 7)
    assert got[0].table["code"] == "cap-relaxed"                     # two coins a leg: each has half


def test_too_few_coins_is_a_flat_part():
    spec = a_factor(coins=COINS[:10], period=dict(start="2026-04-01", end="2026-04-09"))
    inside = np.ones((9, 10), bool)
    inside[7, 3] = False
    got = weights.targets(spec, moments_of(spec), by_hand(spec, [np.arange(10.0)] * 9, inside=inside))
    assert got[7].table["code"] == "universe-too-small" and sum(map(abs, got[7].weights.values())) == pytest.approx(6 / 7)


def test_the_hedge_takes_the_movement_of_bitcoin_away():
    spec = a_factor("M2", coins=COINS[:10], period=dict(start="2026-04-01", end="2026-04-07"))
    r = np.random.default_rng(3).normal(0, 0.03, 90)
    beta = np.array([1.0] + [0.5] * 7 + [1.5, 2.5])
    days = 100 * np.exp(np.cumsum(np.vstack([np.zeros(10), r[:, None] * beta]), axis=0))
    got = weights.targets(spec, moments_of(spec), by_hand(spec, [np.arange(10.0)] * 7, days=np.repeat(days[None], 7, axis=0)))[6]
    g = 1 / (1 + 2.0)                                                # the long leg moves twice as much as Bitcoin
    assert got.weights == pytest.approx({"BTC": -2 * g, COINS[8]: g / 2, COINS[9]: g / 2}) and sum(map(abs, got.weights.values())) == pytest.approx(1)
    broken = days.copy()
    broken[:40, 9] = np.nan                                          # one coin without a beta leaves, the other stays
    got = weights.targets(spec, moments_of(spec), by_hand(spec, [np.arange(10.0)] * 7, days=np.repeat(broken[None], 7, axis=0)))[6]
    assert got.table["code"] == "no-beta cap-relaxed" and got.weights == pytest.approx({"BTC": -1.5 / 2.5, COINS[8]: 1 / 2.5})


def test_the_dead_zone_looks_at_what_is_held():
    """A coin moved from 5 to 6.2 % of the money: left. To 7 %: brought back. Going out and coming in always trade."""
    spec = a_factor(coins=COINS[:10])
    scores = by_hand(spec, [np.zeros(10)])
    account = Account(10_000.0)
    for coin, size in ((COINS[0], 6.2), (COINS[1], 7.0), (COINS[2], 0.5)):
        account.fill(0, coin, size, 100.0, leverage=2.0, fee=0.0, slip=0.0)
    want = weights.Target({COINS[0]: 0.05, COINS[1]: 0.05, COINS[3]: 0.004}, {})
    notes = []
    got = weights.decider(spec, [want], scores, account, notes)(0, 10_000.0)
    assert got == pytest.approx({COINS[1]: 500.0, COINS[2]: 0.0, COINS[3]: 40.0}) and notes[0]["left_by_the_dead_zone"] == pytest.approx(0.012)
    assert weights.decider(spec, [None], scores, account)(0, 10_000.0) == {}


# ---------------------------------------------------------------- what was known

def test_the_fast_way_is_the_slow_way(store):
    """To the last bit, with a late bar, a correction three days later, a coin that leaves and one that is young."""
    with reading(store):
        cutoff = runs.data.newest_run()
        for name in ("M1", "M2", "M3", "M0-7"):
            spec = a_factor(name, cutoff)
            times = times_of(spec)
            fast = panel.scores(spec, times)
            for k in (*range(0, 66, 11), *range(66, len(times), 1 if name == "M1" else 4)):
                slow = panel.of_moment(spec, times[k])
                for field in ("inside", "raw", "share", "fifth", "vol", "close", "nulls", "days"):
                    np.testing.assert_array_equal(getattr(fast, field)[k], getattr(slow, field)[0], err_msg=f"{name} {field} {times[k]}")
                assert fast.known_ms[k] is None or fast.known_ms[k] <= times[k].value // 1_000_000
        spec = a_factor("M1", cutoff)
        times, got = times_of(spec), panel.scores(spec, times_of(spec))
    late = [str(times[k].date()) for k in np.flatnonzero(got.late)]
    assert late == [str(LATE_BAR[1].date())] and not got.inside[times.index(LATE_BAR[1].normalize() + 17 * HOUR), COINS.index(LATE_BAR[0])]
    young, gone = (got.inside[:, COINS.index(c)] for c in (YOUNG, GONE))
    assert str(times[int(young.argmax())].date()) == str((LISTED + 60 * DAY).date())                   # the sixtieth whole day is over
    assert gone[0] and str(times[int(np.flatnonzero(gone)[-1])].date()) == "2026-05-19"


def test_later_rows_change_no_decision(store):
    with reading(store):
        cutoff = runs.data.newest_run()
        short, long = (a_factor("M1", cutoff, period=dict(start="2026-04-01", end=end)) for end in ("2026-06-10", "2026-06-14"))
        a, b = panel.scores(short, times_of(short)), panel.scores(long, times_of(long))
    for field in ("inside", "raw", "share", "fifth", "vol", "close"):
        np.testing.assert_array_equal(getattr(a, field), getattr(b, field)[:len(a.inside)])


def test_a_contract_without_a_market_takes_no_part(store, monkeypatch):
    monkeypatch.setitem(panel.HYPERPS, "C02", ["2026-01-01", "2026-05-10"])
    monkeypatch.setitem(panel.HYPERPS, "C04", ["2026-05-20", None])
    with reading(store):
        spec = a_factor("M0-7", runs.data.newest_run())
        times, got = times_of(spec), panel.scores(spec, times_of(spec))
    for coin, is_in in (("C02", lambda t: t >= pd.Timestamp("2026-05-11", tz="UTC")), ("C04", lambda t: t < pd.Timestamp("2026-05-20", tz="UTC"))):
        assert got.inside[:, COINS.index(coin)].tolist() == [is_in(t) for t in times]


# ---------------------------------------------------------------- the whole road

def test_a_replay_of_the_first_version(store, tmp_path):
    with reading(store):
        spec = a_factor("M1", runs.data.newest_run())
        got = runs.run(spec, tmp_path / "one")
        again = runs.run(spec, tmp_path / "two")
        quiet = market.several(["C01"], "hyperliquid", *(int(pd.Timestamp(d, tz="UTC").value // 1_000_000) for d in ("2026-04-01", "2026-06-15")), ingest_cutoff=spec.ingest_cutoff, decided_at=17)
    assert json.dumps(got) == json.dumps(again)
    assert got["factor"] == "M1" and len(got["results"]) == 12 and next(iter(got["results"])) == "taker-1x" and "slow-mix" in got["yardsticks"]
    cost = {name: r["costs"] for name, r in got["results"].items()}
    assert cost["taker-2x"] < cost["taker-1.5x"] < cost["taker-1x"] < cost["half-1x"] < 0 and cost["taker-1x"] < cost["taker-1x-weekend-as-a-day"] < 0
    head, legs = got["results"]["taker-1x"], got["legs"]
    assert set(legs) == {"long", "short"}
    for group in ("price", "funding", "costs"):
        assert sum(leg[group] for leg in legs.values()) == pytest.approx(head[group], abs=1e-6)
    assert head["counts"]["settled"] >= 1 and head["marks"] and not head["ruined"]
    assert got["about_the_decisions"]["not_known_yet"] == 1 and got["about_the_decisions"]["decisions_that_moved"] == 75
    table = pd.read_parquet(tmp_path / "one" / "decisions.parquet")
    assert table["left_by_the_dead_zone"].sum() > 0 and table["formed"].tolist()[:8] == [1, 2, 3, 4, 5, 6, 7, 7] and (table["known_ms"] <= table["t_ms"]).all()
    assert {"fill-4h", "oracle-proxy-4h", "liquidation-check-4h"} <= set(got["marks"]) and "fill-1d" not in got["marks"]
    assert table["beta_gap_btc"].abs().max() < 1 and table["gross"].iloc[0] == pytest.approx(1.0)
    assert quiet.legs["C01"].fours == 19 * 24 and got["coarse_bars"]["fill-4h"] > 0
    weight = pd.read_parquet(tmp_path / "one" / "weights.parquet").groupby("t_ms")["weight"].agg(lambda w: w.abs().sum())
    assert weight.iloc[7:].between(0.5, 1 + 1e-9).all()
    fills = pd.read_parquet(tmp_path / "one" / "fills.parquet")
    hour, end = pd.to_datetime(fills["t_ms"], unit="ms").dt.hour, fills["t_ms"].max()
    forced = head["counts"]["settled"] + head["counts"].get("liquidations", 0)
    assert int(((hour != 18) & (fills["t_ms"] != end)).sum()) == forced                                # else the first open after the decision


def test_a_replay_on_binance_with_days_alone(tmp_path):
    """Decided at one o'clock on the bar that closed at midnight, filled at the next midnight; paid every eight hours."""
    raw = {}
    for coin, bars, paid in _prices():
        raw |= {f"ohlcv:binance-usdm:{coin}USDT:1d:{f}": bars[f].resample("1D").agg(how) for f, how in HOW.items()}
        raw[f"funding:binance-usdm:{coin}USDT:8h:rate"] = paid.resample("8h").sum()
    with made.opened(tmp_path / "binance"):
        cs.lake_root().mkdir(parents=True)
        (cs.lake_root() / made.MARK).write_text("made up\n", encoding="utf-8")
        cs.append_batch("raw_exchange", made._batch(raw, None, END, "backfill"), knowledge_ts_utc=None, source_version_base=f"{made.MADE_UP}7", run_meta={"dataset_id": made.DATASET})
        spec = a_factor("M1", runs.data.newest_run(), venue="binance", decision_time="01:00:00")
        got = runs.run(spec, tmp_path / "one")
        slow = [panel.of_moment(spec, t) for t in times_of(spec)[::15]]
        fast = panel.scores(spec, times_of(spec))
    for one, k in zip(slow, range(0, len(fast.inside), 15)):
        np.testing.assert_array_equal(fast.share[k], one.share[0])
    fills = pd.read_parquet(tmp_path / "one" / "fills.parquet")
    close = raw["ohlcv:binance-usdm:BTCUSDT:1d:close"]
    mine = fills[(fills["leg"] == "BTC") & (fills["t_ms"] < fills["t_ms"].max())]
    assert len(mine) and set(pd.to_datetime(mine["t_ms"], unit="ms").dt.hour) == {2}
    np.testing.assert_allclose(mine["price"], close.reindex(pd.to_datetime(mine["t_ms"], unit="ms", utc=True).dt.normalize()))
    assert "fill-1d" in got["marks"] and got["coarse_bars"]["fill-4h"] == 0 and got["results"]["taker-1x"]["funding"] != 0


def test_both_sides_add_up_when_a_coin_is_opened_and_closed_by_force_in_one_hour():
    fills = [engine.Fill(5, "A", 10.0, 1.0), engine.Fill(5, "A", -10.0, 0.5), engine.Fill(9, "A", -3.0, 1.0), engine.Fill(7, "BTC", 2.0, 1.0)]
    rows = pd.DataFrame([(5, "A", "price", -5_000_000), (5, "A", "fee", -1_000), (9, "A", "price", 2_000_000), (6, "A", "price", 0), (7, "BTC", "price", 1_000_000)],
                        columns=["t_ms", "leg", "kind", "micro"])
    run = type("Run", (), {"fills": fills})()
    got = report.legs(run, rows, None)
    assert got["long"]["result"] == pytest.approx(-4.001) and got["short"]["result"] == pytest.approx(2.0)
    assert report.legs(run, rows, "BTC") == {"long": {"price": -3.0, "funding": 0.0, "costs": -0.001, "result": -3.001}, "hedge": {"price": 1.0, "funding": 0.0, "costs": 0.0, "result": 1.0}}


def test_a_rate_above_the_cap_of_a_coin_that_is_never_traded_stops_everything(store, monkeypatch):
    with reading(store):
        spec, real = a_factor("M1", runs.data.newest_run()), panel.history

        def high(*a, **k):
            rows = real(*a, **k).rows.copy()
            rows.loc[rows["series_id"].astype(str).eq("funding:hyperliquid-perp-all:C14:1h:rate"), "value"] = 0.06
            return type("H", (), {"rows": rows})
        monkeypatch.setattr(panel, "history", high)
        with pytest.raises(panel.funding.FundingIntegrityError, match="C14"):
            panel.scores(spec, times_of(spec))


def test_what_counts_as_late():
    """Only a first arrival that came too late; a correction of what was known, and a second late version, do not count again."""
    spec = a_factor("M1")
    clock_ = panel._clock(spec, np.array([int(pd.Timestamp(f"2026-05-{d:02d}T17:00Z").value // 1_000_000) for d in (10, 11, 12)], "int64"))
    close = np.full((len(clock_.bars), 2), np.nan)
    close[clock_.row[1], 0] = 1.0                                    # known in time
    grid = panel._Grid(close, close.copy(), close.copy(), np.full((len(clock_.days), 2), np.nan), np.full((len(clock_.days), 2), np.nan), np.full((len(clock_.hours), 2), np.nan))
    late = [panel._Late(2, "close", int(clock_.row[1]), 0, 2.0, 0), panel._Late(2, "close", int(clock_.row[1]), 1, 2.0, 0), panel._Late(3, "close", int(clock_.row[1]), 1, 3.0, 0),
            panel._Late(3, "high", int(clock_.row[2]), 1, 3.0, 0)]
    assert panel._waiting(clock_, grid, late).tolist() == [[False, False], [False, True], [False, True]]


def test_all_versions_run(store, tmp_path):
    with reading(store):
        cutoff = runs.data.newest_run()
        got = {n: runs.run(a_factor(n, cutoff), tmp_path / n) for n in ("M0-7", "M2", "M3", "M1-weekly")}
    assert set(got["M2"]["legs"]) == {"long", "hedge"} and got["M2"]["legs"]["hedge"]["price"] != 0
    assert got["M0-7"]["about_the_decisions"]["decisions_that_moved"] == 11 == got["M1-weekly"]["about_the_decisions"]["decisions_that_moved"]
    assert {g["results"]["taker-1x"]["account_end"] for g in got.values()}.__len__() == 4


def test_too_much_that_came_late_stops_the_run(store, tmp_path, monkeypatch):
    monkeypatch.setattr(runs, "MOST_NOT_KNOWN", 0.0005)
    with reading(store), pytest.raises(SpecError, match="too-much-came-late"):
        runs.run(a_factor("M1", runs.data.newest_run()), tmp_path / "one")


def test_another_constant_is_another_run(store, monkeypatch, tmp_path):
    spec = a_factor()
    one = runs.run_digest(spec, None)
    other = tmp_path / "constants.json"
    other.write_text(costs.FACTOR_PATH.read_text(encoding="utf-8").replace("2.0", "2.5"), encoding="utf-8")
    (tmp_path / "hyperps.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(costs, "FACTOR_PATH", other)
    assert runs.run_digest(spec, None) != one


def test_a_sudden_rise_against_a_short():
    from api.analytics.backtest.engine import Fill, Run
    price = np.r_[np.full(24, 100.0), np.full(24, 131.0), np.full(24, 170.0), np.full(24, 230.0)]
    none = np.zeros(97)
    there = market.Market(0, {"X": market.Hours(price, price, price, price, none, none, none)})
    run = Run(None, [Fill(0, "X", -1.0, 100.0), Fill(50 * 3_600_000, "X", 1.0, 170.0)], frozenset(), 0, 0.0, False)
    assert report.jumps(run, there) == 1                             # the second day; on the third it rose 30 % at most; on the fourth nothing was held


# ---------------------------------------------------------------- the lock

def test_no_real_prices_before_the_numbers_are_measured(store, tmp_path, monkeypatch):
    """Registering is refused, and so is a run with every token, before one value is read."""
    file = dict(name="m", hypothesis="h", stage=2, human_prior_cutoff=None, carried_from=None, tries=[dict(name="M1", role="candidate", spec=a_factor().model_dump(mode="json"))])
    with pytest.raises(SpecError, match="prior-not-measured"):
        campaigns.read(json.dumps(file))
    monkeypatch.setitem(costs.PRIOR, "frozen", True)                 # freezing the spreads opens the books and not the factor
    assert costs.measured("strategy_book") and not costs.measured("xs_factor")
    real = copy_of(store, tmp_path / "real")
    (real / "cache" / "lake" / made.MARK).unlink(missing_ok=True)
    asked = []
    with made.opened(real):
        for mark in cs.lake_root().glob(made.MARK):
            mark.unlink()
        monkeypatch.setattr(runs.data, "may_look", lambda *a: None)  # as if a token of the ledger were given
        monkeypatch.setattr(cs, "_read", lambda *a, **k: asked.append(a))
        with pytest.raises(SpecError, match="prior-not-measured"):
            runs.run(a_factor(), tmp_path / "no")
    assert asked == [] and not (tmp_path / "no").exists()


def test_what_decides_never_sees_what_happened():
    from api.tests.tooling_guards._common import API_DIR
    from api.tests.tooling_guards.test_transform_separation import imports
    folder = API_DIR / "analytics" / "backtest" / "xs_factor"
    for name in ("panel.py", "rules.py"):
        assert not [m for m in imports(folder / name) if "outcome" in m.lower() or m.endswith((".market", ".engine", ".ledger"))], name
    assert not [m for m in imports(folder / "weights.py") if "outcome" in m.lower() or m.endswith((".several", ".load", ".Market"))]
