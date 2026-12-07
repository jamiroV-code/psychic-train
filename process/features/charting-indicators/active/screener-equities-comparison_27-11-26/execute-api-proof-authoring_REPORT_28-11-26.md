# Task ID
AuthorOfflineAPIProof — approved comparison API/fixture proof authoring.

# Outcome
review — authored in the shared parent source; no gates executed. Runtime correctness and the source-review remedies remain unverified. No production source edits, Git/index/branch actions, publication, dependency synchronization, service startup or provider calls were performed.

# Summary
Migrated obsolete cash-only/fallback proofs into native publication, coherent selected-source, continuous-worker and source-specific due tests. Added raw real-CCXT parser/discovery subprocess proof, denied-provider and exact-root subprocess proofs, D18 targeted repair proof, comparison composition/interval-update/restoration proof, actual-app marker CRUD, retained-source acquisition-failure health recovery, native bounded-generation/failure cleanup and retained-reader/history regressions. Short prices are tested separately from unchanged 60-bar RSI eligibility. Existing marker CAS/fold/gap/body/capacity/corruption/atomic-failure/fresh-process tests were reviewed and retained.

Test-only fixture interface:
- Allocate exactly one directory directly under the host temp directory, prefixed `comparison-e2e-` or `d18-e2e-`; use a UUID in the prefix before Node mkdtemp (its automatic six-character suffix alone is too short). Never use `screener-e2e-cache` or an owner directory.
- Set `SCREENER_CACHE_ROOT`, mutually exclusive `COMPARISON_E2E=1,D18_E2E=0` (reverse for D18), and explicit unused `E2E_API_PORT`. No process killing/server reuse.
- From repository root invoke the configured Python as `python -m api.tests.comparison_e2e config`; parse its JSON and merge those overrides into EVERY subsequent seeder/API/web/spec subprocess. It emits `SCREENER_WATCHLIST_PATH=<root>/watchlist.json`, `SCREENER_EQUITIES_PATH=<root>/equities.json`, `SCREENER_CHART_MARKERS_PATH=<root>/chart-markers.json`, `SCREENER_LAYOUT_PATH=<root>/layout.json`, `NARRATIVES_PATH=<root>/narratives.json`, `PAIRS_UNIVERSE_PATH=<root>/pairs-universe.json`, `E2E_FIXTURE_MANIFEST=<root>/manifest.json`, worker0, empty fallback providers and `E2E_EPOCH=2026-11-27T17:30:00.000Z`. Layout is one file with crypto/equity sections, not separate files.
- Comparison actions, all through `python -m api.tests.comparison_e2e ACTION`: `seed` (exactly once), `serve` (guard installed before app import; explicit API port), `crowded30`, `baseline`, `primary`, `secondary`, `advance SYMBOL TIMEFRAME`, `marker-authority`.
- `seed` composes the existing legacy manifest/BTC-signal/regime/narrative/pairs/onchain facts, baseline equities, both WDTGAL and WTREGEN, native comparison data and 30 drawable crypto/equity instruments. It refuses an existing manifest. Both seeders refuse reseeding after marker-file creation and no longer delete a root/equity subtree.
- Manifest retains legacy top-level fields and `equities`; adds `version:1`, `mode:"comparison"`, `epoch`, `paths`, `scenarios.crowded30:{coins:string[30],equities:string[30],references:["BTC","HYPE"]}`, `scenarios.baseline:{watchlist:{coins:[]},equities:{tickers:[]}}`, and `scenario_files:{relativeDestination:relativeSnapshot}`. All paths stay within the one root.
- `crowded30` changes only declared lists. `primary`/`secondary` select an NVDA-only equity list and restore/remove its declared native publication metadata, exposing native five-interval versus seeded LSE daily/weekly source capability. No mixed frames or marker rewrites.
- `advance SYMBOL TIMEFRAME` supports BTC/ETH/HYPE/C00..C29 and 15m/1h/4h/1d. Appends exactly one selected interval with +7 OHLC, writes `last_update:{symbol,timeframe,timestamp,close}` and `scenario_as_of`; API adapter clocks read `<root>/clock.json`. Browser time must be advanced to `scenario_as_of`, not host Date.now.
- `baseline` restores ONLY declared synthetic price snapshots and baseline lists, resets scenario clock to EPOCH and clears last_update. It never restores/deletes marker bytes or layout authority. No reseed is needed after marker creation.
- `marker-authority` emits actual marker-store authority JSON from a fresh deny-all-provider process; no HTTP, port, app server or owner process involved. Actual-app router CRUD is separately covered in gate M.
- D18 remains `python -m api.tests.daily_gap_e2e seed|repair|restore|serve`, with a separate correctly prefixed root and shared config environment. It keeps complete.parquet, exact three missing days/ranges and targeted daily repair/restore; no unrelated 4h/marker reset.
- Guard denies real CCXT constructors/transport, HTTPX sync/async sends, requests sends, outbound socket connects/connect_ex/datagrams/DNS. Loopback sockets remain for servers/Windows asyncio; HTTP clients are denied even to loopback. Only the explicitly configured real-CCXT synthetic factory is permitted in comparison serve. Provider-shaped raw responses cross the real discovery/request/parser boundary; unknown requests fail closed. `synthetic-calls.jsonl` and forbidden `attempts.jsonl` are distinct; ledgers are never truncated. Forbidden attempts must remain empty in integration.

