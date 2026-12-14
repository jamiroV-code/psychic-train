"""Point-in-time universe record tests (AC-B13, OT-24)."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from api.data import cache
from api.data.attention import onboarding_store, tradeable_markets as tm, universe_pit
from api.tests.network_guard import deny_network

TODAY = "2026-12-14"


@pytest.fixture(autouse=True)
def _iso(monkeypatch, isolated_cache):
    deny_network(monkeypatch)
    return isolated_cache


def _fresh_venues() -> dict[str, tm.VenueList]:
    return {
        "binance": tm.VenueList("binance", "ok", TODAY, {"BTC": 1e9, "SOL": 5e8}),
        "bybit": tm.VenueList("bybit", "ok", TODAY, {"BTC": 2e8}),
        "hyperliquid": tm.VenueList("hyperliquid", "ok", TODAY, {"SOL": 1e8}),
    }


def _sample_ledger() -> dict:
    return {
        "rule_version": 2,
        "last_advanced_date": TODAY,
        "coins": {
            "bitcoin": {
                "symbol": "BTC", "state": "member", "class": "normal",
                "class_source": "auto", "class_evidence": {}, "seeded": True,
                "consecutive_top100": 14, "consecutive_outside120": 0,
                "first_seen": "2026-01-01", "updated": TODAY,
                "last_in_top100": TODAY, "last_in_top120": TODAY,
                "recent": [{"d": TODAY, "r": 1}],
                "resolver": {},
            },
            "solana": {
                "symbol": "SOL", "state": "watching", "class": "normal",
                "class_source": "auto", "class_evidence": {}, "seeded": False,
                "consecutive_top100": 3, "consecutive_outside120": 0,
                "first_seen": "2026-12-10", "updated": TODAY,
                "last_in_top100": TODAY, "last_in_top120": TODAY,
                "recent": [{"d": "2026-12-12", "r": 50}, {"d": "2026-12-13", "r": 48}, {"d": TODAY, "r": 45}],
                "resolver": {},
            },
            "oldcoin": {
                "symbol": "OLD", "state": "inactive", "class": "normal",
                "class_source": "auto", "class_evidence": {}, "seeded": False,
                "consecutive_top100": 0, "consecutive_outside120": 14,
                "first_seen": "2026-01-01", "updated": TODAY,
                "last_in_top100": "2026-11-01", "last_in_top120": "2026-11-01",
                "inactive_since": "2026-12-14T00:00:00Z",
                "recent": [],
                "resolver": {},
            },
            "usdt-1": {
                "symbol": "USDT", "state": "member", "class": "normal",
                "class_source": "auto", "class_evidence": {}, "seeded": False,
                "consecutive_top100": 14, "consecutive_outside120": 0,
                "first_seen": "2026-01-01", "updated": TODAY,
                "last_in_top100": TODAY, "last_in_top120": TODAY,
                "recent": [{"d": TODAY, "r": 3}],
                "resolver": {},
            },
        },
    }


def test_one_row_per_coin_per_data_day_with_every_state():
    staged = [{"coin_id": "drop-1", "symbol": "DRP", "rank": 150, "class": "normal"}]
    df = universe_pit.build(
        TODAY, _sample_ledger(), staged, _fresh_venues(),
        narratives={"BTC": ["l1", "store-of-value"], "SOL": ["l1"]},
        overlay={"USDT": "stablecoin"},
    )
    assert len(df) == 5
    by_sym = dict(zip(df["symbol"], df["state"]))
    assert by_sym == {"BTC": "member", "SOL": "watching", "OLD": "inactive", "USDT": "excluded", "DRP": "dropped"}


def test_states_member_watching_inactive_excluded_dropped_are_derived_not_ledger_states():
    staged = [{"coin_id": "drop-1", "symbol": "DRP", "rank": None, "class": "normal"}]
    df = universe_pit.build(
        TODAY, _sample_ledger(), staged, _fresh_venues(),
        narratives={}, overlay={"USDT": "stablecoin"},
    )
    usdt_row = df[df["symbol"] == "USDT"].iloc[0]
    drp_row = df[df["symbol"] == "DRP"].iloc[0]
    assert usdt_row["state"] == "excluded" and usdt_row["class"] == "stablecoin"
    assert drp_row["state"] == "dropped"


def test_row_columns_and_schema_version_and_written_at():
    df = universe_pit.build(TODAY, _sample_ledger(), [], _fresh_venues(), narratives={}, overlay={})
    expected_cols = [
        "data_day", "written_at", "schema_version", "coin_id", "symbol", "rank",
        "state", "class", "narrative_ids", "probation_hits", "probation_span_days",
        "tradeable_venues", "venue_status",
    ]
    assert list(df.columns) == expected_cols
    assert (df["schema_version"] == 1).all()
    assert (df["data_day"] == TODAY).all()
    assert all(isinstance(x, str) and "T" in x for x in df["written_at"])


def test_second_write_for_the_same_day_changes_nothing_first_write_wins():
    df1 = universe_pit.build(TODAY, _sample_ledger(), [], _fresh_venues(), narratives={"BTC": ["l1"]}, overlay={})
    assert universe_pit.write(TODAY, df1) is True
    p = universe_pit.pit_path(TODAY)
    first_bytes = p.read_bytes()

    df2 = universe_pit.build(TODAY, {"rule_version": 2, "coins": {}}, [], _fresh_venues(), narratives={}, overlay={})
    assert universe_pit.write(TODAY, df2) is False
    assert p.read_bytes() == first_bytes


def test_never_pruned_after_400_days_of_files():
    base = date(2025, 1, 1)
    empty = universe_pit.build("2025-01-01", {"rule_version": 2, "coins": {}}, [], _fresh_venues(), {}, {})
    for i in (0, 200, 400):
        d = (base + timedelta(days=i)).isoformat()
        assert universe_pit.write(d, empty.assign(data_day=d)) is True
    pit_dir = cache.cache_root() / "attention" / "universe_pit"
    assert len(list(pit_dir.glob("*.parquet"))) == 3


def test_written_through_the_atomic_parquet_helper_only(monkeypatch):
    seen = []
    orig = cache._atomic_to_parquet

    def spy(df, path, *, schema=None):
        seen.append((path.name, schema))
        return orig(df, path, schema=schema)

    monkeypatch.setattr(cache, "_atomic_to_parquet", spy)
    df = universe_pit.build(TODAY, _sample_ledger(), [], _fresh_venues(), {}, {})
    assert universe_pit.write(TODAY, df) is True
    assert len(seen) == 1 and seen[0][0] == f"{TODAY}.parquet" and seen[0][1] == universe_pit.PIT_SCHEMA


def test_dropped_rows_are_staged_before_the_ledger_write_and_survive_a_crash():
    assert universe_pit.stage_dropped(TODAY, [{"coin_id": "d1", "symbol": "DRP", "rank": 140}]) is True
    assert universe_pit.stage_dropped(TODAY, [{"coin_id": "d2", "symbol": "OTHER"}]) is False
    staged = onboarding_store.read_json(f"pit_staging/{TODAY}.json")
    assert staged is not None and [r["symbol"] for r in staged["rows"]] == ["DRP"]


def test_the_pit_step_runs_after_the_venue_lists_in_the_launcher_order():
    from api.scripts import refresh_attention as ra

    steps = list(ra.ONBOARDING_STEPS)
    assert "venue_lists" in steps and "pit" in steps
    assert steps.index("venue_lists") < steps.index("pit")
    assert "pit" in ra.NO_COINGECKO_STEPS


def test_a_missing_day_is_reported_not_rebuilt():
    d1, d3 = "2026-12-10", "2026-12-12"
    empty = universe_pit.build(d1, {"rule_version": 2, "coins": {}}, [], _fresh_venues(), {}, {})
    universe_pit.write(d1, empty)
    universe_pit.write(d3, empty.assign(data_day=d3))
    missing = universe_pit.missing_days()
    assert missing == ["2026-12-11"]
    assert not universe_pit.pit_path("2026-12-11").exists()


def test_probation_trace_and_tradeable_venues_columns():
    df = universe_pit.build(TODAY, _sample_ledger(), [], _fresh_venues(), {"BTC": ["b", "a", "a"]}, {})
    btc = df[df["symbol"] == "BTC"].iloc[0]
    sol = df[df["symbol"] == "SOL"].iloc[0]
    assert list(btc["narrative_ids"]) == ["a", "b"]
    assert list(btc["tradeable_venues"]) == ["binance", "bybit"]
    assert list(sol["tradeable_venues"]) == ["binance", "hyperliquid"]
    assert int(sol["probation_hits"]) == 3 and int(sol["probation_span_days"]) == 3


def test_each_row_records_per_venue_list_freshness_and_an_empty_venue_list_when_a_file_is_missing():
    venues = {
        "binance": tm.VenueList("binance", "ok", TODAY, {"BTC": 1e9}),
        "bybit": tm.VenueList("bybit", "missing"),
        "hyperliquid": tm.VenueList("hyperliquid", "failed"),
    }
    df = universe_pit.build(TODAY, _sample_ledger(), [], venues, {}, {})
    assert (df["venue_status"] == "binance=ok;bybit=missing;hyperliquid=failed").all()
    old = df[df["symbol"] == "OLD"].iloc[0]
    assert list(old["tradeable_venues"]) == []


def test_the_pit_step_line_and_report_name_a_bad_day():
    venues = {
        "binance": tm.VenueList("binance", "ok", TODAY, {"BTC": 1e9}),
        "bybit": tm.VenueList("bybit", "stale", "2026-12-01", {}),
        "hyperliquid": tm.VenueList("hyperliquid", "ok", TODAY, {}),
    }
    df = universe_pit.build(TODAY, _sample_ledger(), [], venues, {}, {})
    universe_pit.write(TODAY, df)
    bad = universe_pit.bad_days()
    assert TODAY in bad and "bybit=stale" in bad[TODAY]


def test_the_parquet_schema_is_pinned_with_list_string_columns():
    df = universe_pit.build(TODAY, _sample_ledger(), [], _fresh_venues(), {"BTC": ["l1"]}, {})
    universe_pit.write(TODAY, df)
    schema = pq.read_schema(universe_pit.pit_path(TODAY))
    assert schema.field("narrative_ids").type == pa.list_(pa.string())
    assert schema.field("tradeable_venues").type == pa.list_(pa.string())
    assert schema.field("schema_version").type == pa.int32()
    assert schema.field("rank").type == pa.int32()


def test_rows_with_empty_lists_keep_the_list_types_and_round_trip():
    df = universe_pit.build(TODAY, _sample_ledger(), [], {
        v: tm.VenueList(v, "missing") for v in tm.TRACKED_VENUES
    }, {}, {})
    universe_pit.write(TODAY, df)
    schema = pq.read_schema(universe_pit.pit_path(TODAY))
    assert schema.field("narrative_ids").type == pa.list_(pa.string())
    assert schema.field("tradeable_venues").type == pa.list_(pa.string())
    back = pd.read_parquet(universe_pit.pit_path(TODAY))
    assert all(list(x) == [] for x in back["narrative_ids"])
    assert all(list(x) == [] for x in back["tradeable_venues"])


def test_an_all_null_day_keeps_the_pinned_types():
    # Zero rows
    df0 = universe_pit.build("2026-12-13", {"rule_version": 2, "coins": {}}, [], _fresh_venues(), {}, {})
    universe_pit.write("2026-12-13", df0)
    s0 = pq.read_schema(universe_pit.pit_path("2026-12-13"))
    assert s0.field("narrative_ids").type == pa.list_(pa.string())
    assert s0.field("rank").type == pa.int32()
    back0 = pd.read_parquet(universe_pit.pit_path("2026-12-13"))
    assert len(back0) == 0 and set(back0.columns) == set(universe_pit.COLUMNS)

    # All nullable columns null
    staged = [{"coin_id": "x1", "symbol": "XXX", "rank": None, "class": None}]
    df_null = universe_pit.build(TODAY, {"rule_version": 2, "coins": {}}, staged, _fresh_venues(), {}, {})
    universe_pit.write(TODAY, df_null)
    s1 = pq.read_schema(universe_pit.pit_path(TODAY))
    assert s1.field("rank").type == pa.int32()
    assert s1.field("class").type == pa.string()
    assert s1.field("probation_hits").type == pa.int32()
    assert s1.field("tradeable_venues").type == pa.list_(pa.string())
    back1 = pd.read_parquet(universe_pit.pit_path(TODAY))
    assert len(back1) == 1
    row = back1.iloc[0]
    assert pd.isna(row["rank"]) and pd.isna(row["class"]) and pd.isna(row["probation_hits"])
    assert list(row["narrative_ids"]) == [] and list(row["tradeable_venues"]) == []
