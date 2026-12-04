---
name: report:screener-equities-comparison-pvl-baseline
description: Read-only validation findings and proposed corrections awaiting the single phase-exit approval.
date: 2026-11-27
feature: charting-indicators
metadata:
  node_type: memory
  type: report
---

# Comparison plan validation — baseline

Evidence time: 2026-11-27T21:42:55Z.
Selected plan: `screener-equities-comparison_PLAN_27-11-26.md` in this folder, reviewed snapshot A666.
Scope: VALIDATE only. No source, dependency, deployment or user-data changes; no app tests/builds/provider calls. Plan structure previously passed strict validation with 0 failures/0 warnings; that is not an application pass.

## Review results

All ten required reviews completed. Eight initial attempts stopped at provider usage limits; after the owner's “continue,” the same configured roles resumed. Those failed attempts supply no verdict. Completed review evidence is available under the following agent IDs.

| Layer 1 dimensions | Status | Evidence |
|---|---|---|
| Infra fit | CONCERN | ValidateInfraFit |
| Test coverage | CONCERN | ResumeTestCoverage |
| Breaking changes | CONCERN | ResumeBreakingContracts |
| Security surface | CONCERN | ResumeSecuritySurface |

| Layer 2 sections | Status | Evidence |
|---|---|---|
| RFC-1 acquisition/fallback/sessions | CONCERN | ResumeDataFeasibility |
| RFC-2 board/cards | CONCERN | ResumeBoardFeasibility |
| RFC-3 durable markers | CONCERN | ResumeMarkerFeasibility |
| RFC-4 geometry/axes/daily | CONCERN | ResumeGeometryFeasibility |
| RFC-5 spaghetti identity | CONCERN | ValidateSpaghettiFeasibility |
| RFC-6 integrated proof/docs | CONCERN | ResumeIntegrationFeasibility |

Totals by review verdict: 0 FAILs / 10 CONCERNs / 0 PASSes. Reviewers reported 35 concern entries, with overlapping findings consolidated below; parent inspection added one evidence-schema correction. No essential unresolved third-party mechanism requiring a new feasibility probe was identified. Prior SDK/calendar evidence remains offline-only; current live availability remains unverified.

Baseline assessment: CONDITIONAL pending plan corrections and the owner's phase-exit decision. This is not a recorded accepted Gate and does not authorize EXECUTE. Proposed changes are not yet applied to the selected plan, and its Validate Contract remains a placeholder.

## Proposed plan updates

These eighteen groups resolve the reviewed gaps without reducing AC-1–16. Facts below are source-based findings, not failed implementation tests.

### P01 — native snapshot metadata and publication

Sources: D1; `api/data/lse_adapter.py:235-275`, `api/analytics/equities_board.py:174-232`, generic crypto acquisition `ccxt_adapter.py:539-558,627-658`.

Define the native per-ticker metadata: generation, actual provider/native market ID, established capabilities/applicability, per-interval last successful acquisition/attempt/error and stored-frame identity. Fetch outside locks; publish cache/metadata under a short ticker-level synchronization boundary and capture one immutable logical snapshot per ticker assembly. Never hold read locks during network work. Crash/missing/inconsistent metadata remains unknown or unavailable, not fabricated unsupported/current data. Reuse normalization primitives, not the generic crypto pipeline that derives weekly, trims intraday or replaces disconnected history. Keep existing roots untouched.

Gate: interrupt interval publication/read, fail only 4H, restart cache-only with exchange construction blocked. Price/chips/RSI retain a single source, actual error/capabilities, no fabricated history or unsupported inference.

### P02 — source-specific due policy and freshness

Sources: D2/D3, TC4, INF1; `equities_refresh.py:237-306,367-376`, `equities_board.py:108-110,150-151,232`, `freshness.py:81-83`, worker tests `:56-77,141-154,193-197`.

Freeze a due-policy table: continuous primary every 15 minutes independent of cash/source selection/key; LSE only when configured and cash/provider due; reconstruction on its reference policy, not each primary interval/tick. Track partial interval outcomes and source-specific due state. Coalesce manual/scheduled wakes; after slow passes schedule the next future tick, never burst through missed ticks. Preserve master-disable/manual-refresh distinction and joined shutdown.

