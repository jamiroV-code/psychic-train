"""Phase 1 (RFC-001) tests for staging validation, schema-drift quarantine, first_seen_audit, and pruning."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

from api.data import cache
from api.data.staging_quarantine import (
    SchemaDescriptor,
    StagingValidationError,
    classify_schema_change,
    prune_bounded_artifacts,
    quarantine_payload,
    record_first_seen_revisions,
    validate_staging_frame,
)
from api.data.supervisor_store import SupervisorStore


def test_staging_validation_rejects_empty_nan_partial_zero_factors_and_short_history(isolated_cache):
    # Empty frame
    with pytest.raises(StagingValidationError) as exc_empty:
        validate_staging_frame(pd.DataFrame())
    assert exc_empty.value.reason == "empty-payload"

    # Non-finite NaN / Inf
    bad_nan = pd.DataFrame({"date": ["2026-12-01"], "value": [float("nan")]})
    with pytest.raises(StagingValidationError) as exc_nan:
        validate_staging_frame(bad_nan, numeric_columns=("value",))
    assert exc_nan.value.reason == "malformed-payload"

    # Partial-zero trap (isPartial or all-zero trap)
    partial_df = pd.DataFrame({"date": ["2026-12-01", "2026-12-02"], "value": [10.0, 0.0], "isPartial": [False, True]})
    with pytest.raises(StagingValidationError) as exc_pz:
        validate_staging_frame(partial_df, numeric_columns=("value",))
    assert exc_pz.value.reason == "partial-zero-trap"

    all_zero_df = pd.DataFrame({"date": ["2026-12-01", "2026-12-02"], "value": [0.0, 0.0]})
    with pytest.raises(StagingValidationError) as exc_az:
        validate_staging_frame(all_zero_df, numeric_columns=("value",), reject_all_zero=True)
    assert exc_az.value.reason == "partial-zero-trap"

    # Missing required_factors
    factor_df = pd.DataFrame({"date": ["2026-12-01"], "walcl": [7000.0]})
    with pytest.raises(StagingValidationError):
        validate_staging_frame(factor_df, required_factors=("walcl", "tga"))

    # Insufficient min_history_bars and min_overlap_days
    short_df = pd.DataFrame({"date": ["2026-12-01", "2026-12-02"], "value": [1.0, 2.0]})
    with pytest.raises(StagingValidationError):
        validate_staging_frame(short_df, min_history_bars=5)
    with pytest.raises(StagingValidationError):
        validate_staging_frame(short_df, min_overlap_days=3, overlap_days=2)


def test_schema_classification_and_quarantine_relative_path_no_secrets(isolated_cache, tmp_path):
    store = SupervisorStore()
    active_file = cache.liquidity_series_path("WALCL")
    active_file.parent.mkdir(parents=True, exist_ok=True)
    active_file.write_bytes(b"ACTIVE-CACHE-BYTES")

    stored = SchemaDescriptor(version="1.0", unit="millions_usd", columns=("date", "value"))
    compatible = SchemaDescriptor(version="1.1", unit="millions_usd", columns=("date", "value", "revised"))
    breaking_shape = SchemaDescriptor(version="2.0", unit="millions_usd", columns=("date", "other"))
    unit_mismatch = SchemaDescriptor(version="1.0", unit="billions_usd", columns=("date", "value"))

    assert classify_schema_change(stored, stored) == "UNCHANGED"
    assert classify_schema_change(stored, compatible) == "RECONCILE_COMPATIBLE"
    assert classify_schema_change(stored, breaking_shape) == "SCHEMA_DRIFT"
    assert classify_schema_change(stored, unit_mismatch) == "UNIT_MISMATCH"

    # Quarantine breaking payload (response body only, never headers/API keys)
    t0 = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    record = quarantine_payload(
        store,
        dataset_id="fred_walcl",
        provider="fred",
        reason="unit-mismatch",
        payload_bytes=b'{"unit":"billions_usd","data":[1,2]}',
        now_utc=t0,
        max_payload_bytes=1024,
    )
    rel = record["quarantine_path"]
    assert not os.path.isabs(rel)
    assert not rel.startswith("/") and ".." not in rel and ":" not in rel
    assert rel.startswith("quarantine/fred_walcl/")
    assert (tmp_path / rel).is_file()
    # Active cache untouched
    assert active_file.read_bytes() == b"ACTIVE-CACHE-BYTES"

    state = store.get_dataset_state("fred_walcl")
    assert state is not None
    assert state["action_required"] == "inspect-schema-drift"


def test_first_seen_audit_preserves_first_seen_on_revision(isolated_cache):
    store = SupervisorStore()
    t1 = datetime(2026, 12, 1, 1, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 2, 1, 0, tzinfo=timezone.utc)
    t3 = datetime(2026, 12, 3, 1, 0, tzinfo=timezone.utc)

    record_first_seen_revisions(store, "fred_walcl", {"2026-11-30": 100.0}, t1)
    # Same value -> unchanged
    record_first_seen_revisions(store, "fred_walcl", {"2026-11-30": 100.0}, t2)
    row = store.get_first_seen("fred_walcl", "2026-11-30")
    assert row["first_seen_utc"] == "2026-12-01T01:00:00Z"
    assert row["revision_count"] == 0

    # Revised value -> first_seen_utc preserved, revision_count incremented
    record_first_seen_revisions(store, "fred_walcl", {"2026-11-30": 105.5}, t3)
    row2 = store.get_first_seen("fred_walcl", "2026-11-30")
    assert row2["first_seen_utc"] == "2026-12-01T01:00:00Z"
    assert row2["last_revised_utc"] == "2026-12-03T01:00:00Z"
    assert row2["revision_count"] == 1


def test_prune_bounded_artifacts_enforces_caps_and_preserves_forward_only_archives(isolated_cache, tmp_path):
    store = SupervisorStore()
    t_old = datetime(2026, 10, 1, 0, 0, tzinfo=timezone.utc)
    t_mid = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    t_new = datetime(2026, 12, 4, 0, 0, tzinfo=timezone.utc)

    r1 = quarantine_payload(store, dataset_id="ds_a", provider="p", reason="malformed-payload", payload_bytes=b"A" * 600, now_utc=t_old, max_payload_bytes=1024)
    r2 = quarantine_payload(store, dataset_id="ds_a", provider="p", reason="malformed-payload", payload_bytes=b"B" * 600, now_utc=t_mid, max_payload_bytes=1024)
    r3 = quarantine_payload(store, dataset_id="ds_a", provider="p", reason="malformed-payload", payload_bytes=b"C" * 600, now_utc=t_new, max_payload_bytes=1024)

    # Seed forward-only archives that MUST NEVER be touched by pruning
    fwd_paths = [
        cache.cache_root() / "liqtide" / "2026-10-01.parquet",
        cache.cache_root() / "narrative" / "pytrends" / "ai.parquet",
        cache.cache_root() / "onchain" / "growthepie" / "eth" / "tx.parquet",
        tmp_path / "perp" / "daily" / "binance" / "BTC" / "premium.csv",
        tmp_path / "htf" / "current.json",
    ]
    for fp in fwd_paths:
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_bytes(b"ARCHIVE-KEEP")

    prune_bounded_artifacts(store, now_utc=t_new, max_total_bytes=700, retention_days=30)

    # Oldest expired/over-cap files removed, newest kept within byte cap
    assert not (tmp_path / r1["quarantine_path"]).exists()
    assert not (tmp_path / r2["quarantine_path"]).exists()
    assert (tmp_path / r3["quarantine_path"]).exists()
    # Forward-only archives 100% intact
    for fp in fwd_paths:
        assert fp.read_bytes() == b"ARCHIVE-KEEP"
