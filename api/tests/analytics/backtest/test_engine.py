"""The walk through the hours: examples worked out by hand, 500 random replays that add up, and nothing from a later hour."""
from __future__ import annotations

from dataclasses import replace
import random

import numpy as np
import pytest

from api.analytics.backtest import clock, engine, margin
from api.analytics.backtest.costs import CELLS, HEADLINE, Cell
from api.analytics.backtest.engine import DataGap, replay
from api.analytics.backtest.ledger import Account
from api.analytics.backtest.market import Hours, Market
from api.analytics.backtest.spec import Execution

H, MIN = 3_600_000, 60_000
BOOK = margin.TierBook({"names": {"X": [[0, [[0, 40]]]], "Y": [[0, [[0, 5]]]]}})             # maintenance 1.25 and 10 percent


class Free(Cell):
    def fee(self, *_):
        return 0.0


FREE = Free("maker", 0.0)
AT_OPEN = Execution(mode="next_open", latency_bars=0)


def hours(opens, *, last=None, low=None, high=None, rate=0.0, spread=2.0):
    """Bars that go from open to open; `low` and `high` change single bars."""
    o = np.array(opens, "float64")
    c = np.r_[o[1:], o[-1] if last is None else last]
    lo, hi = np.minimum(o, c), np.maximum(o, c)
    for i, v in (low or {}).items():
        lo[i] = v
    for i, v in (high or {}).items():
        hi[i] = v
    n = len(o) + 1
    return Hours(o, hi, lo, c, np.full(n, rate) if np.isscalar(rate) else np.array(rate, "float64"), np.zeros(n, bool), np.full(n, spread))


def go(legs, moments, decide, *, equity=10_000.0, cell=FREE, leverage=1.0, execution=AT_OPEN, **kw):
    account = Account(equity)
    return replay(Market(0, legs), moments, decide, account, cell, venue="hyperliquid", leverage=leverage, execution=execution, tiers=BOOK, **kw)


