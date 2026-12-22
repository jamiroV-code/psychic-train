"""WP3 Step 8: Mindshare v2 golden tests V-08, V-10, low data, winsorised mean/median, and route (FR-22, AC-12)."""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from api.analytics.attention import mindshare_v2 as mv2
from api.main import app
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_v08_golden_fractional_and_capital_neutral_shares():
    """V-08: L1={A,B,C}, AI={C,D}, MEME={E}; A=100, B=50, C=30, D=20, E=10.
    Fractional: 78.57 / 16.67 / 4.76; Capital-neutral: 41.47 / 33.63 / 24.90.
    """
    narratives = {"l1": {"A", "B", "C"}, "ai": {"C", "D"}, "meme": {"E"}}
    vals = {"A": 100.0, "B": 50.0, "C": 30.0, "D": 20.0, "E": 10.0}

    frac = mv2.fractional_shares_single_source(narratives, vals)
    assert frac["l1"] == pytest.approx(78.57, abs=0.005)
    assert frac["ai"] == pytest.approx(16.67, abs=0.005)
    assert frac["meme"] == pytest.approx(4.76, abs=0.005)
    assert sum(frac.values()) == pytest.approx(100.0, abs=0.01)

    cn = mv2.capital_neutral_shares_single_source(narratives, vals)
    assert cn["l1"] == pytest.approx(41.47, abs=0.005)
    assert cn["ai"] == pytest.approx(33.63, abs=0.005)
    assert cn["meme"] == pytest.approx(24.90, abs=0.005)
    assert sum(cn.values()) == pytest.approx(100.0, abs=0.01)


def test_v10_golden_matched_cohort_vs_naive():
    """V-10: 6 coins at 10 on both days; coin G joins on day 2 at 4.206 -> naive +7.01%, matched 0.00%."""
    coins = {"C1", "C2", "C3", "C4", "C5", "C6", "G"}
    d0 = {f"C{i}": 10.0 for i in range(1, 7)}
    d1 = {**d0, "G": 4.206}

    naive_pct = (sum(d1.values()) / sum(d0.values()) - 1.0) * 100.0
    assert naive_pct == pytest.approx(7.01, abs=0.005)

    matched = mv2.matched_cohort_change_pct(coins, d0, d1)
    assert matched == pytest.approx(0.0, abs=0.005)


def test_skip_missing_cross_source_renormalises_to_100_and_low_data_and_winsorised():
    d0 = date(2026, 12, 15)
    d1 = date(2026, 12, 16)
    narratives = {"l1": {"A", "B", "C"}, "ai": {"C", "D"}, "meme": {"E"}}
    names = {"l1": "Layer 1", "ai": "AI", "meme": "Meme"}
    s1 = {"A": 100.0, "B": 50.0, "C": 30.0, "D": 20.0, "E": 10.0}
    s2 = {"A": 80.0, "B": 40.0, "C": 20.0, "D": 20.0}  # meme missing in s2

    res = mv2.compute_mindshare_v2(
        narratives,
        names,
        {"telegram_channels": {d0: s1, d1: s1}, "wikipedia": {d0: s2, d1: s2}},
        [d0, d1],
        as_of=d1.isoformat(),
    )
    assert res.status == "ok"
    assert len(res.series) == 2
    assert sum(res.series[-1].fractional.values()) == pytest.approx(100.0, abs=0.01)
    assert sum(res.series[-1].capital_neutral.values()) == pytest.approx(100.0, abs=0.01)

    by_id = {r.id: r for r in res.narratives}
    assert by_id["l1"].low_data is False  # 3 ok coins
    assert by_id["ai"].low_data is True   # 2 ok coins (< 3)
    assert by_id["meme"].low_data is True  # 1 ok coin (< 3)
    assert by_id["l1"].winsorised_mean is not None
    assert by_id["l1"].median_value is not None
    assert by_id["l1"].matched_cohort_change_pct == pytest.approx(0.0, abs=0.005)


def test_mindshare_v2_route_through_fastapi_app_with_chart_health(isolated_cache, monkeypatch):
    from api.routers import discovery as discovery_router

    monkeypatch.setattr(discovery_router, "utc_today", lambda: date(2026, 12, 17))
    client = TestClient(app)
    resp = client.get("/api/attention/discovery/mindshare", params={"days": 30})
    assert resp.status_code == 200
    body = resp.json()
    assert body["days_requested"] == 30
    assert body["chart_health"] is not None
    assert body["chart_health"]["source"] == "attention_discovery_mindshare"
    assert "wikipedia" in body["sources_used"]
    assert "telegram_channels" in body["sources_used"]
    assert "reddit" in body["sources_used"]  # Q6 B (owner 20-12-26): reddit weight 6, through Monid

    bad = client.get("/api/attention/discovery/mindshare", params={"days": 2})
    assert bad.status_code == 422


def _commit_tg_days(sym: str, pts: list[tuple[date, float]], voices: list[str]) -> None:
    from datetime import UTC, datetime
    from api.data.attention import web_evidence

    for d, v in pts:
        ts = datetime(d.year, d.month, d.day, 12, 0, tzinfo=UTC) + timedelta(days=1)
        web_evidence.commit_points(
            "telegram_channels",
            sym,
            [(d, v, False, "tg", {"voice_sketch": voices})],
            now=ts,
            method="tg-preview",
        )


