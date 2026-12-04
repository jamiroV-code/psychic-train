"""W8b AC8/AC15/AC20: query file, collector config block and validator, coin set. Pure; no network."""
from __future__ import annotations

import copy
import json

import pytest

from api.data.attention import web_queries as wq

LOCKED = {
    "x_query_delay_min_s": 180, "x_query_delay_max_s": 360, "x_daily_post_budget": 800, "x_sample_n": 40,
    "x_sample_min": 20, "x_page_cap": 3, "reddit_request_delay_min_s": 60, "reddit_request_delay_max_s": 120,
    "reddit_daily_request_budget": 250, "reddit_sample_min": 10,
}


@pytest.fixture
def doc():
    return json.loads(wq.QUERIES_PATH.read_text(encoding="utf-8"))


def test_committed_file_loads_with_locked_defaults():
    q = wq.load(placed_symbols=wq.placed_symbols())
    for key, value in LOCKED.items():
        assert getattr(q.config, key) == value, key
    assert q.config.x_page_gap_min_s == 5 and q.config.x_page_gap_max_s == 15
    assert q.config.x_backfill_days == 14
    assert {k: wq.DEFAULTS[k] for k in LOCKED} == LOCKED
    assert set(wq.DEFAULTS) == set(q.config.as_dict())

def test_transport_identity_defaults_are_off(doc):
    config = wq.validate(doc).config
    assert config.x_connection_style == "plain"
    assert config.x_identity_enabled is False
    assert config.x_account_identities == {}


def test_plain_identity_requires_compatible_fallback_target(doc):
    block = doc["collector"]
    block["x_accounts"] = ["alpha"]
    block["x_identity_enabled"] = True
    block["x_account_identities"] = {"alpha": {
        "accept_language": "en-US,en;q=0.9", "region": "US", "timezone": "America/New_York",
        "user_agent": "Mozilla/5.0 Chrome/131.0.0.0 Safari/537.36",
        "impersonation_target": "chrome131",
    }}
    assert wq.validate(doc).config.x_account_identities["alpha"]["impersonation_target"] == "chrome131"
    del block["x_account_identities"]["alpha"]["impersonation_target"]
    with pytest.raises(wq.QueriesError):
        wq.validate(doc)
    block["x_account_identities"]["alpha"]["impersonation_target"] = "firefox133"
    with pytest.raises(wq.QueriesError):
        wq.validate(doc)


@pytest.mark.parametrize("style", ["plain", "curl"])
def test_identity_rejects_unknown_duplicate_and_missing_labels(doc, style):
    block = doc["collector"]
    block.update(x_accounts=["alpha", "beta"], x_identity_enabled=True, x_connection_style=style)
    identity = {"accept_language": "en-US,en;q=0.9", "region": "US", "timezone": "America/New_York",
                "user_agent": "Mozilla/5.0 Chrome/131.0.0.0 Safari/537.36",
                "impersonation_target": "chrome131"}
    block["x_account_identities"] = {"alpha": identity.copy(), "beta": identity.copy()}
    with pytest.raises(wq.QueriesError):
        wq.validate(doc)
    block["x_account_identities"] = {"alpha": identity.copy()}
    with pytest.raises(wq.QueriesError):
        wq.validate(doc)
    block["x_account_identities"] = {"alpha": identity.copy(), "unknown": identity.copy()}
    with pytest.raises(wq.QueriesError):
        wq.validate(doc)


def test_plain_identities_cannot_share_fallback_target(doc):
    block = doc["collector"]
    block.update(x_accounts=["alpha", "beta"], x_identity_enabled=True)
    one = {"accept_language": "en-US", "region": "US", "timezone": "America/New_York",
           "user_agent": "Mozilla/5.0 Chrome/131.0.0.0 Safari/537.36", "impersonation_target": "chrome131"}
    two = {**one, "user_agent": "Mozilla/5.0 Chrome/131.0.1.0 Safari/537.36"}
    block["x_account_identities"] = {"alpha": one, "beta": two}
    with pytest.raises(wq.QueriesError):
        wq.validate(doc)


