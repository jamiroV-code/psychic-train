"""The grades (Step 6 plan, PR 3): every condition just met and just missed, and nothing decided by what may only describe (U6, U7, U8, H12)."""
from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
import json

import numpy as np
import pytest

from api.analytics.backtest import grades as g
from api.data.trial_ledger import STRATEGIES, Campaign, Days, Registered, Trial

START, DAYS = date(2021, 1, 1), 1_600                                # the second half: 800 days from 12 March 2023
HALF = DAYS // 2
FAST, FIXED = dict(draws=1_000), {"mode": "fixed_notional"}


def noise(seed: int, mean: float, spread: float = 100.0, days: int = DAYS) -> np.ndarray:
    """Dollars a day that hold exactly this mean and spread in the tested half."""
    x = np.random.default_rng(seed).normal(0, 1, days)
    part = x[-(days // 2):]
    x = (x - part.mean()) / part.std(ddof=1)
    return x * spread + mean


def spec(name="a", kind="direction_single", lane="ltf", config=None, **more) -> str:
    return json.dumps({"kind": kind, "name": name, "signal_lane": lane, "direction_config": config, "sizing": FIXED} | more)


def days(x: np.ndarray, first=START) -> Days:
    return Days(first, 10_000_000_000, tuple(int(round(v * 1e6)) for v in x))


def trial(text: str, net: np.ndarray, *, role="candidate", mix=0.0, dear=None, pocket="", liquidated=(), inputs=("btc.1d.close",), status="completed", first=START) -> Trial:
    runs = {"taker-1x": net, "taker-1.5x": net - 2 if dear is None else dear, "taker-2x": net - 4, "slow-mix": np.full(len(net), mix) if np.isscalar(mix) else mix}
    numbers = {"inputs": list(inputs), "results": {"taker-2x": {"liquidated_on": list(liquidated)}}}
    series = {name + pocket: days(x, first) for name, x in runs.items()}
    return Trial("t-" + text, "j-" + text, Registered(text, role, "n").sha256, role, "n", status, None if status == "completed" else "x", False,
                 numbers if status == "completed" else None, series if status == "completed" else None, "d")


def campaign(*trials_or_specs: tuple[str, str], stage=1) -> Campaign:
    return Campaign("c", "name", "does it hold?", stage, ("2021-01-01", "2025-05-19"), 7, None, None, tuple(Registered(t, role, "n") for t, role in trials_or_specs), "digest")


def one(net: np.ndarray, **how) -> g.Verdict:
    return g.grade_1(campaign((spec(), "candidate")), [trial(spec(), net, **how)], carried=0, **FAST)


def met(v: g.Verdict, n=0) -> dict[str, bool]:
    return {c.code: c.met for c in v.grades[n].conditions}


# --- each condition by hand (U6) ----------------------------------------------------------------------------------------

def test_a_good_strategy_passes_and_the_verdict_names_what_it_stands_on():
    v = one(noise(1, 12.0))
    assert v.grades[0].passed and all(met(v).values()) and len(met(v)) == 6
    assert (v.first, v.last, v.before, v.tries, v.lost, v.carried) == ("2023-03-12", "2025-05-19", 800, 1, 0, 0)
    assert 0.5 < v.finds_an_edge_of_1 < 0.65                                                 # 2.2 years: about what the plan measured
    told = v.as_dict()
    assert json.loads(json.dumps(told, allow_nan=False)) == told and told["question"] == "does it hold?"


def test_only_the_second_half_counts():
    x = noise(1, 12.0)
    early = x.copy()
    early[:HALF] -= 500.0                                                                    # a disaster before the tested days
    assert met(one(early)) == met(one(x))
    late = x.copy()
    late[HALF:] -= 24.0
    assert not met(one(late))["better-than-luck"]


def test_better_than_luck_at_the_line():
    """p falls as the mean rises: the condition turns where p passes 0.10, and nowhere else."""
    seen = []
    for mean in np.arange(2.0, 8.0, 0.5):
        c = one(noise(3, mean)).grades[0].conditions[0]
        assert c.met == (c.numbers["p"] <= 0.10)
        seen.append(c.met)
    assert seen == sorted(seen) and len(set(seen)) == 2


def test_it_must_beat_the_yardstick_not_zero():
    x = noise(1, 12.0)
    assert not met(one(x, mix=12.0))["better-than-luck"] and met(one(x, mix=12.0))["earns-after-costs"]


@pytest.mark.parametrize("extra, ok", [(0.01, True), (-0.01, False)])
def test_earns_after_costs(extra, ok):
    x = noise(1, 12.0)
    dear = x - x[HALF:].mean() + extra
    assert met(one(x, dear=dear))["earns-after-costs"] is ok
    losing = x - x[HALF:].mean() + extra                                                     # the same at normal costs, against a mix that loses more
    assert met(one(losing, mix=-12.0, dear=x))["earns-after-costs"] is ok


@pytest.mark.parametrize("extra, ok", [(0.01, True), (-0.01, False)])
def test_still_alive_is_the_last_365_days(extra, ok):
    x = noise(1, 12.0)
    x[-365:] += extra - x[-365:].mean()
    assert met(one(x))["still-alive"] is ok
    x[-366] += 1e6                                                                           # the day before them does not help
    assert met(one(x))["still-alive"] is ok


def test_a_hidden_crash():
    calm = np.abs(noise(4, 0.0, 20.0)) + 10.0
    calm[HALF + 100::200] = -3_000.0
    assert not met(one(calm + 20))["no-hidden-crash"]


@pytest.mark.parametrize("on, ok", [("2023-03-11", True), ("2023-03-12", False), ("2025-05-19", False)])
def test_closed_by_force_counts_in_the_tested_days_only(on, ok):
    assert met(one(noise(1, 12.0), liquidated=[on]))["never-closed-by-force"] is ok


@pytest.mark.parametrize("inputs, ok", [(("btc.1d.close", "macro:fred:WALCL:-:value"), True), (("btc.1d.close", "htf.mvrv"), False), (("something.new",), False)])
def test_every_source_must_be_allowed_for_trading(inputs, ok):
    v = one(noise(1, 12.0), inputs=inputs)
    assert met(v)["source-for-trading"] is ok and v.grades[0].passed is ok


def test_a_trial_that_does_not_say_what_it_read_gets_no_grade():
    t = trial(spec(), noise(1, 12.0))
    v = g.grade_1(campaign((spec(), "candidate")), [replace(t, numbers={k: x for k, x in t.numbers.items() if k != "inputs"})], carried=0, **FAST)
    assert not met(v)["source-for-trading"]


# --- how many were tried ------------------------------------------------------------------------------------------------

def p_of(specs, trials, carried=0) -> float:
    return g.grade_1(campaign(*specs), trials, carried=carried, **FAST).grades[0].conditions[0].numbers["p"]


def test_every_try_makes_it_harder():
    """Lost, never run, sealed and carried ones count; a check of sturdiness does not."""
    mine, good = (spec("a"), "candidate"), trial(spec("a"), noise(1, 6.0))
    alone = p_of([mine], [good])
    other = lambda role, status="completed": trial(spec("b"), noise(2, 0.0), role=role, status=status)          # noqa: E731
    assert p_of([mine, (spec("b"), "registered")], [good, other("registered")]) > alone
    assert p_of([mine, (spec("b"), "explains")], [good, other("explains")]) > alone
    assert p_of([mine, (spec("b"), "registered")], [good, other("registered", "failed")]) > alone
    assert p_of([mine, (spec("b"), "registered")], [good]) > alone                           # registered, and then not run
    assert p_of([mine], [good], carried=3) > alone
    assert p_of([mine, (spec("b"), "robustness")], [good, other("robustness")]) == alone
    v = g.grade_1(campaign(mine, (spec("b"), "registered")), [good], carried=2, **FAST)
    assert (v.tries, v.lost, v.carried) == (4, 1, 2)


def test_the_same_campaign_gives_the_same_answer():
    assert one(noise(1, 6.0)).as_dict() == one(noise(1, 6.0)).as_dict()


def test_a_try_that_failed_first_and_was_done_again_counts_twice():
    mine, good = (spec("a"), "candidate"), trial(spec("a"), noise(1, 6.0))
    v = g.grade_1(campaign(mine), [trial(spec("a"), noise(1, 0.0), status="interrupted"), good], carried=0, **FAST)
    assert (v.tries, v.lost, len(v.grades)) == (2, 1, 1)


def test_several_candidates_each_with_a_verdict_of_its_own():
    names = [(book(s), "candidate") for s in STRATEGIES]
    found = g.grade_1(campaign(*names), [trial(t, noise(k, m)) for k, ((t, _), m) in enumerate(zip(names, (14.0, 0.0, 14.0)))], carried=0, **FAST)
    assert [x.passed for x in found.grades] == [True, False, True]
    assert all("expect" not in x.beside and "dsr" in x.beside for x in found.grades) and "expect" in one(noise(1, 12.0)).grades[0].beside


def book(*strategies, **more) -> str:
    return json.dumps({"kind": "strategy_book", **{s: {"rule": {"n": 1}} if s in strategies else None for s in STRATEGIES}, "sizing": FIXED} | more)


def test_a_combination_stands_beside_its_best_part():
    """U10 (2), D21 (4): a good one that carries an empty one is not better than the good one alone, and the report says so."""
    a, b, both = book("trend_legs"), book("strong_weak"), book("trend_legs", "strong_weak")
    specs, good, empty = [(a, "candidate"), (b, "candidate"), (both, "candidate")], noise(1, 14.0), noise(2, 0.0)
    parts = [trial(a, good), trial(b, empty)]
    of = lambda found: found.grades[2].beside["its_parts"]                                   # noqa: E731
    assert of(g.grade_1(campaign(*specs), [*parts, trial(both, (good + empty) / 2)], carried=0, **FAST)) == {"best": "n", "better_than_the_best": False, "parts_without_a_result": 0}
    assert of(g.grade_1(campaign(*specs), [*parts, trial(both, noise(3, 20.0))], carried=0, **FAST))["better_than_the_best"]
    v = g.grade_1(campaign(*specs), [parts[0], trial(both, noise(3, 20.0))], carried=0, **FAST)
    assert (v.grades[1].beside["its_parts"]["parts_without_a_result"], v.grades[2].passed, v.lost) == (1, False, 1)
    assert v.grades[1].beside["its_parts"]["better_than_the_best"] is None                   # the part that is missing might have been better
    alone = g.grade_1(campaign(*specs), [trial(both, noise(3, 20.0))], carried=0, **FAST).grades[0].beside["its_parts"]
    assert alone == {"best": None, "better_than_the_best": None, "parts_without_a_result": 2}
    assert [c.code for c in v.grades[2].conditions] == ["has-a-result"] and "expect" not in v.grades[0].beside     # one of three came through: still chosen from three
    for wrong in ([specs[0], specs[2]], [(a, "candidate"), (b, "candidate"), (book("trend_legs", "strong_weak").replace('"n": 1', '"n": 2'), "candidate")]):
        assert answer_of(wrong, [trial(t, good) for t, _ in wrong]) == "combination-after-the-look"


def test_the_candidate_decides_also_when_another_is_better():
    specs = [(spec("a"), "candidate"), (spec("b"), "registered")]
    v = g.grade_1(campaign(*specs), [trial(spec("a"), noise(1, 0.0)), trial(spec("b"), noise(2, 20.0), role="registered")], carried=0, **FAST)
    assert len(v.grades) == 1 and not v.grades[0].passed


# --- perpetuals and spot ------------------------------------------------------------------------------------------------

def test_two_pockets_are_added_up():
    x = noise(1, 12.0)
    whole, perps, spot = trial(spec(), x), trial(spec(), x * 0.3, pocket="/perps", dear=x * 0.3 - 1), trial(spec(), x * 0.7, pocket="/spot", dear=x * 0.7 - 1)
    both = replace(whole, series=perps.series | spot.series, numbers=whole.numbers | {"results": {"taker-2x": {"perps": {"liquidated_on": ["2024-01-01"]}, "spot": {"liquidated_on": []}, "account_end": 1.0}}})
    v = g.grade_1(campaign((spec(), "candidate")), [both], carried=0, **FAST)
    a, b = v.grades[0].conditions[0].numbers["distance"], one(x).grades[0].conditions[0].numbers["distance"]
    assert a == pytest.approx(b, rel=1e-6) and met(v)["never-closed-by-force"] is False


# --- no answer ----------------------------------------------------------------------------------------------------------

def answer_of(specs, trials) -> str:
    with pytest.raises(g.NotApplicable) as e:
        g.grade_1(campaign(*specs), trials, carried=0, **FAST)
    return str(e.value)


def test_when_there_is_no_answer():
    mine = (spec(), "candidate")
    good = trial(spec(), noise(1, 12.0))
    assert answer_of([mine], []) == "candidate-without-a-result"
    assert answer_of([mine], [trial(spec(), noise(1, 12.0), status="failed")]) == "candidate-without-a-result"
    for n, code in ((729, "not-applicable-short-history"), (730, None)):                     # a year before, and a year tested
        short = [trial(spec(), noise(1, 12.0, days=n))]
        assert (answer_of([mine], short) if code else g.grade_1(campaign(mine), short, carried=0, **FAST).before) == (code or 365)
    assert answer_of([mine], [replace(good, series={k: v for k, v in good.series.items() if k != "slow-mix"})]) == "yardstick-not-possible"
    assert answer_of([mine], [replace(good, series={k: v for k, v in good.series.items() if k != "taker-2x"})]) == "series-missing"
    assert answer_of([mine, (spec("b"), "registered")], [good, trial(spec("b"), noise(1, 0.0, days=DAYS - 1), role="registered")]) == "series-do-not-fit"


def test_a_size_that_moves_along_gets_no_grade():
    grows = spec(sizing={"mode": "compounding"})
    assert answer_of([(grows, "candidate")], [trial(grows, noise(1, 12.0))]) == "fixed-size-required"
    assert answer_of([(spec(), "candidate"), (grows, "explains")], [trial(spec(), noise(1, 12.0))]) == "fixed-size-required"
    g.grade_1(campaign((spec(), "candidate"), (grows, "robustness")), [trial(spec(), noise(1, 12.0))], carried=0, **FAST)
    e = entry("a", 1, 20.0)
    with pytest.raises(g.NotApplicable, match="fixed-size"):
        second(replace(e, campaign=replace(e.campaign, specs=(Registered(grows, "candidate", "n"),))))


def config(year=2.0, day=1.0, cycle=0.5, year_boundary=0.3, day_boundary=0.3):
    return dict(inputs=[dict(id="y", source_id="btc.1y.change", lane="cycle", weight=year), dict(id="d", source_id="btc.1d.change", lane="ltf", weight=day)],
                boundaries=dict(cycle=year_boundary, ltf=day_boundary), cycle_influence=dict(ltf=cycle))


@pytest.mark.parametrize("change, low", [(dict(day=3.0), False), (dict(day_boundary=0.5), False), (dict(year=3.0), True), (dict(cycle=0.9), True), (dict(year_boundary=0.5), True)])
def test_a_choice_that_hangs_on_years_gets_no_answer(change, low):
    """H12: to hold a yearly input is fine, to choose with it is not."""
    found = g.low_n(campaign((spec("a", config=config()), "candidate"), (spec("b", config=config(**change)), "registered")))
    assert found == ("not-applicable-low-n" if low else None)
    assert g.low_n(campaign((spec("a", config=config()), "candidate"), (spec("b", config=config(**change)), "explains"))) is None


def test_a_choice_between_a_yearly_input_and_none_of_it():
    plain = dict(inputs=[dict(id="d", source_id="btc.1d.change", lane="ltf", weight=1.0)], boundaries=dict(ltf=0.3), cycle_influence=dict(ltf=0.5))
    for with_, without, low in ((config(), None, True), (config(), plain, True), (plain, None, False)):
        found = g.low_n(campaign((spec("a", config=with_), "candidate"), (spec("b", config=without), "registered")))
        assert found == ("not-applicable-low-n" if low else None)


def test_the_cycle_lane_alone_is_too_few_cases():
    assert answer_of([(spec(lane="cycle"), "candidate")], [trial(spec(lane="cycle"), noise(1, 12.0))]) == "not-applicable-low-n"


# --- grade 2 (U7, U8) ---------------------------------------------------------------------------------------------------

LOCKED = START + timedelta(days=799)                                                        # the tested days begin on day 801


def entry(name: str, seed: int, mean: float, look=1, **how) -> g.Entry:
    n = 800 + g.LOOKS[look]
    x = np.random.default_rng(seed).normal(0, 1, n)
    x = (x - x[800:].mean()) / x[800:].std(ddof=1) * 100 + mean
    text = spec(name)
    return g.Entry(campaign((text, "candidate"), stage=2), trial(text, x, **how))


def second(*entries, look=1, done=None, today=None):
    return g.grade_2(entries, locked=LOCKED, today=today or LOCKED + timedelta(days=g.LOOKS[look] + 1), look=look, looks_done=look - 1 if done is None else done, **FAST)


def test_a_look_that_is_not_allowed():
    e = entry("a", 1, 20.0)
    assert second(e).grades[0].passed
    for how in (dict(today=LOCKED + timedelta(days=365)), dict(done=1), dict(look=2, done=0), dict(done=2)):
        with pytest.raises(g.NotApplicable):
            second(e, **how)
    with pytest.raises(g.NotApplicable, match="no-such-look"):
        g.grade_2([e], locked=LOCKED, today=date(2040, 1, 1), look=3, looks_done=2, **FAST)
    for longer in (-1, 1):                                                                   # a day too few, and a day from before the lock
        t = replace(e.trial, series={k: Days(v.first, v.start_micro, v.micro[:len(v.micro) - 1] if longer < 0 else (0, *v.micro)) for k, v in e.trial.series.items()})
        with pytest.raises(g.NotApplicable, match="series-do-not-fit"):
            second(g.Entry(e.campaign, t))


def test_days_before_the_lock_never_count():
    e = entry("a", 1, 20.0)
    worse = {k: Days(v.first, v.start_micro, tuple(x - 10**9 if i < 800 else x for i, x in enumerate(v.micro))) for k, v in e.trial.series.items()}
    assert second(g.Entry(e.campaign, replace(e.trial, series=worse))).grades[0].conditions == second(e).grades[0].conditions


def test_one_alone_and_one_in_a_group_of_one():
    p = lambda v, n=0: v.grades[n].conditions[0].numbers["p"]                                # noqa: E731
    a, b = entry("a", 1, 9.0), entry("b", 1, 9.0)
    b = g.Entry(b.campaign, replace(b.trial, trial_id=a.trial.trial_id))                     # the same series, drawn with the same lots
    assert p(second(a)) == p(second(a)) and p(second(a, b)) == p(second(a, b), 1) == pytest.approx(min(1.0, 2 * p(second(a))))


def test_who_failed_in_the_trial_still_shares_the_line():
    a = entry("a", 1, 9.0)
    gone = g.Entry(a.campaign, trial(spec("b"), np.zeros(10), status="failed"))
    v = second(a, gone)
    assert v.grades[0].conditions[0].numbers["p"] >= 2 * second(a).grades[0].conditions[0].numbers["p"] - 1e-9 and not v.grades[1].passed and v.lost == 1


# --- what only describes ------------------------------------------------------------------------------------------------

def test_what_stands_beside_it():
    v = one(noise(1, 12.0))
    b = v.grades[0].beside
    assert b["without_lots"]["p"] < 0.1 and not b["without_lots"]["borderline"]
    assert len(b["two_months"]["blocks"]) == 13 and b["two_months"]["without_the_best"] < b["result"]
    assert b["sharpe_beyond_the_yardstick"] == pytest.approx(12 / 100 * 365 ** 0.5) and b["expect"] == pytest.approx(b["sharpe_beyond_the_yardstick"] * 0.441, rel=1e-2)
    assert g.expected(1.0, 2.0) == pytest.approx(0.4186, abs=1e-4)
    assert set(v.beside) == {"block", "line_90", "line_95"} and set(b) >= {"n_raw", "n_eff", "dsr", "pbo"}


def test_what_does_not_move_shows_nothing():
    for flat in (0.0, 10.0):
        assert g.cosines(np.full(730, flat)) == (0.0, 1.0)
    assert [len(g._blocks(np.ones(n))["blocks"]) for n in (365, 730)] == [6, 12]


def test_the_question_without_lots_keeps_its_promise():
    """Without skill about 10 % pass at a line of 10 %."""
    rng = np.random.default_rng(5)
    assert 0.07 < np.mean([g.cosines(rng.normal(0, 1, 730))[1] <= 0.10 for _ in range(1_500)]) < 0.13
