"""X6, X7 and the edges of one decision: what goes to the exchange, and that it is never more than was signed."""
from __future__ import annotations

from dataclasses import replace
import random

import pytest

from api.analytics.strategies import book as books
from api.analytics.strategies.room import Leg
from api.execution import canonical
from api.execution.decide import _perp, decide
from api.execution.inputs import Inputs, Reading
from api.execution.ledger import AlreadyThere, Ledger
from api.execution.state import fold
from api.execution.types import New
from api.tests.execution.made import AT, DAY, TREND, V, coin, inputs, leg, rules


def orders(i: Inputs) -> list[tuple]:
    return [(o.strategy, o.coin, o.purpose, o.buy, o.size) for o in decide(i).orders]


def codes(i: Inputs) -> set[tuple[str, str]]:
    return {(n.coin, n.code) for n in decide(i).notes}


def test_a_first_day():
    """Trend: the two that rise, a quarter of the account each, and the two that fall at half room as shorts. The week's choice finds its coins taken."""
    got = decide(inputs())
    perps = {o.coin: o for o in got.orders if o.market == "perp"}
    a = perps["AAA"]
    assert (a.buy, a.size, a.limit, a.reduce_only, a.purpose) == (True, "2.5", "102", False, "open") and 80 < float(a.stop) < 100
    assert perps["CCC"].buy is False and perps["CCC"].limit == "98" and float(perps["CCC"].stop) > 100
    assert {o.coin: (o.size, o.limit, o.stop) for o in got.orders if o.market == "spot"} == {"BTC": ("0.00408", "61200", None), "ETH": ("0.08161", "3060", None)}          # both payable at their worst price
    assert got.day_ms == AT - 50 * 60_000 - DAY and len({o.id for o in got.orders}) == len(got.orders) and all(len(o.id) == 32 for o in got.orders)


def test_the_same_inputs_give_the_same_names_and_bytes():
    i = inputs()
    again = Inputs.model_validate_json(i.raw())
    assert again == i and again.raw() == i.raw() and [decide(again).body() for _ in range(3)] == [decide(i).body()] * 3
    assert {o.id for o in decide(i).orders}.isdisjoint(o.id for o in decide(inputs(code="abd")).orders)


def test_a_day_is_decided_once_also_after_a_restart(tmp_path):
    """Ten tries, each by a program that just started, with prices that went on: one decision, and the orders of the first."""
    names = set()
    for k in range(10):
        i = inputs(t_ms=AT + k * 60_000)
        got = decide(i)
        out = canonical.text(got.body()).encode()
        with Ledger(tmp_path / "l") as ledger:
            new = New("made", {"day_ms": got.day_ms, "inputs": got.inputs_sha256, "outputs": canonical.sha256(out)}, key=f"decision:{got.day_ms}")
            if k:
                with pytest.raises(AlreadyThere):
                    ledger.append(i.t_ms, [new], blobs=[i.raw(), out])
            else:
                ledger.append(i.t_ms, [new], blobs=[i.raw(), out])
            [made] = [e for e in ledger.read() if e.kind == "made"]
            names.add(ledger.blob(made.body["outputs"]))
            assert Inputs.model_validate_json(ledger.blob(made.body["inputs"])) == inputs() and fold(ledger.read()).decided_ms == got.day_ms
    assert len(names) == 1


@pytest.mark.parametrize("reading", [None, Reading(state="up", t_ms=AT, version=V, allowed=False), Reading(state="up", t_ms=AT - 8 * 3_600_000 - 1, version=V, allowed=True), Reading(state="up", t_ms=AT + 1, version=V, allowed=True), Reading(state="up", t_ms=AT, version="e" * 64, allowed=True),
                                     Reading(state="sideways", t_ms=AT, version=V, allowed=True)])
def test_without_a_good_reading_nothing_is_opened_and_closing_goes_on(reading):
    falls = coin(0.05).model_copy(update={"close": [*coin(0.05).close[:-1], 60.0], "low": [*coin(0.05).low[:-1], 59.0]})
    i = inputs(compass=reading, coins=inputs().coins | {"AAA": falls}, legs=[leg("trend_legs", "AAA", 2.5)])
    assert orders(i) == [("trend_legs", "AAA", "close", False, "2.5")]