@pytest.mark.parametrize("key,value", [
    ("x_connection_style", "browser"), ("x_identity_enabled", 1),
    ("x_account_identities", []),
])
def test_identity_settings_reject_invalid_types(doc, key, value):
    doc["collector"][key] = value
    with pytest.raises(wq.QueriesError):
        wq.validate(doc)


@pytest.mark.parametrize("key,value", [
    ("accept_language", ""), ("accept_language", "en\r\nX-Injected: yes"),
    ("region", ""), ("timezone", "not/a/timezone"), ("user_agent", ""),
    ("impersonation_target", "chrome"), ("impersonation_target", "chrome999999"),
    ("user_agent", "@chrome"), ("accept_language", "not a language"),
])
def test_enabled_identity_rejects_invalid_fields(doc, key, value):
    block = doc["collector"]
    block.update(x_accounts=["alpha"], x_identity_enabled=True)
    identity = {"accept_language": "en-US,en;q=0.9", "region": "US", "timezone": "America/New_York",
                "user_agent": "Mozilla/5.0 Chrome/131.0.0.0 Safari/537.36",
                "impersonation_target": "chrome131"}
    identity[key] = value
    block["x_account_identities"] = {"alpha": identity}
    with pytest.raises(wq.QueriesError):
        wq.validate(doc)


def _coherent_identity(doc, style, **changes):
    identity = {"accept_language": "en-US,en;q=0.9", "region": "US", "timezone": "America/New_York",
                "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/131.0.0.0 Safari/537.36",
                "impersonation_target": "chrome131"}
    identity.update(changes)
    doc["collector"].update(x_accounts=["alpha"], x_identity_enabled=True, x_connection_style=style,
                            x_account_identities={"alpha": identity})
    return identity


@pytest.mark.parametrize("style", ["plain", "curl"])
@pytest.mark.parametrize("changes", [
    {"region": "FR"},  # Neither New York nor the primary language's region agrees.
    {"timezone": "Europe/Paris"},
    {"accept_language": "en-GB,en;q=0.9"},
    {"user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0 Safari/537.36"},
])
def test_identity_coherence_rejects_explicit_contradictions(doc, style, changes):
    _coherent_identity(doc, style, **changes)
    with pytest.raises(wq.QueriesError, match="coherence"):
        wq.validate(doc)


@pytest.mark.parametrize("style", ["plain", "curl"])
@pytest.mark.parametrize("changes", [
    {},  # macOS can be used in New York; OS never determines geography.
    {"timezone": "America/Phoenix"},  # Same country, no seasonal offset change.
    {"timezone": "Pacific/Honolulu"},  # Same country, very different offset.
    {"region": "DE", "timezone": "Europe/Zurich", "accept_language": "de-DE,de;q=0.9"},
    {"region": "CH", "timezone": "Europe/Zurich", "accept_language": "fr-CH,fr;q=0.9"},
    {"accept_language": "fr,en-GB;q=0.5"},  # No regional claim in primary language.
    {"accept_language": "en-US,en-GB;q=0.5"},  # Secondary preference is not residence.
    {"timezone": "UTC"},  # Region-neutral zone: no country claim to contradict.
    {"timezone": "US/Eastern"},  # Valid alias not in country tables: unknown, not false.
    {"user_agent": "Mozilla/5.0 Chrome/131.0.0.0 Safari/537.36"},  # Platform-neutral B1 UA.
])
def test_identity_coherence_accepts_bounded_claims(doc, style, changes):
    identity = _coherent_identity(doc, style, **changes)
    assert wq.validate(doc).config.x_account_identities["alpha"] == identity


@pytest.mark.parametrize("style", ["plain", "curl"])
def test_disabled_identity_skips_coherence(doc, style):
    _coherent_identity(doc, style, region="FR", timezone="America/New_York",
                       user_agent="Mozilla/5.0 (Windows NT 10.0) Chrome/131.0.0.0 Safari/537.36")
    doc["collector"]["x_identity_enabled"] = False
    assert wq.validate(doc).config.x_identity_enabled is False


