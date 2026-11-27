---
name: plan:justowling-htf-cycle-score-independent
description: "Owner-selected free private-use independent HTF model; implementation and acceptance sequence"
date: 26-11-26
metadata:
  node_type: memory
  type: plan
  feature: cycle-regime
---

# Justowling independent HTF score — build plan

**Current mode:** S1–S4 PRIVATE PUBLICATION and the separately approved historical comparison extension COMPLETE. Actual private page, retained-data migration and first Scheduler-launched refresh verified; no owner direction rules or confirmations written by the agent.
**Readiness:** PASS for the selected independent implementation and exercised private operational surface. Not faithful BitcoinBottom approval, predictive-performance validation, public/commercial permission, or a guarantee of future scheduled firing/provider uptime.
**Owner decisions:** interactive `independent_free` and `reported_local_windows`, 2026-11-26. No BitcoinBottom owner contact; no paid feeds, signup, local full node or public/commercial deployment.
**Historical comparison decision:** user selected `fixed_core13` after the reported gap was traced to OFR and ETF completeness. A separately colored fixed13 benchmark and retained BTC price were authorized; the primary score and genuine source gaps were not changed.

## Selected contracts

- Executable calculation spec: `justowling-htf-cycle-score_SPEC_26-11-26.md`.
- Primary source evidence, date/unit/schema/version samples, license boundaries and owner choice: `justowling-htf-sources_REF_26-11-26.md`.
- Original faithful BitcoinBottom program remains **BLOCKED**, not repurposed into an approximation. Its undisclosed formulas/model revision are not prerequisites for this separately named model.
- D-1: one noncommercial personal-use tracker on the home PC, Tailscale-only. The old plan's public-commercial product assumption is withdrawn. Privacy alone is not a license for commercially directed use; CC BY-NC remains a purpose restriction.
- D-34: one optional numeric HTF candidate, daily date and component lags visible; no default direction model, thresholds, readings, automatic confirmation or new Perp behavior.

## Problem, decision, check

**Problem:** the earlier plan created unnecessary blockers (public-commercial redistribution, mandatory node/indexer, a backtest required before its own scorer could exist), and left substantial formula details unresolved. It also silently replaced the sixteen-concept inventory with nine inputs and arbitrary family weights.

**Decision:** use Coin Metrics daily price fixings, Bitview's hosted CC BY 4.0 computed chain metrics, OFR's public aggregate stress index, and a declared ETF net-flow price proxy. Preserve all sixteen concepts and the published relative weights, with every independent definition/substitution named. Freeze the formulas in the SPEC rather than infer BitcoinBottom's hidden curves or train a probability on a handful of lows.

**Check:** actual source identities/history and the owner-selected ETF proxy contract are evidenced in the REF. Historical coverage, corrections, 150d cohort/oracle prices, NC purpose and legacy-price qualifications remain visible. No missing input becomes zero; no result is called calibrated or point-in-time merely because a historical replay was run.

## Blocker disposition

| Previous blocker | Resolution / honest boundary |
|---|---|
| Need public-commercial data redistribution licenses | Incorrect product assumption. D-1 is personal-use/Tailscale-only; use documented private/noncommercial permissions and no public data commits. Reopen review only if purpose/audience changes. |
| Need BitcoinBottom executable formulas/version | Not needed for the owner-selected independent model. Original faithful integration remains blocked separately; no equivalence claim. |
| Need a Bitcoin full node/custom UTXO indexer | Hosted Bitview already exposes the needed computed metrics and their versions/definitions. No new node, disk purchase or Linux/WSL deployment required. |
| 155d data unavailable | Owner explicitly selected Bitview's 150d LTH cohort, visibly named and version-bound. Not silently relabelled 155d. |
| Mining-cost fitted constant absent | Use a separately named difficulty/revenue-pressure rank. A positive multiplicative constant cancels from a rank; no invented USD cost or profitability claim. |
| Capital-inflow denominator unclear | Explicit positive-realized-cap-change normalization, visibly called a proxy rather than external cash inflow. |
| ETF cost-basis/data contract unclear | Owner-approved reported/revisable aggregate and positive-flow-price proxy, not actual investor cost basis or certified fund completeness. Actual no-key flow history/schema/unit identity verified; twelve historical gaps remain unavailable. Complete recent-window normalization replaces sparse historic percentile windows by explicit owner choice. |
| NFCI/FRED retention/rights unresolved | Owner chose OFR FSI, independently named, with documented two-business-day lag and revision handling. No FRED calls/storage in this feature. |
| Incomplete normalizer/seeds/windows/missingness/calibration | SPEC pins ranks for the long-history factors, explicit local ETF transforms, ties, complete windows, all-applicable-input requirement, EMA seed, closed periods and ETF applicability. No sigmoid or trained probability. |
| Full PIT/multiple-cycle complete backtest unavailable | No claim of such evidence. Revised-history descriptive assessment and forward snapshot retention are separate release checks; ETFs did not exist in older cycles. Do not gate creating the scorer on a backtest that needs it. |
| Public endpoint or raw source publication | Out of scope. Keep existing listeners/access and canonical collectors unchanged; new data outside Git. |

