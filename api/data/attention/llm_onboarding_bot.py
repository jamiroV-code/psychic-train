"""Narrative bot process for LLM narrative onboarding (Phase 6; FR-8, FR-9, AC-26..AC-29, PR-3 rules).

One long-poll loop: Telegram updates (buttons, reply commands), plus a scheduler tick that runs the daily pass once per
Brussels day and the cheap sweep (queued deliveries, expiry, held re-checks) between passes.

Single instance (PR-3: the NEWER poller wins and the running one gets 409, so Telegram cannot be the guard):
- the heartbeat lock under `state/` is taken BEFORE the first getUpdates; a live other pid with a fresh beat refuses;
- on 409 the bot alerts once, backs off with a growing delay, never advances the offset, re-checks the lock and exits
  when a live other process holds it;
- on start, updates dated before the start are dropped unless they are a button for an open proposal; handling is
  idempotent (nonce + state guard), so a redelivered update changes nothing.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, time as dtime, timezone
from pathlib import Path
from typing import Callable

from api.data.attention import collector_heartbeat
from api.data.attention import llm_onboarding_clock as clk
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_record as rec_mod
from api.data.attention import llm_onboarding_store as st
from api.data.attention import llm_onboarding_telegram as tg
from api.data.attention import onboarding_store
from api.data.telegram_notifier import BRUSSELS_TZ, PollConflict, TelegramApiError, redact_secrets

logger = logging.getLogger(__name__)

ENV_SWITCH = "SCREENER_NARRATIVE_BOT"
HEARTBEAT_NAME = "bot_heartbeat.json"
OFFSET_NAME = "bot_offset.json"
DAY_NAME = "bot_day.json"
FRESH_SECONDS = 120.0
SWEEP_SECONDS = 600.0
BACKOFF_START = 30.0
BACKOFF_MAX = 900.0
POLL_TIMEOUT = 25
WORKER_NAME = "narrative-bot"
LOG_SERVICE_NAME = "narrative-bot"
LOG_MAX_BYTES = 5_000_000
LOG_BACKUP_COUNT = 5


_LLM_KEY_RE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|(?:api[_-]?key|token|secret)\s*[=:]\s*\S+)", re.I)


class LlmKeyRedactingFilter(logging.Filter):
    """Bot-local filter that redacts LLM API keys and secrets from log records."""

    @staticmethod
    def _scrub(text: str) -> str:
        from api.data.attention import llm_client

        cleaned = redact_secrets(llm_client.redact(text))
        return _LLM_KEY_RE.sub("<redacted>", cleaned)

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        record.msg = self._scrub(rendered)
        record.args = ()
        if record.exc_text:
            record.exc_text = self._scrub(record.exc_text)
        if record.stack_info:
            record.stack_info = self._scrub(record.stack_info)
        return True


def heartbeat_path() -> Path:
    return ov.state_dir() / HEARTBEAT_NAME


def _read_json(path: Path) -> dict | None:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def _write_json(path: Path, doc: dict) -> None:
    ov._write_bytes(json.dumps(doc, sort_keys=True).encode("utf-8"), path)


def lock_holder(pid: int, now: datetime, alive: Callable[[int], bool | None] = collector_heartbeat.pid_alive) -> int | None:
    """The pid of another live bot holding the lock (fresh beat), or None when the lock is free or ours."""
    doc = _read_json(heartbeat_path())
    if not doc or doc.get("pid") == pid or not isinstance(doc.get("pid"), int):
        return None
    beat = st.parse_iso(doc.get("last_beat"))
    if doc.get("stopped") or beat is None or (now - beat).total_seconds() > FRESH_SECONDS:
        return None
    return doc["pid"] if alive(doc["pid"]) is not False else None


def beat(pid: int, started: datetime, now: datetime, *, stopped: bool = False, state: str = "running") -> None:
    _write_json(heartbeat_path(), {"pid": pid, "started_at": st.now_iso(started), "last_beat": st.now_iso(now),
                                   "stopped": stopped, "state": state})


def read_offset() -> int | None:
    doc = _read_json(ov.state_dir() / OFFSET_NAME)
    v = (doc or {}).get("offset")
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def write_offset(offset: int) -> None:
    _write_json(ov.state_dir() / OFFSET_NAME, {"offset": int(offset)})


def day_path() -> Path:
    return ov.state_dir() / DAY_NAME


def last_pass_day() -> str | None:
    doc = clk.read_day(day_path())
    return doc["day"] if doc else None


def set_pass_day(day: str) -> None:
    clk.write_day(day_path(), {"schema": clk.SCHEMA, "day": day, "state": "done", "attempt": 1,
                               "started_at": None, "ledger_day": None, "ledger_stale": False})


def is_stale(update: dict, started: datetime) -> bool:
    """Dated before this process started, and not a button of an open proposal."""
    cq = update.get("callback_query")
    if cq is not None:
        m = tg.CB_RE.fullmatch(str(cq.get("data") or ""))
        rec = st.load(m.group(2)) if m else None
        if rec is not None and rec["state"] in ("sent", "picking"):
            return False
        msg_date = (cq.get("message") or {}).get("date")
        return True if m is None or rec is None else _before(msg_date, started)
    date = (update.get("message") or {}).get("date")
    return _before(date, started)


def _before(unix, started: datetime) -> bool:
    if not isinstance(unix, (int, float)):
        return True
    return datetime.fromtimestamp(unix, tz=timezone.utc) < started


@dataclass
class Bot:
    runner: object
    ctx: tg.Ctx
    pid: int = field(default_factory=os.getpid)
    sleep: Callable[[float], None] = time.sleep
    alive: Callable[[int], bool | None] = collector_heartbeat.pid_alive
    started: datetime | None = None
    backoff: float = 0.0
    conflict_alerted: bool = False
    last_sweep: datetime | None = None
    attach_log: bool = False
    _ledger_reader: clk.LedgerDayReader = field(default_factory=clk.LedgerDayReader)

    def now(self) -> datetime:
        return self.runner.now()

    def configure_log(self) -> Path | None:
        """Attach the rotating bot log and idempotent LLM-key filter (after the lock is held)."""
        from api.data import logging_config

        log_path = logging_config.configure_service_logging(
            LOG_SERVICE_NAME,
            log_dir=ov.log_dir(),
            max_bytes=LOG_MAX_BYTES,
            backup_count=LOG_BACKUP_COUNT,
        )
        if not any(isinstance(flt, LlmKeyRedactingFilter) for flt in logger.filters):
            logger.addFilter(LlmKeyRedactingFilter())
        for h in logging.getLogger().handlers:
            if getattr(h, "_mysite_service", None) == LOG_SERVICE_NAME:
                if not any(isinstance(flt, LlmKeyRedactingFilter) for flt in h.filters):
                    h.addFilter(LlmKeyRedactingFilter())
        return log_path

    def start(self) -> bool:
        """Take the lock before the first getUpdates. False when another live bot holds it."""
        now = self.now()
        holder = lock_holder(self.pid, now, self.alive)
        if holder is not None:
            logger.warning("narrative bot: another instance (pid %s) holds the lock; exiting", holder)
            return False
        self.started = now
        # Keep the lock fresh during a long daily pass (per item and before each provider call).
        self.runner.d.heartbeat = lambda: beat(self.pid, self.started or self.now(), self.now())
        beat(self.pid, now, now)
        if self.attach_log:
            self.configure_log()
        return True

    def stop(self) -> None:
        now = self.now()
        beat(self.pid, self.started or now, now, stopped=True, state="stopped")

    def _sweep_due(self, now: datetime) -> bool:
        if self.last_sweep is None:
            return True
        if (now - self.last_sweep).total_seconds() >= SWEEP_SECONDS:
            return True
        local = now.astimezone(BRUSSELS_TZ)
        hh, mm = (int(x) for x in self.runner.s.quiet_delivery.split(":"))
        boundary = datetime.combine(local.date(), dtime(hh, mm), tzinfo=BRUSSELS_TZ).astimezone(timezone.utc)
        return self.last_sweep < boundary <= now

    def tick(self) -> None:
        """Daily pass driven by the pure clock; cheap sweep every SWEEP_SECONDS and at quiet_delivery."""
        from api.data.attention.llm_onboarding_run import PassResult
        now = self.now()
        day = clk.brussels_day(now)
        dpath = day_path()
        day_state = clk.read_day(dpath)
        ledger_day = self._ledger_reader.read(onboarding_store.ledger_path())
        dec = clk.due(now, day_state, ledger_day, fallback=self.runner.s.pass_fallback_time)
        if dec.should_run:
            started_state = clk.mark_started(
                day, now, attempt=dec.attempt, ledger_day=dec.ledger_day, ledger_stale=dec.ledger_stale
            )
            clk.write_day(dpath, started_state)
            try:
                res = self.runner.run_daily(
                    ledger_day=dec.ledger_day,
                    ledger_stale=dec.ledger_stale,
                    attempt=dec.attempt,
                    ledger_not_ready=dec.ledger_not_ready,
                )
            except Exception:
                clk.write_day(dpath, clk.mark_error(started_state))
                raise
            outcome = getattr(res, "outcome", "ran")
            final_state = clk.mark_error(started_state) if outcome == "error" else clk.mark_done(started_state)
            clk.write_day(dpath, final_state)
            self.last_sweep = now
            logger.info(
                "narrative bot: daily pass ran=%s outcome=%s reason=%s created=%d sent=%d",
                res.ran, outcome, res.reason, len(res.created), len(res.sent),
            )
        elif self._sweep_due(now):
            if self.runner.s.mode != "off" and not st.paused():
                sweep_res = PassResult()
                self.runner.sweep(sweep_res)
                if sweep_res.sweep_entries:
                    rec_mod.append_sweeps(day, sweep_res.sweep_entries)
            self.last_sweep = now

    def poll_once(self) -> str:
        """One getUpdates round. Returns "ok", "conflict" or "exit"."""
        offset = read_offset()
        try:
            updates = self.ctx.api.get_updates(offset, POLL_TIMEOUT)
        except PollConflict:
            return self._conflict()
        except TelegramApiError as exc:
            logger.warning("narrative bot: getUpdates failed (%s)", exc.code)
            self.sleep(BACKOFF_START)
            return "ok"
        self.backoff, self.conflict_alerted = 0.0, False
        for upd in updates:
            uid = upd.get("update_id")
            if not isinstance(uid, int) or (offset is not None and uid < offset):
                continue
            try:
                if is_stale(upd, self.started or self.now()):
                    logger.info("narrative bot: dropped a stale update")
                else:
                    tg.handle_update(upd, self.ctx)
            except Exception:  # noqa: BLE001 - one bad update never stops the loop
                logger.exception("narrative bot: update handling failed")
            write_offset(uid + 1)
            offset = uid + 1
        return "ok"

    def _conflict(self) -> str:
        if not self.conflict_alerted:
            self.conflict_alerted = True
            self.runner.alert("Narrative bot: Telegram reports another poller on this bot token (409). Backing off; "
                              "check that only one narrative bot runs.")
        self.backoff = min(BACKOFF_MAX, self.backoff * 2 if self.backoff else BACKOFF_START)
        self.sleep(self.backoff)
        now = self.now()
        holder = lock_holder(self.pid, now, self.alive)
        if holder is not None:
            logger.warning("narrative bot: lock now held by pid %s; exiting", holder)
            return "exit"
        beat(self.pid, self.started or now, now, state="conflict")
        return "conflict"

    def run(self, rounds: int | None = None) -> int:
        """The loop. `rounds` bounds it (tests); None runs until stopped. Returns a process exit code."""
        if not self.start():
            return 3
        n = 0
        try:
            while rounds is None or n < rounds:
                n += 1
                now = self.now()
                beat(self.pid, self.started or now, now)
                try:
                    self.tick()
                except Exception:  # noqa: BLE001
                    logger.exception("narrative bot: scheduler tick failed")
                if self.poll_once() == "exit":
                    return 4
        finally:
            self.stop()
        return 0


def campaign_trends_verdict(path: Path | None = None) -> Callable[[str, str, str], str]:
    """Trends check (V6) from the owner-run campaign file (`~/trends_campaign.json`): delegates to
    `trends_select.select` on stored campaign records and confirms only when `Selection.term` matches `value`."""
    from api.data.attention import trends_keywords, trends_select

    p = path or (Path.home() / "trends_campaign.json")

    def verdict(symbol: str, kind: str, value: str) -> str:
        doc = _read_json(p)
        if not doc:
            return "untested"
        coin = (doc.get("coins") or {}).get(symbol)
        if not isinstance(coin, dict):
            return "untested"
        km = trends_keywords.safe_load_merged()[0]
        entry = km.entries.get(symbol) if km is not None else None
        ambiguous = km.ambiguous if km is not None else frozenset()
        sel = trends_select.select(symbol, coin, entry, ambiguous)
        if sel.verdict in ("use-term", "use-topic"):
            if sel.term is not None and sel.term.casefold() == value.casefold():
                return sel.verdict
            return "untested"
        return sel.verdict
    return verdict


def build(env=None) -> Bot:
    """Wire the real dependencies from the environment (keys come from the launcher, never from files here)."""
    import httpx

    from api.data.attention import coingecko_attention, llm_client, llm_onboarding_settings, onboarding_sources, wikipedia
    from api.data.attention.llm_onboarding_run import Deps, Runner
    from api.data.telegram_notifier import TelegramBotApi

    env = os.environ if env is None else env
    token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat = (env.get("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat:
        raise SystemExit("narrative bot: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set")
    owner = (env.get("TELEGRAM_OWNER_USER_ID") or "").strip() or chat
    settings, alert_flag = llm_onboarding_settings.safe_load()
    wikipedia.set_hourly_cap(settings.wikimedia_hourly_cap)
    api = TelegramBotApi(token)

    def alert(text: str) -> None:
        api.send_message(chat, redact_secrets(llm_client.redact(text)), None)

    if alert_flag:
        alert("LLM onboarding settings file is invalid; the feature runs as mode off until it is fixed.")

    def fetch_detail(coin_id: str) -> dict | None:
        with httpx.Client(timeout=20.0, follow_redirects=False) as c:
            return coingecko_attention.fetch_coin_detail(coin_id, client=c)[0]

    wiki_states: dict[str, str] = {}

    def fetch_wiki(title: str) -> dict | None:
        with httpx.Client(timeout=20.0, follow_redirects=True) as c:
            page, state = onboarding_sources.fetch_wiki_page(title, client=c)
            if state == "unavailable" and getattr(wikipedia.PACER, "closed", False):
                state = "gate_closed"
            wiki_states[title] = state
            return page

    deps = Deps(settings=settings, settings_loader=llm_onboarding_settings.current,
                client=llm_client.LlmClient(settings, env=env), api=api, chat_id=chat,
                alert=alert, fetch_detail=fetch_detail, fetch_wiki=fetch_wiki,
                fetch_wiki_state=lambda title: wiki_states.get(title, "ok"),
                trends_verdict=campaign_trends_verdict())
    runner = Runner(deps)
    return Bot(runner=runner, ctx=tg.Ctx(runner=runner, api=api, chat_id=chat, owner_user_id=owner))


def main(env=None) -> int:
    env = os.environ if env is None else env
    if env.get(ENV_SWITCH) != "1":
        print(f"narrative bot: refused; set {ENV_SWITCH}=1 (the PC launcher does)")
        return 2
    b = build(env)
    b.attach_log = True
    return b.run()


if __name__ == "__main__":
    raise SystemExit(main())