def test_identity_coherence_is_not_an_offset_or_dst_test(doc):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("America/New_York")
    assert datetime(2026, 1, 15, tzinfo=zone).utcoffset() != datetime(2026, 7, 15, tzinfo=zone).utcoffset()
    _coherent_identity(doc, "plain")
    assert wq.validate(doc).config.x_identity_enabled


@pytest.mark.parametrize("target,ua", [
    ("edge101", "Mozilla/5.0 (Macintosh) Chrome/101.0 Edg/101.0"),
    ("safari170", "Mozilla/5.0 (Windows NT 10.0) Version/17.0 Safari/605.1"),
    ("firefox133", "Mozilla/5.0 (Windows NT 10.0) Firefox/133.0"),
    ("chrome131_android", "Mozilla/5.0 (Macintosh) Chrome/131.0"),
    ("safari172_ios", "Mozilla/5.0 (Macintosh) Version/17.2 Safari/605.1"),
])
def test_identity_coherence_platform_evidence_is_target_specific(doc, target, ua):
    _coherent_identity(doc, "plain", impersonation_target=target, user_agent=ua)
    with pytest.raises(wq.QueriesError, match="coherence target/UA platform"):
        wq.validate(doc)


def test_identity_coherence_requires_country_tables_only_when_enabled(doc, monkeypatch):
    monkeypatch.setattr(wq, "TZPATH", ())
    def absent(_package):
        raise ModuleNotFoundError
    monkeypatch.setattr(wq, "files", absent)
    _coherent_identity(doc, "plain")
    with pytest.raises(wq.QueriesError, match="tables unavailable"):
        wq.validate(doc)
    doc["collector"]["x_identity_enabled"] = False
    assert not wq.validate(doc).config.x_identity_enabled


def test_identity_coherence_loads_system_country_tables(tmp_path, monkeypatch):
    (tmp_path / "zone.tab").write_text("US\t+0000+00000\tAmerica/New_York\n", encoding="utf-8")
    (tmp_path / "zone1970.tab").write_text("# shared\nCH,DE,LI\t+0000+00000\tEurope/Zurich\n", encoding="utf-8")
    monkeypatch.setattr(wq, "TZPATH", (str(tmp_path),))
    assert wq._timezone_countries() == {"America/New_York": {"US"}, "Europe/Zurich": {"CH", "DE", "LI"}}


def test_reddit_baseline_250_and_separate_degraded_150_budget():
    assert wq.DEFAULTS["reddit_daily_request_budget"] == 250
    assert wq.REDDIT_DEFAULTS["reddit_degraded_request_budget"] == wq.REDDIT_DEGRADED_BUDGET == 150
    c = wq.load().config
    assert c.reddit_daily_request_budget == 250 and c.reddit_degraded_request_budget == 150
    absent = {k: v for k, v in c.as_dict().items() if k != "reddit_degraded_request_budget"}
    assert wq.validate_config(absent).reddit_degraded_request_budget == 150  # the default applies when absent


def test_pace_config_rejects_min_above_max_and_nonpositive(doc):
    for key, bad in (("x_query_delay_min_s", 400), ("reddit_request_delay_min_s", 121), ("x_page_gap_min_s", 16)):
        d = copy.deepcopy(doc)
        d["collector"][key] = bad
        with pytest.raises(wq.QueriesError, match="must be <="):
            wq.validate(d)
    for key in LOCKED:
        for bad in (0, -1, "180", True, None):
            d = copy.deepcopy(doc)
            d["collector"][key] = bad
            with pytest.raises(wq.QueriesError):
                wq.validate(d)


def test_sample_min_above_sample_n_rejected(doc):
    doc["collector"]["x_sample_min"] = 41
    with pytest.raises(wq.QueriesError, match="x_sample_min"):
        wq.validate(doc)