Freshness follows source clock. Native weekly may use a genuine lower-interval heartbeat; absent one, use its actual native interval bounds and acquisition facts, not a daily-age test of weekly open or an assumed Monday anchor. A currently forming native week is not stale solely because it opened days ago; genuinely old weekly data does not become current on a recent fetch. Missing freshness evidence is disclosed as unknown. Cash closure and reference-fixing schedules are not continuous-price rules.

Gate A explicitly includes real worker plus fixture SDK/cache/API boundaries: keyless weekend acquisition, forming replacement, partial failures, due/not-due secondary/reference activity, overlap/coalescing/slow pass/stop, persisted values rather than forwarding-only counts.

### P03 — exact board entry and request contract

Sources: BC1, board findings 1/3; `api/routers/equities.py:84-107`, `web/lib/api/screener.ts:31-48`, board `:79,101-118,170-180,425-426,480,495-497`, drilldown `:45-57`, spaghetti `:65-83`.

Retain wire query name `timeframe`. Only unresolved equity entry may omit it; no client wrapper substitutes a default. Response `timeframe` is authoritative resolved/plotted interval; explicit requests must echo it. Do not add a redundant requested_timeframe wire field: the request context already records whether entry was unresolved. Known selected fallback-only capabilities resolve to 1D; empty/unknown entry keeps 4H without claiming missing support. available_timeframes is the union of established selected-source support; unavailable metadata stays explicit. Adopt entry resolution once before dependent spaghetti requests; later recovery cannot auto-switch.

Monotonic request IDs cover effect/live/add/remove/retry paths in board, drilldown and spaghetti. Preserve old plots only on failed same-interval refresh, never under another selected interval. Test same-interval overlap, 4H→1D→4H, retry/live races and pending/error states with actual plots.

### P04 — price versus indicator eligibility

Sources: BC2, board finding 4; `equities_board.py:94-117`, `screener_board.py:107-127,187-206,230-236`, `indicators/sma.py:25-31`, `DrillDownView.tsx:92-102`.

Both assemblers use separate price-drawability and existing indicator eligibility. Serialize SMA None as []; retain existing RSI eligibility/values independently of chart.available. Add explicit chart RSI-unavailability reason for drilldown instead of calling every empty RSI flat-price. No formula/warm-up relaxation.

Gate: non-flat 1/14/30/59/60-bar and empty/flat cases on both pages; honest prices, unchanged eligible indicators/chips, no crash/zero/false flat explanation.

### P05 — health color matches frozen SPEC

Source: board finding 2; SPEC:43,134 versus PLAN:46.

Green=current usable data; yellow=usable stale/incomplete or genuinely unknown quality; red=no usable chart. Provider identity alone does not determine health. Fresh complete fallback/reconstruction can be green; disclose provenance independently. Test fresh fallback versus stale primary, forming/closed, unknown and actual coverage limitations.

### P06 — correct composition, tick and accessible marker surface

Sources: INF2, M2; actual `web/components/equities/EquitiesScreener.tsx:20-47`, crypto `web/app/screener/page.tsx:13-19`, `LiveProvider.tsx:13-14,52-55`.

Correct the ownership path; never create a duplicate screener/EquitiesScreener. Name the crypto page. One marker provider sits inside each LiveProvider and encloses BTC/board; use poll tick, not unchanged market dataVersion. Mini/RSI/spaghetti/BTC subscribe. Marker list/load-error/retry stays outside Regroup and chart-availability gates. Update the actual LSE-only source note.

Gate: another browser changes markers while market metadata is unchanged; both compositions/mounted charts converge on the existing tick, without range loss; management works for empty/unavailable boards.

### P07 — typed marker API, atomic transaction and bounds

Sources: M1, SEC1; existing layout `models:45-50`, router `:30-33`, data `:125-151`; plan marker input/evidence requirements.

Missing file returns revision0/[] without writing. Strict nonnegative revision; successful atomic replacement alone increments it. Revision check precedes ID lookup: stale DELETE409, current/missingID404. Do not copy layout corruption recovery, watchlist reconciliation or unlink-on-empty. Unknown version/corrupt/unreadable storage is a stable error, never empty authority.

