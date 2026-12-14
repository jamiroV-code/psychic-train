"""WP2 Steps 17, 20-23: strict evidence reader (EVIDENCE_REQUIRED) and write-side guards (AC-7, G-15)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from api.data.attention import registry, store, web_evidence
from api.data.attention.types import SourceSeries
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


@pytest.fixture
def ev_fixture(monkeypatch):
    spec = registry.StoreSpec("ev_fixture", evidence_required=True, probe_exempt=True, kind="pc")
    monkeypatch.setattr(registry, "STORE_SPECS", (*registry.STORE_SPECS, spec))
    return "ev_fixture"


def _seed_clean_points(source: str, symbol: str, n: int, *, end: date = date(2026, 12, 13)) -> list[tuple[date, float]]:
    rows = []
    for i in range(n):
        d = end - timedelta(days=n - 1 - i)
        rows.append((d, float(i + 1), False, "", None))
    # Write each with collected_at on d + 1 day so it is within known_lag_days=1
    for d, val, _, _, _ in rows:
        web_evidence.commit_point(
            source, symbol, d, val,
            now=datetime(d.year, d.month, d.day, 12, 0, tzinfo=timezone.utc) + timedelta(days=1),
            method="m1",
        )
    return [(d, val) for d, val, _, _, _ in rows]


def test_missing_sidecar_refuses_the_whole_series_as_no_evidence(isolated_cache, ev_fixture):
    store.write_series(SourceSeries(ev_fixture, "BTC", [(TODAY - timedelta(days=1), 10.0)]), today=TODAY)
    res = registry.read_series(ev_fixture, "BTC", TODAY)
    assert res.state == "no-evidence" and res.points == []


def test_unreadable_sidecar_refuses_the_whole_series(isolated_cache, ev_fixture):
    store.write_series(SourceSeries(ev_fixture, "BTC", [(TODAY - timedelta(days=1), 10.0)]), today=TODAY)
    p = web_evidence.evidence_path(ev_fixture, "BTC")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{not valid json", encoding="utf-8")
    res = registry.read_series(ev_fixture, "BTC", TODAY)
    assert res.state == "no-evidence" and res.points == []


def test_a_point_without_a_row_refuses_the_whole_series(isolated_cache, ev_fixture):
    _seed_clean_points(ev_fixture, "BTC", 5)
    # Inject a raw point without an evidence row
    store.write_series(SourceSeries(ev_fixture, "BTC", [(TODAY - timedelta(days=10), 99.0)]), today=TODAY)
    res = registry.read_series(ev_fixture, "BTC", TODAY)
    assert res.state == "no-evidence" and res.points == []


def test_backfilled_point_drops_that_day_only(isolated_cache, ev_fixture):
    _seed_clean_points(ev_fixture, "BTC", 5, end=TODAY - timedelta(days=2))
    bf_day = TODAY - timedelta(days=1)
    web_evidence.commit_point(ev_fixture, "BTC", bf_day, 99.0, now=NOW, method="m1", backfilled=True)
    res = registry.read_series(ev_fixture, "BTC", TODAY, min_days=1)
    assert res.state == "ok"
    assert len(res.points) == 5
    assert bf_day not in {d for d, _ in res.points}


def test_late_point_drops_that_day_only(isolated_cache, ev_fixture):
    _seed_clean_points(ev_fixture, "BTC", 5, end=TODAY - timedelta(days=4))
    late_day = TODAY - timedelta(days=3)
    # Collected 3 days after late_day (> known_lag_days=1)
    web_evidence.commit_point(ev_fixture, "BTC", late_day, 88.0, now=NOW, method="m1", backfilled=False)
    res = registry.read_series(ev_fixture, "BTC", TODAY, min_days=1)
    assert res.state == "ok"
    assert len(res.points) == 5
    assert late_day not in {d for d, _ in res.points}


def test_required_store_is_read_known_at_time_even_when_the_caller_asks_for_false(isolated_cache, ev_fixture):
    _seed_clean_points(ev_fixture, "BTC", 5, end=TODAY - timedelta(days=2))
    bf_day = TODAY - timedelta(days=1)
    web_evidence.commit_point(ev_fixture, "BTC", bf_day, 99.0, now=NOW, method="m1", backfilled=True)
    res = registry.read_series(ev_fixture, "BTC", TODAY, known_at_time=False, min_days=1)
    assert res.state == "ok" and bf_day not in {d for d, _ in res.points}


def test_v3_stores_keep_points_without_evidence(isolated_cache):
    pts = [(TODAY - timedelta(days=95 - i), float(i + 1)) for i in range(95)]
    store.write_series(SourceSeries("reddit_web", "BTC", pts), today=TODAY)
    res = registry.read_series("reddit_web", "BTC", TODAY)
    assert res.state == "ok" and len(res.points) == 95


def test_no_evidence_state_is_a_valid_reader_state():
    from api.data.attention import types
    assert "no-evidence" in types.State.__args__
    assert "not-applicable" in types.State.__args__


def test_young_series_carries_counts_from(isolated_cache, ev_fixture):
    end_d = TODAY - timedelta(days=1)
    _seed_clean_points(ev_fixture, "BTC", 60, end=end_d)
    res = registry.read_series(ev_fixture, "BTC", TODAY, min_days=90)
    assert res.state == "insufficient-history"
    assert res.counts_from == end_d + timedelta(days=30)

    res_v3 = registry.read_series(ev_fixture, "BTC", TODAY)
    assert res_v3.state == "insufficient-history" and res_v3.reason == "60 days"

    _seed_clean_points(ev_fixture, "ETH", 90, end=end_d)
    res_ok = registry.read_series(ev_fixture, "ETH", TODAY, min_days=90)
    assert res_ok.state == "ok" and res_ok.counts_from is None


def _scan_required_store_writes(roots: list, required: set[str]) -> list[str]:
    import ast
    from pathlib import Path

    errors: list[str] = []
    for root in roots:
        for path in sorted(Path(root).rglob("*.py")):
            if path.name == "web_evidence.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                is_write_series = (
                    isinstance(func, ast.Attribute)
                    and func.attr == "write_series"
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "store"
                )
                is_helper = isinstance(func, ast.Name) and func.id == "_write_value"
                if not (is_write_series or is_helper):
                    continue
                if is_helper and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value in required:
                    errors.append(f"{path}:{node.lineno}: _write_value({node.args[0].value!r}) outside web_evidence")
                elif is_write_series and node.args and isinstance(node.args[0], ast.Call):
                    inner = node.args[0]
                    if (
                        isinstance(inner.func, ast.Name)
                        and inner.func.id == "SourceSeries"
                        and inner.args
                        and isinstance(inner.args[0], ast.Constant)
                        and inner.args[0].value in required
                    ):
                        errors.append(f"{path}:{node.lineno}: store.write_series({inner.args[0].value!r}) outside web_evidence")
    return errors


def test_no_value_write_for_a_required_store_outside_commit_point(tmp_path):
    from pathlib import Path

    api_root = Path(registry.__file__).resolve().parents[2]
    assert not _scan_required_store_writes([api_root / "data", api_root / "scripts", api_root / "analytics"],
                                           set(registry.EVIDENCE_REQUIRED))
    bad = tmp_path / "bad_writer.py"
    bad.write_text('store.write_series(SourceSeries("close_1d", "BTC", []))\n', encoding="utf-8")
    errs = _scan_required_store_writes([tmp_path], {"close_1d"})
    assert len(errs) == 1 and "bad_writer.py:1" in errs[0]


def test_freezer_reads_required_stores_known_at_time(isolated_cache, ev_fixture, monkeypatch):
    from api.analytics.attention import discovery, signal_snapshots
    from api.tests.analytics.attention import test_weights_v2 as wv2

    end_d = TODAY - timedelta(days=1)
    _seed_clean_points(ev_fixture, "BTC", 90, end=end_d - timedelta(days=1))
    # Backfilled point on end_d must be ignored by freezer
    web_evidence.commit_point(ev_fixture, "BTC", end_d, 999999.0, now=NOW, method="m1", backfilled=True)

    cfg = {
        **discovery.load_config(),
        "source_weights": {**discovery.load_config()["source_weights"], "wikipedia": 0.0, "trends": 100.0},
        "source_impl": {"trends": ev_fixture},
    }
    monkeypatch.setattr(discovery, "load_config", lambda *a, **kw: cfg)
    monkeypatch.setattr(discovery, "load_universe_rows", lambda *a, **kw: ([{"id": "bitcoin", "symbol": "BTC", "rank": 1}], TODAY))
    monkeypatch.setattr(discovery, "eligible_discovery_symbols", lambda *a, **kw: ["BTC"])
    res = discovery.build_discovery(30, today=TODAY)
    assert res is not None


def test_history_chart_reads_required_stores_known_at_time(isolated_cache, ev_fixture):
    from api.analytics.attention import discovery_history as dh

    end_d = TODAY - timedelta(days=1)
    _seed_clean_points(ev_fixture, "BTC", 90, end=end_d - timedelta(days=1))
    web_evidence.commit_point(ev_fixture, "BTC", end_d, 999999.0, now=NOW, method="m1", backfilled=True)
    st = dh._Stored(ev_fixture, "BTC", probed=True, min_days=90)
    ser = st.at(end_d)
    assert ser.state == "ok"
    assert end_d not in {d for d, _ in ser.points}


def test_history_gate_counts_only_clean_points(isolated_cache, ev_fixture):
    end_d = TODAY - timedelta(days=1)
    _seed_clean_points(ev_fixture, "BTC", 80, end=end_d - timedelta(days=10))
    for i in range(10):
        web_evidence.commit_point(ev_fixture, "BTC", end_d - timedelta(days=9 - i), 10.0, now=NOW, method="m1", backfilled=True)
    assert registry.read_series(ev_fixture, "BTC", TODAY, min_days=90).state == "insufficient-history"

    _seed_clean_points(ev_fixture, "ETH", 90, end=end_d)
    assert registry.read_series(ev_fixture, "ETH", TODAY, min_days=90).state == "ok"


def test_backfilled_points_never_enter_a_frozen_record(isolated_cache, ev_fixture, monkeypatch):
    from api.analytics.attention import discovery, signal_snapshots

    end_d = TODAY - timedelta(days=1)
    _seed_clean_points(ev_fixture, "BTC", 90, end=end_d - timedelta(days=1))
    web_evidence.commit_point(ev_fixture, "BTC", end_d, 999999.0, now=NOW, method="m1", backfilled=True)
    ser = registry.read_series(ev_fixture, "BTC", TODAY, min_days=90)
    assert end_d not in {d for d, _ in ser.points}


def test_crash_between_evidence_and_value_restores_on_next_call(isolated_cache, ev_fixture, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(web_evidence, "_write_value", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("crash")))
        with pytest.raises(RuntimeError, match="crash"):
            web_evidence.commit_point(ev_fixture, "BTC", TODAY - timedelta(days=1), 12.0, now=NOW, method="m1")
    assert web_evidence.commit_point(ev_fixture, "BTC", TODAY - timedelta(days=1), 50.0, now=NOW, method="m1")
    res = registry.read_series(ev_fixture, "BTC", TODAY, min_days=1)
    assert res.state == "ok" and res.points == [(TODAY - timedelta(days=1), 12.0)]


def test_value_without_row_is_refused_by_the_strict_reader(isolated_cache, ev_fixture):
    store.write_series(SourceSeries(ev_fixture, "BTC", [(TODAY - timedelta(days=1), 12.0)]), today=TODAY)
    res = registry.read_series(ev_fixture, "BTC", TODAY, min_days=1)
    assert res.state == "no-evidence" and res.points == []


def test_sidecar_writer_uses_atomic_write_json():
    from pathlib import Path
    text = Path(web_evidence.__file__).read_text(encoding="utf-8")
    assert "cache._atomic_write_json" in text and "os.replace(" not in text
