"""One replay from its description to its files (Step 5 spec (a)): six cost cells, and the two yardsticks beside them: always in the
market, and every day the average position of the strategy.

The same description on the same load of the store, with the same code and tables, gives the same bytes; `run_digest` names that."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any, NamedTuple

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa

from api.analytics.backtest import basket, book_report, clock, compass, costs, data, direction_single, engine, margin, market, report, slow_mix, spec as specs, strategy_book
from api.analytics.backtest.ledger import Account
from api.analytics.backtest.series import BARS, BINANCE_FUNDING, DAYS, FOURS, OWN_FUNDING
from api.analytics.backtest.xs_factor import panel, report as of_factor, weights
from api.data import cache
from api.data.attention.collector_heartbeat import code_version
from api.data.trial_ledger import Days

Record = Callable[[dict[str, Any], dict[str, Days]], None]           # the result, and of every run its days
MOST_NOT_KNOWN = 0.02                                                # of the coins of the factor, over all decisions (AC-MF-35)
MARKS = ("mark-proxy", "oracle-proxy")                               # bars of trades stand in for the exchange's own two prices


def _ms(day: dt.date) -> int:
    return int(pd.Timestamp(day, tz="UTC").value // 1_000_000)


class _Plan(NamedTuple):
    """What was decided at every moment, before one price of afterwards is read."""
    shares: list[Mapping[str, float] | None]
    known: list[pd.Timestamp | None]
    table: dict[str, Any]                                            # columns of `decisions`
    yardsticks: Any                                                  # `(average exposure of the replay)` gives their shares by name


def _single(spec: specs.DirectionSingle, readings: Sequence[compass.Reading]) -> _Plan:
    lanes = [r.lanes[spec.signal_lane] for r in readings]
    parts = [direction_single.share(spec, lane) for lane in lanes]

    def always(part: float) -> list[Mapping[str, float]]:
        return [{spec.instrument: part}] * len(parts)

    return _Plan([None if s is None else {spec.instrument: s} for s in parts], [r.known for r in readings],
                 {"share": pd.array(parts, "Float64"), "code": [lane["code"] for lane in lanes]},
                 lambda exposure: {"always-long": always(spec.sizing.gross_exposure), "constant-mix": always(exposure)})


def _basket(spec: specs.Basket, readings: Sequence[compass.Reading], times: Sequence[pd.Timestamp]) -> _Plan:
    if isinstance(spec.signal, specs.LaneSignal):
        signal = [basket.Known(None if (v := r.lanes[spec.signal.lane]["reading"]) is None else float(v), r.known) for r in readings]
    else:
        signal = basket.positions(spec.signal, times, ingest_cutoff=spec.ingest_cutoff)
    moves = basket.movement(spec, times)
    shares = [None if s.value is None and b.value is not None else basket.shares(spec, s.value or 0.0, b.value) for s, b in zip(signal, moves)]
    mean = sum(s.value for s in signal if s.value is not None and (s.value > 0 or spec.short_policy == "short")) / len(signal)
    turned = spec.model_copy(update={"short_policy": "short"})       # the average may lie below zero

    def always(side: float) -> list[Mapping[str, float]]:
        return [basket.shares(turned, side, b.value) for b in moves]

    known = [max((k for k in (s.at, b.at) if k is not None), default=None) for s, b in zip(signal, moves)]
    table = {"signal": pd.array([s.value for s in signal], "Float64"), "beta": pd.array([b.value for b in moves], "Float64")}
    table |= {f"share_{name}": pd.array([None if s is None else s[name] for s in shares], "Float64") for name in spec.instruments}
    return _Plan(shares, known, table, lambda exposure: {"always-on": always(1.0), "constant-mix": always(mean)})


def run_digest(spec: specs.AnySpec, commit: str | None) -> str:
    tables = [hashlib.sha256(path.read_bytes()).hexdigest() for path in (margin.PATH, costs.PRIOR_PATH, *((costs.FACTOR_PATH, costs.FACTOR_PATH.with_name("hyperps.json")) if spec.kind == "xs_factor" else ()))]
    versions = [np.__version__, pd.__version__, pa.__version__, duckdb.__version__]
    return hashlib.sha256(json.dumps([specs.digest(spec), commit, versions, tables]).encode()).hexdigest()


def run(spec: specs.AnySpec, folder: Path, *, walk: type[compass.Compass] = compass.QuickCompass, token: str | None = None,
        between: Callable[[], None] = lambda: None, record: Record = lambda result, series: None) -> dict[str, Any]:
    """Writes `result.json` and the tables into `folder`, which must not exist yet, and gives the result. `token`: of the ledger, for real prices.
    `between` is called between the parts of the work and may stop it by raising. `record` is called before anything is written: when it fails,
    nothing of the result stands anywhere."""
    data.may_look(token, specs.digest(spec))                         # before anything is read
    if not costs.measured(spec.kind) and not data.made_up():
        raise specs.SpecError("prior-not-measured", "the spreads it would pay on older days are still a guess")
    if spec.ingest_cutoff > (newest := data.newest_run()):
        raise specs.SpecError("ingest-cutoff-required", f"the newest load is {newest}")
    book = margin.TierBook.load()
    specs.check(spec, book.highest)
    if spec.kind not in ("strategy_book", "xs_factor"):
        market.names(spec.instruments, spec.venue)
    start, end = _ms(spec.period.start), _ms(spec.period.end) + market.DAY
    moments = clock.decisions(spec.period, spec.decision_time)
    times = [pd.Timestamp(int(t), unit="ms", tz="UTC") for t in moments]
    readings: list[compass.Reading] = []
    if spec.direction_config is not None:
        how = {"first": times[0], "last": times[-1]} if walk is compass.QuickCompass else {}
        how |= {"fast": spec.compass.fast} if spec.kind == "strategy_book" and isinstance(spec.compass, specs.StateSignal) else {}
        seen = walk(spec.direction_config, ingest_cutoff=spec.ingest_cutoff, **how)
        readings = [seen.at(t) for t in times]
    between()
    if spec.kind == "strategy_book":
        return _book(spec, folder, moments, times, readings, seen if spec.direction_config is not None else None, book, start, end, token, between, record)
    if spec.kind == "xs_factor":
        return _factor(spec, folder, moments, times, book, start, end, token, between, record)
    plan = _single(spec, readings) if spec.kind == "direction_single" else _basket(spec, readings, times)
    if all(k is None for k in plan.known):
        raise specs.SpecError("no-causal-history", "nothing was known yet at any decision of this period")
    known = [None if k is None else int(k.value // 1_000_000) for k in plan.known]
    world = market.load(spec.instruments, spec.venue, start, end, ingest_cutoff=spec.ingest_cutoff, token=token)

    def replay(cell: costs.Cell, wanted: Sequence[Mapping[str, float] | None], watch: slow_mix.Positions | None = None) -> engine.Run:
        between()
        return engine.replay(world, moments.tolist(), direction_single.decider(spec, wanted), Account(spec.initial_equity), cell, venue=spec.venue,
                             leverage=spec.margin.leverage, execution=spec.execution, tiers=book, knowledge=known,
                             keep_rest=spec.after_liquidation == "by_the_exchange", together=spec.kind == "basket", watch=watch)

    days, exact = (end - start) // market.DAY, spec.sizing.mode == "fixed_notional"
    held = slow_mix.Positions(start, days, spec.initial_equity if exact else None)
    runs = {f"{cell.role}-{cell.times:g}x": replay(cell, plan.shares, held if cell == costs.HEADLINE else None) for cell in costs.CELLS}
    headline = next(iter(runs.values()))
    beside: dict[str, Any] = {}
    yardsticks = plan.yardsticks(headline.exposure) | {"slow-mix": [dict.fromkeys(spec.instruments, 0.0) | part for part in held.before(moments)]}
    for name, always in yardsticks.items():
        try:
            runs[name] = replay(costs.HEADLINE, always)
        except engine.DataGap as e:                                  # it holds a position in hours where the strategy had none
            beside[name] = {"not_possible": str(e)}

    tables, found, series = {}, {}, {}
    for name, done in runs.items():
        rows = report.ledger(done)
        per_day = report.by_day(rows, start, days, done.account.start)
        (beside if name in yardsticks else found)[name] = report.summary(done, rows, per_day, world.hours, exact=exact)
        tables[f"days-{name}"], series[name] = per_day, (done.account.start, report.gains(per_day))
        if done is headline:
            tables |= {"ledger": rows, "fills": pd.DataFrame(done.fills, columns=engine.Fill._fields)}
    tables["decisions"] = pd.DataFrame({"t_ms": moments, "known_ms": pd.array(known, "Int64"), **plan.table})
    result = {**_head(spec, readings, len(times)), "without_a_reading": sum(s is None for s in plan.shares),
              "marks": sorted({*MARKS, *headline.marks}), "results": found, "yardsticks": beside,
              "clamped_rates": {coin: hours.clamped for coin, hours in world.legs.items()}}
    if spec.kind == "basket":
        result["without_a_beta"] = int(pd.isna(plan.table["beta"]).sum())
    return _write(folder, tables, result, series, start, record)


def _head(spec: specs.AnySpec, readings: Sequence[compass.Reading], decisions: int) -> dict[str, Any]:
    commit = code_version()
    late = Counter(sid for r in readings for sid, source in r.sources.items() if source["status"] != "ok")
    return {"label": report.LABEL, "run_digest": run_digest(spec, commit), "spec_sha256": specs.digest(spec), "commit": commit,
            "inputs": sorted({sid for r in readings for sid in r.sources} | _signal(spec)), "ingest_cutoff": spec.ingest_cutoff, "made_up": data.made_up(), "spec": spec.model_dump(mode="json"), "decisions": decisions, "source_not_ready": dict(sorted(late.items()))}


def _signal(spec: specs.AnySpec) -> set[str]:
    """What the rules read beside the compass: bars and funding of every coin, and all the series a basket follows."""
    def of(coins: Iterable[str], venue: str) -> set[str]:
        return {s.format(c) for c in coins for s in (BARS[venue], DAYS[venue], *((OWN_FUNDING,) if venue == "hyperliquid" else ()), *BINANCE_FUNDING.values())}

    out = of(spec.instruments, spec.venue)
    if spec.kind == "basket" and isinstance(spec.signal, specs.TargetSeries):
        out |= {spec.signal.series, *(sid for step in spec.signal.steps for sid in step.inputs.values())}
    if spec.kind == "xs_factor" and spec.venue == "hyperliquid":
        out |= {FOURS.format(c) for c in spec.coins}
    if spec.kind == "strategy_book":
        out |= of(spec.spot_season.rule.weights if spec.spot_season else (), strategy_book.SPOT_VENUE)
        out |= of([spec.compass.coin] if isinstance(spec.compass, specs.Averages) else (), spec.venue)
    return out


def _book(spec: specs.StrategyBook, folder: Path, moments: np.ndarray, times: Sequence[pd.Timestamp], readings: Sequence[compass.Reading],
          walked: compass.Compass | None, tiers: margin.TierBook, start: int, end: int, token: str | None,
          between: Callable[[], None], record: Record) -> dict[str, Any]:
    """Several strategies on one account: everything that was known first, and only then what happened."""
    states = strategy_book.states(spec, walked, times, readings)
    past = strategy_book.seen(spec, times, states, readings, tiers)
    if all(s.known_ms is None for s in past):
        raise specs.SpecError("no-causal-history", "nothing was known yet at any decision of this period")
    player = book_report.Player(spec, book_report.world(spec, start, end, token, past), past, moments.tolist(), tiers, between)
    parts, tables, marks, series = book_report.play(player, (end - start) // market.DAY)
    tables["decisions"] = strategy_book.decisions(past, moments)
    result = {**_head(spec, readings, len(times)), "without_a_reading": sum(s.compass is None for s in past), "marks": sorted({*MARKS, *marks}), **parts}
    return _write(folder, tables, result, series, start, record)


def _factor(spec: specs.XsFactor, folder: Path, moments: np.ndarray, times: Sequence[pd.Timestamp], tiers: margin.TierBook, start: int, end: int, token: str | None,
            between: Callable[[], None], record: Record) -> dict[str, Any]:
    """The momentum factor: all decisions first, then twelve replays and the yardstick."""
    scores = panel.scores(spec, times)
    wanted = weights.targets(spec, moments.tolist(), scores)
    table = pd.DataFrame([{"t_ms": int(t), **w.table} for t, w in zip(moments, wanted) if w])
    traded = sorted({c for w in wanted if w for c in w.weights})
    if not traded:
        raise specs.SpecError("no-causal-history", "no decision of this period had enough coins")
    about = of_factor.of_the_decisions(table)
    if about["share_not_known_yet"] > MOST_NOT_KNOWN:
        raise specs.SpecError("too-much-came-late", f"{about['share_not_known_yet']:.1%} of the coins had no newest bar yet at their decision")
    between()
    quiet = market.several(traded, spec.venue, start, end, ingest_cutoff=spec.ingest_cutoff, token=token, decided_at=spec.decision_time.hour)
    saturday = ((start // market.DAY + np.arange((end - start) // market.HOUR + 1) // 24 + 3) % 7) >= weights.SATURDAY
    weekend = quiet.wider(saturday, costs.FACTOR["weekend_times"])
    days = (end - start) // market.DAY
    exact = spec.sizing.mode == "fixed_notional"
    held, notes = slow_mix.Positions(start, days, spec.initial_equity if exact else None), []

    def replay(world: market.Market, cell: costs.Cell, decide: Callable[[Account], engine.Decide], watch: slow_mix.Positions | None = None) -> engine.Run:
        between()
        account = Account(spec.initial_equity)
        return engine.replay(world, moments.tolist(), decide(account), account, cell, venue=spec.venue, leverage=spec.margin.leverage, execution=spec.execution, tiers=tiers,
                             knowledge=scores.known_ms, keep_rest=spec.after_liquidation == "by_the_exchange", watch=watch)

    runs: dict[str, engine.Run] = {}
    for world, name in ((weekend, ""), (quiet, "-weekend-as-a-day")):
        for cell in costs.FACTOR_CELLS:
            first = world is weekend and cell == costs.HEADLINE
            runs[f"{cell.role}-{cell.times:g}x{name}"] = replay(world, cell, lambda account, first=first: weights.decider(spec, wanted, scores, account, notes if first else None),
                                                               held if first else None)
    headline, beside = next(iter(runs.values())), {}
    before = held.before(moments)
    try:
        runs["slow-mix"] = replay(weekend, costs.HEADLINE, lambda account: lambda k, equity: {c: p * (spec.initial_equity if exact else equity) for c, p in before[k].items()})
    except engine.DataGap as e:
        beside["slow-mix"] = {"not_possible": str(e)}
    tables, found, series = {}, {}, {}
    for name, done in runs.items():
        rows = report.ledger(done)
        per_day = report.by_day(rows, start, days, done.account.start)
        (beside if name == "slow-mix" else found)[name] = report.summary(done, rows, per_day, quiet.hours, exact=exact) | {"mean_log_return_a_year": of_factor.growth(per_day, done.account.start)}
        tables[f"days-{name}"], series[name] = per_day, (done.account.start, report.gains(per_day))
        if done is headline:
            tables |= {"ledger": rows, "fills": pd.DataFrame(done.fills, columns=engine.Fill._fields)}
            legs = of_factor.legs(done, rows, weights.HEDGE if spec.factor.hedge != "none" else None)
    left = {n["k"]: n["left_by_the_dead_zone"] for n in notes}
    at = [k for k, w in enumerate(wanted) if w]
    tables["decisions"] = table.assign(known_ms=pd.array([scores.known_ms[k] for k in at], "Int64"), left_by_the_dead_zone=pd.array([left.get(k) for k in at], "Float64"))
    tables["weights"] = pd.DataFrame([(int(t), c, x) for t, w in zip(moments, wanted) if w for c, x in w.weights.items()], columns=["t_ms", "coin", "weight"])
    coarse = {"fill-4h": sum(h.fours for h in quiet.legs.values()), "fill-1d": sum(h.days_only for h in quiet.legs.values())}            # hours times coins
    marks = {*MARKS, *headline.marks, *(m for bar in ("4h", "1d") if coarse[f"fill-{bar}"] for m in (f"fill-{bar}", f"oracle-proxy-{bar}", f"liquidation-check-{bar}"))}
    result = {**_head(spec, [], len(times)), "factor": spec.factor.name, "marks": sorted(marks), "results": found, "yardsticks": beside, "legs": legs, "about_the_decisions": about,
              "jumps_against_a_short": of_factor.jumps(headline, quiet), "coins_traded": len(traded),
              "coarse_bars": coarse}
    return _write(folder, tables, result, series, start, record)


def _write(folder: Path, tables: dict[str, pd.DataFrame], result: dict[str, Any], series: Mapping[str, tuple[int, np.ndarray]], start: int, record: Record) -> dict[str, Any]:
    """`series`: of every run the money it began with and what each day brought, in micro-dollars; what the proof is made of."""
    first_day, days = pd.Timestamp(start, unit="ms").date(), len(next(iter(series.values()))[1])
    record(result, {name: Days(first_day, int(first), tuple(gain.tolist())) for name, (first, gain) in series.items()})
    tables["series"] = pd.DataFrame({"day": pd.to_datetime(start + np.arange(days) * market.DAY, unit="ms"), **{name: gain for name, (_, gain) in series.items()}})
    result["series_start_micro"] = {name: int(first) for name, (first, _) in series.items()}
    folder.mkdir(parents=True)
    for name, table in tables.items():
        cache._atomic_to_parquet(table, folder / f"{name}.parquet")
    cache._atomic_write_json(result, folder / "result.json")
    return result
