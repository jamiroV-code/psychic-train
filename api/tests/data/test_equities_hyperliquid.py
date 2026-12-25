"""Native publication outcomes, including retained frames and identity rejection."""
import pandas as pd
import pytest
from api.data import equities_hyperliquid as native


class FixtureExchange:
    timeframes = {tf: tf for tf in ("15m", "1h", "4h", "1d", "1w")}
    markets = {"fixture": {"id": "xyz:ACME", "symbol": "ACME/USDC:USDC", "active": True, "swap": True, "info": {"baseName": "xyz:ACME"}}}

    def __init__(self):
        self.close = 12
        self.failed = set()

    def fetch_ohlcv(self, symbol, timeframe, since, limit):
        if timeframe in self.failed:
            raise RuntimeError("fixture interval outage")
        # Saturday and Sunday opens deliberately remain native, including weekly.
        # The high follows the close, so every bar is well-formed for the Step R audit (high >= max(open, close)).
        return [
            [1795824000000, 10, max(14, self.close), 9, self.close, 100],
            [1795910400000, 11, max(15, self.close + 1), 10, self.close + 1, 101],
        ]


def test_native_intervals_keep_weekend_and_replace_forming_without_splice(isolated_cache):
    exchange = FixtureExchange()
    now = pd.Timestamp("2026-11-30T12:00:00Z")
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    before, frames = native.capture("ACME")
    assert set(frames) == set(exchange.timeframes)
    assert all(frame.close.tolist() == [12, 13] for frame in frames.values())
    assert frames["1w"].timestamp.tolist() == frames["15m"].timestamp.tolist()
    exchange.close = 32
    exchange.failed = {"4h"}
    native.refresh_ticker("ACME", exchange=exchange, now=now + pd.Timedelta(minutes=15))
    after, updated = native.capture("ACME")
    assert updated["4h"].close.tolist() == [12, 13]
    assert updated["1d"].close.tolist() == [32, 33]
    assert after["intervals"]["4h"]["frame"] == before["intervals"]["4h"]["frame"]
    assert after["intervals"]["4h"]["error"] == "acquisition-failed"
    assert after["intervals"]["1d"]["frame"] != before["intervals"]["1d"]["frame"]


def test_mismatched_frame_identity_is_not_usable(isolated_cache):
    native.refresh_ticker("ACME", exchange=FixtureExchange(), now=pd.Timestamp("2026-11-30T12:00Z"))
    meta, _ = native.capture("ACME")
    path = isolated_cache / native.GENERATION / "ACME" / meta["intervals"]["1d"]["frame"]
    frame = pd.read_parquet(path)
    frame.attrs["frame_identity"] = "foreign-generation.parquet"
    frame.to_parquet(path, index=False)
    _, frames = native.capture("ACME")
    assert "1d" not in frames
    assert "4h" in frames


def test_repeated_publications_bound_artifacts_preserve_history_and_captured_reader(isolated_cache):
    from api.data import equities_prices
    exchange = FixtureExchange()
    now = pd.Timestamp("2026-11-30T12:00Z")
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    reader = equities_prices.read_ticker("ACME", now=now)
    directory = isolated_cache / native.GENERATION / "ACME"
    sentinel = directory / "owner.parquet"
    sentinel.write_bytes(b"unrelated owned artifact")
    legacy = isolated_cache / "equities_hl" / "ACME"
    legacy.mkdir(parents=True)
    (legacy / "1d.parquet").write_bytes(b"legacy retained history")
    for offset in range(8):
        exchange.close = 20 + offset
        native.refresh_ticker("ACME", exchange=exchange, now=now + pd.Timedelta(minutes=15 * offset))
    meta, frames = native.capture("ACME")
    assert all(frame.close.tolist() == [27, 28] for frame in frames.values())
    assert reader.read("1d")[0].df.close.tolist() == [12, 13]
    assert all(len(frame) == 2 for frame in frames.values())
    referenced = {outcome["frame"] for outcome in meta["intervals"].values()}
    assert all((directory / filename).exists() for filename in referenced)
    # At most a current and a safely retiring generation per native interval.
    assert len([path for path in directory.glob("*.parquet") if path != sentinel]) <= 10
    assert sentinel.read_bytes() == b"unrelated owned artifact"
    assert (legacy / "1d.parquet").read_bytes() == b"legacy retained history"


def test_failed_publication_retires_only_staged_operation_files(isolated_cache, monkeypatch):
    exchange = FixtureExchange()
    now = pd.Timestamp("2026-11-30T12:00Z")
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    directory = isolated_cache / native.GENERATION / "ACME"
    before = (directory / "ticker.json").read_bytes()
    files = {path.name for path in directory.iterdir()}
    def fail(*args, **kwargs):
        raise OSError("fixture publication failure")
    monkeypatch.setattr(native, "_publish", fail)
    exchange.close = 99
    with pytest.raises(OSError, match="fixture publication failure"):
        native.refresh_ticker("ACME", exchange=exchange, now=now)
    assert (directory / "ticker.json").read_bytes() == before
    assert {path.name for path in directory.iterdir()} == files
    assert native.capture("ACME")[1]["4h"].close.tolist() == [12, 13]


