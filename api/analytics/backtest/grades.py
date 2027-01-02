"""The grades (Step 6 plan, PR 3): what the ledger says about a campaign, as a table of conditions with their numbers and never as one word alone.

Everything here is calculated from rows of the ledger and from nothing else. `grade_1` looks at the second half of the history, `grade_2` at the days
after the lock. What stands under `beside` describes and never decides. "No grade" means "not shown", never "shown to be bad"."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
import hashlib
import json
from math import cos, pi, sqrt
from typing import Any

import numpy as np
from scipy.stats import norm, t as student

from api.analytics.backtest.validation import dsr, neff, pbo, spa as luck, tails
from api.analytics.backtest.validation.splits import sharpe
from api.analytics.trading_policy import trading_allowed
from api.data.trial_ledger import Campaign, Refused, Trial, candidates_fit

YEAR, LEAST_BEFORE, LEAST_TESTED = 365, 365, 365                     # days
LINE_1, LINE_2 = 0.10, 0.05
LOOKS = {1: 365, 2: 730}                                             # days after the lock
HOLDING = ("always-long", "always-on")                                # the second one is that of a basket
NAMES = ("taker-1x", "taker-1.5x", "taker-2x", "slow-mix", *HOLDING)
COUNTED = ("candidate", "registered", "explains")
DRAWS = luck.DRAWS


class NotApplicable(ValueError):
    """`str()` is the code: there is no answer, and the reason is no fault of the strategy."""


@dataclass(frozen=True)
class Condition:
    code: str
    met: bool
    numbers: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Grade:
    trial_id: str
    name: str
    passed: bool
    conditions: tuple[Condition, ...]
    beside: dict[str, Any]


@dataclass(frozen=True)
class Verdict:
    grade: int
    question: str
    first: str                                                       # the tested days
    last: str
    before: int                                                      # days of history before them
    tries: int                                                       # completed, lost and carried ones
    lost: int
    carried: int
    finds_an_edge_of_1: float                                        # the chance that this test shows a true Sharpe of 1.0 beyond the yardstick
    grades: tuple[Grade, ...]
    beside: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return json.loads(json.dumps(asdict(self), allow_nan=False))


# ---------------------------------------------------------------- the days of a trial

@dataclass(frozen=True)
class _Book:
    """One completed trial: per run what every day brought, in dollars, perpetuals and spot added up."""
    trial: Trial
    first: date
    days: dict[str, np.ndarray]
    money: float

    def part(self, name: str, at: slice) -> np.ndarray:
        return self.days[name][at]

    def beyond(self, at: slice) -> np.ndarray:
        return self.days["taker-1x"][at] - self.days["slow-mix"][at]


def series_of(names: Sequence[str] = NAMES) -> list[str]:
    """Every name a run may have in the ledger: one account, or a pocket of perpetuals and one of spot."""
    return [*names, *(f"{n}/{pocket}" for n in names for pocket in ("perps", "spot"))]


def _book(trial: Trial) -> _Book:
    found = trial.series or {}
    days: dict[str, np.ndarray] = {}
    first, money = None, 0.0
    for name in NAMES:
        parts = [found[n] for n in (name, f"{name}/perps", f"{name}/spot") if n in found]
        if not parts:
            continue
        if len({(p.first, len(p.micro)) for p in parts}) != 1:
            raise NotApplicable("series-do-not-fit")
        days[name] = sum(np.array(p.micro, float) for p in parts) / 1e6
        first = parts[0].first
        if name == "taker-1x":
            money = sum(p.start_micro for p in parts) / 1e6
    if first is None or not {"taker-1x", "taker-1.5x", "taker-2x"} <= set(days):
        raise NotApplicable("series-missing")
    if "slow-mix" not in days:
        raise NotApplicable("yardstick-not-possible")
    if len({len(d) for d in days.values()}) != 1 or len({d.first for d in found.values()}) != 1:
        raise NotApplicable("series-do-not-fit")
    return _Book(trial, first, days, money)


def _liquidated(numbers: dict[str, Any], run: str, first: date, last: date) -> list[str]:
    got = numbers["results"][run]
    return sorted({day for part in ([got] if "liquidated_on" in got else [v for v in got.values() if isinstance(v, dict)])
                   for day in part["liquidated_on"] if first.isoformat() <= day <= last.isoformat()})


# ---------------------------------------------------------------- what stands beside it

def cosines(x: np.ndarray, count: int = 8) -> tuple[float, float]:
    """Is the mean above zero, asked without drawing lots: its spread from `count` slow waves (Lazarus and others 2018). Distance and p-value."""
    n = len(x)
    if x.std() <= luck.FLAT * np.abs(x).max(initial=0.0):            # it does not move: nothing is shown, as in the main test
        return 0.0, 1.0
    at = (np.arange(1, n + 1) - 0.5) / n
    waves = np.array([sqrt(2) * np.array([cos(pi * j * s) for s in at]) @ x / sqrt(n) for j in range(1, count + 1)])
    spread = float((waves ** 2).mean())
    distance = float(sqrt(n) * x.mean() / sqrt(spread)) if spread > 0 else 0.0
    return distance, float(student.sf(distance, count))


def _blocks(x: np.ndarray) -> dict[str, Any]:
    """Blocks of two months, with the interval they give (Ibragimov and Mueller 2010), and the result without the best one."""
    count = max(len(x) * 6 // YEAR, 1)
    sums = np.array([p.sum() for p in np.array_split(x, count)])
    out: dict[str, Any] = {"blocks": [round(float(s), 2) for s in sums], "without_the_best": round(float(sums.sum() - sums.max()), 2)}
    if count > 2:
        half = float(student.ppf(0.95, count - 1) * sums.std(ddof=1) / sqrt(count))
        out["mean_of_a_block"] = [round(float(sums.mean()) - half, 2), round(float(sums.mean()) + half, 2)]
    return out


def _slope(x: np.ndarray, market: np.ndarray | None) -> float | None:
    if market is None or market.std() <= 1e-12:
        return None
    return float(np.cov(x, market, ddof=1)[0, 1] / market.var(ddof=1))


def _sharpe_a_year(x: np.ndarray) -> float:
    return float(sharpe(x[:, None])[0]) * sqrt(YEAR)


def expected(measured: float, years: float) -> float:
    """What to expect of a measured Sharpe ratio: a strategy that passes looks better than it is (D20 (4))."""
    return measured * 0.36 * years / (1 + 0.36 * years)


def _returns(books: Sequence[_Book], at: slice) -> np.ndarray:
    return np.column_stack([b.part("taker-1x", at) / b.money for b in books])


def _others(books: Sequence[_Book], at: slice, selected: int, lost: int, seed: int) -> dict[str, Any]:
    """The proofs of S6 (c) and (d). They decide for rules of the research agent, and here they are only shown (D3)."""
    r = _returns(books, at)
    found = neff.groups(r, seed)
    if found is None:
        return {"n_eff": None}
    raw = r.shape[1] + lost
    ideas = neff.effective(found, lost, 0, raw)
    lowered, overfit = dsr.deflated(r, selected, found.labels, ideas, seed), pbo.pbo(r)
    return {"n_raw": raw, "n_eff": ideas, "dsr": lowered and round(lowered.dsr, 4), "pbo": overfit and round(overfit.share, 4)}


# ---------------------------------------------------------------- the conditions both grades share

def _conditions(book: _Book, at: slice, tested: tuple[date, date], p: float, line: float, distance: float) -> tuple[Condition, ...]:
    net, dear, beyond = book.part("taker-1x", at), book.part("taker-1.5x", at), book.beyond(at)
    last_year, fall = float(beyond[-YEAR:].sum()), tails.tail(net)
    closed = _liquidated(book.trial.numbers or {}, "taker-2x", *tested)
    inputs = (book.trial.numbers or {}).get("inputs")
    not_allowed = None if inputs is None else sorted(i for i in inputs if not trading_allowed(i))
    return (
        Condition("better-than-luck", p <= line, {"p": p, "line": line, "distance": distance}),
        Condition("earns-after-costs", float(net.sum()) > 0 and float(dear.sum()) > 0, {"net": round(float(net.sum()), 2), "net_at_1.5x_costs": round(float(dear.sum()), 2)}),
        Condition("still-alive", last_year > 0, {"beyond_the_yardstick_in_the_last_year": round(last_year, 2)}),
        Condition("no-hidden-crash", fall.sound, {"days": fall.days, "days_line": fall.days_line, "five_days": fall.blocks, "five_days_line": fall.blocks_line}),
        Condition("never-closed-by-force", not closed, {"at_2x_costs_on": closed}),
        Condition("source-for-trading", not_allowed == [], {"not_allowed": not_allowed}))


def _grade(book: _Book, at: slice, tested: tuple[date, date], p: float, line: float, distance: float, *, tries: int, alone: bool) -> Grade:
    conditions = _conditions(book, at, tested, p, line, distance)
    beyond, years = book.beyond(at), (at.stop - at.start) / YEAR
    far, chance = cosines(beyond)
    chance = min(1.0, chance * tries)
    beside: dict[str, Any] = {
        "result": round(float(book.part("taker-1x", at).sum()), 2), "yardstick": round(float(book.part("slow-mix", at).sum()), 2),
        "sharpe_a_year": _sharpe_a_year(book.part("taker-1x", at)), "sharpe_beyond_the_yardstick": _sharpe_a_year(beyond),
        "without_lots": {"distance": far, "p": chance, "borderline": (chance <= line) != (p <= line)},
        "two_months": _blocks(beyond), "slope_against_holding": _slope(book.part("taker-1x", at), next((book.days[n][at] for n in HOLDING if n in book.days), None))}
    if alone:                                                        # the best of several was chosen by this same test
        beside["expect"] = expected(beside["sharpe_beyond_the_yardstick"], years)
    return Grade(book.trial.trial_id, book.trial.name, all(c.met for c in conditions), conditions, beside)


def _fixed_size(campaign: Campaign) -> None:
    """A size that moves along carries what was won before the tested days into them, and the yardstick then has another size than the strategy."""
    if any(json.loads(s.text).get("sizing", {}).get("mode") != "fixed_notional" for s in campaign.specs if s.role in COUNTED):
        raise NotApplicable("fixed-size-required")


def _power(days: int, line: float) -> float:
    return float(norm.sf(line - sqrt(days / YEAR)))


# ---------------------------------------------------------------- grade 1

def grade_1(campaign: Campaign, trials: Sequence[Trial], *, carried: int, draws: int = DRAWS) -> Verdict:
    """`trials`: every look of the campaign, unsealed, with the series of `series_of()`. `carried`: looks of the campaigns before this one."""
    if campaign.stage != 1:
        raise NotApplicable("stage-2-has-its-own-grade")
    try:
        candidates_fit(campaign.specs)                               # also when the row was written by hand
    except Refused as e:
        raise NotApplicable(str(e)) from e
    _fixed_size(campaign)
    if why := low_n(campaign):
        raise NotApplicable(why)
    counted = [t for t in trials if t.role in COUNTED]
    done = {t.spec_sha256: t for t in counted if t.status == "completed"}
    wanted = [s for s in campaign.specs if s.role in COUNTED]
    books = [_book(done[s.sha256]) for s in wanted if s.sha256 in done]
    candidates = [k for k, b in enumerate(books) if b.trial.role == "candidate"]
    alone = sum(s.role == "candidate" for s in wanted) == 1
    if not candidates:
        raise NotApplicable("candidate-without-a-result")
    if len({(b.first, len(b.days["taker-1x"])) for b in books}) != 1:
        raise NotApplicable("series-do-not-fit")
    days = len(books[0].days["taker-1x"])
    half = days // 2
    at = slice(days - half, days)
    if at.start < LEAST_BEFORE or half < LEAST_TESTED:
        raise NotApplicable("not-applicable-short-history")
    tested = books[0].first + timedelta(days=at.start), books[0].first + timedelta(days=days - 1)
    # A try that was lost, never run, or belongs to a campaign before this one: luck may use it too (D4, D21).
    lost = [t.trial_id or t.job_id for t in counted if t.status != "completed"] + [s.sha256 for s in wanted if s.sha256 not in {t.spec_sha256 for t in counted}]
    seeds = [_seed(campaign.campaign_id, what) for what in (*lost, *(f"carried-{k}" for k in range(carried)))]
    found = luck.spa(luck.with_lost_tries(np.column_stack([b.beyond(at) for b in books]), seeds), seed=_seed(campaign.campaign_id, campaign.digest), draws=draws)
    tries = len(books) + len(seeds)
    grades = [_grade(books[k], at, tested, float(found.p[k]), LINE_1, float(found.distance[k]), tries=tries, alone=alone) for k in candidates]
    grades += [Grade("", s.name, False, (Condition("has-a-result", False),), {}) for s in wanted if s.role == "candidate" and s.sha256 not in done]
    for k, grade in zip(candidates, grades):
        grade.beside.update(_others(books, at, k, len(seeds), _seed(campaign.campaign_id, "others") % 2**32))
    _beside_its_parts(campaign, [books[k] for k in candidates], grades)
    beside = {"block": found.block, "line_90": found.line_90, "line_95": found.line_95}
    return Verdict(1, campaign.hypothesis, tested[0].isoformat(), tested[1].isoformat(), at.start, tries, len(lost), carried, _power(half, found.line_90), tuple(grades), beside)


def _beside_its_parts(campaign: Campaign, books: Sequence[_Book], grades: Sequence[Grade]) -> None:
    """A combination beside the best of its parts (D21 (4)): one good strategy can carry two empty ones."""
    parts = {s.sha256: s.strategies for s in campaign.specs}
    whole = next((k for k, b in enumerate(books) if len(parts[b.trial.spec_sha256]) > 1), None)
    if whole is None:
        return
    singles = [k for k, b in enumerate(books) if len(parts[b.trial.spec_sha256]) == 1]
    best = max(singles, key=lambda k: grades[k].beside["sharpe_beyond_the_yardstick"], default=None)
    missing = len(parts[books[whole].trial.spec_sha256]) - len(singles)
    grades[whole].beside["its_parts"] = {
        "best": None if best is None else grades[best].name, "parts_without_a_result": missing,
        "better_than_the_best": None if missing else grades[whole].beside["sharpe_beyond_the_yardstick"] > grades[best].beside["sharpe_beyond_the_yardstick"]}


def _seed(*what: str) -> int:
    return int.from_bytes(hashlib.sha256("\n".join(what).encode()).digest()[:8], "big")


# ---------------------------------------------------------------- grade 2

@dataclass(frozen=True)
class Entry:
    """A strategy that reached the trial: its campaign of stage 2, and the one replay over the whole history up to the day of the look."""
    campaign: Campaign
    trial: Trial


def grade_2(entries: Sequence[Entry], *, locked: date, today: date, look: int, looks_done: int, draws: int = DRAWS) -> Verdict:
    """`locked`: the last day somebody could have known when the rules were fixed. Only days after it count. Every strategy that reached the trial
    is in `entries`, also one that failed: they share the line."""
    if look not in LOOKS or looks_done != look - 1:
        raise NotApplicable("no-such-look")
    days, first = LOOKS[look], locked + timedelta(days=1)
    last = locked + timedelta(days=days)
    if today <= last:
        raise NotApplicable("look-too-early")
    if not entries or any(e.campaign.stage != 2 for e in entries):
        raise NotApplicable("stage-1-has-its-own-grade")
    for e in entries:
        _fixed_size(e.campaign)
    books = []
    for e in entries:
        if e.trial.status != "completed":
            books.append(None)
            continue
        b = _book(e.trial)
        begin = (first - b.first).days
        if begin < LEAST_BEFORE or len(b.days["taker-1x"]) != begin + days:
            raise NotApplicable("series-do-not-fit")
        books.append(b)
    alone = [None if b is None else luck.spa(b.beyond(slice(len(b.days["taker-1x"]) - days, len(b.days["taker-1x"])))[:, None], seed=_seed(b.trial.trial_id), draws=draws) for b in books]
    shared = luck.holm([1.0 if s is None else float(s.p[0]) for s in alone])
    grades = []
    for e, b, s, p in zip(entries, books, alone, shared):
        if b is None:
            grades.append(Grade(e.trial.trial_id, e.trial.name, False, (Condition("has-a-result", False, {"why": e.trial.error_code}),), {}))
        else:
            n = len(b.days["taker-1x"])
            grades.append(_grade(b, slice(n - days, n), (first, last), p, LINE_2, float(s.distance[0]), tries=len(entries), alone=len(entries) == 1))
    line = float(norm.isf(LINE_2 / len(entries)))
    before = min(((first - b.first).days for b in books if b is not None), default=0)
    return Verdict(2, entries[0].campaign.hypothesis, first.isoformat(), last.isoformat(), before, len(entries), sum(b is None for b in books), 0,
                   _power(days, line), tuple(grades), {"look": look, "false_yes_in_both_looks_together": 0.08})


# ---------------------------------------------------------------- too few cases

SLOW = (".1q.", ".1y.")                                             # in the name of a source


def low_n(campaign: Campaign) -> str | None:
    """A choice that hangs on years or quarters was tried on a handful of cases: no number can settle it (S6, Low-N). What only explains, chooses nothing."""
    specs = [json.loads(s.text) for s in campaign.specs if s.role in ("candidate", "registered")]
    configs = [s.get("direction_config") for s in specs]
    slow = {json.dumps(_slow_part(c) if c else None, sort_keys=True) for c in configs}
    if not any(c and _slow_part(c)[0] for c in configs):             # nobody uses a yearly or quarterly input, so only the weight of Cycle is left
        slow = {json.dumps(c and c["cycle_influence"], sort_keys=True) for c in configs if c}
    return "not-applicable-low-n" if len(slow) > 1 or any(_lane(s) == "cycle" for s in specs) else None


def _lane(spec: dict[str, Any]) -> str | None:
    return spec.get("signal_lane") or next((w.get("lane") for w in (spec.get("signal"), spec.get("compass")) if isinstance(w, dict) and "lane" in w), None)


def _slow_part(config: dict[str, Any]) -> list[Any]:
    """All in a compass that touches a yearly or quarterly input: the input itself, the boundary of its lane, and how much Cycle counts elsewhere."""
    slow = [i for i in config["inputs"] if any(s in i["source_id"] for s in SLOW)]
    lanes = {i["lane"] for i in slow}
    return [sorted(slow, key=lambda i: i["id"]), {k: v for k, v in config["boundaries"].items() if k in lanes}, config["cycle_influence"]]