def test_unknown_and_missing_config_keys_rejected(doc):
    d = copy.deepcopy(doc)
    d["collector"]["x_turbo"] = 1
    with pytest.raises(wq.QueriesError, match="unknown"):
        wq.validate(d)
    d = copy.deepcopy(doc)
    del d["collector"]["x_daily_post_budget"]
    with pytest.raises(wq.QueriesError, match="x_daily_post_budget"):
        wq.validate(d)


def test_config_change_is_read(doc, tmp_path):
    doc["collector"]["x_query_delay_min_s"] = 600
    doc["collector"]["x_query_delay_max_s"] = 900
    p = tmp_path / "q.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    q = wq.load(p)
    assert (q.config.x_query_delay_min_s, q.config.x_query_delay_max_s) == (600, 900)


def test_coin_set_is_narrative_placed_symbols_minus_ambiguous():
    placed = wq.placed_symbols()
    assert len(placed) == len(set(placed)) and "SOL" in placed
    q = wq.load_merged(placed_symbols=placed)
    assert set(placed) <= set(q.coins)
    for source in wq.SOURCES:
        coins = wq.coin_set(q, source, placed)
        assert set(coins) == set(placed) - q.ambiguous[source]
        assert coins == sorted(coins)
    assert set(wq.coin_set(q, "xsearch_web", ["SOL", "NOPE"])) == {"SOL", "NOPE"} - q.ambiguous["xsearch_web"]


def test_ambiguous_coin_is_missing(doc):
    doc["ambiguous"]["xsearch_web"] = ["SOL"]
    q = wq.validate(doc)
    assert wq.x_query(q, "SOL") is None
    assert "SOL" not in wq.coin_set(q, "xsearch_web", ["SOL", "ETH"])
    assert wq.x_query(q, "ETH") == '("$ETH" OR "Ethereum") lang:en -filter:replies -filter:retweets'


def test_every_placed_coin_has_a_name_entry():
    with pytest.raises(wq.QueriesError, match="no entry"):
        wq.validate({**json.loads(wq.QUERIES_PATH.read_text(encoding="utf-8")), "coins": {}},
                    placed_symbols=["SOL"])


def test_bad_terms_and_subreddits_rejected(doc):
    d = copy.deepcopy(doc)
    d["coins"]["SOL"]["name"] = 'Sol" OR "x'
    with pytest.raises(wq.QueriesError):
        wq.validate(d)
    d = copy.deepcopy(doc)
    d["subreddits"] = ["ok", "bad/path"]
    with pytest.raises(wq.QueriesError):
        wq.validate(d)
    d = copy.deepcopy(doc)
    d["ambiguous"]["unknown_source"] = []
    with pytest.raises(wq.QueriesError):
        wq.validate(d)


def test_subreddit_set_matches_spec_proposal():
    q = wq.load()
    assert q.subreddits[:3] == ("CryptoCurrency", "CryptoMarkets", "altcoin") and len(q.subreddits) == 12


def test_honest_user_agent_is_plain():
    assert wq.HONEST_USER_AGENT == "attention-probe/0.1"


# --- W8c2 stream keys (owner deltas 29-10-26: 12-name set by reference, comments 7200 s, posts 21600 s, paging on) ---

def test_stream_keys_committed_with_owner_defaults():
    c = wq.load().config
    assert c.reddit_stream_subreddits is None  # None: the stream uses the top-level `subreddits` list
    assert c.reddit_comments_poll_interval_s == 7200 and c.reddit_posts_poll_interval_s == 21600
    assert c.reddit_stream_polls_per_day_cap == 12 and c.reddit_stream_min_coverage == 0.8
    assert c.reddit_comments_paging is True
    assert c.reddit_impl_order == ("reddit_web", "reddit_stream")  # SPEC AC14 default (owner decision D3)


