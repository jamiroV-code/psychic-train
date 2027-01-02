"""X8: every limit just met and just missed, and what always passes."""
from __future__ import annotations

from dataclasses import replace
import random

import pytest

from api.execution import firewall
from api.execution.decide import Out
from api.execution.firewall import MOVED, Now, may_arm, refused, shocks, unexplained
from api.execution.limits import Done, count
from api.execution.state import State
from api.execution.types import Event
from api.execution.world import Account, Position, Price
from api.tests.execution.made import AT, DAY, rules

H = 3_600_000
ARMED = State(armed=True, mode="dry_run", started=frozenset({"trend_legs", "strong_weak", "spot_season"}))
PRICES = {c: Price(p, p, p * 0.999, p * 1.001, AT) for c, p in (("AAA", 100.0), ("BBB", 20.0), ("BTC", 60_000.0))} | {"BTC-spot": Price(60_000.0, None, 59_990.0, 60_010.0, AT)}


def order(**change) -> Out:
    """Buys one coin of 100 dollars."""
    return Out(**(dict(id="0" * 32, strategy="trend_legs", coin="AAA", market="perp", purpose="open", part=0, buy=True, size="1", limit="102", stop="90", reduce_only=False) | change))


def now(**change) -> Now:
    """What the ledger says is there is the same as the exchange says, unless the test gives something else."""
    base = dict(t_ms=AT, rules=rules(), state=ARMED, account=Account(AT, 1000.0, 500.0, True), prices=PRICES, done=Done()) | change
    a = base["account"]
    there = {"perps_usd": a.perps_usd, "spot_usd": a.spot_usd} | {c: p.size for c, p in a.positions.items()} | {f"{c}-spot": n for c, n in a.spot.items()}
    return Now(**(base | {"expected": there | change.get("expected", {})}))


def account(**change) -> Account:
    return replace(Account(AT, 1000.0, 500.0, True), **change)


def price(**change) -> dict[str, Price]:
    return PRICES | {"AAA": replace(PRICES["AAA"], **change)}


CLOSE = dict(purpose="close", buy=False, limit="92", stop=None, reduce_only=True)
LONG = account(positions={"AAA": Position(1.0, 100.0)})
SETS = [rules(perps_usd=usd, limits__gross=g, limits__shorts=s, strategies__trend_legs__largest=big, limits__shock__limit=k)
        for usd, g, s, big, k in ((1000.0, 1.0, 0.5, 0.5, 0.15), (500.0, 0.6, 0.3, 0.25, 0.1), (2000.0, 1.0, 0.0, 1.0, 0.3), (1000.0, 0.8, 0.5, 0.1, 0.05))]
SPOT = dict(strategy="spot_season", coin="BTC", market="spot", purpose="enlarge", size="0.002", limit="61200", stop=None)


def test_a_good_order_leaves():
    assert refused(order(), now()) is None and refused(order(buy=False, limit="98", stop="110"), now()) is None and refused(order(**SPOT), now()) is None


@pytest.mark.parametrize(("good", "bad", "why"), [
    (dict(prices=price(t_ms=AT - 60_000)), dict(prices=price(t_ms=AT - 60_001)), "price-too-old"),
    (dict(account=account(t_ms=AT - 60_000)), dict(account=account(t_ms=AT - 60_001)), "price-too-old"),
    (dict(done=Done(opened={"trend_legs": 3, "strong_weak": 9})), dict(done=Done(opened={"trend_legs": 4})), "orders-of-the-day"),
    (dict(done=Done(turnover={"trend_legs": 1400.0})), dict(done=Done(turnover={"trend_legs": 1400.5})), "turnover-of-the-week"),
    (dict(done=Done(stopped={("trend_legs", "AAA"): AT - 24 * H})), dict(done=Done(stopped={("trend_legs", "AAA"): AT - 24 * H + 1})), "waits-after-a-stop"),
    (dict(owner_of={"AAA": "trend_legs"}), dict(owner_of={"AAA": "strong_weak"}), "coin-taken"),
    (dict(expected=dict(perps_usd=998.1)), dict(expected=dict(perps_usd=997.9)), "balance-unexplained"),
    (dict(rules=rules(strategies__trend_legs__largest=0.1)), dict(rules=rules(strategies__trend_legs__largest=0.099)), "larger-than-signed"),
    (dict(rules=rules(limits__gross=0.1)), dict(rules=rules(limits__gross=0.099)), "gross"),
    (dict(rules=rules(limits__shock__limit=0.05)), dict(rules=rules(limits__shock__limit=0.049)), "shock"),
])
def test_just_inside_and_just_outside(good, bad, why):
    assert refused(order(), now(**good)) is None
    assert refused(order(), now(**bad)) == why
    held = {"AAA": Position(1.0, 100.0)}
    for change in (good, bad):                                       # and closing goes on in both
        there = change | {"account": replace(change.get("account", account()), positions=held)}
        assert refused(order(**CLOSE), now(**there)) is None, why