## Build sequence and phase completion rules

A phase is NOT complete until its listed acceptance evidence exists. Owner subsequently authorized implementation. They explicitly rejected detailed data on the homepage and rejected the name “Cycle”: use **Bitcoin Context**, route `/bitcoin-context`, subtitle **HTF evidence**. The existing homepage instrument stays clean; only one optional HTF source and a detail link are added. No production restart/task activation, source-data publication, installed rules or owner confirmations follow from build approval.

### S1 — Provider bindings and private retained store

**Ownership:** new adapters/store under `api/data/`, bounded acquisition/backfill command under `api/scripts/`, focused tests, and `api/pyproject.toml`/`api/uv.lock` solely to add pinned Apache-2.0 `exchange_calendars==4.13.3`. Proposed new filenames: `coinmetrics_adapter.py`, `bitview_adapter.py`, `ofr_adapter.py`, `htf_etf_adapter.py`, `htf_store.py`, `refresh_htf.py`. Reuse matching existing provider/store patterns if present; no unrelated dependency upgrades or LSE calendar changes.

1. Read current adapter/store/testing conventions and public-symbol references before editing. Use LSP when a server is available; this research's Python LSP request reported no server, so a future unavailable-server case must use scoped code/AST/reference inspection rather than pretend references were checked. No existing callsite is presumed unchanged across sessions.
2. Validate endpoint/field/date/type contracts against the recorded samples. Individual Bitview responses bind to requested IDs; do not rely on undocumented bulk ordering. ETF string decoding/unit/aggregate identity must have source evidence, not a guessed parser.
3. Keep raw snapshots and metadata content-addressed in an explicit private root outside the checkout, following the existing private direction-store location convention. Materialized observations/history update atomically with a generation identifier; preserve prior as-received snapshots and never mutate direction/Perp confirmation logs.
4. Bounded, resumable backfill; complete-period validation; strictly typed null/missing/delayed/invalid states; documented provider budgets. Stop on throttling, no network identity/key/host rotation and no new generic retry system.
5. Collection is a separate command; never on direction catalogue/API reads. Existing OHLCV, FRED, Farside, narrative and Perp stores/collectors remain untouched. Do not commit source data or private paths/keys.

**Acceptance:** deterministic source/store tests cover real consumer-visible boundaries, current-day exclusion, UTC mapping, cumulative differences, version incompatibility, malformed/partial data and atomic failure preservation. A small real manual source smoke is recorded separately from offline tests. No live provider calls from test suites. Actual recurring task activation requires its own provider/operational approval.

### S2 — Pure score and descriptive replay

**Ownership:** feature-local pure scorer/series builder under `api/analytics/`, focused behavioral tests, descriptive assessment command/report.

1. Implement the exact SPEC's sixteen concepts/weights, ranks, calendar rules, model hash and metadata. No approximation hidden behind original indicator names; no probability or action labels.
2. Reuse the existing Python RSI path after verifying its pinned Wilder semantics. Do not change unrelated technical indicators or frontend calculations.
3. Require all applicable components; structural ETF non-applicability is a separate history profile, not an outage workaround. Preserve each actual measurement date, lag, reason and expected/available weight.
4. Emit one atomic score/evidence generation; no owner reading/model installation. Describe historical availability before evaluating outcomes; no synthetic missing-history fill or claim of full sixteen-factor evidence before ETFs existed.
5. Retrospective parameter choices are labelled retrospective; no training/weight tuning against the same lows used to display results. Historical source revisions and the qualified legacy price seed stay disclosed.

**Acceptance:** focused tests exercise rank ties/extremes, no look-ahead, scale invariance, exact windows/seeds, week/month/halving/ATH boundaries, missingness/profiles, ETF signed/zero flow and macro-release lags. Independent deterministic spot calculations agree. Availability/revised-history report is descriptive and reproducible; no trading-performance approval criterion or calibrated-probability claim.