def test_a_reduction_of_the_playbook_makes_smaller():
    half = inputs(rules=rules(reductions=dict(up=0.5, down=1.0)))
    assert {o.coin: o.size for o in decide(half).orders if o.coin == "AAA"} == {"AAA": "1.25"}
    none = inputs(rules=rules(reductions=dict(up=0.0, down=1.0)))
    assert not [o for o in decide(none).orders if o.market == "perp"]


def _turn(had: float, goal: float, stop: float, **fact):
    i = inputs(coins=inputs().coins | {"AAA": coin(0.05, **fact)})
    order = books.Order(("trend_legs", "AAA"), books.Ask(size=goal, stop=stop), had, None, Leg(1 if goal > 0 else -1, 1.0, 1.0, 1.0, stop, AT, 100.0))
    made, notes = _perp(i, "f" * 64, order)
    return [(o.purpose, o.part, o.buy, o.size, o.limit, o.reduce_only, o.stop) for o in made], [n.code for n in notes]


def test_to_the_other_side_is_two_orders_and_the_second_waits():
    assert _turn(-2.0, 1.5, 90.0) == ([("close", 0, True, "2", "108", True, None), ("open", 1, True, "1.5", "102", False, "90")], [])
    assert _turn(2.0, -1.5, 110.0) == ([("close", 0, False, "2", "92", True, None), ("open", 1, False, "1.5", "98", False, "110")], [])
    assert _turn(-0.004, 1.5, 90.0) == ([], ["size-zero"])           # what cannot go out first leaves the other side alone


@pytest.mark.parametrize(("goal", "stop"), [(1.5, 100.0), (1.5, 101.0), (-1.5, 100.0), (-1.5, 99.0)])
def test_nothing_is_opened_past_its_own_stop(goal, stop):
    assert _turn(0.0, goal, stop) == ([], ["opened-past-its-stop"])


def test_a_coin_whose_steps_are_wider_than_the_band():
    i = inputs(coins=inputs().coins | {"AAA": coin(0.05, price=0.000011, size_decimals=0)})
    assert ("AAA", "no-valid-tick") in codes(i)


def _spot(amount: float, kept: float, **change):
    i = inputs(**change)
    spot = {"BTC": i.spot["BTC"].model_copy(update=dict(amount=amount, kept=kept)), "ETH": i.spot["ETH"]}
    return [(o.coin, o.buy, o.size, o.limit) for o in decide(i.model_copy(update=dict(spot=spot))).orders if o.market == "spot"]


def test_the_share_of_spot_counts_and_a_price_that_moved():
    assert _spot(0.0, 0.0, rules=rules(strategies__spot_season__share=0.0)) == []
    assert [s for _, _, s, _ in _spot(0.0, 0.0, rules=rules(strategies__spot_season__share=0.5))] == ["0.00204", "0.0408"]
    far = {c: s.model_copy(update=dict(mark=s.mark * 1.2)) for c, s in inputs().spot.items()}
    bought = [o for o in decide(inputs(spot=far)).orders if o.market == "spot"]
    assert len(bought) == 2 and sum(float(o.size) * float(o.limit) for o in bought) <= 500.0


@pytest.mark.parametrize(("fact", "why"), [(dict(passive_only=True), "only-passive-orders"), (dict(leaving_ms=AT + DAY), "leaves-the-exchange"), (dict(third_party=True), "leaves-the-exchange")])
def test_spot_that_is_not_bought(fact, why):
    i = inputs()
    btc = i.spot["BTC"].model_copy(update=dict(fact=i.spot["BTC"].fact.model_copy(update=fact)))
    got = decide(i.model_copy(update=dict(spot=i.spot | {"BTC": btc})))
    assert ("BTC", why) in {(n.coin, n.code) for n in got.notes} and not [o for o in got.orders if o.coin == "BTC"]


