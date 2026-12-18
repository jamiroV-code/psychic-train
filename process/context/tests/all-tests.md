---
name: context:all-tests
description: "Test runners, commands, verification order, debugging reference, and known gaps"
keywords: pytest, vitest, playwright, test, e2e, runner, coverage, fixture, debugging, isolated_cache, gate
date: 06-12-26
---

# my_site - All Tests

Last updated: 2026-12-06 (Data Freshness, Self-Healing & Single-Checkout Cutover RFC-005 + EVL + Agent-Probe verified)

Attach this file first when the task involves testing, verification, or test debugging.

This is the fast operator guide for the testing surface:

- which runner to use
- what command to start with
- how to quickly debug common failures
- which deeper file to read next

Do not load the whole `process/context/tests/` folder by default. Start here, then drill down.

---

Which tests to run per change, the full commands, the test budget, bounded retry and the no-re-run rule: the RT0-RT4 table in operating-instructions.md (single home; this file holds detail and history).

## Data Freshness, Self-Healing & Guard Suite (06-12-26, RFC-005 + Live Cutover)

New/updated freshness, self-healing, architectural fitness-guard, watchdog, and deploy test surfaces on `claude/freshness-unified`:

- **CI Fitness Guards (`AC12`, `AC13`):**
  - `api/tests/tooling_guards/test_freshness_coverage_guards.py`: enforces router->`DatasetSpec` mapping, `ChartHealth`/`chart_health` (or `observe_only` `generated_at`/`sources`), plain-English `DatasetSpec`/`WorkerSpec` metadata & acyclic DAGs, `api.telegram.org` isolation, `os.replace(`/`.to_parquet(` write boundaries, `cache.cache_root()` & `parents[...]` path-hack bans, `sqlite3.connect`/`duckdb.connect` allowlists, and `bar_store._connect()` independence (with 5 negative-case proof tests).
  - `web/lib/__tests__/freshness-coverage-guard.test.ts`: enforces `<FreshnessStrip` across all `web/app/**/page.tsx` routes and `<ChartStatus` across all chart components (with 2 negative-case temp-dir fixture tests).
- **Backend Core, Routers, Watchdog & Deploy:**
  - `api/tests/data/{test_supervisor_store,test_freshness_calendars,test_circuit_breaker,test_quarantine_staging,test_freshness_supervisor,test_dag_propagation,test_atomic_concurrency,test_telegram_notifier,test_creator_pause_cascade}.py`
  - `api/tests/routers/{test_freshness_router,test_system_router,test_pair_trading_freshness,test_uniform_chart_health}.py`
  - `api/tests/scripts/test_probe_api_health.py`, `api/tests/deploy/test_deploy_{config,collector,r12_guards}_shape.py`, `api/tests/pair_trading/{test_bar_store_connection,test_no_verdict_contract,test_collector_deploy,test_supply_archive_launcher}.py`
- **Frontend & E2E:** `web/components/freshness/__tests__/FreshnessProvider.test.tsx`, `web/components/system/__tests__/SystemStatusView.test.tsx`, `web/components/chart/__tests__/ChartStatus.test.tsx`, `web/e2e/{freshness-all-pages,system-status}.spec.ts`.
- **Windows & Isolation Notes:** Invoke backend tests with `$env:UV_FROZEN="1"; uv run --project api python -m pytest ...`. `api/tests/conftest.py::isolated_cache` now sets both `cache.CACHE_ROOT = tmp_path / "cache"` and `SCREENER_DATA_ROOT = str(tmp_path)` (with an autouse fixture clearing `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`), and `data_root()` checks `CACHE_ROOT != DEFAULT_CACHE_ROOT` before `SCREENER_DATA_ROOT`. Avoid running live host collectors against repo-local `api/data/cache/` during full-suite runs (`_real_data_snapshot` guards fail if live collectors mutate repo cache concurrently).

| Gate (`harness/verification.json`) | Command | Result (06-12-26) |
|---|---|---|
| Post-cutover Gate 1 (18 targeted freshness/guard/deploy/Pair Trading modules) | `$env:UV_FROZEN="1"; uv run --project api python -m pytest ... -q` | **167 passed, 0 failed, 0 errors** (`62.49s`, `2026-12-06T20:10:21Z`) |
| Gate 1b (DAG & concurrency) | `uv run --project api python -m pytest api/tests/data/test_dag_propagation.py api/tests/data/test_atomic_concurrency.py -q` | **5 passed** (`2.95s`) |
| Gate 2 (Full backend suite, pre-cutover) | `$env:UV_FROZEN="1"; uv run --project api python -m pytest api/ -q` | **6997 passed, 30 skipped, 13 deselected, 16 failed, 44 errors** (`3750.11s`) — **0 RFC-001..005 failures** (44+5 from pre-cutover concurrent live host writes, eliminated post-cutover; 1 Windows `bash` PATH test in `test_attention_workflow_guard.py`; 1 transient `test_route_source.py` flake passed `1/1` isolated in `11.78s`; 9 pre-existing unrelated failures: `test_sources_finish_status`, `test_seed_perp` x2, `test_seed_e2e_equities` x4, `test_perp_label_scope`, `test_perp_local_guards`) |
| Gate 3 (Vitest + coverage guards) | `pnpm --filter web test` | **96 files / 909 passed** (`133.77s`) |
| Gate 4 (`tsc`) & Gate 5 (`deploy\build-web.ps1`) | `tsc --noEmit --incremental false` + `deploy\build-web.ps1` | **Exit 0** (`1096` islands, `16` static routes + `/pairs/[a]/[b]`) |
| Gate 6 (Playwright E2E) | `SCREENER_REFRESH_WORKER=0 COMPARISON_E2E=1 pnpm test:e2e` | **123 passed, 1 failed** broad (`chart-comparison.spec.ts:51:7` 15s timeout -> **1/1 passed** isolated) + **1 passed** (`daily-data-gap.spec.ts`) |
| Gate 7 & 8 (Live cutover, DPAPI `telegram.dat`, `Agent-Probe`, Risk Pack) | `migrate-data-root.ps1` + `register-tasks.ps1 -IncludeWatchdog` + `probe_api_health.py` + `validate-risk-artifacts.mjs` | **Exit 0** (`PID 2196` `Telegram config: from key file`, `12/12` web routes HTTP `200`, `warnings: [], failures: []`) |

## Seeded-stack E2E: refresh worker off (A3, 04-10-26)

Run E2E for the seeded stack with `SCREENER_REFRESH_WORKER=0` (the S8 background refresh worker is on when the variable is unset; pytest's conftest already sets `0`). Example: `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- screener` (plan batch 1 G-S2-8). **CI does not run Playwright** (pytest, vitest, tsc and the island build only), so the seeded e2e gates (`screener.spec.ts`, `contrast.spec.ts`, with `SCREENER_REFRESH_WORKER=0` and `PLAYWRIGHT_CHROMIUM_PATH` set) are run by workers and the independent tester; the planner re-runs the e2e after each UI slice (PR #40 merged with an e2e red until PR #41). Main baseline after batch 2 (`270f9ac`, worker and tester reports): pytest 951 passed, 2 skipped, 5 deselected, 0 xfailed; vitest 251 in 34 files; `tsc` 0; `build:islands` 0 (e2e at T38: screener 10, contrast 7). The 2 skips include G-S3-6 `test_probe_fixture_parses` (needs the user's LSE probe fixture).

## Current evidence (Gate 4)

Measured once per suite by the Gate 4 execute agent at commit `753db23` (api/ and web/ identical to `96d2d18` and `ee72237`), 2026-10-03 UTC, after `uv sync --project api --frozen` and `cd web && pnpm install --frozen-lockfile`, with `UV_FROZEN=1`:

| Suite | Command | Result | UTC |
|---|---|---|---|
| pytest | `uv run --project api pytest api/ -q` | 873 passed, 1 skipped, 5 deselected, 1 xfailed (163.75 s) | 05:09-05:11Z |
| vitest | `pnpm --filter web test` | 223 passed in 30 files | 05:11-05:12Z |
| tsc | `pnpm --filter web exec tsc --noEmit --incremental false` | exit 0 | 05:12Z |
| island build | `cd web && pnpm build:islands` | not re-measured locally; CI step green | - |
| Playwright | `cd web && pnpm test:e2e` (set `PLAYWRIGHT_CHROMIUM_PATH` first) | not re-measured (6 specs exist; last local 35/35 on 4 specs, 28-09-26) | - |