### S3 — Bitcoin Context detail page and one optional HTF direction source

**Existing touchpoints observed:** `api/analytics/direction_sources.py`, `api/tests/test_direction.py`; `web/components/direction/{DirectionWorkbench,DirectionConfigEditor}.tsx`, existing navigation and page styles. New read-only API/page expose full evidence separately at `/bitcoin-context`. Rediscover exact web/API helpers/tests before editing; do not replace the accepted direction UI or dial.

1. Add exactly one cache-only candidate, stable ID `justowling_htf_bottom_evidence`, eligible lanes `['htf']`, numeric unit `score`. The existing generic 1d→LTF mapping is unchanged; do not use its generic daily staleness/lanes blindly for this source.
2. Bind spec hash, provider metadata/versions and evidence-generation digest into source version/token. New dated/corrected evidence and method changes must invalidate stale confirmations using the existing D34 path, without altering prior immutable history.
3. Dedicated Bitcoin Context page shows the score/history, sixteen explanatory factors, data dates/lags, missingness, source attribution and qualification detail. Homepage shows no sixteen-factor breakdown. One optional HTF catalogue source can link to the page. Preserve 150d LTH, oracle valuation, OFR substitution and ETF-proxy labels; components are not sixteen confirmations.
4. Preserve Paper/Dusk, high-contrast existing tables and owl/dial motion/reduced-motion behavior. No new direction-dial design or unrelated palette change.
5. No configuration, optional suggestion thresholds, confirmations, Cycle assignment or installed market model is created automatically. The user later chooses whether/how to add this source and confirms a reading.

**Acceptance:** backend direction behavioral tests prove HTF-only semantics, stale/missing states, token invalidation and empty cold-start config/history; targeted web tests and an actual browser walkthrough verify detail-page dates/proxies/history gaps, catalogue selection/link, keyboard interaction and 375px/desktop Paper/Dusk fit. Perp and generic cadence behavior remain unchanged. Run narrow tests once after integration; no routine repo-wide audits.

### S4 — Private operational acceptance; deployment only when authorized

After S1–S3 evidence is green, review exact provider use/attribution, selected private storage path, manual refresh and date/lag/failure behavior. If separately authorized, use the existing durable home-PC launch/build workflow; preserve old build/source/task actions for rollback. Do not broaden listener addresses, firewall/Tailscale policy or enable public access. Register a new recurring collection task only with its exact command, schedule, path and permission recorded.

**Acceptance:** real current provider data (or explicit unavailable/stale state), no fabricated installed readings, visible private-site source with correct provenance, no production owner confirmation performed by the agent, narrow actual served-page proof and updated runbook/docs. Operational activation remains separately authorized; the present build may exercise real retained research data in disposable private storage without activating production.

## Proportional verification commands

- Source/scoring tests: focused pytest files introduced by S1/S2 using existing `api/tests` conventions; discover exact commands from the tests router at build time.
- Existing direction behavior: `uv run pytest tests/test_direction.py` from `api/`.
- Targeted web tests: existing `pnpm test` (vitest) with affected test paths; typecheck only if contracts/types change; actual browser proof for the changed surface.
- Planning research: public bounded source observations and independent source/math review; no product test suite or full build is applicable before code changes.
- Final docs must list only actually executed checks and limits. The earlier plan-inventory script's Windows separator defect is not an application blocker and must not be used as a false validation pass.

## Planning-stage verification record (historical)

- Verified actual site scope from D-1/north-star/current-state; no public-commercial assumption remains.
- Owner selected independent free source/methodology contract through the interactive form.
- CM full-history feasibility query returned 5,975 valid daily fixings (2010-07-18–2026-11-25), no gaps/duplicates/next page. Ten Bitview series each returned the same daily range; recent 1,855-day lookbacks have no null/nonfinite values, and cumulative series have no negative steps. Early MVRV/Reserve Risk/Puell nulls are preserved, not filled.
- Independent source/math reviews completed; substantive clock, gap, rank, peak and version ambiguities were fixed. Throwaway 34-assertion arithmetic proof, actual installed RSI segmentation probe, and OFR/calendar-window smoke passed. These are research proofs, not product test/build results or predictive validation. Full details are in the source REF.
- ETF gate resolved: no-key 200, 709 unique reported sessions/721 expected, twelve retained historical holes, complete last 136 sessions. Source scalar BTC units reconcile with cumulative changes; paid fund-level route refused and not bypassed. Owner selected qualified reported/local-window proxies. Actual recent-window smoke and 11 additional transform-boundary assertions passed; no full aggregate or installed reading claimed.
- At that planning checkpoint, no application code, provider configuration, scheduled task, existing cache, private decision/history store, production build or deployment had changed. The implementation record below supersedes that checkpoint for source-code status only.

