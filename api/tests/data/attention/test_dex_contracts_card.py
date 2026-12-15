"""Tests for dex-contracts batch card in llm_onboarding_* and dex_activity wiring (WP5 steps 36-38, catch 1)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from api.data.attention import (
    llm_onboarding_overlay as ov,
    llm_onboarding_run as run_mod,
    llm_onboarding_store as st,
    llm_onboarding_telegram as tg,
    onboarding_store,
    web_evidence,
)
from api.data.pair_trading import sources
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_net(monkeypatch):
    deny_network(monkeypatch)


def _sample_proposal(n_items: int = 2, batch_id: str = "dex-20261215") -> dict:
    return {
        "batch_id": batch_id,
        "unmapped": 0,
        "items": [
            {
                "symbol": f"TOK{i}",
                "coin_id": f"token-{i}",
                "chain": "ethereum",
                "address": f"0x{i:040x}",
                "liquidity_usd": 100_000.0 + i * 1000.0,
                "price_diff_pct": 1.2,
            }
            for i in range(n_items)
        ],
    }


def _dummy_runner(now: datetime, mode: str = "live") -> run_mod.Runner:
    settings = SimpleNamespace(
        mode=mode,
        picker_page_size=8,
        approval_ttl_days=7,
    )
    runner = object.__new__(run_mod.Runner)
    runner.d = SimpleNamespace(settings=settings, settings_loader=None, clock=lambda: now, alert=lambda _: None, api=None, chat_id=None)
    runner._alerted = set()
    runner.names = lambda: {"ai": "AI"}
    runner.offered = lambda: [("ai", "AI")]
    return runner


def test_kind_dex_contracts_is_a_known_store_kind():
    assert "dex-contracts" in st.KINDS


def test_one_open_record_per_batch_and_a_rejected_batch_can_be_redrafted_once_data_changes(isolated_cache):
    now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
    rec = st.create("dex-contracts", "dex-20261215", now=now, mode="live", proposal=_sample_proposal())
    assert st.subject(rec) == "dex-20261215"
    assert st.open_for("dex-contracts", "dex-20261215") is not None

    st.transition(rec, "sent", actor="system", reason="sent", now=now)
    st.transition(rec, "rejected", actor="owner", reason="bad", now=now)
    assert st.open_for("dex-contracts", "dex-20261215") is None

    rec2 = st.create("dex-contracts", "dex-20261216", now=now + timedelta(days=1), mode="live", proposal=_sample_proposal(batch_id="dex-20261216"))
    assert st.open_for("dex-contracts", "dex-20261216") is not None
    assert rec2["id"] != rec["id"]


def test_render_lists_each_line_within_the_telegram_limit(isolated_cache):
    now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
    rec = st.create("dex-contracts", "dex-big", now=now, mode="live", proposal=_sample_proposal(n_items=120, batch_id="dex-big"))
    runner = _dummy_runner(now)
    text, kb = tg.render(rec, runner)
    assert len(text) <= 4096
    assert "dex-big" in text
    assert "120" in text
    assert "and " in text and " more" in text
    assert "inline_keyboard" in kb


def test_approve_applies_all_entries_in_one_apply_all(isolated_cache):
    now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
    rec = st.create("dex-contracts", "dex-20261215", now=now, mode="live", proposal=_sample_proposal(n_items=3))
    st.transition(rec, "sent", actor="system", reason="sent", now=now)
    st.transition(rec, "approved", actor="owner", reason="ok", now=now)
    runner = _dummy_runner(now, mode="live")
    out = runner.apply_decision(rec)
    assert out["state"] == "applied"
    doc = ov.read_approved(ov.COIN_METADATA)
    assert set(doc["entries"].keys()) == {"TOK0", "TOK1", "TOK2"}


def test_reject_writes_nothing(isolated_cache):
    now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
    rec = st.create("dex-contracts", "dex-20261215", now=now, mode="live", proposal=_sample_proposal())
    st.transition(rec, "sent", actor="system", reason="sent", now=now)
    st.transition(rec, "rejected", actor="owner", reason="no", now=now)
    runner = _dummy_runner(now, mode="live")
    out = runner.apply_decision(rec)
    assert out["state"] == "rejected"
    assert ov.read_approved(ov.COIN_METADATA) is None


def test_shadow_mode_records_would_apply_only(isolated_cache):
    now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
    rec = st.create("dex-contracts", "dex-20261215", now=now, mode="shadow", proposal=_sample_proposal())
    st.transition(rec, "sent", actor="system", reason="sent", now=now)
    st.transition(rec, "approved", actor="owner", reason="ok", now=now)
    runner = _dummy_runner(now, mode="shadow")
    out = runner.apply_decision(rec)
    assert out["state"] == "recorded_shadow"
    assert ov.read_approved(ov.COIN_METADATA) is None


def test_an_expired_batch_applies_nothing(isolated_cache):
    now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
    rec = st.create(
        "dex-contracts",
        "dex-20261215",
        now=now,
        mode="live",
        proposal=_sample_proposal(),
        expires_at=st.now_iso(now - timedelta(hours=1)),
    )
    st.transition(rec, "sent", actor="system", reason="sent", now=now)
    st.transition(rec, "approved", actor="owner", reason="late", now=now)
    runner = _dummy_runner(now, mode="live")
    out = runner.apply_decision(rec)
    assert out["state"] == "failed"
    assert ov.read_approved(ov.COIN_METADATA) is None


def test_existing_kinds_render_and_apply_as_before(isolated_cache):
    now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
    rec = st.create(
        "definition",
        "ai",
        now=now,
        mode="live",
        proposal={"definition": "AI tokens", "evidence": [{"symbol": "FET", "quote": "AI network"}]},
    )
    runner = _dummy_runner(now, mode="live")
    text, kb = tg.render(rec, runner)
    assert "AI tokens" in text
    assert "inline_keyboard" in kb
    st.transition(rec, "sent", actor="system", reason="sent", now=now)
    st.transition(rec, "approved", actor="owner", reason="ok", now=now)
    out = runner.apply_decision(rec)
    assert out["state"] == "applied"


def test_no_text_of_any_model_is_involved(isolated_cache):
    now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
    rec = st.create("dex-contracts", "dex-20261215", now=now, mode="live", proposal=_sample_proposal())
    assert rec["provider"] is None
    assert rec["model"] is None


def test_dex_activity_step_creates_one_batch_card_through_the_real_store(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import dex_activity

    rows = json.loads(Path(sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in rows.get("sources", []):
        if row.get("id") == "dexscreener-pairs":
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = True
            row["approval"] = {"status": "approved", "date": "2026-12-14", "scope": scope, "record_ref": "test"}
    p = tmp_path / "sources.json"
    p.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))

    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    web_evidence.commit_point("close_1d", "UNI", date(2026, 12, 14), 10.0, now=now, method="test", positive=True)
    onboarding_store.write_json(
        "dex_platforms.json",
        {
            "complete": True,
            "as_of": today.isoformat(),
            "coins": {
                "uniswap": {"symbol": "UNI", "asset_platform_id": "ethereum", "platforms": {"ethereum": "0xUniEth"}}
            },
        },
    )
    pair = {
        "chainId": "ethereum",
        "pairAddress": "0xp1",
        "baseToken": {"address": "0xUniEth"},
        "quoteToken": {"address": "0xUSDC"},
        "priceUsd": "10.0",
        "liquidity": {"usd": 200_000.0},
        "txns": {"h24": {"buys": 30, "sells": 20}},
    }
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=[pair], headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        line1 = dex_activity.run(["UNI"], client, today, lambda _: None, now=now)
        line2 = dex_activity.run(["UNI"], client, today, lambda _: None, now=now)

    assert "proposal=sent" in line1
    assert "proposal=open" in line2
    recs = [r for r in st.all_records() if r["kind"] == "dex-contracts"]
    assert len(recs) == 1
