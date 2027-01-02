"""Solana's day, every night at 01:05 UTC (`mysite-solana.timer`, on the server): counts the finished days that are missing and stores them.

    python -m api.scripts.snapshot_solana_activity             what the timer runs
    python -m api.scripts.snapshot_solana_activity --resume    the owner's word that it may go on after the two providers disagreed

Nothing runs while `onchain_solana` is off in `system_toggles.json`. The first run counts yesterday only; there is no history. A day that did not
work is tried again until two days later. What a run did stands in `onchain/solana/run.json`; the API reads that file (dataset `onchain_solana`)
and asks no provider. Once a day one block is compared with Solana's official node, and once a month 20,000 slots with the other provider."""
from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import time

import httpx
import numpy as np

from api.data import cache, dataset_registry, solana_activity as solana
from api.scripts.snapshot_chain_growth import SeriesSummary, audited, merge_series

SOURCE, CHAIN, DATASET = "solana-substreams", "solana", "onchain_solana"
METRICS = ("active_addresses", "transactions")
DAYS_BACK = 3
DAYS_A_RUN = 2                                                       # the timer gives an hour; a day takes at most 27 minutes
KEYS = tuple(p.key_env for p in solana.PROVIDERS)


def state_path() -> Path:
    return solana.folder(date(2027, 1, 1)).parent / "run.json"


def state() -> dict:
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def _keep(**what: object) -> None:
    state_path().parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(state() | what, state_path())


def _days(metric: str) -> set[str]:
    return set(cache.read_onchain_series(SOURCE, CHAIN, metric)["date"].astype(str))


def stored_days() -> set[str]:
    """Days that have both numbers."""
    return set.intersection(*map(_days, METRICS))


def missing_days(now: datetime) -> list[date]:
    """Since the first day that was ever begun, oldest first. A day with one of its two numbers is missing too."""
    yesterday = now.astimezone(timezone.utc).date() - timedelta(days=1)
    have, begun = stored_days(), set.union(*map(_days, METRICS))
    if not begun:
        return [yesterday]
    return [d for d in (yesterday - timedelta(days=i) for i in reversed(range(DAYS_BACK))) if min(begun) <= d.isoformat() and d.isoformat() not in have]


def _count_usage(read: Mapping[str, int], now: datetime) -> None:
    """Blocks the providers counted, per month: each has a free part that ends."""
    usage, month = state().get("usage", {}), now.strftime("%Y-%m")
    mine = usage.get(month, {})
    _keep(usage={**dict(sorted(usage.items())[-11:]), month: {**mine, **{p: mine.get(p, 0) + n for p, n in read.items()}}})


def _kept_parts(day: date) -> list[tuple[int, solana.Part]]:
    found = sorted((int(p.stem), part) for p in solana.folder(day).glob("*.npz") if (part := solana._load(p)))
    return [(start, part) for start, part in found if part.read]


def _same_as_the_other(day: date, keys: Mapping[str, str], now: datetime, asked: Callable[..., Iterable[bytes]]) -> str | None:
    """Once a month: one whole part again, from the provider that did not give it. None when they are equal or it could not be asked now."""
    month = now.strftime("%Y-%m")
    if state().get("compared") == month or any(not keys.get(k) for k in KEYS):
        return None
    lo = solana._midnight(day)
    parts = _kept_parts(day)
    start, mine = parts[min(1, len(parts) - 1)]
    span = min(solana.PART, json.loads((solana.folder(day) / "slots.json").read_text(encoding="utf-8"))[1] - start)
    other = next(p for p in solana.PROVIDERS if p.id != mine.provider)
    try:
        theirs = solana._read(other, keys[other.key_env], start, span, lo, lo + 86_400, asked)
    except (solana.ProviderProblem, solana.DayProblem, ValueError, IndexError):
        return None                                                  # tomorrow again
    _count_usage({other.id: theirs.read}, now)
    plain = [part._replace(hashes=None, provider="", received=0) for part in (mine, theirs)]
    if plain[0] != plain[1] or not np.array_equal(mine.hashes, theirs.hashes):
        return f"providers-disagree: slots {start} to {start + span}, {mine.provider} and {other.id}"
    _keep(compared=month)
    return None


