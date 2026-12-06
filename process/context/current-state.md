---
name: context:current-state
description: "Observed, timestamped state of the repo: commit, workflows, tests, validator results, scheduled-job evidence, and what is unverified. Re-verify when stale."
keywords: current state, status, branch, commit, working tree, validators, baseline, ground truth, stale, verified, unverified, snapshot, cron
date: 06-12-26
---

# Current State

## Unified Data Freshness, Self-Healing & Single-Checkout Live Cutover (06-12-26)

- **Branch & provenance:** `claude/freshness-unified` (`dd4be554` + UPDATE PROCESS archival commit), synced with `origin/main` (`357e5e70`, Pair Trading go-live PR `#253` + upstream fixes) at `afb0cba0`. Sequential delivery complete across `RFC-000` (`faaed590`), `RFC-001` (`5dfc9bde`), `RFC-002` (`d30ab70d`), `RFC-003` (`cd80ac66`), `RFC-003b` (`91a2537a` / `5e9b7eeb`), `RFC-004` (`741624f6`), and `RFC-005` (`a3da3d87`, `dd4be554`). `C:\Users\jamir\Documents\my_site-pair-trading` untouched.
- **Single-checkout topology & external `SCREENER_DATA_ROOT`:** Live Windows host cutover completed (`2026-12-06T20:09:02Z`) into external `SCREENER_DATA_ROOT = C:\Users\jamir\AppData\Local\my_site\data` (with `CacheRoot = C:\Users\jamir\AppData\Local\my_site\data\cache` in `%LOCALAPPDATA%\my_site\deploy.psd1`). Non-destructive `robocopy /E /COPY:DAT /DCOPY:T /XJ` migration (`deploy\migrate-data-root.ps1`) preserved all original files, UTC timestamps, and `pair_trading/supply/archive` history. Legacy `%LOCALAPPDATA%\my_site\perp-site` retired to `perp-site.retired-20261206T210722`; legacy standalone tasks `mysite-htf-refresh`, `mysite-perp-collector`, and `mysite-route-feeder` unregistered.
- **Windows Task Scheduler state (post-cutover):**
  - `Running`: `mysite-api` (FastAPI + integrated `FreshnessSupervisor`), `mysite-web` (`next start`, `build_id=Sj4zHjgGK262LY10SGGLu`), `mysite-pair-collector` (pointed at `C:\Users\jamir\Documents\my_site` and `<DataRoot>\cache`, heartbeat at `data\cache\pair_trading\_collector\heartbeat.json`).
  - `Ready`: `mysite-watch-api` (every 2 minutes, `LastTaskResult=0`), `mysite-pair-archive` (manual/daily `12:00`, pointed at `C:\Users\jamir\Documents\my_site` and `<DataRoot>\cache`), `mysite-collector` (defaults to paused `turned_off_manual` with `"due for fixing - choice by creator"`, cascading `mysite_route_feeder` to `turned_off_cascade`).
- **DPAPI Telegram & live `Agent-Probe`:** Owner configured `%LOCALAPPDATA%\my_site\telegram.dat` at `21:12:04`; `mysite-api` restarted at `21:14:14` (PID `2196`, `Telegram config: from key file`) and `probe_api_health` exited `0`. Both stopped-API (`api_health failed: reason=network_error`, exit `1`) and live-API (`api_health ok`, exit `0`) `Agent-Probe` checks passed. All `12/12` web routes plus `/api/health`, `/api/freshness/summary` (`supervisor_alive=true`, `pair_trading.retry_allowed=false`), `/api/system/status` (`zero leaked secrets/paths`), and `/api/pair-trading/collection` returned HTTP `200` on `100.112.66.11:3000` / `:8000`.
- **Verification numbers (directly observed in `harness/verification.json`):**
  - Post-cutover Gate 1 (18 targeted freshness, guard, deploy, watchdog & Pair Trading modules): **167 passed, 0 failed, 0 errors** (`62.49s`, exit `0` — eliminated all 3 pre-cutover live-cache teardown errors).
  - Gate 1b (`test_dag_propagation.py`, `test_atomic_concurrency.py`): **5 passed** (`2.95s`, exit `0`).
  - Frontend Vitest (`pnpm --filter web test`): **96 files / 909 tests passed** (`133.77s`, exit `0`, incl. `freshness-coverage-guard.test.ts` `4/4`).
  - TypeScript (`pnpm --filter web exec tsc --noEmit --incremental false`), islands (`1096` modules), and Next.js production build (`deploy\build-web.ps1`, `16` static pages + `/pairs/[a]/[b]`): **exit 0**.
  - Playwright E2E (`SCREENER_REFRESH_WORKER=0 COMPARISON_E2E=1 pnpm test:e2e`): **123 passed, 1 failed** broad (`e2e/chart-comparison.spec.ts:51:7` 15s timeout -> **1/1 passed** on isolated rerun) + **1 passed** (`daily-data-gap.spec.ts`), i.e., **124/124 passing**.
  - PowerShell AST across 19 `deploy/**/*.ps1` scripts: **`PS_PARSE_ERRORS=0`**; `validate-risk-artifacts.mjs`: **`warnings: [], failures: []`**; `CLAUDE.md`/`AGENTS.md` `ENTRY-SET`: **`ENTRY_SET_MATCH=True`**.