def test_the_band_around_both_prices():
    assert refused(order(limit="102.1"), now()) == "outside-the-band" and refused(order(limit="102"), now(prices=price(oracle=99.0))) == "outside-the-band"
    assert refused(order(limit="100"), now(prices=price(oracle=100 / 1.02))) is None and refused(order(limit="100"), now(prices=price(oracle=100 / 1.0201))) == "mark-and-oracle-apart"
    assert refused(order(limit="100.9"), now(prices=price(oracle=99.0))) is None and refused(order(), now(prices=price(oracle=None))) == "mark-and-oracle-apart"


def test_the_shorts_have_a_limit_of_their_own():
    sell = dict(buy=False, limit="98", stop="110")
    half = account(positions={"BBB": Position(-20.0, 20.0)})
    got = {n: refused(order(**sell), now(rules=rules(limits__shorts=n), account=half, owner_of={"BBB": "trend_legs"}, expected={"BBB": -20.0})) for n in (0.5, 0.497)}
    assert got == {0.5: None, 0.497: "shorts"}


def test_the_second_half_of_a_turn_waits_for_the_first():
    short = account(positions={"AAA": Position(-1.0, 100.0)})
    assert refused(order(part=1), now(account=short, expected={"AAA": -1.0})) == "other-side-still-open" and refused(order(part=1), now()) is None


@pytest.mark.parametrize("state", [State(), replace(ARMED, throttles={"x": None}), replace(ARMED, lock="c" * 64), replace(ARMED, paused={"trend_legs": "asked"}), replace(ARMED, started=frozenset())])
def test_the_state_says_no_and_closing_goes_on(state):
    assert refused(order(), now(state=state)) == "not-now" and refused(order(**CLOSE), now(state=state, account=LONG)) is None


def test_closing_needs_only_a_price():
    """An old price, no oracle, mark and oracle far apart, a shared margin: none of it keeps a position."""
    bad = now(prices=price(oracle=50.0, t_ms=AT - 10 * H), account=account(separate=False, positions={"AAA": Position(1.0, 100.0, isolated=False)}))
    assert refused(order(**CLOSE), bad) is None
    at = lambda limit, **p: refused(order(**(CLOSE | dict(limit=limit))), now(account=LONG, prices=price(**p)))  # noqa: E731
    assert at("91.8") == "outside-the-band" and at("91.95") is None     # 8 % from the bid, 99.9
    assert at("92", bid=100.5) is None and at("92", bid=None) is None and at("91.9", bid=100.5) == "outside-the-band"             # the price moved our way: the mark counts
    short, buy = account(positions={"AAA": Position(-1.0, 100.0)}), CLOSE | dict(buy=True, limit="108")
    assert refused(order(**buy), now(account=short, prices=price(ask=99.0))) is None
    assert refused(order(**(CLOSE | dict(coin="ZZZ"))), now(account=LONG)) == "no-price"


@pytest.mark.parametrize("change", [dict(reduce_only=False), dict(buy=True, limit="108"), dict(size="1.01"), dict(coin="BBB"), dict(purpose="reduce", size="2")])
def test_what_is_called_closing_must_be_closing(change):
    assert refused(order(**(CLOSE | change)), now(account=LONG)) == "not-a-reduction"
    assert refused(order(**(SPOT | dict(purpose="reduce", buy=True))), now(account=account(spot={"BTC": 0.01}))) == "not-a-reduction"
    assert refused(order(**(SPOT | dict(purpose="close", buy=False, size="0.02", limit="58800"))), now(account=account(spot={"BTC": 0.01}))) == "not-a-reduction"