**Next:** use the published Bitcoin Context page; optionally choose an HTF mapping and explicitly confirm a reading in the direction rulebook. No default mapping/confirmation is supplied by this implementation. Registered daily/logon collection uses the exact separately authorized settings below; monitor dated freshness and explicit failure states rather than assuming continuous PC/provider availability.

## Final build-readiness verdict

**PASS FOR BUILD, scoped to the independent contract selected by the owner.** No unpublished BitcoinBottom formula, paid account, local node/indexer, missing source choice or undefined calculation remains a prerequisite for starting implementation.

| Gate | Evidence / disposition |
|---|---|
| Source identity/use/history | CM no-key history verified; Bitview definitions/versions and full selected history checked; OFR official index/calendar behavior checked; BGeometrics free BTC aggregate/history and its limitations verified. Owner explicitly chose the qualified proxy and local ETF windows. PASS for this private/noncommercial scope, not legal certification or public redistribution. |
| Calculation design | Every retained concept, weight, window, rank/local transform, missingness, clock, profile and token rule specified. Independent Sol reviews fixed substantive findings, then returned scoped PASS FOR BUILD. |
| Research smoke | Arithmetic boundaries, actual installed RSI segment behavior, OFR/calendar data windows, recent complete ETF windows and additional ETF boundary cases exercised. No product tests, full scorer/backtest or return validation claimed. |
| Handoff structure | `validate-umbrella-state.mjs` on the faithful-track handoff returned no warnings/failures after pointing it at the independent plan; source and execution targets are distinct. No broken Windows plan-inventory pass is claimed. |

Planning-revision calculation-document SHA-256: `1316a5773f0b1831d46174608681025652fb50c119afa9c8e375c353ea5d989c`. This historical audit fingerprint is not the current amended file hash or runtime method hash. The implementation binds the canonical executable formula/config/source manifest and meaningful dated evidence into the existing semantic version/token contract.

**Known limitations retained, not disguised as resolved facts:** twelve missing historical ETF sessions; reported/revisable, non-certified ETF aggregate; 150d/oracle-valued Bitview metrics and qualified pre-2015 price provenance; CM noncommercial-purpose restriction; vendor revisions/outages and incomplete historical vintages; unvalidated predictive performance. Missing required data makes the aggregate visibly unavailable; it is never imputed, zero-filled or reweighted into a result.

These limitations are understood in the selected independent method. Implementation tests and scoped code reviews are now complete as recorded below; provider/collector activation approval, owner configuration/confirmation and deployment remain separate actions, not unknown research prerequisites.

## Approved execution contract / placement amendment

- Owner instruction: “okay, you can start building”; subsequent placement corrections supersede the old homepage-detail plan. Public-facing name **Bitcoin Context**, route `/bitcoin-context`; no new “Cycle” page/name. Existing Cycle lane terminology is unchanged.
- Shared interchange: `api/models/htf.py` defines compatible per-series ISO-day values/issues/first-seen/metadata, one finalized dataset, typed component/evidence results. S1 owns adapters/store/refresh and the calendar dependency; S2 owns pure `api/analytics/htf_evidence.py`, behavioral scorer tests and offline assessment. Integration owner owns router/direction/UI and final verification.
- S2 interface: `score_dataset(dataset, *, data_day=None, cut=None, basis='first_seen') -> HtfEvidence`; `score_history(dataset, start_day, end_day, *, basis='modeled_lag') -> list[HtfEvidence]`. Pure calculations; no HTTP/store writes. Store interface: `load_dataset(root=None)`, `read_evidence(root=None)`, `read_history(root=None)` and atomic `publish_generation(dataset, evidence, history, raw_snapshots=(), root=None)`; no read creates files.
- Gate commands after integration: focused new HTF pytest files plus `api/tests/test_direction.py`; affected rendered frontend tests; TypeScript; actual disposable read-only API/browser journey at desktop/375px Paper/Dusk and keyboard/reduced-motion. No provider network in tests, no production root/config/confirmations, no broad unrelated suite.
- Source/mathematical planning verdicts and their fixed findings above are retained. Additional implementation reviews completed with scoped PASS as recorded below; neither a document fingerprint nor a code review alone establishes installed-model or predictive-performance readiness.

