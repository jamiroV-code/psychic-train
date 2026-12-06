# Data Freshness, Self-Healing & Server Organization — SPEC

## Summary

Today, data freshness and background collection across the site are fragmented: some pages show a detailed status bar, others show partial or no freshness cues, and six separate background processes run across four different checkouts on the home PC. This SPEC defines a unified, site-wide **Data Freshness, Self-Healing & Server Organization** system across every page (`Direction` home, `Screener`, `Equities`, `Regime`, `Bitcoin Context`, `Narrative`, `Pairs`, `On-chain`, and `Perp`). It gives every page and chart uniform, honest freshness visibility, serves fast non-blocking page loads that automatically update in place when refreshes finish, detects both overdue data and internal time-series gaps (accounting for market calendars and macro release lags), automatically recovers and checkpoints multi-step fetches within free-tier rate limits, makes adding future datasets a single declarative step protected by automated guards, consolidates the runtime into a clean, single-checkout 2-core-process layout with 24/7 operational safeguards, and adds smart Telegram escalation plus a daily health digest only for unhealable faults.

---

## User Stories / Jobs To Be Done

- **US1 (Site-wide status visibility):** As the trader, I want every page to show a consistent top status bar with a live Brussels clock, last refresh time, next scheduled or unlock time, and clear overdue/error alerts, so I always know at a glance whether the page I am looking at is up to date.
- **US2 (Per-chart honesty):** As the trader, I want every chart on every page to display a uniform status symbol (`current`, `warning`, or `unavailable`) with expandable details (`Source`, `As of`, `Fetched`, `Reason`), so stale, partial, or missing data is never silently presented as current.
- **US3 (Monitor-the-monitor):** As the trader, I want the top status bar on every page to turn red and alerted if the background refresh supervisor itself stops running, so a frozen collector never masquerades as a green, healthy system.
- **US4 (Calendar-aware & gap-aware self-healing):** As the trader, I want the system to distinguish expected market closures and macro release lags from real staleness, detect internal gaps after downtime, proactively refresh data before expiry, and automatically trigger bounded recovery without manual intervention.
- **US5 (Safe, resumable, rate-limit-friendly collection):** As the trader, I want incoming data validated before replacing good cached data, multi-step collections checkpointed so crashes do not waste rolling rate-limit budgets, and failing free-tier providers protected by persistent circuit breakers, so temporary provider issues never corrupt my charts or burn my quotas.
- **US6 (Reactive downstream updates & inherited reasons):** As the trader, I want derived views to recompute automatically when upstream data updates, and to inherit the exact upstream failure reason and next-attempt time when an upstream source is stale or blocked, so I immediately understand why a derived chart is delayed.
- **US7 (Effortless, drift-proof future expansion):** As the site owner, I want adding a new dataset or chart to require only one declarative registration and the shared UI components—with automated checks rejecting any un-instrumented chart, dataset, or page—so freshness coverage never drifts as the site grows.
- **US8 (Consolidated 24/7-ready server layout):** As the site owner, I want the current six ad-hoc background processes across four checkouts consolidated into a single-checkout structure with two core processes (plus an optional isolated social/proxy collector), safe concurrent writes, bounded disk/log retention, and a unified live system status view, so running the site on Windows today and moving it to a 24/7 server tomorrow is simple and reliable.
- **US9 (Smart Telegram escalation & daily health digest):** As the site owner, I want transient errors to heal silently without noise, optional Telegram alerts to page me only when an unhealable fault requires action (plus one recovery notice when cleared), and one daily Brussels morning health digest, so I stay informed without alert fatigue.

---

## What The User Wants (Behavioral Outcomes)

1. **Unified top status bar, fast non-blocking reads & automatic UI updates:**
   - Every page (`Direction` home, `Screener`, `Equities`, `Regime`, `Bitcoin Context`, `Narrative`, `Pairs`, `On-chain`, and `Perp`) renders the same top server/freshness status bar standard.
   - Page loads read from the warm local cache without blocking on external providers.
   - Adding a coin, equity ticker, or basket item immediately triggers a targeted refresh for that addition.
   - Whenever a background refresh, user addition, or single manual retry completes, the open browser tab automatically refreshes to show the new data—eliminating repeated manual clicks (with a clear `"Refreshing…"` state while in flight).
   - The bar displays a live server clock in Brussels time, the last successful refresh time, the next scheduled refresh or budget unlock time, and clear overdue or error alerts when any dependency is degraded or late.
   - Where a manual refresh is safe within provider rules, the bar offers a rate-limited retry button that triggers a bounded refresh and enforces a visible cooldown.
   - For strict rolling-budget feeds (such as the 24-hour ETF limit) while locked, and for credential- or geo-blocked feeds when credentials or proxy routes fail, manual retry is disabled or hidden and the bar surfaces the exact unlock time or required operator action instead of looping or burning quota.