Freeze structured detail codes: revision-conflict(current authority), ambiguous-local-time(candidates containing fold, offset_minutes, exact UTC timestamp), nonexistent-local-time/invalid-input, marker-limit, storage-unavailable. Accept only validated fold/zone/local input; preserve chart-supported instant precision, reject excess precision rather than silently round. Client parses code/state/choices rather than stringifying an object.

Proposed conservative bounds: 128 retained markers, 128 Unicode code points per optional label, 4096 actual UTF-8 request bytes before JSON/model allocation, UUID IDs, extra fields forbidden. Oversized body413; malformed input422; capacity409 with distinct marker-limit code. Never evict/expire existing markers. All rejected writes preserve bytes/revision; explicit deletion frees capacity. These limits are part of the V5 approval, not already implemented.

Gate M covers DST folds/gaps, invalid revisions/IDs/zones/precision, stale create/delete and lookup precedence, exact/max/over-limit/multibyte/unknown-large-field payloads, final-slot race, last deletion, failed replace, corrupt/version errors and visible retained drafts. B covers max accepted annotations and accessible targeted removal without navigation breakage.

### P08 — marker authority cannot go backwards

Source: M3; board `:101-118`, layout loader `use-board-layout.ts:84-103` are not a marker response-order contract.

Accept only monotonic authoritative revisions, ignore unmounted/superseded responses, serialize/disable pending mutation submissions. Delayed GET/409 reload cannot overwrite newer confirmed POST/DELETE. Preserve drafts; no automatic replay.

Gate: GET revisionN arrives after mutation N+1, reversed create/delete/conflict reloads; no disappearance/resurrection/duplicate POST/draft loss.

### P09 — navigation extents, explicit range state, standard profile

Sources: BC3, G1/G2, S5; `chart-viewport.ts:48-55,93-96`, test `:126-133`, island `:88-112`; `narrative/BasketAttentionChart.tsx:31-38`.

Navigation extent encloses both initial180-date domain and historical union, even if all series are short/stale. Minimum-span logic cannot enlarge initial domain. Never clamp linked minis per series. Track initial/custom/full per owner; only minis share state. Remove visible-series keys from reset identity; visibility/annotations/refresh cannot reset user range or reapply initial after full reset.

Omitted chart profile remains standard with existing Narrative formatting/full-range/visibility/navigation and no comparison annotations. Both boards explicitly opt in. Narrative production component is inspection-only/intentionally unchanged; add one actual mounted standard-profile smoke scenario in the new comparison spec, not a broad Narrative suite. Replace the obsolete short-series clamping expectation.

### P10 — exact time layer and shared clipped endpoints

Sources: G3/M4/S1; island `:126-175,363,394`.

Time domain/plot bounds and in-range manual/session/BTC annotations render independently of finite y-data; empty intervals must not invent price/RSI. Shared clipped geometry supplies rendered path, hit path and rightmost actual endpoint, preserving real declared discontinuities. No endpoint tag if no geometry intersects viewport; never use an outside retained sample or fake price extension.

Gate: empty gap/pre-listing/post-stale window, no-interior-sample crossing, singleton/declared break; exact marker x, valid endpoint, no phantom strokes/tags, restored navigation.

### P11 — measured rail convergence

Source: S2; comparison height `SpaghettiChart.tsx:88`, island `:152-154`, CSS `:1011-1017`.

Actual font readiness/wrapped content determine rows/rail/minimum height; no830px cap. Preserve positive usable plot width, keep tags inside surface, converge on font/resize without oscillation. At375/768/1568 and both themes test all30 usable instruments+references, equal endpoints/long names and narrow→wide→narrow.

### P12 — finite SVG targeting and identity state

Sources: S3/S4/S5; installed SVG/Path source, island `:230-231,274-300,320-361`.

Set line/connector fill=none and bounded stroke-only hit paths/singleton targets, clipped to plot; rail controls stay outside plot clip. Explicitly exclude controls from pointer capture/pan/pinch/double-click/double-tap reset, while plot gestures work. Remove comparison nearest-sample hover. Define active input ownership and clear on respective exit/blur/cancel/Escape/outside touch and hidden/unavailable removal, without stale focus/touch ownership. Associate same-identity path/connector/tag transitions.

