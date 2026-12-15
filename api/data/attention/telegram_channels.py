"""Keyless Telegram public channels daily collector (P1b WP4, AC-4, AC-19, FR-14)."""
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
    reddit_items,
    source_halt,
    tg_fetch,
    voice_commit,
    voice_day,
    voice_lists,
    web_evidence,
)
from api.data.attention.perp_fetch import SourceStopped
from api.data.supervisor_store import SupervisorStore
from api.data.telegram_notifier import TelegramNotifier

STORE_TELEGRAM = "telegram_channels"
TELEGRAM_TIME_BUDGET_S = 900
MIN_SWITCH_ON_CHANNELS = 30
MIN_EFFECTIVE_CHANNELS = 8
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
            "voices:list-below-bar:telegram_channels",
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
    budget_s: float = TELEGRAM_TIME_BUDGET_S,
) -> str:
    """Collect one completed UTC day (`today - 1`) of Telegram public channel previews."""
    clock_fn = clock if clock is not None else DEFAULT_CLOCK
    now_dt = _resolve_now(today, clock_fn, now)
    day = today - timedelta(days=1)

    late_start_cutoff = datetime(today.year, today.month, today.day, 6, 30, tzinfo=timezone.utc)
    if now_dt > late_start_cutoff:
        return "skipped late-start"
    is_late = now_dt > datetime(today.year, today.month, today.day, 5, 30, tzinfo=timezone.utc)

    if universe_counts is None:
        return "skipped no-universe-snapshot"

    if source_halt.is_halted(STORE_TELEGRAM, now_dt)[0]:
        return "skipped halted"

    doc = ov.read_approved(ov.TELEGRAM_CHANNELS)
    entries = doc.get("entries") if isinstance(doc, Mapping) and isinstance(doc.get("entries"), Mapping) else {}
    if len(entries) < MIN_SWITCH_ON_CHANNELS:
        _notify_below_bar(notifier, now_dt)
        return "skipped list-below-bar"

    listed_total = len(entries)
    susp = voice_lists.suspended_ids("telegram") & set(entries.keys())
    suspended_count = len(susp)
    listed_effective = listed_total - suspended_count
    if suspended_count * 10 > listed_total * 2:
        return "skipped suspended-share"
    if listed_effective < MIN_EFFECTIVE_CHANNELS:
        return "skipped effective-below-floor"

    prev_doc = voice_commit.read_completeness(STORE_TELEGRAM, day)
    if prev_doc and prev_doc.get("day_written") is True:
        prev_reached = int(prev_doc.get("reached") or 0)
        prev_eff = int(prev_doc.get("listed_effective") or listed_effective)
        return (
            f"ok channels={prev_reached}/{prev_eff} suspended={suspended_count} "
            f"coins=0/0 pages=0 gone=0 canary=skipped stopped=none day=done proposal=none"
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

    active_channels = sorted(ch for ch in entries.keys() if ch not in susp)
    canaries = [ch for ch in active_channels if entries[ch].get("canary") is True]

    pages = 0
    gone = 0
    stopped = "none"
    canary_ok = False
    states: dict[str, str] = {}

    # 1. Canaries first (double-read intentionally: canary checks views class before full channel sweep)
    for ch in canaries:
        try:
            c_state = tg_fetch.read_canary(
                ch, client=client, sleep=sleep, clock=clock_fn, now=now_dt, deadline=deadline, monotonic=mono_fn
            )
            pages += 1
        except SourceStopped as exc:
            if exc.reason == "no_terms":
                return "skipped no-terms"
            stopped = _map_stopped(exc.reason)
            break
        if c_state == "ok":
            canary_ok = True
            break
        if c_state == "gone":
            gone += 1

    if stopped != "none":
        voice_commit.write_completeness(
            STORE_TELEGRAM,
            day,
            {
                "listed_total": listed_total,
                "listed_effective": listed_effective,
                "suspended": suspended_count,
                "reached": 0,
                "states": states,
                "moved_to": {},
                "canary": False,
                "reason": stopped,
                "day_written": False,
                "late": is_late,
                "retry": is_retry,
            },
        )
        return (
            f"partial channels=0/{listed_effective} suspended={suspended_count} "
            f"coins=0/0 pages={pages} gone={gone} canary=failed stopped={stopped} day=missing proposal=none"
        )

    if not canary_ok:
        source_halt.halt(STORE_TELEGRAM, now_dt, reason="canary")
        voice_commit.write_completeness(
            STORE_TELEGRAM,
            day,
            {
                "listed_total": listed_total,
                "listed_effective": listed_effective,
                "suspended": suspended_count,
                "reached": 0,
                "states": states,
                "moved_to": {},
                "canary": False,
                "reason": "canary",
                "day_written": False,
                "late": is_late,
                "retry": is_retry,
            },
        )
        return (
            f"partial channels=0/{listed_effective} suspended={suspended_count} "
            f"coins=0/0 pages={pages} gone={gone} canary=failed stopped=canary day=missing proposal=none"
        )

    # 2. Read all effective channels
    mentions: list[voice_day.Mention] = []
    forwards_by_source: dict[str, tuple[str, ...]] = {}
    reached = 0

    for idx, ch in enumerate(active_channels):
        try:
            res = tg_fetch.read_channel(
                ch, day, client=client, sleep=sleep, clock=clock_fn, now=now_dt, deadline=deadline, monotonic=mono_fn
            )
        except SourceStopped as exc:
            if exc.reason == "no_terms":
                return "skipped no-terms"
            stopped = _map_stopped(exc.reason)
            for rem_ch in active_channels[idx:]:
                states[rem_ch] = "not-reached"
            break
        pages += res.pages
        if res.state == "reached":
            reached += 1
            states[ch] = "reached"
            for m in res.messages:
                mentions.append(
                    voice_day.Mention(
                        source_id=STORE_TELEGRAM,
                        voice_ref=ch,
                        time=m.time,
                        text=m.text,
                        title=m.title,
                        link=m.link,
                        views=m.views,
                        reactions=m.reactions,
                    )
                )
            if res.forwards:
                forwards_by_source[ch] = res.forwards
        elif res.state == "gone":
            gone += 1
            states[ch] = "gone"
        elif res.state == "not-reached" and res.pages >= tg_fetch.TELEGRAM_PAGE_CAP:
            states[ch] = "capped"
        else:
            states[ch] = res.state

    # 3. Coverage check & commit
    cov_ok = voice_day.coverage_ok(reached, listed_effective, MIN_EFFECTIVE_CHANNELS)
    written = 0
    eligible_count = 0
    day_written = False

    if cov_ok and canary_ok:
        agg = voice_day.aggregate_day(mentions, table, hasher, universe_counts=universe_counts, symbols=symbols)
        if agg is not None:
            eligible_syms = sorted(agg.keys())
            eligible_count = len(eligible_syms)
            for sym in eligible_syms:
                if is_retry and day in web_evidence.read_rows(STORE_TELEGRAM, sym):
                    continue
                dv = agg[sym]
                med = voice_commit.trailing_median(STORE_TELEGRAM, sym, day)
                if med.state == "unreadable":
                    continue
                if dv is None and not voice_day.zero_ok(canary_ok, cov_ok, med):
                    continue
                row = voice_commit.build_row(day, dv, "telegram_preview", (reached, listed_effective))
                written += web_evidence.commit_points(
                    STORE_TELEGRAM, sym, [row], now=now_dt, method="telegram-preview-day", positive=False
                )
            day_written = True

    voice_commit.write_completeness(
        STORE_TELEGRAM,
        day,
        {
            "listed_total": listed_total,
            "listed_effective": listed_effective,
            "suspended": suspended_count,
            "reached": reached,
            "states": states,
            "moved_to": {},
            "canary": canary_ok,
            "reason": "ok" if day_written else (stopped if stopped != "none" else "coverage"),
            "day_written": day_written,
            "late": is_late,
            "retry": is_retry,
        },
    )
    if forwards_by_source:
        voice_commit.record_forwards(STORE_TELEGRAM, day, forwards_by_source)

    proposal_token = "none"
    if stopped == "none":
        proposal_token = voice_lists.maybe_propose_removals(
            "telegram", STORE_TELEGRAM, day, now_dt, canary_ok=canary_ok, states=states
        )
        if proposal_token == "none":
            proposal_token = voice_lists.maybe_propose_candidates(
                STORE_TELEGRAM, day, now_dt, client=client, sleep=sleep, clock=clock_fn
            )

    status = "ok" if day_written else "partial"
    assert stopped in _VALID_STOPPED
    return (
        f"{status} channels={reached}/{listed_effective} suspended={suspended_count} "
        f"coins={written}/{eligible_count} pages={pages} gone={gone} "
        f"canary=ok stopped={stopped} day={'written' if day_written else 'missing'} proposal={proposal_token}"
    )