- **Known baseline residuals & pending post-cutover observations:**
  - Pre-cutover full backend `pytest api/ -q` (`6997 passed, 30 skipped, 13 deselected, 16 failed, 44 errors`) had **0 RFC-001..005 failures**: 44 teardown errors + 5 snapshot failures came from concurrent unstopped host collectors (eliminated post-cutover); 1 transient `test_route_source.py` ordering flake passed `1/1` isolated (`11.78s`); remaining outside-scope items are **9 pre-existing baseline failures** (`test_sources_finish_status`, `test_seed_perp` x2, `test_seed_e2e_equities` x4, `test_perp_label_scope`, `test_perp_local_guards`) plus **1 Windows `bash` PATH test** (`test_trends_step_propagates_the_fetcher_exit_code`).
  - Multi-week unattended sleep/wake soak, first scheduled live `08:00 Europe/Brussels` Telegram digest delivery, owner physical-phone Tailscale check, and GitHub PR push/CI/merge to `main` remain post-cutover follow-ups.

## Configurable direction system published and served-site verified (25-11-26)

- Owner requests real homepage integration, approves the existing UI and selects `complete_engine_then_publish`: explicit inputs/weights/Cycle influence, no invented installed model or automatic confirmation. D-34 records the narrow direction-label exception; Paper/Dusk branding is preserved.
- Source now implements cache-only closed-period observations, optional threshold suggestions, version-bound input confirmations/rejection/revocation, weighted lane rules, symmetric bounded Cycle context, revision-checked private append-only SQLite history and the integrated engraved instrument/configuration/review/history workflow.
- Thirteen deterministic backend cases pass after fixing a real write-lock issue by moving expensive source reads before the short SQLite transaction, not by increasing a deadline. The canonical-data smoke found an empty archived-window mask losing its columns; its dedicated regression now passes. The corrected real catalogue reads in1.194s without creating history:22/25 definitions have current observations; yearly SMA/RSI lack enough history and weekly BTC dominance is absent.
- Actual packaged-browser journey saved explicit configuration and four readings through real disposable routes. Perp imported two eligible independent model readings; withdrawal removed one without altering upper readings or adding a confirmation. A concurrent model save preserved the unsaved draft and the other view's saved rules. Revocation suppressed the current hand and retained the dated prior under its real version through a missing-source snapshot.
- Paper/Dusk matrix:32 scenarios across320/375/768/1440,7,344 painted text nodes, no measured text-contrast uncertainty/failure or page overflow. Six final prior-contract width/theme checks also pass. Two rendered boundary/planted-label cases pass; existing source boundary43 cases and the new exact direction allowance case passed. No all-repository suite, full accessibility, field performance or physical-phone certification claimed.
- No real model settings, owner readings/approvals or synthetic samples are installed. Private history defaults outside the checkout at `%LOCALAPPDATA%\my_site\direction\history.sqlite3`; the durable API launcher pins it. Canonical cache/collector paths, Perp history configuration and security are unchanged. Working build/API source/task actions are preserved under `%LOCALAPPDATA%\my_site\perp-site\before-direction-2026-11-25T07-24-12-367Z\`.
- Published source `72b155ff196a9a178af4731f12965579cd8c6557`, web tree `1edd956d48a4063f59ba148e72ce80e30597e25a`, build `WcbrG-9FUd04I41qKdNOb`, marker `dirty:false`; normal startup/build guards passed. API and web tasks Running, PIDs25644/26160, listeners only100.112.66.11:8000/3000. No push/merge or collector retargeting.
- Actual served browser proof: real direction/handover/history200,25 definitions/22 current observations, honest unconfigured cold start, empty private history, usable source/configuration editor without submitting, Paper/Dusk reload persistence, visibly finite owl motion and375px fit. Three served text checks80 nodes each had no measured failures/uncertainty. Existing live Perp still paints four panes at375px with Dusk retained. Console/page errors and HTTP write attempts0; no direction history file was created. Publication/browser/verification receipts and screenshots remain private in the backup folder above.


## justowling Paper/Dusk cutover published (24-11-26)

- Owner explicitly accepted both palettes and requested a persistent toggle and completion. Production source now implements the original owl, lowercase editorial wordmark, licensed local fonts, flash-safe Paper/Dusk selection, shared semantic roles and light analytical plots. Fictional direction readings remain outside the app; real model rules/confirmation contract are still separate prerequisites.
- Independent production candidate: 72 route/theme/width scenarios at320/375/768/1440,12,140 measured painted-text nodes, no measured ordinary-text failures or page overflow,12px/400 axis floor. Font/storage/reduced-motion/native owl lifecycle and forced-color paths were exercised. This is not full WCAG/CVD/physical-device or field-INP certification.
- Browser interaction gate passed42/45 initially, then all three affected journeys passed on the corrected packaged candidate. Both old Narrative375px overflow cases are resolved: absolute accessible descriptions now belong to their local table scrollport. Two isolated board reads reached the unchanged10s deadline in earlier runs; focused journeys passed, but no API retry/deadline change or attributed backend fix is claimed. Updated narrative units82, palette units4, and the earlier corrected motion/theme/history subset34 passed; no final all-repository suite rerun is claimed.
- Published at `http://100.112.66.11:3000` from local web-source commit `ac22490183dc1feeea3c6448ffee3746f484631f`, web tree `73fd4dd9d85c5c9c2dc76da22ae7350abe4b71fe`, build `vPjAiwMhmiZIzYFgsb0Hg`, marker `dirty:false`. Normal build/startup guards passed. Only web restarted; API PID20692 stayed unchanged and both listeners remain on the Tailscale address. No push/merge, collector/security change, data migration or real decision write.
- Actual served browser proof: lowercase brand/fonts, Paper/Dusk reload and client-navigation persistence, finite visible owl motion, keyboard focus, real four-pane Perp/3M interaction and375px fit. Served text checks30/252/248 had no measured failures; fonts/API responses200, no console/page errors or HTTP write attempts. Real registry count0; fictional instrument readings were not published.
- Fully loaded fixture interactions measured24–64ms with no bounded long tasks. Theme switching kept chart nodes/ranges and made no data requests. This is discrete headless Event Timing, not field INP or presented-frame certification. Prior working build/islands and private browser/publication receipts remain under `%LOCALAPPDATA%/my_site/perp-site/before-justowling-2026-11-24T17-21-58-168Z/`.