Cache geometry independently; highlight changes only presentation classes/attributes, not path-building dependencies. Real-browser gates assert far-from-stroke misses, crossing tie, target transitions, focus/touch exits, preserved range/data/visibility/focus and unchanged geometry during highlight. No permanent implementation-counter/mount-spy test substitutes for consumer behavior; code review/profiling can inspect work avoidance.

### P13 — one isolated fixture configuration

Sources: TC1/F1; layout spec `:21-22,238-240`, equity spec `:14-39`, screener spec `:23-33`, both seeders' repo-manifest defaults.

Add shared test-only fixture configuration used by Playwright, all selected specs and both seeders/CLI children. Export chosen API/root/manifest once; manifest lives in unique root, never independently reconstructed shared defaults. Preserve port overrides/no reuse. Include `api/scripts/seed_e2e_cache.py` and relevant specs in ownership. Comparison and D18 modes allocate their own correctly prefixed unique roots when unspecified; validate all paths before destructive fixture work.

Run B once on nondefault free ports8003/3102; assert intentional corruption/restoration affects only that root. Existing shared-root sentinel remains unchanged. Do not rerun identical default-port suite solely for reassurance.

### P14 — explicit fixture inventory and non-destructive scenario switching

Sources: TC2/F2; D18 server `:14-54`, legacy BTC signal seed `:128-151`, destructive seed main `:840-845`.

Split browser gates: B1 comparison suite excluding daily-data-gap; B2 separately guarded D18 daily-data-gap flow. Do not weaken D18 root/constructor rejection. Comparison seed composes legacy manifest/BTC signal facts and equity baseline once; do not call root-deleting seed main after stores exist. Activate crowded/source-transition/gap cases separately, with30 genuinely usable series+references. Restore only declared price/list/layout scenario state, never marker file or unrelated state inside persistence scenarios. D18 repair/restore retains its complete.parquet/manifest contract and only changes intended daily prices.

Gate: existing signals still map correctly; gap repair removes exactly disclosed gaps/restores them, unrelated4H values/marker bytes unchanged; max-count data actually draws.

### P15 — fixture SDK versus constructor guard

Source: F3; D18 `:68` forbids all constructors, whereas comparison refresh uses actual SDK parsing.

Comparison-only fixture clients/raw-response seam install before app import, with all unintended constructors/HTTP/sockets denied. Keep D18 constructor ban. Synthetic SDK request accounting is separate from forbidden-provider attempts. Unknown fixture requests fail closed. Add NEW `api/tests/test_daily_gap_e2e.py` to A for actual subprocess/CLI/guard flow; cache GET needs no exchange, add/manual refresh traverses parser/cache, forbidden log stays empty.

### P16 — migrate genuine legacy browser behavior

Sources: TC3/TC5/F4; screener `:136-143,244-247,351-353,379-403`, layout `:85-93`, equity `:224-259`, Brussels `:78-87`, live-refresh `:97,148,162,170`.

Enter Regroup for mutations; compare actual selected interval rather than daily constant. Retain thin indicator errors while drawing short prices. Migrate meaningful spaghetti Canvas assertions to real SVG geometry/identity/hits; preserve mini/RSI/BTC Canvas pixel/DPR proofs. Fixture as-of and seed/backend/browser clocks share an explicit epoch; timer advance remains independent and updates use interval-sized increments. Test real host-clock contract separately only where intended, not against frozen fixtures.

### P17 — operational/source and durable-data documentation

Sources: INF1/F5; actual `equities-strip.ts:15-24,59-63`, `EquitiesScreener.tsx:20-21`, deploy README `:76-81,160,356-369`, `_common.ps1:473-476`.

Own source-aware strip/note and deploy README edits plus comment-only _common correction. LSE key enables secondary feed, not primary startup. Preserve loading/security/bindings. Document resolved marker file/env override and backup/migration of UUIDs/UTC instants/revision as irreplaceable user data, not regenerable cache. No deployment action. README update follows smoke proof.

### P18 — use the actual evidence-validator schema