The following implementation record describes the **pre-activation local build checkpoint**. Its “not activated” statements were correct then and are superseded only by the separately authorized S4 publication record at the end.

## Implementation and verification record — 2026-11-26

### Delivered scope

- **S1:** bounded Coin Metrics/Bitview/OFR/ETF adapters and response transport; typed dataset; private content-addressed objects, atomic generation/CAS publication, provenance/first-seen preservation; completed-acquisition checkpoint and no-network resume. Files: `api/models/htf.py`, `api/data/{htf_transport,coinmetrics_adapter,bitview_adapter,ofr_adapter,htf_etf_adapter,htf_store,htf_checkpoint}.py`, `api/scripts/refresh_htf.py`. Pinned calendar installed through `api/pyproject.toml`/`api/uv.lock`; unrelated packages/collectors were not upgraded or retargeted.
- **S2:** sixteen-factor pure scorer with the declared clocks/windows/profiles, explicit unavailability, meaningful semantic identity and revised-history descriptive assessment. Files: `api/analytics/htf_evidence.py`, `api/scripts/assess_htf.py`. No tuning against outcomes, inferred hidden source curves, imputation or calibrated probability.
- **S3:** cache-only `api/analytics/htf_view.py`, `api/routers/bitcoin_context.py`, router registration and one HTF-only direction candidate. Separate `web/app/bitcoin-context/page.tsx` / `web/components/bitcoin-context/`, typed API client, navigation and compact direction links/observation formatting. Full ledger/history/provenance remain off the homepage. Paper/Dusk and existing owl/dial preserved; no default rules, automatic readings or confirmation.
- Regression coverage: `api/tests/test_htf_{sources,store,evidence}.py`, isolated existing `api/tests/test_direction.py`, and `web/components/bitcoin-context/__tests__/BitcoinContext.test.tsx`. Operations/limits: `api/scripts/BOOTSTRAP.md` §13 and the feature `_GUIDE.md`.
- Amended SPEC audit SHA-256: `f7f2c02e20a1f4b0b70f6eb35c3c33e7c322e7b71b96436967c1f912cbecca37`. Placement, installed dependency and execution annotations were updated; mathematical definitions were not replaced. Runtime identity is the canonical executable manifest, not this Markdown hash.

### Exercised checks

| Check | Observed result |
|---|---|
| Focused backend/direction: `uv run --project api --frozen pytest api/tests/test_htf_sources.py api/tests/test_htf_store.py api/tests/test_htf_evidence.py api/tests/test_direction.py -q` | **58 passed**, 241.17s; two existing dependency deprecation warnings. |
| Final targeted semantic identity / real direction binding / unknown pending-file preservation follow-up | **3 passed**, 25.98s. Two repeat cases from the prior run, one additional case; not 61 unique tests. |
| `pnpm exec vitest run components/bitcoin-context/__tests__/BitcoinContext.test.tsx` from `web/` | **3 passed** after the measurement-date fix. |
| `pnpm exec tsc --noEmit --incremental false` from `web/` | Exit 0, including after final source-observation display rounding. |
| Real-source disposable smoke | Retained decoded research responses plus two fresh bounded Bitview metadata reads; exact date/finality checks, all sixteen current factors, independent ETF scalar checks, private store roundtrip. No new ETF query or owner reading. |
| Offline refresh / completed-acquisition resume | Actual retained-source CLI refresh completed in 16.92s; resume published the checkpoint without provider calls/budget reset. Semantic identity remained exactly equal after the record-cache optimization. |
| Full revised-history assessment | **5,975 daily cuts**, 2010-07-18–2026-11-25. Availability reported before descriptive outcome summaries; profiles kept separate. |
| Latest actual Next/FastAPI browser surface | Paper/Dusk × 1440px/375px: **470 painted text nodes each**, no measured contrast failures, text below 12px, or page overflow. Both technical dates, history gaps, local table scroll and keyboard interactions checked. Homepage had no ledger; actual source observation displayed rounded while retaining raw precision. HTF selection worked and Cycle excluded the source. |
| Mutation boundary in the browser | Zero HTTP writes, page errors or external browser requests. Unsaved editor closed; configuration remained null, inputs empty, private direction DB absent. |

