"""Real CCXT discovery/parser backed solely by provider-shaped decoded responses."""
import copy
import json
import pandas as pd
from api.tests.comparison_fixture import EPOCH, contained, root

TICKERS = ["NVDA", "SP500", *[f"EQ{i:02d}" for i in range(30)]]
CRYPTO = ["BTC", "ETH", "HYPE", "THIN", *[f"C{i:02d}" for i in range(30)]]


def factory(*, include_crypto=False):
    import ccxt
    # Capture the real type/initializer, but construct NOTHING before install().
    exchange_type = ccxt.hyperliquid
    initialize = ccxt.Exchange.__init__
    def blocked(reason):
        with contained(root() / "attempts.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"attempt": reason}) + "\n")
        raise RuntimeError(reason)
    spot = {"tokens": [{"name": "USDC", "index": 0, "weiDecimals": 8, "szDecimals": 8}], "universe": []}

    def now():
        clock = contained(root() / "clock.json")
        return pd.Timestamp(json.loads(clock.read_text(encoding="utf-8"))["epoch"] if clock.exists() else EPOCH)

    def transport(url, method="GET", headers=None, body=None):
        payload = json.loads(body)
        if url != "https://api.hyperliquid.xyz/info" or method != "POST":
            blocked("unknown-fixture-endpoint")
        kind = payload["type"]
        if kind == "exchangeStatus":
            response = {"specialStatuses": None, "time": int(now().timestamp() * 1000)}
        elif kind == "spotMeta":
            response = spot
        elif kind == "spotMetaAndAssetCtxs":
            response = [spot, []]
        elif kind == "perpDexs":
            response = [None, *[{"name": f"decoy{i}"} for i in range(1, 10)], {"name": "xyz"}]
        elif kind == "metaAndAssetCtxs":
            if payload.get("dex", "") not in {"", "xyz", *[f"decoy{i}" for i in range(1, 10)]}:
                blocked("unknown-fixture-dex")
            universe = [{"name": ticker, "szDecimals": 3, "maxLeverage": 20, "isDelisted": False} for ticker in CRYPTO] if include_crypto and not payload.get("dex") else []
            response = [{"collateralToken": 0, "universe": universe}, [{"markPx": "107.25"} for _ in universe]]
            if payload.get("dex") == "xyz":
                response = [{"collateralToken": 0, "universe": [{"name": "xyz:" + ticker, "szDecimals": 3, "maxLeverage": 20, "isDelisted": False} for ticker in TICKERS]}, [{"markPx": "107.25"} for _ in TICKERS]]
        elif kind == "candleSnapshot":
            request = payload["req"]
            coin = request["coin"]
            ticker = coin.removeprefix("xyz:")
            if not (coin == "xyz:" + ticker and ticker in TICKERS) and not (include_crypto and coin in CRYPTO):
                blocked("unknown-fixture-ticker")
            tf = request["interval"]
            if tf not in {"15m", "1h", "4h", "1d", "1w"}:
                blocked("unknown-fixture-interval")
            frequencies = {"15m": "15min", "1h": "1h", "4h": "4h", "1d": "1D", "1w": "7D"}
            end = now().floor("15min" if coin.startswith("xyz:") else frequencies[tf])
            times = pd.date_range(end=end, periods=120, freq=frequencies[tf])
            response = [{"t": int(at.timestamp() * 1000), "T": int(at.timestamp() * 1000) + 1, "s": request["coin"], "i": tf, "o": str(100 + i), "h": str(102 + i), "l": str(99 + i), "c": str(101 + i), "v": "1000", "n": 7} for i, at in reversed(list(enumerate(times)))]
        else:
            blocked("unknown-fixture-request")
        with contained(root() / "synthetic-calls.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"request": payload}) + "\n")
        return copy.deepcopy(response)


    def create(config=None):
        native_config = {"enableRateLimit": True, "options": {"fetchMarkets": {"hip3": {"dexes": ["xyz"]}}}}
        if config == native_config:
            settings = config
        elif include_crypto and config is None:
            settings = {}
        else:
            raise RuntimeError("undeclared fixture constructor")
        if ccxt.Exchange.__init__ is initialize:
            raise RuntimeError("synthetic SDK requires the installed provider guard")
        # This one explicitly authorized initializer bypasses the constructor
        # denial; every transport remains guarded, including during initialization.
        exchange = exchange_type.__new__(exchange_type)
        exchange.fetch = transport
        initialize(exchange, settings)
        exchange.fetch = transport
        exchange.milliseconds = lambda: int(now().timestamp() * 1000)
        # Keep enableRateLimit=True on settings, but avoid real time.sleep against a frozen clock.
        exchange.throttle = lambda cost=None: None
        return exchange
    return create
