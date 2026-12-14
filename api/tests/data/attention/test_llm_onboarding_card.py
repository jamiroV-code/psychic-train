"""Unified Telegram card rendering, class buttons first, callback budget, no-verdict check (AC-B7, OT-20)."""
from __future__ import annotations

import pytest

from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_store as st
from api.data.attention import llm_onboarding_telegram as tg
from api.data.pair_trading import collector
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network
from api.tests.pair_trading import no_verdict


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache, tmp_path):
    deny_network(monkeypatch)
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_onboarding")
    ov.reset_caches()
    f.approve_definitions("layer-1", "defi", "privacy")
    yield
    ov.reset_caches()


def _enrichment(markets=None, slug="qqqx-proto", contracts=None, repos=None) -> dict:
    return {
        "coin_id": f.CID,
        "symbol": f.SYM,
        "class": "normal",
        "coingecko_usd": 2.0,
        "defillama_slug": slug,
        "contracts": contracts if contracts is not None else [
            {"chain": "ethereum", "address": "0xabc123", "origin": "coingecko", "verified": False},
        ],
        "repos": repos if repos is not None else [
            {"url": "https://github.com/qqqx/core", "origin": "coingecko", "verified": False},
        ],
        "markets": markets if markets is not None else [
            {
                "source_id": "binance-spot",
                "market": "QQQXUSDT",
                "kind": "spot",
                "quote": "USDT",
                "multiplier": 1,
                "status": "verified",
                "evidence": {"method": "venue-field", "ref": "exchangeInfo", "checked_at": "2026-12-08"},
                "price_diff_pct": 1.25,
            },
        ],
        "read_at": "2026-12-08T07:40:00Z",
    }


def _coin_rec(r, *, class_pending: bool = False, enrichment=None, proposal=None) -> dict:
    rec = st.create(
        "coin", f.SYM, now=r.now(), mode="live", coingecko_id=f.CID, name=f.NAME,
        member_since="2026-11-20", class_pending=class_pending,
        provider="cloudflare-qwen", model="@cf/qwen/qwen3.8-27b",
    )
    st.update(
        rec,
        proposal=proposal or f.coin_proposal(),
        validation={"passed": ["V1", "V3", "V4"], "flags": ["class-agrees"], "dropped_parts": [],
                    "trends_verdict": "use-term", "trends_state": "confirmed"},
        enrichment=enrichment,
        expires_at="2026-12-15T12:00:00Z",
    )
    return st.load(rec["id"])


def test_unified_card_golden_with_markets_data_and_optional_parts():
    r = f.runner("live", api=f.FakeApi())
    rec = _coin_rec(r, enrichment=_enrichment())
    text, markup = tg.render_proposal(rec, r)
    assert f"Narrative proposal {rec['id']}" in text
    assert "binance-spot QQQXUSDT" in text
    assert "+1.25% vs CoinGecko" in text
    assert "qqqx-proto" in text
    assert "from CoinGecko, unverified" in text
    labels = [b["text"] for row in markup["inline_keyboard"] for b in row]
    assert labels == ["Approve All", "Edit Narrative", "Approve Narrative Only", "Reject / Exclude"]


def test_card_for_unknown_class_shows_class_buttons_only_first():
    r = f.runner("live", api=f.FakeApi())
    rec = _coin_rec(r, class_pending=True, enrichment=_enrichment())
    _, markup = tg.render_proposal(rec, r)
    labels = [b["text"] for row in markup["inline_keyboard"] for b in row]
    datas = [b["callback_data"] for row in markup["inline_keyboard"] for b in row]
    assert "Confirm normal" in labels
    assert any(d.startswith(f"nl:cn:{rec['id']}:") for d in datas)
    for code in ("st", "wr", "cm", "tf"):
        assert any(d.endswith(f":{code}") and f":cx:{rec['id']}:" in d for d in datas)
    assert "Approve All" not in labels


def test_card_warns_when_no_proposed_market_is_on_a_collected_venue(monkeypatch):
    monkeypatch.setattr(collector, "collected_sources", lambda rows=None: {"binance-spot"})
    r = f.runner("live", api=f.FakeApi())
    rec = _coin_rec(r, enrichment=_enrichment(markets=[{
        "source_id": "hyperliquid-perp",
        "market": "QQQX",
        "kind": "perp",
        "quote": "USD",
        "multiplier": 1,
        "status": "verified",
        "evidence": {"method": "venue-field", "ref": "meta", "checked_at": "2026-12-08"},
    }]))
    text, _ = tg.render_proposal(rec, r)
    assert "no proposed market is on a collected" in text.lower()


