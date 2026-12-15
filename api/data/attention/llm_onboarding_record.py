"""Daily pass record storage and closed skip/stop key registry (AC-A1)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from api.data import cache
from api.data.attention import llm_onboarding_overlay as ov

SCHEMA = 1
HISTORY_CAP = 30
SWEEPS_CAP = 50
RECORD_FILENAME = "last_daily_pass.json"

OUTCOMES = (
    "ran",
    "mode_off",
    "paused",
    "no_provider",
    "ledger_not_ready",
    "ledger_stale",
    "error",
)

PASS_STAGES = (
    "run_daily",
    "definitions",
    "keywords",
    "coins",
    "eligible",
    "backlog",
    "deliver",
)

_RUN_ERROR_RE = re.compile(r"^run:error:[A-Za-z0-9_]{1,60}$")
_ALNUM_UNDERSCORE_RE = re.compile(r"[^A-Za-z0-9_]+")

_SENT_OUTCOMES = frozenset({"sent", "coin:sent", "coin:pair_sent"})
_QUEUED_OUTCOMES = frozenset({"queued", "coin:queued_quiet", "coin:not_due"})
_HELD_OUTCOMES = frozenset({"held", "coin:held_trends"})
_INVALID_OUTCOMES = frozenset({"invalid", "coin:invalid", "def:invalid", "kw:invalid"})
_CREATED_OUTCOMES = (
    _SENT_OUTCOMES
    | _QUEUED_OUTCOMES
    | _HELD_OUTCOMES
    | _INVALID_OUTCOMES
    | frozenset({"created", "coin:no_telegram", "coin:send_failed"})
)


class K:
    """Closed registry of pass skip, stop, delivery, and sweep keys.

    Each key is declared in the step that first uses it so the AST registry
    cross-check holds at every gate.
    """

    # Step 8: run-level outcomes and client-missing stop
    run_mode_off = "run:mode_off"
    run_paused = "run:paused"
    run_no_provider = "run:no_provider"
    run_no_client = "run:no_client"

    # Step 22: clock ledger-state outcomes
    run_ledger_not_ready = "run:ledger_not_ready"
    run_ledger_stale = "run:ledger_stale"

    # Step 10: definition stage keys
    def_done_or_open = "def:done_or_open"
    def_excluded = "def:excluded"
    def_no_members = "def:no_members"
    def_provider_error = "def:provider_error"
    def_invalid = "def:invalid"

    # Step 10: keyword stage keys
    kw_no_definition = "kw:no_definition"
    kw_open = "kw:open"
    kw_excluded = "kw:excluded"
    kw_provider_error = "kw:provider_error"
    kw_invalid = "kw:invalid"

    # Step 10 & Slice B step 38: coin eligibility, stage, backlog, and delivery keys
    coin_no_allowed_narratives = "coin:no_allowed_narratives"
    coin_ledger_missing = "coin:ledger_missing"
    coin_class_card = "coin:class_card"
    coin_no_enrichment = "coin:no_enrichment"
    coin_already_placed = "coin:already_placed"
    coin_attempted_today = "coin:attempted_today"
    coin_expired_twice = "coin:expired_twice"
    coin_daily_cap = "coin:daily_cap"
    coin_detail_unavailable = "coin:detail_unavailable"
    coin_forbidden_content = "coin:forbidden_content"
    coin_provider_error = "coin:provider_error"
    coin_invalid = "coin:invalid"

    backlog_pair_open = "backlog:pair_open"
    backlog_no_proposal = "backlog:no_proposal"
    backlog_cap = "backlog:cap"
    backlog_not_needed = "backlog:not_needed"

    coin_sent = "coin:sent"
    coin_pair_sent = "coin:pair_sent"
    coin_queued_quiet = "coin:queued_quiet"
    coin_not_due = "coin:not_due"
    coin_no_telegram = "coin:no_telegram"
    coin_send_failed = "coin:send_failed"

    # Step 10 & Slice B step 38: delivery note keys
    deliver_not_proposed = "deliver:not_proposed"
    deliver_queued_quiet = "deliver:queued_quiet"
    deliver_not_due = "deliver:not_due"
    deliver_no_telegram = "deliver:no_telegram"
    deliver_send_failed = "deliver:send_failed"
    deliver_too_large = "deliver:too_large"
    deliver_new = "deliver:new"
    deliver_pair = "deliver:pair_new"
    deliver_migrated = "deliver:migrated"

    # Step 10: exact five-entry coin delivery mapping (SG-15, F3)
    COIN_DELIVERY = {
        deliver_new: coin_sent,
        deliver_queued_quiet: coin_queued_quiet,
        deliver_not_due: coin_not_due,
        deliver_no_telegram: coin_no_telegram,
        deliver_send_failed: coin_send_failed,
    }
    # Slice B step 38: separate pair delivery mapping (A5)
    PAIR_DELIVERY = {
        deliver_pair: coin_pair_sent,
    }

    # Step 10: stage stop keys
    stop_budget = "stop:budget"
    stop_neuron_cap = "stop:neuron_cap"
    stop_provider_limit = "stop:provider_limit"
    stop_no_provider = "stop:no_provider"
    # Step 39: Wikimedia gate closed note key
    stop_gate_closed = "stop:gate_closed"

    STOP_REASONS = {
        "budget-exhausted": stop_budget,
        "neuron-cap": stop_neuron_cap,
        "over-limit": stop_provider_limit,
        "no-provider": stop_no_provider,
    }

    # Step 10 & 33 & Slice B step 7: sweep note keys
    sweep_expired = "sweep:expired"
    sweep_approval_finished = "sweep:approval_finished"
    sweep_migrated = "sweep:migrated"
    sweep_file_invalid = "sweep:file_invalid"

    # Closed parameter vocabularies for parameterised builders
    NON_MEMBER_STATES = ("watching", "inactive", "unknown")
    NON_NORMAL_CLASSES = ("stablecoin", "wrapped_staked", "commodity_backed", "tokenized_fund")
    SITE_NON_NORMAL_CLASSES = ("unknown", "stablecoin", "wrapped_staked", "commodity_backed", "tokenized_fund")
    BLOCKING_STATES = (
        "proposed",
        "held",
        "sent",
        "picking",
        "approved",
        "rejected",
        "applied",
        "recorded_shadow",
        "needs_naming",
        "failed",
    )

    @classmethod
    def coin_not_member(cls, state: str) -> str:
        if state not in cls.NON_MEMBER_STATES:
            raise ValueError(f"invalid non-member state: {state!r}")
        return f"coin:not_member:{state}"

    @classmethod
    def coin_class(cls, coin_cls: str) -> str:
        if coin_cls not in cls.NON_NORMAL_CLASSES:
            raise ValueError(f"invalid non-normal coin class: {coin_cls!r}")
        return f"coin:class_{coin_cls}"

    @classmethod
    def coin_site_class(cls, coin_cls: str) -> str:
        if coin_cls not in cls.SITE_NON_NORMAL_CLASSES:
            raise ValueError(f"invalid non-normal site class: {coin_cls!r}")
        return f"coin:site_class_{coin_cls}"

    @classmethod
    def coin_blocking(cls, state: str) -> str:
        if state not in cls.BLOCKING_STATES:
            raise ValueError(f"invalid blocking state: {state!r}")
        return f"coin:blocking_{state}"

    @classmethod
    def stop_for(cls, reason: str) -> str:
        if reason not in cls.STOP_REASONS:
            raise ValueError(f"invalid stop reason: {reason!r}")
        return cls.STOP_REASONS[reason]

    @classmethod
    def run_error(cls, exc_or_class_name: Any) -> str:
        """Build a `run:error:<class>` key without ever raising."""
        if isinstance(exc_or_class_name, BaseException):
            raw = type(exc_or_class_name).__name__
        elif isinstance(exc_or_class_name, type):
            raw = exc_or_class_name.__name__
        elif isinstance(exc_or_class_name, str):
            raw = exc_or_class_name
        else:
            raw = ""
        clean = _ALNUM_UNDERSCORE_RE.sub("", raw)[:60]
        if not clean:
            clean = "Exception"
        return f"run:error:{clean}"

    @classmethod
    def declared_keys(cls) -> frozenset[str]:
        keys: set[str] = set()
        for attr, val in cls.__dict__.items():
            if attr.startswith("_"):
                continue
            if isinstance(val, str):
                keys.add(val)
            elif isinstance(val, dict):
                for k, v in val.items():
                    if isinstance(k, str) and ":" in k:
                        keys.add(k)
                    if isinstance(v, str) and ":" in v:
                        keys.add(v)
        for s in cls.NON_MEMBER_STATES:
            keys.add(f"coin:not_member:{s}")
        for c in cls.NON_NORMAL_CLASSES:
            keys.add(f"coin:class_{c}")
        for c in cls.SITE_NON_NORMAL_CLASSES:
            keys.add(f"coin:site_class_{c}")
        for s in cls.BLOCKING_STATES:
            keys.add(f"coin:blocking_{s}")
        return frozenset(keys)

    @classmethod
    def is_valid(cls, key: Any) -> bool:
        if not isinstance(key, str) or not key:
            return False
        if key in cls.declared_keys():
            return True
        if _RUN_ERROR_RE.fullmatch(key):
            return True
        return False

    @classmethod
    def require(cls, key: str) -> str:
        if not cls.is_valid(key):
            raise ValueError(f"undeclared pass key: {key!r}")
        return key


STUCK_KEYS = frozenset({
    K.coin_blocking("held"),
    K.coin_blocking("needs_naming"),
    K.coin_blocking("failed"),
    K.coin_expired_twice,
})


def derive_counts(candidates: list[dict[str, Any]]) -> dict[str, int]:
    """Derive pass counts strictly from candidate entries."""
    sent = 0
    queued = 0
    held = 0
    invalid = 0
    created = 0
    for c in candidates:
        outcome = c.get("outcome", "")
        if outcome in _SENT_OUTCOMES:
            sent += 1
        if outcome in _QUEUED_OUTCOMES:
            queued += 1
        if outcome in _HELD_OUTCOMES:
            held += 1
        if outcome in _INVALID_OUTCOMES:
            invalid += 1
        if outcome in _CREATED_OUTCOMES:
            created += 1
    return {
        "checked": len(candidates),
        "created": created,
        "sent": sent,
        "queued": queued,
        "held": held,
        "invalid": invalid,
    }


def record_path() -> Path:
    return ov.state_dir() / RECORD_FILENAME


def _empty_doc() -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "last": None,
        "history": [],
        "sweeps": {"day": None, "entries": []},
    }


def read_record() -> dict[str, Any]:
    """Read `state/last_daily_pass.json`, tolerating extra fields or unreadable files."""
    path = record_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _empty_doc()
    if not isinstance(raw, dict):
        return _empty_doc()
    last = raw.get("last") if isinstance(raw.get("last"), dict) else None
    history = [h for h in (raw.get("history") or []) if isinstance(h, dict)][-HISTORY_CAP:]
    raw_sweeps = raw.get("sweeps") if isinstance(raw.get("sweeps"), dict) else {}
    sweep_day = raw_sweeps.get("day") if isinstance(raw_sweeps.get("day"), str) else None
    sweep_entries = [e for e in (raw_sweeps.get("entries") or []) if isinstance(e, dict)][-SWEEPS_CAP:]
    return {
        "schema": SCHEMA,
        "last": last,
        "history": history,
        "sweeps": {"day": sweep_day, "entries": sweep_entries},
    }


def write_record(record: dict[str, Any]) -> dict[str, Any]:
    """Persist a daily pass record atomically, keeping at most 30 entries in history."""
    outcome = record.get("outcome")
    if outcome not in OUTCOMES:
        raise ValueError(f"invalid pass outcome: {outcome!r}")
    doc = read_record()
    history = [*doc["history"], record][-HISTORY_CAP:]
    updated = {
        "schema": SCHEMA,
        "last": record,
        "history": history,
        "sweeps": doc["sweeps"],
    }
    path = record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(updated, path)
    return updated


def append_sweeps(day: str, entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Append cadence sweep entries for `day` (newest 50, reset on day change)."""
    if not entries:
        return None
    doc = read_record()
    sweeps = doc["sweeps"]
    existing = sweeps["entries"] if sweeps.get("day") == day else []
    merged = [*existing, *entries][-SWEEPS_CAP:]
    updated = {
        "schema": SCHEMA,
        "last": doc["last"],
        "history": doc["history"],
        "sweeps": {"day": day, "entries": merged},
    }
    path = record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_write_json(updated, path)
    return updated