# Files changed
- api/scripts/seed_e2e_cache.py; api/scripts/seed_e2e_equities.py
- api/tests/conftest.py; api/tests/equities_fixtures.py; api/tests/daily_gap_e2e.py
- New api/tests/{comparison_fixture,comparison_guard,comparison_sdk,comparison_scenarios,comparison_e2e,test_daily_gap_e2e}.py
- New api/tests/data/test_equities_{hyperliquid,prices}.py; removed obsolete test_equities_fallback.py after migrating meaningful native/reference coverage
- api/tests/data/test_equities_{calendar,refresh,refresh_worker,catchup}.py
- api/tests/analytics/test_equities_board.py
- api/tests/routers/test_{chart_markers,equities_router,equities_status_router,screener,screener_rsi,screener_gain_contract}.py
- api/tests/scripts/test_seed_e2e_equities.py
- This report. Existing marker storage/resource tests intentionally retained, except the new actual-app mounted-resource regression.

# Commits
None. Direct parent integration was explicitly authorized; no Git operations performed.

# Tests run
None. No build, test, lint, formatter, startup, dependency or provider action executed.

# Tests NOT run
Frozen A and M commands from the handoff, including new test_daily_gap_e2e.py and native/prices modules. B1/B2 depend on the Node/browser owner consuming the exact shared environment and fixture actions above. All must run only in the fresh isolated integrated gate snapshot.

# Deviations
No branch/PR created: the task envelope explicitly prohibited Git/publication and authorized direct parent source integration. Source-copy TypeScript parity assertions were removed from selected gain/RSI proofs rather than repinned. Fresh-process marker CLI reads the actual durable store (not HTTPX TestClient, because the provider guard intentionally denies HTTPX sends).

# Blockers
No inaccessible authoring prerequisite remains. Independent source review identified actual-app marker registration, unbounded native generation artifacts/failed staging cleanup, and missing secondary acquisition-failure health propagation. Parent assigned production fixes to another owner. This worker authored regressions without editing production; those remedies are NOT claimed fixed or passing here. The source reviewer also identified chart-specific issues outside Python ownership.

# Follow-up
Integrated gate runner: execute frozen A/M once after source fixes and all proof integration, preserve real output and report any failures to owners. Browser owner: consume config JSON verbatim, align browser clock to epoch/scenario_as_of, assert forbidden ledger empty, use baseline rather than reseeding after marker creation. Source fix owner: failed-stage proof deliberately raises AFTER durable frame write; only old referenced 4h frame may remain. Run lifecycle proofs against your chosen safe cleanup implementation, not a test-specific exception suppression. Independent review/EVL and authorized live/deployed checks remain separate; no runtime PASS is asserted.

# Context cost
Scoped handoff/PLAN/SPEC, selected Python proof consumers and actual source export/storage/scheduling contracts read. No repo-wide audit or verification run.