## Direction visual feedback and animation revision (23-11-26)

- Owner explicitly confirms the design image is visible, selects more illustrated/expressive styling and asks for cleaner signal visualization. They then ask where the animation is and require Sol only. This is actionable prototype feedback, not final design, model or publication approval.
- Revised local study uses a larger animated owl, deterministic drawn linework, a single broad Cycle pointer and separated labelled horizon markers. The compact signal ledger exposes exact values first; selected details retain reasons/dates. Play/Stop now sit above the drawing, rather than a replay button buried below the fold.
- An actual Canvas motion recording is supplied through the loopback preview's dedicated video player. It is not a still image or claimed AI-generated video; no further Grok/model delegation, provider acquisition, live model, application source/deployment, real history or security change.

## Direction instrument research and confirmed temporal hierarchy (22-11-26)

- Owner requests research, visible interactive drafts and a plan before building the homepage: engraved/drawing-like compass or barometer, smart/smooth motion, stronger contrast and branded owl animation. The main style reference is the third owner image, not photoreal brass or equal dashboard cards.
- Explicit clarification form confirms three temporal layers: broad **CYCLE → grouped HTF/MTF/LTF → distinct shortest-term PERP trigger**. Bullish Cycle supplies context to all horizons; exact strength/rules and horizon-to-Perp gates remain unapproved. Perp must not silently rewrite upper confirmed readings. This changes the old independent-lane draft assumptions; successor contract reconciliation is required, not a silent edit to the paused historical SPEC.
- Standalone fictional instrument and Grok 4.7-authored owl motion were actually exercised in-browser: pending hold/keep/accept, missing/conflict/stale, Perp eligibility isolation, keyboard, 375px overflow/actions and reduced motion. Primary Perp import leakage in the draft was corrected and the actual loopback-served page rechecked. Contrast pairs meet the prototype targets; mobile plate inscriptions/hand overlap/main-page density still require production/owner review, not a full accessibility certification.
- A running loopback-only preview URL is supplied for owner review; no inferred visual approval. No real model, backend history/contract, homepage source, production build or production service, provider or security setting changed. Production execution remains gated on owner design/rules/contract approval; real Perp registration stays empty.

