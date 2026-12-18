"""WP1 Step 3: shadow_signals runner through real refresh_attention.main (D3-4, AC-8, PL-9)."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from api.analytics.attention import narratives, signal_snapshots
from api.data.attention import registry, store, universe_store
from api.data.attention.types import SourceSeries
from api.scripts import refresh_attention
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _seed_store(isolated_cache, tmp_path, monkeypatch, today: date) -> None:
    """Seed minimal universe + narratives + 100 days of wikipedia & exchange_volume so shadow profiles freeze."""
    probe = tmp_path / "probe_records.json"
    probe.write_text(json.dumps({"wikipedia": {"state": "pass"}, "trends": {"state": "pass"}}), encoding="utf-8")
    monkeypatch.setattr(registry, "PROBE_RECORDS_PATH", probe)

    syms = ["BTC", "ETH", "SOL"]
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
                "as_of": (today - timedelta(days=1)).isoformat(),
                "status": "reviewed",
                "narratives": [
                    {"id": "l1", "name": "Layer 1", "coins": [{"symbol": s, "primary": True} for s in syms]}
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(narratives, "NARRATIVES_PATH", nar_path)

    start = today - timedelta(days=110)
    for sym in syms:
        pts = [(start + timedelta(days=i), 100.0 + i * 0.5) for i in range(110)]
        store.write_series(SourceSeries("wikipedia", sym, pts, "ok"), today=today)
        store.write_series(SourceSeries("exchange_volume", sym, pts, "ok"), today=today)
        store.write_series(SourceSeries("defillama", sym, pts, "ok"), today=today)


def test_shadow_signals_writes_four_profiles_first_write_wins_and_live_untouched(
    isolated_cache, tmp_path, monkeypatch, capsys
):
    today = date(2026, 12, 17)
    _seed_store(isolated_cache, tmp_path, monkeypatch, today)

    rc1 = refresh_attention.main(["--sources", "shadow_signals"], today=today)
    assert rc1 == 0
    out1 = capsys.readouterr().out
    assert "shadow_signals:" in out1

    day_str = (today - timedelta(days=1)).isoformat()
    live_dir = signal_snapshots.snapshot_dir()
    assert not live_dir.exists() or list(live_dir.glob("*.json")) == []

    first_bytes: dict[tuple[str, int], bytes] = {}
    for profile in signal_snapshots.SHADOW_PROFILES:
        pdir = signal_snapshots.shadow_dir(profile)
        for w in signal_snapshots.WINDOWS:
            p = pdir / f"{day_str}_w{w}.json"
            assert p.exists(), f"missing shadow record {p}"
            raw = p.read_bytes()
            rec = json.loads(raw)
            assert rec["profile"] == profile
            assert rec["weights_version"] == 4
            first_bytes[(profile, w)] = raw

    # Re-run: first write wins (file bytes identical)
    rc2 = refresh_attention.main(["--sources", "shadow_signals"], today=today)
    assert rc2 == 0
    out2 = capsys.readouterr().out
    assert "exists" in out2
    for (profile, w), raw in first_bytes.items():
        p = signal_snapshots.shadow_dir(profile) / f"{day_str}_w{w}.json"
        assert p.read_bytes() == raw
    assert not live_dir.exists() or list(live_dir.glob("*.json")) == []


def test_shadow_signals_dry_run_writes_nothing(isolated_cache, capsys):
    rc = refresh_attention.main(["--dry-run", "--sources", "shadow_signals"], today=date(2026, 12, 17))
    assert rc == 0
    out = capsys.readouterr().out
    assert "shadow_signals: dry run" in out
    for profile in signal_snapshots.SHADOW_PROFILES:
        assert not signal_snapshots.shadow_dir(profile).exists()
