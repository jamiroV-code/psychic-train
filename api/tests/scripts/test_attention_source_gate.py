"""Tests for per-source owner switch in api.scripts.social_gate (WP6 step 40, AC-16, AC-18, A-02)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from api.data.pair_trading import sources
from api.scripts import social_gate
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _write_sources_file(tmp_path: Path, approvals: dict[str, tuple[str, bool]]) -> Path:
    doc = json.loads(Path(sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in doc.get("sources", []):
        sid = row.get("id")
        if sid in approvals:
            status, collect = approvals[sid]
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = collect
            if status == "approved":
                row["approval"] = {
                    "status": "approved",
                    "date": "2026-12-14",
                    "scope": scope,
                    "record_ref": "owner-approval-test",
                }
            else:
                row["approval"] = {
                    "status": status,
                    "date": None,
                    "scope": scope,
                    "record_ref": None,
                }
    p = tmp_path / "sources.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def _write_toggles(tmp_path: Path, data: dict) -> Path:
    p = tmp_path / "system_toggles.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_off_by_default_exit_3_and_one_line(isolated_cache, capsys):
    for sys_id in ("attention_perp_oi", "attention_dex_activity"):
        rc = social_gate.main(["--system", sys_id])
        out = capsys.readouterr().out
        assert rc == social_gate.DISABLED_EXIT == 3
        assert len(out.strip().splitlines()) == 1


def test_toggle_on_without_an_approved_terms_row_stays_off(isolated_cache, tmp_path, monkeypatch):
    p = _write_sources_file(tmp_path, {"binance-usdm-activity": ("pending", False),
                                       "hyperliquid-activity": ("pending", False), "dexscreener-pairs": ("pending", False)})
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))
    toggles = _write_toggles(tmp_path, {"attention_perp_oi": True, "attention_dex_activity": True})
    enabled_p, _ = social_gate.source_enabled("attention_perp_oi", toggles_path=toggles)
    enabled_d, _ = social_gate.source_enabled("attention_dex_activity", toggles_path=toggles)
    assert enabled_p is False
    assert enabled_d is False


def test_the_real_committed_sources_json_permits_collect_only_for_all_three_rows():
    """Owner terms decision 2026-12-20 (v4 switch): collect only, nothing displayed or retained raw."""
    rows = sources.load()
    for sid in ("binance-usdm-activity", "hyperliquid-activity", "dexscreener-pairs"):
        assert sources.permits(sid, "collect", rows) is True, sid
        assert sources.permits(sid, "display", rows) is False, sid


def test_toggle_on_with_all_rows_approved_exits_0(isolated_cache, tmp_path, monkeypatch, capsys):
    p = _write_sources_file(
        tmp_path,
        {
            "binance-usdm-activity": ("approved", True),
            "hyperliquid-activity": ("approved", True),
            "dexscreener-pairs": ("approved", True),
        },
    )
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))
    toggles = _write_toggles(tmp_path, {"attention_perp_oi": True, "attention_dex_activity": True})

    en_p, _ = social_gate.source_enabled("attention_perp_oi", toggles_path=toggles)
    en_d, _ = social_gate.source_enabled("attention_dex_activity", toggles_path=toggles)
    assert en_p is True
    assert en_d is True

    monkeypatch.setattr("api.data.dataset_registry.default_toggles_path", lambda: toggles)
    assert social_gate.main(["--system", "attention_perp_oi"]) == 0
    assert social_gate.main(["--system", "attention_dex_activity"]) == 0
    capsys.readouterr()


def test_approved_row_with_collect_scope_false_stays_off(isolated_cache, tmp_path, monkeypatch):
    p = _write_sources_file(tmp_path, {"dexscreener-pairs": ("approved", False)})
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))
    toggles = _write_toggles(tmp_path, {"attention_dex_activity": True})
    en, _ = social_gate.source_enabled("attention_dex_activity", toggles_path=toggles)
    assert en is False


def test_one_source_does_not_enable_the_other(isolated_cache, tmp_path, monkeypatch):
    p = _write_sources_file(
        tmp_path,
        {
            "binance-usdm-activity": ("approved", True),
            "hyperliquid-activity": ("approved", True),
            "dexscreener-pairs": ("approved", True),
        },
    )
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))
    toggles = _write_toggles(tmp_path, {"attention_perp_oi": True})
    assert social_gate.source_enabled("attention_perp_oi", toggles_path=toggles)[0] is True
    assert social_gate.source_enabled("attention_dex_activity", toggles_path=toggles)[0] is False


def test_removing_the_toggle_turns_it_off(isolated_cache, tmp_path, monkeypatch):
    p = _write_sources_file(tmp_path, {"dexscreener-pairs": ("approved", True)})
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))
    toggles = _write_toggles(tmp_path, {"attention_dex_activity": True})
    assert social_gate.source_enabled("attention_dex_activity", toggles_path=toggles)[0] is True
    toggles.write_text("{}", encoding="utf-8")
    assert social_gate.source_enabled("attention_dex_activity", toggles_path=toggles)[0] is False


def test_mysite_collector_exit_codes_unchanged(isolated_cache, capsys):
    rc = social_gate.main([])
    out = capsys.readouterr().out
    assert rc == 3
    assert "social steps:" in out


def test_output_never_prints_a_value(isolated_cache, tmp_path, monkeypatch, capsys):
    secret = "SUPER_SECRET_TOKEN_XYZ"
    monkeypatch.setenv("X_BEARER_TOKEN", secret)
    monkeypatch.setenv("PAIR_TRADING_COINGECKO_DEMO_KEY", secret)
    social_gate.main(["--system", "attention_perp_oi"])
    out = capsys.readouterr().out
    assert secret not in out
