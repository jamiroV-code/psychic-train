"""FastAPI application entrypoint.

Security posture: this file never binds a socket (there is no `.run()` call
here) — the bind address is a run command concern, set by whoever starts
uvicorn.

* Local development keeps the loopback bind:

      uv run uvicorn api.main:app --reload --host 127.0.0.1 --port 8000

* Phase 1 deployment (the author's own PC) is reachable only over the
  Tailscale interface: the `deploy/start-api.ps1` launcher binds uvicorn to the
  PC's Tailscale IPv4 address, so no listener exists on the LAN or the
  internet. See `deploy/README.md`.

CORS is scoped to an explicit origin list — default `http://localhost:3000`
(the web/ dev server), overridable with `SCREENER_CORS_ORIGINS`
(comma-separated). No credentials, and only the methods and header the API
actually uses.

T35 / S8: the `lifespan` starts the in-process OHLCV refresh worker
(`api/data/refresh_worker.py`) and stops it on shutdown, unless
`SCREENER_REFRESH_WORKER=0`. Lifespan runs under uvicorn and under
`with TestClient(app)`; the test conftest defaults the variable to `0`.

Timetable v2 Slice 1a: the lifespan starts the Pair Trading timeline index
prewarm on a daemon thread (`timeline_index.manager().prewarm()`), unless
`SCREENER_REFRESH_WORKER=0` (tests: no background reads during a request under
test); requests that arrive before the first snapshot share that one build. Under the same switch
`pair_trading/warm.py` keeps the Screen page's default answers computed. `Server-Timing` is
pure ASGI middleware added last, so it is the outermost layer.

T50 / S9E: the equities market-hours worker (`api/data/equities_refresh.py`)
starts after the crypto one and stops after it. It stays off when
`SCREENER_REFRESH_WORKER=0`; native Hyperliquid acquisition is keyless, and
`LSE_API_KEY` optionally enables the secondary LSE source.

W8e: the PC-side attention worker (`api/data/attention_pc_refresh.py`, X and
Reddit collectors) starts after the equities one and stops last; it stays off
unless `SCREENER_ATTENTION_PC_WORKER=1`, which no test or workflow sets.
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

# NOTE (RFC-002/RFC-003 scope): routers/regime.py (item 42) and
# routers/narrative.py (item 56) are now both wired in.
from api import accept_retry
from api.data import attention_pc_refresh, catalog_store, equities_refresh, freshness_supervisor, logging_config, refresh_worker, spot_volume_refresh
from api.analytics.perp import registry as perp_registry
from api.routers import attention as attention_router
from api.routers import discovery as discovery_router
from api.routers import equities
from api.routers import pair_trading
from api.routers import baskets, chart_markers, freshness, layout, narrative, observations, onchain_activity, pairs, perp, refresh, regime, screener, symbols, system, watchlist
from api.routers import backtest, bitcoin_context, catalog, direction, research_direction, war_room
from api.analytics.pair_trading import timeline_index
from api.analytics.pair_trading import warm as pair_trading_warm
from api.middleware.server_timing import ServerTimingMiddleware


accept_retry.install()          # before uvicorn starts listening: a dropped client never closes the port (Windows)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logging_config.configure_service_logging("api")
    models = perp_registry.load_models()
    logging.getLogger(__name__).info(
        "Perp model modules loaded: %s", sorted({model.module for model in models}),
    )
    sup = freshness_supervisor.start_from_env(
        initial_delay_seconds=refresh_worker.FIRST_TICK_DELAY_SECONDS,
    )
    if sup is not None:
        refresh_worker.install_supervisor_bridge(sup)
        equities_refresh.install_supervisor_bridge(sup)
        spot_volume_refresh.install_supervisor_bridge(sup)
    else:
        refresh_worker.mark_disabled_from_env()
        equities_refresh.mark_disabled_from_env()
    attention_pc_refresh.start_from_env()
    catalog_store.keep_open()
    warmer = pair_trading_warm.Warmer()
    if refresh_worker.enabled_from_env()[0]:
        timeline_index.manager().prewarm()
        warmer.start()
    try:
        yield
    finally:
        try:
            warmer.stop()
            freshness_supervisor.stop_supervisor()
            timeline_index.reset_manager(None)
        finally:
            catalog_store.let_go()
            try:
                refresh_worker.stop_worker()
            finally:
                try:
                    equities_refresh.stop_worker()
                finally:
                    try:
                        attention_pc_refresh.stop_worker()
                    finally:
                        spot_volume_refresh.stop_worker()


app = FastAPI(title="Momentum Screener API", lifespan=lifespan)

# Origin-exact, and overridable for the E2E only.
#
# The Playwright run serves the frontend on a non-default port (so it can
# never silently reuse a dev server pointed at the real cache), which makes it
# a different origin. `SCREENER_CORS_ORIGINS` — comma-separated — lets that
# process widen the list without this file's default ever changing. Unset, the
# behaviour is exactly what it was: localhost:3000 alone.
#
# The deploy launcher uses the same variable to allow the Tailscale web
# origin. Unset gives the default; set-but-empty gives an empty list (deny
# all). Entries are stripped and blanks dropped; trailing slashes are not
# normalized (a browser `Origin` header never has one).
_DEFAULT_CORS_ORIGINS = "http://localhost:3000"


def _parse_cors_origins(raw: str | None) -> list[str]:
    value = _DEFAULT_CORS_ORIGINS if raw is None else raw
    return [origin.strip() for origin in value.split(",") if origin.strip()]


def _cors_options(origins: list[str]) -> dict:
    # No credentialed fetch exists in web/, and the API serves only GET plus
    # watchlist/layout/observations POST/PUT/DELETE. Starlette answers OPTIONS preflight itself.
    return {
        "allow_origins": list(origins),
        "allow_credentials": False,
        "allow_methods": ["GET", "POST", "PUT", "DELETE"],
        "allow_headers": ["Content-Type"],
        "expose_headers": ["X-Freshness-Revision", "X-Freshness-In-Flight"],
    }


CORS_ORIGINS = _parse_cors_origins(os.environ.get("SCREENER_CORS_ORIGINS"))

app.add_middleware(CORSMiddleware, **_cors_options(CORS_ORIGINS))

# RFC-004 decision 5: /api/regime/components returns decades of daily points;
# gzip is transparent to clients (no shape change).
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Timetable v2 Slice 1a (slice spec 4.11): outermost, so it also sees CORS preflight responses;
# `Timing-Allow-Origin` echoes a configured origin only.
app.add_middleware(ServerTimingMiddleware, origins=CORS_ORIGINS)

app.include_router(screener.router)
app.include_router(watchlist.router)
app.include_router(layout.router)
app.include_router(baskets.router)
app.include_router(attention_router.router)
app.include_router(discovery_router.router)
app.include_router(discovery_router.attention_discovery_router)
app.include_router(regime.router)
app.include_router(narrative.router)
app.include_router(onchain_activity.router)
app.include_router(pairs.router)
app.include_router(pair_trading.router)
app.include_router(refresh.router)
app.include_router(equities.router)
app.include_router(symbols.router)
app.include_router(chart_markers.router)
app.include_router(observations.router)
app.include_router(perp.router)
app.include_router(direction.router)
app.include_router(research_direction.router)
app.include_router(backtest.router)
app.include_router(bitcoin_context.router)
app.include_router(freshness.router)
app.include_router(system.router)
app.include_router(catalog.router)
app.include_router(war_room.router)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}