## Perp completed; phone checks and local source commit closed (22-11-26)

- S1–S5 implementation and scoped approvals are complete; the actual private site is owner-confirmed working and the whole taskfolder is archived. The owner subsequently authorized local source commits: `8fde2ba3b9c06a62b6139baeddc40b8078f4d52e` commits the exact 89-file source scope. No push/PR/merge; unrelated root package/catalog changes and private evidence/data remain excluded.
- Actual owner phone forms report the Tailscale-on chart/control walkthrough passed, Tailscale-off addresses blocked, and the dedicated same-Wi-Fi LAN follow-up “all tests show good results”. Machine evidence corroborates listeners only on `100.112.66.11:3000/8000` and refused PC-side LAN/localhost probes. This closes the requested physical-phone/network gate by owner report, not automated phone control or proof of a new application-login/unauthorized-tailnet policy. No security settings changed.
- Backup/recovery, unread provider terms and future-server/CI gates remain operational follow-ups. Production registry remains empty. Owner now permits real-model follow-up but prioritizes direction-model UI research/inspiration/drafts before building; model rules and the paused framework implementation are not silently approved by that design request.
- After the source commit changed the tracked web-tree fingerprint, the existing web deployment was rebuilt from that exact tree: build `hOPelSsGQv5ECm5-7Ga-P`, marker `dirty:false`, startup guard current, served `/perp` HTTP 200 and web task Running. Prior working build retained outside the repo. Only web restarted; API, collectors, network/security and source paths unchanged. No direction-model UI/model code was built.

## Perp published on the existing private site (22-11-26)

- Initial publication build `OmZAoVO6XWxHNFaRQBxLW` passed compilation/type checks and was observed served at `http://100.112.66.11:3000/perp`, API `:8000`, from `C:/Users/jamir/Documents/my_site-perp-stance-s1`. Later source-commit/build provenance is recorded above and in the runbook; earlier publication metrics remain historical.
- Existing `mysite-api` / `mysite-web` task actions now use `%LOCALAPPDATA%/my_site/perp-site/start-api.ps1` and `start-web.ps1`. Both tasks run; triggers, principals and settings are unchanged. Global `deploy.psd1` stays canonical for collectors; real market/watchlist/layout/equities/narrative/history paths remain canonical. Original task actions/XML and canonical source/build remain available for rollback. No firewall, Funnel, collector or Git publication change.
- Actual-site browser proof passed: home link, four painted BTC panes, range change, ETH display-only, full 2,525-day ETH archive and All range. All seven Perp responses were 200; no page errors, failed requests or write attempts. Both real symbol APIs return 17 series. First live ETH request exposed the generic 10-second read deadline; series/marker reads now allow a bounded 30 seconds, while decision/control requests remain 10 seconds with explicit errors and no retries.
- All 46 production Perp prefixes and real-history absence were preserved; independent hourly snapshot appends retained. Registry remains empty, framework implementation PAUSED; no real confirmation/model/trigger was created. Publication is Tailscale-only, not public internet access. Subsequent owner-reported physical-phone/network acceptance and the newly authorized local source commit are recorded above; neither authorizes redistribution or broadens access.
- Publication/build/browser/preservation/rollback evidence: selected taskfolder `harness/site-activation/`. Deployment/rebuild details: `deploy/README.md`, “Current Perp publication”. Earlier S5 evidence below remains historical; the later direct publication request supersedes only its no-deployment permission boundary.