def test_stream_keys_default_when_absent(doc):
    for key in wq.REDDIT_STREAM_DEFAULTS:
        doc["collector"].pop(key, None)
    c = wq.validate(doc).config
    for key, value in wq.REDDIT_STREAM_DEFAULTS.items():
        assert getattr(c, key) == (tuple(value) if isinstance(value, list) else value), key


def test_stream_subreddit_set_resolves_to_top_level_list(doc):
    q = wq.validate(doc)
    assert wq.stream_subreddits(q) == q.subreddits and len(q.subreddits) == 12
    doc["collector"]["reddit_stream_subreddits"] = ["CryptoCurrency", "altcoin"]
    assert wq.stream_subreddits(wq.validate(doc)) == ("CryptoCurrency", "altcoin")


@pytest.mark.parametrize("key,bad", [
    ("reddit_stream_subreddits", []), ("reddit_stream_subreddits", ["bad name!"]),
    ("reddit_stream_subreddits", ["altcoin", "Altcoin"]), ("reddit_stream_subreddits", "subreddits"),
    ("reddit_comments_poll_interval_s", 0), ("reddit_comments_poll_interval_s", True),
    ("reddit_posts_poll_interval_s", -1), ("reddit_stream_polls_per_day_cap", 0),
    ("reddit_stream_min_coverage", 0), ("reddit_stream_min_coverage", 1.5), ("reddit_stream_min_coverage", True),
    ("reddit_comments_paging", 1), ("reddit_impl_order", []), ("reddit_impl_order", ["reddit_web", "reddit_web"]),
    ("reddit_impl_order", ["reddit_api"]), ("reddit_impl_order", "reddit_stream"),
])
def test_stream_keys_rejected_when_invalid(doc, key, bad):
    doc["collector"][key] = bad
    with pytest.raises(wq.QueriesError, match=key):
        wq.validate(doc)


# --- W8c2 fix round 3: poll-file retention (E2) and the per-poll page cap (E3) ---

@pytest.mark.parametrize("key,default", [("reddit_stream_poll_retention_days", 30),
                                         ("reddit_stream_max_pages_per_poll", 10)])
def test_stream_retention_and_page_cap_keys(doc, key, default):
    assert getattr(wq.load().config, key) == default and wq.REDDIT_STREAM_DEFAULTS[key] == default
    doc["collector"][key] = 7
    assert getattr(wq.validate(doc).config, key) == 7


@pytest.mark.parametrize("key", ["reddit_stream_poll_retention_days", "reddit_stream_max_pages_per_poll"])
@pytest.mark.parametrize("bad", [0, -1, True, False, 1.5, "10", None])
def test_stream_retention_and_page_cap_rejected_when_invalid(doc, key, bad):
    doc["collector"][key] = bad
    with pytest.raises(wq.QueriesError, match=key):
        wq.validate(doc)


# --- W8c2w: the stream's share of the Reddit request budget (owner Q1 option b, default 0.45) ---

def test_budget_share_default_is_0_45():
    assert wq.REDDIT_STREAM_DEFAULTS["reddit_stream_budget_share"] == 0.45
    assert wq.load().config.reddit_stream_budget_share == 0.45


@pytest.mark.parametrize("bad", [0, 0.0, -0.1, -1, True, False, 1.0001, 2, "0.45", None])
def test_budget_share_rejects_zero_negative_bool_over_one_text_and_none(doc, bad):
    doc["collector"]["reddit_stream_budget_share"] = bad
    with pytest.raises(wq.QueriesError, match="reddit_stream_budget_share"):
        wq.validate(doc)


@pytest.mark.parametrize("good", [1, 1.0, 0.5, 0.45, 0.01])
def test_budget_share_accepts_one_and_fractions(doc, good):
    doc["collector"]["reddit_stream_budget_share"] = good
    assert wq.validate(doc).config.reddit_stream_budget_share == good


def test_budget_share_absent_key_uses_default(doc):
    doc["collector"].pop("reddit_stream_budget_share", None)
    assert wq.validate(doc).config.reddit_stream_budget_share == 0.45