def _same_as_the_node(day: date, node: solana.Node, keys: Mapping[str, str], now: datetime, asked: Callable[..., Iterable[bytes]]) -> str | None:
    """One block in the middle of the day. None when it is equal; else what differs, or why it was not compared."""
    parts = _kept_parts(day)
    _, part = parts[len(parts) // 2]
    provider = next(p for p in solana.PROVIDERS if p.id == part.provider)
    try:
        ours = next(solana.blocks(asked(provider, keys[provider.key_env], part.first, 1), solana.hider(keys[provider.key_env])))
        theirs = node.block(part.first)
    except (solana.ProviderProblem, solana.DayProblem, ValueError, IndexError, KeyError, StopIteration) as e:
        return f"node-not-compared: {type(e).__name__}"
    _count_usage({provider.id: 1}, now)
    if (ours.transactions, ours.failed) != theirs:
        return f"node-differs: block {part.first}, we have {ours.transactions} and {ours.failed} failed, the node {theirs[0]} and {theirs[1]}"
    return None


def run(now: datetime, keys: Mapping[str, str], node: solana.Node, *, asked: Callable[..., Iterable[bytes]] = solana.ask,
        sleep: Callable[[float], None] = time.sleep, say: Callable[[str], None] = print) -> None:
    if not dataset_registry.resolve_system_states()[DATASET].enabled:
        say(f"{DATASET} is off: nothing is asked")
        return
    if stopped := state().get("stopped"):
        say(f"stopped until somebody looked at it: {stopped}")
        return
    today, stamp = now.strftime("%Y-%m-%d"), now.strftime("%Y-%m-%dT%H:%M:%SZ")
    problem, compared, differs_from_node = None, False, None
    for old in solana.folder(now.date()).parent.glob("20*-*-*"):      # a day that is given up leaves its parts behind
        if old.is_dir() and old.name < (now.date() - timedelta(days=DAYS_BACK)).isoformat():
            solana.forget(date.fromisoformat(old.name))
    for day in missing_days(now)[:DAYS_A_RUN]:
        try:
            got = solana.count_day(day, node, keys, asked=asked, sleep=sleep, say=say)
        except solana.DayProblem as e:
            problem = problem or f"{day}: {e}"
            say(problem)
            continue
        _count_usage(got.read, now)
        if differs := _same_as_the_other(day, keys, now, asked):
            _keep(at=stamp, problem=differs, stopped=differs)
            say(f"STOPPED, {day} is not stored: {differs}")
            return
        note = _same_as_the_node(day, node, keys, now, asked)
        compared, differs_from_node = True, differs_from_node or note
        points = {m: [(day.isoformat(), float(v))] for m, v in zip(METRICS, (got.active_addresses, got.transactions))}
        refused = next((why for m in METRICS if (why := audited(SOURCE, CHAIN, m, points[m], stamp)[1])), None)
        if not refused:                                              # both are good: only now the first one is written
            sums = [merge_series(SOURCE, CHAIN, m, points[m], today, stamp, cache.ONCHAIN_REVISION_WINDOW_DAYS) for m in METRICS]
            refused = next((s.reason for s in sums if not s.ok), None)
        problem = problem or (f"{day}: {refused}" if refused else None)
        if not refused:
            solana.forget(day)
        say(f"{day}: {got.transactions:,} transactions, about {got.active_addresses:,} active addresses, {got.received / 1e6:.0f} MB, {dict(got.read)}"
            + (f"; {note}" if note else "") + (f"; not stored: {refused}" if refused else ""))
    _keep(at=stamp, problem=problem, **({"node": differs_from_node} if compared else {}))


def summaries(now: datetime) -> tuple[list[SeriesSummary], str | None]:
    """What the API tells: from the stored days and `run.json` only."""
    told, have = state(), {m: cache.read_onchain_series(SOURCE, CHAIN, m) for m in METRICS}
    yesterday = (now.astimezone(timezone.utc) - timedelta(days=1)).date()
    due = yesterday if now.astimezone(timezone.utc).hour >= 4 else yesterday - timedelta(days=1)
    days = stored_days()
    late = not days or max(days) < due.isoformat() or any(d <= due for d in missing_days(now))
    reason = (told.get("stopped") or (told.get("problem") if late else None) or ("not-run-yet" if not told else "day-missing" if late else None) or told.get("node"))
    return [SeriesSummary(SOURCE, CHAIN, m, ok=reason is None, reason=reason, rows=len(df), first=str(df["date"].min()) if len(df) else None,
                          last=str(df["date"].max()) if len(df) else None) for m, df in have.items()], reason


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Solana's day")
    parser.add_argument("--resume", action="store_true")
    resume = parser.parse_args(argv).resume
    cache.require_single_root()
    if resume:
        for old in state_path().parent.glob("20*-*-*"):              # one of the two was wrong, so nothing that is kept may be used again
            if old.is_dir():
                solana.forget(date.fromisoformat(old.name))
        _keep(stopped=None, problem=None)
        print("It goes on at the next run, and counts the day anew.")
        return 0
    keys = {k: os.environ.pop(k, "").strip() for k in KEYS}
    with httpx.Client() as client:
        run(datetime.now(timezone.utc), keys, solana.Node(client), say=lambda text: print(text, flush=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