## Perp S5 APPROVED_OFFLINE_WITH_CONCERNS (22-11-26)

- Actual final owner form approved the applied D33 wording and source-only removal/finish reports with the disclosed concerns. D32 remains separately assigned. Source/browser label guards and the shared route inventory are implemented; all 43 source-guard and 10 rendered-label cases pass, including multiline-token and planted-new-page controls.
- Independent final gates: parent API 4,352 passed / 15 skipped / 5 deselected; removed copy 3,817 passed / 9 skipped / 5 deselected; web unit 664/648 passed; type/island build passed. Parent broad browser 106 passed / exactly two accepted Narrative375px failures; D18 separately passed. Copy broad 87 passed / 3 failed, its extra obsolete Screener assertion fixed and the actual affected case passed; no corrected full-copy rerun claimed.
- Removal is a source/governance cutover only in the authorized independent copy, not permission to delete retained data. Generic protected-root/link/history safety and privacy guards survive. Seeder refusal of unmarked active or damaged contained history precedes the sole disposable-root wipe. All 46 original canonical Perp prefixes are preserved, only 12 hourly snapshot appends per coin consistent with independent S1, all three real logs absent, parent HEAD/index unchanged; owned fixtures/listeners cleaned.
- At this S5 approval checkpoint, real models remained empty and no real producer/trigger, confirmation, P&L/backtest/versioning implementation, deployment, security/Scheduler change, parent commit or publication was authorized. S1/S2 were approved and S3–S5 approved offline with concerns. The later explicit private-site publication is recorded above; physical phone/network proof remains unverified, not claimed by publication.
- S5 evidence retained: exact owner approval, independent backend/web gates, rendered/source/planted-route guard proof and full source-removal rehearsal. Context audit six checks passed/two existing metadata/indexing failures; accepted package-driver diff and Narrative failures remain exceptions. Historical S4 source-price changes stay unattributed/preserved; no entire-repo cleanliness or global data-immutability claim.

## Perp S4 APPROVED_OFFLINE_WITH_CONCERNS (21-11-26)