CI: run 37098862216 at `ee72237`, completed, success (jobs `api — pytest` and `web — vitest, tsc, island build`; pass or fail only, no counts). Files in git: 73 pytest files, 30 vitest files, 6 Playwright specs. Single source: one execute run; the independent tester confirms the SHA instead of re-running.

## Perp RFC-002 S2 test inventory (16-11-26)

The `api/tests/perp/` group now includes deterministic store/lock, reducer, volatility, transport, source-adapter, Binance bulk archive, collector, and API/marker coverage (`test_daily_store*.py`, `test_reduce.py`, `test_volatility.py`, `test_source_transport.py`, `test_source_adapters.py`, `test_binance_bulk.py`, `test_collect_history.py`, `test_series_api.py`). The Windows launcher matrix is in `api/tests/deploy/test_perp_launcher_shape.py`. CSV and ZIP fixtures are built in memory; provider HTTP is injected. `api/tests/perp/conftest.py` autouse-isolates both the cache and Perp roots to a temporary directory.

**Execution evidence (20-11-26):** The final S2 API run recorded 4,169 passed, 11 skipped and 5 deselected; web vitest 648 passed; TypeScript and island build exit 0; Windows launcher matrix 29 passed; workflow schedule guards 41 passed; API process smoke 1 passed. Final E2E: 88 passed overall and exactly two pre-existing Narrative 375px failures explicitly accepted by the owner; do not describe that suite as green. Independent acceptance reviews found no blockers. Fresh read-only production-route checks against real BTC/ETH stores and deployed S1 snapshot/guard-recovery scenarios passed without provider calls or real-cache writes. These acceptance probes are not a new full-suite run. S1 and S2 were approved under the user's delegated acceptance decision; that earlier decision did not approve the later UI/S3/S4/S5 slices, whose subsequent outcomes are recorded below.

## Perp physical-phone/network acceptance (22-11-26)

Actual owner forms report physical-phone charts/controls with Tailscale ON passed, both web/API Tailscale addresses with it OFF blocked, then the dedicated same-Wi-Fi LAN follow-up “all tests show good results”. These are owner-reported manual outcomes, not simulated-width or automated phone proof. Machine checks corroborate listeners only on `100.112.66.11:3000/8000`; six PC-origin TCP probes connect only on those two Tailscale sockets and fail on LAN/localhost. No application-login guarantee or exhaustive unauthorized-tailnet ACL test is inferred; no security change or real confirmation occurred.

## Perp RFC-003 S3 tests and limits (20-11-26)

`test_registry.py`, `test_confirmation_log.py`, `test_plumbing_api.py` and `tooling_guards/test_perp_local_guards.py` cover closed-calendar input alignment/refusals, immutable registry loading, append-only chains, torn/invalid-UTF8 fragments, actual killed-writer refusal, twenty-request races, stale requests, approval/version/rejection transitions, exact hand-over and privacy guards. All market/history data is synthetic and temporary. The S3 evidence pack records initial failures and corrections rather than overwriting them.

Final product-source API gate: **4,287 passed, 11 skipped, 5 deselected**, three warnings, 1691.69s. Perp setup-show gate: **458 passed, 5 skipped**, both `isolated_cache` and `_perp_isolation` set up **463** times. Three prefix-preservation matrix cases added after broad collection passed separately. Focused S3 gate114 and final no-claim range gate14 also passed. Web: **648 passed**, TypeScript and island build passed. The first E2E invocation omitted the test process's API-base environment override; the corrected broad run had86passed/3failed plus dedicated D18 one pass. Two failures are the accepted Narrative375px baseline. The third exposed the layout spec's hard-coded scratch root; it now imports the existing config exports and its actual-browser scenario passed separately. No UI assertion was weakened; failures and corrections remain in the evidence pack.

Actual loopback API and temporary history-migration walkthroughs exercise the real writer/reader/router and verify CLI. Final preservation proof checked all46 original real-store prefixes, attributed the two allowed appends to the successful independent S1 scheduled run, and found all three real confirmation paths absent. The owner approved S3's hand-over responses and fields in the checkpoint form. No real model, real confirmation or live deployment is tested. Actual phone access was explicitly deferred until before live activation and must not be described as passed.

## Perp RFC-004 S4 final offline evidence and isolation (21-11-26)

**Disposition: APPROVED_OFFLINE_WITH_CONCERNS**, not live activation. Main supplied these final measured results; this docs worker did not rerun gates. Accepted S3 counts above remain historical S3 evidence.

| Gate | Final S4 result |
|---|---|
| Full API | **4,307 passed / 15 skipped / 5 deselected, 1855.20s** |
| Full web unit | **664 passed, 71 files, 68.63s** |
| TypeScript | exit **0** |
| Island build | **1,083 modules, 11.57s**, no new accessibility warnings |
| S4 browser | **8 passed, 209.65s** |
| Repeat on same marked root | **9 passed, 243.68s**: eight permanent cases plus one temporary real-cache case |
| Broad `pnpm test:e2e` main suite | **96 passed / 2 failed, 9.6m**; exactly accepted Narrative 375px cases `narrative.spec.ts:267` and `:376`, no new failing cases |
| Dedicated D18 | **1 passed, 1.1m**; overall broad command exit **1**, honestly not all green |
| Existing chart/contrast compatibility | Regime **6**, onchain **16**, all contrast routes including Perp passed |

Actual cached-data desktop and 375px-width walkthroughs passed with an empty real registry, scratch-copied prices and temporary absent log. Provider, refresh, price-write and HTTP-write attempt counts were each **0**. Visible **and plotted** 2026-11-19 values matched stored Binance premium **-0.00039842** and Bybit OI **70659.387**. Isolated Canvas-point proof found **16 pixels** on desktop/mobile widths; the throwaway same-values-array-reference proof passed once. Source/render/real-spec/reference-wiring proof scaffolds were removed and the owned read-only server stopped. These are not permanent tests or physical phone evidence.

Owner form `s4_visual=approve_offline` accepted appearance, four default panes, one overlay, Ctrl/Cmd-wheel and bundle size conditional on no new compatibility regression; the final broad run matches baseline. Bundle bytes: loader **301 → 332**; emitted JS **1,037,545 → 1,052,536**; gzip **251,711 → 254,286**; CSS **12,757 → 13,406**.

Explicit gate exception: literal package-JSON `git diff main` is **not empty** due to the pre-existing `test:e2e` command change from `playwright test` to `node test-e2e.mjs`, preserving dedicated D18. Dependency/dev/optional/peer objects equal main; lockfiles, `.github/`, and private tracked/staged named gates passed. Do not report the literal package diff as empty or infer current repo-wide cleanliness. Physical phone/network proof remains deferred until before live activation. Current S5 proof follows; S4 counts remain historical.

### S5 APPROVED_OFFLINE_WITH_CONCERNS (22-11-26)

Actual owner final form approved applied D33 and the completed removal/finish reports. Source guard has 43 passes after a reproduced multiline-token bypass correction; full browser has 10 label and 10 contrast passes, including filesystem/new-page coverage. Shared route factory, narrow token exceptions and exact scope are implemented, not a universal dynamic-string proof.

| Final gate | Candidate | Independent removed copy |
|---|---|---|
| Full API, default not-integration | 4,352 passed / 15 skipped / 5 deselected; exit 0 | 3,817 passed / 9 skipped / 5 deselected; exit 0 |
| Web unit | 664 passed / 71 files | 648 passed / 68 files |
| TypeScript / island build | Exit 0 | Exit 0 |
| Broad browser / separate D18 | 106 passed / two accepted Narrative failures; D18 1 passed | 87 passed / 3 failed including temporary removal smoke; D18 1 passed; corrected extra Screener case 1 passed separately |

Both API outcomes and web evidence were independently confirmed. Copy safety 21 passed/two unavailable symlink skips, privacy six passed, launcher guards 57 passed; parent includes 480 Perp passes and retained-history/reset regressions. No corrected full-copy browser rerun is claimed. Historical startup/API-routing/Narrative-default/cache-input harness failures remain raw, not green; final harness preserves the original Narrative default read-only, redirects writable fixtures globally and uses only owned roots plus 626 versioned inputs.

`isolated_cache` remains opt-in, not globally autouse. Every Python gate sets runtime roots before imports, disables workers/real models and blocks external Python connect/sendto/DNS plus source writes. Recorded clean API: seven blocked external attempts each, zero source-write attempts; not a native/OS sandbox. Seeder now refuses unmarked active or damaged contained history before the sole guarded wipe. All 46 original canonical Perp prefixes preserved; no new data file/real logs; independent-consistent hourly appends retained. Owned fixtures/scripts/listeners cleaned, parent HEAD/index unchanged.