def test_partial_staging_failure_retains_failed_interval_and_no_orphan(isolated_cache, monkeypatch):
    from api.data import cache
    now = pd.Timestamp("2026-11-30T12:00Z")
    exchange = FixtureExchange()
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    directory = isolated_cache / native.GENERATION / "ACME"
    sentinel = directory / "not-a-native-snapshot.parquet"
    sentinel.write_bytes(b"preserve")
    original = cache._atomic_to_parquet
    def write(frame, path):
        result = original(frame, path)
        if path.name.startswith("4h-"):
            raise OSError("fixture staging failure after durable frame write")
        return result
    monkeypatch.setattr(cache, "_atomic_to_parquet", write)
    exchange.close = 66
    native.refresh_ticker("ACME", exchange=exchange, now=now + pd.Timedelta(minutes=15))
    meta, frames = native.capture("ACME")
    assert frames["4h"].close.tolist() == [12, 13]
    assert frames["1d"].close.tolist() == [66, 67]
    assert meta["intervals"]["4h"]["error"] == "acquisition-failed"
    assert sentinel.read_bytes() == b"preserve"
    assert len([path for path in directory.glob("*.parquet") if path != sentinel]) <= 10
    assert {path.name for path in directory.glob("4h-*.parquet")} == {meta["intervals"]["4h"]["frame"]}


def test_incremental_native_publication_retains_disconnected_older_history(isolated_cache):
    now = pd.Timestamp("2026-11-30T12:00Z")
    exchange = FixtureExchange()
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    exchange.fetch_ohlcv = lambda *args, **kwargs: [[int(now.timestamp() * 1000), 200, 205, 199, 204, 50]]
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    assert all(frame.close.tolist() == [12, 13, 204] for frame in native.capture("ACME")[1].values())



def test_first_publication_failure_leaves_no_unpublished_frames(isolated_cache, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("first publication failed")
    monkeypatch.setattr(native, "_publish", fail)
    with pytest.raises(OSError):
        native.refresh_ticker("ACME", exchange=FixtureExchange(), now=pd.Timestamp("2026-11-30T12:00Z"))
    assert native.capture("ACME") == ({}, {})
    assert list((isolated_cache / native.GENERATION / "ACME").glob("*.parquet")) == []


def test_cleanup_failure_is_reported_without_losing_new_authority(isolated_cache, monkeypatch):
    from pathlib import Path
    now = pd.Timestamp("2026-11-30T12:00Z")
    exchange = FixtureExchange()
    native.refresh_ticker("ACME", exchange=exchange, now=now)
    old, _ = native.capture("ACME")
    victim = old["intervals"]["4h"]["frame"]
    original = Path.unlink
    def unlink(path, *args, **kwargs):
        if path.name == victim:
            raise OSError("fixture cleanup failure")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "unlink", unlink)
    exchange.close = 92
    result = native.refresh_ticker("ACME", exchange=exchange, now=now)
    assert victim in result["cleanup_errors"]
    assert native.capture("ACME")[1]["4h"].close.tolist() == [92, 93]
    assert (isolated_cache / native.GENERATION / "ACME" / victim).exists()


def test_reader_during_fetch_and_overlapping_refresh_keep_coherent_authority(isolated_cache):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    from api.data import equities_prices
    now = pd.Timestamp("2026-11-30T12:00Z")
    native.refresh_ticker("ACME", exchange=FixtureExchange(), now=now)
    captured = equities_prices.read_ticker("ACME", now=now)
    entered, release = threading.Event(), threading.Event()
    first, second = FixtureExchange(), FixtureExchange()
    first.close, second.close = 22, 52
    original = first.fetch_ohlcv
    def hold(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return original(*args, **kwargs)
    first.fetch_ohlcv = hold
    with ThreadPoolExecutor(max_workers=3) as pool:
        a = pool.submit(native.refresh_ticker, "ACME", first, now)
        try:
            assert entered.wait(5)
            b = pool.submit(native.refresh_ticker, "ACME", second, now)
            read = pool.submit(native.capture, "ACME")
            _, frames = read.result(timeout=2)
            assert all(frame.close.tolist() == [12, 13] for frame in frames.values())
        finally:
            release.set()
        a.result(timeout=5)
        b.result(timeout=5)
    assert all(frame.close.tolist() == [52, 53] for frame in native.capture("ACME")[1].values())
    assert captured.read("4h")[0].df.close.tolist() == [12, 13]
