"""Test-only D18 storage fixture and fail-closed real-app entrypoint.

Run as ``python -m api.tests.daily_gap_e2e seed|repair|restore|serve``.
No production offline behavior is introduced.
"""
import json
import os
from pathlib import Path
import sys
import tempfile


def root():
    value = Path(os.environ["SCREENER_CACHE_ROOT"]).resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    if os.environ.get("D18_E2E") != "1" or os.environ.get("COMPARISON_E2E") == "1" or value.parent != temp or not value.name.startswith("d18-e2e-") or len(value.name) < len("d18-e2e-") + 8:
        raise RuntimeError("D18 requires a unique d18-e2e-* directory directly beneath temp")
    return value


def seed(action):
    target = root()
    from api.tests.comparison_fixture import configure
    configure()
    from api.tests.comparison_guard import install
    install()
    if action not in {"seed", "repair", "restore"}:
        raise RuntimeError("unknown D18 fixture action")
    target = root()
    if action == "seed" and (target / "complete.parquet").exists():
        raise RuntimeError("D18 fixture already created; use targeted repair/restore")
    import pandas as pd
    from api.data import cache, fred_adapter
    from api.scripts.seed_e2e_cache import _bars, seed_regime
    from api.tests.comparison_fixture import contained
    complete_path = contained(target / "complete.parquet")
    target.mkdir(parents=True, exist_ok=True)
    if action == "seed":
        cache.bootstrap_cache_dirs()
        stamp = pd.Timestamp(os.environ["E2E_EPOCH"])
        if stamp.tzinfo is not None:
            stamp = stamp.tz_convert("UTC").tz_localize(None)
        seed_regime(stamp.normalize())
        # The legacy BTC-leg consumer uses weekly-average WTREGEN, while
        # the dashboard fixture seeds Wednesday-level WDTGAL. Both are
        # synthetic fixture series; materialize the legacy key as well.
        cache.write_liquidity_series(
            fred_adapter.TGA, cache.read_liquidity_series(fred_adapter.TGA_WEDNESDAY),
        )
        for symbol in ("BTC", "ETH", "THIN", "HYPE"):
            for tf in ("15m", "1h", "4h", "1d"):
                frame = _bars(tf, 20 if symbol == "THIN" else 500 if tf == "1d" else 120, 100.)
                cache.write_ohlcv(symbol, tf, frame, fetched_at=pd.Timestamp(os.environ["E2E_EPOCH"]))
                if symbol == "BTC" and tf == "1d":
                    frame.to_parquet(complete_path, index=False)
        (target / "watchlist.json").write_text(json.dumps({"coins": ["BTC", "ETH", "THIN"]}))
        (target / "attempts.jsonl").touch(exist_ok=True)
    frame = pd.read_parquet(complete_path)
    if action != "repair":
        frame = frame.drop(index=[100, 101, 300]).reset_index(drop=True)
    cache.write_ohlcv("BTC", "1d", frame, fetched_at=pd.Timestamp(os.environ["E2E_EPOCH"]))
    manifest = {"missing_days": 3, "ranges": []}
    complete = pd.read_parquet(complete_path)
    for start, end in ((100, 101), (300, 300)):
        manifest["ranges"].append({"start": complete.timestamp.iloc[start].date().isoformat(),
                                    "end": complete.timestamp.iloc[end].date().isoformat()})
    (target / "manifest.json").write_text(json.dumps(manifest))


def serve():
    root()
    from api.tests.comparison_fixture import configure
    configure()
    from api.tests.comparison_guard import install
    install()
    import pandas as pd
    from api.data import ccxt_adapter, lse_adapter
    now = lambda: pd.Timestamp(os.environ["E2E_EPOCH"])
    ccxt_adapter._now = lse_adapter._now = now
    ccxt_adapter._host_time = lambda: now().timestamp()
    import uvicorn
    uvicorn.run("api.main:app", host="127.0.0.1", port=int(os.environ["E2E_API_PORT"]))


if __name__ == "__main__":
    if sys.argv[1] == "serve":
        serve()
    else:
        seed(sys.argv[1])