Final S5 evidence retains owner receipts and independent API/browser/removal outputs. Context audit actually ran eight checks: six passed, two existing metadata/indexing failures; four dependency-cycle warnings. Two Narrative failures, overall browser exit 1, package-driver exception and historical unattributed S4 price changes remain disclosed. Physical phone/network/authentication-boundary proof remains explicitly deferred, not established by later owner-authorized private-site publication. All five implementation slices are now closed following working-site confirmation; registry empty, framework PAUSED, no real model/confirmation authorized.

### SPEC deviations carried into S5 (VA-16)

| SPEC item | Implemented or deferred contract |
|---|---|
| L12 assumed next ID D-29 | Actual entries already include D-32; S5 rechecked the maximum and owner-approved D-33. Earlier free-ID assumptions are not authority. |
| AC-11 liquidations display-only | No liquidation data stored or drawn; picker says source not yet approved; a model requiring it is refused. |
| AC-9 closed-daily versus live | Closed UTC daily values only, labelled as such; no live values reach the workbench. Showing live values remains a later choice. |
| AC-5 seeded model | Explicit environment-named synthetic modules only in tests; committed production registry empty. |
| AC-18 direction fallback | No direction consumer exists. Rehearsal proves absent endpoints; future consumer must show "no confirmed perp reading", not a guessed state. |
| INNOVATE shared-store reuse | S4 adds bounded grid controls after chart/touch spikes; existing consumers retain their zoom behavior. |
| Workflow constraint | `.github/` unchanged; private market/history ignores remain. Literal package-runner diff is a disclosed pre-existing exception, not a dependency change. |
| Home page | S4 corrected the surfaces comment and added PERP; the unrelated Equities home card stays missing. |
| Write endpoints without login | No auth added. CORS is not authentication; actual positive/negative cross-device verification remains mandatory before live activation, explicitly deferred for offline approval. |

No backup is established; disk failure can lose owner history. Eventual server OS remains undecided. These risks are not closed by guard tests or removability.

Current layout:
- `web/lib/__tests__/perp-chart.test.ts`: preset windows, formatting and missing-day/gap behavior.
- `web/components/perp/__tests__/PerpWorkbench.test.tsx` and `PerpBehavior.test.tsx`: rendered readouts, model/action states, failure boundaries and no-claim behavior (only the exact `NO_CLAIM_DATA_LABELS` data-label exemption, not a component exemption).
- Shared panel-sync tests cover the additive logical-grid controls; existing regime/onchain behavior remains a compatibility gate.
- `api/tests/perp/test_seed_perp.py`: real-writer fixture/readback, repeat/stopped-bootstrap recovery and refusal behavior under the existing Perp autouse isolation.
- `web/e2e/perp.spec.ts`: real seeded API/browser workbench, widths, shared range/hover, overlay/markers, readout values and serial synthetic confirm/approve/hand-over/reject flows. `contrast.spec.ts` includes `/perp`; existing chart/layout specs remain required.

The Perp fixture is sparse across a 730-day logical grid, not 730 fully populated days: **1,010 durable daily/event rows across BTC and ETH**, two interior Binance premium holes, two isolated old Bybit OI points plus recent OI, stale Binance OI, unavailable account-ratio data and two initially pending/unapproved synthetic models. Existing core OHLCV values are preserved. Real builders self-check states and marker dates; manifest `perp` includes grid/closed-through, gap/marker/stale/unavailable references, model facts and stored readout samples. Browser assertions consume these facts instead of duplicating fixture constants.

Run from the repo root unless a command explicitly enters `web/` (commands are reproduction instructions, not evidence of a new run):

```bash
uv run --project api pytest api/tests/perp/test_seed_perp.py -q
pnpm --filter web test -- lib/__tests__/perp-chart.test.ts components/perp/__tests__
pnpm --filter web exec tsc --noEmit --incremental false
# Use an absolute NEW disposable directory outside every checkout; never a real cache.
cd web
E2E_CACHE_ROOT=/absolute/disposable/perp-s4-e2e E2E_API_PORT=8001 E2E_WEB_PORT=3100 NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8001 SCREENER_REFRESH_WORKER=0 pnpm exec playwright test e2e/perp.spec.ts
# Repeat the same invocation without manual deletion to exercise repeat seeding.
```

Set `PLAYWRIGHT_CHROMIUM_PATH` only if using an installed Chromium instead of Playwright's downloaded browser. The test-process `NEXT_PUBLIC_API_BASE_URL` must match the chosen API port; config explicitly sets the same URL for Next. Full regression commands remain `uv run --project api pytest api/ -q`, `pnpm --filter web test`, the TypeScript command above, `cd web && pnpm build:islands`, and the existing seeded compatibility/D18 procedures. Only Main/the independent gate owner runs these gates for this assignment.

Playwright webServers inherit ambient variables unless overridden: Stage 0 observed a parent Perp root inherited, then an explicit env root replacing it while an unrelated sentinel stayed inherited. Config therefore sets `SCREENER_CACHE_ROOT`, `SCREENER_PERP_ROOT=<E2E_CACHE_ROOT>/perp`, `SCREENER_PERP_LOG_PATH=<E2E_CACHE_ROOT>/perp-local/confirmations.jsonl` and the synthetic model-module list explicitly for seed/API. The web and API bind loopback, existing servers are not reused. Synthetic ambient outside-root values in isolation probes are **baits**, never intended destinations or real paths. See `api/scripts/BOOTSTRAP.md` for mandatory pre-wipe guards; do not run the seeder against owner data.

## Status: three runners, all green (backend + frontend + E2E) as of the narrative-mindshare EVL

Historical, superseded by the block above.

**This file previously said "no test surface exists" and was stale from 18-09-26 to 19-09-26.**
Its own Update Trigger ("a test runner is added to either `web/` or `api/`") fired when RFC-001
landed pytest and vitest, and nothing actioned it. Corrected during RFC-005 UPDATE PROCESS.

**Merge note (28-09-26):** the table below combines counts from two independently-developed branches. Neither branch's count includes the other's additions. The merge commit's own post-merge pytest/vitest/tsc run (see the merge report) is the first real combined count; treat the two tables below as "state going into the merge" (main side, then kind-tesla side), and the merge report as authoritative for "state coming out of it."

**Latest count (01-10-26, P1 pipeline completeness EVL, branch `claude/p1-pipeline`):** `uv run --project api pytest api/ -q` → **820 passed, 5 deselected** (714 baseline → 789 after schedules/exit-codes/bootstrap → 817 after atomic parquet writes → 820 after the cron-timing guard; `test_snapshot_workflow_schedules.py` now 41 tests). This branch's baseline (714) differs from the 486/3 and 480/5 rows below because it carries other branches' work; the rows below are historical. Web counts unchanged (this branch touched no `web/`).

