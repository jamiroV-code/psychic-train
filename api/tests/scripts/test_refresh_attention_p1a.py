"""Tests for perp_oi and dex_activity registration & gating in refresh_attention (WP6 steps 41-42, AC-18, AC-19)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx
import pytest

from api.data.attention import dex_activity, perp_oi
from api.data.pair_trading import sources
from api.scripts import refresh_attention, social_gate
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _approved_sources(tmp_path: Path, monkeypatch, *, status: str = "approved", collect: bool = True):
    doc = json.loads(Path(sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in doc.get("sources", []):
        if row.get("id") in ("binance-usdm-activity", "hyperliquid-activity", "dexscreener-pairs"):
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = collect
            if status == "approved":
                row["approval"] = {"status": "approved", "date": "2026-12-14", "scope": scope, "record_ref": "test"}
            else:
                row["approval"] = {"status": status, "date": None, "scope": scope, "record_ref": None}
    p = tmp_path / "sources.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))


def test_runners_hold_perp_oi_and_dex_activity():
    assert "perp_oi" in refresh_attention.RUNNERS
    assert "dex_activity" in refresh_attention.RUNNERS
    assert refresh_attention.RUNNERS["perp_oi"].__name__ == "_run_perp_oi"
    assert refresh_attention.RUNNERS["dex_activity"].__name__ == "_run_dex_activity"


def test_both_names_are_onboarding_style_steps_that_never_decide_the_exit_code():
    for name in ("perp_oi", "dex_activity"):
        assert name in refresh_attention.ONBOARDING_STEPS
        assert name in refresh_attention.NO_COINGECKO_STEPS


def test_main_dispatches_perp_oi_with_symbols_client_today_sleep(isolated_cache, monkeypatch, capsys):
    seen = []

    def spy_run(symbols, client, today, sleep):
        seen.append((list(symbols), client, today, sleep))
        return "ok binance=0/0 hl=0/0 context=0 na=0 stopped=none"

    monkeypatch.setattr(social_gate, "source_enabled", lambda sid, **kw: (True, "enabled by owner"))
    monkeypatch.setattr(perp_oi, "run", spy_run)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=[]))
    today = date(2026, 12, 15)
    noop = lambda _: None
    with httpx.Client(transport=transport) as client:
        rc = refresh_attention.main(["--sources", "perp_oi", "--symbols", "BTC,ETH"], client=client, today=today, sleep=noop)
    assert rc == 0
    out = capsys.readouterr().out
    assert "perp_oi: ok binance=0/0" in out
    assert len(seen) == 1
    assert seen[0][0] == ["BTC", "ETH"]
    assert seen[0][1] is client
    assert seen[0][2] == today


def test_main_dispatches_dex_activity_the_same_way(isolated_cache, monkeypatch, capsys):
    seen = []

    def spy_run(symbols, client, today, sleep):
        seen.append((list(symbols), client, today, sleep))
        return "ok coins=0/0 pools=0 na=0 stopped=none proposal=none"

    monkeypatch.setattr(social_gate, "source_enabled", lambda sid, **kw: (True, "enabled by owner"))
    monkeypatch.setattr(dex_activity, "run", spy_run)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=[]))
    today = date(2026, 12, 15)
    with httpx.Client(transport=transport) as client:
        rc = refresh_attention.main(["--sources", "dex_activity", "--symbols", "UNI"], client=client, today=today, sleep=lambda _: None)
    assert rc == 0
    out = capsys.readouterr().out
    assert "dex_activity: ok coins=0/0" in out
    assert seen[0][0] == ["UNI"]
    assert seen[0][1] is client
    assert seen[0][2] == today


def test_dry_run_prints_the_two_names_and_fetches_nothing(isolated_cache, capsys):
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        rc = refresh_attention.main(["--sources", "perp_oi,dex_activity", "--dry-run"], client=client, today=date(2026, 12, 15))
    assert rc == 0
    out = capsys.readouterr().out
    assert "perp_oi" in out and "dex_activity" in out
    assert calls == []


def test_an_exception_in_a_runner_prints_unavailable_error_class_only(isolated_cache, monkeypatch, capsys):
    monkeypatch.setattr(social_gate, "source_enabled", lambda sid, **kw: (True, "enabled by owner"))

    def boom(*a, **kw):
        raise RuntimeError("secret-detail-must-not-leak")

    monkeypatch.setattr(perp_oi, "run", boom)
    rc = refresh_attention.main(["--sources", "perp_oi", "--symbols", "BTC"], today=date(2026, 12, 15), sleep=lambda _: None)
    assert rc == 0
    out = capsys.readouterr().out
    assert "perp_oi: unavailable RuntimeError" in out
    assert "secret-detail-must-not-leak" not in out


# --- Step 42: Defence-in-depth gate re-check inside runners ---


def test_runner_skips_when_the_switch_is_off_and_makes_no_request(isolated_cache, capsys):
    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        rc = refresh_attention.main(["--sources", "perp_oi,dex_activity", "--symbols", "BTC"], client=client, today=date(2026, 12, 15), sleep=lambda _: None)
    assert rc == 0
    out = capsys.readouterr().out
    assert "perp_oi: skipped disabled by owner" in out
    assert "dex_activity: skipped disabled by owner" in out
    assert calls == []


def test_runner_skips_when_the_terms_row_is_pending(isolated_cache, tmp_path, monkeypatch, capsys):
    _approved_sources(tmp_path, monkeypatch, status="pending", collect=False)
    toggles = tmp_path / "toggles.json"
    toggles.write_text(json.dumps({"attention_perp_oi": True, "attention_dex_activity": True}), encoding="utf-8")
    monkeypatch.setattr("api.data.dataset_registry.default_toggles_path", lambda: toggles)

    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        rc = refresh_attention.main(["--sources", "perp_oi,dex_activity", "--symbols", "BTC"], client=client, today=date(2026, 12, 15), sleep=lambda _: None)
    assert rc == 0
    out = capsys.readouterr().out
    assert "perp_oi: skipped no terms record" in out
    assert "dex_activity: skipped no terms record" in out
    assert calls == []


def test_runner_skips_when_the_row_is_approved_but_collect_scope_is_false(isolated_cache, tmp_path, monkeypatch, capsys):
    _approved_sources(tmp_path, monkeypatch, status="approved", collect=False)
    toggles = tmp_path / "toggles.json"
    toggles.write_text(json.dumps({"attention_dex_activity": True}), encoding="utf-8")
    monkeypatch.setattr("api.data.dataset_registry.default_toggles_path", lambda: toggles)

    calls = []
    transport = httpx.MockTransport(lambda req: (calls.append(req.url), httpx.Response(200, json=[]))[1])
    with httpx.Client(transport=transport) as client:
        rc = refresh_attention.main(["--sources", "dex_activity", "--symbols", "BTC"], client=client, today=date(2026, 12, 15), sleep=lambda _: None)
    assert rc == 0
    out = capsys.readouterr().out
    assert "dex_activity: skipped no terms record" in out
    assert calls == []
