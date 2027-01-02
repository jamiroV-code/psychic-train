"""Hardened Telegram escalation and daily Brussels digest (`httpx`, redacted).

Never logs or persists bot tokens, chat IDs, Telegram URLs, or raw exception
strings. All HTTP requests use `httpx.Client(follow_redirects=False)` with
`httpx`/`httpcore` INFO logging suppressed. Cleanly no-ops when
`TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_ID` is unset.
"""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, time as dtime
from typing import Any, Iterable
from zoneinfo import ZoneInfo

import httpx

from api.data.circuit_breaker import CLOSED_ERROR_CODES
from api.data.supervisor_store import SupervisorStore, iso_z, parse_utc, utc_now

logger = logging.getLogger(__name__)

BRUSSELS_TZ = ZoneInfo("Europe/Brussels")
QUIET_START_HOUR = 23
QUIET_END_HOUR = 7
DEFAULT_DIGEST_TIME = dtime(8, 0)
TELEGRAM_API_BASE = "https://api.telegram.org"

_BOT_URL_RE = re.compile(r"https?://api\.telegram\.org\S*", re.IGNORECASE)
_BOT_TOKEN_PATH_RE = re.compile(r"bot[0-9]{4,}:[A-Za-z0-9_-]{8,}")
_WIN_PATH_RE = re.compile(r"[A-Za-z]:[/\\][^\s|\]\)]+")
_POSIX_PATH_RE = re.compile(r"(?:^|(?<=[\s=(]))/(?:Users|home|var|tmp|opt|etc|mnt|srv|root)/[^\s|\]\)]+")
TELEGRAM_MAX_MESSAGE_LEN = 4096

SECRET_ENV_VARS: tuple[str, ...] = (
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "LSE_API_KEY",
    "FRED_API_KEY",
    "PAIR_TRADING_COINGECKO_DEMO_KEY",
    "REDDIT_CLIENT_ID",
    "REDDIT_CLIENT_SECRET",
    "X_BEARER_TOKEN",
    "DUNE_API_KEY",
    "TELEGRAM_OWNER_USER_ID",
    "CLOUDFLARE_AI_TOKEN",
    "CLOUDFLARE_ACCOUNT_ID",
    "GROQ_API_KEY",
)

_NOTIFIER_ERROR_CODES = CLOSED_ERROR_CODES | {"redirect_refused", "not_configured"}


def suppress_httpx_info_logs() -> None:
    """Prevent `httpx`/`httpcore` from emitting full request URLs at INFO level."""
    for name in ("httpx", "httpcore"):
        log = logging.getLogger(name)
        if log.level == logging.NOTSET or log.level < logging.WARNING:
            log.setLevel(logging.WARNING)


def redact_secrets(
    text: str,
    *,
    bot_token: str | None = None,
    chat_id: str | None = None,
) -> str:
    """Strip Telegram bot tokens, configured API secrets, API URLs, chat IDs, and local OS paths."""
    out = str(text)
    literals: list[str] = []
    if bot_token:
        literals.append(bot_token)
    if chat_id:
        literals.append(chat_id)
    for var in SECRET_ENV_VARS:
        val = os.environ.get(var)
        if isinstance(val, str):
            stripped = val.strip()
            if len(stripped) >= 3:
                literals.append(stripped)
    for secret in sorted(set(literals), key=len, reverse=True):
        out = out.replace(secret, "[REDACTED]")
    out = _BOT_URL_RE.sub("[REDACTED_URL]", out)
    out = _BOT_TOKEN_PATH_RE.sub("bot[REDACTED]", out)
    out = _WIN_PATH_RE.sub("[PATH]", out)
    out = _POSIX_PATH_RE.sub("[PATH]", out)
    return out


def is_quiet_hours_brussels(now_utc: datetime | None = None) -> bool:
    """True between 23:00 and 07:00 Europe/Brussels (DST-safe)."""
    local = utc_now(now_utc).astimezone(BRUSSELS_TZ)
    return local.hour >= QUIET_START_HOUR or local.hour < QUIET_END_HOUR


def brussels_date_str(now_utc: datetime | None = None) -> str:
    return utc_now(now_utc).astimezone(BRUSSELS_TZ).date().isoformat()


def _safe_reason_code(value: str | None) -> str:
    if not value:
        return "unknown_error"
    cleaned = re.sub(r"[^a-z0-9_:-]+", "_", str(value).strip().lower()).strip("_")
    return cleaned[:64] or "unknown_error"


