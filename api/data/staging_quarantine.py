"""Staging payload validation, schema-drift quarantine, first-seen audit, and retention pruning."""
from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence

import pandas as pd

from api.data import cache
from api.data.dataset_registry import DATASET_ID_RE
from api.data.supervisor_store import SupervisorStore, iso_z, parse_utc, utc_now

QUARANTINE_REASONS: frozenset[str] = frozenset({
    "malformed-payload",
    "empty-payload",
    "partial-zero-trap",
    "schema-drift",
    "unit-mismatch",
    # Step R (P13): a challenge page parsed as data; a 10^k unit shift (used once `unit-shift` is enforced).
    "soft-403",
    "unit-shift",
})

SchemaVerdict = Literal["UNCHANGED", "RECONCILE_COMPATIBLE", "SCHEMA_DRIFT", "UNIT_MISMATCH"]

DEFAULT_MAX_PAYLOAD_BYTES = 512 * 1024
DEFAULT_MAX_TOTAL_QUARANTINE_BYTES = 64 * 1024 * 1024
DEFAULT_QUARANTINE_RETENTION_DAYS = 30

# Forward-only archives must never be deleted by bounded-artifact cleanup.
_PROTECTED_FORWARD_ONLY_TREES = ("liqtide", "narrative", "onchain", "perp", "htf")


class StagingValidationError(ValueError):
    """Raised when a staged payload fails validation before promoting to active cache."""

    def __init__(self, reason: str, detail: str = "") -> None:
        self.reason = reason
        self.detail = detail or reason
        super().__init__(f"{reason}: {self.detail}")


@dataclass(frozen=True)
class SchemaDescriptor:
    version: str
    unit: str
    columns: tuple[str, ...]


def _parse_version(version: str) -> tuple[int, ...]:
    parts: list[int] = []
    for piece in str(version).strip().split("."):
        if piece.isdigit():
            parts.append(int(piece))
        else:
            return ()
    return tuple(parts)


def classify_schema_change(
    stored: SchemaDescriptor | None,
    incoming: SchemaDescriptor,
) -> SchemaVerdict:
    """Classify schema/unit evolution into compatible vs quarantine-worthy drift."""
    if stored is None:
        return "UNCHANGED"
    if stored.unit != incoming.unit:
        return "UNIT_MISMATCH"
    if not set(stored.columns).issubset(set(incoming.columns)):
        return "SCHEMA_DRIFT"

    old_ver = _parse_version(stored.version)
    new_ver = _parse_version(incoming.version)
    if old_ver and new_ver:
        if new_ver[0] != old_ver[0]:
            return "SCHEMA_DRIFT"
        if new_ver != old_ver or set(incoming.columns) != set(stored.columns):
            return "RECONCILE_COMPATIBLE"
        return "UNCHANGED"

    if stored.version != incoming.version:
        return "SCHEMA_DRIFT"
    if set(incoming.columns) != set(stored.columns):
        return "RECONCILE_COMPATIBLE"
    return "UNCHANGED"


def validate_staging_frame(
    df: pd.DataFrame | None,
    *,
    numeric_columns: Sequence[str] = (),
    required_factors: Sequence[str] = (),
    min_history_bars: int = 0,
    min_overlap_days: int = 0,
    overlap_days: int | None = None,
    reject_all_zero: bool = False,
) -> None:
    """Validate a candidate DataFrame before promoting it to active cache.

    Rejects empty payloads, NaN/Inf numeric values, partial-zero traps,
    missing required factors, and insufficient history/overlap.
    """
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        raise StagingValidationError("empty-payload", "Candidate frame is empty")

    for factor in required_factors:
        if factor not in df.columns or df[factor].dropna().empty:
            raise StagingValidationError("malformed-payload", f"Missing required factor {factor!r}")

    for partial_col in ("isPartial", "is_partial", "partial"):
        if partial_col in df.columns:
            flags = df[partial_col].fillna(False).astype(bool)
            if bool(flags.any()):
                raise StagingValidationError("partial-zero-trap", f"Partial rows detected in {partial_col}")

    for col in numeric_columns:
        if col not in df.columns:
            raise StagingValidationError("malformed-payload", f"Missing numeric column {col!r}")
        series = df[col]
        for val in series.tolist():
            if val is None or isinstance(val, bool):
                raise StagingValidationError("malformed-payload", f"Invalid numeric value in {col!r}")
            try:
                num = float(val)
            except (TypeError, ValueError) as exc:
                raise StagingValidationError("malformed-payload", f"Non-numeric value in {col!r}") from exc
            if not math.isfinite(num):
                raise StagingValidationError("malformed-payload", f"Non-finite value in {col!r}")
        if reject_all_zero and len(series) > 0 and all(float(v) == 0.0 for v in series.tolist()):
            raise StagingValidationError("partial-zero-trap", f"All-zero series in {col!r}")

    if min_history_bars > 0 and len(df) < min_history_bars:
        raise StagingValidationError(
            "malformed-payload",
            f"History bars {len(df)} below minimum {min_history_bars}",
        )

    if min_overlap_days > 0:
        actual_overlap = len(df) if overlap_days is None else int(overlap_days)
        if actual_overlap < min_overlap_days:
            raise StagingValidationError(
                "malformed-payload",
                f"Overlap days {actual_overlap} below minimum {min_overlap_days}",
            )


