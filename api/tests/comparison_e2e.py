"""Comparison-only CLI. Invoke config before launching ANY fixture child.

SCREENER_CACHE_ROOT is allocated once by Node with a comparison-e2e-<8+unique> name.
The config command prints JSON environment overrides; pass them to both seeders,
API and web processes. This module never allocates a second root.
"""
import json
import os
import sys
from api.tests.comparison_fixture import EPOCH, configure, manifest_path, root, write_manifest


def seed():
    if os.environ.get("COMPARISON_E2E") != "1" or os.environ.get("D18_E2E") == "1":
        raise RuntimeError("comparison seed requires comparison fixture mode")
    configure()
    if manifest_path().exists():
        raise RuntimeError("comparison fixture already created; refusing destructive reseed")
    from api.tests.comparison_guard import install
    install()
    os.environ.setdefault("SCREENER_PERP_MODEL_MODULES", "api.tests.perp.fixture_models")
    from api.scripts import seed_e2e_cache, seed_e2e_equities, seed_e2e_pair_trading
    seed_e2e_cache.main()
    seed_e2e_equities.seed()
    if seed_e2e_pair_trading.main() != 0:
        raise RuntimeError("seed_e2e_pair_trading failed")
    data = json.loads(manifest_path().read_text(encoding="utf-8"))
    data.update(version=1, mode="comparison", epoch=EPOCH, paths=configure())
    write_manifest(data)
    from api.tests.comparison_scenarios import seed as seed_scenarios
    seed_scenarios()

    from datetime import datetime, timezone
    from api.data import supervisor_adapters
    from api.data.dataset_registry import REGISTRY
    from api.data.supervisor_store import SupervisorStore

    store = SupervisorStore()
    epoch_dt = datetime.fromisoformat(EPOCH.replace("Z", "+00:00")).astimezone(timezone.utc)
    store.upsert_heartbeat(
        worker_name="freshness-supervisor",
        pid=os.getpid(),
        started_at_utc=EPOCH,
        last_tick_utc=EPOCH,
        last_tick_mono=1.0,
        bootstrapping=False,
        active_jobs=[],
        revision=1,
    )
    for spec in REGISTRY.all():
        store.upsert_dataset_state(
            dataset_id=spec.dataset_id,
            domain=spec.domain,
            recovery_mode=spec.recovery_mode,
            status="current",
            reason=None,
            upstream_dataset_id=spec.upstream_ids[0] if spec.upstream_ids else None,
            last_success_utc=EPOCH,
            last_attempt_utc=EPOCH,
            last_bar_utc=EPOCH,
            next_refresh_utc="2026-11-27T17:45:00Z",
            auto_healed_count_24h=2 if spec.dataset_id == "screener_ohlcv" else 0,
            consecutive_failures=0,
            schema_version="1",
            now_utc=epoch_dt,
        )
    store.upsert_budget_snapshot(
        budget_key="bg-etf",
        window_seconds=86400,
        max_units=1,
        used_units=0,
        window_started_utc=EPOCH,
        unlock_at_utc="2026-11-28T17:30:00Z",
        last_attempt_utc=EPOCH,
    )
    supervisor_adapters.sync_pair_trading_telemetry(store, now_utc=epoch_dt)


def serve():
    if os.environ.get("COMPARISON_E2E") != "1" or os.environ.get("D18_E2E") == "1":
        raise RuntimeError("comparison server requires comparison fixture mode")
    configure()
    from api.tests.comparison_sdk import factory
    fixture_factory = factory(include_crypto=True)
    from api.tests.comparison_guard import install
    install(fixture_factory)
    import pandas as pd
    from api.analytics.onchain import response as onchain_response
    from api.analytics.perp import series as perp_series
    from api.data import ccxt_adapter, lse_adapter
    def now():
        from api.tests.comparison_fixture import contained
        path = contained(root() / "clock.json")
        return pd.Timestamp(json.loads(path.read_text(encoding="utf-8"))["epoch"] if path.exists() else EPOCH)
    def utc_now():
        ts = now()
        return ts.tz_convert("UTC").to_pydatetime() if ts.tzinfo else ts.tz_localize("UTC").to_pydatetime()
    ccxt_adapter._now = now
    lse_adapter._now = now
    ccxt_adapter._host_time = lambda: now().timestamp()
    onchain_response._utcnow = utc_now
    perp_series.utc_now = utc_now
    import uvicorn
    uvicorn.run("api.main:app", host="127.0.0.1", port=int(os.environ["E2E_API_PORT"]))


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "config":
        print(json.dumps({**configure(), "SCREENER_CACHE_ROOT": str(root()), "SCREENER_DATA_ROOT": os.environ["SCREENER_DATA_ROOT"], "E2E_EPOCH": EPOCH, "SCREENER_REFRESH_WORKER": "0", "SCREENER_FALLBACK_PROVIDERS": "", "LSE_API_KEY": "", "PAIR_TRADING_COLLECTOR": "0", **{key: os.environ[key] for key in ("E2E_API_PORT", "E2E_WEB_PORT") if key in os.environ}}))
    elif action == "seed":
        seed()
    elif action == "serve":
        serve()
    elif action in {"baseline", "crowded30"}:
        configure()
        from api.tests.comparison_guard import install
        install()
        from api.tests.comparison_scenarios import activate
        activate(action)
    elif action in {"primary", "secondary"}:
        configure()
        from api.tests.comparison_guard import install
        install()
        from api.tests.comparison_scenarios import transition
        transition(action)
    elif action == "advance":
        configure()
        from api.tests.comparison_guard import install
        install()
        from api.tests.comparison_scenarios import advance
        advance(sys.argv[2], sys.argv[3])
    elif action == "marker-authority":
        configure()
        from api.tests.comparison_guard import install
        install()
        from api.data.chart_markers import read_chart_markers
        print(read_chart_markers().model_dump_json())
    else:
        raise SystemExit("expected config|seed|serve|baseline|crowded30|primary|secondary|advance SYMBOL TIMEFRAME|marker-authority")
