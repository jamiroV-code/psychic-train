"""Deterministic drawable scenarios, written through production cache publishers."""
import json
import os
import shutil
import pandas as pd
from api.tests.comparison_fixture import EPOCH, contained, manifest_path, write_manifest

COINS = [f"C{i:02d}" for i in range(30)]
EQUITIES = [f"EQ{i:02d}" for i in range(30)]
CRYPTO_SYMBOLS = ("BTC", "ETH", "HYPE", *COINS)
SNAPSHOT_SYMBOLS = (*CRYPTO_SYMBOLS, "THIN")
CRYPTO_INTERVALS = ("15m", "1h", "4h", "1d")


def scenario_files(data):
    """Preflight the entire declared data set before restoring a single byte."""
    from api.data import cache, equities_hyperliquid as native
    from api.tests.comparison_fixture import root
    prices = {contained(path) for symbol in SNAPSHOT_SYMBOLS for tf in CRYPTO_INTERVALS for path in (cache.ohlcv_path(symbol, tf), cache.ohlcv_meta_path(symbol, tf))}
    native_root = contained(root() / native.GENERATION)
    result = []
    for relative, snapshot in data["scenario_files"].items():
        path = contained(root() / relative)
        backup = contained(root() / snapshot)
        is_native = False
        if path.is_relative_to(native_root):
            parts = path.relative_to(native_root).parts
            is_native = len(parts) == 2 and parts[0] in {"NVDA", *EQUITIES} and (
                parts[1] == "ticker.json" or any(parts[1].startswith(tf + "-") and parts[1].endswith(".parquet") for tf in NativeFixture.timeframes)
            )
        if path not in prices and not is_native:
            raise RuntimeError("scenario restoration is restricted to declared price data")
        expected = contained(root() / "scenario-baseline" / path.relative_to(root()))
        if backup != expected or not backup.is_file():
            raise RuntimeError("scenario snapshot is missing or inconsistent")
        result.append((path, backup))
    return result


class NativeFixture:
    timeframes = {value: value for value in ("15m", "1h", "4h", "1d", "1w")}

    def __init__(self, ticker, offset=0):
        self.ticker, self.offset = ticker, offset
        self.markets = {ticker: {"id": "xyz:" + ticker, "symbol": ticker + "/USDC:USDC", "active": True, "swap": True, "info": {"baseName": "xyz:" + ticker}}}

    def fetch_ohlcv(self, symbol, timeframe, since, limit):
        frequencies = {"15m": "15min", "1h": "1h", "4h": "4h", "1d": "1D", "1w": "7D"}
        end = pd.Timestamp(EPOCH)
        times = pd.date_range(end=end, periods=120, freq=frequencies[timeframe])
        return [[int(at.timestamp() * 1000), 100 + i + self.offset, 102 + i + self.offset, 99 + i + self.offset, 101 + i + self.offset, 1000] for i, at in enumerate(times)]


def seed():
    from api.data import cache, equities_hyperliquid as native
    from api.scripts.seed_e2e_cache import _bars
    coins, equities = COINS, EQUITIES
    for index, symbol in enumerate(coins):
        for timeframe in ("15m", "1h", "4h", "1d"):
            cache.write_ohlcv(symbol, timeframe, _bars(timeframe, 500 if timeframe == "1d" else 120, 100 + index), fetched_at=pd.Timestamp(EPOCH))
    for index, ticker in enumerate(equities):
        native.refresh_ticker(ticker, exchange=NativeFixture(ticker, index), now=pd.Timestamp(EPOCH))
    from api.tests import equities_fixtures
    from api.data import equities_calendar, symbol_index
    import time
    native.refresh_ticker("NVDA", exchange=NativeFixture("NVDA"), now=pd.Timestamp(EPOCH))
    equities_fixtures.seed("NVDA", equities_calendar.last_due_session(pd.Timestamp(EPOCH)), fetched_at=pd.Timestamp(EPOCH))
    # Pre-seed fresh local symbol suggestion indexes inside the disposable cache
    # root so add-coin/add-ticker typing never spawns a live CoinGecko/SEC/ccxt build.
    built_at = time.time()
    symbol_index._write("coins.json", {"built_at": built_at, "rows": [{"symbol": sym, "name": sym, "venues": ["Hyperliquid"], "rank": idx} for idx, sym in enumerate(SNAPSHOT_SYMBOLS)]})
    symbol_index._write("tickers.json", {"built_at": built_at, "rows": [{"symbol": sym, "name": sym, "venues": ["Hyperliquid"], "rank": idx} for idx, sym in enumerate(("NVDA", "SP500", "SYNA", "SYNB", "SYNC", "SYNTHIN", *equities))]})
    native_meta = cache.CACHE_ROOT / native.GENERATION / "NVDA" / "ticker.json"
    contained(cache.CACHE_ROOT / "native-baseline.json").write_bytes(native_meta.read_bytes())
    watchlist = contained(os.environ["SCREENER_WATCHLIST_PATH"])
    equity_list = contained(os.environ["SCREENER_EQUITIES_PATH"])
    backups = {}
    paths = [contained(path) for symbol in SNAPSHOT_SYMBOLS for tf in CRYPTO_INTERVALS for path in (cache.ohlcv_path(symbol, tf), cache.ohlcv_meta_path(symbol, tf))]
    for ticker in ("NVDA", *equities):
        metadata = contained(cache.CACHE_ROOT / native.GENERATION / ticker / "ticker.json")
        publication = json.loads(metadata.read_text(encoding="utf-8"))
        paths.extend(contained(metadata.parent / outcome["frame"]) for outcome in publication["intervals"].values() if outcome.get("frame"))
        paths.append(metadata)
    for path in paths:
        backup = contained(cache.CACHE_ROOT / "scenario-baseline" / path.relative_to(cache.CACHE_ROOT))
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, backup)
        backups[str(path.relative_to(cache.CACHE_ROOT))] = str(backup.relative_to(cache.CACHE_ROOT))
    baseline_watchlist = watchlist.read_text(encoding="utf-8")
    baseline_equities = equity_list.read_text(encoding="utf-8")
    data = json.loads(manifest_path().read_text(encoding="utf-8"))
    data["scenarios"] = {"crowded30": {"coins": coins, "equities": equities, "references": ["BTC", "HYPE"]}, "baseline": {"watchlist": json.loads(baseline_watchlist), "equities": json.loads(baseline_equities)}}
    data["scenario_files"] = backups
    write_manifest(data)