def quarantine_payload(
    store: SupervisorStore,
    *,
    dataset_id: str,
    provider: str,
    reason: str,
    payload_bytes: bytes,
    now_utc: datetime | None = None,
    max_payload_bytes: int = DEFAULT_MAX_PAYLOAD_BYTES,
    domain: str = "regime",
    recovery_mode: str = "backfillable",
) -> dict[str, Any]:
    """Quarantine bounded response body bytes under `<data_root>/quarantine/<dataset_id>/<ts>.bin`.

    Stores strictly relative POSIX paths in `quarantine_log` and never stores request
    headers, API keys, or URLs. Marks `dataset_state.action_required = 'inspect-schema-drift'`
    for schema/unit drift reasons.
    """
    if not DATASET_ID_RE.fullmatch(dataset_id):
        raise ValueError(f"Invalid dataset_id {dataset_id!r}")
    if reason not in QUARANTINE_REASONS:
        raise ValueError(f"Invalid quarantine reason {reason!r}")
    if not isinstance(payload_bytes, (bytes, bytearray)):
        raise TypeError("payload_bytes must be bytes")
    if max_payload_bytes <= 0:
        raise ValueError("max_payload_bytes must be positive")

    now = utc_now(now_utc)
    now_str = iso_z(now)
    bounded = bytes(payload_bytes[:max_payload_bytes])
    payload_sha256 = hashlib.sha256(bounded).hexdigest()

    root = cache.data_root()
    stamp = now.strftime("%Y%m%dT%H%M%S%fZ")
    rel_path = f"quarantine/{dataset_id}/{stamp}.bin"
    abs_path = root / rel_path
    # Ensure containment inside data_root()/quarantine/<dataset_id>
    quarantine_base = (root / "quarantine").resolve()
    target_resolved = abs_path.resolve()
    if not target_resolved.is_relative_to(quarantine_base):
        raise ValueError("Quarantine path escaped quarantine directory")

    abs_path.parent.mkdir(parents=True, exist_ok=True)
    # Guarantee unique filename if called multiple times inside the same microsecond
    counter = 0
    while abs_path.exists():
        counter += 1
        rel_path = f"quarantine/{dataset_id}/{stamp}_{counter}.bin"
        abs_path = root / rel_path

    cache._atomic_write_bytes(bounded, abs_path)

    if os.path.isabs(rel_path) or rel_path.startswith("/") or ".." in rel_path or ":" in rel_path:
        raise ValueError(f"quarantine_path must be strictly relative: {rel_path!r}")

    row_id = store.record_quarantine_entry(
        dataset_id=dataset_id,
        provider=provider,
        reason=reason,
        quarantine_path=rel_path,
        payload_sha256=payload_sha256,
        created_at_utc=now_str,
    )

    if reason in ("schema-drift", "unit-mismatch"):
        existing = store.get_dataset_state(dataset_id)
        store.upsert_dataset_state(
            dataset_id=dataset_id,
            domain=existing["domain"] if existing else domain,
            recovery_mode=existing["recovery_mode"] if existing else recovery_mode,
            status="warning" if existing and existing.get("last_success_utc") else "unavailable",
            reason=reason,
            upstream_dataset_id=existing.get("upstream_dataset_id") if existing else None,
            last_success_utc=existing.get("last_success_utc") if existing else None,
            last_attempt_utc=now_str,
            last_bar_utc=existing.get("last_bar_utc") if existing else None,
            next_refresh_utc=existing.get("next_refresh_utc") if existing else None,
            next_attempt_utc=existing.get("next_attempt_utc") if existing else None,
            budget_unlock_utc=existing.get("budget_unlock_utc") if existing else None,
            action_required="inspect-schema-drift",
            auto_healed_count_24h=existing.get("auto_healed_count_24h", 0) if existing else 0,
            consecutive_failures=(existing.get("consecutive_failures", 0) + 1) if existing else 1,
            internal_gaps=existing.get("internal_gaps", []) if existing else [],
            permanent_gaps=existing.get("permanent_gaps", []) if existing else [],
            schema_version=existing.get("schema_version") if existing else None,
            now_utc=now,
        )

    return {
        "id": row_id,
        "dataset_id": dataset_id,
        "provider": provider,
        "reason": reason,
        "quarantine_path": rel_path,
        "payload_sha256": payload_sha256,
        "created_at_utc": now_str,
        "schema_drift_quarantined": reason in ("schema-drift", "unit-mismatch"),
    }


