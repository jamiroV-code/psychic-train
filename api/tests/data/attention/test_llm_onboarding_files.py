"""Approved-files contract for Slice B (`coin_metadata.json`, `pair_identity.json`, caps, pre-read refusal)."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from api.data.attention import llm_onboarding_overlay as ov
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _root(tmp_path, monkeypatch, isolated_cache):
    deny_network(monkeypatch)
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", tmp_path / "llm_onboarding")
    ov.reset_caches()
    yield tmp_path / "llm_onboarding"
    ov.reset_caches()


def _bump_mtime(path: Path, delta_ns: int = 2_000_000) -> None:
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + delta_ns))


def _verified_market(source_id: str = "binance-spot", market: str = "QQQXUSDT", **extra) -> dict:
    base = {
        "source_id": source_id,
        "market": market,
        "kind": "spot",
        "quote": "USDT",
        "multiplier": 1,
        "status": "verified",
        "evidence": {
            "method": "venue-field",
            "ref": "binance exchangeInfo baseAsset=QQQX",
            "checked_at": "2026-12-12",
        },
        "listing_start": {"date": "2026-11-01", "at": None, "basis": "venue-onboard-field"},
        "valid_from": None,
        "valid_to": None,
        "flags": [],
    }
    base.update(extra)
    return base


def _pair_entry(symbol: str = "QQQX", markets: list[dict] | None = None, **extra) -> dict:
    base = {
        "symbol": symbol,
        "markets": markets if markets is not None else [_verified_market()],
        "proposal_id": "p-0001",
        "decided_at": "2026-12-12T12:00:00Z",
    }
    base.update(extra)
    return base


def _coin_meta_entry(**extra) -> dict:
    base = {
        "coin_id": "qqqx-protocol",
        "class": {
            "value": "normal",
            "kind": "confirmed",
            "reason": "owner confirmed",
            "decided_by": "owner",
            "decided_at": "2026-12-12T12:00:00Z",
        },
        "defillama_slug": "qqqx-protocol",
        "contracts": [
            {"chain": "ethereum", "address": "0xabc123", "origin": "coingecko", "verified": False},
        ],
        "repos": [
            {"url": "https://example.org/qqqx/core", "origin": "coingecko", "verified": False},
        ],
        "proposal_id": "p-0001",
        "decided_at": "2026-12-12T12:00:00Z",
    }
    base.update(extra)
    return base


def test_two_new_files_have_schema_ids():
    assert ov.COIN_METADATA == "coin_metadata.json"
    assert ov.PAIR_IDENTITY == "pair_identity.json"
    assert ov.SCHEMAS[ov.COIN_METADATA] == "llm-approved-coin-metadata-v1"
    assert ov.SCHEMAS[ov.PAIR_IDENTITY] == "llm-approved-pair-identity-v1"


def test_apply_order_puts_the_two_new_files_after_history():
    # Pin move (P1b step 13, P2 step 6): append YOUTUBE_CHANNELS and FARCASTER_CHANNELS.
    assert ov.FILES == (
        ov.DEFINITIONS,
        ov.DISCOVERY,
        ov.HISTORY,
        ov.COIN_METADATA,
        ov.PAIR_IDENTITY,
        ov.TRENDS,
        ov.WIKI,
        ov.QUERIES,
        ov.TELEGRAM_CHANNELS,
        ov.NEWS_SOURCES,
        ov.YOUTUBE_CHANNELS,
        ov.FARCASTER_CHANNELS,
    )


def test_empty_documents():
    assert ov.empty(ov.COIN_METADATA) == {"schema": "llm-approved-coin-metadata-v1", "entries": {}}
    assert ov.empty(ov.PAIR_IDENTITY) == {"schema": "llm-approved-pair-identity-v1", "entries": {}}
    assert ov.validate(ov.COIN_METADATA, ov.empty(ov.COIN_METADATA)) == ov.empty(ov.COIN_METADATA)
    assert ov.validate(ov.PAIR_IDENTITY, ov.empty(ov.PAIR_IDENTITY)) == ov.empty(ov.PAIR_IDENTITY)


def test_coin_metadata_accepts_confirmation_exclusion_slug_contracts_repos():
    doc = ov.empty(ov.COIN_METADATA)
    doc["entries"]["QQQX"] = _coin_meta_entry()
    doc["entries"]["STBLX"] = _coin_meta_entry(
        coin_id="stblx-usd",
        **{
            "class": {
                "value": "stablecoin",
                "kind": "excluded",
                "reason": "pegged dollar token",
                "decided_by": "owner",
                "decided_at": "2026-12-12T12:00:00Z",
            },
            "defillama_slug": None,
            "contracts": [],
            "repos": [],
        },
    )
    assert ov.validate(ov.COIN_METADATA, doc) == doc


def test_coin_metadata_rejects_bad_symbol_class_text_and_unverified_flag_true():
    # bad symbol
    bad_sym = ov.empty(ov.COIN_METADATA)
    bad_sym["entries"]["bad-sym"] = _coin_meta_entry()
    with pytest.raises(ValueError):
        ov.validate(ov.COIN_METADATA, bad_sym)

    # bad class value
    bad_cls = ov.empty(ov.COIN_METADATA)
    e = _coin_meta_entry()
    e["class"] = {**e["class"], "value": "unknown"}
    bad_cls["entries"]["QQQX"] = e
    with pytest.raises(ValueError):
        ov.validate(ov.COIN_METADATA, bad_cls)

    # bad class kind
    bad_kind = ov.empty(ov.COIN_METADATA)
    e = _coin_meta_entry()
    e["class"] = {**e["class"], "kind": "auto"}
    bad_kind["entries"]["QQQX"] = e
    with pytest.raises(ValueError):
        ov.validate(ov.COIN_METADATA, bad_kind)

    # bad reason text (empty)
    bad_txt = ov.empty(ov.COIN_METADATA)
    e = _coin_meta_entry()
    e["class"] = {**e["class"], "reason": "   "}
    bad_txt["entries"]["QQQX"] = e
    with pytest.raises(ValueError):
        ov.validate(ov.COIN_METADATA, bad_txt)

    # contract verified=True rejected in this slice
    bad_c = ov.empty(ov.COIN_METADATA)
    e = _coin_meta_entry()
    e["contracts"] = [{"chain": "ethereum", "address": "0x1", "origin": "coingecko", "verified": True}]
    bad_c["entries"]["QQQX"] = e
    with pytest.raises(ValueError):
        ov.validate(ov.COIN_METADATA, bad_c)

    # repo verified=True or non-https rejected
    bad_r = ov.empty(ov.COIN_METADATA)
    e = _coin_meta_entry()
    e["repos"] = [{"url": "https://example.org/a", "origin": "coingecko", "verified": True}]
    bad_r["entries"]["QQQX"] = e
    with pytest.raises(ValueError):
        ov.validate(ov.COIN_METADATA, bad_r)

    bad_http = ov.empty(ov.COIN_METADATA)
    e = _coin_meta_entry()
    e["repos"] = [{"url": "http://example.org/a", "origin": "coingecko", "verified": False}]
    bad_http["entries"]["QQQX"] = e
    with pytest.raises(ValueError):
        ov.validate(ov.COIN_METADATA, bad_http)


def test_pair_identity_accepts_registry_shaped_verified_rows():
    doc = ov.empty(ov.PAIR_IDENTITY)
    doc["entries"]["qqqx-protocol"] = _pair_entry()
    assert ov.validate(ov.PAIR_IDENTITY, doc) == doc


def test_pair_identity_rejects_alt_ids_lineage_and_unknown_source():
    for forbidden_key in ("alt_ids", "lineage"):
        doc = ov.empty(ov.PAIR_IDENTITY)
        doc["entries"]["qqqx-protocol"] = _pair_entry(**{forbidden_key: []})
        with pytest.raises(ValueError):
            ov.validate(ov.PAIR_IDENTITY, doc)

    unknown = ov.empty(ov.PAIR_IDENTITY)
    unknown["entries"]["qqqx-protocol"] = _pair_entry(markets=[_verified_market(source_id="made-up-venue")])
    with pytest.raises(ValueError):
        ov.validate(ov.PAIR_IDENTITY, unknown)


def test_pair_identity_rows_must_be_verified_with_method_evidence_checked_at_proposal_id():
    # unverified status rejected
    unv = ov.empty(ov.PAIR_IDENTITY)
    unv["entries"]["qqqx-protocol"] = _pair_entry(markets=[_verified_market(status="unverified")])
    with pytest.raises(ValueError):
        ov.validate(ov.PAIR_IDENTITY, unv)

    # empty evidence ref rejected
    no_ref = ov.empty(ov.PAIR_IDENTITY)
    m = _verified_market()
    m["evidence"] = {**m["evidence"], "ref": "   "}
    no_ref["entries"]["qqqx-protocol"] = _pair_entry(markets=[m])
    with pytest.raises(ValueError):
        ov.validate(ov.PAIR_IDENTITY, no_ref)

    # missing method rejected
    no_method = ov.empty(ov.PAIR_IDENTITY)
    m = _verified_market()
    m["evidence"] = {**m["evidence"], "method": None}
    no_method["entries"]["qqqx-protocol"] = _pair_entry(markets=[m])
    with pytest.raises(ValueError):
        ov.validate(ov.PAIR_IDENTITY, no_method)

    # missing checked_at rejected
    no_checked = ov.empty(ov.PAIR_IDENTITY)
    m = _verified_market()
    m["evidence"] = {**m["evidence"], "checked_at": None}
    no_checked["entries"]["qqqx-protocol"] = _pair_entry(markets=[m])
    with pytest.raises(ValueError):
        ov.validate(ov.PAIR_IDENTITY, no_checked)

    # missing proposal_id rejected
    no_pid = ov.empty(ov.PAIR_IDENTITY)
    e = _pair_entry()
    e.pop("proposal_id")
    no_pid["entries"]["qqqx-protocol"] = e
    with pytest.raises(ValueError):
        ov.validate(ov.PAIR_IDENTITY, no_pid)


def test_apply_all_eight_files_failure_injected_per_file_restores_every_file():
    seed = {name: ov.empty(name) for name in ov.FILES}
    assert ov.apply_all(seed).ok
    before_bytes = {name: ov.file_bytes(name) for name in ov.FILES}

    changes = {
        ov.DEFINITIONS: {
            "schema": ov.SCHEMAS[ov.DEFINITIONS],
            "definitions": {"ai": {"text": "AI narrative.", "proposal_id": "p1", "approved_at": "2026-12-12T00:00:00Z"}},
        },
        ov.DISCOVERY: {
            "schema": ov.SCHEMAS[ov.DISCOVERY],
            "entries": [{"symbol": "QQQX", "narrative_id": "ai", "primary": True, "provenance": "owner"}],
        },
        ov.HISTORY: {
            "schema": ov.SCHEMAS[ov.HISTORY],
            "coins": {"ai": ["QQQX"]},
            "keywords": {},
            "provenance": {"ai": "owner"},
        },
        ov.COIN_METADATA: {
            "schema": ov.SCHEMAS[ov.COIN_METADATA],
            "entries": {"QQQX": _coin_meta_entry()},
        },
        ov.PAIR_IDENTITY: {
            "schema": ov.SCHEMAS[ov.PAIR_IDENTITY],
            "entries": {"qqqx-protocol": _pair_entry()},
        },
        ov.TRENDS: {
            "schema": ov.SCHEMAS[ov.TRENDS],
            "entries": {"QQQX": {"term": "qqqx crypto", "label": "Qqqx", "source": "owner", "resolved_at": "2026-12-12"}},
        },
        ov.WIKI: {
            "schema": ov.SCHEMAS[ov.WIKI],
            "entries": {"QQQX": {"title": "Qqqx", "source": "owner", "resolved_at": "2026-12-12"}},
        },
        ov.QUERIES: {
            "schema": ov.SCHEMAS[ov.QUERIES],
            "entries": {"QQQX": {"name": "Qqqx", "cashtag_only": False, "source": "owner", "resolved_at": "2026-12-12"}},
        },
        ov.TELEGRAM_CHANNELS: {
            "schema": ov.SCHEMAS[ov.TELEGRAM_CHANNELS],
            "entries": {
                "chan_one": {"label": "One", "kind": "research", "niche": "market research", "terms_host": "telegram.org", "proposal_id": "p1", "decided_at": "2026-12-15T00:00:00Z", "canary": True},
                "chan_two": {"label": "Two", "kind": "research", "niche": "market research", "terms_host": "telegram.org", "proposal_id": "p1", "decided_at": "2026-12-15T00:00:00Z", "canary": True},
            },
        },
        ov.NEWS_SOURCES: {
            "schema": ov.SCHEMAS[ov.NEWS_SOURCES],
            "entries": {
                "forum-uni": {"label": "Uniswap", "kind": "discourse", "niche": "governance forum", "url": "https://gov.uniswap.org/", "terms_host": "gov.uniswap.org", "origin": "forum", "proposal_id": "p1", "decided_at": "2026-12-15T00:00:00Z"},
            },
        },
    }

    for fail_name in ov.FILES:
        def _failing_writer(data: bytes, path: Path, _target: str = fail_name) -> None:
            if path.name == _target:
                raise OSError(f"injected failure on {_target}")
            ov._write_bytes(data, path)

        res = ov.apply_all(changes, writer=_failing_writer)
        assert not res.ok
        for name in ov.FILES:
            assert ov.file_bytes(name) == before_bytes[name], f"not restored after failing on {fail_name}: {name}"


def test_apply_all_refuses_while_a_target_file_is_invalid():
    ov.reset_caches()
    bad_path = ov.approved_path(ov.COIN_METADATA)
    bad_path.parent.mkdir(parents=True, exist_ok=True)
    bad_path.write_text("{not valid json", encoding="utf-8")

    # Cold cache: no prior read_approved call.
    doc = ov.empty(ov.COIN_METADATA)
    doc["entries"]["QQQX"] = _coin_meta_entry()
    res = ov.apply_all({ov.COIN_METADATA: doc})
    assert not res.ok
    assert res.error and "target file invalid" in res.error
    assert ov.COIN_METADATA in res.error
    assert bad_path.read_text(encoding="utf-8") == "{not valid json"


def test_the_two_new_files_have_a_four_megabyte_cap_and_the_six_old_files_keep_one_megabyte():
    # Build a valid pair_identity.json of ~2 MB (> 1,000,000, < 4,000,000)
    good_small = ov.empty(ov.PAIR_IDENTITY)
    good_small["entries"]["qqqx-0"] = _pair_entry(symbol="QQQX0")
    assert ov.apply_all({ov.PAIR_IDENTITY: good_small}).ok
    assert ov.read_approved(ov.PAIR_IDENTITY) == good_small

    big_valid = ov.empty(ov.PAIR_IDENTITY)
    for i in range(4200):
        big_valid["entries"][f"coin-{i:05d}"] = _pair_entry(
            symbol=f"C{i:05d}",
            markets=[_verified_market(market=f"C{i:05d}USDT")],
        )
    encoded = ov.encode(big_valid)
    assert 1_000_000 < len(encoded) < 4_000_000

    p_pair = ov.approved_path(ov.PAIR_IDENTITY)
    p_pair.write_bytes(encoded)
    _bump_mtime(p_pair)
    read_back = ov.read_approved(ov.PAIR_IDENTITY)
    assert read_back is not None and len(read_back["entries"]) == 4200

    # Same >1 MB byte count in an old file (discovery_placements.json) reads invalid
    p_disc = ov.approved_path(ov.DISCOVERY)
    p_disc.parent.mkdir(parents=True, exist_ok=True)
    p_disc.write_bytes(encoded)
    _bump_mtime(p_disc)
    assert ov.read_approved(ov.DISCOVERY) is None
    assert ov.DISCOVERY in ov.invalid_files()

    # Over 4,000,000 bytes in pair_identity.json reads invalid and keeps last good copy
    oversize = encoded + (b" " * (4_000_100 - len(encoded)))
    assert len(oversize) > 4_000_000
    p_pair.write_bytes(oversize)
    _bump_mtime(p_pair, 4_000_000)
    kept = ov.read_approved(ov.PAIR_IDENTITY)
    assert kept is not None and len(kept["entries"]) == 4200
    assert ov.PAIR_IDENTITY in ov.invalid_files()


def test_files_live_under_the_approved_root_and_never_in_the_checkout(monkeypatch):
    monkeypatch.setattr(ov, "ROOT_OVERRIDE", None)
    repo_root = Path(__file__).resolve().parents[4]
    for name in (ov.COIN_METADATA, ov.PAIR_IDENTITY):
        p = ov.approved_path(name)
        assert p.parent == ov.approved_dir()
        assert not p.resolve().is_relative_to(repo_root)


def test_invalid_file_alerts_once_per_file_stat_across_restarts():
    import json
    from api.data.attention.llm_onboarding_run import PassResult
    from api.tests.data.attention import llm_onboarding_fakes as f

    p = ov.approved_path(ov.COIN_METADATA)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{corrupt", encoding="utf-8")

    alerts1: list[str] = []
    r1 = f.runner("live", alerts=alerts1)
    r1.sweep(PassResult())
    assert len(alerts1) == 1
    assert ov.COIN_METADATA in alerts1[0]

    # Second sweep in same process: no duplicate alert
    r1.sweep(PassResult())
    assert len(alerts1) == 1

    # Simulated restart: caches cleared, new Runner, same file stat -> no second alert
    ov.reset_caches()
    alerts2: list[str] = []
    r2 = f.runner("live", alerts=alerts2)
    r2.sweep(PassResult())
    assert alerts2 == []

    marker = json.loads((ov.state_dir() / "alerted_files.json").read_text(encoding="utf-8"))
    assert ov.COIN_METADATA in marker


def test_a_new_bad_stat_alerts_again():
    from api.data.attention.llm_onboarding_run import PassResult
    from api.tests.data.attention import llm_onboarding_fakes as f

    p = ov.approved_path(ov.COIN_METADATA)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{corrupt-1", encoding="utf-8")

    alerts: list[str] = []
    r = f.runner("live", alerts=alerts)
    r.sweep(PassResult())
    assert len(alerts) == 1

    p.write_text("{corrupt-2-longer", encoding="utf-8")
    _bump_mtime(p)
    r.sweep(PassResult())
    assert len(alerts) == 2


def test_recovery_clears_the_marker():
    import json
    from api.data.attention.llm_onboarding_run import PassResult
    from api.tests.data.attention import llm_onboarding_fakes as f

    p = ov.approved_path(ov.COIN_METADATA)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{corrupt", encoding="utf-8")

    alerts: list[str] = []
    r = f.runner("live", alerts=alerts)
    r.sweep(PassResult())
    assert len(alerts) == 1

    # Recover with valid empty doc
    p.write_bytes(ov.encode(ov.empty(ov.COIN_METADATA)))
    _bump_mtime(p)
    r.sweep(PassResult())
    marker = json.loads((ov.state_dir() / "alerted_files.json").read_text(encoding="utf-8"))
    assert ov.COIN_METADATA not in marker

    # Breaking it again alerts once more
    p.write_text("{corrupt", encoding="utf-8")
    _bump_mtime(p, 4_000_000)
    r.sweep(PassResult())
    assert len(alerts) == 2


def test_marker_file_holds_names_and_stats_only():
    import json
    from api.data.attention.llm_onboarding_run import PassResult
    from api.tests.data.attention import llm_onboarding_fakes as f

    p = ov.approved_path(ov.COIN_METADATA)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{bad", encoding="utf-8")

    alerts: list[str] = []
    r = f.runner("live", alerts=alerts)
    r.sweep(PassResult())

    marker = json.loads((ov.state_dir() / "alerted_files.json").read_text(encoding="utf-8"))
    assert set(marker) == {ov.COIN_METADATA}
    val = marker[ov.COIN_METADATA]
    assert isinstance(val, list) and len(val) == 2
    assert all(isinstance(x, int) for x in val)


def test_oversize_pair_identity_alerts_once():
    from api.data.attention.llm_onboarding_run import PassResult
    from api.tests.data.attention import llm_onboarding_fakes as f

    good = ov.empty(ov.PAIR_IDENTITY)
    good["entries"]["qqqx-0"] = _pair_entry(symbol="QQQX0")
    assert ov.apply_all({ov.PAIR_IDENTITY: good}).ok
    assert ov.read_approved(ov.PAIR_IDENTITY) == good

    p = ov.approved_path(ov.PAIR_IDENTITY)
    oversize = ov.encode(good) + (b" " * 4_000_100)
    p.write_bytes(oversize)
    _bump_mtime(p)

    alerts: list[str] = []
    r = f.runner("live", alerts=alerts)
    r.sweep(PassResult())
    assert len(alerts) == 1
    assert ov.PAIR_IDENTITY in alerts[0]
    assert ov.read_approved(ov.PAIR_IDENTITY) == good

    # Second sweep with same oversize stat does not re-alert
    r.sweep(PassResult())
    assert len(alerts) == 1

