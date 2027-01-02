"""X7, first half: nothing gives more room before 24 hours are over, and every field knows which way that is."""
from __future__ import annotations

import json
import random

import pytest

from api.execution import canonical
from api.execution.rules import LESS, WAITS_MS, RulesRefused, _leaves, digest, direction, dump, flat, flat_in_force, in_force, read, room_it_gives, why_not
from api.tests.execution.made import RULES, TREND, rules

H = 3_600_000


def test_a_rule_set_has_one_digest_however_it_was_written():
    a = rules()
    assert digest(a) == digest(read(json.dumps(RULES, indent=3).encode())) == digest(read(canonical.text(dump(a)).encode())) != digest(rules(limits__gross=0.9))


@pytest.mark.parametrize("change", [
    dict(limits__gross=1.01), dict(leverage=1.01), dict(leverage=0.5), dict(more=1), dict(limits__one_strategy=False), dict(limits__one_strategy=None), dict(limits__shock=None), dict(limits__gross=None),
    dict(order=["trend_legs"]), dict(order=["trend_legs", "trend_legs"]), dict(strategies__trend_legs__share=0.6), dict(strategies__trend_legs__warn=0.4), dict(decision_time="00:44"),
    dict(decision_time="01:00"), dict(reductions=dict(up=1.0)), dict(reductions=dict(up=1.1, down=1.0)), dict(band_open=0.06), dict(compass_age_hours=9.0), dict(v=2), dict(fall__on=0.05),
    dict(strategies__trend_legs__what__rule=RULES["strategies"]["strong_weak"]["what"]["rule"]), dict(strategies__trend_legs__what__rule=TREND | dict(extra=1)), dict(day_nothing_new=0.7), dict(required_feeds=["x"]),
    dict(perps_usd=-1.0), dict(lose_usd=1000.5), dict(limits__funding=dict(long=-1.0, short=0.3)), dict(perps_usd=float("inf")), dict(strategies__momentum=RULES["strategies"]["trend_legs"]), dict(limits__gross="1")])
def test_what_is_not_whole_is_refused(change):
    with pytest.raises(RulesRefused, match="rules-not-whole"):
        rules(**change)


def test_every_field_has_a_direction():
    """A field that is added later and forgotten here would count at once in both directions."""
    for path, _ in _leaves(dump(rules())):
        assert direction(path)
    used = {p for p in LESS if any(len(p.split(".")) == len(path) and all(a in ("*", b) for a, b in zip(p.split("."), path)) for path, _ in _leaves(dump(rules())))}
    assert used == set(LESS)
    with pytest.raises(RulesRefused, match="without-a-direction"):
        direction(("something", "new"))


def test_less_at_once_and_more_after_a_day():
    one, ten, five = (rules(limits__gross=g) for g in (0.1, 1.0, 0.5))
    signed = [(one, 0), (ten, 100 * H), (five, 110 * H)]
    gross = lambda t: in_force(signed, t).limits.gross  # noqa: E731
    assert [gross(t) for t in (0, 99 * H, 109 * H, 124 * H, 134 * H - 1, 134 * H)] == [0.1, 0.1, 0.1, 0.1, 0.1, 0.5]             # the ten never counted
    assert [in_force(signed[:2], t).limits.gross for t in (124 * H - 1, 124 * H)] == [0.1, 1.0]
    assert in_force([(ten, 0), (one, 5)], 5).limits.gross == 0.1 and in_force([], 5) is None and in_force([(one, 10)], 9) is None