def test_spot_at_exactly_what_was_signed_and_a_step_too_wide():
    far = {c: s.model_copy(update=dict(mark=s.mark * 1.01)) for c, s in inputs().spot.items()}
    assert len([o for o in decide(inputs(rules=rules(strategies__spot_season__largest=0.5), spot=far)).orders if o.market == "spot"]) == 2
    i = inputs()
    btc = i.spot["BTC"].model_copy(update=dict(mark=10.0, close=10.0, fact=i.spot["BTC"].fact.model_copy(update=dict(size_decimals=8))))
    got = decide(i.model_copy(update=dict(spot=i.spot | {"BTC": btc})))
    assert ("BTC", "no-valid-tick") in {(n.coin, n.code) for n in got.notes}


def test_a_sale_of_spot_keeps_what_is_never_sold():
    got = _spot(0.00417, 0.002085, compass=Reading(state="down", t_ms=AT, version=V, allowed=True))
    assert got == [("BTC", False, "0.00208", "55200")] and 0.00417 - 0.00208 >= 0.002085                     # and with the wide band: a sale must succeed


def test_the_inputs_of_sixty_coins_stay_small():
    """D17: below 300 KB a day they stand in the ledger themselves."""
    import zlib
    rng = random.Random(1)
    walk = lambda n: [round(100 * rng.uniform(0.9, 1.1), 4) for _ in range(n)]  # noqa: E731
    some = {f"C{k:02}": coin(0.01).model_copy(update=dict(high=walk(61), low=walk(61), close=walk(61), volume=walk(61), rate=[round(rng.uniform(-1e-4, 1e-4), 10) for _ in range(73)])) for k in range(60)}
    assert len(zlib.compress(inputs(coins=some).raw(), 6)) < 200_000


@pytest.mark.parametrize(("fact", "why"), [(dict(passive_only=True), "only-passive-orders"), (dict(size_decimals=0), None)])
def test_what_the_exchange_does_not_take(fact, why):
    i = inputs(coins=inputs().coins | {"AAA": coin(0.05, **fact)})
    size = [o.size for o in decide(i).orders if o.coin == "AAA"]
    assert (("AAA", why) in codes(i) and not size) if why else size == ["2"]


def test_a_size_of_nothing_is_never_sent():
    """The exchange reads 0 as "close everything"."""
    dear = coin(0.05, price=60_000.0, size_decimals=1)
    i = inputs(coins=inputs().coins | {"AAA": dear})
    assert ("AAA", "size-zero") in codes(i) and not [o for o in decide(i).orders if o.coin == "AAA"]
    held = inputs(coins=inputs().coins | {"AAA": dear}, legs=[leg("trend_legs", "AAA", 0.04, stop=1.0)], compass=Reading(state="down", t_ms=AT, version=V, allowed=True))
    assert all(float(o.size) > 0 for o in decide(held).orders)


def test_smaller_than_the_exchange_takes():
    i = inputs(rules=rules(perps_usd=30.0), equity=30.0)
    assert ("AAA", "below-smallest-order") in codes(i) and not [o for o in decide(i).orders if o.market == "perp"]


def test_what_is_told_about_what_is_held():
    c = inputs().coins
    i = inputs(coins=c | {"CCC": coin(-0.05, rate=-0.0001, leverage=((0, 10.0), (5, 3.0))), "AAA": coin(0.05, leaving_ms=AT - 1)}, legs=[leg("trend_legs", "CCC", -2.5), leg("trend_legs", "AAA", 2.5)])
    assert decide(i).tell == (("AAA", "leaves-the-exchange"), ("CCC", "largest-leverage-lowered"), ("CCC", "short-pays-too-much"))


def test_a_paused_strategy_opens_nothing_and_still_closes():
    i = inputs(paused=["trend_legs", "strong_weak", "spot_season"])
    assert orders(i) == [] and {c for _, c in codes(i)} >= {"paused"}
    i = inputs(paused=["spot_season"], compass=Reading(state="down", t_ms=AT, version=V, allowed=True), spot={c: s.model_copy(update={"amount": 1.0, "kept": 0.5}) for c, s in inputs().spot.items()})
    assert [(o.coin, o.purpose, o.size) for o in decide(i).orders if o.market == "spot"] == [("BTC", "reduce", "0.5"), ("ETH", "reduce", "0.5")]


