# Task ID
SolAPIProofFinish — finish/recover AuthorOfflineAPIProof, approved offline A/M authoring.

# Outcome
review — original-parent proof authoring complete; no runtime gate or PASS claimed. Original prior report is preserved. Parent subsequently authorized a separate semantic port into C:/Users/jamir/.omp/wt/comparison-live-20261128 (exact live baseline d998733); that port has its own report. This report records the finished original-root source, not an integration or deployment result.

# Summary
Recovered and retained the existing substantial tests/fixtures rather than restarting. Tightened native publication exception propagation; retained durable-write-then-raise, failed/first publication, cleanup errors, captured/active readers, overlapping acquisitions, full historical retention and unrelated/legacy sentinel proofs. Added native weekly no-heartbeat/current-versus-old-fetch proofs and native retained-price warning/recovery beside existing LSE/reference recovery. Actual-app marker CRUD remains intact.

Migrated the remaining router manual-refresh proof off its obsolete LSE-only hook to actual native publication/updated API prices. Removed source-text TypeScript parity and incidental default/schema registration assertions; retained actual freshness serialization, gap disclosure/repair, indicators and mounted-resource behavior. Forced inherited fallback providers and master worker off before API test imports.

Guard/fixture completion: no real CCXT instance is now created before the guard. The fixture captures the real SDK type/initializer, installs constructor/HTTP/socket denials, then permits only its explicit initializer under denied transport. Requests send is denied in addition to request; repeated guard installation cannot reset ledgers or change permission/root. Default native factory rejects noarg construction. Only comparison serve opts into the separately declared real-SDK crypto noarg constructor. Unknown FILL*/SYND have no raw candle fixtures and stay honestly unavailable; synthetic main-perp metadata/candles are limited to BTC/ETH/HYPE/THIN/C00..C29. D18 remains deny-all. App import/cache-only GET/actual add/manual refresh are authored through direct ASGI transport, not an exception allowing HTTP clients through the guard. Synthetic calls and forbidden attempts are separate append-only ledgers.

Seed composition retains legacy manifest/BTC signal facts, baseline equities, WDTGAL/WTREGEN and genuinely drawable crowded30 data. Seed/acquisition timestamps are explicitly the fixed epoch (not the host writer default). Declared snapshots now include crypto parquet AND acquisition sidecars, THIN, and native equity frames/metadata. Baseline preflights the entire declared data set, rejects marker/layout authority even if a manifest declares it, and restores only allowed price/acquisition files plus baseline lists/clock. Source transitions no longer leave NVDA metadata missing after baseline. Marker and layout bytes are never restored/reseeded. Both direct seeder CLIs require selected guarded fixture mode; their manifests have no repository fallback.

Exact launcher/schema (actual action spelling is `seed`, once; there is NO `seedonce` alias):
- Allocate one directory directly beneath the host temp directory: comparison-e2e-<8+unique> for B1, d18-e2e-<8+unique> for B2. Existing Node allocator adds UUID plus mkdtemp suffix. Set SCREENER_CACHE_ROOT and exactly one COMPARISON_E2E=1/D18_E2E=1; set the other 0. Keep explicit unused E2E_API_PORT/E2E_WEB_PORT; no server reuse or process killing.
- Repository-root command: `python -m api.tests.comparison_e2e config`. It emits JSON string-to-string overrides: SCREENER_CACHE_ROOT; SCREENER_WATCHLIST_PATH=<root>/watchlist.json; SCREENER_EQUITIES_PATH=<root>/equities.json; SCREENER_CHART_MARKERS_PATH=<root>/chart-markers.json; SCREENER_LAYOUT_PATH=<root>/layout.json; NARRATIVES_PATH=<root>/narratives.json; PAIRS_UNIVERSE_PATH=<root>/pairs-universe.json; E2E_FIXTURE_MANIFEST=<root>/manifest.json; E2E_EPOCH=2026-11-27T17:30:00.000Z; SCREENER_REFRESH_WORKER=0; SCREENER_FALLBACK_PROVIDERS=""; LSE_API_KEY=""; and E2E_API_PORT/E2E_WEB_PORT when supplied. Merge the input mode/port environment and these overrides into EVERY child. Configure rejects conflicting paths before writes.
- B1 actions through `python -m api.tests.comparison_e2e ACTION`: config; seed (refuses existing manifest or marker authority); serve (guard before app imports); crowded30; baseline; primary; secondary; advance SYMBOL TIMEFRAME; marker-authority. The authority action prints the actual durable marker collection from a fresh deny-all-provider process. Advance accepts BTC/ETH/HYPE/C00..C29 and 15m/1h/4h/1d; appends exactly one chosen interval, +7 OHLC, and updates acquisition/as-of clock together. Browser time must follow scenario_as_of.
- Manifest retains all legacy top-level facts and equities, adds version:1, mode:"comparison", epoch, paths (the seven storage path overrides), scenarios.crowded30:{coins:string[30],equities:string[30],references:["BTC","HYPE"]}, scenarios.baseline:{watchlist:{coins:string[]},equities:{tickers:string[]}}, scenario_files:{relativeDataDestination:relativeSnapshot}. Snapshots mirror destinations beneath scenario-baseline/. Runtime updates add scenario_as_of and last_update:{symbol,timeframe,timestamp,close}; baseline resets epoch and removes last_update without touching authority.
- B2 actions stay `python -m api.tests.daily_gap_e2e seed|repair|restore|serve`, strict D18 root/mode, separate complete.parquet and exact three missing days/two ranges. Repair/restore change BTC 1d only, preserving complete.parquet, unrelated 4h, marker and layout bytes. B2 server clocks now share the configured epoch; web peer aligned BOTH browser modes to that same existing epoch.
- Attempts ledger: <root>/attempts.jsonl, must be empty outside intentional negative subprocess guard tests. Synthetic ledger: <root>/synthetic-calls.jsonl, records explicit fixture construction and decoded raw SDK requests, never counted as forbidden attempts.