def _value_hash(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def record_first_seen_revisions(
    store: SupervisorStore,
    dataset_id: str,
    observations: Mapping[str, Any],
    observed_at_utc: datetime | str,
) -> dict[str, int]:
    """Record or audit observation revisions, preserving `first_seen_utc`."""
    if not DATASET_ID_RE.fullmatch(dataset_id):
        raise ValueError(f"Invalid dataset_id {dataset_id!r}")
    seen_str = iso_z(observed_at_utc)
    inserted = 0
    revised = 0
    unchanged = 0

    with store.write_tx() as conn:
        for key, val in observations.items():
            obs_key = str(key)
            val_hash = _value_hash(val)
            existing = conn.execute(
                "SELECT first_seen_utc, revision_count, value_hash "
                "FROM first_seen_audit WHERE dataset_id = ? AND observation_key = ?",
                (dataset_id, obs_key),
            ).fetchone()
            if existing is None:
                conn.execute(
                    "INSERT INTO first_seen_audit "
                    "(dataset_id, observation_key, first_seen_utc, last_revised_utc, revision_count, value_hash) "
                    "VALUES (?, ?, ?, ?, 0, ?)",
                    (dataset_id, obs_key, seen_str, seen_str, val_hash),
                )
                inserted += 1
            elif existing["value_hash"] == val_hash:
                unchanged += 1
            else:
                new_count = int(existing["revision_count"]) + 1
                conn.execute(
                    "UPDATE first_seen_audit "
                    "SET last_revised_utc = ?, revision_count = ?, value_hash = ? "
                    "WHERE dataset_id = ? AND observation_key = ?",
                    (seen_str, new_count, val_hash, dataset_id, obs_key),
                )
                revised += 1

    return {"inserted": inserted, "revised": revised, "unchanged": unchanged}


def prune_bounded_artifacts(
    store: SupervisorStore,
    *,
    now_utc: datetime | None = None,
    max_total_bytes: int = DEFAULT_MAX_TOTAL_QUARANTINE_BYTES,
    retention_days: int = DEFAULT_QUARANTINE_RETENTION_DAYS,
) -> dict[str, int]:
    """Prune expired or over-cap quarantine artifacts while preserving forward-only archives."""
    if max_total_bytes < 0 or retention_days < 0:
        raise ValueError("Caps and retention_days must be non-negative")

    now = utc_now(now_utc)
    cutoff = now - timedelta(days=retention_days)
    root = cache.data_root()
    quarantine_root = (root / "quarantine").resolve()

    entries = sorted(store.list_quarantine_entries(), key=lambda e: (e["created_at_utc"], e["id"]))
    removed_ids: list[int] = []
    removed_bytes = 0
    kept: list[tuple[dict[str, Any], Path, int]] = []

    for entry in entries:
        rel = entry["quarantine_path"]
        # Defensive check: never touch anything outside <data_root>/quarantine
        if any(rel.startswith(prefix + "/") for prefix in _PROTECTED_FORWARD_ONLY_TREES):
            continue
        target = (root / rel).resolve()
        if not target.is_relative_to(quarantine_root):
            continue
        size = target.stat().st_size if target.is_file() else 0
        created = parse_utc(entry["created_at_utc"])
        if created < cutoff or not target.is_file():
            if target.is_file():
                target.unlink()
                removed_bytes += size
            removed_ids.append(int(entry["id"]))
        else:
            kept.append((entry, target, size))

    total_bytes = sum(size for _, _, size in kept)
    for entry, target, size in kept:
        if total_bytes <= max_total_bytes:
            break
        if target.is_file():
            target.unlink()
        total_bytes -= size
        removed_bytes += size
        removed_ids.append(int(entry["id"]))

    if removed_ids:
        store.delete_quarantine_entries(removed_ids)

    events_removed = store.prune_events(now_utc=now, max_rows=5000, retention_days=14)
    audit_rows_removed = store.prune_audit_results(now_utc=now, retention_days=90)

    return {
        "removed_count": len(removed_ids),
        "removed_bytes": removed_bytes,
        "remaining_bytes": max(0, total_bytes),
        "events_removed": events_removed,
        "audit_rows_removed": audit_rows_removed,
    }
