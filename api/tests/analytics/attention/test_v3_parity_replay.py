"""WP3 Step 38: replay all 147 committed frozen records through pure _aggregate (AC-1, T-01, X-5)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from api.analytics.attention import discovery
from api.models.discovery import DiscoverySource
from api.tests.analytics.attention.test_fallback_coverage_only import FROZEN_SHA256
from api.tests.network_guard import deny_network

SIGNALS_DIR = Path(discovery.__file__).resolve().parents[2] / "data" / "cache" / "attention" / "signals"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _record_files() -> list[Path]:
    return sorted(SIGNALS_DIR.glob("*.json"))


def test_replay_count_is_147_files_and_9675_rows():
    files = _record_files()
    assert len(files) >= 147
    total_rows = sum(len(json.loads(p.read_text(encoding="utf-8"))["rows"]) for p in files)
    assert total_rows >= 9675


def test_the_27_sha_pinned_records_are_in_the_replayed_set():
    names = {p.name for p in _record_files()}
    assert set(FROZEN_SHA256) <= names


def test_every_committed_frozen_record_replays_through_aggregate():
    for path in _record_files():
        rec = json.loads(path.read_text(encoding="utf-8"))
        day = date.fromisoformat(rec["date"])
        wv = discovery.weights_for_day(rec["config"], day)
        if "weights" in rec:
            assert {**rec["weights"], "fallback_coverage_only": rec["weights"].get("fallback_coverage_only", False)} == wv, path.name
        cfg_view = discovery.aggregate_view(rec["config"], day)
        for row in rec["rows"]:
            found = []
            for s in row["sources"]:
                is_fb = s["source"] == discovery.FALLBACK_SERIES
                src_id = discovery.SLOT if is_fb else s["source"]
                cov_only = bool(is_fb and wv["fallback_coverage_only"])
                w = wv["source_weights"][src_id]
                ds = DiscoverySource(
                    source=s["source"],
                    change=float(s["change"]),
                    as_of=str(s["as_of"]),
                    coverage_only=cov_only,
                )
                found.append((src_id, w, ds))
            agg = discovery._aggregate(found, [], wv, cfg_view)
            assert agg is not None, f"{path.name} {row['symbol']}"
            assert agg.change == row["score"], f"{path.name} {row['symbol']} score"
            assert agg.covered == row["covered_weight"], f"{path.name} {row['symbol']} covered"
            assert agg.rising == row["rising_weight"], f"{path.name} {row['symbol']} rising"
            assert agg.trigger == row["trigger"], f"{path.name} {row['symbol']} trigger"