def test_who_came_first_stays_first():
    """Each fill is taken in by itself; the order in which coins were opened decides who gets the last room."""
    memory = books.Memory({("trend_legs", c): Leg(1, 1.0, 1.0, 1.0, 50.0, AT, 100.0) for c in ("AAA", "BBB")}, {})
    after = memory.legs["trend_legs", "AAA"]._replace(size=0.5)
    order = books.Order(("trend_legs", "AAA"), books.Ask(size=1.0), 2.0, memory.legs["trend_legs", "AAA"], after)
    got = books.settled(memory, ("trend_legs", "AAA"), order, goal=1.0, held=1.0, was_there=True)
    assert list(got.legs) == list(memory.legs) and got.legs["trend_legs", "AAA"] == after


def test_five_thousand_states_and_never_more_than_was_signed():
    """Any coins, any positions, any compass, brake and pause: what opens or enlarges stays inside the signed size, the total and the shorts."""
    rng = random.Random(4)
    sets = [rules(strategies__trend_legs__largest=rng.choice([0.2, 0.5, 1.0]), strategies__strong_weak__largest=rng.choice([0.1, 1.0]), limits__gross=rng.choice([0.3, 0.7, 1.0]),
                  limits__shorts=rng.choice([0.0, 0.2, 0.5]), perps_usd=rng.choice([200.0, 1000.0, 5000.0])) for _ in range(25)]
    some = [{n: coin(rng.choice([-0.06, -0.03, 0.0, 0.03, 0.06]), price=rng.choice([0.5, 20.0, 100.0]), rate=rng.choice([0.0, 1e-4, -1e-4])) for n in ("AAA", "BBB", "CCC", "DDD")} for _ in range(40)]
    opened = 0
    for _ in range(5_000):
        r, coins = rng.choice(sets), rng.choice(some)
        legs = []
        for n in rng.sample(sorted(coins), rng.randint(0, 2)):
            usd = rng.choice([-1, 1]) * rng.uniform(10, 0.4 * r.perps_usd)
            legs.append(leg(rng.choice(["trend_legs", "strong_weak"]), n, round(usd / coins[n].mark, 2), stop=coins[n].mark * (0.5 if usd > 0 else 2.0)))
        equity = r.perps_usd * rng.uniform(0.5, 1.5)
        i = inputs(rules=r, coins=coins, legs=legs, equity=equity, braking=rng.random() < 0.3, compass=Reading(state=rng.choice(["up", "down", "other"]), t_ms=AT, version=V, allowed=True),
                   paused=rng.choice([[], ["trend_legs"], ["trend_legs", "strong_weak"]]))
        got = decide(i)
        now = {leg_.coin: leg_.held * coins[leg_.coin].mark for leg_ in legs}
        before = dict(now)
        for o in got.orders:
            if o.market == "spot":
                continue
            now[o.coin] = now.get(o.coin, 0.0) + (1 if o.buy else -1) * float(o.size) * coins[o.coin].mark
            if not o.reduce_only:
                opened += 1
                assert o.strategy not in i.paused and i.read_compass() is not None and i.compass.state != "other"
                assert abs(now[o.coin]) <= r.strategies[o.strategy].largest * r.perps_usd * (1 + 1e-9) and o.stop is not None
            else:
                assert abs(now[o.coin]) <= abs(before[o.coin]) + 1e-9
        gross, was = sum(map(abs, now.values())), sum(map(abs, before.values()))
        assert gross <= max(r.limits.gross * equity, was) * (1 + 1e-9)
        short, was = -sum(min(v, 0) for v in now.values()), -sum(min(v, 0) for v in before.values())
        assert short <= max(r.limits.shorts * equity, was) * (1 + 1e-9)
    assert opened > 1_000


def test_the_memory_written_down_decides_the_same():
    i = inputs(rules=rules(strategies__trend_legs__what__rule=TREND | dict(return_days=3)), last=[("trend_legs", "AAA", 1)], legs=[leg("trend_legs", "BBB", 3.0)])
    m = Inputs.model_validate_json(i.raw()).memory
    assert m == i.memory and m.last == {("trend_legs", "AAA"): 1} and isinstance(m, books.Memory) and replace is not None