def test_s1_young_and_low_breadth_coins_excluded_and_matched_ignores_single_day_ok(
    isolated_cache, tmp_path, monkeypatch
):
    """S-1: young, low-breadth, and switched-off coins never move fractional/capital-neutral shares;
    matched change ignores a coin that is ok on only one of the two days."""
    import json
    from api.analytics.attention import narratives
    from api.data.attention import registry, universe_store
    from api.scripts import social_gate

    today = date(2026, 12, 18)
    end = today - timedelta(days=1)  # 2026-12-17
    syms = ["AAA", "BBB", "CCC", "YOUNG", "LOWB", "ONE_DAY"]
    universe_store.write_snapshot(
        today.isoformat(),
        [
            {"id": s.lower(), "symbol": s, "name": s, "rank": i + 1, "volume_24h": 1e9, "market_cap": 1e10}
            for i, s in enumerate(syms)
        ],
    )
    nar_path = tmp_path / "narratives.json"
    nar_path.write_text(
        json.dumps(
            {
                "as_of": end.isoformat(),
                "status": "reviewed",
                "narratives": [
                    {"id": "l1", "name": "Layer 1", "coins": [{"symbol": "AAA", "primary": True}]},
                    {
                        "id": "ai",
                        "name": "AI",
                        "coins": [
                            {"symbol": s, "primary": True}
                            for s in ("BBB", "CCC", "YOUNG", "LOWB", "ONE_DAY")
                        ],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(narratives, "NARRATIVES_PATH", nar_path)
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid: (True, ""))
    probe = tmp_path / "probe.json"
    probe.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(registry, "PROBE_RECORDS_PATH", probe)

    eight_voices = [f"{i:016x}" for i in range(8)]
    two_voices = [f"{i:016x}" for i in range(2)]

    # Baseline ok coins: 40 days of history (window=7 -> window_plus:7 gate = 14 days)
    start40 = end - timedelta(days=39)
    days40 = [start40 + timedelta(days=i) for i in range(40)]
    _commit_tg_days("AAA", [(d, 60.0) for d in days40], eight_voices)
    _commit_tg_days("BBB", [(d, 20.0) for d in days40], eight_voices)
    _commit_tg_days("CCC", [(d, 20.0) for d in days40], eight_voices)

    baseline = mv2.build_mindshare_v2(today, days=7)
    base_by_id = {r.id: r for r in baseline.narratives}
    assert base_by_id["l1"].fractional_share_pct == pytest.approx(60.0, abs=0.01)
    assert base_by_id["ai"].fractional_share_pct == pytest.approx(40.0, abs=0.01)
    assert base_by_id["ai"].matched_cohort_change_pct == pytest.approx(0.0, abs=0.005)
    assert base_by_id["ai"].coins_ok == 2

    # Add YOUNG (10 days < 14 gate, huge value 10000) and LOWB (40 days, 2 voices < 8 floor, huge value 10000)
    days10 = [end - timedelta(days=i) for i in range(9, -1, -1)]
    _commit_tg_days("YOUNG", [(d, 10000.0) for d in days10], eight_voices)
    _commit_tg_days("LOWB", [(d, 10000.0) for d in days40], two_voices)

    with_non_ok = mv2.build_mindshare_v2(today, days=7)
    non_ok_by_id = {r.id: r for r in with_non_ok.narratives}
    assert non_ok_by_id["l1"].fractional_share_pct == pytest.approx(base_by_id["l1"].fractional_share_pct, abs=1e-4)
    assert non_ok_by_id["ai"].fractional_share_pct == pytest.approx(base_by_id["ai"].fractional_share_pct, abs=1e-4)
    assert non_ok_by_id["l1"].capital_neutral_share_pct == pytest.approx(base_by_id["l1"].capital_neutral_share_pct, abs=1e-4)
    assert non_ok_by_id["ai"].capital_neutral_share_pct == pytest.approx(base_by_id["ai"].capital_neutral_share_pct, abs=1e-4)
    assert non_ok_by_id["ai"].coins_ok == 2

    # Add ONE_DAY: reaches 14th day on `end` (ok on day1, young on day0 = end - 6d) with huge value 5000
    days14 = [end - timedelta(days=i) for i in range(13, -1, -1)]
    _commit_tg_days("ONE_DAY", [(d, 5000.0) for d in days14], eight_voices)

    with_one_day = mv2.build_mindshare_v2(today, days=7)
    one_day_ai = next(r for r in with_one_day.narratives if r.id == "ai")
    # ONE_DAY is ok on end (so coins_ok becomes 3), but was young on day0 -> matched cohort ignores it -> 0.00%
    assert one_day_ai.coins_ok == 3
    assert one_day_ai.matched_cohort_change_pct == pytest.approx(0.0, abs=0.005)

    # Switched-off source produces no-data
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid: (False, "disabled by owner"))
    switched_off = mv2.build_mindshare_v2(today, days=7)
    assert switched_off.status == "no-data"