# --- collector identity pool, Part A: optional per-account cap and rest days (defaults live in code) ---

def test_account_cap_and_rest_optional_off_by_default(doc):
    assert "x_account_daily_cap" not in wq.X_DEFAULTS and "x_account_rest_days" not in wq.X_DEFAULTS
    c = wq.validate(doc).config
    assert c.x_account_daily_cap is None and c.x_account_rest_days == 0
    doc["collector"]["x_account_daily_cap"] = 300
    doc["collector"]["x_account_rest_days"] = 3
    c = wq.validate(doc).config
    assert (c.x_account_daily_cap, c.x_account_rest_days) == (300, 3)


@pytest.mark.parametrize("key,bad", [("x_account_daily_cap", 0), ("x_account_daily_cap", True),
                                     ("x_account_daily_cap", 1.5), ("x_account_daily_cap", "300"),
                                     ("x_account_rest_days", -1), ("x_account_rest_days", None),
                                     ("x_account_rest_days", False)])
def test_account_cap_and_rest_rejected_when_invalid(doc, key, bad):
    doc["collector"][key] = bad
    with pytest.raises(wq.QueriesError, match=key):
        wq.validate(doc)


# W8d3: all account material below is synthetic and confined to temporary files.
@pytest.fixture
def local_x_config(doc, tmp_path, monkeypatch, attention_cache):
    base = tmp_path / "owner" / "attention_queries.json"
    base.parent.mkdir()
    doc["collector"].update(x_accounts=["alpha"], x_accounts_db_path="",
                            x_identity_enabled=False, x_account_identities={})
    base.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(wq, "QUERIES_PATH", base)
    monkeypatch.setattr(wq, "placed_symbols", lambda: [])
    return base, base.with_name("attention_queries.local.json"), doc


def _runtime_loader(name):
    loader = getattr(wq, name, None)
    assert callable(loader), f"W8d3 requires {name}"
    return loader


@pytest.mark.parametrize("name", ["load_runtime_effective", "load_runtime_merged"])
@pytest.mark.parametrize("empty", [False, True])
@pytest.mark.parametrize("identity", [False, True])
def test_runtime_absent_or_empty_clears_tracked_x(local_x_config, name, empty, identity):
    base, local, owner = local_x_config
    if identity:
        _coherent_identity(owner, "plain")
        base.write_text(json.dumps(owner), encoding="utf-8")
    if empty:
        local.write_text("{}", encoding="utf-8")
    result = _runtime_loader(name)()
    assert not result.config.x_accounts
    assert not result.config.x_accounts_db_path
    assert not result.config.x_identity_enabled
    assert not result.config.x_account_identities
    assert wq.load().config.x_accounts == ("alpha",)
    assert wq.load().config.x_identity_enabled is identity


@pytest.mark.parametrize("name", ["load_runtime_effective", "load_runtime_merged"])
def test_runtime_pair_preserves_owner_identity_and_reddit(local_x_config, tmp_path, monkeypatch, name):
    base, local, owner = local_x_config
    identity = _coherent_identity(owner, "plain")
    base.write_text(json.dumps(owner), encoding="utf-8")
    db = tmp_path / "synthetic-account-directory"
    db.mkdir()
    local.write_text(json.dumps({"x_accounts": ["alpha"], "x_accounts_db_path": str(db)}), encoding="utf-8")
    cwd = tmp_path / "different-working-directory"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    effective = _runtime_loader(name)()
    tracked = wq.load_merged()
    assert effective.config.x_accounts == ("alpha",)
    assert effective.config.x_accounts_db_path == str(db)
    assert effective.config.x_account_identities == {"alpha": identity}
    assert tracked.config.x_accounts_db_path == ""
    assert tracked.config.x_identity_enabled
    assert effective.subreddits == tracked.subreddits
    assert wq.stream_subreddits(effective) == wq.stream_subreddits(tracked)
    assert effective.config.reddit_daily_request_budget == tracked.config.reddit_daily_request_budget


