"""WP3 Step 30: Completeness documents, trailing median, bad streak, and forward tally tests (FR-11)."""
from __future__ import annotations

import ast
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from api.data import cache
from api.data.attention import store, voice_commit, voice_day, web_evidence
from api.tests.network_guard import deny_network
from api.tests.p1b_support import p1b_env  # noqa: F401

DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 15, 0, 35, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch, p1b_env):
    deny_network(monkeypatch)


def _sample_doc(**overrides) -> dict:
    base = {
        "listed_total": 35,
        "listed_effective": 35,
        "suspended": 0,
        "reached": 34,
        "states": {"cointelegraph": "reached", "deadchan": "gone"},
        "moved_to": {},
        "canary": True,
        "reason": "ok",
        "day_written": True,
        "late": False,
        "retry": False,
    }
    base.update(overrides)
    return base


def test_completeness_document_path_is_under_meta_completeness_and_written_through_cache():
    p = voice_commit.completeness_path("telegram_channels", DAY)
    assert p == cache.cache_root() / "attention" / "telegram_channels" / "_meta" / "_completeness" / "2026-12-14.json"
    written = voice_commit.write_completeness("telegram_channels", DAY, _sample_doc())
    assert written == p
    assert p.exists()

    # AST guard: voice_commit.py has no raw write_text / write_bytes / open(..., "w") / os.replace
    src = Path(voice_commit.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            assert node.attr not in {"write_text", "write_bytes", "replace"}
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
            raise AssertionError("raw open() forbidden in voice_commit.py")


def test_completeness_document_holds_counts_ids_states_and_flags_only():
    with pytest.raises(ValueError):
        voice_commit.write_completeness("telegram_channels", DAY, {**_sample_doc(), "text": "forbidden"})
    with pytest.raises(ValueError):
        voice_commit.write_completeness("telegram_channels", DAY, {**_sample_doc(), "author": "forbidden"})
    voice_commit.write_completeness("telegram_channels", DAY, _sample_doc())
    doc = voice_commit.read_completeness("telegram_channels", DAY)
    assert set(doc.keys()) == voice_commit.COMPLETENESS_KEYS


def test_trailing_median_reads_the_28_days_before_the_day():
    # Write 30 days: days D-30 and D-29 have huge values (999) that must NOT affect the 28-day window [D-28..D-1]
    rows = []
    for offset in range(30, 0, -1):
        d = DAY - timedelta(days=offset)
        val = 999.0 if offset > 28 else float(offset)
        rows.append((d, val, False, "telegram_preview", {"voices": 1, "mentions": 1, "listed": 35, "reached": 35}))
    web_evidence.commit_points("telegram_channels", "BTC", rows, now=NOW, method="p1b_test")
    med = voice_commit.trailing_median("telegram_channels", "BTC", DAY)
    assert med.state == "ok"
    assert med.value == pytest.approx(14.5)


def test_no_history_is_state_no_history_and_an_unreadable_store_file_is_state_unreadable():
    m_none = voice_commit.trailing_median("telegram_channels", "NEWCOIN", DAY)
    assert m_none == voice_day.Median(None, "no-history")

    bad_path = store.store_path("telegram_channels", "CORRUPT")
    bad_path.parent.mkdir(parents=True, exist_ok=True)
    bad_path.write_bytes(b"not-a-parquet-file")
    m_bad = voice_commit.trailing_median("telegram_channels", "CORRUPT", DAY)
    assert m_bad == voice_day.Median(None, "unreadable")


def test_row_builder_adds_the_sketch_and_extras_and_passes_validate_extra():
    dv = voice_day.DayValue(
        value=7.0,
        voices=10,
        top3_share=0.3,
        mentions=12,
        views=5000,
        reactions=120,
        sketch=("0123456789abcdef", "fedcba9876543210"),
    )
    row = voice_commit.build_row(DAY, dv, "telegram_preview", (34, 35))
    d, val, backfilled, prov, extra = row
    assert d == DAY
    assert val == pytest.approx(7.0)
    assert backfilled is False
    assert prov == "telegram_preview"
    validated = web_evidence.validate_extra(extra)
    assert validated["voice_sketch"] == ["0123456789abcdef", "fedcba9876543210"]
    assert validated["voices"] == 10
    assert validated["listed"] == 35
    assert validated["reached"] == 34
    assert validated["views"] == 5000
    assert validated["reactions"] == 120

    # Zero row also passes validate_extra
    z_row = voice_commit.build_row(DAY, None, "telegram_preview", (34, 35))
    assert z_row[1] == 0.0
    assert web_evidence.validate_extra(z_row[4])["voices"] == 0


def test_bad_streak_counts_consecutive_days_of_gone_moved_shallow_failed_and_capped_but_not_halt_or_budget_stops():
    states_by_offset = [
        (0, "gone"),
        (1, "moved"),
        (2, "shallow"),
        (3, "failed"),
        (4, "capped"),
        (5, "not-reached"),  # halt / budget stop breaks bad streak
        (6, "gone"),
    ]
    for off, st in states_by_offset:
        d = DAY - timedelta(days=off)
        voice_commit.write_completeness("news_gov", d, _sample_doc(states={"feed1": st}))
    assert voice_commit.bad_streak("news_gov", "feed1", DAY) == 5

    # drift, empty, and blocked also count toward bad_streak
    for off, st in ((0, "drift"), (1, "empty"), (2, "blocked")):
        d = DAY - timedelta(days=off)
        voice_commit.write_completeness("telegram_channels", d, _sample_doc(states={"ch1": st}))
    assert voice_commit.bad_streak("telegram_channels", "ch1", DAY) == 3


def test_a_late_document_does_not_count_in_the_bad_streak():
    voice_commit.write_completeness("news_gov", DAY, _sample_doc(states={"feed1": "gone"}, late=False))
    voice_commit.write_completeness("news_gov", DAY - timedelta(days=1), _sample_doc(states={"feed1": "not-reached"}, late=True))
    voice_commit.write_completeness("news_gov", DAY - timedelta(days=2), _sample_doc(states={"feed1": "failed"}, late=False))
    assert voice_commit.bad_streak("news_gov", "feed1", DAY) == 2


def test_day_written_decides_done_and_a_missing_document_is_overwritten():
    assert voice_commit.day_is_written("telegram_channels", DAY) is False
    voice_commit.write_completeness("telegram_channels", DAY, _sample_doc(day_written=False))
    assert voice_commit.day_is_written("telegram_channels", DAY) is False
    voice_commit.write_completeness("telegram_channels", DAY, _sample_doc(day_written=True))
    assert voice_commit.day_is_written("telegram_channels", DAY) is True


def test_forward_tally_keeps_public_handles_only_and_the_candidate_rule_is_3_distinct_sources_in_7_days():
    voice_commit.record_forwards(
        "telegram_channels",
        DAY - timedelta(days=2),
        {"ch1": ["cand_alpha", "Bad Handle!", "ab"], "ch2": ["cand_alpha", "cand_beta"]},
    )
    voice_commit.record_forwards(
        "telegram_channels",
        DAY,
        {"ch3": ["cand_alpha"], "ch1": ["cand_beta"]},
    )
    cands = voice_commit.forward_candidates("telegram_channels", DAY)
    assert cands == {"cand_alpha": ("ch1", "ch2", "ch3")}


def test_forward_files_older_than_14_days_are_deleted():
    old_day = DAY - timedelta(days=15)
    keep_day = DAY - timedelta(days=14)
    p_old = voice_commit.record_forwards("telegram_channels", old_day, {"ch1": ["cand_old"]})
    p_keep = voice_commit.record_forwards("telegram_channels", keep_day, {"ch1": ["cand_keep"]})
    assert p_old.exists() and p_keep.exists()
    voice_commit.record_forwards("telegram_channels", DAY, {"ch1": ["cand_now"]})
    assert not p_old.exists()
    assert p_keep.exists()