- The authorized local S4 candidate adds `/perp`, navigation and a home card: four default panes (price, three-venue funding, Bybit/Binance open interest in BTC units, RV10), at most six panes, shared date-grid range/hover, one independent right-axis overlay, displayed-series markers and raw-unit provenance/no-data readouts. BTC has explicit local model decisions; ETH is display-only with no model actions.
- Owner selected superimposed independent axes and Ctrl/Cmd-wheel (plain wheel scrolls). Models/history/hand-over refresh canonically after successful or failed actions; confirmation is separate from approval. Unreadable history disables actions and confirmed claims without discarding charts or a successful models response.
- Final measured S4 gates (Main-reported): full API **4,307 passed / 15 skipped / 5 deselected (1855.20s)**; full web **664 passed in 71 files (68.63s)**; TypeScript exit 0; island build **1,083 modules (11.57s)** with no new accessibility warnings. Workbench browser **8 passed (209.65s)**; repeat on the same marked root **9 passed (243.68s)** comprising eight permanent cases and one temporary real-cache case.
- Broad `pnpm test:e2e`: main suite **96 passed / 2 failed (9.6m)**, exactly the accepted Narrative 375px baseline cases at `narrative.spec.ts:267` and `:376`, no new failures; dedicated D18 **1 passed (1.1m)**. Overall exit **1**, not an all-green suite. Regime 6, onchain 16 and all contrast routes including Perp passed.
- Actual cached-data desktop and 375px-width walkthroughs passed with the empty real registry, scratch-copied prices and a temporary absent log. Provider/refresh/price-write/HTTP-write attempt counts were all zero. Visible and plotted 2026-11-19 readings equalled stored Binance premium **-0.00039842** and Bybit OI **70659.387**. This is browser-width evidence, not a physical phone test. Owned read-only server was stopped.
- Owner form `s4_visual=approve_offline` accepted appearance, four defaults, one overlay, Ctrl/Cmd-wheel and bundle delta conditional on no new compatibility regression; the final broad gate matches the accepted baseline. Bundle bytes: loader **301 → 332**, emitted JS **1,037,545 → 1,052,536**, gzip **251,711 → 254,286**, CSS **12,757 → 13,406**.
- Gate exception is explicit: literal `git diff main` for package JSON is not empty because the pre-existing `test:e2e` command changed from `playwright test` to `node test-e2e.mjs` to preserve dedicated D18. Dependency/dev/optional/peer objects equal main; lockfiles, `.github/`, and private tracked/staged diffs are empty. Do not claim the literal package-JSON diff is empty.
- Final preservation/cleanup: all **46** original Perp file prefixes intact, no new Perp data file; only **12 hourly snapshot appends per coin**, matching the independent S1 schedule and latest successful sidecar. All three real logs stayed absent, both outside bait files unchanged, all owned temporary sources/roots/listeners removed.
- Other observations remain explicit in `harness/rfc004-s4/verification.json`: one models GET503 without a captured body/cause; two real source price hashes changed during concurrent activity, writer unattributed. No global source-price immutability claim and no concurrent changes reverted. The separate real-data probe's write/provider counters remain zero.
- The fixture uses real writers into disposable storage: sparse 730-day Perp history, 1,010 durable rows across BTC/ETH, two premium holes, isolated old OI points, stale/unavailable series and two pending synthetic models. Playwright explicitly overrides Perp root/log/model-module variables; containment, protected-root, link and unmarked-data guards precede the sole disposable-root wipe.
- S1/S2 and offline S3 acceptance remain unchanged. Phone/network testing is explicitly deferred until before live activation. The later S5 offline approval and actual evidence are recorded above. No real model/provider/history write, deployment, restart, Scheduler/firewall/ACL change or publication is authorized by this candidate.

## Perp S3 approved offline (20-11-26)

- Registry, local append-only confirmation history, pending/rejection replay, approved-only hand-over, strict decision routes and local-data guards are complete in the Perp candidate worktree. The owner approved the S3 hand-over status words and entry fields in the final checkpoint form. Production registry remains empty; S3 added no real model or `/perp` UI. Later S4/S5 offline approvals are recorded above.
- The owner selected manual damaged-history preservation and approval retained by model id across versions, then explicitly deferred the phone check. Actual cross-device positive/negative verification remains a pre-live-activation gate. This work made no live API restart/deployment, real confirmation, collector trigger, firewall/ACL or Scheduler change.
- Final proof: full API 4,287 passed / 11 skipped / 5 deselected; Perp isolation 458 passed / 5 skipped with both autouse setup counts 463; three late-added prefix-matrix cases separately passed. Web 648 tests, TypeScript and island build passed. Independent reviewers' registry-race and Unicode/torn-tail/privacy findings were fixed and cleared. Browser compatibility retained only the two accepted Narrative 375px failures after fixing the layout spec's hard-coded scratch root and passing its affected real-browser scenario. Actual loopback API and migration/replay walkthroughs passed.
- S3 acceptance retains explicit owner receipts and independent verification of registry/history/pending/hand-over behavior. All 46 original shared-store file prefixes were preserved through its final gates; two snapshot appends match the independent successful S1 scheduled run at 14:55 UTC. All three real confirmation paths stayed absent. Owned scratch stores and the misplaced browser corruption fixture were removed. At that checkpoint no commit, push, merge or deployment occurred.

## Perp S1/S2 acceptance (20-11-26)

