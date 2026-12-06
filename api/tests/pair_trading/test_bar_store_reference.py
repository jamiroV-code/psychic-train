"""Reference series share the coin's series (review 2026-11-21, contract ruling on REF 5 rule 8): `btc-reference` on
binance-spot BTCUSDT reads the bitcoin series folder; no second copy, no extra request. Plus the per-series write
lock and a prune that survives a folder it cannot remove yet."""
from __future__ import annotations

import copy
import shutil
import threading
from datetime import datetime, timedelta, timezone

import pandas as pd

from api.data.pair_trading import bar_store, collector
from api.tests.pair_trading.fixtures.bars.helpers import REGISTRY, bars, install

NOW = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)
DAY = datetime(2026, 11, 18, 0, 0, tzinfo=timezone.utc)


def test_btc_reference_reads_the_bitcoin_series(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1h", bars(DAY, 6, "1h", skip={2}), now=NOW)
    ref = bar_store.read_bars("btc-reference", "1h", DAY, NOW, now=NOW)
    coin = bar_store.read_bars("bitcoin", "1h", DAY, NOW, source_id="binance-spot", now=NOW)
    assert ref.state == "ok" and (ref.source_id, ref.market.market) == ("binance-spot", "BTCUSDT")
    pd.testing.assert_frame_equal(ref.frame, coin.frame)
    assert ref.gaps == coin.gaps and ref.first_bar == coin.first_bar
    assert not (bar_store._root() / "btc-reference").exists()                  # no second copy
    usd = bar_store.read_usd_bars("btc-reference", "1h", DAY, NOW, now=NOW)
    assert list(usd.frame["ts_open"]) == list(coin.frame["ts_open"])


def test_a_reference_market_without_a_coin_series_stays_not_collected_yet(tmp_path, monkeypatch, isolated_cache):
    reg = copy.deepcopy(REGISTRY)
    reg["references"]["btc-reference"]["markets"][0]["source_id"] = "bybit-spot"
    reg["references"]["btc-reference"]["markets"][0]["market"] = "XBTUSDT"     # no coin holds this market
    install(tmp_path, monkeypatch, registry=reg)
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1h", bars(DAY, 3, "1h"), now=NOW)
    s = bar_store.read_bars("btc-reference", "1h", DAY, NOW, now=NOW)
    assert s.state == "not-collected-yet" and s.frame.empty and s.first_bar is None


def test_the_collector_never_fetches_a_reference_that_a_coin_series_carries(tmp_path, monkeypatch, isolated_cache):
    install(tmp_path, monkeypatch)
    ids = {cid for kind in ("bars", "conversion") for cid, _, _ in collector.series(kind)}
    assert "btc-reference" not in ids and "bitcoin" in ids


def test_concurrent_writers_of_one_partition_lose_no_bar(tmp_path, monkeypatch, isolated_cache):
    """Low 1: read-merge-replace under the per-series lock."""
    install(tmp_path, monkeypatch)
    errors = []

    def writer(offset):
        try:
            for k in range(6):
                start = DAY + timedelta(minutes=offset + 8 * k)
                bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1m", bars(start, 1), now=NOW)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    s = bar_store.read_bars("bitcoin", "1m", DAY, NOW, source_id="binance-spot", now=NOW)
    assert len(s.frame) == 48 and s.gaps == []
    assert bar_store.series_stats("bitcoin", "binance-spot", "BTCUSDT", "1m")[2] == 0


def test_prune_survives_a_folder_it_cannot_remove_yet(tmp_path, monkeypatch, isolated_cache):
    """Low 2: Windows refuses the removal while /collection saves the summary there; the next prune removes it."""
    install(tmp_path, monkeypatch)
    bar_store.write_bars("bitcoin", "binance-spot", "BTCUSDT", "1m", bars(NOW - timedelta(days=40), 3), now=NOW)

    def refuse(path, *a, **k):
        raise PermissionError(32, "The process cannot access the file", str(path))

    real = shutil.rmtree
    monkeypatch.setattr(bar_store.shutil, "rmtree", refuse)
    assert bar_store.prune(NOW) == 3
    monkeypatch.setattr(bar_store.shutil, "rmtree", real)
    assert bar_store.prune(NOW) == 0
    assert not bar_store.series_dir("bitcoin", "binance-spot", "BTCUSDT", "1m").exists()