# Files changed
This finishing worker changed only:
- api/scripts/seed_e2e_cache.py
- api/scripts/seed_e2e_equities.py
- api/tests/conftest.py
- api/tests/comparison_fixture.py
- api/tests/comparison_guard.py
- api/tests/comparison_sdk.py
- api/tests/comparison_scenarios.py
- api/tests/comparison_e2e.py
- api/tests/daily_gap_e2e.py
- api/tests/test_daily_gap_e2e.py
- api/tests/data/test_equities_hyperliquid.py
- api/tests/data/test_equities_prices.py
- api/tests/scripts/test_seed_e2e_equities.py
- api/tests/routers/test_equities_router.py
- api/tests/routers/test_equities_status_router.py
- api/tests/routers/test_screener_freshness_payload.py
- api/tests/routers/test_screener_daily_data_gap.py
- This report. Prior author's other selected tests/fixtures remain preserved; see execute-api-proof-authoring_REPORT_28-11-26.md for their full inventory.

# Commits
None. No Git/index/branch/commit/push/PR/deployment/service restart/provider/credential actions. Direct original-parent authoring was explicitly authorized; later target port is separately authorized by Main.

# Tests run
None. No build, tests, lint, formatter, compile/smoke run, dependency synchronization or provider call. Tests were authored before corresponding fixture safety changes but not executed red or green.

# Tests NOT run
A (repository root): `UV_FROZEN=1 uv run --project api pytest api/tests/data/test_equities_{hyperliquid,prices,calendar,refresh,refresh_worker,catchup}.py api/tests/analytics/test_equities_board.py api/tests/routers/test_{equities_router,equities_status_router,screener,screener_freshness_payload,screener_gain_contract,screener_rsi,screener_daily_data_gap}.py api/tests/scripts/test_seed_e2e_equities.py api/tests/test_daily_gap_e2e.py -q`

M (repository root): `UV_FROZEN=1 uv run --project api pytest api/tests/data/test_chart_markers.py api/tests/routers/test_{chart_markers,layout,equities_layout_router}.py -q`

B1 (web): `COMPARISON_E2E=1 D18_E2E=0 E2E_API_PORT=8003 E2E_WEB_PORT=3102 pnpm exec playwright test e2e/{chart-comparison,screener,equities,layout,live-refresh,equities-live,brussels-time}.spec.ts --project=chromium`

B2 (web): `D18_E2E=1 COMPARISON_E2E=0 E2E_API_PORT=8004 E2E_WEB_PORT=3103 pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium`

# Deviations
No production edits. No Git branch or draft PR: the specific envelope forbids Git/publication. No localStorage/theme shim; both-theme acceptance is not waived. Main confirmed seedonce meant invoke seed once, not rename the existing shared CLI.

# Blockers
No remaining original-root proof-authoring prerequisite. Actual source/runtime concerns remain explicit: the original root is a different shell/deployment baseline (terminus/my_site rather than live Paper/Dusk/Perp/BTC Context). Main approved the separate d998733 integration checkout; its production and proof ports must finish before gates. Review-correction report describes marker registration, native retirement and source-outcome remedies, but these are NOT exercised here. Raw installed-SDK parser compatibility, real FILL*/SYND add/cap/refresh behavior and empty forbidden ledgers remain authored assertions, not observed passes. Unknown fixture requests stay fail-closed rather than permitting real providers. Live Hyperliquid and deployed-device/restart validation remain deferred/not authorized.

# Follow-up
Port only these in-scope proof deltas semantically onto the approved live source, preserve evolved tests/seeders, then stop authoring. Parent runs A/M/B1/B2 only after all integration in a new isolated gate snapshot, plus the other frozen W/T/H/visual gates under their owners. Any actual production failure returns to production owner; do not weaken assertions or ledger to obtain green. No owner data or running app artifacts should be copied, overwritten or restarted.

# Context cost
Scoped handoff/execute contract/selected plan, prior author and review reports, assigned API tests/fixtures/seeders, actual shared Node fixture contract and parent-authorized add/SDK/cache timestamp seams only. No repository-wide audit, subagents or runtime verification.