An initial focused backend run hit its 600s deadline; it is **not** recorded as a pass. Profiling isolated repeated OFR calendar/Pandas conversion (87.189s of a 126.314s offline run). Cached calendar indexing/missingness, reusable numerical buffers and sorted semantic-value records removed that redundant work without changing the method; subsequent checks above passed. One browser selector timed out because a native label included option text; DOM inspection corrected the automation selector and the remaining actual journey passed. A preview startup readiness timeout and unsuccessful debug attach are not counted as successful checks or claimed product fixes.

### Independent implementation findings

Sol 6.1 mathematical review found two P2 issues: ETF price incorrectly depended on the flow's 136-session window rather than its own 126, and the technical component hid its monthly measurement end. Both were fixed with behavioral regression coverage. It returned scoped PASS, including the final semantic-record optimization. Sol 6.1 store review found a P1 `Path.absolute()`/`..` containment bypass; normalized containment plus original/normalized link inspection and a regression fixed it. Store/checkpoint review returned scoped PASS. Reviewers did not independently rerun the main agent's tests.

### Availability, activation and handoff

| Historical profile | Expected daily cuts | Valid cuts | First valid | Last valid |
|---|---:|---:|---|---|
| Pre-ETF fourteen factors | 4,925 | 2,481 | 2015-05-17 | 2022-03-01 |
| Full sixteen factors | 1,050 | **8** | 2026-11-18 | 2026-11-25 |

Warmups, strict OFR reference/peak completeness and the retained ETF holes account for unavailable cuts. Eight full-profile days cannot establish predictive performance. Do not relax windows, pool profiles, zero-fill or claim complete historical cycles to improve this table. The private full assessment includes the descriptive paths and caveats; no raw provider dataset, market paths or owner data were added to Git.

Private disposable proof is retained under `%TEMP%/justowling-bitcoin-context-build-lzgzaw/` (`assessment.json`, browser receipts/screenshots and the test-only HTF generation). It is not the production root and may be removed by OS temp cleanup. Throwaway scripts/source copy and owned preview services are removed/stopped at closeout; no production service is restarted.

**Not exercised/activated:** full fresh live collector acquisition, production deploy/build/restart, recurring task, physical phone/network acceptance, full-repository suites, comprehensive accessibility certification or predictive validation. No commit, push, merge, provider account/payment or permission change was performed. The original faithful track remains blocked/non-selected.

**S4 only after separate operational authorization:** review provider terms/purpose and exact private root, run the bounded current acquisition, deploy through the existing home-PC workflow, then verify the actual private served page. Any recurring task needs its exact command/path/schedule authorized. Direction mapping/thresholds and dated reading confirmation remain the owner's explicit choices; this build intentionally leaves them empty.

## S4 private operational acceptance — 2026-11-26

**Owner authority:** after “go to next step”, an interactive form explicitly selected **`deploy_and_daily`** for the existing Tailscale URL, private `%LOCALAPPDATA%/my_site/htf` root, current-user daily 12:30 UTC + logon/missed-run catch-up, no elevation/wake/retries, and no direction rules/confirmation. No accounts, payment or public exposure.

**PASS for the exercised private scope:** actual full four-provider acquisition returned `ok/full-16`, all sixteen current factors, crypto day 2026-11-25 and 5,975 retained historical cuts. The independently qualified method and eight-valid-day full-profile history limitation remain unchanged; no performance/calibration approval. All data/raw snapshots/budgets stay outside Git.

Source committed locally as `3b8e44e89894f97d4c00f4baa3bd41bdbb2a9b07`; no push or merge. Production island + Next build passed after restoring missing generated dependency links with the existing frozen offline lock (the initial missing-Vite failure is not a pass). Web tree `552dcdca41e9c8f508f0d491a291238ab82de6f4`, build `UUqvrA0BVjAWx1RX3wpor`, clean marker; normal startup guards and served-build smoke passed.

Actual API and `/bitcoin-context` passed on `http://100.112.66.11:8000` / `:3000`; both listeners verified Tailscale-only. Paper/Dusk ×1440/375 had zero measured contrast/size/overflow failures over 470 painted text nodes each. Actual optional source showed its rounded observation, selected only for HTF and was excluded from Cycle. No homepage ledger. Unsaved editor closed without writes: config/inputs and the exact private direction DB hash stayed unchanged. Existing Perp rendered four panes/eight canvases with old stale funding/OI honestly labelled; its stores/collectors/models were not changed. Zero browser HTTP writes/page errors/external requests. One incorrect automation button selector was corrected to the actual disclosure, not “fixed” by changing the product.