def test_hyperliquid_row_says_no_bars_are_collected_on_this_venue():
    r = f.runner("live", api=f.FakeApi())
    rec = _coin_rec(r, enrichment=_enrichment(markets=[{
        "source_id": "hyperliquid-perp",
        "market": "QQQX",
        "kind": "perp",
        "quote": "USD",
        "multiplier": 1,
        "status": "verified",
        "evidence": {"method": "venue-field", "ref": "meta", "checked_at": "2026-12-08"},
    }]))
    text, _ = tg.render_proposal(rec, r)
    assert "no bars" in text.lower()


def test_every_line_after_the_header_uses_the_dash_prefix_so_trimming_keeps_the_buttons():
    r = f.runner("live", api=f.FakeApi())
    rec = _coin_rec(r, enrichment=_enrichment())
    text, markup = tg.render_proposal(rec, r)
    lines = text.splitlines()
    assert lines[0].startswith("Narrative proposal ")
    # Every body line between header and model footer uses '- '
    for ln in lines[1:-1]:
        assert ln.startswith("- "), f"body line missing '- ' prefix: {ln!r}"
    assert markup["inline_keyboard"]


def test_text_stays_within_4096_with_30_quotes_and_8_markets():
    r = f.runner("live", api=f.FakeApi())
    prop = f.coin_proposal()
    prop["primary_narrative"]["evidence"] = [
        {"source": "coingecko", "quote": f"Quote {i}: " + "A" * 180} for i in range(30)
    ]
    mkts = [
        {
            "source_id": "binance-spot",
            "market": f"QQQX{i}USDT",
            "kind": "spot",
            "quote": "USDT",
            "multiplier": 1,
            "status": "verified",
            "evidence": {"method": "venue-field", "ref": "exchangeInfo", "checked_at": "2026-12-08"},
            "price_diff_pct": 0.5,
        }
        for i in range(8)
    ]
    rec = _coin_rec(r, enrichment=_enrichment(markets=mkts), proposal=prop)
    text, markup = tg.render_proposal(rec, r)
    assert len(text) <= 4096
    assert markup["inline_keyboard"]


def test_every_callback_data_fullmatches_CB_RE_and_is_at_most_64_bytes():
    r = f.runner("live", api=f.FakeApi())
    for pending in (False, True):
        rec = _coin_rec(r, class_pending=pending, enrichment=_enrichment())
        _, markup = tg.render_proposal(rec, r)
        for row in markup["inline_keyboard"]:
            for btn in row:
                data = btn["callback_data"]
                assert len(data.encode("utf-8")) <= 64
                assert tg.CB_RE.fullmatch(data), f"callback_data failed CB_RE: {data!r}"


def test_no_verdict_words_on_the_card():
    r = f.runner("live", api=f.FakeApi())
    rec = _coin_rec(r, enrichment=_enrichment())
    text, _ = tg.render_proposal(rec, r)
    # Market and data lines carry zero VALUE_WORDS from Pair Trading no_verdict
    market_lines = "\n".join(
        ln for ln in text.splitlines()
        if any(k in ln for k in ("binance-spot", "Data:", "Warning:", "Markets:"))
    ).lower()
    hits = [w for w in no_verdict.VALUE_WORDS if w in market_lines]
    assert hits == []
    # Whole card carries no trading-advice words
    for w in ("bullish", "bearish", "recommend", "verdict", "rating", "buying", "selling", "dumping", "accumulation"):
        assert w not in text.lower()


def test_unverified_contracts_and_repos_are_marked_from_coingecko_unverified():
    r = f.runner("live", api=f.FakeApi())
    rec = _coin_rec(r, enrichment=_enrichment())
    text, _ = tg.render_proposal(rec, r)
    assert "from CoinGecko, unverified" in text


def test_snapshot_not_live_data_is_what_the_card_shows():
    from api.data.attention import onboarding_store

    r = f.runner("live", api=f.FakeApi())
    rec = _coin_rec(r, enrichment=_enrichment(slug="snap-slug-1"))
    # Mutate live enrichment.json after snapshot was stored on rec
    onboarding_store.write_json("enrichment.json", {
        "schema": "coin-enrichment-v1",
        "coins": {f.CID: _enrichment(slug="newer-live-slug-2")},
    })
    text, _ = tg.render_proposal(rec, r)
    assert "snap-slug-1" in text and "newer-live-slug-2" not in text


def test_pair_card_has_approve_and_reject_only():
    r = f.runner("live", api=f.FakeApi())
    rec = st.create("pair", f.SYM, now=r.now(), mode="live", coingecko_id=f.CID,
                    member_since="2026-11-20", enrichment=_enrichment(),
                    proposal={"markets": _enrichment()["markets"]})
    text, markup = tg.render(rec, r)
    assert "binance-spot QQQXUSDT" in text
    labels = [b["text"] for row in markup["inline_keyboard"] for b in row]
    assert labels == ["Approve", "Reject…"]
