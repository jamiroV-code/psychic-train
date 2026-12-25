"""Source registry and approval gate (REF section 6, C-12): fail closed, no client before approval."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from api.data.pair_trading import sources

PROBE_IDS = {"coingecko-coin-detail", "binance-spot-instruments", "binance-usdm-instruments", "bybit-instruments",
             "hyperliquid-meta"}
UNLOCK_STAGE1_IDS = {"coingecko-supply", "coingecko-coin-profile", "curated-unlock-schedules", "unlock-page-watch",
                     "xrpl-escrow"}
PHASE04_APPROVED_IDS = {"coingecko-tickers", "coingecko-derivatives"}        # Phase 04 CG1 (shared entry R-1)
PHASE08_APPROVED_IDS = {"coingecko-market-chart", "coingecko-global", "coingecko-categories"}   # Phase 08 CG1 (R-1)
PHASE06_S2B_APPROVED_IDS = {"bybit-margin", "coingecko-treasury"}       # Phase 06 Stage 2b (R-1, CR-P06-2B)
PHASE05A_APPROVED_IDS = {"bybit-announcements", "bybit-instrument-changes", "status-kraken", "status-coinbase",   # 05a
                         "status-solana", "status-base", "status-arbitrum"}   # (CR-P05-1, R-1; optimism: 05b Q-B7)
PHASE05B_APPROVED_IDS = {"sec-press", "sec-filings", "sec-submissions", "fed-press", "fed-speeches",   # Phase 05b
                         "cftc-press", "bls-latest", "ecb-press", "gdelt-crypto", "rekt-news",          # (CR-P05-11)
                         "github-releases", "github-advisories", "snapshot-governance"}               # (R-1, G-b)
NARRATIVE_P1B_APPROVED_IDS = {"telegram-preview", "news-feeds", "discourse-forums", "hn-algolia"}  # P1b (OH-P1b-06)
NARRATIVE_P1C_APPROVED_IDS = {"binance-vision-archive", "defillama-dex-volume"}  # P1c (OH-P1c-1)
NARRATIVE_V4_APPROVED_IDS = {"binance-usdm-activity", "hyperliquid-activity", "dexscreener-pairs", "github-graphql",
                             "youtube-data-api", "neynar", "monid"}  # owner terms decision 2026-12-20 (v4 switch)
V0A_APPROVED_IDS = {"binance-option-marks"}  # Step V V-0a terms line (owner 2026-12-25)


def _row(sid, status="pending", **scope):
    sc = {"collect": False, "retain": False, "display": False, "retain_raw": False, **scope}
    return {"id": sid, "label": sid.title(), "family": "bars", "hosts": ["example.org"], "docs_url": None,
            "key_required": False, "phase": "02",
            "approval": {"status": status, "date": "2026-11-17" if status == "approved" else None, "scope": sc,
                         "record_ref": "test" if status == "approved" else None},
            "stale_after_seconds": 3600}


def _write(tmp_path, monkeypatch, rows):
    p = tmp_path / "sources-test.json"
    p.write_text(json.dumps({"sources": rows}))
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(p))
    return p


def test_real_file_rows_pending_except_probe_and_internal():
    rows = sources.load()
    approved = {sid for sid, r in rows.items() if r.approval["status"] == "approved"}
    assert UNLOCK_STAGE1_IDS <= approved
    approved -= UNLOCK_STAGE1_IDS
    assert PHASE04_APPROVED_IDS <= approved                                 # Phase 04 CG1 (R-1)
    approved -= PHASE04_APPROVED_IDS                                        # Phase 04 CG1 (R-1)
    assert PHASE08_APPROVED_IDS <= approved                                 # Phase 08 CG1 (R-1)
    approved -= PHASE08_APPROVED_IDS                                        # Phase 08 CG1 (R-1)
    assert PHASE06_S2B_APPROVED_IDS <= approved                             # Phase 06 Stage 2b (R-1)
    approved -= PHASE06_S2B_APPROVED_IDS                                    # Phase 06 Stage 2b (R-1)
    assert PHASE05A_APPROVED_IDS <= approved                                # Phase 05a (CR-P05-1)
    approved -= PHASE05A_APPROVED_IDS                                       # Phase 05a (CR-P05-1)
    for sid in PHASE05A_APPROVED_IDS:                                       # Phase 05a (CR-P05-1)
        assert rows[sid].approval["date"] == "2026-12-09" and not rows[sid].key_required      # Phase 05a
        assert rows[sid].approval["scope"] == {"collect": True, "retain": True, "display": True,     # Phase 05a
                                               "retain_raw": False}                                 # Phase 05a
    assert PHASE05B_APPROVED_IDS <= approved                                # Phase 05b (CR-P05-11)
    approved -= PHASE05B_APPROVED_IDS                                       # Phase 05b (CR-P05-11)
    assert NARRATIVE_P1B_APPROVED_IDS <= approved                           # P1b (OH-P1b-06, owner 2026-12-16)
    approved -= NARRATIVE_P1B_APPROVED_IDS                                  # P1b (OH-P1b-06)
    for sid in NARRATIVE_P1B_APPROVED_IDS:
        assert rows[sid].approval["scope"] == {"collect": True, "retain": False, "display": False, "retain_raw": False}
    assert NARRATIVE_P1C_APPROVED_IDS <= approved                           # P1c (OH-P1c-1, owner 2026-12-16)
    approved -= NARRATIVE_P1C_APPROVED_IDS                                  # P1c (OH-P1c-1)
    for sid in NARRATIVE_P1C_APPROVED_IDS:
        assert rows[sid].approval["scope"] == {"collect": True, "retain": False, "display": False, "retain_raw": False}
    assert NARRATIVE_V4_APPROVED_IDS <= approved                            # v4 switch (owner 2026-12-20)
    approved -= NARRATIVE_V4_APPROVED_IDS
    for sid in NARRATIVE_V4_APPROVED_IDS:
        assert rows[sid].approval["scope"] == {"collect": True, "retain": False, "display": False, "retain_raw": False}
    assert V0A_APPROVED_IDS <= approved                                     # Step V V-0a (owner 2026-12-25)
    approved -= V0A_APPROVED_IDS
    for sid in PHASE05B_APPROVED_IDS:                                       # Phase 05b (CR-P05-11)
        r = rows[sid]                                                       # Phase 05b
        assert (r.phase, r.approval["date"], r.key_required) == ("05", "2026-12-09", False)      # Phase 05b
        assert r.approval["scope"] == {"collect": True, "retain": True, "display": True,          # Phase 05b
                                       "retain_raw": False}                                      # Phase 05b
    assert rows["status-optimism"].approval["status"] == "pending"                         # Phase 05b (Q-B7)
    assert rows["okx-announcements"].approval["status"] == "rejected"                      # Phase 05a (CR-P05-1)
    assert rows["bithumb-announcements"].approval["status"] == "rejected"                  # Phase 05a (Q1)
    assert {rows[s].approval["status"] for s in ("kucoin-announcements", "bitget-announcements")} == {"pending"}
    assert rows["bybit-instruments"].approval["scope"]["display"] is False                 # Phase 05a: not widened
    assert rows["bybit-margin"].approval["scope"] == {"collect": True, "retain": True,     # Phase 06 Stage 2b
                                                      "display": True, "retain_raw": False}
    assert not rows["bybit-margin"].key_required and rows["coingecko-treasury"].key_required  # Phase 06 Stage 2b
    assert rows["coingecko-treasury"].stale_after_seconds == 86400                         # Phase 06 Stage 2b
    assert rows["okx-margin"].approval["status"] == "rejected"                              # Phase 06 Stage 2b
    assert rows["defillama-exchange-balances"].approval["status"] == "pending"              # Phase 06 Stage 2b
    for sid in PHASE08_APPROVED_IDS:                                        # Phase 08 CG1 (R-1): REF 16.5 record
        assert rows[sid].key_required and rows[sid].approval["date"] == "2026-11-19"                # Phase 08
        assert rows[sid].approval["scope"] == {"collect": True, "retain": True, "display": True,     # Phase 08
                                               "retain_raw": False}                                 # Phase 08
    assert approved == PROBE_IDS | {"attention-universe", "attention-narratives"} | {
        "binance-spot", "bybit-spot", "bitstamp-spot",                    # Phase 02 D1 (owner 2026-11-17)
        "kraken-spot"} | {                                                 # Phase 02 D0 result, owner O-12 2026-11-20
        "bybit-activity", "okx-activity"}                                  # narrative perp OI, owner card 2026-12-21
    for sid in PROBE_IDS:
        r = rows[sid]
        assert r.approval["date"] == "2026-11-17" and r.approval["record_ref"]
        assert r.approval["scope"] == {"collect": True, "retain": True, "display": False, "retain_raw": False}
        assert r.family == "identity"
    # approving a probe row approves no price source on the same venue
    for sid in ("binance-usdm", "bybit-linear", "hyperliquid-perp"):
        assert rows[sid].approval["status"] == "pending" and not sources.permits(sid, "collect")
    assert rows["bitstamp-spot"].family == rows["kraken-spot"].family == "conversion"


def test_pending_source_builds_no_client(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [_row("venue-a")])
    calls = []
    assert sources.gated_client("venue-a", "collect", lambda: calls.append(1) or object()) is None
    assert calls == []


def test_approved_source_with_scope_builds_the_client(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [_row("venue-a", "approved", collect=True)])
    client = object()
    assert sources.gated_client("venue-a", "collect", lambda: client) is client
    assert sources.permits("venue-a", "collect") and not sources.permits("venue-a", "display")


@pytest.mark.parametrize("sid,action", [("venue-r", "collect"), ("unknown-id", "collect"), ("venue-a", "delete")])
def test_rejected_unknown_source_or_action_refuses(tmp_path, monkeypatch, sid, action):
    _write(tmp_path, monkeypatch, [_row("venue-a", "approved", collect=True), _row("venue-r", "rejected")])
    calls = []
    assert not sources.permits(sid, action)
    assert sources.gated_client(sid, action, lambda: calls.append(1)) is None and calls == []


def test_malformed_file_fails_loudly_with_the_row_named(tmp_path, monkeypatch):
    bad = _row("venue-b")
    del bad["approval"]["scope"]["retain"]
    _write(tmp_path, monkeypatch, [_row("venue-a"), bad])
    with pytest.raises(sources.SourcesError, match="venue-b"):
        sources.load()
    with pytest.raises(sources.SourcesError, match="venue-b"):
        sources.permits("venue-a", "collect")


def test_approved_row_without_record_fails_loudly(tmp_path, monkeypatch):
    bad = _row("venue-c", "approved", collect=True)
    bad["approval"]["record_ref"] = None
    _write(tmp_path, monkeypatch, [bad])
    with pytest.raises(sources.SourcesError, match="venue-c"):
        sources.load()


def test_duplicate_id_fails(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [_row("venue-a"), _row("venue-a")])
    with pytest.raises(sources.SourcesError, match="duplicate.*venue-a"):
        sources.load()


def test_override_is_honoured_when_set_after_import(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [_row("late-set", "approved", display=True)])
    assert set(sources.load()) == {"late-set"} and sources.permits("late-set", "display")
    assert sources.get("late-set").label == "Late-Set"
    with pytest.raises(sources.SourcesError, match="nope"):
        sources.get("nope")


NOW = datetime(2026, 11, 17, 12, 0, tzinfo=timezone.utc)


def test_recorded_failure_reads_unavailable_since_and_keeps_last_success(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [_row("venue-a", "approved", collect=True)])
    sources.record_status("venue-a", ok=True, at="2026-11-17T11:00:00Z")
    (row,) = sources.status_rows(total=10, covered={"venue-a": 4}, now=NOW)
    assert (row.state, row.last_success_at, row.unavailable_since, row.covered, row.total) == (
        "ok", "2026-11-17T11:00:00Z", None, 4, 10)
    sources.record_status("venue-a", ok=False, at="2026-11-17T11:30:00Z", reason="HTTP 503")
    sources.record_status("venue-a", ok=False, at="2026-11-17T11:45:00Z", reason="HTTP 503")
    (row,) = sources.status_rows(total=10, covered={}, now=NOW)
    assert (row.state, row.last_success_at, row.unavailable_since) == (
        "unavailable", "2026-11-17T11:00:00Z", "2026-11-17T11:30:00Z")
    # written through the atomic JSON helper and read back from the cache root
    on_disk = json.loads(sources.status_path("venue-a").read_text())
    assert on_disk["last_success_at"] == "2026-11-17T11:00:00Z" and on_disk["reason"] == "HTTP 503"
    assert sources.status_path("venue-a").is_relative_to(tmp_path)
    sources.record_status("venue-a", ok=True, at="2026-11-17T11:50:00Z")
    (row,) = sources.status_rows(total=10, covered={}, now=NOW)
    assert (row.state, row.unavailable_since) == ("ok", None)


def test_a_success_keeps_the_callers_reason_and_a_failure_is_unchanged(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [_row("venue-a", "approved", collect=True)])

    def on_disk():
        return json.loads(sources.status_path("venue-a").read_text())
    sources.record_status("venue-a", ok=True, at="2026-11-17T11:00:00Z", reason="2 refused")       # T-P06-1
    assert on_disk() == {"last_success_at": "2026-11-17T11:00:00Z", "unavailable_since": None,
                         "last_attempt_at": "2026-11-17T11:00:00Z", "reason": "2 refused"}
    sources.record_status("venue-a", ok=True, at="2026-11-17T11:10:00Z")
    assert on_disk()["reason"] == ""
    sources.record_status("venue-a", ok=False, at="2026-11-17T11:20:00Z", reason="HTTP 503")
    assert on_disk() == {"last_success_at": "2026-11-17T11:10:00Z", "unavailable_since": "2026-11-17T11:20:00Z",
                         "last_attempt_at": "2026-11-17T11:20:00Z", "reason": "HTTP 503"}
    (row,) = sources.status_rows(total=1, covered={}, now=NOW)
    assert row.state == "unavailable"


def test_status_states_not_approved_not_collected_and_stale(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [_row("venue-p"), _row("venue-n", "approved", collect=True),
                                   _row("venue-s", "approved", collect=True)])
    sources.record_status("venue-s", ok=True, at="2026-11-17T10:00:00Z")   # 2 h ago, stale after 1 h
    states = {r.source_id: r.state for r in sources.status_rows(total=3, covered={}, now=NOW)}
    assert states == {"venue-p": "not-approved", "venue-n": "not-collected-yet", "venue-s": "stale"}


def test_internal_success_is_used_for_an_internal_source(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [_row("venue-i", "approved", display=True)])
    (row,) = sources.status_rows(total=3, covered={}, now=NOW, internal_success={"venue-i": "2026-11-17T11:30:00Z"})
    assert (row.state, row.last_success_at) == ("ok", "2026-11-17T11:30:00Z")
    (row,) = sources.status_rows(total=3, covered={}, now=NOW, internal_success={"venue-i": "2026-11-16"})
    assert row.state == "stale"


def test_record_status_for_unknown_source_fails(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, [_row("venue-a")])
    with pytest.raises(sources.SourcesError):
        sources.record_status("ghost-id", ok=True, at="2026-11-17T00:00:00Z")


def test_status_rows_carry_only_a_closed_reason_code(tmp_path, monkeypatch):
    """B-l, CR-P06-REASON: the stored free text stays in the status file; the row carries one closed code or None."""
    from api.data.supervisor_adapters import PAIR_TRADING_CLOSED_CODES
    _write(tmp_path, monkeypatch, [_row("venue-a", "approved", collect=True), _row("venue-b", "approved", collect=True),
                                   _row("venue-c", "approved", collect=True)])
    sources.record_status("venue-a", ok=True, at="2026-11-17T11:00:00Z",
                          reason="3 cited pages changed: review needed; 1 refused")
    sources.record_status("venue-b", ok=True, at="2026-11-17T11:00:00Z")
    sources.record_status("venue-c", ok=False, at="2026-11-17T11:00:00Z",
                          reason=r"OSError at C:\Users\x\f.json https://h.test/a")
    rows = {r.source_id: r for r in sources.status_rows(total=1, covered={}, now=NOW)}
    assert rows["venue-a"].reason == "archive_flagged"
    assert rows["venue-b"].reason is None
    assert rows["venue-c"].reason in PAIR_TRADING_CLOSED_CODES and "Users" not in rows["venue-c"].reason
    assert json.loads(sources.status_path("venue-a").read_text())["reason"].startswith("3 cited pages")