class TelegramNotifier:
    """State-backed Telegram escalation + daily Europe/Brussels health digest."""

    def __init__(
        self,
        store: SupervisorStore,
        *,
        bot_token: str | None = None,
        chat_id: str | None = None,
        transport: httpx.BaseTransport | None = None,
        hysteresis_threshold: int = 2,
        timeout_seconds: float = 10.0,
    ) -> None:
        self.store = store
        self._explicit_token = bot_token
        self._explicit_chat_id = chat_id
        self._transport = transport
        self.hysteresis_threshold = max(1, int(hysteresis_threshold))
        self.timeout_seconds = float(timeout_seconds)
        suppress_httpx_info_logs()

    def _credentials(self) -> tuple[str | None, str | None]:
        token = self._explicit_token if self._explicit_token is not None else os.environ.get("TELEGRAM_BOT_TOKEN")
        chat_id = self._explicit_chat_id if self._explicit_chat_id is not None else os.environ.get("TELEGRAM_CHAT_ID")
        token_clean = token.strip() if isinstance(token, str) and token.strip() else None
        chat_clean = chat_id.strip() if isinstance(chat_id, str) and chat_id.strip() else None
        return token_clean, chat_clean

    @property
    def configured(self) -> bool:
        token, chat_id = self._credentials()
        return bool(token and chat_id)

    def send_text(self, message: str) -> dict[str, Any]:
        """Send one message via Telegram Bot API without redirects or secret leaks."""
        suppress_httpx_info_logs()
        token, chat_id = self._credentials()
        if not token or not chat_id:
            return {"sent": False, "error_code": "not_configured"}

        safe_msg = redact_secrets(message, bot_token=token, chat_id=chat_id)
        if len(safe_msg) >= TELEGRAM_MAX_MESSAGE_LEN:
            suffix = "... (truncated)"
            limit = TELEGRAM_MAX_MESSAGE_LEN - 1 - len(suffix)
            safe_msg = safe_msg[: max(0, limit)] + suffix
        url = f"{TELEGRAM_API_BASE}/bot{token}/sendMessage"
        client_kwargs: dict[str, Any] = {
            "follow_redirects": False,
            "timeout": self.timeout_seconds,
        }
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        try:
            with httpx.Client(**client_kwargs) as client:
                resp = client.post(url, json={"chat_id": chat_id, "text": safe_msg})
        except httpx.TimeoutException:
            logger.warning("telegram send failed: timeout")
            return {"sent": False, "error_code": "timeout"}
        except httpx.HTTPError:
            logger.warning("telegram send failed: network_error")
            return {"sent": False, "error_code": "network_error"}
        except Exception as exc:
            logger.warning("telegram send failed: %s", type(exc).__name__)
            return {"sent": False, "error_code": "unknown_error"}

        if 300 <= resp.status_code < 400:
            logger.warning("telegram send refused redirect: status=%s", resp.status_code)
            return {"sent": False, "error_code": "redirect_refused"}
        if resp.status_code == 429:
            logger.warning("telegram send failed: rate_limited")
            return {"sent": False, "error_code": "rate_limited"}
        if 400 <= resp.status_code < 500:
            logger.warning("telegram send failed: http_4xx")
            return {"sent": False, "error_code": "http_4xx"}
        if resp.status_code >= 500:
            logger.warning("telegram send failed: http_5xx")
            return {"sent": False, "error_code": "http_5xx"}
        if resp.status_code != 200:
            return {"sent": False, "error_code": "unknown_error"}
        return {"sent": True, "error_code": None}

    def _get_alert_row(self, alert_key: str) -> dict[str, Any] | None:
        with self.store.read_conn() as conn:
            row = conn.execute("SELECT * FROM alert_state WHERE alert_key = ?", (alert_key,)).fetchone()
            return dict(row) if row is not None else None

    def _upsert_alert_row(
        self,
        *,
        alert_key: str,
        severity: str,
        state: str,
        first_seen_utc: str,
        last_sent_utc: str | None,
        occurrence_count: int,
        resolved_utc: str | None,
        payload: dict[str, Any],
    ) -> None:
        token, chat_id = self._credentials()
        payload_json = redact_secrets(
            json.dumps(payload, sort_keys=True, separators=(",", ":")),
            bot_token=token,
            chat_id=chat_id,
        )
        with self.store.write_tx() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO alert_state (
                  alert_key, severity, state, first_seen_utc, last_sent_utc,
                  occurrence_count, resolved_utc, last_payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    alert_key,
                    severity,
                    state,
                    first_seen_utc,
                    last_sent_utc,
                    int(occurrence_count),
                    resolved_utc,
                    payload_json,
                ),
            )

    def record_fault(
        self,
        alert_key: str,
        *,
        severity: str = "warning",
        reason: str = "unknown_error",
        dataset_id: str | None = None,
        action_required: str | None = None,
        immediate: bool = False,
        now_utc: datetime | None = None,
        repeat_after_seconds: float | None = None,
    ) -> dict[str, Any]:
        """Track a fault with hysteresis, dedup, quiet hours, and redacted persistence.

        `repeat_after_seconds`: an active, already-sent fault is sent again once its last send is
        at least this old (a reminder, so one lost message cannot hide a persistent failure).
        """
        if severity not in ("urgent", "warning"):
            raise ValueError(f"Invalid alert severity: {severity!r}")
        now = utc_now(now_utc)
        now_str = iso_z(now)
        safe_reason = _safe_reason_code(reason)
        existing = self._get_alert_row(alert_key)

        if existing is None or existing["state"] == "inactive":
            first_seen = now_str
            count = 1
            prev_state = "inactive"
            prev_last_sent = None
            prev_severity = severity
        else:
            first_seen = existing["first_seen_utc"]
            count = int(existing["occurrence_count"]) + 1
            prev_state = existing["state"]
            prev_last_sent = existing["last_sent_utc"]
            prev_severity = str(existing.get("severity") or severity)

        payload: dict[str, Any] = {
            "alert_key": alert_key,
            "severity": severity,
            "reason": safe_reason,
            "dataset_id": dataset_id,
            "action_required": action_required,
        }

        if prev_state == "active":
            should_dedupe = (
                prev_last_sent is not None
                and not (severity == "urgent" and prev_severity == "warning")
            )
            if should_dedupe and repeat_after_seconds is not None:
                last_sent_at = parse_utc(prev_last_sent)
                if last_sent_at is not None and (now - last_sent_at).total_seconds() >= repeat_after_seconds:
                    should_dedupe = False
            if should_dedupe:
                self._upsert_alert_row(
                    alert_key=alert_key,
                    severity=severity,
                    state="active",
                    first_seen_utc=first_seen,
                    last_sent_utc=prev_last_sent,
                    occurrence_count=count,
                    resolved_utc=None,
                    payload=payload,
                )
                return {"action": "deduped", "sent": False}

        if prev_state != "active" and not immediate and count < self.hysteresis_threshold:
            self._upsert_alert_row(
                alert_key=alert_key,
                severity=severity,
                state="pending_hysteresis",
                first_seen_utc=first_seen,
                last_sent_utc=None,
                occurrence_count=count,
                resolved_utc=None,
                payload=payload,
            )
            return {"action": "pending_hysteresis", "sent": False}

        if severity == "warning" and is_quiet_hours_brussels(now):
            self._upsert_alert_row(
                alert_key=alert_key,
                severity=severity,
                state="suppressed_quiet_hours",
                first_seen_utc=first_seen,
                last_sent_utc=prev_last_sent,
                occurrence_count=count,
                resolved_utc=None,
                payload=payload,
            )
            if prev_state != "suppressed_quiet_hours":
                self._record_notifier_event(
                    "alert_suppressed_quiet_hours",
                    dataset_id=dataset_id,
                    status=severity,
                    reason=safe_reason,
                    detail=f"alert_key={alert_key}",
                    now_utc=now,
                )
            return {"action": "suppressed_quiet_hours", "sent": False}

        lines = [f"[{severity.upper()}] {alert_key}", f"reason={safe_reason}"]
        if dataset_id:
            lines.append(f"dataset={dataset_id}")
        if action_required:
            lines.append(f"action_required={action_required}")
        send_res = self.send_text(" | ".join(lines))
        if not send_res["sent"]:
            payload["send_error_code"] = (
                send_res["error_code"]
                if send_res.get("error_code") in _NOTIFIER_ERROR_CODES
                else "unknown_error"
            )
        last_sent = now_str if send_res["sent"] else prev_last_sent
        self._upsert_alert_row(
            alert_key=alert_key,
            severity=severity,
            state="active",
            first_seen_utc=first_seen,
            last_sent_utc=last_sent,
            occurrence_count=count,
            resolved_utc=None,
            payload=payload,
        )
        if send_res["sent"]:
            self._record_notifier_event(
                "alert_sent",
                dataset_id=dataset_id,
                status=severity,
                reason=safe_reason,
                detail=f"alert_key={alert_key}",
                now_utc=now,
            )
        elif send_res.get("error_code") != "not_configured":
            self._record_notifier_event(
                "alert_send_failed",
                dataset_id=dataset_id,
                status=severity,
                reason=str(send_res.get("error_code") or "unknown_error"),
                detail=f"alert_key={alert_key}",
                now_utc=now,
            )
        return {"action": "sent" if send_res["sent"] else "active_unsent", **send_res}

    def _record_notifier_event(
        self,
        event_type: str,
        *,
        dataset_id: str | None = None,
        status: str | None = None,
        reason: str | None = None,
        detail: str | None = None,
        now_utc: datetime | None = None,
    ) -> None:
        if not hasattr(self.store, "record_event"):
            return
        try:
            self.store.record_event(
                event_type,
                dataset_id=dataset_id,
                status=status,
                reason=reason,
                detail=detail,
                now_utc=now_utc,
            )
        except Exception:
            pass

    def flush_quiet_hours(self, now_utc: datetime | None = None) -> dict[str, Any]:
        """Replay warnings suppressed during Brussels quiet hours once quiet hours end."""
        now = utc_now(now_utc)
        if is_quiet_hours_brussels(now):
            return {"flushed": 0, "sent": 0, "reason": "quiet_hours"}

        with self.store.read_conn() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM alert_state WHERE state = 'suppressed_quiet_hours' "
                    "ORDER BY first_seen_utc ASC, alert_key ASC"
                ).fetchall()
            ]
        if not rows:
            return {"flushed": 0, "sent": 0}

        now_str = iso_z(now)
        sent_count = 0
        for row in rows:
            alert_key = str(row["alert_key"])
            severity = str(row.get("severity") or "warning")
            try:
                payload = json.loads(row["last_payload_json"])
                if not isinstance(payload, dict):
                    payload = {}
            except Exception:
                payload = {}
            safe_reason = _safe_reason_code(payload.get("reason"))
            dataset_id = payload.get("dataset_id")
            action_required = payload.get("action_required")

            self._record_notifier_event(
                "alert_requeued",
                dataset_id=dataset_id,
                status=severity,
                reason=safe_reason,
                detail=f"alert_key={alert_key}",
                now_utc=now,
            )
            lines = [f"[{severity.upper()}] {alert_key}", f"reason={safe_reason}"]
            if dataset_id:
                lines.append(f"dataset={dataset_id}")
            if action_required:
                lines.append(f"action_required={action_required}")
            send_res = self.send_text(" | ".join(lines))
            if send_res["sent"]:
                sent_count += 1
                payload.pop("send_error_code", None)
                self._record_notifier_event(
                    "alert_sent",
                    dataset_id=dataset_id,
                    status=severity,
                    reason=safe_reason,
                    detail=f"alert_key={alert_key}",
                    now_utc=now,
                )
            else:
                payload["send_error_code"] = (
                    send_res["error_code"]
                    if send_res.get("error_code") in _NOTIFIER_ERROR_CODES
                    else "unknown_error"
                )
                if send_res.get("error_code") != "not_configured":
                    self._record_notifier_event(
                        "alert_send_failed",
                        dataset_id=dataset_id,
                        status=severity,
                        reason=str(send_res.get("error_code") or "unknown_error"),
                        detail=f"alert_key={alert_key}",
                        now_utc=now,
                    )
            last_sent = now_str if send_res["sent"] else row.get("last_sent_utc")
            self._upsert_alert_row(
                alert_key=alert_key,
                severity=severity,
                state="active",
                first_seen_utc=str(row["first_seen_utc"]),
                last_sent_utc=last_sent,
                occurrence_count=int(row["occurrence_count"]),
                resolved_utc=None,
                payload=payload,
            )
        return {"flushed": len(rows), "sent": sent_count}

    def resolve_alert(
        self,
        alert_key: str,
        *,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        """Clear an alert and emit at most one recovery notice if an alert was sent."""
        existing = self._get_alert_row(alert_key)
        if existing is None or existing["state"] == "inactive":
            return {"action": "noop", "sent": False}

        now = utc_now(now_utc)
        now_str = iso_z(now)
        was_sent = existing["state"] == "active" and existing["last_sent_utc"] is not None
        try:
            payload = json.loads(existing["last_payload_json"])
            if not isinstance(payload, dict):
                payload = {}
        except (ValueError, TypeError):
            payload = {}

        send_res: dict[str, Any] = {"sent": False, "error_code": None}
        # What was not worth waking anybody for is not worth it either when it is over.
        if was_sent and not (existing["severity"] == "warning" and is_quiet_hours_brussels(now)):
            send_res = self.send_text(f"[RECOVERED] {alert_key} resolved at {now_str}")
            if send_res["sent"]:
                self._record_notifier_event(
                    "alert_recovered",
                    dataset_id=payload.get("dataset_id"),
                    status="resolved",
                    reason=payload.get("reason"),
                    detail=f"alert_key={alert_key}",
                    now_utc=now,
                )
            else:
                payload["recovery_error_code"] = (
                    send_res["error_code"]
                    if send_res.get("error_code") in _NOTIFIER_ERROR_CODES
                    else "unknown_error"
                )
                if send_res.get("error_code") != "not_configured":
                    self._record_notifier_event(
                        "alert_send_failed",
                        dataset_id=payload.get("dataset_id"),
                        status="recovery",
                        reason=str(send_res.get("error_code") or "unknown_error"),
                        detail=f"alert_key={alert_key}",
                        now_utc=now,
                    )

        self._upsert_alert_row(
            alert_key=alert_key,
            severity=existing["severity"],
            state="inactive",
            first_seen_utc=existing["first_seen_utc"],
            last_sent_utc=existing["last_sent_utc"],
            occurrence_count=int(existing["occurrence_count"]),
            resolved_utc=now_str,
            payload=payload,
        )
        return {
            "action": "recovered" if was_sent else "cleared_silently",
            **send_res,
        }

    def record_toggle_notice(
        self,
        system_id: str,
        *,
        enabled: bool,
        reason: str | None = None,
        affected_cascades: Iterable[str] = (),
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        """Emit a deduped `[PAUSED]` or `[RESUMED]` audit notice for creator toggles."""
        from api.data.dataset_registry import get_system_state, resolve_system_states

        now = utc_now(now_utc)
        now_str = iso_z(now)
        states = resolve_system_states()
        sys_st = get_system_state(system_id, states)
        canon_id = sys_st.system_id if sys_st is not None else system_id
        display_name = sys_st.display_name if sys_st is not None else system_id
        token, chat_id = self._credentials()
        safe_reason = redact_secrets(
            str(reason or (sys_st.reason if sys_st is not None else "") or ("resumed by creator" if enabled else "turned off by creator")),
            bot_token=token,
            chat_id=chat_id,
        )
        cascade_ids = sorted(
            {
                s.display_name
                for s in states.values()
                if s.state == "turned_off_cascade" and s.root_system_id == canon_id
            }
            | {str(c) for c in affected_cascades if c}
        )

        alert_key = f"toggle:{canon_id}"
        existing = self._get_alert_row(alert_key)
        payload = {
            "system_id": canon_id,
            "enabled": bool(enabled),
            "reason": safe_reason,
            "affected_cascades": cascade_ids,
        }
        if existing is not None:
            try:
                prev_payload = json.loads(existing["last_payload_json"])
            except Exception:
                prev_payload = {}
            if (
                prev_payload.get("enabled") == payload["enabled"]
                and prev_payload.get("reason") == payload["reason"]
                and prev_payload.get("affected_cascades") == payload["affected_cascades"]
            ):
                return {"action": "deduped", "sent": False}

        tag = "[RESUMED]" if enabled else "[PAUSED]"
        parts = [f"{tag} {display_name} ({canon_id})", f"reason={safe_reason}"]
        if cascade_ids:
            parts.append(f"cascades={', '.join(cascade_ids)}")
        msg = redact_secrets(" | ".join(parts), bot_token=token, chat_id=chat_id)
        send_res = self.send_text(msg)
        if not send_res["sent"]:
            payload["send_error_code"] = (
                send_res["error_code"]
                if send_res.get("error_code") in _NOTIFIER_ERROR_CODES
                else "unknown_error"
            )
        first_seen = existing["first_seen_utc"] if existing is not None else now_str
        count = (int(existing["occurrence_count"]) + 1) if existing is not None else 1
        last_sent = now_str if send_res["sent"] else (existing["last_sent_utc"] if existing else None)
        self._upsert_alert_row(
            alert_key=alert_key,
            severity="warning",
            state="inactive" if enabled else "active",
            first_seen_utc=first_seen,
            last_sent_utc=last_sent,
            occurrence_count=count,
            resolved_utc=now_str if enabled else None,
            payload=payload,
        )
        return {"action": "sent" if send_res["sent"] else "unsent", **send_res}

    def build_digest_message(self, *, now_utc: datetime | None = None) -> str:
        """Build a plain-English grouped Brussels morning health digest (< 4096 chars, redacted)."""
        from api.data.dataset_registry import resolve_system_states

        now = utc_now(now_utc)
        local_date = brussels_date_str(now)
        datasets = self.store.list_dataset_states()
        ds_by_id = {str(d["dataset_id"]): d for d in datasets}
        breakers = self.store.list_circuit_breakers() if hasattr(self.store, "list_circuit_breakers") else self._list_breakers()
        budgets = self.store.list_budgets()
        sys_states = resolve_system_states()
        token, chat_id = self._credentials()

        counts = {
            "current": 0,
            "warning": 0,
            "unavailable": 0,
            "bootstrapping": 0,
            "turned_off": 0,
        }
        healed_24h = 0
        actions: list[str] = []
        degraded_lines: list[str] = []

        # Group active systems by report_group; expand turned-off systems separately.
        running_groups: dict[str, tuple[list[str], set[str]]] = {}
        turned_off: dict[str, list[str]] = {}                     # why and where -> names: one line for the same reason

        for sys_id, sys_st in sys_states.items():
            row = ds_by_id.get(sys_id)
            if not sys_st.enabled:
                counts["turned_off"] += 1
                sections = ", ".join(sys_st.serves_sections) if sys_st.serves_sections else "background"
                reason_txt = redact_secrets(sys_st.reason or "turned off by creator", bot_token=token, chat_id=chat_id)
                turned_off.setdefault(f"{reason_txt} [{sections}]", []).append(sys_st.display_name)
                continue

            names, secs = running_groups.setdefault(sys_st.report_group, ([], set()))
            names.append(sys_st.display_name)
            secs.update(sys_st.serves_sections)

            if sys_st.kind == "dataset" and row is not None:
                st = str(row.get("status") or "bootstrapping")
                if st in ("turned_off_manual", "turned_off_cascade"):
                    continue
                counts[st] = counts.get(st, 0) + 1
                healed_24h += int(row.get("auto_healed_count_24h") or 0)
                if row.get("action_required"):
                    actions.append(f"{sys_id}:{row['action_required']}")
                if st in ("warning", "unavailable"):
                    rsn = redact_secrets(str(row.get("reason") or st), bot_token=token, chat_id=chat_id)
                    secs_str = ", ".join(sys_st.serves_sections) if sys_st.serves_sections else "background"
                    degraded_lines.append(f"• {sys_st.display_name} ({st}): {rsn} [{secs_str}]")

        # Include any non-registry dataset rows stored in tests.
        for ds_id, row in ds_by_id.items():
            if ds_id in sys_states:
                continue
            st = str(row.get("status") or "bootstrapping")
            counts[st] = counts.get(st, 0) + 1
            healed_24h += int(row.get("auto_healed_count_24h") or 0)
            if row.get("action_required"):
                actions.append(f"{ds_id}:{row['action_required']}")
            if st in ("warning", "unavailable"):
                rsn = redact_secrets(str(row.get("reason") or st), bot_token=token, chat_id=chat_id)
                degraded_lines.append(f"• {ds_id} ({st}): {rsn}")

        open_breakers = [
            f"{b['provider']}({b['state']})"
            for b in breakers
            if b["state"] != "closed"
        ]
        def _narrative_stuck_line() -> str | None:
            try:
                from api.data.attention import llm_onboarding_record as rec_mod

                doc = rec_mod.read_record()
                last = doc.get("last") if isinstance(doc, dict) else None
                if not isinstance(last, dict) or last.get("day") != local_date:
                    return None
                if int((last.get("counts") or {}).get("created") or 0) != 0:
                    return None
                skip_counts = last.get("skip_counts") or {}
                if not isinstance(skip_counts, dict):
                    return None
                stuck = {k: int(v) for k, v in skip_counts.items() if k in rec_mod.STUCK_KEYS and int(v) > 0}
                if not stuck:
                    return None
                total = sum(stuck.values())
                top_reason = sorted(stuck.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
                return f"Narrative onboarding: {total} stuck (top: {top_reason})"
            except Exception:  # noqa: BLE001 - digest never fails if narrative record is unavailable
                return None

        stuck_line = _narrative_stuck_line()

        def _gate_line() -> str | None:
            try:
                from api.data.attention import llm_onboarding_gates as gates_mod

                return gates_mod.weekly_gate_line(now)
            except Exception:  # noqa: BLE001 - digest never fails if gate module is unavailable
                return None

        def _exit_line() -> tuple[str | None, str | None]:
            try:
                from api.data.attention import llm_onboarding_gates as gates_mod

                return gates_mod.exit_line(now)
            except Exception:  # noqa: BLE001 - digest never fails if gate module is unavailable
                return None, None

        def _backup_line() -> str | None:
            try:
                from api.data import backup_age

                return backup_age.line(now)
            except Exception:  # noqa: BLE001 - digest never fails on the note about the backup
                return "⚠️ Backup: its age could not be read."

        def _ledger_line() -> str | None:
            try:
                from api.data import experiments_queue

                return experiments_queue.ledger_line()
            except Exception:  # noqa: BLE001 - digest never fails on the note about the ledger
                return "⚠️ Ledger of the tests: it could not be read."

        backup_line, ledger_line = _backup_line(), _ledger_line()
        gate_line = _gate_line()
        exit_line_txt, self._last_digest_exit_day = _exit_line()
        self._last_digest_exit_line = exit_line_txt

        def _assemble_digest(*, include_idle_pt: bool) -> str:
            budget_parts = [
                f"{b['budget_key']}:{b['used_units']}/{b['max_units']}@{b['unlock_at_utc']}"
                for b in budgets
                if not str(b["budget_key"]).startswith("retry:")
                and (
                    include_idle_pt
                    or not (str(b["budget_key"]).startswith("pt:") and int(b.get("used_units") or 0) == 0)
                )
            ]

            lines = [
                f"Daily Freshness Digest ({local_date} Europe/Brussels)",
                f"Datasets: current={counts['current']} warning={counts['warning']} unavailable={counts['unavailable']} bootstrapping={counts['bootstrapping']} paused={counts['turned_off']}",
                *(line for line in (backup_line, ledger_line) if line),   # high up: a long message is cut off at its end
                "",
                "RUNNING:",
            ]
            for group, (names, secs) in running_groups.items():
                sec_str = ", ".join(sorted(secs)) if secs else "background"
                lines.append(f"• {group}: {', '.join(names)} [{sec_str}]")

            lines.append("")
            lines.append("TURNED OFF BY CREATOR:")
            if turned_off:
                lines.extend(f"• {', '.join(names)} — {why}" for why, names in turned_off.items())
            else:
                lines.append("• none")

            if degraded_lines:
                lines.append("")
                lines.append("DEGRADED / UNAVAILABLE:")
                lines.extend(degraded_lines)

            lines.extend([
                "",
                f"Auto-healed 24h: {healed_24h}",
                f"Breakers: {', '.join(open_breakers) if open_breakers else 'none'}",
                f"Quotas: {', '.join(budget_parts) if budget_parts else 'none'}",
                f"Action required: {', '.join(actions) if actions else 'none'}",
            ])
            if stuck_line:
                lines.append(stuck_line)
            if gate_line:
                lines.append(gate_line)
            if exit_line_txt:
                lines.append(exit_line_txt)
            return redact_secrets("\n".join(lines), bot_token=token, chat_id=chat_id)

        text = _assemble_digest(include_idle_pt=True)
        if len(text) >= TELEGRAM_MAX_MESSAGE_LEN:
            text = _assemble_digest(include_idle_pt=False)
        if len(text) >= TELEGRAM_MAX_MESSAGE_LEN:
            suffix = "\n... (truncated)"
            text = text[: TELEGRAM_MAX_MESSAGE_LEN - len(suffix) - 1] + suffix
        return text

    def _list_breakers(self) -> list[dict[str, Any]]:
        with self.store.read_conn() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM circuit_breakers ORDER BY provider").fetchall()]

    def maybe_send_daily_digest(
        self,
        *,
        now_utc: datetime | None = None,
        digest_time_brussels: dtime = DEFAULT_DIGEST_TIME,
        worker_name: str = "freshness-supervisor",
    ) -> dict[str, Any]:
        """Send once per Europe/Brussels calendar day at/after `digest_time_brussels`."""
        now = utc_now(now_utc)
        if not is_quiet_hours_brussels(now):
            self.flush_quiet_hours(now_utc=now)
        local_dt = now.astimezone(BRUSSELS_TZ)
        today_brussels = local_dt.date().isoformat()
        if local_dt.time() < digest_time_brussels:
            return {"sent": False, "reason": "before_digest_window"}

        hb = self.store.get_heartbeat(worker_name)
        if hb is not None and hb.get("last_digest_date_brussels") == today_brussels:
            return {"sent": False, "reason": "already_sent_today"}

        if not self.configured:
            return {"sent": False, "reason": "not_configured"}

        self._last_digest_exit_day: str | None = None
        self._last_digest_exit_line: str | None = None
        msg = self.build_digest_message(now_utc=now)
        res = self.send_text(msg)
        if not res["sent"]:
            return res

        if self._last_digest_exit_day and self._last_digest_exit_line and self._last_digest_exit_line in msg:
            try:
                from api.data.attention import llm_onboarding_gates as gates_mod

                gates_mod.mark_exit_announced(self._last_digest_exit_day)
            except Exception:  # noqa: BLE001 - cursor update never fails digest delivery
                pass

        with self.store.write_tx() as conn:
            row = conn.execute(
                "SELECT worker_name FROM supervisor_heartbeat WHERE worker_name = ?",
                (worker_name,),
            ).fetchone()
            if row is None:
                now_str = iso_z(now)
                conn.execute(
                    "INSERT INTO supervisor_heartbeat "
                    "(worker_name, pid, started_at_utc, last_tick_utc, last_tick_mono, "
                    "bootstrapping, active_jobs_json, revision, last_digest_date_brussels) "
                    "VALUES (?, ?, ?, ?, ?, 0, '[]', 1, ?)",
                    (worker_name, os.getpid(), now_str, now_str, 0.0, today_brussels),
                )
            else:
                conn.execute(
                    "UPDATE supervisor_heartbeat SET last_digest_date_brussels = ? WHERE worker_name = ?",
                    (today_brussels, worker_name),
                )
        return {"sent": True, "digest_date_brussels": today_brussels}


# --- Two-way Bot API transport (LLM narrative onboarding, FR-8/FR-9; invariant 5 keeps the host here) ---------


class PollConflict(Exception):
    """HTTP 409 on getUpdates: another poller took over (PR-3: the NEWER poller wins, the running one gets 409)."""


class TelegramApiError(Exception):
    """A Bot API call failed; `code` is a fixed token (never a URL, token or response text)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class TelegramBotApi:
    """Minimal sync Bot API client: long-poll updates, send/edit messages with inline keyboards, answer callbacks.
    Redirects off, httpx INFO logs suppressed, errors carry fixed codes only."""

    def __init__(self, token: str, *, transport: httpx.BaseTransport | None = None, timeout_seconds: float = 15.0):
        if not isinstance(token, str) or not token.strip():
            raise ValueError("telegram bot api: token required")
        self._token = token.strip()
        self._transport = transport
        self.timeout_seconds = float(timeout_seconds)
        suppress_httpx_info_logs()

    def _call(self, method: str, payload: dict[str, Any], *, timeout: float | None = None) -> Any:
        kw: dict[str, Any] = {"follow_redirects": False, "timeout": timeout or self.timeout_seconds}
        if self._transport is not None:
            kw["transport"] = self._transport
        url = f"{TELEGRAM_API_BASE}/bot{self._token}/{method}"
        try:
            with httpx.Client(**kw) as client:
                resp = client.post(url, json=payload)
        except httpx.TimeoutException:
            raise TelegramApiError("timeout") from None
        except httpx.HTTPError:
            raise TelegramApiError("network_error") from None
        if resp.status_code == 409:
            raise PollConflict("conflict")
        if resp.status_code == 429:
            raise TelegramApiError("rate_limited")
        if resp.status_code != 200:
            raise TelegramApiError(f"http_{resp.status_code}")
        try:
            body = resp.json()
        except ValueError:
            raise TelegramApiError("bad_json") from None
        if not isinstance(body, dict) or body.get("ok") is not True:
            raise TelegramApiError("not_ok")
        return body.get("result")

    def get_updates(self, offset: int | None, timeout: int = 25) -> list[dict]:
        payload: dict[str, Any] = {"timeout": int(timeout), "allowed_updates": ["callback_query", "message"]}
        if offset is not None:
            payload["offset"] = int(offset)
        result = self._call("getUpdates", payload, timeout=timeout + 10)
        return [u for u in result if isinstance(u, dict)] if isinstance(result, list) else []

    def send_message(self, chat_id: str, text: str, reply_markup: dict | None = None) -> int:
        payload: dict[str, Any] = {"chat_id": chat_id, "text": text[:TELEGRAM_MAX_MESSAGE_LEN],
                                   "disable_web_page_preview": True}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        result = self._call("sendMessage", payload)
        mid = result.get("message_id") if isinstance(result, dict) else None
        if not isinstance(mid, int):
            raise TelegramApiError("no_message_id")
        return mid

    def edit_message_text(self, chat_id: str, message_id: int, text: str, reply_markup: dict | None = None) -> None:
        payload: dict[str, Any] = {"chat_id": chat_id, "message_id": int(message_id),
                                   "text": text[:TELEGRAM_MAX_MESSAGE_LEN], "disable_web_page_preview": True,
                                   "reply_markup": reply_markup or {"inline_keyboard": []}}
        self._call("editMessageText", payload)

    def edit_message_reply_markup(self, chat_id: str, message_id: int, reply_markup: dict | None) -> None:
        self._call("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": int(message_id),
                                              "reply_markup": reply_markup or {"inline_keyboard": []}})

    def answer_callback_query(self, callback_id: str, text: str | None = None, show_alert: bool = False) -> None:
        payload: dict[str, Any] = {"callback_query_id": callback_id, "show_alert": bool(show_alert)}
        if text:
            payload["text"] = text[:200]
        self._call("answerCallbackQuery", payload)
