"""Several strategies on one account (T7 to T13). The prices, the settings and the wishes are made up; the numbers are worked out by hand."""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
import json

import numpy as np
import pandas as pd
import pytest

from api.analytics.backtest import book_report, compass, engine, market, run as runs, spec as specs, strategy_book as books
from api.analytics.backtest.costs import HEADLINE
from api.analytics.backtest.data import OutcomeFrame
from api.analytics.backtest.engine import Wild
from api.analytics.backtest.ledger import MICRO, Account
from api.analytics.backtest.market import Gone, Hours, Market
from api.analytics.strategies import book as shared
from api.analytics.strategies.book import Ask
from api.analytics.strategies.room import Leg, Wish
from api.analytics.strategies.selection import Lists
from api.scripts import made_up_store as made
from api.tests.analytics.backtest.conftest import copy_of, reading
from api.tests.analytics.backtest.test_engine import AT_OPEN, BOOK, FREE, H, MIN, amounts, anything, go, hours
from api.tests.analytics.backtest.test_fast_path import a_spec, files

D = 24 * H
WILD = Wild(0.10, {"BTC": 0.03, "ETH": 0.03}, 0.10)
NOON = 12 * H + 10 * MIN


def flat(n: int, price: float = 100.0, **change) -> Hours:
    return hours([price] * n, **change)


# ---------------------------------------------------------------- T9, the stops

def one(bars: Hours, *, side: int = 1, stop: float = 90.0, wild: Wild | None = None, coin: str = "X", **kw) -> engine.Run:
    """10,000 dollars of one coin from 01:00 on, with a stop."""
    account = Account(10_000.0)
    return engine.replay(Market(0, {"s/X": bars}, {"s/X": coin}), [5 * MIN], lambda k, e: {"s/X": Ask(side * 10_000.0, stop=stop)}, account, FREE,
                         venue="hyperliquid", leverage=1.0, execution=AT_OPEN, tiers=BOOK, wild=wild, **kw)