def activate(name):
    data = json.loads(manifest_path().read_text(encoding="utf-8"))
    if name == "baseline":
        coins = data["scenarios"][name]["watchlist"]
        from api.tests.comparison_fixture import root
        for path, backup in scenario_files(data):
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(backup, path)
        contained(root() / "clock.json").write_text(json.dumps({"epoch": EPOCH}), encoding="utf-8")
        data["scenario_as_of"] = EPOCH
        data.pop("last_update", None)
        write_manifest(data)
        equities = data["scenarios"][name]["equities"]
    elif name == "crowded30":
        coins = {"coins": data["scenarios"][name]["coins"]}
        equities = {"tickers": data["scenarios"][name]["equities"]}
    else:
        raise RuntimeError("unknown comparison scenario")
    contained(os.environ["SCREENER_WATCHLIST_PATH"]).write_text(json.dumps(coins), encoding="utf-8")
    contained(os.environ["SCREENER_EQUITIES_PATH"]).write_text(json.dumps(equities), encoding="utf-8")


def transition(source):
    from api.data import cache, equities_hyperliquid as native
    metadata = contained(cache.CACHE_ROOT / native.GENERATION / "NVDA" / "ticker.json")
    if source == "secondary":
        metadata.unlink(missing_ok=True)
    elif source == "primary":
        metadata.write_bytes(contained(cache.CACHE_ROOT / "native-baseline.json").read_bytes())
    else:
        raise RuntimeError("unknown source transition")
    contained(os.environ["SCREENER_EQUITIES_PATH"]).write_text(json.dumps({"tickers": ["NVDA"]}), encoding="utf-8")


def advance(symbol, timeframe):
    from api.data import cache
    seconds = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
    if timeframe not in seconds or symbol not in CRYPTO_SYMBOLS:
        raise RuntimeError("undeclared interval update")
    frame = cache.read_ohlcv(symbol, timeframe)
    if frame is None or frame.empty:
        raise RuntimeError("missing scenario frame")
    row = frame.iloc[-1].copy()
    row["timestamp"] += pd.Timedelta(seconds=seconds[timeframe])
    for column in ("open", "high", "low", "close"):
        row[column] += 7
    updated = pd.concat([frame, pd.DataFrame([row])], ignore_index=True)
    as_of = max(pd.Timestamp(EPOCH), pd.Timestamp(row["timestamp"]))
    cache.write_ohlcv(symbol, timeframe, updated, fetched_at=as_of)
    contained(cache.CACHE_ROOT / "clock.json").write_text(json.dumps({"epoch": as_of.isoformat()}), encoding="utf-8")
    data = json.loads(manifest_path().read_text(encoding="utf-8"))
    data["scenario_as_of"] = as_of.isoformat()
    data["last_update"] = {"symbol": symbol, "timeframe": timeframe, "timestamp": row["timestamp"].isoformat(), "close": float(row["close"])}
    write_manifest(data)