`mysite-htf-refresh` was registered with the approved exact action/root/user, offset-aware 12:30 UTC daily boundary, logon trigger, StartWhenAvailable, `IgnoreNew`, 30-minute limit and no wake/retries. Its **actual manually initiated Scheduler firing returned 0**; a real bounded tail acquisition kept the same semantic identity and retained the already-budgeted ETF series. Windows reported next run 2026-11-27 12:30:30 UTC. Future timed/logon firing and physical phone/network drills were not observed/rerun; the PC must be on with the interactive user logged in. No other task actions/principals/security/listener policy were changed.

**Receipt and rollback:** `deploy/README.md` → Bitcoin Context private publication documents exact command, UTC-equivalent exported boundary, logs, durable data/budget paths and safe source/build-aligned rollback. Private `%LOCALAPPDATA%/my_site/perp-site/before-bitcoin-context-2026-11-26T19-36-12-094Z/` retains prior build/islands, launchers/task actions/XML, matching previous source archive and actual publication/browser receipt/screenshots. Do not overwrite unrelated source edits or owner histories or reset the provider budget. Source/build archive alone is not a runnable Git/dependency installation.

Runbook launcher/parse/dry-run checks, real full/tail collector runs, actual Scheduler result and published browser proof are the S4 evidence. The earlier narrow product suites were not rerun solely for deployment; no broad audit, new unrelated test suite, Perp market-model installation, owner confirmation, account/payment or data publication was performed. Original faithful BitcoinBottom gates remain blocked/non-selected.

## Historical comparison acceptance — 2026-11-27

**Delivered:** `api/analytics/htf_comparison.py` builds a fixed Core13 research profile (7.71 weight; OFR/ETF exclusions consistent for all dates) from the existing normalized components, never primary-denominator contributions. All thirteen remain required. It independently retains valid same-day CM fixings, reports missing-factor IDs, binds its method separately, and rejects incompatible truncated-prefix merges. Original primary scorer/manifest and Direction definitions were not edited.

`htf_store.py` publishes a separately hashed comparison artifact in the same generation and validates bounded dates/values/metadata. `refresh_htf.py` forces one full-origin retained replay when the comparison is absent or its method changes; normal compatible updates replace the revised tail. `htf_view.py` is cache-only. The chart has independent score/USD axes, log/linear price scale, whole-history fixed13 overlay, profile/dash/color distinctions, synchronized UTC pointer/keyboard inspection and explicit warmup/revised-history/trade-timing caveats. Core13 never becomes a Direction source.

**Real-data proof:** full offline materialization retained all **5,975 primary points exactly unchanged**, along with current primary method/semantic identity and collection time. The comparison has **4,211 valid days**, 2015-05-17–2026-11-25; 2015-05-16 remains warmup, and the primary-unavailable 2022-03-02 has valid Core13 with actual price. Every plotted price equals its retained source fixing; an independent current weighted calculation agreed. A subsequent compatible one-day offline refresh succeeded without network calls. No missing OFR/ETF value was fabricated or recovered by this operation.

**Executed checks:** focused comparison/store/evidence/direction pytest: **80 passed**, 280.90s, two existing dependency warnings. Initial chart suite: seven passed/four locale-specific currency assertions failed; incidental wording checks were removed rather than forcing US formatting. Four affected behavioral cases reran successfully; TypeScript exited 0. Production builds passed, including the final mobile-axis fix. No full-repository suite, new physical-phone check, predictive calibration or causal trade simulation.

**Actual surface:** Paper/Dusk ×1440/375px, Dutch-Belgian locale, reduced motion. Each final scenario checked 550 painted text nodes with no measured contrast/undersize/page-overflow failures. Actual date selection showed a missing primary value beside valid fixed13 and exact source price; next-day keyboard, range reset, series visibility and price-only scale changes passed. A real mobile screenshot exposed wrapped USD ticks; final compact, explicitly USD-labelled ticks were verified to fit one line. Zero browser writes/page errors/external requests. These measurements are not comprehensive accessibility certification.

**Preservation:** existing owner configuration, version, revision, source version/token and exact direction database hash all remained unchanged; the comparison is absent from the catalogue. The HTF task was paused for migration and returned to Ready/enabled with its original action/user/12:30 UTC + logon policy; no new provider attempt, other collector, task principal, budget, public listener or permission changed. Future timed firing was not claimed.