def test_one_signature_may_give_less_here_and_more_there():
    now = rules()
    new = rules(limits__gross=0.6, limits__shorts=0.6, strategies__trend_legs__wait_hours=48.0, strategies__strong_weak__wait_hours=0.0, fall__on=0.1, fall__off=0.05, lose_usd=700.0,
                limits__shock__crash_others=0.6, limits__shock__one_coin=0.6, room__table=dict(up=[0.5, 1.0], down=[0.5, 1.0]), strategies__trend_legs__what__rule=TREND | dict(entry_days=6))
    got = in_force([(now, 0), (new, 10)], 11)
    assert (got.limits.gross, got.limits.shorts, got.fall.on, got.lose_usd, got.limits.shock.crash_others, got.limits.shock.rise) == (0.6, 0.5, 0.1, 650.0, now.limits.shock.crash_others, now.limits.shock.rise)
    assert (got.strategies["trend_legs"].wait_hours, got.strategies["strong_weak"].wait_hours) == (48.0, 24.0)
    assert got.room.table["up"] == (0.5, 0.5) and got.strategies["trend_legs"].what.rule.entry_days == 5
    assert in_force([(now, 0), (new, 10)], 10 + WAITS_MS) == new


def test_a_new_strategy_waits_and_none_disappears():
    small = {k: v for k, v in RULES["strategies"].items() if k != "strong_weak"}
    one, both = rules(strategies=small, order=["trend_legs"]), rules()
    assert set(in_force([(one, 0), (both, 10)], 11).strategies) == set(small) and set(in_force([(one, 0), (both, 10)], 10 + WAITS_MS).strategies) == set(both.strategies)
    assert why_not(one, both) is None and why_not(both, one) == "strategy-missing" and why_not(None, one) is None
    assert why_not(both, rules(limits__shock__crash={"ETH": 0.2})) == "names-differ"


def _anything(rng: random.Random):
    pick = rng.uniform
    warn, day = sorted((pick(0, 1), pick(0, 1))), sorted((pick(0, 1), pick(0, 1)))
    off, on = sorted((pick(0, 0.4), pick(0.41, 1)))
    return rules(limits__gross=pick(0, 1), limits__shorts=pick(0, 1), limits__shock__limit=pick(0.01, 1), limits__shock__crash_others=pick(0, 1), limits__funding=dict(long=pick(0, 1), short=pick(0, 1)),
                 perps_usd=pick(1, 5000), strategies__trend_legs__share=pick(0, 0.5), strategies__trend_legs__largest=pick(0, 1), strategies__trend_legs__warn=warn[0],
                 strategies__trend_legs__pause=warn[1], strategies__trend_legs__wait_hours=pick(0, 99), day_nothing_new=day[0], day_closes=day[1], fall=dict(on=on, off=off, room=pick(0, 1)),
                 lose_usd=pick(0, 1), room__table=dict(up=[pick(0, 1), pick(0, 1)], down=[pick(0, 1), pick(0, 1)]), reductions=dict(up=pick(0, 1), down=pick(0, 1)), outage_locks_s=rng.randint(60, 9000))


def test_five_thousand_chains_of_signatures():
    """At no moment does a field give more room than it did the moment before, unless the newest file that is a day old says so."""
    rng = random.Random(9)
    full = [_anything(rng) for _ in range(60)]
    sets = [flat(r) for r in full]
    room = {id(r): room_it_gives(r) for r in sets}
    for _ in range(5_000):
        t, signed = 0, []
        for _ in range(rng.randint(1, 5)):
            signed.append((rng.choice(sets), t))
            t += rng.choice([H, 23 * H, 24 * H, 30 * H])
        moments = sorted({m for _, s in signed for m in (s, s + 1, s + WAITS_MS - 1, s + WAITS_MS)})
        before = None
        for m in moments:
            got = room_it_gives(flat_in_force(signed, m))
            old = [r for r, s in signed if s + WAITS_MS <= m]
            for path, value in got.items():
                if before is not None and value > before[path]:
                    assert old and value <= room[id(old[-1])][path], path
            if old and m >= signed[-1][1] + WAITS_MS:
                assert got == room[id(signed[-1][0])]
            before = got
    for _ in range(100):                                             # and the whole rule set that comes out is the same thing, and a good one
        signed = [(rng.randrange(60), t * 20 * H) for t in range(rng.randint(1, 4))]
        assert flat(in_force([(full[k], t) for k, t in signed], 65 * H)) == flat_in_force([(sets[k], t) for k, t in signed], 65 * H)