def amounts(run, *kinds):
    return [(e.t_ms // H, e.kind, e.micro) for e in run.account.entries if e.kind in kinds]


def test_a_day_by_hand():
    """Decided at 00:05, bought at the open of 01:00 for 10,000 at 100, sold when the last bar closes at 104. Taker, 2 basis points."""
    run = go({"X": hours([100, 100, 110, 105], last=104, rate=[np.nan, 0.01, 0.0001, -0.0002, 0.0])}, [5 * MIN], lambda k, e: {"X": e}, cell=HEADLINE, leverage=2)
    assert [(f.t_ms // H, f.size, f.price) for f in run.fills] == [(1, 100.0, 100.0), (4, -100.0, 104.0)]
    # Paid at 02:00 over 11,000 and received at 03:00 over 10,500. The payment of 01:00 was for an hour without a position.
    assert amounts(run, "funding_hl") == [(2, "funding_hl", -1_100_000), (3, "funding_hl", 2_100_000), (4, "funding_hl", 0)]
    assert amounts(run, "price") == [(2, "price", 1_000_000_000), (3, "price", -500_000_000), (4, "price", -100_000_000)]
    assert amounts(run, "slippage") == [(1, "slippage", -1_000_000), (4, "slippage", -1_040_000)]
    assert amounts(run, "fee") == [(1, "fee", -4_500_450), (4, "fee", -4_679_532)]
    assert run.account.booked == 10_000_000_000 + 400_000_000 + 1_000_000 - 2_040_000 - 9_179_982
    assert (run.held, run.exposure) == (3, pytest.approx((1.0 + 11_000 / 10_994.49955 + 10_500 / 10_496.6) / 4, abs=1e-3))


def test_equal_parts_from_where_it_stands():
    """Four parts to 8,000 dollars at 100: 20 each, whatever the price does. The next day two parts back to 2,000 dollars at 200."""
    price = [100, 100, 120, 80, 160] + [200] * 21 + [200, 250, 200]
    seen = go({"X": hours(price)}, [5 * MIN, 24 * H + 5 * MIN], lambda k, e: {"X": [8000.0, 2000.0][k]}, execution=Execution(mode="twap", twap_bars=4, latency_bars=0))
    assert [round(f.size, 9) for f in seen.fills] == [20, 20, 20, 20, -17.5, -17.5, -17.5, -17.5, -10]             # and at the end the rest
    assert seen.fills[0].t_ms == H and seen.fills[4].t_ms == 25 * H


def test_a_turn_and_waiting():
    late = Execution(mode="next_open", latency_bars=2)
    run = go({"X": hours([100] * 52)}, [5 * MIN, 24 * H + 5 * MIN], lambda k, e: {"X": [5000.0, -5000.0][k]}, execution=late)
    assert [(f.t_ms // H, f.size) for f in run.fills] == [(3, 50), (27, -100), (52, 50)]
    kept = go({"X": hours([100] * 52)}, [5 * MIN, 24 * H + 5 * MIN], lambda k, e: {"X": 5000.0} if not k else {}, execution=late)
    assert len(kept.fills) == 2                                                              # not named: it stays


def test_the_account_is_measured_at_the_last_close():
    seen = []
    go({"X": hours([100] * 24 + [150] * 24, last=150)}, [5 * MIN, 24 * H + 5 * MIN], lambda k, e: seen.append(e) or {"X": 10_000.0})
    assert seen == [10_000, 15_000]                                                          # the bar of 23:00 closed at 150
    bars = hours([100] * 24 + [150] * 24, last=150)
    bars.close[23] = 120                                                                     # and the next one opened with a jump
    seen.clear()
    go({"X": bars}, [5 * MIN, 24 * H + 5 * MIN], lambda k, e: seen.append(e) or {"X": 10_000.0})
    assert seen == [10_000, 12_000]


# --- closed by force ------------------------------------------------------------------------------------------------------

def test_closed_inside_the_bar_and_then_flat():
    """Four times 10,000 at 100: 400 pieces, margin 10,000. Worth its 1.25 percent at 75 / 0.9875 = 75.949."""
    legs = {"X": hours([100] * 30, low={5: 75.9})}
    lost = go(legs, [5 * MIN], lambda k, e: {"X": 4 * e}, leverage=4)
    limit = 75 / 0.9875
    assert [(f.t_ms // H, f.price) for f in lost.fills] == [(1, 100), (5, pytest.approx(limit))]
    assert lost.ruined and lost.account.booked == 0 and lost.account.counts["liquidations"] == 1 and lost.account.liquidated == [lost.fills[-1].t_ms]
    assert amounts(lost, "liquidation_penalty") == [(5, "liquidation_penalty", -round((limit - 75) * 400 * 1e6))]
    just_above = go({"X": hours([100] * 30, low={5: 75.95})}, [5 * MIN], lambda k, e: {"X": 4 * e}, leverage=4)
    assert just_above.account.counts["liquidations"] == 0
    exact = go({"X": hours([100] * 30, low={5: margin.liquidation_price(400, 100, 10_000, BOOK.at("X", 0)[0])})}, [5 * MIN], lambda k, e: {"X": 4 * e}, leverage=4)
    assert exact.account.counts["liquidations"] == 1                                         # at the price itself too


def test_the_hour_of_a_liquidation_counts_with_the_account_before_it():
    """Two times the account in X, one dollar left after the liquidation: the exposure is 2, not 20,000."""
    run = go({"X": hours([100.0] * 24, low={2: 40.0})}, [5 * MIN], lambda k, e: {"X": 2 * e - 2.0}, leverage=2)
    assert run.account.booked == 1_000_000 and run.held == 2
    assert run.exposure == pytest.approx(2 * 1.9998 / 24)


def test_two_legs_that_cancel_out_are_still_a_position():
    run = go({"X": hours([100.0] * 5), "Y": hours([50.0] * 5)}, [5 * MIN], lambda k, e: {"X": 5_000.0, "Y": -5_000.0})
    assert (run.held, run.exposure) == (4, 0.0)


def test_a_short_and_orders_that_were_waiting():
    legs = {"X": hours([100] * 30, high={2: 200})}
    twap = Execution(mode="twap", twap_bars=6, latency_bars=0)
    run = go(legs, [5 * MIN, 24 * H + 5 * MIN], lambda k, e: {"X": -4 * e if k == 0 else 0.0}, leverage=4, execution=twap)
    assert [f.t_ms // H for f in run.fills] == [1, 2, 2]                                     # two of six parts, then it is over
    assert run.fills[-1].size > 0 and not run.ruined and run.held == 2


@pytest.mark.parametrize("dip, opened, stays", [(75.9, 100, True), (74.0, 75.8, True), (74.0, 75.5, False), (60.0, 60.0, False)])
def test_what_is_left_stays_only_above_two_thirds_of_the_maintenance(dip, opened, stays):
    """Maintenance at 75.8 is 379 dollars, left are 320; at 75.5 it is 377.5 and 200 are left. Below 75 nothing is left."""
    bars = hours([100] * 5 + [opened] + [100] * 5, low={5: min(dip, opened)})
    bars.close[4] = bars.low[4] = 100                                                        # a jump: nothing in between
    run = go({"X": bars}, [5 * MIN], lambda k, e: {"X": 4 * e}, leverage=4, keep_rest=True)
    assert run.account.counts["liquidations"] == 1 and (run.account.booked > 0) == stays == (not run.ruined)
    if opened == 60.0:                                                                       # 6,000 more than the margin is not his loss
        assert amounts(run, "bankruptcy_credit") == [(5, "bankruptcy_credit", 6_000_000_000)]
    assert run.account.counts["liquidation-over-100k"] == 0


# --- what is not known ----------------------------------------------------------------------------------------------------

def holed(field, i, n=30):
    bars = hours([100.0] * n)
    values = getattr(bars, field).copy()
    values[i] = np.nan
    return {"X": replace(bars, **{field: values})}


@pytest.mark.parametrize("field, code", [("open", "execution-bars-gap"), ("low", "execution-bars-gap"), ("rate", "funding-gap"), ("spread", "impact-spread-gap")])
def test_a_hole_stops_an_open_position_and_nothing_else(field, code):
    hold = lambda k, e: {"X": e}                                                             # noqa: E731
    with pytest.raises(DataGap) as e:
        go(holed(field, 8), [5 * MIN], hold)
    assert e.value.code == code and "1970-01-01T08" in str(e.value)
    assert go(holed(field, 8), [10 * H + MIN], hold).held == 19                              # flat over the hole
    assert go(holed(field, 8), [5 * MIN], lambda k, e: {"X": 0.0}).fills == []
    first = {"open": 1, "low": 1, "rate": None, "spread": 1}[field]
    if first:
        with pytest.raises(DataGap):                                                         # an order needs it too
            go(holed(field, first), [5 * MIN], hold)
    else:
        assert go(holed(field, 1), [5 * MIN], hold).held == 29                               # the hour before the first position


def test_the_future_is_refused():
    with pytest.raises(clock.LookaheadError):
        go({"X": hours([100] * 5)}, [5 * MIN], lambda k, e: {"X": e}, knowledge=[6 * MIN])


# --- any replay -----------------------------------------------------------------------------------------------------------

def anything(seed):
    """A random market of two coins and random wishes."""
    rng = np.random.default_rng(seed)
    n = int(rng.integers(60, 400))
    legs = {}
    for name, size in (("X", 0.01), ("Y", 0.03)):
        opens = 100 * np.exp(np.cumsum(rng.normal(0, size, n)))
        bars = hours(opens, rate=np.r_[np.nan, rng.normal(0, 1e-4, n)], spread=float(rng.uniform(1, 30)))
        wick = np.abs(rng.normal(0, size, (2, n)))
        legs[name] = replace(bars, low=bars.low * (1 - wick[0]), high=bars.high * (1 + wick[1]), fallback=rng.random(n + 1) < 0.1)
    moments = [d * 24 * H + int(rng.integers(1, 1440)) * MIN for d in range(n // 24)]
    wishes = [{c: float(rng.choice([-1, -0.4, 0, 0.3, 1])) for c in legs if rng.random() < 0.9} for _ in moments]
    leverage = float(rng.choice([1, 2, 5]))
    twap = int(rng.integers(0, 6))
    execution = Execution(mode="twap" if twap > 1 else "next_open", twap_bars=twap if twap > 1 else None, latency_bars=int(rng.integers(0, 5)))
    how = dict(cell=CELLS[seed % 6], leverage=leverage, execution=execution, keep_rest=bool(seed % 2), together=seed % 3 == 0)
    return legs, moments, lambda k, e: {c: w * leverage / 2 * e for c, w in wishes[k].items()}, how


def test_500_random_replays_add_up():
    """`check` holds state and ledger together in every hour, and here the sum of all entries is the end, per coin too."""
    closed = 0
    for seed in range(500):
        legs, moments, decide, how = anything(seed)
        run = go(legs, moments, decide, **how)
        total = run.account.totals()
        assert run.account.booked - run.account.start == sum(total.values()) == sum(sum(run.account.totals(c).values()) for c in legs)
        assert abs(sum(p.size for p in run.account.positions.values())) == 0
        assert [e.t_ms for e in run.account.entries] == sorted(e.t_ms for e in run.account.entries)
        closed += run.account.counts["liquidations"]
    assert closed > 100


def later_is_nonsense(bars, i, rng):
    """Everything about the hours after `i` is another number; what is known at the start of `i` stays."""
    out = {}
    for field in ("open", "high", "low", "close", "spread", "rate"):
        v = getattr(bars, field).copy()
        cut = i if field != "open" else i + 1                                                # the bar of `i` itself is not closed yet
        cut = i + 1 if field in ("spread", "rate") else cut
        v[cut:] = v[cut:] * rng.uniform(0.5, 1.5, len(v) - cut)
        out[field] = v
    out["high"] = np.maximum.reduce([out["high"], out["open"], out["close"]])
    out["low"] = np.minimum.reduce([out["low"], out["open"], out["close"]])
    return replace(bars, **out)


def before(run, t):
    return [e for e in run.account.entries if e.t_ms < t], [f for f in run.fills if f.t_ms < t]


def test_later_bars_change_no_earlier_entry(monkeypatch):
    rng = np.random.default_rng(7)
    changed_after = 0
    for seed in range(150):
        legs, moments, decide, how = anything(seed)
        i = random.Random(seed).randrange(24, len(legs["X"].open) - 1)
        one = go(legs, moments, decide, **how)
        other = go({c: later_is_nonsense(b, i, rng) for c, b in legs.items()}, moments, decide, **how)
        assert before(one, i * H) == before(other, i * H), seed
        changed_after += one.account.entries != other.account.entries
    assert changed_after > 100
    # Planted: the account is measured at the close of the hour that is still running.
    real = engine._Leg.__init__

    def early(self, *a):
        real(self, *a)
        self.close = [*self.close[1:], self.close[-1]]

    monkeypatch.setattr(engine._Leg, "__init__", early)
    wrong = 0
    for seed in range(60):
        legs, moments, decide, how = anything(seed)
        i = moments[1] // H + 1 + how["execution"].latency_bars                              # the first fills of the second decision
        one, other = (go(m, moments, decide, **how) for m in (legs, {c: later_is_nonsense(b, moments[1] // H, rng) for c, b in legs.items()}))
        sizes = [[f.size for f in r.fills if f.t_ms <= i * H] for r in (one, other)]
        wrong += sizes[0] != sizes[1]
    assert wrong
