"""Supply evidence: Bybit borrow + CoinGecko treasury + not-built families (Phase 06 Stage 2b, S2-F1)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from api.analytics.pair_trading import supply
from api.data.pair_trading import coingecko_store as st, sources, supply_store
from api.data.pair_trading import supply_treasury_coingecko as tr
from api.tests.pair_trading.cg_fakes import FakeCodec, RaisingCodec, set_pending

NOW = datetime(2026, 12, 9, 13, 0, tzinfo=timezone.utc)
AT = datetime(2026, 12, 9, 12, 0, 5, tzinfo=timezone.utc)
ROW = {"coin_id": "bitcoin", "symbol": "BTC", "vipLevel": "No VIP", "currency": "BTC", "borrowable": False,
       "hourlyBorrowRate": "0.0000015021220000", "maxBorrowingAmount": "3"}


@pytest.fixture(autouse=True)
def _codec(monkeypatch):
    monkeypatch.setattr(st, "DEFAULT_CODEC", FakeCodec())


def _sample(day=date(2026, 12, 9), rows=(ROW,), not_covered=("dogecoin",), at=AT):
    supply_store.append_sample("bybit-margin", day, {"rows": list(rows), "not_covered": list(not_covered)},
                               fetched_at=at)


def _treasury(coin="bitcoin", covered=True, at=AT):
    for entity in tr.ENTITIES:
        doc = {"coin_id": coin, "entity": entity, "covered": covered}
        if covered:
            doc |= {"total_holdings": 1000.5, "entries": [{"name": "Holder A", "symbol": "HA", "country": "US",
                                                           "total_holdings": 500, "total_entry_value_usd": 1e9,
                                                           "percentage_of_total_supply": 2.4}]}
        st.replace_newest(tr.SOURCE_ID, f"{coin}__{entity}", doc, fetched_at=at)


def test_nothing_collected_reads_as_named_states():
    r = supply.evidence("bitcoin", "BTC", NOW)
    (b,) = r.borrow
    assert b.state == "not-collected-yet" and b.hourly_borrow_rate is None and b.per_account_borrow_cap is None
    assert {t.state for t in r.treasury} == {"not-collected-yet"}
    assert {f.family for f in r.not_built} == {"staking", "exchange-balances", "labelled-transfers", "buyback-burn"}
    assert {f.reason for f in r.not_built} == {"no-approved-source"}
    assert r.generated_at == "2026-12-09T13:00:00Z" and r.chart_health is None
    assert {s.source_id for s in r.sources} == {"bybit-margin", "coingecko-treasury"}


def test_latest_borrow_sample_dated_with_borrowable_false_kept():
    _sample(date(2026, 12, 8), at=AT - timedelta(days=1))
    _sample()
    (b,) = supply.evidence("bitcoin", "BTC", NOW).borrow
    assert (b.state, b.sample_date, b.borrowable) == ("ok", "2026-12-09", False)
    assert b.hourly_borrow_rate == pytest.approx(0.000001502122) and b.per_account_borrow_cap == 3.0
    assert b.label == "Bybit hourly borrow rate (No VIP)" and b.cap_label == "per-account borrow cap"


def test_coin_bybit_does_not_list_is_not_covered_never_zero():
    _sample()
    (b,) = supply.evidence("dogecoin", "DOGE", NOW).borrow
    assert (b.state, b.sample_date, b.hourly_borrow_rate, b.borrowable) == ("not-covered", "2026-12-09", None, None)


def test_outage_reads_source_unavailable_with_the_last_good_date():
    _sample()
    sources.record_status("bybit-margin", ok=True, at="2026-12-09T12:00:05Z")
    sources.record_status("bybit-margin", ok=False, at="2026-12-10T12:00:05Z", reason="http-403")
    (b,) = supply.evidence("bitcoin", "BTC", NOW + timedelta(days=1)).borrow
    assert (b.state, b.last_good_date, b.hourly_borrow_rate) == ("source-unavailable", "2026-12-09", None)
    assert b.reason == "halted"


def test_old_sample_is_stale_past_the_source_limit():
    _sample()
    (b,) = supply.evidence("bitcoin", "BTC", AT + timedelta(seconds=172801)).borrow
    assert b.state == "stale" and b.hourly_borrow_rate is not None


def test_treasury_dated_via_coingecko_and_stale_after_24h():
    _treasury()
    r = supply.evidence("bitcoin", "BTC", NOW)
    assert {t.entity for t in r.treasury} == {"companies", "governments"}
    t = r.treasury[0]
    assert (t.state, t.fetched_at, t.label, t.total_holdings) == ("ok", "2026-12-09T12:00:05Z", "via CoinGecko",
                                                                  1000.5)
    assert t.entries[0].name == "Holder A" and t.page_limit == 250
    later = supply.evidence("bitcoin", "BTC", AT + timedelta(hours=24, seconds=1))
    assert {x.state for x in later.treasury} == {"stale"}


def test_treasury_not_covered_and_unreadable():
    _treasury(covered=False)
    assert {t.state for t in supply.evidence("bitcoin", "BTC", NOW).treasury} == {"not-covered"}
    assert {t.state for t in supply.evidence("pepe", "PEPE", NOW).treasury} == {"not-covered"}


def test_treasury_unreadable_is_source_unavailable(monkeypatch):
    _treasury()
    monkeypatch.setattr(st, "DEFAULT_CODEC", RaisingCodec())
    r = supply.evidence("bitcoin", "BTC", NOW)
    assert {t.state for t in r.treasury} == {"source-unavailable"} and all(t.total_holdings is None for t in r.treasury)


def test_display_not_approved_shows_nothing_stored():
    _sample()
    _treasury()
    set_pending("bybit-margin", "coingecko-treasury")
    r = supply.evidence("bitcoin", "BTC", NOW)
    assert r.borrow[0].state == "not-approved" and r.borrow[0].hourly_borrow_rate is None
    assert {t.state for t in r.treasury} == {"not-approved"} and all(not t.entries for t in r.treasury)


def test_borrowable_not_a_bool_is_not_stated_and_coverage_counts_only_dated_rows():
    _sample(rows=({**ROW, "borrowable": "false"},))
    r = supply.evidence("bitcoin", "BTC", NOW)
    assert r.borrow[0].state == "ok" and r.borrow[0].borrowable is None
    assert next(s for s in r.sources if s.source_id == "bybit-margin").covered == 1
    r = supply.evidence("dogecoin", "DOGE", NOW)
    assert next(s for s in r.sources if s.source_id == "bybit-margin").covered == 0