Parent PACK1: `.claude/skills/vc-risk-evidence-pack/scripts/validate-risk-artifacts.mjs:5-9,40-70` differs from the skill's illustrative JSON.

Use actual required fields: risk gate(task,planPath,riskLevel,riskClasses[],mustStopBeforeFinalize,humanApprovalRequired,why); snippets(task plus real citations); verification(task,commands[],manualChecks[],result); review(task,decision,blockingFindings,nonBlockingFindings,notes). Machine decision is approved/approved-with-concerns/rejected, with actual reviewer/rationale/time; do not write illustrative uppercase APPROVE as the enum. Include high-risk adversarial record and actual approval identities. Never manufacture records during VALIDATE.

Future exact H command: `node .claude/skills/vc-risk-evidence-pack/scripts/validate-risk-artifacts.mjs process/features/charting-indicators/active/screener-equities-comparison_27-11-26/harness`.

## Explicit synthesis decisions

- All ten reviews found feasible architecture with fixable details, not a need to replace the design.
- Accept BC1's exact-wire correction but not its redundant requested_timeframe suggestion; request context plus authoritative response timeframe provides the same proof with less state.
- Split D18 browser invocation instead of duplicating/weakening its fixture contract. Comparison mode still supports the other selected real-app cases.
- Preserve meaningful Canvas/navigation proofs by migrating comparison rendering assertions, not deleting them as incidental tests.
- Marker capacity/size limits reject new input visibly and never evict retained markers; owner approval is requested explicitly.
- Current live provider availability and completed application behavior remain unproven. Future Hybrid/Agent-Probe gates supplement deterministic tests; they are not deferred acceptance criteria or a declaration of implementation success.

## Proposed gate commands and limits

A adds `api/tests/test_daily_gap_e2e.py`; M includes typed marker/error/bounds/restart cases; W retains named behavior suites and standard-profile regression; T unchanged. B becomes:

- B1, cwd web: `COMPARISON_E2E=1 D18_E2E=0 E2E_API_PORT=8003 E2E_WEB_PORT=3102 pnpm exec playwright test e2e/{chart-comparison,screener,equities,layout,live-refresh,equities-live,brussels-time}.spec.ts --project=chromium`
- B2, cwd web: `D18_E2E=1 COMPARISON_E2E=0 E2E_API_PORT=8004 E2E_WEB_PORT=3103 pnpm exec playwright test e2e/daily-data-gap.spec.ts --project=chromium`
- Occupied ports require unused overrides, never stopping owner's services. Both modes create guarded unique roots and block providers.
- A/M/W/T/B are future EXECUTE/independent-EVL checks, not run during this static plan validation.
- Offline source/calendar fixtures do not prove current provider health; isolated browser contexts/processes do not prove the owner's actual phone/Tailscale after restart. Capture those limits and explicit provider authorization in the final contract.

## Execution strategy for owner review

Signals S2/S3/S6/S7 present:4/7; S1(two packages),S4(single plan),S5(no depth request) absent. High risk is driven by shared contracts/state, not independent shipping slices.

| Strategy | Agent count calculation | Fit |
|---|---|---|
| Sequential | 1 integration executor +1 independent tester +1 reviewer=3 | Recommended integrated cutover; bound owned execution slices under one plan |
| Parallel subagents | 1 contract owner then3 disjoint workers +1 integration/tester +1 reviewer=6 | Only after interfaces/ownership are frozen; current shared seams require ordering |
| Workflow | 6 RFC steps x1 owner +2 independent gates=8 assignments | Deterministic sequencing option, no automatic phase authorization |
| Agent team | 3 specialists x2 rounds +2 independent gates=8 assignments | Unnecessary live coordination for this selected approach |

Configured execution role/model policy applies; no source/build agent is spawned in VALIDATE. No count guard triggered. Actual independent read-only review invocations so far:18, of which8 initial attempts failed and10 reviews completed; no substituted model route.

## V5 decision still required

Owner options: accept these corrections and write the validation contract; accept and print the stored goal block; request modifications; rerun selected reviews. This approval changes plan artifacts only, not site source and not provider access. Explicit ENTER EXECUTE MODE remains required later. Validate Contract is not written before approval.