2. **Uniform per-chart freshness status everywhere:**
   - Every chart across all pages (including Screener's Spaghetti and BTC-leg charts, Equities, Regime, Bitcoin Context, Narrative, Pairs, On-chain, and Perp) shows a uniform status symbol: `current`, `warning` (degraded/stale/partial), or `unavailable`.
   - Clicking or expanding the status symbol reveals four plain-language fields: `Source`, `As of`, `Fetched`, and `Reason`.
   - Stale, partial, or missing data is never silently shown as `current`. Required factor counts, minimum history depths, and minimum overlap rules are strictly enforced; partial-window zero artifacts are rejected, and required factors are never silently dropped just to display a `current` status.

3. **Monitor-the-monitor & distinct failure states:**
   - The background refresh supervisor emits a regular heartbeat.
   - If the supervisor stops ticking past its heartbeat threshold, the top status bar across every page switches to a red alerted state instead of continuing to display stale green timestamps.
   - The top status bar clearly distinguishes `"API server unreachable (retrying…)"` from `"Supervisor stopped"` and `"Upstream provider degraded"` so the user always knows which layer needs attention.

4. **Calendar-aware staleness, gap detection, staggered boot & proactive self-healing:**
   - Staleness rules understand market trading calendars and known release lags (such as weekend equity closures and 2-business-day macro lags) so normal non-trading periods do not trigger false alarms.
   - Every dataset declares whether it is `backfillable` or `forward-only`.
   - The system detects both temporal staleness (overdue refresh) and internal time-series gaps (missing bars/days after downtime).
   - Active datasets are proactively refreshed shortly before expiry so the user rarely encounters expired data.
   - Cold startup or post-outage recovery staggers high-priority feeds ahead of slow sequential backfills and displays an explicit `"Bootstrapping…"` state instead of looking broken.
   - For `backfillable` feeds, the supervisor automatically schedules bounded recovery/backfill within provider limits. For `forward-only` feeds (where upstream providers do not offer historical snapshots), recovery prioritizes capturing before the current window closes and marks any missed window as an explicit permanent gap—never interpolating, zero-filling, or looping on historical re-fetches.

5. **Staging validation, schema/revision handling, checkpointing & persistent circuit breakers:**
   - Newly fetched payloads are validated in staging before replacing active data; invalid, empty, partial-window zero artifacts, or malformed payloads are quarantined so existing good data is preserved.
   - When an upstream provider bumps an internal series version while provider identity, unit, and definition remain unchanged, bounded reconciliation runs automatically before consuming downstream rolling budgets. When unit, schema, or structural shape changes incompatibly, the payload is quarantined, active data is preserved, and an explicit schema-drift alert is raised.
   - For providers that revise historical numbers after release, original first-seen timestamps remain auditable separately from revised values without distorting freshness checks.
   - Multi-step collections checkpoint each completed step so a crash or mid-run failure resumes from the last completed step rather than restarting from scratch and wasting rolling rate-limit budgets (such as the 24-hour ETF query budget).
   - Free-tier providers are guarded by persistent circuit breakers with hysteresis: consecutive failures trip the breaker open, requests pause through a cooldown period (surviving restarts), and a single probe must succeed before the breaker closes.

6. **Reactive dependency propagation:**
   - When an upstream dataset finishes updating, dependent derived views recompute automatically.
   - When an upstream dataset is stale or its circuit breaker is open, dependent downstream views inherit and display the exact upstream reason and next-attempt time.

7. **Declarative onboarding & automated drift guards:**
   - Onboarding a new dataset or chart requires one declarative registration (schedule/calendar profile, staleness threshold, upstream dependencies, optional budget key, and recovery action) plus dropping the shared bar and chart-status components onto the UI.
   - Automated repository checks reject any new page, chart, or dataset that lacks freshness metadata, recovery registration, or status UI.

8. **Consolidated server & collector organization, 24/7 operational safeguards & live system view:**
   - All serving and background refresh work runs from a single checkout with two core processes—the API (with integrated refresh supervisor) and the Web frontend—plus one optional isolated collector for social/proxy scraping (X/Reddit/proxy).
   - Runtime caches live cleanly outside version-controlled files so scheduled updates never collide with repository updates.
   - Every dataset writer swaps data atomically with brief lock retries so concurrent readers never crash writers or see partial files.
   - Logs, quarantined payloads, checkpoints, and superseded generations rotate or prune under bounded retention while preserving irreplaceable historical snapshots.
   - Freshness deadlines, calendars, and rolling budgets use UTC, while retry and cooldown intervals use a monotonic clock immune to daylight-saving shifts and sleep/wake jumps.
   - A unified live system status view shows supervisor heartbeat health, every registered dataset's freshness state, active circuit breakers, rolling budget usage, and recent recovery actions.
   - The consolidated setup works identically on the current Windows home PC and on a 24/7 server without relying on Windows-only scheduled tasks.

9. **Smart Telegram escalation & daily server health summary:**
   - Self-healing has top priority: transient errors and recoverable lags heal silently without paging the owner.
   - Optional Telegram alerts fire only after hysteresis and deduplication confirm an unhealable or action-required fault (such as expired credentials, an invalid API key, quarantined breaking schema drift, or a dead supervisor), respecting quiet hours for non-urgent warnings and sending one recovery notice when cleared.
   - One daily Telegram health summary digest is sent at a scheduled Brussels morning time, reporting overall health, any stale or unavailable datasets, the auto-healed count over the past 24 hours, active circuit breakers or budget locks, and storage/process health.
   - Telegram notifications are cleanly disabled when unconfigured and never make live external calls during automated tests.

---

## Flow / State Diagram

### 1. Freshness, Self-Healing & Propagation Flow

```
[Supervisor Tick / Pre-Expiry / Gap Check]
        |
        +--> {Supervisor Heartbeat OK?} --NO--> [Global Top Bar: RED ALERT on all pages]
        |
       YES
        v
{Calendar / Lag Window Active?} --YES--> [Expected Wait: stay CURRENT, no false alarm]
        |
       NO (Data due or gapped)
        v
{Circuit Breaker OPEN, Budget Locked, or Credential/Geo-Blocked?}
   |                                    |
  YES                                  NO
   |                                    v
   |                        {Missed Window on Forward-Only Feed?}
   |                           |                    |
   |                          YES                  NO
   |                           v                    v
   |               [Mark Permanent Gap;      [Fetch Step -> Checkpoint Progress]
   |                Never Interpolate]              |
   |                                    {Staging & Schema Validation Passes?}
   |                                       |                    |
   |                                      YES            NO (Drift / Zero-Trap / Bad)
   |                                       |                    v
   |                                       |         [Quarantine Bad Payload;
   |                                       |          Keep Prior Good Data;
   |                                       |          Raise Drift Alert or Trip Breaker]
   |                                       v
   |                           {Compatible Version Bump?} --YES--> [Bounded Reconcile]
   |                                       |                            |
   |                                      NO                            |
   |                                       v                            v
   |                           [Promote to Active Data (Preserve First-Seen Audit)]
   |                                       |
   |                                       v
   |                           [Auto-Recompute Dependent Derived Views]
   |
   v
[Mark Dataset WARNING/UNAVAILABLE with Reason + Unlock/Next-Attempt Time (Disable Unsafe Retry)]
   |
   +--> [Propagate Exact Upstream Reason & Next-Attempt Time to Downstream Views]
```

### 2. Consolidated Process Topology

```
Single Checkout
  |
  +-- Core Process 1: API + Integrated Refresh Supervisor
  |     |-- Serves all page/chart data + freshness metadata
  |     |-- Runs scheduled & pre-expiry refreshes, gap backfills, checkpoints, breakers
  |     '-- Exposes unified live system status & supervisor heartbeat
  |
  +-- Core Process 2: Web Frontend
  |     '-- Renders all 9 pages with shared Top Status Bar + Per-Chart Status Symbols
  |
  +-- Optional Process 3: Isolated Social / Proxy Collector
        '-- Handles X / Reddit / proxy collection independently into shared data store
```

---

## Acceptance Criteria (Testable Outcomes)

- AC1: Every page (`Direction` home, `Screener`, `Equities`, `Regime`, `Bitcoin Context`, `Narrative`, `Pairs`, `On-chain`, and `Perp`) displays the shared top status bar with a live Brussels clock, last refresh time, next scheduled or unlock time, and overdue/error alerts.
  proven by: Playwright E2E browser suite (cross-page status bar presence and Brussels clock/timestamp rendering across all 9 pages) and vitest frontend component suite (status bar state rendering)
  strategy: Fully-Automated

- AC2: Page loads read from the warm local cache without blocking on external providers; adding a coin, equity ticker, or basket item triggers a targeted refresh; open browser tabs automatically update (`"Refreshing…"` to new data) when a background refresh, user addition, or safe manual retry completes; and manual retry is disabled or hidden for locked rolling-budget or credential/geo-blocked feeds with the exact unlock time or required operator action shown.
  proven by: pytest backend contract suite (non-blocking cached reads, targeted addition refresh, cooldown and non-retryable lock/auth enforcement) and Playwright E2E browser suite (auto-refresh UI state `"Refreshing…"` to updated data, targeted addition, and disabled/hidden retry on locked or credential-gated feeds)
  strategy: Fully-Automated

- AC3: Every chart on every page (including Screener's Spaghetti and BTC-leg charts) displays a uniform status symbol (`current`, `warning`, or `unavailable`) with expandable details showing `Source`, `As of`, `Fetched`, and `Reason`.
  proven by: Playwright E2E browser suite (per-chart status symbol and expandable detail view across all chart pages) and vitest frontend component suite (symbol states and detail fields)
  strategy: Fully-Automated

- AC4: Stale, partial, or missing data is never silently presented as `current`; required factor counts, minimum history depths, and minimum overlap rules are strictly enforced, partial-window zero artifacts are rejected, and required factors are never silently dropped to report a `current` status.
  proven by: pytest backend contract suite (staleness/partial state classification, partial-window zero rejection, and missing-factor/short-history/insufficient-overlap refusal to mark `current`) and Playwright E2E browser suite (stale/missing fixture renders warning/unavailable, never current)
  strategy: Fully-Automated

- AC5: If the background refresh supervisor stops ticking past its heartbeat threshold, the top status bar across every page turns red/alerted rather than showing stale green timestamps, and clearly distinguishes `"API server unreachable (retrying…)"`, `"Supervisor stopped"`, and `"Upstream provider degraded"`.
  proven by: pytest backend unit suite (expired supervisor heartbeat flips global status to alerted) and Playwright E2E browser suite (distinct status bar states rendered for unreachable API, stopped supervisor, and degraded upstream provider)
  strategy: Fully-Automated

- AC6: Temporal staleness detection respects market calendars and known release lags (such as weekend equity closures and 2-business-day macro lags), so expected non-trading or lag windows do not trigger false overdue alerts.
  proven by: pytest backend unit suite (weekend, holiday, and 2-business-day macro lag calendar boundary tests)
  strategy: Fully-Automated

- AC7: The system detects both temporal staleness and internal time-series gaps (such as missing bars after downtime), proactively refreshes active datasets before expiry, schedules bounded recovery/backfill, and staggers cold-boot or post-outage recovery by priority with an explicit `"Bootstrapping…"` state.
  proven by: pytest backend integration suite (gap detection, bounded backfill scheduling, pre-expiry proactive refresh, and priority-staggered cold-boot triggers against isolated cache) and Playwright E2E browser suite (`"Bootstrapping…"` state rendering)
  strategy: Fully-Automated

- AC8: Incoming payloads are validated in staging before replacing active data (quarantining invalid, empty, or malformed payloads while preserving prior valid data); compatible upstream version bumps trigger bounded automatic reconciliation before consuming downstream rolling budgets, whereas incompatible unit, schema, or structural changes quarantine the payload, preserve active data, and raise an explicit schema-drift alert.
  proven by: pytest backend contract suite (malformed/empty quarantine, compatible version-bump reconciliation, and breaking schema/unit drift quarantine and alert) and Playwright E2E browser suite (schema-drift alert surfaced in status UI)
  strategy: Fully-Automated

- AC9: Multi-step collections checkpoint each completed step so a crash or mid-run failure resumes from the last completed step without re-fetching completed steps or wasting rolling rate-limit budgets (such as the 24-hour ETF query budget).
  proven by: pytest backend integration suite (simulated mid-run crash resumes from checkpoint and preserves rolling budget count)
  strategy: Fully-Automated

- AC10: Provider adapters are protected by persistent circuit breakers with hysteresis that trip open after consecutive failures, remain open across restarts until cooldown expires, and require a successful probe before closing.
  proven by: pytest backend unit suite (consecutive failure trip, cooldown persistence across restart, half-open probe transitions)
  strategy: Fully-Automated

- AC11: When an upstream dataset updates, dependent derived views recompute automatically; when an upstream dataset is stale or its circuit breaker is open, downstream views inherit the exact upstream reason and next-attempt time.
  proven by: pytest backend integration suite (upstream update triggers downstream recompute; upstream failure propagates exact reason and next-attempt time)
  strategy: Fully-Automated

- AC12: Adding a new dataset or chart requires one declarative registration (schedule/calendar profile, staleness threshold, upstream dependencies, optional budget key, and recovery action) plus the shared UI status components, without custom scheduler or status-bar wiring.
  proven by: pytest backend unit suite (declarative registry drives scheduling, staleness, dependency propagation, and recovery for a newly registered fixture dataset)
  strategy: Fully-Automated

- AC13: Automated repository checks reject any new page, chart, or dataset that lacks freshness metadata, recovery registration, or the shared status UI.
  proven by: tooling_guards and pytest/vitest guard suite (negative-case guard tests fail when a mock page, chart, or dataset omits registration or status UI)
  strategy: Fully-Automated

- AC14: Runtime processes consolidate from six ad-hoc processes across four checkouts into a single-checkout topology with two core processes (API with integrated supervisor, and Web) plus an optional isolated social/proxy collector, storing runtime caches outside version-controlled files and behaving identically on Windows and a 24/7 server.
  proven by: tooling_guards and pytest startup/cross-platform suite (single-checkout launcher/process config verification, unified API+Supervisor startup, external runtime storage path check, and cross-platform behavior)
  strategy: Hybrid (automated config, startup, and cross-platform tests; live Windows/host process supervision verified via Agent-Probe)

- AC15: A unified live system status view displays supervisor heartbeat health, every registered dataset's freshness state, active circuit breakers, rolling budget usage, and recent recovery actions.
  proven by: pytest backend contract suite (system status payload) and Playwright E2E browser suite (system status view renders datasets, breakers, budgets, and heartbeat)
  strategy: Fully-Automated

- AC16: 24/7 operational safeguards ensure atomic concurrent-safe writes with brief lock retries, bounded disk/log/quarantine/checkpoint retention (preserving irreplaceable historical snapshots), and UTC freshness/budget deadlines paired with monotonic retry/cooldown clocks.
  proven by: pytest backend unit and integration suite (concurrent reader/writer atomic swap stress test, retention pruning preserving forward-only history, and UTC/monotonic clock DST/jump tests)
  strategy: Fully-Automated

- AC17: Every dataset declares whether it is `backfillable` or `forward-only`; for `forward-only` feeds, recovery prioritizes capturing before the window closes and marks any missed window as an explicit permanent gap without interpolating, zero-filling, or looping on historical re-fetches.
  proven by: pytest backend unit and integration suite (forward-only missed-window fixture marks permanent gap, never interpolates or zero-fills, and performs zero historical retry loops)
  strategy: Fully-Automated

- AC18: For providers that revise historical values after initial release, original first-seen timestamps remain auditable separately from revised values without distorting freshness checks.
  proven by: pytest backend unit suite (post-release revision updates value while preserving original first-seen timestamp and accurate freshness state)
  strategy: Fully-Automated

- AC19: Smart Telegram escalation lets transient errors heal silently and sends alerts only after hysteresis and deduplication confirm an unhealable or action-required fault (expired credentials, invalid key, quarantined breaking schema drift, or dead supervisor), respecting quiet hours for non-urgent warnings, sending one recovery notice when cleared, and staying cleanly disabled when unconfigured.
  proven by: pytest backend unit and contract suite (hysteresis/dedup escalation, quiet-hours suppression, recovery notice, unconfigured no-op, and mocked transport with zero live Telegram calls)
  strategy: Fully-Automated

- AC20: A daily Telegram health summary digest fires at a scheduled Brussels morning time, reporting overall health, stale/unavailable datasets, 24-hour auto-healed count, active breakers/budget locks, and storage/process health, while staying cleanly disabled when unconfigured.
  proven by: pytest backend unit and contract suite (scheduled Brussels morning digest payload, unconfigured no-op, and mocked transport with zero live Telegram calls)
  strategy: Fully-Automated

---

## Out Of Scope

- Signal generation, trading verdicts, confidence scores, trading/market-direction Telegram alerts, or any bullish/bearish labels attached to freshness states (Telegram notifications are strictly scoped to server/freshness health escalation and daily health digests).
- Adding new paid market-data providers or altering the personal-use, Tailscale-only access model.
- Retroactive rewriting or backfilling of already-archived historical snapshots where the upstream provider does not offer historical re-fetch.
- Multi-user authentication, role-based access control, or public-facing status pages.
- Automated cloud provisioning or container orchestration beyond portable single-checkout process definitions.

---

## Constraints

- **Data-not-verdicts invariant:** Freshness and health indicators report factual data state (`current`, `warning`, `unavailable`, timestamps, reasons) and never emit trading or market-direction verdicts.
- **No silent fallbacks or zero-traps:** Required factor counts, minimum history depths, and minimum overlap rules cannot be bypassed; missed `forward-only` windows are permanent gaps, never interpolated or zero-filled.
- **Auditability of revisions:** First-seen capture timestamps are preserved separately from post-release upstream value revisions so audit history and freshness checks remain distinct.
- **Free-tier & private-use limits:** All automatic recovery, proactive refresh, and manual retry actions must strictly respect provider rate limits and rolling query budgets (such as the 24-hour ETF query budget), and non-retryable locked or credential-gated feeds must never loop.
- **Single source of numerical truth:** Freshness evaluation, staleness/gap detection, and derived-view recomputation happen in the backend; the frontend renders the backend's state without re-implementing freshness math.
- **Test isolation:** Automated tests must run against isolated temporary storage, never touch live user data, and never make un-gated live network or live Telegram calls.
- **24/7 operational safety:** Dataset writes are atomic with brief lock retries, runtime caches live outside version-controlled files, logs/quarantines/checkpoints prune under bounded retention without deleting irreplaceable history, and deadlines/budgets use UTC while retry/cooldown intervals use a monotonic clock.
- **Portability:** The consolidated process model must run cleanly on the user's Windows PC today and migrate cleanly to a 24/7 server tomorrow.

---

## Open Questions

None

---

## Background / Research Findings

- **Current fragmented process topology:** Prior to this work, the home PC runs 6 ad-hoc background/scheduled processes spread across 4 different checkouts (`mysite-api`, `mysite-web`, `mysite-htf-refresh`, `mysite-perp-collector`, `mysite-collector`, `mysite-route-feeder`). Consolidating into a single checkout with 2 core processes (`api` + integrated supervisor, and `web`) plus an optional isolated X/Reddit/proxy collector eliminates checkout drift and simplifies 24/7 hosting.
- **Current UI freshness inconsistency:** `Screener` already established a strong top status bar pattern (Brussels clock, last refresh, next refresh, overdue alerts, manual retry) and per-chart status concepts, whereas other pages (`Equities`, `Regime`, `Bitcoin Context`, `Narrative`, `Pairs`, `On-chain`, `Perp`, and `Direction` home) vary in coverage or lack uniform expandable `Source` / `As of` / `Fetched` / `Reason` details.
- **Known gaps from `process/context/all-context.md`:** No adapter-level failure counting or circuit breaker currently exists, and several adapters/collectors lack pre-fetch cache freshness checks or crash-safe checkpointing.
- **Data-limitation & 24/7 operational drivers:** Nightly snapshot feeds (`narrative`, `liqtide`, `chain-growth`) are `forward-only` and cannot be historically re-fetched after a missed window; `pytrends` partial-hour zero artifacts previously risked writing `0.0` as `fresh`; ETF flows use a strict 24-hour rolling query budget; social/proxy feeds (`X`/`Reddit`) are credential- or geo-gated; macro/FRED series can revise prior values after initial release; page loads must read non-blockingly from warm Parquet/DuckDB caches with atomic writes; and optional Telegram alerts must fire only for unhealable server/freshness faults plus one daily Brussels morning digest.
- **Test grounding (`process/context/tests/all-tests.md`):** Verification spans `pytest` (`api/`), `vitest` (`web/`), `Playwright` (`web/e2e/` with `SCREENER_REFRESH_WORKER=0` and `PLAYWRIGHT_CHROMIUM_PATH` in headless containers), and repository tooling guards. All backend tests must use `isolated_cache` so live Parquet/DuckDB caches and `watchlist.json` are never mutated, and Telegram notifications must be mocked with zero live external calls.