def fills(run: engine.Run) -> list[tuple[int, float, float]]:
    return [(f.t_ms // H, round(f.size, 9), pytest.approx(f.price)) for f in run.fills]


def test_the_stop_comes_before_the_better_price_of_the_same_hour():
    run = one(flat(6, low={3: 89}, high={3: 150}))
    assert fills(run) == [(1, 100, 100), (3, -100, 90)] and run.account.counts["stops"] == 1
    assert run.account.booked == 9_000 * MICRO
    assert fills(one(flat(6, low={3: 90.01}))) == [(1, 100, 100), (6, -100, 100)]
    assert fills(one(flat(6, low={3: 90}))) == [(1, 100, 100), (3, -100, 90)]                # touched is hit
    assert fills(one(flat(6, high={3: 111}, low={3: 50}), side=-1, stop=110)) == [(1, -100, 100), (3, 100, 110)]


def test_the_hour_of_the_entry_counts_too():
    assert fills(one(flat(6, low={1: 80}))) == [(1, 100, 100), (1, -100, 90)]


def test_after_a_jump_the_open_is_the_fill():
    jump = hours([100, 100, 100, 80, 85, 85])
    jump.close[2] = jump.low[2] = 100
    assert fills(one(jump)) == [(1, 100, 100), (3, -100, 80)]
    up = hours([100, 100, 100, 130, 125, 125])
    up.close[2] = up.high[2] = 100
    assert fills(one(up, side=-1, stop=110)) == [(1, -100, 100), (3, 100, 130)]


@pytest.mark.parametrize("coin, low, high, stop, side, price", [
    ("X", 80, 101, 90, 1, 81),                                       # 10% below 90
    ("X", 85, 101, 90, 1, 85),                                       # not past the worst price of the hour
    ("BTC", 80, 101, 90, 1, 87.3),                                   # 3%
    ("X", 89, 98.9, 90, 1, 89),                                      # from 100 to 89 is 11%, also when the high was before
    ("X", 90, 99, 90, 1, 90),                                        # exactly 10% is not more than 10%
    ("X", 99, 125, 110, -1, 121), ("ETH", 99, 125, 110, -1, 113.3), ("X", 99, 115, 110, -1, 115),
])
def test_a_wild_hour(coin, low, high, stop, side, price):
    bars = flat(6, low={3: low}, high={3: high})
    run = one(bars, side=side, stop=stop, wild=WILD, coin=coin)
    assert fills(run) == [(1, side * 100, 100), (3, -side * 100, price)]
    assert run.account.counts["wild-stops"] == (abs(high - low) > 10 or low == 89)
    assert fills(one(bars, side=side, stop=stop, coin=coin))[1] == (3, -side * 100, stop)                # the result without the rule stands beside it


def test_a_jump_in_a_wild_hour_takes_the_worse_of_the_two():
    bars = hours([100, 100, 100, 85, 90, 90], low={3: 70})
    bars.close[2] = bars.low[2] = 100
    assert fills(one(bars, wild=WILD))[1] == (3, -100, 81) and fills(one(bars))[1] == (3, -100, 85)


def test_the_jump_before_the_hour_counts_in_how_wild_it_is():
    """From 98 to 89 is 9.2%, from the close of the hour before 11%."""
    bars = hours([100, 100, 100, 98, 95, 95], low={3: 89})
    bars.close[2] = 100
    assert fills(one(bars, wild=WILD))[1] == (3, -100, 89) and fills(one(bars))[1] == (3, -100, 90)


def test_the_exchange_closes_first_when_its_price_comes_first():
    """Four times the account at 100: closed by force at 75.949. A stop at 70 never happens, and one at 80 does."""
    for stop, counted in ((70.0, "liquidations"), (80.0, "stops")):
        account = Account(10_000.0)
        run = engine.replay(Market(0, {"X": flat(6, low={3: 60})}), [5 * MIN], lambda k, e: {"X": Ask(40_000.0, stop=stop)}, account, FREE,       # noqa: B023
                            venue="hyperliquid", leverage=4.0, execution=AT_OPEN, tiers=BOOK)
        assert run.account.counts[counted] == 1 and run.account.counts["stops"] + run.account.counts["liquidations"] == 1


def test_an_order_is_not_filled_past_its_own_stop():
    fell = hours([100, 89, 95, 95])
    run = one(fell)
    assert run.fills == [] and run.account.counts["opened-past-its-stop"] == 1


def test_a_stop_ends_with_its_position():
    """Sold on the second day, and bought again on the third without a stop: nothing is left of the old one."""
    asks = [Ask(5_000.0, stop=90), Ask(), Ask(5_000.0)]
    run = go({"X": flat(96, low={80: 80})}, [k * D + 5 * MIN for k in range(3)], lambda k, e: {"X": asks[k]})
    assert run.account.counts["stops"] == 0 and len(run.fills) == 4


def with_stops(seed: int):
    """`anything` of the engine's own tests, with stops around the price, wild hours and late orders."""
    legs, moments, decide, how = anything(seed)
    rng = np.random.default_rng(seed)
    away, owned = rng.uniform(0.005, 0.05, len(moments)), seed % 5 == 0

    def ask(k: int, equity: float) -> dict[str, Ask]:
        i = moments[k] // H
        return {c: Ask(usd, stop=legs[c].close[i - 1] * (1 - away[k] if usd > 0 else 1 + away[k]) if i and usd else None) for c, usd in decide(k, equity).items() if usd >= 0 or not owned}
    how |= dict(leverage=1.0, spot=True) if owned else {}
    how |= dict(wild=Wild(0.03, {"X": 0.03}, 0.10) if seed % 2 else None, late=int(rng.integers(0, 9)))
    return legs, moments, ask, how


def test_300_random_replays_with_stops_add_up():
    counts = Counter()
    for seed in range(300):
        legs, moments, ask, how = with_stops(seed)
        run = go(legs, moments, ask, **how)
        assert run.account.booked - run.account.start == sum(run.account.totals().values())
        assert abs(sum(p.size for p in run.account.positions.values())) == 0
        assert [e.t_ms for e in run.account.entries] == sorted(e.t_ms for e in run.account.entries)
        counts += run.account.counts
    assert counts["stops"] > 1_000 and counts["wild-stops"] > 50 and counts["liquidations"] and counts["opened-past-its-stop"]


def test_later_bars_change_no_earlier_stop():
    for seed in range(60):
        legs, moments, ask, how = with_stops(seed)
        n = len(legs["X"].open)
        cut = n // 2
        other = {c: replace(h, **{f: np.r_[getattr(h, f)[:cut], getattr(h, f)[cut:] * 1.3] for f in market.PRICES}) for c, h in legs.items()}
        a, b = (go(world, moments, ask, **how).account.entries for world in (legs, other))
        assert [e for e in a if e.t_ms < cut * H] == [e for e in b if e.t_ms < cut * H]


# ---------------------------------------------------------------- T8, spot

def test_spot_has_no_funding_no_liquidation_and_its_own_fee():
    bars = flat(6, low={3: 0.5}, rate=np.nan)                        # nobody asks for a rate
    account = Account(10_000.0)
    run = engine.replay(Market(0, {"BTC": bars}), [5 * MIN], lambda k, e: {"BTC": Ask(size=50.0)}, account, HEADLINE, venue="hyperliquid", leverage=1.0,
                        execution=AT_OPEN, tiers=BOOK, spot=True)
    assert [(f.t_ms // H, f.size) for f in run.fills] == [(1, 50), (6, -50)] and not run.account.counts["liquidations"]
    assert amounts(run, "funding_hl", "funding_fallback") == []
    assert [m for _, _, m in amounts(run, "fee")] == [-round(50 * 100 * 1.0001 * 0.0007 * MICRO), -round(50 * 100 * 0.9999 * 0.0007 * MICRO)]


def test_spot_never_borrows():
    run = go({"BTC": flat(6)}, [5 * MIN], lambda k, e: {"BTC": Ask(size=500.0)}, spot=True)
    assert run.fills[0].size == 100 and run.account.counts["margin-capped"] == 1


# ---------------------------------------------------------------- T11, everything later but closing

def test_opening_and_enlarging_come_later_and_closing_does_not():
    asks = [5_000.0, 8_000.0, 2_000.0, 0.0]
    how = dict(moments=[k * D + 5 * MIN for k in range(4)], decide=lambda k, e: {"X": asks[k]})
    assert [f.t_ms // H for f in go({"X": flat(100)}, **how).fills] == [1, 25, 49, 73]
    late = go({"X": flat(100)}, **how, late=8)
    assert [(f.t_ms // H, f.size) for f in late.fills] == [(9, 50), (33, 30), (49, -60), (73, -20)]
    exact = [Ask(size=50.0), Ask(size=80.0), Ask(size=20.0), Ask()]
    assert go({"X": flat(100)}, how["moments"], lambda k, e: {"X": exact[k]}, late=8).fills == late.fills


# ---------------------------------------------------------------- T12, a coin that leaves

def leaves(at: int, n: int = 48) -> Hours:
    bars = flat(n, low={at - 5: 60}, high={at - 5: 130})
    for part in (bars.open, bars.high, bars.low, bars.close):
        part[at:] = np.nan
    bars.rate[at + 1:] = np.nan
    return replace(bars, gone=Gone(at, 96.0, "settlement-frozen-oracle", (60.0, 130.0)))


@pytest.mark.parametrize("side, how, price", [(1, {}, 96), (-1, {}, 96), (1, {"worst_exit": True}, 60), (-1, {"worst_exit": True}, 130)])
def test_a_coin_that_leaves_is_settled(side, how, price):
    run = go({"X": leaves(30)}, [5 * MIN, D + NOON], lambda k, e: {"X": side * 5_000.0} if not k else {}, **how)
    assert fills(run) == [(1, side * 50, 100), (30, -side * 50, price)]
    assert run.account.counts["settled"] == 1 and "settlement-frozen-oracle" in run.marks


def test_nobody_buys_what_has_left_and_an_order_that_waits_is_dropped():
    run = go({"X": leaves(30)}, [D + 5 * H + 5 * MIN], lambda k, e: {"X": 5_000.0})          # the first open after it is 06:00, hour 30
    assert run.fills == [] and run.account.counts["coin-left"] == 1


def test_the_day_before_nobody_knows(made_up):
    """GONE has its last hour on 10 April. No decision before knows it, and the market says it only at that hour."""
    with reading(made_up):
        cutoff = runs.data.newest_run()
        start, end = (int(pd.Timestamp(d, tz="UTC").value // 10 ** 6) for d in ("2026-04-01", "2026-04-20"))
        got = market.several(["GONE", "BTC"], "hyperliquid", start, end, ingest_cutoff=cutoff).legs
        gone = got["GONE"].gone
        assert start + gone.hour * H == int((made.GONE_AT + made.HOUR).value // 10 ** 6) and gone.mark == "settlement-proxy" and got["BTC"].gone is None
        assert gone.price == got["GONE"].close[gone.hour - 1] and gone.worst[0] == np.nanmin(got["GONE"].low[gone.hour - 24:gone.hour])
        spec = a_book(cutoff, period=dict(start="2026-04-05", end="2026-04-14"))
        past = seen(spec)
        assert not [p for p in past if p.lists.out and p.day_ms < int(pd.Timestamp("2026-04-09", tz="UTC").value // 10 ** 6)]
        assert past[-1].lists.out == {"old-data": 1}
        few = seen(spec.model_copy(update={"selection": replace(spec.selection, leverage_above=3.0)}))[0].lists.out
        assert few == {"low-leverage": 1}                       # it is in no table: 3 is assumed


@pytest.mark.parametrize("oracle, price, mark", [(2.19, 2.19, "settlement-frozen-oracle"), (2.21, 2.0, "settlement-proxy"), (1.79, 2.0, "settlement-proxy"), (None, 2.0, "settlement-proxy")])
def test_the_price_that_the_exchange_keeps_showing_counts_when_it_is_near(oracle, price, mark):
    """The last bar is 23:00 on the first day and closes at 2. The oracle price before the removal is never read."""
    def rows(sid, at, values):
        t = pd.to_datetime(at, unit="ms", utc=True)
        return pd.DataFrame({"series_id": sid, "event_ts_utc": t, "value": values, "quality_flag": "ok"})
    grid = np.arange(24) * H
    parts = [rows(f"ohlcv:hyperliquid-perp-all:X:1h:{f}", grid, np.full(24, 2.0)) for f in market.PRICES]
    parts += [rows(f"ohlcv:hyperliquid-perp-all:X:1d:{f}", [0], [v]) for f, v in (("open", 2.0), ("high", 2.0), ("low", 2.0), ("close", 2.0), ("volume", 5.0))]
    parts += [rows("perp:hyperliquid-ctx:X:1h:oracle_px", [23 * H] + [24 * H] * (oracle is not None), [2.05] + [oracle] * (oracle is not None))]
    gone = market._with_days(OutcomeFrame(pd.concat(parts, ignore_index=True), 1), "X", "hyperliquid", 0, 2 * D).gone
    assert (gone.hour, gone.price, gone.mark) == (24, price, mark)


# ---------------------------------------------------------------- days in the place of hours

def test_a_coin_with_days_only(made_up, tmp_path):
    """The price lies still at the open until the bar happens: in the last hour, or in the hour of the decision. Nobody sees the close before."""
    with made.opened(copy_of(made_up, tmp_path / "days")):
        cutoff = runs.data.newest_run()
        real = market.there
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(market, "there", lambda ids: {s for s in real(ids) if "SOL:1h:" not in s or not s.startswith("ohlcv")})
            start, end = (int(pd.Timestamp(d, tz="UTC").value // 10 ** 6) for d in ("2026-05-04", "2026-05-08"))
            sol = market.several(["SOL"], "hyperliquid", start, end, ingest_cutoff=cutoff).legs["SOL"]
            later = market.several(["SOL"], "hyperliquid", start, end, ingest_cutoff=cutoff, decided_at=1).legs["SOL"]
        whole = market.several(["SOL"], "hyperliquid", start, end, ingest_cutoff=cutoff).legs["SOL"]
    assert sol.days_only == 96 and not whole.days_only and sol.gone is None
    for d in range(4):
        day, hour = slice(d * 24, d * 24 + 24), d * 24
        for got, turn in ((sol, hour + 23), (later, hour + 1)):
            assert (got.open[turn], got.high[turn], got.low[turn], got.close[turn]) == (whole.open[hour], whole.high[day].max(), whole.low[day].min(), whole.close[hour + 23])
            for f in ("open", "high", "low", "close"):
                assert set(getattr(got, f)[hour:turn]) == {whole.open[hour]} and set(getattr(got, f)[turn + 1:hour + 24]) <= {whole.close[hour + 23]}


def test_a_stop_on_the_first_day_of_a_coin_with_days_only():
    """Bought at one in the morning; the low of that day came after it. The trade is stopped, and not taken back."""
    bars = np.full((4, 48), np.nan)
    for d, bar in enumerate(([100.0, 104.0, 80.0, 85.0], [85.0, 86.0, 84.0, 85.0])):
        market._lay(bars, d * 24, np.array(bar), 24, None)
    run = one(replace(flat(48), open=bars[0], high=bars[1], low=bars[2], close=bars[3]))
    assert [(f.t_ms // H, f.price) for f in run.fills] == [(1, 100.0), (23, 90.0)] and run.account.counts["stops"] == 1


def test_a_hole_of_one_hour_in_four_lies_still(made_up, tmp_path):
    with made.opened(copy_of(made_up, tmp_path / "hole")):
        cutoff, (start, end) = runs.data.newest_run(), (int(pd.Timestamp(d, tz="UTC").value // 10 ** 6) for d in ("2026-05-04", "2026-05-08"))
        whole, real = market.several(["SOL"], "hyperliquid", start, end, ingest_cutoff=cutoff).legs["SOL"], market.outcome_frame

        class Holes:
            def __init__(self, frame):
                self.frame = frame

            def series(self, sid):
                s = self.frame.series(sid)
                if ":1h:" in sid and sid.startswith("ohlcv"):
                    return s[~s.index.isin([pd.Timestamp("2026-05-05T06:00Z")])]
                return pd.Series(7.0, pd.DatetimeIndex([pd.Timestamp("2026-05-05T04:00Z")])) if ":4h:" in sid else s
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(market, "outcome_frame", lambda *a, **k: Holes(real(*a, **k)))
            got = market.several(["SOL"], "hyperliquid", start, end, ingest_cutoff=cutoff, decided_at=17).legs["SOL"]
    assert got.fours == 1 and got.open[30] == got.low[30] == got.close[30] == whole.close[29] and got.open[31] == whole.open[31]


def test_binance_reads_nothing_of_the_other_exchange():
    assert not [s for s in market._of("SOL", "binance") if "hyperliquid" in s] and market.ORACLE.format("SOL") in market._of("SOL", "hyperliquid")


def test_the_spread_that_was_never_measured_is_a_guess_and_says_so(made_up):
    with reading(made_up):
        start, end = (int(pd.Timestamp(d, tz="UTC").value // 10 ** 6) for d in ("2026-05-04", "2026-05-08"))
        btc = market.several(["BTC"], "hyperliquid", start, end, ingest_cutoff=10 ** 6).legs["BTC"]
    assert btc.guessed.all() and set(btc.spread) <= {1.0 * 2 * row["half_spread_bps"] for row in runs.costs.PRIOR["table"]}
    run = go({"X": replace(flat(6), guessed=np.ones(7, bool))}, [5 * MIN], lambda k, e: {"X": 5_000.0})
    assert "assumed-spread" in run.marks


# ---------------------------------------------------------------- the book

SELECTION = dict(median_days=5, min_usd_a_day=0.0, largest=None, history_days=20, max_age_hours=2.0, leverage_above=0.0, lookback_days=10, skip_days=0, vol_days=10, vol_floor=0.001)
TREND = dict(history_days=40, entry_days=10, exit=dict(kind="channels", lengths=[10], trail=None), return_days=None, stop=dict(days=10, times=3.0), funding=None,
             places=4, most_legs=3, size=0.4, most=0.9, risk=None)
WEEK = dict(history_days=40, weekday=6, each_side=1, long=0.4, short=0.4, stop=dict(days=10, times=3.0))
SHOCK = dict(limit=5.0, crash=dict(BTC=0.2, ETH=0.25), crash_others=0.5, shorts_that_stay=0.5, rise=dict(BTC=0.15, ETH=0.2), rise_others=0.4, one_coin=1.0, not_alone=["BTC", "ETH"])
LIMITS = dict(one_side=True, one_strategy=None, gross=1.0, shorts=0.5, funding=None, shock=SHOCK, change_usd=15.0, change_part=0.1, order_usd=10.0)
SPOT = dict(money=5_000.0, rule=dict(weights=dict(BTC=0.6, ETH=0.4), keep=0.5, up=["1"], down=["-1"], max_age_hours=8.0))
ROOM = dict(table={"1": [1.0, 1.0], "0": [1.0, 1.0], "-1": [0.5, 1.0]}, max_age_hours=8.0)


def a_book(cutoff, **change):
    base = a_spec(cutoff).model_dump(mode="json")
    base = {k: v for k, v in base.items() if k not in ("instrument", "signal_lane", "short_policy", "degraded_policy")}
    base |= dict(kind="strategy_book", period=dict(start="2026-03-01", end="2026-05-31"), margin=dict(mode="isolated", leverage=1.0), sizing=dict(mode="fixed_notional"),
                 coins=["BTC", "ETH", "SOL", "GONE"], order=["trend_legs", "strong_weak"], trend_legs=dict(share=0.5, rule=TREND), strong_weak=dict(share=0.5, rule=WEEK),
                 spot_season=SPOT, compass=dict(lane="ltf"), room=ROOM, selection=SELECTION, select_by="strength", limits=LIMITS, funding_hours=48,
                 fall=dict(on=0.11, off=0.055, room=0.5), wild_hour=dict(move=0.1, worse=dict(BTC=0.03, ETH=0.03), others=0.1), loss_budget=dict(warn=0.2, pause=0.3),
                 late_hours=8)
    return specs.parse(json.dumps(base | change))


def seen(spec) -> list[books.Seen]:
    times = [pd.Timestamp(int(t), unit="ms", tz="UTC") for t in runs.clock.decisions(spec.period, spec.decision_time)]
    walked = compass.QuickCompass(spec.direction_config, ingest_cutoff=spec.ingest_cutoff, first=times[0], last=times[-1])
    readings = [walked.at(t) for t in times]
    return books.seen(spec, times, books.states(spec, walked, times, readings), readings, runs.margin.TierBook.load())


class Script:
    """A book whose strategies want what is written down: per decision and strategy the legs, as `(coin, position)`."""

    def __init__(self, wishes: list[dict[str, dict[str, float]]], prices: Mapping[str, Hours], **change) -> None:
        self.wishes, days = wishes, len(wishes)
        self.spec = a_book(1, **dict(spot_season=None, coins=list(prices), limits=LIMITS | dict(shock=None), fall=None, initial_equity=1_000.0) | change)
        self.moments = [k * D + 10 * MIN for k in range(days)]
        bars = {c: books.Bars(np.array([0]), *(np.array([100.0]),) * 3) for c in prices}
        self.past = [books.Seen(0, bars, dict.fromkeys(prices, [0.0] * 48), Lists((), (), {}), None, {}, 0)] * days
        names = {f"{s}/{c}": c for s in self.spec.order for c in prices}
        self.world = book_report.World(Market(0, {n: prices[c] for n, c in names.items()}, names), None)
        self.player = book_report.Player(self.spec, self.world, self.past, self.moments, BOOK)

    def _wishes(self, book, strategy, now, memory, room):
        want = self.wishes[self.k].get(strategy, {})
        out = {c: Wish(None, "out") for c in memory.of(strategy) if c not in want}
        for c, position in want.items():
            old = memory.of(strategy).get(c)
            out[c] = Wish(old if old and old.side * position > 0 and abs(old.position) == abs(position) else
                          Leg(1 if position > 0 else -1, abs(position), 1.0, 1.0, 1.0 if position > 0 else 9_999.0, 0, 100.0), "script")
        return out

    def play(self, monkeypatch, **how):
        decide = books.Perpetuals.decide
        script = self

        def counted(book, k, equity):
            script.k = k
            return decide(book, k, equity)

        monkeypatch.setattr(books.Perpetuals, "decide", counted)
        monkeypatch.setattr(shared, "_wishes", self._wishes)
        return self.player.perps(FREE, **how)


def legs_of(run) -> list[tuple[str, int, float]]:
    return [(f.leg, f.t_ms // H, round(f.size, 6)) for f in run.fills]


def test_the_first_one_in_keeps_the_side(monkeypatch):
    """A day after `strong_weak` went short, `trend_legs` wants long: blocked, two days long. On day 4 the coin is free."""
    long, short = {"trend_legs": {"X": 0.4}}, {"strong_weak": {"X": -0.4}}
    s = Script([short, long | short, long | short, long, long], {"X": flat(130)})
    run, book = s.play(monkeypatch)
    assert legs_of(run) == [("strong_weak/X", 1, -2.0), ("strong_weak/X", 73, 2.0), ("trend_legs/X", 97, 2.0), ("trend_legs/X", 130, -2.0)]
    assert [(k, n.strategy, n.code) for k, n in book.notes] == [(k, "trend_legs", "blocked-opposite") for k in (1, 2, 3)]


def test_a_coin_belongs_to_one_strategy(monkeypatch):
    """The same side is refused too, is counted and followed like the other side, and the coin is free two days after the first one left."""
    one = {"trend_legs": {"X": 0.4}}
    two = {"strong_weak": {"X": 0.4}}
    s = Script([two, one | two, one, one, one], {"X": flat(130)}, limits=LIMITS | dict(shock=None, one_strategy=True))
    run, book = s.play(monkeypatch)
    assert legs_of(run) == [("strong_weak/X", 1, 2.0), ("strong_weak/X", 49, -2.0), ("trend_legs/X", 73, 2.0), ("trend_legs/X", 130, -2.0)]
    assert [(k, n.strategy, n.code) for k, n in book.notes] == [(k, "trend_legs", "coin-taken") for k in (1, 2)]
    assert [(b.k, b.trade.dollars) for b in book.blocked] == [(1, 200.0), (2, 200.0)]


def test_two_at_once_go_by_the_fixed_order_and_the_same_side_adds_up(monkeypatch):
    both = {"trend_legs": {"X": 0.4}, "strong_weak": {"X": -0.4}}
    assert {f.leg for f in Script([both], {"X": flat(30)}).play(monkeypatch)[0].fills} == {"trend_legs/X"}
    turned = Script([both], {"X": flat(30)}, order=["strong_weak", "trend_legs"])
    assert {f.leg for f in turned.play(monkeypatch)[0].fills} == {"strong_weak/X"}
    same = Script([{"trend_legs": {"X": 0.4}, "strong_weak": {"X": 0.2}}], {"X": flat(30)}).play(monkeypatch)[0]
    assert legs_of(same)[:2] == [("trend_legs/X", 1, 2.0), ("strong_weak/X", 1, 1.0)]


def test_what_the_blocked_trades_would_have_made(monkeypatch):
    """200 dollars long at 100 on the second day (25:00), out on the fourth (73:00) at 130: 60 dollars. Asked on two days, one trade."""
    price = [100.0] * 60 + [130.0] * 50
    long, short = {"trend_legs": {"X": 0.4}}, {"strong_weak": {"X": -0.4}}
    s = Script([short, long | short, long | short, short], {"X": hours(price)})
    _, book = s.play(monkeypatch)
    assert book_report._missed(s.player, book.blocked) == {"trend_legs": {"trades": 1, "days": 2, "would_have_made": pytest.approx(60, abs=0.3)}}
    alone, own = s.play(monkeypatch, only="trend_legs")
    assert not own.notes and legs_of(alone) == [("trend_legs/X", 25, 2.0), ("trend_legs/X", 73, -2.0)]   # by itself it is never blocked


def test_a_leg_that_stays_the_same_asks_for_no_order_and_less_is_a_part_of_the_coins(monkeypatch):
    """200 dollars at 100 are 2 coins. The price doubles; half of the leg is one coin, not 100 dollars."""
    s = Script([{"trend_legs": {"X": p}} for p in (0.4, 0.4, 0.4, 0.2)], {"X": hours([100.0] * 30 + [200.0] * 80)})
    s.past = s.player.past = [s.past[0]._replace(bars={"X": books.Bars(np.array([0]), *(np.array([p]),) * 3)}) for p in (100.0, 100.0, 200.0, 200.0)]
    assert legs_of(s.play(monkeypatch)[0])[:2] == [("trend_legs/X", 1, 2.0), ("trend_legs/X", 73, -1.0)]


def test_a_step_below_ten_dollars_is_skipped_counted_and_asked_again(monkeypatch):
    s = Script([{"trend_legs": {"X": p}} for p in (0.03, 0.02, 0.02)], {"X": flat(80)}, limits=LIMITS | dict(shock=None, change_usd=None, change_part=None))
    run, book = s.play(monkeypatch)
    assert legs_of(run) == [("trend_legs/X", 1, 0.15), ("trend_legs/X", 80, -0.15)]
    assert [(k, n.code) for k, n in book.notes] == [(1, "below-smallest-order"), (2, "below-smallest-order")]


def test_a_leg_that_was_stopped_is_the_last_leg_and_one_that_never_began_is_not(monkeypatch):
    s = Script([{"trend_legs": {"X": 0.4}}, {}, {}], {"X": flat(80, low={5: 0.9})}, wild_hour=None)
    _, book = s.play(monkeypatch)
    assert book.memory == ({}, {("trend_legs", "X"): 1})
    fell = Script([{"trend_legs": {"X": 0.4}}, {}, {}], {"X": hours([100.0] + [0.5] * 79)}, wild_hour=None)
    run, book = fell.play(monkeypatch)
    assert not run.fills and book.memory == shared.NOTHING


    again = Script([{"trend_legs": {"X": 0.4}}, {}, {"trend_legs": {"X": 0.4}}, {}, {}], {"X": flat(130, low={55: 0.9})}, wild_hour=None)
    book = again.play(monkeypatch)[1]
    assert book.memory.last == {("trend_legs", "X"): 1}              # the second leg of the same coin too


def test_all_that_was_blocked_is_followed_whatever_it_costs(monkeypatch):
    """Three trades of 500 dollars with 1,000 in the account."""
    coins = ("X", "Y", "Z")
    long, short = {"trend_legs": dict.fromkeys(coins, 1.0)}, {"strong_weak": dict.fromkeys(coins, -0.1)}
    s = Script([short, long | short, short], {c: flat(80) for c in coins}, limits=LIMITS | dict(shock=None, gross=None, shorts=None))
    _, book = s.play(monkeypatch)
    ghosts, _ = s.play(monkeypatch, follow=book.blocked)
    assert [f.size for f in ghosts.fills[:3]] == [5, 5, 5] and not ghosts.account.counts["margin-capped"]


# ---------------------------------------------------------------- T10, the shocks

def test_the_shocks_of_a_replay_by_hand():
    worst = books.Worst(a_book(1))
    worst(1, {"trend_legs/BTC": 500.0, "strong_weak/SOL": -100.0}, 1_000.0)
    assert {n: round(f["part"], 9) for n, f in worst.found.items()} == {"crash": round(0.1 - 0.025, 9), "one_coin": 0.1} and worst.worst() == "one_coin"
    worst(2, {"strong_weak/SOL": -300.0}, 1_000.0)                                           # half of the shorts is taken away: no gain counts here
    assert worst.found["rise"]["part"] == pytest.approx(0.12) and worst.found["crash"]["t_ms"] == 1
    worst(3, {"trend_legs/SOL": 200.0, "strong_weak/SOL": 200.0}, 500.0)
    assert worst.found["one_coin"] == {"part": 0.8, "usd": 400.0, "t_ms": 3, "book": {"trend_legs/SOL": 200.0, "strong_weak/SOL": 200.0}, "coin": "SOL"}
    before = dict(worst.found)
    worst(4, {}, 1_000.0)                                            # only spot: the perpetuals lose nothing
    assert worst.found == before


# ---------------------------------------------------------------- T13

def test_the_day_of_the_pause_and_the_result_around_it():
    days = pd.DataFrame({"day": pd.date_range("2026-01-01", periods=6), "account": np.array([1_100, 1_000, 880, 760, 900, 950]) * MICRO})
    assert book_report.budget(days, 1_000 * MICRO, 0.2, 0.3) == {
        "deepest_fall": pytest.approx(1 - 760 / 1_100), "warning": "2026-01-03", "pause": "2026-01-04", "made_until_the_pause": -240, "made_after_it": 190}
    calm = book_report.budget(days.iloc[:2], 1_000 * MICRO, 0.2, 0.3)
    assert calm == {"deepest_fall": pytest.approx(1 / 11), "warning": None, "pause": None}
    at_once = book_report.budget(pd.DataFrame({"day": days["day"][:1], "account": [700 * MICRO]}), 1_000 * MICRO, 0.2, 0.3)
    assert at_once["pause"] == "2026-01-01"                          # the money it began with is the first top


def test_the_yardsticks_by_hand(monkeypatch):
    """Two coins, four days of 24 hours, money 1,000 at the start. `trend_legs` holds 200 dollars of X from hour 1 to 49, `strong_weak` is short
    100 of Y from 1 to 25. On average that is 200 x 48 / 96 = 100 of X and -100 x 24 / 96 = -25 of Y."""
    prices = {c: replace(flat(96), usd=np.full(96, 1e9)) for c in ("X", "Y")}
    s = Script([{"trend_legs": {"X": 0.4}, "strong_weak": {"Y": -0.2}}, {"trend_legs": {"X": 0.4}}, {}, {}], prices)
    s.play(monkeypatch)
    out, _, _, series = book_report.play(s.player, 4)
    mix, long = out["yardsticks"]["constant-mix"]["perps"], out["yardsticks"]["always-long"]["perps"]
    assert mix["traded"] == pytest.approx(2 * 100 + 2 * 25) and long["traded"] == pytest.approx(2 * 1_000)
    # The slow mix knows only the days before: nothing on day 1; X 200 x 23 / 24 on day 2, and then the average of two and of three days.
    slow = out["yardsticks"]["slow-mix"]["perps"]
    x, y = [200 * 23 / 24, 200 * 47 / 48, 200 * 48 / 72], [100 * 23 / 24, 100 * 24 / 48, 100 * 24 / 72]
    assert slow["traded"] == pytest.approx(sum(v[0] + abs(v[1] - v[0]) + abs(v[2] - v[1]) + v[2] for v in (x, y)), rel=1e-6)
    assert {n: int(g.sum()) for n, (_, g) in series.items() if "/perps" in n} == {
        f"{n}/perps": round((v["perps"]["account_end"] - v["perps"]["account_start"]) * MICRO) for n, v in (out["results"] | out["yardsticks"]).items()}
    assert mix["average_exposure"] == pytest.approx(0.075 * 95 / 96, rel=1e-3) and long["average_exposure"] == pytest.approx(95 / 96, rel=2e-3)


def test_a_later_price_changes_nothing_of_the_slow_mix_before(monkeypatch):
    """U9: after the midnight that ends the second day everything is different; the first two days of the yardstick, costs too, are the same."""
    def gains(after):
        price = np.r_[np.linspace(100, 110, 49), np.full(47, after)]
        bars = replace(flat(96), usd=np.full(96, 1e9), **{f: price for f in ("open", "high", "low", "close")})
        s = Script([{"trend_legs": {"X": 0.4}}] * 4, {"X": bars})
        s.play(monkeypatch)
        return book_report.play(s.player, 4)[3]["slow-mix/perps"][1]

    calm, wild = gains(110.0), gains(140.0)
    assert calm[:2].tolist() == wild[:2].tolist() and calm[1] > 0 and calm[2] != wild[2]


def test_up_to_which_size_it_may_be_read(monkeypatch):
    """Bought for 200 dollars in an hour with 50,000 of trade: 1% is 500, so two and a half times."""
    bars = replace(flat(30), usd=np.r_[1e9, 50_000.0, np.full(28, 1e9)])
    s = Script([{"trend_legs": {"X": 0.4}}], {"X": bars})
    run, book = s.play(monkeypatch)
    got = book_report.scale(s.spec, s.world, book_report.Played(run, None, book, None), 0)
    assert (got["times"], got["leg"], got["hour_usd"]) == (2.5, "trend_legs/X", 50_000)
    moving = s.spec.model_copy(update={"sizing": specs.BookSizing(mode="compounding")})
    assert "not_possible" in book_report.scale(moving, s.world, book_report.Played(run, None, book, None), 0)


# ---------------------------------------------------------------- the whole, on the made-up store

@pytest.fixture(scope="module")
def whole(made_up, tmp_path_factory):
    folder = tmp_path_factory.mktemp("book")
    with reading(made_up):
        spec = a_book(runs.data.newest_run())
        got = runs.run(spec, folder / "one")
        runs.run(spec, folder / "slow", walk=compass.Compass)
    return spec, got, folder


def test_the_same_question_gives_the_same_bytes(whole):
    _, _, folder = whole
    assert files(folder / "one") == files(folder / "slow")


def test_everything_adds_up_to_the_micro_dollar(whole):
    spec, got, folder = whole
    head = got["results"]["taker-1x"]
    for pocket, name, money in (("perps", "ledger", 10_000), ("spot", "spot-ledger", 5_000)):
        rows = pd.read_parquet(folder / "one" / f"{name}.parquet")
        assert head[pocket]["account_end"] == pytest.approx(money + rows["micro"].sum() / MICRO, abs=1e-9)
    rows = pd.read_parquet(folder / "one" / "ledger.parquet")
    assert sum(s["result"] for s in got["strategies"].values()) == pytest.approx(rows["micro"].sum() / MICRO, abs=1e-6)
    assert head["account_end"] == pytest.approx(head["perps"]["account_end"] + head["spot"]["account_end"])
    assert not [k for k in head["spot"]["kinds"] if "funding" in k and head["spot"]["kinds"][k]]


def test_every_part_of_the_report_is_there(whole):
    spec, got, folder = whole
    assert set(got["results"]) == {f"{r}-{x}x" for r in ("taker", "maker") for x in ("1", "1.5", "2")}
    assert all(s["legs"] > 2 and s["alone"]["fills"] > 4 for s in got["strategies"].values()), got["strategies"]
    assert {"assumed-spread", "spot-price-proxy"} <= set(got["marks"]) and got["shocks"]["worst"] in got["shocks"]["found"]
    assert set(got["yardsticks"]) == {"always-long", "constant-mix", "slow-mix"} and got["yardsticks"]["constant-mix"]["spot"]["fills"] > 1
    assert got["beside"]["late"]["hours"] == 8 and got["beside"]["late"]["account_end"] != got["results"]["taker-1x"]["account_end"]
    assert got["size"]["times"] > 0 and got["limits"] == ["one_side", "gross", "shorts", "shock", "change_usd", "change_part", "order_usd"]
    fills_ = pd.read_parquet(folder / "one" / "fills.parquet")
    decided = pd.read_parquet(folder / "one" / "decisions.parquet")
    assert (decided["known_ms"] <= decided["t_ms"]).all() and fills_["t_ms"].min() > decided["t_ms"].min()


def test_a_book_of_spot_alone(made_up, tmp_path):
    with reading(made_up):
        got = runs.run(a_book(runs.data.newest_run(), order=[], trend_legs=None, strong_weak=None, room=None, selection=None, select_by=None), tmp_path / "spot")
    assert "perps" not in got["results"]["taker-1x"] and "shocks" not in got and got["results"]["taker-1x"]["spot"]["fills"] > 1


def test_two_averages_in_the_place_of_the_compass(made_up, tmp_path):
    room = dict(table=dict(up=[1.0, 0.0], down=[0.0, 1.0]), max_age_hours=8.0)
    with reading(made_up):
        got = runs.run(a_book(runs.data.newest_run(), compass=dict(coin="BTC", short=5, long=20), direction_config=None, room=room, spot_season=None), tmp_path / "averages")
    assert got["without_a_reading"] == 0 and set(pd.read_parquet(tmp_path / "averages" / "decisions.parquet")["state"]) == {"up", "down"}


def test_later_rows_change_no_decision(made_up):
    """What a decision had on 1 May is the same whether the store ends on 10 May or at the end of the month."""
    with reading(made_up):
        cutoff = runs.data.newest_run()
        short, long = (seen(a_book(cutoff, period=dict(start="2026-04-20", end=end))) for end in ("2026-05-10", "2026-05-31"))

    def told(s: books.Seen) -> str:
        return repr([s.day_ms, {c: [part.tolist() for part in b] for c, b in s.bars.items()}, dict(s.rates), s.lists, s.compass, s.spot, s.known_ms])
    assert [told(s) for s in short] == [told(s) for s in long[:len(short)]]


def test_the_tables_know_what_one_question_to_the_store_knows(made_up):
    """Bars, funding, the last close of spot and the moment of knowing, held against `decision_frame`, over the change from a stored past to live rows,
    a correction that came nine days later, and a coin that left."""
    with reading(made_up):
        spec = a_book(runs.data.newest_run(), period=dict(start="2026-04-01", end="2026-06-28"))
        times = [pd.Timestamp(int(t), unit="ms", tz="UTC") for t in runs.clock.decisions(spec.period, spec.decision_time)]
        past, back = books.seen(spec, times, [None] * len(times), [], runs.margin.TierBook.load()), books._days_back(spec)
        for k in (0, 8, 9, 10, 40, *range(66, len(times), 2)):
            t, now = times[k], past[k]
            names = {c: [f"ohlcv:hyperliquid-perp-all:{c}:1d:{f}" for f in ("high", "low", "close")] for c in spec.coins}
            spot = {c: f"ohlcv:binance-usdm:{c}USDT:1d:close" for c in spec.spot_season.rule.weights}
            days = pd.date_range(t.normalize() - back * pd.Timedelta(days=1), periods=back, freq="D")
            volume = [f"ohlcv:hyperliquid-perp-all:{c}:1d:volume" for c in spec.coins]
            one = runs.data.decision_frame([*(n for part in names.values() for n in part), *spot.values(), *volume], t, ingest_cutoff=spec.ingest_cutoff, start=days[0], availability="exchange_close")
            for c in spec.coins:
                for name, got in zip(names[c], now.bars[c][1:]):
                    np.testing.assert_array_equal(got, one.series(name).reindex(days).to_numpy(), err_msg=f"{t} {name}")
            assert now.spot == {c: one.series(name).reindex(days).iloc[-1] for c, name in spot.items()}
            hour = t.floor("h")
            paid = runs.data.decision_frame([f"funding:hyperliquid-perp-all:{c}:1h:rate" for c in spec.coins], t, ingest_cutoff=spec.ingest_cutoff,
                                            start=hour - pd.Timedelta(hours=spec.funding_hours + 33), availability="exchange_close")
            for c in ("SOL", "GONE"):                                # only their own exchange
                line = paid.series(f"funding:hyperliquid-perp-all:{c}:1h:rate")
                want = [line.get(hour - pd.Timedelta(hours=h + 1)) for h in range(len(now.rates[c]) + 25)][::-1]
                known = [x for x in want if x is not None]
                assert now.rates[c] == [] or now.rates[c][-len(known):] == known[-len(now.rates[c]):], f"{t} {c}"
            assert now.known_ms <= t.value // 1_000_000
            assert now.known_ms >= one.known.value // 1_000_000


def signed_like(spec: specs.StrategyBook, **change):
    """The same strategies and limits as a rule set of the order program."""
    from api.execution import rules as signed
    from api.tests.execution.made import RULES, _strategy
    whole = json.loads(spec.model_dump_json())
    raw = json.loads(json.dumps(RULES)) | dict(decision_time="00:50", perps_usd=spec.initial_equity, spot_usd=spec.spot_season.money, order=list(spec.order), limits=whole["limits"], funding_hours=spec.funding_hours)
    raw["strategies"] = {n: _strategy(whole[n]["rule"], getattr(spec, n).share if n != "spot_season" else 1.0) | change.pop("each", {}) for n in (*spec.order, "spot_season")}
    raw |= dict(selection=SELECTION, room=whole["room"], reductions=dict.fromkeys(spec.room.table, 1.0), fall=whole["fall"])
    return signed.read(json.dumps(raw | change).encode())


def own_candles(spec: specs.StrategyBook, times: list[pd.Timestamp], folder):
    from api.execution.candles import Candles
    coins = spec.coins
    kept = Candles(folder)
    first, last = times[0] - pd.Timedelta(days=60), times[-1]
    for c in coins:
        perp, spot = f"ohlcv:hyperliquid-perp-all:{c}:1d:", f"ohlcv:binance-usdm:{c}USDT:1d:"
        names = [*(perp + f for f in ("high", "low", "close", "volume")), *(spot + f for f in ("high", "low", "close", "volume") if c != "SOL"), f"funding:hyperliquid-perp-all:{c}:1h:rate"]
        rows = runs.data.decision_frame(names, last, ingest_cutoff=spec.ingest_cutoff, start=first, availability="exchange_close")
        ms = lambda index: index.to_numpy("datetime64[ms]").astype("int64").tolist()  # noqa: E731
        for base, name in ((perp, c), *(((spot, f"{c}-spot"),) if c != "SOL" else ())):
            day = pd.DataFrame({f: rows.series(base + f) for f in ("high", "low", "close", "volume")}).dropna()
            kept.add(name, "day", zip(ms(day.index), *(day[f] for f in day)), seen_ms=int(last.value // 10 ** 6))
        paid = rows.series(names[-1]).dropna()
        kept.add(c, "hour", zip(ms(paid.index), paid), seen_ms=int(last.value // 10 ** 6))
    return kept


def test_the_order_program_decides_what_the_replay_decided(made_up, tmp_path):
    """X5 (a) of Step 9: the program's own prices, its own inputs written down and read back, the memory of the replay of that day: the same orders to the last
    bit, for perpetuals and spot. Without the coin that leaves (the program's exchange says so, this store does not)."""
    from api.execution import inputs as live
    from api.execution.decide import strategies_want
    shock = SHOCK | dict(limit=5.0)
    limits = LIMITS | dict(one_strategy=True, funding=dict(long=5.0, short=5.0), shock=shock)
    coins = ["BTC", "ETH", "SOL"]
    with reading(made_up):
        spec = a_book(runs.data.newest_run(), coins=coins, limits=limits, period=dict(start="2026-03-01", end="2026-06-11"))
        times = [pd.Timestamp(int(t), unit="ms", tz="UTC") for t in runs.clock.decisions(spec.period, spec.decision_time)]
        kept, rules = own_candles(spec, times, tmp_path / "candles"), signed_like(spec)

        compared, tiers, real = [], runs.margin.TierBook.load(), books.Perpetuals._decide

        def both(self, k, held, equity):
            got = real(self, k, held, equity)
            if len(compared) == len(times):                          # the first run is the headline; the others are the same book at other costs
                return got
            now, t = self.past[k], int(self.moments[k])
            leverage = {c: tiers.at(c, t)[0][0].leverage for c in coins}
            facts = {n: live.Fact(size_decimals=5, leverage=((0, leverage[c]),)) for c in coins for n in (c, f"{c}-spot")}
            marks = {c: now.price(c) for c in coins} | {f"{c}-spot": now.spot.get(c, 1.0) for c in coins}
            reading_ = None if now.compass is None else live.Reading(state=now.compass.state, t_ms=t, version=rules.compass_version, allowed=True)
            i = live.gather(rules, kept, facts, marks, t_ms=t, code="x", compass=reading_, memory=self.memory, held=held, equity=equity, spot={}, spot_cash=spec.spot_season.money,
                            spot_equity=spec.spot_season.money, braking=self.braking, paused=())
            i = live.Inputs.model_validate_json(i.raw())
            mine = strategies_want(i)
            assert mine.orders == got.orders and mine.notes == got.notes, f"{times[k]}"
            assert repr(mine.memory) == repr(got.memory) and i.seen().spot == now.spot
            spot = [books.books.decide_spot(b, s, {c: books.spot_season.Spot(0.0, 0.0) for c in b.spot.weights}, 100.0, 100.0) for b, s in ((self.book, now), (rules.book(), i.seen()))]
            assert spot[0][0] == spot[1][0]
            compared.append((len(got.orders), len(i.raw())))
            return got
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(books.Perpetuals, "_decide", both)
            runs.run(spec, tmp_path / "replay")
    assert len(compared) == len(times) > 100 and sum(n for n, _ in compared) > 30 and max(size for _, size in compared) < 100_000


def test_the_order_program_walks_the_road_of_the_replay(made_up, tmp_path, monkeypatch):
    """X5 (b) of Step 9: the whole program with its own memory, ledger, stops and money beside the replay, hour by hour over the same prices: the same
    positions every day, and the account within a thousandth. Without the brake on the room: the program looks for the top of the account every minute and the
    replay once a day, so live it comes a little earlier (X9). Every tenth day the program is stopped and begun again, and every day checks itself."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from api.execution import check_day, inputs as live, rules as rule_sets
    from api.execution.canonical import text
    from api.execution.fake_exchange import Clock, FakeExchange
    from api.execution.main import Program
    from api.tests.execution.conftest import Owner
    coins = ["BTC", "ETH", "SOL"]
    limits = LIMITS | dict(one_strategy=True, funding=dict(long=5.0, short=5.0), shock=SHOCK | dict(limit=5.0))
    seen_runs, real = [], engine.replay

    def watched(market_, moments, decide, account, cell, **kw):
        run = real(market_, moments, decide, account, cell, **kw)
        seen_runs.append((market_, cell, run))
        return run
    with reading(made_up):
        spec = a_book(runs.data.newest_run(), coins=coins, limits=limits, period=dict(start="2026-03-01", end="2026-06-11"), fall=dict(on=0.9, off=0.5, room=0.5))
        times = [pd.Timestamp(int(t), unit="ms", tz="UTC") for t in runs.clock.decisions(spec.period, spec.decision_time)]
        past, tiers = seen(spec), runs.margin.TierBook.load()
        own_candles(spec, times, tmp_path / "program" / "candles")
        monkeypatch.setattr(runs.engine, "replay", watched)
        runs.run(spec, tmp_path / "replay")
    world, cell, replayed = next(r for r in seen_runs if any("SOL" in n for n in r[0].legs))
    legs = {world.coins.get(n, n): (n, b) for n, b in world.legs.items()}
    filled = {(f.t_ms, f.leg): f.price for f in replayed.fills}

    rules = signed_like(spec, each=dict(orders_a_day=99, turnover_a_week=999.0, wait_hours=0.0), day_nothing_new=1.0, day_closes=1.0, closes_at_fall=1.0)
    clock = Clock(world.start)
    x = FakeExchange(clock, {n: 100.0 for c in coins for n in (c, f"{c}-spot")}, size_decimals=5, usd=spec.initial_equity, spot_usd=spec.spot_season.money, fee=cell.fee("perp", "hyperliquid"))
    owner, now = Owner(Ed25519PrivateKey.generate()), {}

    def start():
        return Program(tmp_path / "program", x, clock, owner.key.public_key(), commit="x", fetch=lambda *_: None, message=lambda _: None,
                       compass=lambda: None if now["seen"].compass is None else live.Reading(state=now["seen"].compass.state, t_ms=clock.now_ms - round(now["seen"].compass.age_hours * H), version=rules.compass_version, allowed=True))

    def sign(p, cmd, **fields):
        box = tmp_path / "program" / "exec_inbox"
        box.mkdir(exist_ok=True)
        (box / "a.json").write_bytes(owner.file(owner.command(p.state, cmd, at=clock.now_ms, **fields)))
        p.tick()

    digest = rule_sets.digest(rules)
    (tmp_path / "program" / "rules").mkdir()
    (tmp_path / "program" / "rules" / f"{digest}.json").write_bytes(text(rule_sets.dump(rules)).encode())
    p = start()
    sign(p, "approve_rules", target=digest)
    for s in rules.strategies:
        sign(p, "start_strategy", strategy=s)
    sign(p, "arm", target=digest, mode="dry_run")
    moments = {int(t.value // 10 ** 6) // D * D: k for k, t in enumerate(times)}
    sizes: dict[str, float] = dict.fromkeys(coins, 0.0)
    by_hour: dict[int, list] = {}
    for f in replayed.fills:
        by_hour.setdefault(f.t_ms, []).append(f)
    apart, compared, held = [], 0, 0
    send = x.send

    def at_the_next_open(o):
        """The replay fills at 01:00 with its spread; the made-up exchange does the same with what comes at 00:50."""
        if getattr(o, "market", None) == "perp":
            i = (clock.now_ms // H * H + H - world.start) // H
            bars = legs[o.coin][1]
            x.move(o.coin, float(bars.open[i]) * (1 + (1 if o.buy else -1) * cell.slip(float(bars.spread[i]))))
        return send(o)
    monkeypatch.setattr(x, "send", at_the_next_open)
    for i in range(world.hours):
        t = world.start + i * H
        clock.now_ms = max(clock.now_ms, t)
        for f in by_hour.get(t, ()):
            sizes[world.coins.get(f.leg, f.leg)] += f.size
        later = []
        for c, (name, bars) in legs.items():
            n = float(x.at.get(c, (0, 0.0))[0])
            if not np.isfinite(bars.open[i]):
                continue
            opened = float(bars.open[i])
            if n and np.isfinite(bars.rate[i]):
                x.fund(c, round(-n * opened * float(bars.rate[i]), 6))
            x.move(c, opened)
            mine = [float(s.trigger) for s in x.stops.values() if s.coin == c]
            if mine and x.at[c][0]:                                  # of its two stops the nearer one
                near, worst = (max(mine), float(bars.low[i])) if n > 0 else (min(mine), float(bars.high[i]))
                if (worst - near) * n <= 0:                          # the hour touched it: filled at the price the replay has for it
                    price = filled.get((t, name), near) * (1 - (1 if n > 0 else -1) * cell.slip(float(bars.spread[i])))
                    later.append((c, x.at[c][0], min(price, near) if n > 0 else max(price, near)))
        if t % D:                                                    # in the hour of the decision the replay decides first, and then looks at the stops
            for c, _, price in later:
                x.move(c, price)
        p.tick()
        if (k := moments.get(t)) is not None:
            held += any(sizes.values())
            for c in coins:
                a, b = float(x.at.get(c, (0, 0.0))[0]), sizes[c]
                compared += 1
                # Who comes last when a limit is nearly full gets what is left, and that hangs on the last cent of the account.
                if c not in {c_ for c_, *_ in later} and abs(a - b) > 0.01 * max(abs(a), abs(b)):
                    apart.append((str(times[k].date()), c, a, b))
            if k % 10 == 9:
                p.ledger.close()
                p = start()
                sign(p, "arm", target=digest, mode="dry_run")
            clock.now_ms = t + 50 * MIN
            now["seen"] = past[k]
            for c in coins:
                level = tiers.at(c, clock.now_ms)[0][0].leverage
                x.fact[c] = live.Fact(size_decimals=5, leverage=((0, level),))
                ahead = float(legs[c][1].open[i + 1])                # both turn dollars into coins at the price of 01:00
                x.move(c, ahead if np.isfinite(ahead) else past[k].price(c))
                if c in past[k].spot:
                    x.move(f"{c}-spot", past[k].spot[c])
            p.tick()
            for c, size, price in later:
                if x.at[c][0] == size:
                    x.move(c, price)
            p.tick()
            assert check_day.main(["--ledger", str(tmp_path / "program" / "exec_ledger.sqlite3"), "--reports", str(tmp_path / "program" / "exec_reports")]) == 0
            for f in (tmp_path / "program" / "exec_reports").iterdir():
                runs_ms = clock.now_ms / 1000
                __import__("os").utime(f, (runs_ms, runs_ms))
    for c, (_, bars) in legs.items():                                 # the replay ends with everything sold at the last price, with its costs
        x.move(c, float(bars.close[-1]))
    equity = x.equity() - sum(abs(float(n)) * x.price[c].mark * (cell.fee("perp", "hyperliquid") + cell.slip(float(legs[c][1].spread[-1]))) for c, (n, _) in x.at.items())
    told = [e.body["text"] for e in p.ledger.read() if e.kind in ("told", "held_back") and "text" in e.body and e.body.get("severity") != "info"]
    p.ledger.close()
    assert not apart and p.state.lock is None, (len(apart), apart[:8], told[:6], equity, replayed.account.booked / MICRO)
    assert abs(equity / (replayed.account.booked / MICRO) - 1) < 0.001
    assert compared > 300 and held > 50 and len(replayed.fills) > 30


def test_a_book_on_the_prices_of_binance_with_a_spot_pocket(made_up, tmp_path):
    """Perpetuals pay Binance's fee there, the spot pocket always Hyperliquid's; the two never touch."""
    with reading(made_up):
        here = a_book(runs.data.newest_run(), coins=["BTC", "ETH"])
        there_ = here.model_copy(update={"venue": "binance"})
        got = {s.venue: runs.run(s, tmp_path / s.venue) for s in (here, there_)}
    one, other = (got[v]["results"]["taker-1x"] for v in ("hyperliquid", "binance"))
    assert one["spot"] == other["spot"] and one["perps"] != other["perps"] and other["perps"]["fills"] > 0
    assert not [s for s in got["binance"]["inputs"] if s.startswith("funding:hyperliquid")] and got["binance"]["made_up"] is True


def test_only_coins_that_could_be_traded_are_read(made_up):
    with reading(made_up):
        spec = a_book(runs.data.newest_run())
        past = seen(spec)
    top = [s._replace(lists=Lists(tuple(p for p in s.lists.long if p.coin != "SOL"), tuple(p for p in s.lists.short if p.coin != "SOL"), {})) for s in past]
    assert "SOL" in books.taking_part(spec, past) and "SOL" not in books.taking_part(spec, top)


@pytest.mark.parametrize("change", [
    dict(order=["trend_legs"]), dict(order=["trend_legs", "trend_legs"]), dict(room=None), dict(coins=["BTC", "BTC"]), dict(late_hours=24),
    dict(trend_legs=dict(share=0.6, rule=TREND)), dict(trend_legs=dict(share=0.5, rule=TREND | dict(size=2.0))), dict(trend_legs=dict(share=0.5, rule=TREND | dict(extra=1))),
    dict(trend_legs=dict(share=0.5, rule={k: v for k, v in TREND.items() if k != "risk"})), dict(limits={k: v for k, v in LIMITS.items() if k != "gross"}),
    dict(compass=dict(coin="BTC", short=5, long=20)), dict(direction_config=None), dict(loss_budget=dict(warn=0.4, pause=0.3)),
])
def test_a_description_that_is_not_whole_is_refused(change):
    with pytest.raises(specs.SpecError) as e:
        a_book(1, **change)
    assert e.value.code == "validation-error"


def test_a_description_has_one_name():
    assert specs.digest(a_book(1)) == specs.digest(specs.parse(a_book(1).model_dump_json())) != specs.digest(a_book(1, late_hours=7))