- **S1 APPROVED; S2 APPROVED.** The user delegated both acceptance decisions to this session; independent `S1AcceptanceReview` and `S2AcceptanceReview` found no technical blockers. Scope is these two slices, not S3/S4/S5 or PR/merge readiness.
- S1 actual task targets the dedicated `my_site-perp-stance-s1-verify` checkout and shared cache. Read-only verification found 109 valid snapshots per coin, all completed daily closes from 15 through 19 November, and latest sidecar exit 0 with no problems or locks/guards. Four missed intraday hourly samples on 18 November caused no observed daily-close gap. Scratch-only guard recovery passed; no Scheduler change or real collection was performed in this acceptance review.
- S2 corrected backfill and daily sidecars show exit 0, no problems and released locks. Existing evidence records 4,169 API tests, 648 web tests, TypeScript/island build, Windows launcher and schedule guards passing. E2E retains exactly two explicitly owner-accepted Narrative 375px baseline failures. The owner already accepted S2 real-store coverage/date rules. Fresh guarded BTC/ETH production-route reads returned all 17 series, valid markers and invalid-query rejection without external calls, refreshes or cache writes.
- S1/S2 approval rests on the user-delegated acceptance decision and independent runtime/store verification, not schema validation alone. Source work remains uncommitted on `claude/perp-rfc002-s2`; later private-site publication and owner confirmation are recorded above. Redistribution terms remain unread/unaccepted; data stays local. No backup is established and the eventual server OS remains undecided; future Scheduler reliability is not guaranteed.

**Stamp: commit `dd4be554` (`claude/freshness-unified`, synced with `origin/main` PR `#253` `357e5e70` at `afb0cba0`), observed 2026-12-06 (UTC).** Nightly data-snapshot bot commits sit below it. Previous state (`3cd39e2`, 30-10-26; `4b3f70a`, 29-10-26) in `process/archive/current-state-archived_*.md`.

Staleness rule (master-planner.md): stale when the stamp is not an ancestor of HEAD or when more than 10 non-cache commits landed since it (`git log dd4be554..HEAD --oneline -- . ':(exclude)api/data/cache' | wc -l`). Nightly bot commits do not make it stale.

## Observed (30-10-26)

| Fact | Value | Command |
|---|---|---|
| Merged since #190's base | #190 (T221 docs, 11:20Z), #191 (W8c2 Reddit stream, 11:20Z), #192 (W8e PC worker, 29-10 23:28Z), #193 (W8f Discovery wiring, 00:02Z), #194 (W8e2 host guide) and #195 (W8e2 health line), 11:19Z, #197 (W8g Sources panel text, 11:37Z), #196 (SPEC x_pool wording, 11:37Z) | `gh pr list --state merged --json number,title,mergedAt` |
| Open PRs | #198 (draft, W8c2 fix round 3: false feed end, retention, page cap, gap report); the wiring-plan PR and this docs PR may be open when read. The owner merges all (D-28) | `gh pr list --state open` |
| Workflows | 7 files in `.github/workflows` (names as on 29-10-26) | `ls .github/workflows` |
| `ci.yml` on main | success on `3cd39e2` and `d390dc9`; `3f45921` and `ff8e4a8` show `cancelled` (superseded runs) | `gh run list --workflow ci.yml --branch main` |
| Scheduled attention refresh | latest `chore: attention refresh` commit 2026-10-29 (30-10 not yet seen when read) | `git log origin/main --grep='attention refresh'` |

## Tests (worker reports, not re-run here)

- #191 W8c2 report: attention + tooling_guards + scripts, 1595 passed, 1 skipped (Windows PC, 29-10-26); the later 270-test run was its own subset. #192 W8e report: 1218 passed, 40 failed on Windows, the same 40 router tests also fail with `api/main.py` at `origin/main` (worker-reported). Figures for #193-#197: UNVERIFIED (not read). Web vitest for #197: UNVERIFIED.

## PC findings (OBSERVED, owner's PC, 30-10-26)

