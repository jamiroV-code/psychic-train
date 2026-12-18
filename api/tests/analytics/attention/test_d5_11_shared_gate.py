"""P5 Step 2 (D5-11): shared per-coin per-day gate for _gather and ok_values_by_day; backfilled points excluded."""
from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta

import pytest

from api.analytics.attention import discovery, mindshare_v2 as mv2, narratives
from api.data.attention import registry, universe_store, web_evidence
from api.scripts import social_gate
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _commit_tg(sym: str, pts: list[tuple[date, float, bool]], voices: list[str]) -> None:
    for d, v, backfilled in pts:
        ts = datetime(d.year, d.month, d.day, 12, 0, tzinfo=UTC) + timedelta(days=1)
        web_evidence.commit_points(
            "telegram_channels",
            sym,
            [(d, v, backfilled, "tg", {"voice_sketch": voices})],
            now=ts,
            method="tg-preview",
        )


def test_backfilled_points_do_not_count_for_gate_in_discovery_or_mindshare(isolated_cache, tmp_path, monkeypatch):
    today = date(2026, 12, 18)
    end = today - timedelta(days=1)
    syms = ["OKCOIN", "BFCOIN", "LOWB"]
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
                    {
                        "id": "ai",
                        "name": "AI",
                        "coins": [{"symbol": s, "primary": True} for s in syms],
                    }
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

    eight = [f"{i:016x}" for i in range(8)]
    two = [f"{i:016x}" for i in range(2)]
    # window=7 -> window_plus:7 gate = 14 clean days
    days15 = [end - timedelta(days=i) for i in range(14, -1, -1)]
    _commit_tg("OKCOIN", [(d, 50.0 + i, False) for i, d in enumerate(days15)], eight)
    # BFCOIN: 10 backfilled + 5 clean -> total 15 stored, only 5 clean (< 14 gate)
    _commit_tg(
        "BFCOIN",
        [(d, 50.0 + i, i < 10) for i, d in enumerate(days15)],
        eight,
    )
    # LOWB: 15 clean days, but only 2 voices (< 8 floor)
    _commit_tg("LOWB", [(d, 50.0 + i, False) for i, d in enumerate(days15)], two)

    v4_cfg = discovery.load_config(discovery.V4_CONFIG_PATH)
    # 1. ok_values_by_day: only OKCOIN passes
    assert end in discovery.ok_values_by_day("telegram_channels", "OKCOIN", v4_cfg, [end], today=today, window=7)
    assert discovery.ok_values_by_day("telegram_channels", "BFCOIN", v4_cfg, [end], today=today, window=7) == {}
    assert discovery.ok_values_by_day("telegram_channels", "LOWB", v4_cfg, [end], today=today, window=7) == {}

    # 2. build_discovery(v4) agrees: OKCOIN is ok, BFCOIN is absent, LOWB is low-breadth (excluded from covered weight)
    disc = discovery.build_discovery(7, today=today, config_path=discovery.V4_CONFIG_PATH)
    coins_by_sym = {c.symbol: c for cat in disc.categories for c in cat.coins}
    assert "OKCOIN" in coins_by_sym
    assert "BFCOIN" not in coins_by_sym
    assert "LOWB" not in coins_by_sym

    # 3. Mindshare v2 agrees: coins_ok == 1 (OKCOIN only)
    ms = mv2.build_mindshare_v2(today, days=7)
    ai = next(r for r in ms.narratives if r.id == "ai")
    assert ai.coins_ok == 1