@pytest.mark.parametrize(("change", "why"), [(dict(size="0"), "size-zero"), (dict(limit="0"), "size-zero"), (dict(stop=None), "without-a-stop"), (dict(stop="0"), "without-a-stop"), (dict(stop="100"), "opened-past-its-stop"), (dict(buy=False, limit="98", stop="99"), "opened-past-its-stop"), (dict(reduce_only=True), "not-of-this-strategy"),
                                             (dict(strategy="momentum"), "not-of-this-strategy"), (dict(strategy="spot_season"), "not-of-this-strategy"), (dict(market="spot", coin="BTC"), "not-of-this-strategy")])
def test_an_order_that_is_not_whole(change, why):
    assert refused(order(**change), now()) == why


def test_never_more_than_there_is():
    """The signed total is the whole account: then a price that moved a little is no reason to borrow."""
    full = lambda usd: now(rules=rules(limits__gross=1.0), account=account(positions={"BBB": Position(usd / 20, 20.0)}), owner_of={"BBB": "trend_legs"})  # noqa: E731
    assert refused(order(), full(900.0)) is None and refused(order(), full(900.1)) == "gross"


def test_a_shared_margin_anywhere_opens_nothing():
    a = account(positions={"BBB": Position(1.0, 20.0, isolated=False)})
    assert refused(order(), now(account=a, owner_of={"BBB": "trend_legs"})) == "shared-margin"


def test_five_thousand_orders_and_never_more_than_was_signed():
    """X7: whatever is there and whatever is asked; what passes stays inside every signed number, with the half percent for a price that moved."""
    rng, passed = random.Random(3), 0
    for _ in range(5_000):
        r = rng.choice(SETS)
        marks = {c: p.mark * rng.uniform(0.98, 1.02) for c, p in PRICES.items()}
        prices = {c: Price(m, None if c.endswith("-spot") else m, m * 0.999, m * 1.001, AT) for c, m in marks.items()}
        held = {c: Position(rng.choice([-1, 1]) * rng.uniform(10, 400) / marks[c], marks[c]) for c in rng.sample(["AAA", "BBB", "BTC"], rng.randint(0, 2))}
        a = account(perps_usd=rng.uniform(300, 1500), spot_usd=rng.uniform(0, 1500), positions=held, spot=rng.choice([{}, {"BTC": rng.uniform(0, 0.01)}]))
        if spot := rng.random() < 0.3:
            o = order(**(SPOT | dict(size=f"{rng.uniform(0, 0.015):.5f}", limit=f"{marks['BTC-spot'] * 1.01:.0f}")))
        else:
            c, buy = rng.choice(["AAA", "BBB", "BTC"]), rng.random() < 0.5
            o = order(coin=c, buy=buy, size=f"{rng.uniform(0, 600) / marks[c]:.5f}", limit=repr(marks[c] * (1.01 if buy else 0.99)), stop=repr(marks[c] * (0.9 if buy else 1.1)))
        if refused(o, now(rules=r, account=a, prices=prices, owner_of=dict.fromkeys(held, "trend_legs"))) is not None:
            continue
        passed += 1
        more = 1 + MOVED + 1e-9
        if spot:
            worth = (a.spot.get("BTC", 0.0) + float(o.size)) * marks["BTC-spot"]
            assert worth <= r.strategies["spot_season"].largest * r.spot_usd * more and float(o.size) * float(o.limit) <= a.spot_usd
            continue
        size = {c: p.size for c, p in held.items()}
        size[o.coin] = size.get(o.coin, 0.0) + (1 if o.buy else -1) * float(o.size)
        usd = {c: n * marks[c] for c, n in size.items()}
        assert abs(usd[o.coin]) <= r.strategies["trend_legs"].largest * r.perps_usd * more
        assert sum(map(abs, usd.values())) <= min(r.limits.gross * more, 1 + 1e-9) * a.perps_usd
        assert o.buy or -sum(min(v, 0.0) for v in usd.values()) <= r.limits.shorts * a.perps_usd * more
        losses = r.limits.shock.losses({("x", c): v for c, v in usd.items()}, 1.0)
        assert max(losses[0], losses[1], *losses[2].values()) <= r.limits.shock.limit * a.perps_usd * more
    assert passed > 400


