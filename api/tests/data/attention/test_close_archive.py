"""WP8 Steps 71 & 73: Daily close archive and coverage report tests (AC-13, FR-21, PL-7, PL-17, Pin 4)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

from api.data import cache
from api.data.attention import registry, store, web_evidence
from api.data.pair_trading import bar_store
from api.tests.network_guard import deny_network

TODAY = date(2026, 12, 14)
YESTERDAY = TODAY - timedelta(days=1)
NOW = datetime(2026, 12, 14, 7, 40, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _write_ohlcv(sym: str, rows: list[tuple[datetime, float, str]]) -> None:
    df = pd.DataFrame(
        [
            {
                "timestamp": ts,
                "open": c,
                "high": c,
                "low": c,
                "close": c,
                "volume": 1000.0,
                "source": src,
            }
            for ts, c, src in rows
        ]
    )
    path = cache.ohlcv_path(sym, "1d")
    path.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_to_parquet(df, path)


def test_only_closed_utc_bars_are_archived(isolated_cache):
    from api.data.attention import close_archive

    _write_ohlcv(
        "AAA",
        [
            (datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 10.0, "binance"),
            (datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc), 11.0, "binance"),
        ],
    )
    summary = close_archive.archive_day(TODAY, ["AAA"], NOW)
    pts = store.read_points("close_1d", "AAA")
    assert pts == [(YESTERDAY, 10.0)]
    assert summary["tiers"]["ohlcv"] == 1


def test_first_write_wins_and_a_rerun_writes_nothing(isolated_cache):
    from api.data.attention import close_archive

    _write_ohlcv("AAA", [(datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 10.0, "binance")])
    s1 = close_archive.archive_day(TODAY, ["AAA"], NOW)
    _write_ohlcv("AAA", [(datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 99.0, "binance")])
    s2 = close_archive.archive_day(TODAY, ["AAA"], NOW + timedelta(hours=1))
    assert s1["written"] == 1
    assert s2["written"] == 0
    assert store.read_points("close_1d", "AAA") == [(YESTERDAY, 10.0)]


def test_evidence_row_is_written_before_the_value(isolated_cache, monkeypatch):
    from api.data.attention import close_archive

    order: list[str] = []
    real_json = web_evidence.cache._atomic_write_json
    real_series = store.write_series
    real_val = web_evidence._write_value

    def spy_json(*a, **kw):
        order.append("evidence")
        return real_json(*a, **kw)

    def spy_series(*a, **kw):
        order.append("value")
        return real_series(*a, **kw)

    def spy_val(*a, **kw):
        order.append("value")
        return real_val(*a, **kw)

    monkeypatch.setattr(web_evidence.cache, "_atomic_write_json", spy_json)
    monkeypatch.setattr(store, "write_series", spy_series)
    monkeypatch.setattr(web_evidence, "_write_value", spy_val)

    _write_ohlcv("AAA", [(datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 10.0, "binance")])
    close_archive.archive_day(TODAY, ["AAA"], NOW)
    assert order[0] == "evidence" and order[1:] and all(x == "value" for x in order[1:])


def test_each_row_stores_its_provider_tag_method_collected_at_and_backfilled(isolated_cache):
    from api.data.attention import close_archive

    _write_ohlcv(
        "AAA",
        [
            (datetime(2026, 12, 12, 0, 0, tzinfo=timezone.utc), 9.0, "binance"),
            (datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 10.0, "binance"),
        ],
    )
    close_archive.archive_day(TODAY, ["AAA"], NOW)
    rows = web_evidence.read_rows("close_1d", "AAA")
    assert rows[YESTERDAY].source == "binance-spot:USDT"
    assert rows[YESTERDAY].method
    assert rows[YESTERDAY].collected_at == NOW
    assert rows[YESTERDAY].backfilled is False
    assert rows[YESTERDAY - timedelta(days=1)].backfilled is True


def test_a_missing_close_is_missing_never_zero(isolated_cache):
    from api.data.attention import close_archive

    _write_ohlcv(
        "AAA",
        [
            (datetime(2026, 12, 12, 0, 0, tzinfo=timezone.utc), 0.0, "binance"),
            (datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), -5.0, "binance"),
        ],
    )
    close_archive.archive_day(TODAY, ["AAA"], NOW)
    assert store.read_points("close_1d", "AAA") == []
    assert web_evidence.commit_point("close_1d", "BBB", YESTERDAY, 0.0, now=NOW, method="m", positive=True) is False
    assert store.read_points("close_1d", "BBB") == []


def test_close_of_yesterday_copied_today_is_live_and_older_copies_are_backfilled(isolated_cache):
    from api.data.attention import close_archive

    assert registry.known_lag_days("close_1d") == 1
    _write_ohlcv(
        "AAA",
        [
            (datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc), 8.0, "binance"),
            (datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 10.0, "binance"),
        ],
    )
    close_archive.archive_day(TODAY, ["AAA"], NOW)
    rows = web_evidence.read_rows("close_1d", "AAA")
    assert rows[date(2026, 12, 13)].backfilled is False
    assert rows[date(2026, 12, 11)].backfilled is True


def test_seed_from_deep_history_is_backfilled_and_only_before_the_first_live_day(isolated_cache):
    from api.data.attention import close_archive

    d_live = date(2026, 12, 12)
    web_evidence.commit_point(
        "close_1d", "AAA", d_live, 12.0,
        now=datetime(2026, 12, 13, 7, 40, tzinfo=timezone.utc),
        method="close_archive", backfilled=False, provider="binance-spot:USDT", positive=True,
    )
    _write_ohlcv(
        "AAA",
        [
            (datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc), 10.0, "binance"),
            (datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc), 11.0, "binance"),
            (datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 13.0, "binance"),
        ],
    )
    close_archive.archive_day(TODAY, ["AAA"], NOW)
    rows = web_evidence.read_rows("close_1d", "AAA")
    assert rows[date(2026, 12, 10)].backfilled is True
    assert rows[date(2026, 12, 11)].backfilled is True
    assert rows[date(2026, 12, 12)].backfilled is False
    assert rows[date(2026, 12, 13)].backfilled is False


def test_label_needs_the_same_provider_at_t_and_t_plus_h(isolated_cache):
    from api.data.attention import close_archive

    d0 = date(2026, 12, 1)
    d3 = date(2026, 12, 4)
    d4 = date(2026, 12, 5)
    web_evidence.commit_point("close_1d", "AAA", d0, 10.0, now=NOW, method="m", provider="binance-spot:USDT", positive=True)
    web_evidence.commit_point("close_1d", "AAA", d3, 12.0, now=NOW, method="m", provider="bybit-spot:USDT", positive=True)
    web_evidence.commit_point("close_1d", "AAA", d4, 13.0, now=NOW, method="m", provider="bybit-spot:USDT", positive=True)
    rows = web_evidence.read_rows("close_1d", "AAA")
    assert close_archive.same_provider_pair(rows, d0, 3) is False
    assert close_archive.same_provider_pair(rows, d3, 1) is True


def test_provider_tag_is_one_series_identity_across_the_three_tiers():
    from api.data.attention import close_archive

    assert close_archive.tier1_tag("binance") == "binance-spot:USDT"
    assert close_archive.tier2_tag("binance-spot", "USDT") == "binance-spot:USDT"
    assert close_archive.provider_tag("binance", "spot", "USDT") == "binance-spot:USDT"
    notes: list[str] = []
    assert close_archive.tier1_tag("missing_venue", notes) is None
    assert notes


def test_tier1_maps_hyperliquid_to_perp_usdc():
    from api.data.attention import close_archive

    assert close_archive.tier1_tag("hyperliquid") == "hyperliquid-perp:USDC"


def test_unknown_or_empty_tier1_source_gives_no_close_and_a_note():
    from api.data.attention import close_archive

    for bad in ("unknown", ""):
        notes: list[str] = []
        assert close_archive.tier1_tag(bad, notes) is None
        assert notes


def test_tier2_venues_cover_every_source_order_id():
    from api.data.attention import close_archive

    assert set(close_archive.TIER2_VENUES.keys()) == set(bar_store.SOURCE_ORDER)
    for sid in ("binance-usdm", "bybit-linear", "hyperliquid-perp"):
        assert close_archive.TIER2_VENUES[sid][1] == "perp"
    for sid in ("binance-spot", "bybit-spot", "bitstamp-spot", "kraken-spot"):
        assert close_archive.TIER2_VENUES[sid][1] == "spot"


def test_tier2_quote_comes_from_the_verified_market_not_the_string():
    from api.data.attention import close_archive

    assert close_archive.tier2_tag("binance-spot", "USDC") == "binance-spot:USDC"


def test_unmapped_tier2_source_id_gives_no_close_and_a_note():
    from api.data.attention import close_archive

    notes: list[str] = []
    assert close_archive.tier2_tag("not-a-source", "USDT", notes) is None
    assert notes


def test_a_perp_source_never_gets_a_spot_tag():
    from api.data.attention import close_archive

    for src in ("binance-usdm", "bybit-linear", "hyperliquid-perp"):
        tag = close_archive.tier2_tag(src, "USDT")
        assert tag is not None and "-perp:" in tag and "-spot" not in tag
    for src in ("hyperliquid", "binance-usdm", "bybit-linear", "hyperliquid-perp"):
        tag = close_archive.tier1_tag(src)
        assert tag is not None and "-perp:" in tag and "-spot" not in tag


def test_previous_provider_is_preferred_before_the_next_tier(isolated_cache):
    from api.data.attention import close_archive

    d_prev = date(2026, 12, 12)
    web_evidence.commit_point(
        "close_1d", "AAA", d_prev, 9.0, now=NOW, method="m",
        backfilled=True, provider="kraken-spot:USD", positive=True,
    )
    _write_ohlcv("AAA", [(datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 10.0, "kraken")])
    close_archive.archive_day(TODAY, ["AAA"], NOW)
    rows = web_evidence.read_rows("close_1d", "AAA")
    assert rows[YESTERDAY].source == "kraken-spot:USD"


def test_btc_is_always_archived(isolated_cache):
    from api.data.attention import close_archive

    _write_ohlcv("BTC", [(datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 90000.0, "binance")])
    close_archive.archive_day(TODAY, ["SOL"], NOW)
    assert store.read_points("close_1d", "BTC") == [(YESTERDAY, 90000.0)]


def test_scored_set_is_the_eligible_discovery_symbols_plus_btc():
    from api.data.attention import close_archive

    assert close_archive.scored_symbols(TODAY, eligible_symbols=["SOL", "ETH"]) == ["BTC", "ETH", "SOL"]


def test_store_is_close_1d_with_date_and_value_columns_only(isolated_cache):
    from api.data.attention import close_archive

    _write_ohlcv("AAA", [(datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), 10.0, "binance")])
    close_archive.archive_day(TODAY, ["AAA"], NOW)
    p = store.store_path("close_1d", "AAA")
    df = pd.read_parquet(p)
    assert list(df.columns) == ["date", "value"]


def test_no_database_connection_and_no_first_seen():
    from api.data.attention import close_archive

    text = Path(close_archive.__file__).read_text(encoding="utf-8")
    for bad in ("sqlite3.connect(", "duckdb.connect(", "first_seen", "os.replace(", ".to_parquet("):
        assert bad not in text


def _write_pit(day: date, rows: list[dict]) -> None:
    from api.data.attention import universe_pit

    p = universe_pit.pit_path(day.isoformat())
    p.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_to_parquet(pd.DataFrame(rows), p)


def test_coverage_per_horizon_over_scored_coin_days(isolated_cache):
    from api.data.attention import close_archive

    d_old = YESTERDAY - timedelta(days=30)
    d_recent = YESTERDAY - timedelta(days=1)
    # Write PIT for d_old (AAA member, BBB excluded) and d_recent (AAA member)
    _write_pit(
        d_old,
        [
            {"symbol": "AAA", "state": "member", "coin_id": "aaa", "reason": ""},
            {"symbol": "BBB", "state": "excluded", "coin_id": "bbb", "reason": "no-market"},
        ],
    )
    _write_pit(
        d_recent,
        [{"symbol": "AAA", "state": "member", "coin_id": "aaa", "reason": ""}],
    )
    # Archive closes for AAA at d_old, d_old+3, d_old+7, d_old+14, d_old+30 (not d_recent because d_recent+3 > yesterday)
    for delta in (0, 3, 7, 14, 30):
        d = d_old + timedelta(days=delta)
        if d <= YESTERDAY:
            web_evidence.commit_point("close_1d", "AAA", d, 10.0 + delta, now=NOW, method="m",
                                      backfilled=(delta < 30), provider="binance-spot:USDT", positive=True)

    rep = close_archive.coverage_report(TODAY, (3, 7, 14, 30))
    # d_recent + 3 > yesterday so only d_old is in denominator for all 4 horizons
    for h in (3, 7, 14, 30):
        assert rep["horizons"][h]["total"] == 1
        assert rep["horizons"][h]["covered"] == 1


def test_coverage_counts_a_pair_only_when_both_closes_share_a_provider(isolated_cache):
    from api.data.attention import close_archive

    d0 = YESTERDAY - timedelta(days=5)
    _write_pit(d0, [{"symbol": "AAA", "state": "member", "coin_id": "aaa", "reason": ""}])
    web_evidence.commit_point("close_1d", "AAA", d0, 10.0, now=NOW, method="m", provider="binance-spot:USDT", positive=True)
    web_evidence.commit_point("close_1d", "AAA", d0 + timedelta(days=3), 11.0, now=NOW, method="m", provider="bybit-spot:USDT", positive=True)

    rep = close_archive.coverage_report(TODAY, (3,))
    assert rep["horizons"][3]["total"] == 1
    assert rep["horizons"][3]["covered"] == 0
    assert "AAA" in rep["missing_symbols"]


def test_backfilled_only_series_counts_toward_coverage_but_not_toward_the_live_share(isolated_cache):
    from api.data.attention import close_archive

    d0 = YESTERDAY - timedelta(days=5)
    _write_pit(d0, [{"symbol": "AAA", "state": "member", "coin_id": "aaa", "reason": ""}])
    web_evidence.commit_point("close_1d", "AAA", d0, 10.0, now=NOW, method="m", backfilled=True, provider="binance-spot:USDT", positive=True)
    web_evidence.commit_point("close_1d", "AAA", d0 + timedelta(days=3), 11.0, now=NOW, method="m", backfilled=True, provider="binance-spot:USDT", positive=True)

    rep = close_archive.coverage_report(TODAY, (3,))
    assert rep["horizons"][3]["covered"] == 1
    assert rep["live_share"] == 0.0


def test_calibration_allowed_per_horizon_at_95_percent_and_not_at_94_9():
    from api.data.attention import close_archive

    rep = {
        "horizons": {
            3: {"covered": 950, "total": 1000},
            7: {"covered": 949, "total": 1000},
            14: {"covered": 95, "total": 100},
            30: {"covered": 94, "total": 100},
        }
    }
    allowed = close_archive.calibration_allowed(rep)
    assert allowed == {3: True, 7: False, 14: True, 30: False}


def test_report_names_the_missing_symbols_and_tiers(isolated_cache):
    from api.data.attention import close_archive

    d0 = YESTERDAY - timedelta(days=5)
    _write_pit(d0, [{"symbol": "ZZZ", "state": "member", "coin_id": "zzz", "reason": ""}])
    rep = close_archive.coverage_report(TODAY, (3,))
    assert "ZZZ" in rep["missing_symbols"]
    assert "tiers" in rep


def test_zero_denominator_is_not_allowed():
    from api.data.attention import close_archive

    rep = {"horizons": {3: {"covered": 0, "total": 0}, 7: {"covered": 19, "total": 20}}}
    assert close_archive.calibration_allowed(rep) == {3: False, 7: True}


def _mkt(source_id: str, market: str, quote: str, kind: str = "spot"):
    from api.models.pair_trading.universe import Market

    return Market.model_construct(
        source_id=source_id,
        market=market,
        quote=quote,
        kind=kind,
        multiplier=1.0,
        status="verified",
    )


def test_pair_bars_tier_reads_verified_1d_bars_only(isolated_cache, monkeypatch):
    from api.data.attention import close_archive
    from api.data.pair_trading import identity

    mkt = _mkt("binance-spot", "SOLUSDT", "USDT")
    monkeypatch.setattr(identity, "verified_market", lambda cid, sid: mkt if cid == "solana" and sid == "binance-spot" else None)
    monkeypatch.setattr(bar_store, "primary_series", lambda cid, interval: ("binance-spot", "SOLUSDT") if cid == "solana" and interval == "1d" else None)
    bars_df = pd.DataFrame([
        {"ts_open": datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), "close": 180.0},
    ])
    monkeypatch.setattr(
        bar_store,
        "read_bars",
        lambda cid, interval, start, end, source_id=None, now=None: type("_BS", (), {"state": "ok", "bars": bars_df})(),
    )

    out = close_archive.from_pair_bars("solana", "SOL", TODAY)
    assert out == {YESTERDAY: (180.0, "binance-spot:USDT")}


def test_pair_bars_tier_uses_the_same_provider_tag_rule(isolated_cache, monkeypatch):
    from api.data.attention import close_archive
    from api.data.pair_trading import identity

    mkt = _mkt("bybit-linear", "SOLUSDC", "USDC", kind="perp")
    monkeypatch.setattr(identity, "verified_market", lambda cid, sid: mkt)
    monkeypatch.setattr(bar_store, "primary_series", lambda cid, interval: ("bybit-linear", "SOLUSDC"))
    bars_df = pd.DataFrame([
        {"ts_open": datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), "close": 180.0},
    ])
    monkeypatch.setattr(
        bar_store,
        "read_bars",
        lambda cid, interval, start, end, source_id=None, now=None: type("_BS", (), {"state": "ok", "bars": bars_df})(),
    )

    out = close_archive.from_pair_bars("solana", "SOL", TODAY)
    assert out == {YESTERDAY: (180.0, "bybit-perp:USDC")}


def test_pair_bars_never_overwrite_a_stored_close(isolated_cache, monkeypatch):
    from api.data.attention import close_archive
    from api.data.pair_trading import identity

    web_evidence.commit_point("close_1d", "SOL", YESTERDAY, 175.0, now=NOW, method="m", provider="binance-spot:USDT", positive=True)
    mkt = _mkt("binance-spot", "SOLUSDT", "USDT")
    monkeypatch.setattr(identity, "verified_market", lambda cid, sid: mkt)
    monkeypatch.setattr(bar_store, "primary_series", lambda cid, interval: ("binance-spot", "SOLUSDT"))
    bars_df = pd.DataFrame([
        {"ts_open": datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc), "close": 999.0},
    ])
    monkeypatch.setattr(
        bar_store,
        "read_bars",
        lambda cid, interval, start, end, source_id=None, now=None: type("_BS", (), {"state": "ok", "bars": bars_df})(),
    )

    close_archive.archive_day(TODAY, ["SOL"], NOW, coin_ids={"SOL": "solana"})
    assert store.read_points("close_1d", "SOL") == [(YESTERDAY, 175.0)]


def test_unverified_identity_gives_no_close(isolated_cache, monkeypatch):
    from api.data.attention import close_archive
    from api.data.pair_trading import identity

    monkeypatch.setattr(identity, "verified_market", lambda cid, sid: None)
    monkeypatch.setattr(bar_store, "primary_series", lambda cid, interval: ("binance-spot", "SOLUSDT"))
    assert close_archive.from_pair_bars("solana", "SOL", TODAY) == {}


def test_pair_folder_without_the_day_gives_no_close_and_falls_through(isolated_cache, monkeypatch):
    from api.data.attention import close_archive
    from api.data.pair_trading import identity

    mkt = _mkt("binance-spot", "SOLUSDT", "USDT")
    monkeypatch.setattr(identity, "verified_market", lambda cid, sid: mkt)
    monkeypatch.setattr(bar_store, "primary_series", lambda cid, interval: ("binance-spot", "SOLUSDT"))
    monkeypatch.setattr(
        bar_store,
        "read_bars",
        lambda cid, interval, start, end, source_id=None, now=None: type("_BS", (), {"state": "ok", "bars": pd.DataFrame()})(),
    )
    assert close_archive.from_pair_bars("solana", "SOL", TODAY) == {}


def test_stale_pair_series_falls_through_per_day(isolated_cache, monkeypatch):
    from api.data.attention import close_archive
    from api.data.pair_trading import identity

    d_old = YESTERDAY - timedelta(days=2)
    mkt = _mkt("binance-spot", "SOLUSDT", "USDT")
    monkeypatch.setattr(identity, "verified_market", lambda cid, sid: mkt)
    monkeypatch.setattr(bar_store, "primary_series", lambda cid, interval: ("binance-spot", "SOLUSDT"))
    bars_df = pd.DataFrame([
        {"ts_open": datetime(d_old.year, d_old.month, d_old.day, 0, 0, tzinfo=timezone.utc), "close": 170.0},
    ])
    monkeypatch.setattr(
        bar_store,
        "read_bars",
        lambda cid, interval, start, end, source_id=None, now=None: type("_BS", (), {"state": "stale", "bars": bars_df})(),
    )
    out = close_archive.from_pair_bars("solana", "SOL", TODAY)
    assert out == {d_old: (170.0, "binance-spot:USDT")}
    assert YESTERDAY not in out


def test_tier_choice_is_per_day(isolated_cache, monkeypatch):
    from api.data.attention import close_archive, close_fetch
    from api.data.pair_trading import identity
    from api.models.pair_trading.universe import Market

    d1, d2, d3 = YESTERDAY - timedelta(days=2), YESTERDAY - timedelta(days=1), YESTERDAY
    _write_ohlcv("SOL", [(datetime(d1.year, d1.month, d1.day, 0, 0, tzinfo=timezone.utc), 100.0, "binance")])

    mkt = _mkt("bybit-spot", "SOLUSDT", "USDT")
    monkeypatch.setattr(identity, "verified_market", lambda cid, sid: mkt)
    monkeypatch.setattr(bar_store, "primary_series", lambda cid, interval: ("bybit-spot", "SOLUSDT"))
    bars_df = pd.DataFrame([
        {"ts_open": datetime(d2.year, d2.month, d2.day, 0, 0, tzinfo=timezone.utc), "close": 105.0},
    ])
    monkeypatch.setattr(
        bar_store,
        "read_bars",
        lambda cid, interval, start, end, source_id=None, now=None: type("_BS", (), {"state": "ok", "bars": bars_df})(),
    )
    monkeypatch.setattr(
        close_fetch,
        "fetch_missing_closes",
        lambda sym, today, missing_days, overlap_ref, **kw: (
            {d3: (110.0, "kraken-spot:USD")} if sym == "SOL" and d3 in missing_days else {}
        ),
    )

    summary = close_archive.archive_day(TODAY, ["SOL"], NOW, coin_ids={"SOL": "solana"})
    assert summary["tiers"] == {"ohlcv": 1, "pair_bars": 1, "fetch": 1}
    rows = web_evidence.read_rows("close_1d", "SOL")
    assert rows[d1].source == "binance-spot:USDT"
    assert rows[d2].source == "bybit-spot:USDT"
    assert rows[d3].source == "kraken-spot:USD"
    assert rows[d1].method == "ohlcv-cache"
    assert rows[d2].method == "pair-bars"
    assert rows[d3].method == "spot-fetch"
    assert close_archive.same_provider_pair(rows, d1, 1) is False


def test_no_second_database_connection_is_opened():
    from api.data.attention import close_archive

    text = Path(close_archive.__file__).read_text(encoding="utf-8")
    assert "_connect" not in text
    assert ("sqlite3." + "connect(") not in text
    assert ("duckdb." + "connect(") not in text


def test_seed_runs_once_per_coin_and_only_before_the_first_live_day(isolated_cache):
    from api.data.attention import close_archive

    d_live = YESTERDAY - timedelta(days=2)
    web_evidence.commit_point(
        "close_1d", "SOL", d_live, 100.0,
        now=datetime(d_live.year, d_live.month, d_live.day, 7, 40, tzinfo=timezone.utc) + timedelta(days=1),
        method="close_archive", backfilled=False, provider="binance-spot:USDT", positive=True,
    )
    rows_ohlcv = [
        (datetime((d_live - timedelta(days=2)).year, (d_live - timedelta(days=2)).month, (d_live - timedelta(days=2)).day, 0, 0, tzinfo=timezone.utc), 90.0, "binance"),
        (datetime((d_live + timedelta(days=1)).year, (d_live + timedelta(days=1)).month, (d_live + timedelta(days=1)).day, 0, 0, tzinfo=timezone.utc), 105.0, "binance"),
        (datetime(YESTERDAY.year, YESTERDAY.month, YESTERDAY.day, 0, 0, tzinfo=timezone.utc), 110.0, "binance"),
    ]
    _write_ohlcv("SOL", rows_ohlcv)
    s1 = close_archive.archive_day(TODAY, ["SOL"], NOW)
    assert s1["written"] == 2  # d_live-2 (backfilled) and YESTERDAY (live); d_live+1 is skipped (>= first_live_day and < yesterday)
    ev = web_evidence.read_rows("close_1d", "SOL")
    assert ev[d_live - timedelta(days=2)].backfilled is True
    assert ev[YESTERDAY].backfilled is False
    assert (d_live + timedelta(days=1)) not in ev
    s2 = close_archive.archive_day(TODAY, ["SOL"], NOW)
    assert s2["written"] == 0


def test_a_coin_joining_the_scored_set_later_is_seeded_backfilled(isolated_cache):
    from api.data.attention import close_archive

    _write_ohlcv(
        "NEWC",
        [(datetime((YESTERDAY - timedelta(days=i)).year, (YESTERDAY - timedelta(days=i)).month, (YESTERDAY - timedelta(days=i)).day, 0, 0, tzinfo=timezone.utc), 10.0 + i, "binance")
         for i in range(5)],
    )
    close_archive.archive_day(TODAY, ["NEWC"], NOW)
    ev = web_evidence.read_rows("close_1d", "NEWC")
    assert len(ev) == 5
    assert ev[YESTERDAY].backfilled is False
    assert all(ev[YESTERDAY - timedelta(days=i)].backfilled is True for i in range(1, 5))


def test_seed_never_changes_a_live_row(isolated_cache):
    from api.data.attention import close_archive

    web_evidence.commit_point("close_1d", "SOL", YESTERDAY, 123.45, now=NOW, method="m", backfilled=False, provider="binance-spot:USDT", positive=True)
    _write_ohlcv("SOL", [(datetime(YESTERDAY.year, YESTERDAY.month, YESTERDAY.day, 0, 0, tzinfo=timezone.utc), 999.0, "binance")])
    close_archive.archive_day(TODAY, ["SOL"], NOW)
    assert store.read_points("close_1d", "SOL") == [(YESTERDAY, 123.45)]


def test_seed_is_capped_at_120_days_and_runs_one_write_per_coin(isolated_cache, monkeypatch):
    from api.data.attention import close_archive

    syms = [f"C{i:03d}" for i in range(99)]  # + BTC = 100 coins
    for sym in ["BTC", *syms]:
        rows = [
            (datetime((YESTERDAY - timedelta(days=d)).year, (YESTERDAY - timedelta(days=d)).month, (YESTERDAY - timedelta(days=d)).day, 0, 0, tzinfo=timezone.utc), 10.0 + d, "binance")
            for d in range(150)  # deeper than 120
        ]
        _write_ohlcv(sym, rows)

    json_calls = 0
    series_calls = 0
    real_json = web_evidence.cache._atomic_write_json
    real_series = store.write_series

    def spy_json(*a, **kw):
        nonlocal json_calls
        json_calls += 1
        return real_json(*a, **kw)

    def spy_series(*a, **kw):
        nonlocal series_calls
        series_calls += 1
        return real_series(*a, **kw)

    monkeypatch.setattr(web_evidence.cache, "_atomic_write_json", spy_json)
    monkeypatch.setattr(store, "write_series", spy_series)

    summary = close_archive.archive_day(TODAY, syms, NOW)
    assert summary["written"] == 100 * 120
    assert json_calls == 100 and series_calls == 100
    assert len(store.read_points("close_1d", "C000")) == 120
