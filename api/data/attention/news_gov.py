"""Keyless news feeds, newsletters, Discourse forums, and HN Algolia daily collector (P1b WP4, AC-4, P1-10)."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timedelta, timezone
import logging
import time

import httpx

from api.data.attention import (
    coin_aliases,
    coin_matcher,
    llm_onboarding_overlay as ov,
    news_fetch,
    reddit_items,
    source_halt,
    voice_commit,
    voice_day,
    voice_lists,
    web_evidence,
)
from api.data.attention.perp_fetch import SourceStopped
from api.data.supervisor_store import SupervisorStore
from api.data.telegram_notifier import TelegramNotifier

STORE_NEWS = "news_gov"
NEWS_GOV_TIME_BUDGET_S = 600
MIN_SWITCH_ON_FEEDS = 10
MIN_SWITCH_ON_FORUMS = 8
MIN_EFFECTIVE_UNITS = 3
_VALID_STOPPED = frozenset({"none", "http-418", "http-429", "budget", "canary"})
DEFAULT_CLOCK = time.time


def _resolve_now(today: date, clock_fn: Callable[[], float], now: datetime | None) -> datetime:
    if now is not None:
        return now.astimezone(timezone.utc)
    ts_dt = datetime.fromtimestamp(clock_fn(), tz=timezone.utc)
    if ts_dt.date() == today:
        return ts_dt
    return datetime(today.year, today.month, today.day, 0, 30, tzinfo=timezone.utc)


def _map_stopped(reason: str) -> str:
    if reason == "http_418":
        return "http-418"
    if reason == "http_429":
        return "http-429"
    if reason == "canary":
        return "canary"
    return "budget"


_LOGGER = logging.getLogger(__name__)


def _notify_below_bar(notifier: TelegramNotifier | None, now_dt: datetime) -> None:
    try:
        n = notifier or TelegramNotifier(SupervisorStore(), hysteresis_threshold=1)
        n.record_fault(
            "voices:list-below-bar:news_gov",
            severity="warning",
            reason="list-below-bar",
            immediate=True,
            repeat_after_seconds=604800,
            now_utc=now_dt,
        )
    except Exception as exc:
        _LOGGER.warning("below-bar note failed: %s", type(exc).__name__)


def run(
    symbols: Iterable[str],
    client: httpx.Client | None,
    today: date,
    sleep: Callable[[float], None],
    *,
    clock: Callable[[], float] | None = None,
    now: datetime | None = None,
    monotonic: Callable[[], float] | None = None,
    universe_counts: Mapping[str, int] | None = None,
    notifier: TelegramNotifier | None = None,
    budget_s: float = NEWS_GOV_TIME_BUDGET_S,
) -> str:
    """Collect one completed UTC day (`today - 1`) of RSS/newsletters, Discourse forums, and Hacker News."""
    clock_fn = clock if clock is not None else DEFAULT_CLOCK
    now_dt = _resolve_now(today, clock_fn, now)
    day = today - timedelta(days=1)

    late_start_cutoff = datetime(today.year, today.month, today.day, 6, 30, tzinfo=timezone.utc)
    if now_dt > late_start_cutoff:
        return "skipped late-start"
    is_late = now_dt > datetime(today.year, today.month, today.day, 5, 30, tzinfo=timezone.utc)

    if universe_counts is None:
        return "skipped no-universe-snapshot"

    if source_halt.is_halted(STORE_NEWS, now_dt)[0]:
        return "skipped halted"

    doc = ov.read_approved(ov.NEWS_SOURCES)
    entries = doc.get("entries") if isinstance(doc, Mapping) and isinstance(doc.get("entries"), Mapping) else {}
    feeds_count = sum(1 for e in entries.values() if e.get("kind") in ("rss", "newsletter"))
    forums_count = sum(1 for e in entries.values() if e.get("kind") == "discourse")
    if feeds_count < MIN_SWITCH_ON_FEEDS or forums_count < MIN_SWITCH_ON_FORUMS:
        _notify_below_bar(notifier, now_dt)
        return "skipped list-below-bar"

    listed_total = len(entries) + 1  # +1 for Hacker News unit
    susp = voice_lists.suspended_ids("news") & set(entries.keys())
    suspended_count = len(susp)
    listed_effective = listed_total - suspended_count
    if suspended_count * 10 > listed_total * 2:
        return "skipped suspended-share"
    if listed_effective < MIN_EFFECTIVE_UNITS:
        return "skipped effective-below-floor"

    prev_doc = voice_commit.read_completeness(STORE_NEWS, day)
    if prev_doc and prev_doc.get("day_written") is True:
        prev_reached = int(prev_doc.get("reached") or 0)
        prev_eff = int(prev_doc.get("listed_effective") or listed_effective)
        return (
            f"ok feeds={prev_reached}/{prev_eff} suspended={suspended_count} "
            f"coins=0/0 gone=0 canary=skipped stopped=none day=done proposal=none"
        )
    is_retry = bool(prev_doc and prev_doc.get("day_written") is False)

    try:
        salt = reddit_items.load_salt(create=True)
    except reddit_items.SaltError:
        return "skipped no-salt"
    hasher = coin_matcher.VoiceHasher(salt)
    table = coin_aliases.load_alias_table()

    mono_fn = monotonic or time.monotonic
    deadline = mono_fn() + float(budget_s)

    active_ids = sorted(eid for eid in entries.keys() if eid not in susp)
    canaries = [eid for eid in active_ids if entries[eid].get("kind") == "rss" and entries[eid].get("canary") is True]

    states: dict[str, str] = {}
    moved_to: dict[str, str] = {}
    mentions: list[voice_day.Mention] = []
    reached = 0
    gone = 0
    stopped = "none"
    canary_ok = False
    already_fetched: set[str] = set()

    def _record_feed_result(eid: str, res: news_fetch.FeedRead) -> None:
        nonlocal reached, gone
        states[eid] = res.state
        if res.state == "moved" and res.moved_to:
            moved_to[eid] = res.moved_to
        elif res.state == "gone":
            gone += 1
        elif res.state == "reached":
            reached += 1
            for it in res.items:
                body = f"{it.title} {it.summary}".strip()
                mentions.append(
                    voice_day.Mention(
                        source_id=STORE_NEWS,
                        voice_ref=f"outlet:{eid}",
                        time=it.time,
                        text=body,
                        link=it.link,
                    )
                )

    # 1. RSS canaries first (reuse their fetched items)
    for eid in canaries:
        entry = {**entries[eid], "id": eid}
        try:
            res = news_fetch.fetch_feed(
                entry, day, client=client, sleep=sleep, clock=clock_fn, now=now_dt, deadline=deadline, monotonic=mono_fn
            )
        except SourceStopped as exc:
            if exc.reason == "no_terms":
                return "skipped no-terms"
            stopped = _map_stopped(exc.reason)
            break
        already_fetched.add(eid)
        _record_feed_result(eid, res)
        if res.state == "reached":
            canary_ok = True
            break

    if stopped != "none":
        voice_commit.write_completeness(
            STORE_NEWS,
            day,
            {
                "listed_total": listed_total,
                "listed_effective": listed_effective,
                "suspended": suspended_count,
                "reached": reached,
                "states": states,
                "moved_to": moved_to,
                "canary": False,
                "reason": stopped,
                "day_written": False,
                "late": is_late,
                "retry": is_retry,
            },
        )
        return (
            f"partial feeds={reached}/{listed_effective} suspended={suspended_count} "
            f"coins=0/0 gone={gone} canary=failed stopped={stopped} day=missing proposal=none"
        )

    if not canary_ok:
        source_halt.halt(STORE_NEWS, now_dt, reason="canary")
        voice_commit.write_completeness(
            STORE_NEWS,
            day,
            {
                "listed_total": listed_total,
                "listed_effective": listed_effective,
                "suspended": suspended_count,
                "reached": 0,
                "states": states,
                "moved_to": moved_to,
                "canary": False,
                "reason": "canary",
                "day_written": False,
                "late": is_late,
                "retry": is_retry,
            },
        )
        return (
            f"partial feeds=0/{listed_effective} suspended={suspended_count} "
            f"coins=0/0 gone={gone} canary=failed stopped=canary day=missing proposal=none"
        )

    # 2. Remaining feeds, newsletters, and Discourse forums
    remaining_ids = [eid for eid in active_ids if eid not in already_fetched]
    for idx, eid in enumerate(remaining_ids):
        entry = {**entries[eid], "id": eid}
        kind = str(entry.get("kind") or "")
        try:
            if kind == "discourse":
                fres = news_fetch.fetch_forum(
                    entry, day, client=client, sleep=sleep, clock=clock_fn, now=now_dt, deadline=deadline, monotonic=mono_fn
                )
                states[eid] = fres.state
                if fres.state == "moved" and fres.moved_to:
                    moved_to[eid] = fres.moved_to
                elif fres.state == "gone":
                    gone += 1
                elif fres.state == "reached":
                    reached += 1
                    for t in fres.topics:
                        if t.voice_ref is None:
                            continue
                        body = f"{t.title} {t.excerpt}".strip()
                        mentions.append(
                            voice_day.Mention(
                                source_id=STORE_NEWS,
                                voice_ref=t.voice_ref,
                                time=t.created_at,
                                text=body,
                            )
                        )
            else:
                res = news_fetch.fetch_feed(
                    entry, day, client=client, sleep=sleep, clock=clock_fn, now=now_dt, deadline=deadline, monotonic=mono_fn
                )
                _record_feed_result(eid, res)
        except SourceStopped as exc:
            if exc.reason == "no_terms":
                return "skipped no-terms"
            stopped = _map_stopped(exc.reason)
            for rem_id in remaining_ids[idx:]:
                states[rem_id] = "not-reached"
            states["hn"] = "not-reached"
            break

    # 3. Hacker News unit
    if stopped == "none":
        try:
            hn_res = news_fetch.fetch_hn(
                day, client=client, sleep=sleep, clock=clock_fn, now=now_dt, deadline=deadline, monotonic=mono_fn
            )
            states["hn"] = hn_res.state
            if hn_res.state == "reached":
                reached += 1
                for h in hn_res.hits:
                    body = f"{h.title} {h.story_text}".strip()
                    mentions.append(
                        voice_day.Mention(
                            source_id=STORE_NEWS,
                            voice_ref=h.voice_ref,
                            time=h.created_at,
                            text=body,
                            link=h.url,
                        )
                    )
        except SourceStopped as exc:
            if exc.reason == "no_terms":
                return "skipped no-terms"
            stopped = _map_stopped(exc.reason)
            states["hn"] = "not-reached"

    # 4. Coverage check & commit
    cov_ok = voice_day.coverage_ok(reached, listed_effective, MIN_EFFECTIVE_UNITS)
    written = 0
    eligible_count = 0
    day_written = False

    if cov_ok and canary_ok:
        agg = voice_day.aggregate_day(mentions, table, hasher, universe_counts=universe_counts, symbols=symbols)
        if agg is not None:
            eligible_syms = sorted(agg.keys())
            eligible_count = len(eligible_syms)
            for sym in eligible_syms:
                if is_retry and day in web_evidence.read_rows(STORE_NEWS, sym):
                    continue
                dv = agg[sym]
                med = voice_commit.trailing_median(STORE_NEWS, sym, day)
                if med.state == "unreadable":
                    continue
                if dv is None and not voice_day.zero_ok(canary_ok, cov_ok, med):
                    continue
                row = voice_commit.build_row(day, dv, "news_feeds", (reached, listed_effective))
                written += web_evidence.commit_points(
                    STORE_NEWS, sym, [row], now=now_dt, method="news-feeds-day", positive=False
                )
            day_written = True

    voice_commit.write_completeness(
        STORE_NEWS,
        day,
        {
            "listed_total": listed_total,
            "listed_effective": listed_effective,
            "suspended": suspended_count,
            "reached": reached,
            "states": states,
            "moved_to": moved_to,
            "canary": canary_ok,
            "reason": "ok" if day_written else (stopped if stopped != "none" else "coverage"),
            "day_written": day_written,
            "late": is_late,
            "retry": is_retry,
        },
    )

    proposal_token = "none"
    if stopped == "none":
        proposal_token = voice_lists.maybe_propose_updates(STORE_NEWS, day, now_dt)
        if proposal_token == "none":
            proposal_token = voice_lists.maybe_propose_removals(
                "news", STORE_NEWS, day, now_dt, canary_ok=canary_ok, states=states
            )

    status = "ok" if day_written else "partial"
    assert stopped in _VALID_STOPPED
    return (
        f"{status} feeds={reached}/{listed_effective} suspended={suspended_count} "
        f"coins={written}/{eligible_count} gone={gone} "
        f"canary=ok stopped={stopped} day={'written' if day_written else 'missing'} proposal={proposal_token}"
    )