| Package | Runner | Command | State (28-09-26, pair screener v1 EVL, final for the day) |
|---|---|---|---|
| `api/` | pytest | `uv run --project api pytest api/ -q` | **486 passed, 3 deselected** (final EVL run, pair screener RFC-001..005, incl. EVL cycle 6's tie-break fix — was 392/3 at the narrative-dashboard EVL, 420/3 after RFC-001 alone, 484/3 at RFC-005's first pass; deselected are the opt-in `integration`-marked tests) |
| `api/` (network) | pytest | `uv run --project api pytest api/ -m integration` | opt-in, hits real providers (exchange, Farside, Hyperliquid) |
| `web/` | vitest | `pnpm --filter web test` | **153 passed, 19 files, 0 failed files** (3 consecutive green runs at the pair-screener EVL — was 110/16 at the narrative-dashboard EVL). One earlier RFC-005 run reported 152 passed/1 failed with the specific failing test not captured; not reproduced in 3 subsequent full runs and the RFC changed no file vitest collects beyond the new spec, so treated as an intermittent pre-existing flake, not a regression — see the new Standing Lesson row below for the one flake that WAS root-caused this cycle. `vitest.config.ts` excludes `e2e/**`, so Playwright specs are never collected by vitest. `pnpm --filter web exec tsc --noEmit` exit 0 at the same commit (`web/tsconfig.tsbuildinfo` restored via `git checkout` after — **caution:** this checkout habit can race a just-completed `tsc` write, see the pair-screener Deviations note in `pair-screener_RFC-005_REPORT_28-09-26.md`) |
| `web/` (E2E) | Playwright | `cd web && pnpm test:e2e` | **35/35 passed, run twice (28-09-26, pair screener RFC-005)** — `e2e/screener.spec.ts` (6) + `e2e/regime.spec.ts` (6) + `e2e/narrative.spec.ts` (14) + `e2e/pairs.spec.ts` (9, new). A `pairs.spec.ts`-only repeat-each run also passed 90/90. The pairs seeder (`seed_e2e_cache.py::build_pairs_fixture`/`seed_pairs`) writes 6 fake coins' OHLCV through `cache.write_ohlcv`, then runs the real `pairs_response.compute_and_persist()` so the fixture is `fresh` by construction rather than hand-rolled — self-checks every designed state and fails the webServer start on any miss. A pre-existing screener flake (`toBeVisible()` 5s timeout on `coin-panel-BTC`, cold-start latency) was proven pre-existing this cycle (reproduced against the pre-feature commit `35e646f` in a temporary worktree, 2/26 failing there too) and fixed with a config-only `expect: { timeout: 15_000 }` in `playwright.config.ts` — no test logic changed. **Cloud-container note (persists — same fix needed every fresh container):** `@playwright/test` 1.63 wants chromium build 1243 but only `/opt/pw-browsers/chromium-1194/chrome-linux/chrome` is present, so set `PLAYWRIGHT_CHROMIUM_PATH=/opt/pw-browsers/chromium-1194/chrome-linux/chrome` before running (no-op on a machine with a matching browser, e.g. the user's PC after `pnpm exec playwright install chromium`). This container's egress proxy also blocks Google Trends/Reddit/CoinGecko/Hyperliquid/FRED/DefiLlama/stablecoins.llama.fi — the seeded-fixture E2E runs above never need them, but real-cache walkthroughs (AC-11/AC-12-style, and this feature's own real-cache re-check) cannot run here at all and must happen on the user's PC |