def test_owner_loaders_never_consult_local_sibling(local_x_config, monkeypatch):
    from pathlib import Path
    base, local, _ = local_x_config
    local.write_text("invalid synthetic sentinel", encoding="utf-8")
    original = Path.open
    def guarded(path, *args, **kwargs):
        assert path != local, "owner-only loader opened local sibling"
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", guarded)
    assert wq.load().config.x_accounts == ("alpha",)
    assert wq.load(path=base).config.x_accounts == ("alpha",)
    assert wq.load_merged().config.x_accounts == ("alpha",)


def _assert_safe_local_error(loader, local):
    import traceback
    with pytest.raises(wq.QueriesError) as caught:
        loader()
    assert str(caught.value) == "local_config_invalid"
    rendered = "".join(traceback.format_exception(caught.type, caught.value, caught.tb))
    # The traceback's source code is not private; neither exception message nor
    # rendered exception chain may include the planted payload or filesystem detail.
    assert caught.value.__suppress_context__
    for sentinel in ("W8D3_PRIVATE_SENTINEL", str(local), local.name, "Permission denied",
                     "During handling of the above exception", "direct cause"):
        assert sentinel not in rendered


@pytest.mark.parametrize("name", ["load_runtime_effective", "load_runtime_merged"])
@pytest.mark.parametrize("payload", [
    b"", b"{", b"\xff", b"\xef\xbb\xbf{}", b"[]", b"null",
    b'{"W8D3_PRIVATE_SENTINEL":true}',
    b'{"x_accounts":[]}', b'{"x_accounts_db_path":"W8D3_PRIVATE_SENTINEL"}',
    b'{"x_accounts":[],"x_accounts":[],"x_accounts_db_path":""}',
    b'{"collector":{"W8D3_PRIVATE_SENTINEL":true}}',
    b'{"x_accounts":"W8D3_PRIVATE_SENTINEL","x_accounts_db_path":""}',
    b'{"x_accounts":["../W8D3_PRIVATE_SENTINEL"],"x_accounts_db_path":""}',
    b'{"x_accounts":["alpha","alpha"],"x_accounts_db_path":""}',
    b'{"x_accounts":["a","b","c","d","e","f","g","h","i"],"x_accounts_db_path":""}',
    b'{"x_accounts":[],"x_accounts_db_path":false}',
    b'{"x_accounts":[],"x_accounts_db_path":"","x_identity_enabled":false}',
])
def test_invalid_local_config_is_fixed_safe_failure(local_x_config, name, payload):
    _, local, _ = local_x_config
    local.write_bytes(payload)
    _assert_safe_local_error(_runtime_loader(name), local)


@pytest.mark.parametrize("name", ["load_runtime_effective", "load_runtime_merged"])
@pytest.mark.parametrize("error", [PermissionError, OSError, FileNotFoundError])
def test_local_io_errors_only_missing_means_absence(local_x_config, monkeypatch, name, error):
    from pathlib import Path
    _, local, _ = local_x_config
    local.write_text("{}", encoding="utf-8")
    original = Path.open
    def fail_local(path, *args, **kwargs):
        if path == local:
            raise error(13, "W8D3_PRIVATE_SENTINEL Permission denied", str(local))
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", fail_local)
    loader = _runtime_loader(name)
    if error is FileNotFoundError:
        config = loader().config
        assert not config.x_accounts and not config.x_accounts_db_path
    else:
        _assert_safe_local_error(loader, local)


@pytest.mark.parametrize("name", ["load_runtime_effective", "load_runtime_merged"])
def test_local_labels_cannot_replace_tracked_identity(local_x_config, tmp_path, name):
    base, local, owner = local_x_config
    _coherent_identity(owner, "plain")
    base.write_text(json.dumps(owner), encoding="utf-8")
    local.write_text(json.dumps({"x_accounts": ["beta"], "x_accounts_db_path": str(tmp_path)}),
                     encoding="utf-8")
    _assert_safe_local_error(_runtime_loader(name), local)
