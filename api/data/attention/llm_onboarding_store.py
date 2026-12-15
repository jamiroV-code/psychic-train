"""Proposal store for LLM narrative onboarding (FR-7, FR-10, FR-16, AC-17). Single writer: the narrative bot.

One JSON record per proposal under `<llm root>/state/proposals/<id>.json`, written atomically (UTF-8). Every state
change is checked against TRANSITIONS, appended to the record's history and to the onboarding daily log with time,
actor, reason, provider, model, prompt version and evidence hash. No chat id, user id, token or key is ever stored.
"""
from __future__ import annotations

import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import onboarding_store

KINDS = ("coin", "pair", "definition", "narrative-keyword", "dex-contracts", "channel-list", "feed-list")
STATES = ("proposed", "invalid", "held", "needs_naming", "sent", "picking", "approved", "rejected", "expired",
          "recorded_shadow", "applied", "failed", "requeued")
TRANSITIONS = {
    "proposed": {"invalid", "sent", "expired"},
    "held": {"proposed", "requeued"},
    "needs_naming": {"proposed", "requeued"},
    "sent": {"approved", "picking", "rejected", "expired"},
    "picking": {"picking", "sent", "approved", "rejected", "expired"},
    "approved": {"recorded_shadow", "applied", "failed"},
    "failed": {"requeued"},
    "rejected": {"requeued"},
    "expired": {"requeued"},
}
TERMINAL = {"invalid", "rejected", "expired", "needs_naming", "applied", "recorded_shadow", "failed", "requeued"}
# FR-1: a coin with a proposal in one of these states gets no new proposal.
BLOCKING = {"proposed", "held", "sent", "picking", "approved", "rejected", "applied", "recorded_shadow",
            "needs_naming", "failed"}
OPEN = {"proposed", "held", "sent", "picking", "approved"}
ID_RE = re.compile(r"[0-9a-f]{10}")
MAX_RECORD_BYTES = 400_000


class TransitionError(ValueError):
    pass


def now_iso(now: datetime) -> str:
    return now.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso(value) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def proposals_dir() -> Path:
    return ov.state_dir() / "proposals"


def _path(pid: str) -> Path:
    if not ID_RE.fullmatch(pid or ""):
        raise ValueError("llm store: bad proposal id")
    return proposals_dir() / f"{pid}.json"


def new_id() -> str:
    return secrets.token_hex(5)


def new_nonce() -> str:
    return secrets.token_hex(2)


def save(rec: dict) -> None:
    data = json.dumps(rec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(data) > MAX_RECORD_BYTES:
        raise ValueError("llm store: record over the size cap")
    ov._write_bytes(data, _path(rec["id"]))


def load(pid: str) -> dict | None:
    try:
        doc = json.loads(_path(pid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and doc.get("id") == pid else None


def all_records() -> list[dict]:
    d = proposals_dir()
    out = []
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        rec = load(p.stem) if ID_RE.fullmatch(p.stem) else None
        if rec:
            out.append(rec)
    return sorted(out, key=lambda r: r["history"][0]["at"] if r.get("history") else "")


def subject(rec: dict) -> str:
    return rec.get("symbol") or rec.get("narrative_id") or rec.get("history_narrative_id") or rec.get("batch_id") or ""


def records_for(kind: str, key: str) -> list[dict]:
    return [r for r in all_records() if r["kind"] == kind and subject(r) == key]


def open_for(kind: str, key: str) -> dict | None:
    return next((r for r in records_for(kind, key) if r["state"] in OPEN), None)


def _log(rec: dict, entry: dict, now: datetime) -> None:
    onboarding_store.append_log(now.astimezone(timezone.utc).date().isoformat(), [{
        "source": "llm-onboarding", "proposal": rec["id"], "kind": rec["kind"], "subject": subject(rec),
        "state": entry["state"], "actor": entry["actor"], "reason": entry["reason"], "provider": rec.get("provider"),
        "model": rec.get("model"), "prompt_version": rec.get("prompt_version"),
        "evidence_sha256": rec.get("evidence_sha256")}])


def create(kind: str, key: str, *, now: datetime, mode: str, reason: str = "eligible", **fields) -> dict:
    if kind not in KINDS:
        raise ValueError("llm store: unknown kind")
    rec = {"id": new_id(), "kind": kind, "state": "proposed", "mode_at_send": mode, "provider": None, "model": None,
           "prompt_version": None, "evidence_pack": None, "evidence_sha256": None, "raw_answer_sha256": None,
           "proposal": None, "validation": None, "telegram": {"message_id": None, "nonce": new_nonce(),
                                                               "deliver_after": None},
           "decision": None, "picking": None, "apply": None, "expires_at": None, "held_since": None,
           "redraft_count": 0, "history": []}
    rec[
        "symbol" if kind in ("coin", "pair")
        else "narrative_id" if kind == "definition"
        else "batch_id" if kind in ("dex-contracts", "channel-list", "feed-list")
        else "history_narrative_id"
    ] = key
    rec.update(fields)
    entry = {"state": "proposed", "at": now_iso(now), "actor": "system", "reason": reason}
    rec["history"].append(entry)
    save(rec)
    _log(rec, entry, now)
    return rec


def transition(rec: dict, to: str, *, actor: str, reason: str, now: datetime, **fields) -> dict:
    """Move `rec` to `to` (checked), merge `fields`, append history, save atomically, log. Returns the record."""
    if to not in TRANSITIONS.get(rec["state"], set()):
        raise TransitionError(f"llm store: {rec['state']} -> {to} not allowed")
    rec.update(fields)
    rec["state"] = to
    entry = {"state": to, "at": now_iso(now), "actor": actor, "reason": reason}
    rec["history"].append(entry)
    save(rec)
    _log(rec, entry, now)
    return rec


def update(rec: dict, **fields) -> dict:
    """Change fields without a state change (picker selection, nonce, message id)."""
    rec.update(fields)
    save(rec)
    return rec


def expires_at(now: datetime, days: int) -> str:
    return now_iso(now + timedelta(days=days))


# --- operator state: pause flag ----------------------------------------------------------------------------------

def _flag_path() -> Path:
    return ov.state_dir() / "pause.json"


def paused() -> bool:
    try:
        return bool(json.loads(_flag_path().read_text(encoding="utf-8")).get("paused"))
    except (OSError, ValueError, AttributeError):
        return False


def set_paused(value: bool, now: datetime) -> None:
    ov._write_bytes(json.dumps({"paused": bool(value), "at": now_iso(now)}).encode("utf-8"), _flag_path())


def requeue_path() -> Path:
    return ov.state_dir() / "requeue.json"


def requeued() -> dict:
    try:
        doc = json.loads(requeue_path().read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def set_requeued(doc: dict) -> None:
    ov._write_bytes(json.dumps(doc, sort_keys=True).encode("utf-8"), requeue_path())


def close_requeued(rec: dict, now: datetime, actor: str = "owner") -> dict:
    """Move an eligible record to the closed `requeued` state (DP-14, AC-A17)."""
    return transition(rec, "requeued", actor=actor, reason="requeued by owner", now=now)