Sol-only editing workers stopped before their final handoff; the main agent reviewed/finished their saved files, fixed the required-factor diagnostics/price validity and completed the checks above. No independent reviewer rerun or failed-worker approval is claimed. Missing-data recovery was separately investigated through linked official JSON/revision and archived CSV/ETF responses; **no qualifying missing values recovered, not proved impossible**. Full details and exact limits are in the source REF.

**Published:** source feature `008e8564ced3c8dc39248f89acf655ffd41e9528`, final UI fix `c0e26dd0eb46dee55d994a93c6e6b0bf67d49c69`; web tree `6da056fb53291e4bbd6916e2fd3a8c157bcb1b8a`, build `abFR56QwuaFrCiXU1v35F`, clean marker. Private rollback/data/browser receipts under `%LOCALAPPDATA%/my_site/perp-site/before-bitcoin-history-2026-11-27T05-35-46-907Z/`; operational detail in `deploy/README.md` and bootstrap §13. Browser closed; no throwaway script or preview service left running. Source/docs only committed locally; no push, raw-data publication, model rule/reading installation, account or payment.

## Logarithmic price-axis correction and deeper recovery — 2026-11-27

**Problem:** the owner's incorrect-log-price report was accepted as the reproduction. The plot used log-span-relative padding, which excessively expanded the USD domain over the retained sixteen-year span. Flex-distributed text labels also did not share the plotted coordinate positions; the score labels had the same geometric defect. The latest retained daily fixing agreed with the official Coin Metrics observation; no replacement price feed was justified.

**Correction:** reuse the existing `d3-scale` runtime, one USD scale for line/cursor/ticks, multiplicative price-domain padding in log mode, standard significant logarithmic tick labels and coordinate-positioned labels on both axes. Finite positive prices and unavailable gaps remain unchanged. Only development type declarations were added; the existing runtime dependency was reused.

**Final exercised proof:** all **12 focused chart tests passed**, including a consumer-visible raw-USD label/price-coordinate regression in both modes; TypeScript exited 0. Island/Next production builds passed. The actual served final build passed **16 geometric scenarios**: Paper/Dusk ×1440/375px ×all retained/one year ×log/linear, Dutch-Belgian locale. Label errors were below 0.02px, price cursor error below 0.001px and score-label error zero against independently calculated source-price coordinates. Scale switching changed the price paths but not score paths. Four surface checks each covered 555 painted text nodes with zero measured contrast/undersize/overflow failures; actual desktop/mobile screenshots were inspected.

**Recovery:** zero qualifying missing observations recovered. Additional official OFR vintages, a daily mirror and an independently retained raw CSV preserve the two omissions. The provider's public BTC-flow asset, its archived copy and nine immutable GitHub vintages yielded none of the twelve missing ETF flows. Holdings exist on those dates but are a different metric and were not substituted. Revised vintage discrepancies and source-use restrictions also prevent an unqualified historical splice or new static harvesting collector. Detailed evidence and exact limits are in the selected source REF.

**Preservation:** the entire retained Bitcoin Context response, all 5,975 primary days and price fixings, owner configuration/version/revision, configured inputs/source tokens and exact private Direction DB hash remained unchanged. No backfill, scoring/method/denominator change, BGeometrics data API attempt, budget reset, owner write or HTF task change occurred. A bounded official Coin Metrics reference query checked pricing without modifying retained sources. Only the web service was rebuilt/restarted. Both actual listeners remain Tailscale-only; the existing HTF task remains enabled/Ready.

**Publication:** final source `31efd21d679c474e406c5c6e203a0db5e706f25f` (initial geometry fix `bc05bec6`), web tree `b69632cd0c1b8af2da3cd789f0b5ef5208b5f48c`, build `8X4O96BZVvXZxSCoQX7Uu`, clean marker, normal freshness guard and actual served marker verified. Private matching prior-source/build/islands, before-state, numerical/browser receipts and screenshots are under `%LOCALAPPDATA%/my_site/perp-site/before-btc-log-axis-2026-11-27T06-24-21-449Z/`. Browser closed; no throwaway script/preview service remains.

The first browser acquisition hit the existing 30-second request deadline; it is not counted as a pass. A direct cached API request returned 200 in 818ms, the actual reload succeeded and the final served-build scenarios passed; no timeout increase, automatic retry or inferred reading was added. No backend suite was rerun for this frontend-only correction; no full-repository suite, physical-phone/network drill, point-in-time certification or causal strategy backtest was performed. Known primary gaps remain real limitations, not recovered values.