def test_a_stale_position_elsewhere_opens_nothing():
    a = account(positions={"BBB": Position(1.0, 20.0)})
    old = PRICES | {"BBB": replace(PRICES["BBB"], t_ms=AT - 60_001)}
    assert refused(order(), now(account=a, prices=old, expected={"BBB": 1.0}, owner_of={"BBB": "trend_legs"})) == "price-too-old"


@pytest.mark.parametrize(("change", "why"), [
    (dict(tokens_right=False), "another-token"), (dict(prices=PRICES | {"BTC-spot": replace(PRICES["BTC-spot"], mark=59_399.0)}), "not-worth-the-coin"), (dict(done=Done(spot_orders={"BTC": 2})), "orders-of-the-day"), (dict(account=account(spot={"BTC": 0.0068})), "larger-than-signed"),
    (dict(done=Done(turnover={"spot_season": 1381.0})), "turnover-of-the-week"), (dict(account=account(spot_usd=122.0)), "not-enough-money"), (dict(prices={"BTC-spot": PRICES["BTC-spot"]}), "not-worth-the-coin")])
def test_the_walls_of_spot(change, why):
    assert refused(order(**SPOT), now(**change)) == why
    sell = SPOT | dict(purpose="reduce", buy=False, limit="58800")
    assert refused(order(**sell), now(**(change | {"account": replace(change.get("account", account()), spot={"BTC": 0.002})}))) is None


def test_spot_counts_its_share_and_every_coin_that_is_held():
    half, buy = rules(strategies__spot_season__share=0.5), SPOT | dict(size="0.0041")
    assert refused(order(**buy), now(rules=half)) is None and refused(order(**(SPOT | dict(size="0.0043"))), now(rules=half)) == "larger-than-signed"
    for there in ({}, {"ETH-spot": replace(PRICES["BTC-spot"], mark=0.0)}, {"ETH-spot": replace(PRICES["BTC-spot"], t_ms=AT - 60_001)}):
        held = now(account=account(spot={"ETH": 0.15}), prices=PRICES | there)
        assert refused(order(**buy), held) in ("price-too-old", "balance-unexplained")
        assert firewall._buying_spot(order(**buy), held, PRICES["BTC-spot"], 61_200.0, 246.0) == "price-too-old"


def test_a_coin_that_is_held_without_a_price_opens_nothing():
    a = account(positions={"BBB": Position(100.0, 20.0)})
    zero = now(account=a, prices=PRICES | {"BBB": replace(PRICES["BBB"], mark=0.0)}, owner_of={"BBB": "trend_legs"})
    assert refused(order(), zero) == "price-too-old"


def test_what_is_sent_is_never_below_zero():
    from api.execution.types import BODIES
    body = dict(id="0" * 32, strategy="trend_legs", coin="AAA", market="perp", purpose="open", buy=True, size="1", limit="102", usd_micro=-1, losses=None)
    with pytest.raises(ValueError, match="usd_micro"):
        BODIES["sent"].model_validate(body)


def test_who_may_be_switched_on():
    good = account(positions={"AAA": Position(1.0, 100.0)})
    assert may_arm(now(account=good, expected={"AAA": 1.0})) is None
    assert may_arm(now(account=account(separate=False))) == "one-balance" and may_arm(now(account=account(positions={"AAA": Position(1.0, 100.0, isolated=False)}), expected={"AAA": 1.0})) == "shared-margin"
    assert may_arm(now(account=good, expected={"AAA": 2.0})) == "balance-unexplained"
    assert may_arm(now(account=account(t_ms=AT - 60_001))) == "price-too-old" and may_arm(now(tokens_right=False)) == "another-token"
    assert may_arm(now(account=account(positions={"AAA": Position(0.0, 100.0, isolated=False)}))) is None


