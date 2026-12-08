"""Owner-PC supply probe (Phase 06 Stage 2b, S2-I1): one read-only call per run, approved sources only, dated report."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.pair_trading import budget, coingecko_client as cg
from api.scripts import pair_trading_probe_supply as probe
from api.tests.pair_trading.cg_fakes import FAKE_KEY, Ledger, client, ctx, set_pending

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
BYBIT = (Path(__file__).parent / "fixtures" / "supply" / "bybit_vip_margin.json").read_bytes()
COINS = [("bitcoin", "BTC"), ("ethereum", "ETH"), ("solana", "SOL")]
TREASURY = {"total_holdings": 1234.5678, "total_value_usd": 9e10,
            "companies": [{"name": "Holder A", "symbol": "HA", "country": "US", "total_holdings": 777.125,
                           "total_entry_value_usd": 1e9, "total_current_value_usd": 5e10,
                           "percentage_of_total_supply": 2.4}]}


def rec(resp):
    seen = []

    def h(req):
        seen.append(str(req.url))
        return resp
    return h, seen


@pytest.fixture(autouse=True)
def _coins(monkeypatch):
    monkeypatch.setattr(probe, "_universe", lambda today: COINS)
    monkeypatch.setenv(cg.KEY_ENV, FAKE_KEY)


def test_bybit_one_call_counts_and_a_dated_report(isolated_cache, capsys):
    h, seen = rec(httpx.Response(200, content=BYBIT))
    doc = probe.probe_bybit(COINS, now=NOW, client_factory=lambda: client(h))
    assert len(seen) == 1 and doc["requests"] == 1 and doc["reason"] == ""
    assert (doc["universe"], doc["listed"], doc["borrowable_true"]) == (3, 2, 1)
    assert doc["not_covered"] == ["solana"] and doc["allow_list_missing"] == []
    p = probe.write_report(doc, now=NOW)
    assert p.is_relative_to(isolated_cache / "pair_trading" / "probe_supply" / "2026-12-09")
    assert b"\r" not in p.read_bytes()


def test_treasury_one_call_reports_shape_and_counts_never_values(isolated_cache):
    h, seen = rec(httpx.Response(200, json=TREASURY))
    c = ctx(lambda: NOW.timestamp(), Ledger(), fetchers={"coingecko-treasury": client(h)})
    doc = probe.probe_treasury(c, "bitcoin", "companies")
    assert len(seen) == 1 and "/companies/public_treasury/bitcoin" in seen[0] and "per_page=250" in seen[0]
    assert doc["requests"] == 1 and doc["entries"] == 1 and doc["allow_list_missing"] == []
    text = json.dumps(doc)
    assert "1234.5678" not in text and "777.125" not in text and "Holder A" not in text and FAKE_KEY not in text


@pytest.mark.parametrize("source", ["bybit-margin", "coingecko-treasury"])
def test_unapproved_source_is_refused_and_sends_nothing(isolated_cache, source, capsys):
    set_pending(source)
    h, seen = rec(httpx.Response(200, content=BYBIT))
    code = probe.main(["--source", source], transports={source: client(h)})
    assert code == probe.EXIT_REFUSED and seen == []
    assert not (isolated_cache / "pair_trading" / "probe_supply").exists()


def test_unknown_source_is_refused():
    with pytest.raises(SystemExit):
        probe.main(["--source", "okx-margin"])


def test_refused_ledger_grant_sends_nothing(isolated_cache, monkeypatch):
    monkeypatch.setattr(budget, "acquire", lambda *a, **k: budget.Refused("api.bybit.com", "halted", None))
    h, seen = rec(httpx.Response(200, content=BYBIT))
    doc = probe.probe_bybit(COINS, now=NOW, client_factory=lambda: client(h))
    assert seen == [] and doc["requests"] == 0 and doc["reason"] == "budget-refused"


def test_main_runs_one_call_and_prints_no_key(isolated_cache, capsys):
    h, seen = rec(httpx.Response(200, json=TREASURY))
    code = probe.main(["--source", "coingecko-treasury"], transports={"coingecko-treasury": client(h)},
                      ledger=Ledger())
    out = capsys.readouterr().out
    assert code == 0 and len(seen) == 1 and FAKE_KEY not in out and "report" in out