| Package | Runner | Command | State (25-09-26, post-merge of the narrative-keyword-keying fix into the narrative branch) |
|---|---|---|---|
| `api/` | pytest | `uv run --project api pytest api/ -q` | **480 passed, 5 deselected** (27-09-26, snapshot-cron-timing EXECUTE run on top of `main` incl. the chain-growth merge; includes the 13 new `api/tests/scripts/test_snapshot_workflow_schedules.py` workflow-schedule guard tests — the first tests covering `.github/workflows/`. Earlier: **395 passed, 3 deselected** (25-09-26 post-merge run: narrative-dashboard's 392 + 3 `TestHistoryKeying` tests from the keyword-keying fix — was 294/2 at the regime-dashboard EVL earlier the same day; deselected are the opt-in `integration`-marked tests)) |
| `api/` (network) | pytest | `uv run --project api pytest api/ -m integration` | opt-in, hits real providers (exchange, Farside, Hyperliquid) |
| `web/` | vitest | `pnpm --filter web test` | **110 passed, 16 files, 0 failed files** (unchanged by the 25-09-26 keyword-keying merge; final EVL run, narrative-dashboard — was 75/12 at the regime-dashboard EVL) — `vitest.config.ts` excludes `e2e/**`, so Playwright specs are never collected by vitest. `pnpm --filter web exec tsc --noEmit` exit 0 at the same commit (`web/tsconfig.tsbuildinfo` restored via `git checkout` after) |
| `web/` (E2E) | Playwright | `cd web && pnpm test:e2e` | **26/26 passed, run twice (24-09-26, narrative-dashboard RFC-6)** — `e2e/screener.spec.ts` (6) + `e2e/regime.spec.ts` (6) + `e2e/narrative.spec.ts` (14, new). The narrative seeder (`seed_e2e_cache.py::build_narrative_fixture`/`seed_narrative`) writes every source's history through the real `cache.write_*` functions (pytrends nightly + backfilled, coingecko legacy + coingecko-narrative, exchange market snapshot + series), keyed exactly as production keys it (pytrends/reddit by keyword, everything else by category id) — no reddit rows, no `coingecko_trending.parquet`, both deliberate. This run **caught a real product bug** (a pandas `None`→`NaN` coercion 500ing `/history` from the second nightly-archive day onward, see the Standing Lesson table below) that no earlier layer's coverage could reach. **Cloud-container note (persists — same fix needed every fresh container):** `@playwright/test` 1.63 wants chromium build 1243 but only `/opt/pw-browsers/chromium-1194/chrome-linux/chrome` is present, so set `PLAYWRIGHT_CHROMIUM_PATH=/opt/pw-browsers/chromium-1194/chrome-linux/chrome` before running (no-op on a machine with a matching browser, e.g. the user's PC after `pnpm exec playwright install chromium`). This container's egress proxy also blocks Google Trends/Reddit/CoinGecko/Hyperliquid/FRED/DefiLlama/stablecoins.llama.fi — the seeded-fixture E2E runs above never need them, but AC-12's real-cache walkthrough (narrative-dashboard) and AC-11's equivalent (regime dashboard) cannot run here at all and must happen on the user's PC |


Live-cache spot check (reads only, no runner): `uv run --project api python api/scripts/check_weekly_anchor.py`
— reports the week anchor of every cached `1w` series. The unit tests run against an isolated
cache and say nothing about the real Parquet files.

`uv` must be invoked as `uv run --project api` — `pyproject.toml` and `.venv` live in `api/`,
not at repo root, while module paths (`api.main:app`) resolve from the root.

**Fresh-worktree frontend install note (found 25-09-26):** `pnpm install` from the repo root does
NOT work in this repo — there is no root-level `package.json`/`pnpm-workspace.yaml` for it to
resolve against. Run `pnpm install --frozen-lockfile` **inside `web/`** instead (i.e. `cd web &&
pnpm install --frozen-lockfile`) before the first `pnpm --filter web test` / `pnpm test:e2e` in a
fresh worktree. `pnpm --filter web ...` commands themselves resolve fine from the repo root once
`web/node_modules` exists — only the initial install needs the `cd web` step.

---

## How This File Works

This is the `all-tests.md` entrypoint for the `tests/` context group. Agents read
`all-context.md` first and get routed here for testing tasks.

## Read This When

- running tests after implementation
- deciding between test runners
- debugging failing tests
- deciding whether a green suite actually proves anything (see Standing Lesson below)

## Standing Lesson: green does not mean verified

The single most expensive recurring failure in this project is a test suite that passes against
something other than the real dependency. Ten instances so far (two more added 24-09-26 by the
narrative-dashboard program, see the last two table rows). The first five are recorded in
`momentum-screener_PLAN_17-09-26.md` `## Deviations`; the sixth and seventh in
`weekly-ohlc-anchor_PLAN_19-09-26.md`; the eighth in `playwright-e2e_19-09-26-phase-report.md`:

| # | What passed | What was actually true |
|---|---|---|
| 8 | `import pandas_ta` | real package imports as `pandas_ta_classic` |
| 9 | insufficient-history return shape | real library returned a DataFrame row, not a scalar |
| 12 | component tests | `vitest.config.ts` had no React JSX plugin; 10/10 failed on first real run |
| 13 | `fetch_ohlcv("BTC", ...)` | real ccxt needs `BTC/USDC:USDC`; bare ticker raises `BadSymbol` |
| RFC-005 Dev #1 | watchlist router tests | fixture patched a module constant already bound as a default arg — tests wrote the REAL watchlist file and deleted a live entry |
| ADR-5 | `_derive_weekly_from_daily` (135 green, incl. a `1w` deadlock test) | the `1w` path had NO test of its output values at all — the suite proved it did not hang, never that it was right. Bars were stamped with the week's close, and the newest one with a date in the future |
| ADR-6 | ADR-5's 13 golden-value tests, all green | the tests called `_derive_weekly_from_daily` directly on tz-aware UTC fixtures and never crossed the Parquet/DuckDB boundary. DuckDB converts TIMESTAMPTZ to the SESSION timezone on read, so the live cache came back `Europe/Brussels` and the weekly anchor sat on Brussels midnight — Monday locally, **Sunday 22:00 UTC**. The suite could not have caught it: the conversion happens one layer below where every test lived |
| Playwright E2E | 165 backend tests + 7 vitest suites, all green | none of them ever executed the real frontend/backend boundary at all — vitest injects `fetchBoard`/`fetchScalp` fakes, pytest never runs FastAPI. The actual defect (`seed_e2e_cache.py` wrote the watchlist fixture as a bare JSON array; `watchlist.py` expects `{"coins": [...]}`, raising `AttributeError` on every board request) was in code no existing suite touched at all — a new fixture script, unchecked against a pre-existing reader's format |
| narrative-dashboard RFC-6 | RFC-3's `test_history.py` (25 tests) + all earlier RFC-1/2 gates, all green | `_exchange_frames` built its columns from Python `str`/`None` lists; current pandas infers a NaN-backed `StringDtype` for such a list, turning `None` into `NaN`. `NarrativeHistoryPoint.reason: str \| None` rejected the resulting NaN — a 500 on `/history` as soon as one exchange series has a day with a listing reason and a day without (i.e. from the **second** nightly-archive day onward). RFC-3's own tests used a single row or all-None reasons, so the two-state case (`no-baseline-yet` day 1, `ok` day 2) never occurred in any pytest fixture; vitest uses injected fetcher fixtures and never builds the real DataFrame at all. Only the E2E run, seeding a real multi-day fixture through the real cache boundary, could reach it. Fixed by building those columns as `pd.Series(..., dtype=object)` instead (preserves `None`); a regression test now pins it. **General lesson: any code building a pandas column from a Python list mixing `str` and `None` should build it with `dtype=object` explicitly** — letting pandas infer the dtype risks a silent `None`→`NaN` coercion whenever a downstream Pydantic model expects `str \| None` |
| narrative-dashboard RFC-4/5 EVL cycle 1 | all 5 gates green at first EVL pass | mutation testing (deliberately breaking a guard, re-running the suite, confirming it goes red) found ONE missing assertion: the null-delta render path in `RankViews.test.tsx` had no test covering it, so a mutation that broke null-delta rendering left the suite green. One supplement cycle added the missing assertion; the re-confirm run (vitest 110/16, tsc 0, pytest 388/3) then correctly caught the same mutation. **Practical takeaway: a green suite plus a passing mutation check on the OTHER guards in a file does not mean every rendering branch in that file is covered** — mutation-test each meaningfully distinct render branch, not just the branches you remembered to write a test for |
| pair-screener RFC-005 EVL cycle 6 | `PairDetailView.test.tsx`'s "plots every spread point unchanged" test, green in isolation and usually green in the full run | intermittent failure traced to a real race: `SpreadChart`'s `useEffect`/`createChart` mock could still be running when `findByTestId` had already resolved, so the assertion on `mockCharts` sometimes ran before the mock was populated. Fixed by waiting on the mock itself (`await waitFor(() => expect(mockCharts).toHaveLength(1))`) instead of asserting immediately after `findBy*` resolves — no component code changed. **General lesson: `findBy*` resolving proves the DOM node exists, not that every effect that runs after mount (e.g. a chart-library `useEffect`) has finished** — if a test asserts on a side effect of mount rather than the mounted DOM itself, wait on that side effect explicitly with `waitFor`, don't rely on `findBy*`'s own resolution as a stand-in |

Four of the eight came from RFC-001's sandbox shims (`pandas_ta`, `ccxt`, `duckdb`/`pyarrow`).
The fifth was a fixture that never isolated anything. The sixth had real coverage of its
*liveness* and none of its *output*. The seventh is the sharpest: coverage that was genuine,
thorough and hand-computed, sitting one layer above the boundary where the data actually changed.
The eighth wasn't a wrong test at all — it was the total absence of one, at the one boundary
(frontend↔backend) every other layer's coverage structurally cannot reach.
The DuckDB/PyArrow shim is the only one that turned out to be faithful — and note that the
seventh defect is a DuckDB behaviour the shim had hidden all along.

Practical rules that follow:

1. **Pin the real contract, not the mock's.** Every adapter should have at least one opt-in
   network test asserting the real library's shape. `test_board_integration.py::test_board_against_real_exchange`
   is the template. Run after any dependency upgrade.
2. **A fixture that patches a module constant proves nothing if the constant is a default
   argument.** Python binds defaults once, at import. Resolve inside the function instead.
   Worth grepping `api/` for `= DEFAULT_` in signatures.
3. **Tests that touch real user files are a data-loss bug, not a hygiene issue.** Deviation #1
   deleted a coin from the user's live watchlist. As of 19-09-26 `api/tests/conftest.py`
   provides an opt-in `isolated_cache` fixture; any test that drives `fetch_ohlcv` must request
   it, or it writes over the user's real Parquet series. It is **not** autouse — a test that
   forgets it fails silently by succeeding.
4. **"Does it crash?" is not "is it right?"** Ask what a gate would still pass with if the
   arithmetic were wrong. ADR-5's bug survived a suite that already exercised the `1w` path
   under concurrency. Any function producing numbers a human reads off a chart needs at least
   one hand-computed golden value, not just a smoke test.
5. **Test at the boundary the data actually crosses.** A function tested on hand-built inputs is
   tested on inputs that never touched the store. ADR-6's defect lived entirely in the Parquet ->
   DuckDB round trip, so 13 correct tests of the function above it were all green while the
   product was wrong. If a value is written and read back before it is used, at least one test
   must write it and read it back. `test_cache_timezone.py` is the template.
6. **When two checks disagree, believe the one asserting the external contract.**
   `check_weekly_anchor.py` (UTC) said `Sun`; a diagnostic written afterwards read the *local*
   weekday, said `Mon`, and printed "Nothing wrong" over a still-broken cache. The external
   contract is that an exchange weekly opens Monday 00:00 UTC — the check that encoded it was
   right, and the newer, more elaborate tool was wrong.
7. **A fixture writer must be checked against its reader's actual parsing contract, not against
   what looks right.** `seed_e2e_cache.py` wrote `json.dumps(WATCHLIST)` — a plausible-looking
   watchlist file — against `watchlist.py::_load_raw`, which expects `{"coins": [...]}` and calls
   `.setdefault` on whatever it loads. Nothing that runs typechecks a `SCREENER_*_PATH` hand-off at
   write time. Before writing fixture data for an *existing* reader, read that reader's own format
   (or its `*.example.json`) first, or better, call the reader's own writer function instead of
   hand-rolling the shape.
8. **A green suite that never crosses a boundary is not evidence about that boundary.** 165 backend
   tests and 7 frontend suites were green while `/api/screener/board` 500'd on every request — none
   of them executed FastAPI and the real browser client in the same process. The absence of a test
   at a boundary is itself a finding, not a neutral default; RFC-005/ADR-5/ADR-6 all had *some*
   coverage that was merely misplaced, this one had none at all.

### Test-isolation and gate lessons (P1 pipeline completeness, 29-09-26 to 01-10-26)

9. **Never call `monkeypatch.undo()` in a test that uses `isolated_cache`.** It also undoes the
   `CACHE_ROOT` redirect, so later reads/writes in that test point at the REAL cache (caught during
   the atomic-writes EXECUTE; only reads were affected, no damage). Scope fakes with
   `with pytest.MonkeyPatch.context() as mp:` instead.
10. **Any new test that can reach a cache path needs the module-level autouse fixture** that depends
    on `isolated_cache` AND redirects `watchlist_store.DEFAULT_WATCHLIST_PATH`. Verify it with the
    `--setup-show` count check (SETUP count of `isolated_cache` == collected tests) and a before/after
    size + mtime + sha256 snapshot of the real cache and `watchlist.json`. A grep for the fixture name
    is NOT sufficient — fixtures arrive transitively (and `grep -L` is blind to them).
11. **A gate that greps a substring can be unsatisfiable when a helper's name contains it.** The
    `to_parquet(` count gate also matched `_atomic_to_parquet(` (returned 11, not 1). Prove every grep
    gate on a scratch copy in both directions (old text matches, new text passes) before relying on it.
12. **A plan author's inline validate PASS did not survive an independent pass — three times in the
    `pipeline-completeness_28-09-26` task folder** (7, 4+3, and 8 real concerns respectively, incl.
    dead/blind gates). Independent validation found real defects every time; do not trust self-validation.

## Default Verification Order

1. run the narrowest existing automated test
2. unit/integration before browser tests
3. end-to-end only when the real UI is the thing being verified
4. for anything that crosses a library boundary, run the opt-in integration gate too

## Debugging Quick Reference

| Symptom | Likely cause |
|---|---|
| `ReferenceError: React is not defined` in vitest | `@vitejs/plugin-react` missing from `vitest.config.ts` (Deviation #12) |
| `ModuleNotFoundError: pandas_ta` | import name is `pandas_ta_classic` (Deviation #8) |
| Endpoint returns 200 with `available: false` everywhere | check `reason` — `bad-symbol` means a config error, `source-unavailable` means the provider |
| Screener UI shows "Symbol configuration issue" / "Data source unavailable" / "Not enough history…" on a chart or relative-performance note | this is the frontend now rendering `ChartSeries`/`RelativePerformanceSeries.reason` directly (RFC-006 `reason-value-rendering` slice, `web/lib/format-unavailable-reason.ts`) — read the on-screen text itself to know which of the three it is; every such element also carries a `data-reason` attribute with the raw value for automated checks |
| Watchlist tests fail against real coins | fixture isolation; should be fixed as of 19-09-26 |
| `uv` can't find the project | use `--project api` |
| `ZoneInfoNotFoundError` for a valid IANA alias such as `US/Eastern` in CI | make `tzdata` an explicit API runtime dependency; `ZoneInfo` otherwise relies on host data that may omit the alias, and the existing acceptance test covers it |
| Weekly candle plotted ~6 days late, or a weekly bar dated in the future | pre-ADR-5 `1w.parquet` still cached; restart the API and re-request the board, then `uv run --project api python api/scripts/check_weekly_anchor.py` |
| Cached timestamps come back with a local tz (e.g. `datetime64[us, Europe/Brussels]`), or daily bars read at 01:00/02:00 instead of 00:00 | a DuckDB read bypassing `cache._connect()`. Every read in `cache.py` must use it — a bare `duckdb.connect()` converts TIMESTAMPTZ to the session timezone (ADR-6) |
| A cached series looks right locally but wrong in UTC | evaluate weekdays with `pd.to_datetime(..., utc=True)`. Monday 00:00 local is Sunday 22:00/23:00 UTC |
| Playwright browser specs show `Failed to fetch` / a generic network error, never an HTTP status | the API 500'd and Starlette's CORS middleware doesn't attach headers to an unhandled-exception response — the browser can't see the status. Reproduce with Playwright's `request` fixture directly (bypasses the browser and CORS) to get the real status, or curl the endpoint by hand |
| E2E board request 500s regardless of `timeframe` or symbol | check `SCREENER_WATCHLIST_PATH`'s actual content against `watchlist.py::_load_raw`'s expected shape (`{"coins": [...]}`, not a bare array) — `read_watchlist()` is the first line of `build_screener_board()`, so a bad watchlist file fails every board request identically |
| ~~`pnpm test` (vitest) reports `e2e/screener.spec.ts` as a failed test file~~ (fixed 24-09-26: `e2e/**` excluded) — historically, even though `pnpm test:e2e` (Playwright) passes it | `vitest.config.ts` does not exclude the `e2e/` directory from vitest's own test collection, so vitest tries to execute a Playwright-fixture-style spec (`test(name, async ({ page }) => ...)`) that only Playwright's runner can execute — fails at the first `page.goto(...)` call, before any assertion. Not a regression; see Known Gaps and `vitest-config-e2e-exclude_19-09-26.md` |
| A Playwright board spec times out or fails only on the very first request against a freshly-started backend, and passes on every subsequent run/request in the same process | Cold-start latency, not a real failure: `ccxt_adapter._exchange()` calls `ex.load_markets()` lazily on first use (~12.5s, `api/data/ccxt_adapter.py:117`) with no startup pre-warm, and `build_coin_panel`/`build_screener_board` fetch every (coin, timeframe) pair fully serially (`api/analytics/screener_board.py:134-146,190-193`) — up to 16 sequential live OHLCV calls (~8s) on a cold cache. ~23.7s cold vs. ~3.3-3.6s warm; Playwright's default 5s `expect` timeout only trips on the very first request against a fresh process. Not test-order-stable — whichever spec runs first pays the cost. **Mitigated 28-09-26** (pair screener RFC-005): `playwright.config.ts` now sets `expect: { timeout: 15_000 }` project-wide (config-only, no test logic changed) — the underlying cold-start cost is unchanged; see `board-endpoint-cold-start-latency_20-09-26.md`, still the open backlog item for actually fixing it (a startup pre-warm or parallelized fetch) |
| `git worktree remove` reports success but the directory is still on disk, or a subsequent delete fails with "The filename or extension is too long" | Windows path-length limit hit inside a temporary worktree's `node_modules` (seen reproducing a pre-feature commit for a before/after comparison, pair screener RFC-005). Fix: empty the directory with `robocopy <empty-dir> <target> /MIR` first (robocopy handles long paths that `rmdir`/Explorer cannot), then `rmdir` the now-empty tree; re-run `git worktree list` to confirm it's unregistered |
| `pnpm install` in a fresh worktree/clone hangs or behaves inconsistently with the root install | Run it inside `web/`, not the repo root — `pnpm install --frozen-lockfile` (the lockfile and `pnpm-workspace.yaml` live under `web/`). Seen when spinning up a temporary worktree to reproduce a pre-feature baseline |

## Known Gaps

- ~~**`1w` weekly-close correctness is unverified.**~~ **Closed 19-09-26** by ADR-5
  (`test_weekly_derivation.py`, 13 tests) **and ADR-6** (`test_cache_timezone.py`, 7 tests —
  the UTC pin at the cache read boundary). ADR-5 alone was not enough: the suite was green while
  the live weekly series was still Sunday-anchored in UTC. Two residuals remain: the week-anchor
  convention is asserted from documented exchange behaviour rather than measured against a
  native-weekly source (egress policy blocked the check), and `isolated_cache` is opt-in rather
  than autouse. See
  `process/general-plans/active/momentum-screener_17-09-26/weekly-ohlc-anchor_PLAN_19-09-26.md`.
- **Other cached series have not been re-checked since the UTC pin.** ADR-6 moved timestamps for
  liquidity, liqtide, narrative and legs reads too, not just OHLCV. The suite is green, but no
  test asserts the tz contract for those readers specifically.
- ~~**No E2E/browser suite.**~~ **Closed 19-09-26.** `web/e2e/screener.spec.ts`, 6 specs, real API +
  real browser + seeded fixture cache. First run found a real defect the rest of the suite
  structurally could not reach (Standing Lesson #8); second run, 6/6 green. See
  `process/general-plans/active/momentum-screener_17-09-26/playwright-e2e_19-09-26-phase-report.md`.
- **Provider adapter layer** beyond ccxt (liqtide, fred, pytrends, reddit, coingecko, defillama,
  hyperliquid) has mocked-failure contract tests but no real-contract pins. The Hyperliquid adapter
  has one opt-in `integration`-marked test (`-m integration -k hyperliquid`) not yet run against the
  real exchange (container egress blocked); user-PC step.
- **`api/analytics/` golden values.** Indicator output can be wrong by a factor of two and still
  look plausible on a chart. Still the highest-value first target. **Partially closed 28-09-26 for
  cointegration**: `api/analytics/cointegration/stats.py` (Engle-Granger, Johansen, AR(1)
  half-life, z-score, BH correction) now has four hand-computed golden-value fixtures
  (`test_cointegration_stats.py`) covering a cointegrated pair, a non-cointegrated pair, a
  non-mean-reverting pair, and a short-overlap pair — the regime dashboard's indicator/regime
  output is unaffected by this and remains the open item.
- **Pattern worth reusing: a self-checking E2E seeder.** `seed_e2e_cache.py::seed_pairs` (pair
  screener RFC-005) writes fixture OHLCV through the real `cache.write_ohlcv`, then runs the real
  `pairs_response.compute_and_persist()` (not a hand-rolled fixture shape) so the seeded result is
  `fresh` by construction, and explicitly checks that every designed test state (each status, the
  raw-only tag, the not-mean-reverting case, etc.) actually appears in the computed output — calling
  `sys.exit` with the specific missing states if not, which fails the Playwright webServer start
  loudly instead of running E2E against a silently-wrong fixture. This is a direct answer to
  Standing Lesson #7 ("a fixture writer must be checked against its reader's actual parsing
  contract") — worth the same treatment for the narrative and regime seeders if they are ever
  reworked.
- ~~**`vitest.config.ts` does not exclude `e2e/` from vitest's collection**~~ **Closed 24-09-26** (regime RFC-006; note moved to `general-plans/completed/`). Was: — `web/e2e/screener.spec.ts`
  is picked up and fails at the vitest layer (unrelated to Playwright, which passes it correctly).
  One-line fix, not yet applied. See backlog note `vitest-config-e2e-exclude_19-09-26.md`.
- **Screener board endpoint pays a ~23.7s cold-start cost on the first request after a process
  start** — an uncached, lazy `ccxt_adapter._exchange()` `load_markets()` call (~12.5s, no startup
  pre-warm) plus fully serial per-(coin, timeframe) OHLCV fetching (~8s, up to 16 sequential live
  calls, no concurrency anywhere in `screener_board.py`/`ccxt_adapter.py`) — causes exactly one
  Playwright spec to fail whenever it happens to be the first real request in a run; not a
  correctness bug, not yet fixed. A secondary, currently-dormant risk was flagged alongside it:
  neither the pytrends nor the Reddit narrative adapter checks cache freshness before attempting a
  live call, unlike the ccxt adapter — costs ~0s today (missing lib / unset creds) but could add real
  latency once those are configured for real. See backlog note
  `board-endpoint-cold-start-latency_20-09-26.md`.
- **The "SANDBOX NOTE — written but never executed" disclosures at the top of every file in
  `web/components/screener/__tests__/` are now confirmed stale by at least one data point** —
  `vitest.config.ts`'s own comment references a real `pnpm test` run on 18-09-26 (the one that
  surfaced and fixed the `ReferenceError: React is not defined` issue, already recorded as Standing
  Lesson Deviation #12 in this same file) — and now a second real run on 19-09-26 (this plan's EVL).
  These notes need a reconciliation pass to say what has and hasn't actually run, file by file,
  rather than a single boilerplate disclaimer copy-pasted everywhere. See backlog note
  `sandbox-note-reconciliation_19-09-26.md`.

## Narrative baskets tests (P5)

API: attention store, sources, scoring, discovery, `test_record_probe.py`, `test_no_narrative_verdict_fields.py`. Web: `NarrativeTabs`, basket and Discovery vitest; e2e `narrative.spec.ts`, `contrast.spec.ts`. Check-run at `e3e6b63`: API 1377 passed, vitest 481, e2e 86.

## LLM narrative onboarding tests (14-12-26)

API only, all offline (`deny_network` in every module; fake provider client and fake Telegram API in `api/tests/data/attention/llm_onboarding_fakes.py`; `conftest.py` points every test at an empty approved-choices root). Modules: `test_llm_client.py`, `test_llm_onboarding_{settings,overlay,evidence,validate,store,run,telegram,apply,bot_loop,record,branch_guard,clock,trends_rule,migration,log,status,files,backlog,card,buttons,approve_all,gates}.py`, `test_coin_ledger_golden.py`, `test_venue_lists.py`, `test_enrichment_probe.py`, `test_universe_pit.py`, `test_defillama.py`, `test_wikipedia_golden.py`, `test_wikimedia_gate.py`, `test_venue_classifier.py`, `test_venue_status.py`, `api/tests/pair_trading/test_identity_overlay.py`, `api/tests/deploy/test_llm_deploy_shape.py`, `api/tests/deploy/test_attention_refresh_deploy_shape.py`, `api/tests/data/test_pytrends_available.py`, plus the LLM guards at the end of `tooling_guards/test_freshness_coverage_guards.py`. Persisted artifacts covered: pass record `state/last_daily_pass.json` (`llm_onboarding_record.py`), clock `state/bot_day.json` (`llm_onboarding_clock.py`), venue status `attention/_status/spot_volume_last_run.json` (`venue_status.py`), approved files `coin_metadata.json` & `pair_identity.json`, `enrichment.json` (`enrichment_probe.py`), point-in-time parquets `attention/universe_pit/<day>.parquet` (`universe_pit.py`), venue lists (`venue_lists.py`), exit cursor `exit_digest_cursor.json` (`llm_onboarding_gates.py`), and launcher steps `venue_lists`, `enrichment`, `pit`. Gates: G1a `pytest api/tests/data/attention/ -k llm`; G9 `pytest api/tests/tooling_guards/test_freshness_coverage_guards.py -k "provider_host or telegram or subprocess or deny_network or overlay_location or consumer_inventory"`; AST branch-map guard `pytest api/tests/data/attention/test_llm_onboarding_branch_guard.py -q`; Slice B B8 commands (`pytest api/tests/data/attention api/tests/analytics/attention api/tests/analytics/narrative api/tests/pair_trading api/tests/scripts api/tests/data/test_telegram_notifier.py -q` plus guard & deploy shape suites). Never call a real provider or Telegram from a test.

## Zero-cost narrative pipeline P0 tests (14-12-26)

All new P0 tests call `deny_network(` and use `httpx.MockTransport` where HTTP is exercised:
- **v3 Parity & Oracle:** `test_v3_hash_pin.py`, `test_v3_differential_oracle.py` (`v3_oracle.py`, 500 worlds), `test_v3_parity_replay.py` (147 frozen records / 9,675 rows), `test_v3_parity_suite.py`, `test_discovery_v3_payload_keys.py`.
- **Scoring & Evidence:** `test_source_catalog.py`, `test_store_specs.py`, `test_web_evidence_points.py`, `test_evidence_required.py`, `test_sources_states.py`, `test_scoring_settings.py`, `test_history_gate.py`, `test_breadth_floor.py`, `test_not_applicable.py`, `test_smoothed_change.py`, `test_signal_snapshots_profile.py` (`signals_shadow/`).
- **Matcher & Spacing:** `test_coin_matcher.py` (`fixtures/matcher_corpus.json`), `test_coin_aliases.py`, `test_coin_matcher_bench.py` (PC hybrid `MATCHER_BENCH=1`), `test_spacing.py`.
- **Request Ledger Gate:** `api/tests/pair_trading/test_budget{,_processes,_utc_day,_isolation,_callers_remote}.py`, `test_ledger_pacer.py` (`LedgerPacer`), `test_http_retry.py`, `test_quota_simulation.py` (`fixtures/program_budget_shares.json`).
- **Close Archive (`close_1d`) & Guards:** `test_close_archive.py`, `test_close_fetch.py`, `test_refresh_attention_close_archive.py`, `test_p0_guards.py`.
- **Baseline Compare Procedure:** Save out-of-tree JUnit XML before edits (`--junitxml=$env:P0_BASELINE_DIR\api.xml`), run post-edit `--junitxml=$env:P0_BASELINE_DIR\after.xml`, and verify `baseline_compare.py` exits `0` with no new failing IDs and no file pass-count drops.

## Zero-cost narrative pipeline P1a tests (15-12-26)

All new P1a tests call `deny_network(` and use `httpx.MockTransport` where HTTP is exercised:
- **Registration, Budget & Halt:** `test_p1a_probe_scripts.py`, `test_p1a_registration.py`, `api/tests/pair_trading/test_p1a_source_rows.py`, `test_p1a_extra_keys.py`, `api/tests/pair_trading/test_p1a_budget_rows.py`, `test_source_halt.py`, `test_http_retry.py` (POST).
- **Perp OI & Hyperliquid:** `test_perp_symbols.py`, `test_perp_fetch.py`, `test_perp_oi_binance.py`, `test_hl_ctx.py` (incl. `registry.rolling_points` 30-day read-back), `test_perp_oi_run.py`.
- **DEX Activity & Contracts Bootstrap:** `test_dex_pools.py`, `test_dex_fetch.py`, `test_dex_activity_run.py`, `test_dex_contracts.py`, `test_dex_contracts_card.py`.
- **Switches, Launcher, Panel & Guards:** `api/tests/data/test_p1a_dataset_specs.py`, `api/tests/scripts/test_attention_source_gate.py`, `api/tests/scripts/test_refresh_attention_p1a.py`, `api/tests/deploy/test_attention_refresh_deploy_shape.py`, `api/tests/analytics/attention/test_sources_p1a.py`, `api/tests/tooling_guards/test_p1a_guards.py`.
- **Owner-only live probes (never run by agents or CI):** `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/p05_dexscreener_probe.py` and `p06_futures_probe.py`.

## Zero-cost narrative pipeline P1b tests (15-12-26)

All new P1b tests call `deny_network(` and use `httpx.MockTransport` + `FakeClock` via `api/tests/p1b_support.py` and sentinel fixtures in `api/tests/data/attention/fixtures/p1b/`:
- **WP0 Carry-Overs & Probes:** `test_enrichment_probe_gate.py`, `api/tests/scripts/test_refresh_attention_close_archive_snapshot.py`, `test_p1b_hygiene.py`, `test_p1b_probe_scripts.py`.
- **Registration, Overlays, Budget & Gate:** `test_p1b_registration.py`, `test_p1b_extra_keys.py`, `test_voice_list_overlays.py`, `api/tests/pair_trading/test_p1b_source_rows.py`, `api/tests/pair_trading/test_p1b_budget_rows.py`, `api/tests/data/test_p1b_dataset_specs.py`, `api/tests/scripts/test_p1b_source_gate.py`.
- **Pure Parsers, Aggregator, Fetchers & Commit:** `test_tg_parse.py`, `test_news_parse.py`, `test_voice_day.py`, `test_tg_fetch.py`, `test_news_fetch.py`, `test_voice_commit.py`.
- **Collectors, Privacy, Lists & Cards:** `test_telegram_channels_run.py`, `test_news_gov_run.py`, `test_p1b_privacy_and_ledger.py`, `test_voice_lists.py`, `test_voice_list_cards.py`, `api/tests/scripts/test_propose_list_change.py`.
- **Runners, Night Launcher, Panel & Guards:** `api/tests/scripts/test_refresh_attention_p1b.py`, `api/tests/deploy/test_attention_voices_deploy_shape.py`, `api/tests/deploy/test_register_attention_voices_tasks_shape.py`, `api/tests/analytics/attention/test_sources_p1b.py`, `api/tests/tooling_guards/test_p1b_guards.py`.
- **Owner-only live probes (never run by agents or CI):** `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/p02_telegram_probe.py` and `p11_news_probe.py`.

## Zero-cost narrative pipeline P1c tests (16-12-26)

All new P1c tests call `deny_network(` and use `httpx.MockTransport` + `FakeClock` via `api/tests/p1b_support.py`:
- **Pending Rows & Budget:** `api/tests/pair_trading/test_p1c_rows.py` (`binance-vision-archive`, `defillama-dex-volume`, `data.binance.vision`, `api.llama.fi`) + `P1C_SHARES` pin in `api/tests/pair_trading/test_budget.py`.
- **OI Archive Backfill:** `api/tests/data/attention/test_oi_archive_parse.py` (pure parser, `PURE_MODULES`), `api/tests/data/attention/test_oi_archive.py` (`backfilled=True`, `registry.clean_rows` exclusion, 404/418/429, `read_archive` caps), `api/tests/scripts/test_backfill_oi_archive.py` (`--dry-run`, fixed tokens, exit codes).
- **DefiLlama DEX Volume Context (`dex_volume_ctx`):** `api/tests/data/attention/test_defillama_dex.py`, `api/tests/data/test_spot_volume_refresh_p1c.py` (real `refresh_once` wiring), `api/tests/analytics/attention/test_sources_p1c.py` (helper row), `api/tests/tooling_guards/test_p1c_guards.py` (honest UA, no `first_seen`, no perp transport/cache, no `CACHE_ROOT`, no raw `os.replace(`/`.to_parquet(`).

## Zero-cost narrative pipeline P2 tests (16-12-26)

All new P2 tests call `deny_network(` and use `httpx.MockTransport` + `FakeClock` + fake env key values:
- **WP0 Registration & Stream Keys:** `api/tests/data/attention/test_p2_registration.py` (4 pending `sources.json` rows, 4 `budget_shares.json` rows, `StoreSpec`s, disabled `DatasetSpec`s, `social_gate`, panel helper rows), `api/tests/deploy/test_stream_keys_shape.py` (`deploy/set-stream-keys.ps1`, `Import-StreamKeys` caller isolation, banned guard words).
- **WP1 GitHub Dev:** `api/tests/data/attention/test_github_dev.py` (`gh_parse.py` in `PURE_MODULES`, human filter, 28d window, 401/403 halt, fork skip, partial-page refusal, first-run backfill).
- **WP2 YouTube & Farcaster:** `api/tests/data/attention/test_p2_voices.py` (`youtube_channels.json` / `farcaster_channels.json` overlays & empty seeds, `yt_parse.py` / `fc_parse.py` in `PURE_MODULES`, quota cap <= 2000, no `search.list`, 402/403 `skipped plan`, salted `fid` hash).
- **WP3 TikTok Monid:** `api/tests/data/attention/test_tiktok_rotated.py` (`monid_parse.py` in `PURE_MODULES`, strict shape validation, deterministic rotation, `window_end_utc`, salted creator hashes, non-slot days missing).
- **WP4 Runners, Launcher & Guards:** `api/tests/scripts/test_refresh_attention_p2.py` (through `refresh_attention.main`), `api/tests/deploy/test_attention_voices_deploy_shape.py` (6-step voices launcher), `api/tests/tooling_guards/test_p2_guards.py`.

## Zero-cost narrative pipeline P3+P4 tests (17-12-26)

All new P3+P4 API tests call `deny_network(`; no live provider calls:
- **WP0 v4 Config & Validator:** `api/tests/analytics/attention/test_v4_config.py` (`discovery_v4.json`, four `discovery_shadow/*.json` profiles, AC-9 refusals, `end_date`, `discovery.json` SHA256 pin).
- **WP1 Shadow, Readiness & Switch:** `api/tests/scripts/test_shadow_signals_runner.py` (through `refresh_attention.main`), `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`shadow_signals` last, non-fatal, no gate), `api/tests/analytics/attention/test_readiness.py` (V-17 golden + `GET /api/attention/discovery/readiness` with `chart_health`), `api/tests/analytics/attention/test_switch_version.py` (pure `switch_version`, FR-9/AC-9).
- **WP2 Sources Panel & Context:** `api/tests/analytics/attention/test_sources_panel_p3.py` (AC-16 states, FR-20 `end_date`, bool-only `key_present`, v3 summary unchanged), `api/tests/analytics/attention/test_context_metrics.py` (V-09 golden, F-11 ranges, F-9 group-counts-once, score invariance).
- **WP3 Mindshare v2:** `api/tests/analytics/attention/test_mindshare_v2.py` (V-08 fractional & capital-neutral, V-10 matched cohort, skip-missing renormalisation, low data < 3, winsorised mean/median, `GET /api/attention/discovery/mindshare` with `chart_health`).
- **WP4 Web & Guards:** `web/components/narrative/__tests__/{ReadinessBlock,ContextColumns,MindshareTab}.test.tsx`, `web/lib/__tests__/freshness-coverage-guard.test.ts` (`MindshareTab.tsx`), `web/e2e/narrative.spec.ts` (Mindshare tab E2E specs, owner-run on PC), `api/tests/tooling_guards/test_p3p4_guards.py` (verdict-word guard, `layerchart/svg` subpath + `scaleUtc`, `discovery.json` immutability).

## Zero-cost narrative pipeline P5 tests (18-12-26)

All new P5 API tests call `deny_network(`; no live provider or Telegram calls:
- **D5-11 & D5-10 Carry-Overs:** `api/tests/analytics/attention/test_d5_11_shared_gate.py` (shared `discovery.source_day_state`, backfilled points excluded from history gate in both `build_discovery` and `mindshare_v2`), `api/tests/data/attention/test_d5_10_list_cards.py` (`voice_lists.initial_batch` for YouTube 17 verified channels + Farcaster empty-seed refusal).
- **Calibration Core & Register:** `api/tests/analytics/attention/test_calibration_core.py` (T-19 labels/clean days, V-11/V-13/V-14/V-16 golden vectors, F-12 weight caps & 5-pt quarterly move, T-22 synthetic noise/planted/short worlds, T-20 leakage canary, T-21 hash-chained append-only register detecting edit/deletion/torn tail).
- **Runner, Notifier, Route & Guards:** `api/tests/scripts/test_calibration_runner.py` (real `refresh_attention.main`, Sunday UTC rule & `--force`, first write wins, live configs untouched, T-23 Telegram quiet-hours hold & single note with zero verdict words), `api/tests/analytics/attention/test_calibration_route.py` (`GET /api/attention/discovery/calibration` with `chart_health`), `api/tests/deploy/test_attention_refresh_deploy_shape.py` (`calibration` last after `shadow_signals`), `api/tests/tooling_guards/test_p5_guards.py` (no network, no writes outside calibration dir, never pruned, zero verdict words, config pins).
- **Web Read-Out:** `web/components/narrative/__tests__/CalibrationReadout.test.tsx`.

## Update Triggers

Update this file when:

- a test runner is added to either `web/` or `api/`
- the passing-test counts above drift
- a class of failure recurs often enough to be worth a debugging note
- a new real-contract integration gate is added
- a defect is found that the existing suite structurally could not have caught (add it to the
  Standing Lesson table with *why* the coverage missed it, not just what broke)