- 13 tests under `api/tests/routers/test_discovery.py` and `analytics/attention` `test_universe_classes.py::test_discovery_end_to_end_on_fixture` fail on plain `origin/main` with "handler must not reach the network" (found by the planner's verifier). Cause UNVERIFIED.
- Known Windows failure `tooling_guards/test_cli_guard.py::test_nothing_outside_the_tool_references_the_cli` (path separators, INFERENCE).

## omp model fallback (OBSERVED from session transcripts)

On 2026-10-29 an opus EXECUTE worker hit an Anthropic usage limit mid-run; omp switched it through `retry.fallbackChains` (opus, then openai-codex gpt-6-astra for 37 requests, then gpt-6.1-sol) and the run died on that provider's usage limit. **Owner decision:** fallback stays allowed; the planner reads the model per run from the agent transcript and reports any switch; code written on a fallback model needs an extra independent review.

## Validator results (owner PC, CRLF checkout, run 2026-10-29)

validate-context-discovery: 54 failures, 11 warnings (CRLF and Windows path separators, INFERENCE); validate-all-context: `failures: []`. Re-run for this change in `process/general-plans/active/docs-catchup-omp_29-10-26/docs-catchup-2_EXEC-REPORT_30-10-26.md`.

## What runs

- Screener and equities; Baskets (P5); data integration tooling (P9); discovery and weighted signal (P10: W1-W3, W9, weights v2 #156, volume fallback #183); universe U1-U6 (`U5 UNVERIFIED`); D-27 exchange tokens IN.
- Trends T100a-T100c and fixes (#149-#184, board-2). W8 collector slices merged: W8a, W8b, W8c (#185), W8d1 (#173), W8d2 (#186), W8c2 stream (#191, fix round 3 open in #198), W8e PC worker (#192), W8f Discovery wiring (#193), W8e2 host guide and health line (#194, #195), W8g Sources text (#197). All `review`; nothing is wired to a live provider here.
- Trends stage 2 (D-30, branch `claude/trends-stage2`, draft PR, `review`): ambiguity list and term-bound approvals in the keyword file, selection rule and proposal in `probe_trends --report`, `keyword` in the daily run file, waking-up watch list on the Sources panel. Nine ambiguous unapproved coins (CC JST RAIN SKY GRAM LIT NIGHT M STABLE) stop being pulled after merge. Owner probe P-T1 (AC16) not run.
- Automatic coin onboarding T223 (D-31, branch `claude/coin-onboarding`, `review`): ledger, classifier, strict resolver overlays, proposals, read-only `/api/narrative/onboarding` and the New coins tab are implemented in `shadow`; owner probes P-O0, P-O1 and P-O2 are not run.
- Owner decisions 29/30-10-26 recorded in the W8c2 PLAN and SPEC (combined feeds, coverage per feed kind, no stream zeros, order `reddit_web` then `reddit_stream`, Q17 answered). Probe P-R7 passed on the owner's machine (owner-reported, not verified here).
- Docs and process: D-28 git flow; omp setup `process/context/omp-setup.md`; registry `process/MASTER-PLAN.md` and `process/MASTER-PLAN-board-2_29-10-26.md`; decisions D-22..D-28.

## Planner and worker spend

About 188 of the 200 USD ceiling (planner figures, 21-10-26). Spend after 21-10-26 is UNVERIFIED; costs of the rows since are `unmeasured`.

## Not run or unverified

- Live provider reachability; the owner's PC (deployed app, Task Scheduler, Tailscale); open owner probes from 13-10-26 (P-S1-1, P-S2-1, P-S8-1, P-S4-1, P-S5a-1, P-S5b-1, P-S6-1, P-S7-1, P-S9-2, P-S9-3, P-S11-2, BTC backfill): UNVERIFIED.
- Reddit and X access status; per-entry subreddit label on a combined Reddit feed (until the owner's probe); calibration checks 2027-01-18 and 2027-04-18 (future).
- Independent review: T117 no report found, UNVERIFIED. Every merged row since #145 is `review`; code written on a fallback model needs an extra review.

## Next actions

1. The owner reviews and merges open PRs (D-28), #198 first for W8c2.
2. Re-verify this state at the next planner session.
3. Owner probes above.

## Collector identity pool finish (08-11-26, branch `claude/b2-validate`, not merged)

All finish-plan slices through S-E2E-UI are committed (CODE DONE, fixture-proven, default off). `python -m api.tests.cycle.acceptance` C1-C14 passed on the owner's PC (08-11-26). Consolidated gate: 2927 passed, 2 skipped, one guard failure fixed in `fd90e69a`. NOT LIVE-READY: no live X/Reddit run, BG-1 FAIL until the firewall rule is applied, owner probes not run. Security re-read: no blocking finding; the `ordinary()` helper skips rate-limit and block classification (follow-up). Details: `process/general-plans/active/collector-identity-pool_02-11-26/collector-identity-pool-finish-final_REPORT_08-11-26.md`.