def test_what_is_unexplained():
    a = account(positions={"AAA": Position(1.0, 100.0)}, spot={"BTC": 0.01})
    full = {"AAA": 1.0, "BTC-spot": 0.01, "perps_usd": 1000.0, "spot_usd": 500.0}
    assert unexplained(now(account=a, expected=full)) == () and unexplained(now(account=a, expected=full | {"AAA": 1.02})) == ("AAA",)
    assert unexplained(now(account=a, expected=full | {"AAA": 1.005})) == ()                                # half a dollar: dust
    bare = replace(now(account=a), expected={"AAA": 1.0, "BTC-spot": 0.01})
    assert unexplained(bare) == ("perps_usd", "spot_usd")            # a ledger that does not say it, explains nothing
    assert unexplained(now(account=a, expected=full | {"AAA": 1.005}, prices=price(mark=0.0))) == ("AAA",) == unexplained(now(account=a, expected=full | {"AAA": 1.005}, prices=price(t_ms=AT - 60_001)))
    assert unexplained(now(account=a, expected=full | {"CCC": 5.0, "spot_usd": 510.0})) == ("spot_usd", "CCC")


def test_the_three_shocks_by_hand():
    a = account(positions={"AAA": Position(3.0, 100.0), "BTC": Position(-0.005, 60_000.0)})
    got = shocks(now(account=a, owner_of={"AAA": "trend_legs", "BTC": "trend_legs"}), {"BBB": 5.0})
    # crash: 300 x 30 % + 100 x 30 % - 300 x 20 % x 1/2; rise: -300 x 30 % - 100 x 30 % + 300 x 10 %; alone: 300 x 50 %
    assert got == pytest.approx((0.09, -0.09, 0.15))


def test_a_clock_over_midnight_gives_no_second_day():
    def sent(t, i):
        return Event(1, t, "sent", None, None, dict(id=i, strategy="trend_legs", coin="AAA", market="perp", purpose="open", buy=True, size="1", limit="102", usd_micro=100_000_000, losses=None), "", "")
    midnight = AT // DAY * DAY
    for late in (midnight + 60_000, midnight - 60_000):              # two minutes later, and after the clock was put back
        assert count([sent(midnight - 30_000, "a"), sent(midnight + 30_000, "b")], late).opened == {"trend_legs": 2}
    assert count([sent(AT, "a")], AT + DAY - 30_000).opened == {}


def event(kind: str, body: dict, t: int) -> Event:
    return Event(1, t, kind, None, None, body, "", "")


def test_counting_what_was_done():
    def sent(t, i, **change):
        return event("sent", dict(id=i, strategy="trend_legs", coin="AAA", market="perp", purpose="open", buy=True, size="1", limit="102", usd_micro=100_000_000, losses=None) | change, t)

    def filled(t, order_, **change):
        return event("filled", dict(order=order_, strategy="trend_legs", coin="AAA", market="perp", size="-0.5", price="100", fee_micro=0, by="order") | change, t)
    got = count([sent(AT - 8 * DAY, "old"), sent(AT - DAY, "a"), filled(AT - DAY, "a"), sent(AT - H // 2, "b"), sent(AT, "c", purpose="reduce"), sent(AT, "d", market="spot", coin="BTC", strategy="spot_season"),
                 filled(AT - 2 * H, None, by="stop")], AT)
    assert got.opened == {"trend_legs": 1, "spot_season": 0} and got.spot_orders["BTC"] == 1 and got.stopped == {("trend_legs", "AAA"): AT - 2 * H}
    assert got.turnover == {"trend_legs": 50.0 + 100.0 + 100.0 + 100.0, "spot_season": 100.0}       # what was filled, and what may still come
    answered = [sent(AT, "a"), filled(AT, "a"), event("answered", dict(order="a", how="filled", code=None), AT)]
    assert count(answered, AT).turnover == {"trend_legs": 50.0} and count([filled(AT, None, by="exchange"), filled(AT - H, None, by="stop")], AT).stopped == {("trend_legs", "AAA"): AT}
