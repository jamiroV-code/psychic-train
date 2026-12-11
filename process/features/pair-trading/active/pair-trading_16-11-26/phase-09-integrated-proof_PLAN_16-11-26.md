---
name: plan:pair-trading-phase-09-integrated-proof
description: "Pair Trading - Phase 09: whole-section proof (each source failed in turn, staleness, full no-verdict gate, owner-PC probe roll-up, /pairs unchanged, proposed context text)"
date: 16-11-26
metadata:
  node_type: memory
  type: plan
  feature: pair-trading
  phase: phase-09
---

# Phase 09 - Integrated Proof

**Program:** pair-trading
**Umbrella plan:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md
**Date**: 16-11-26
**Complexity**: COMPLEX (one phase of a 9-phase program)
**Status**: ⏳ PLANNED
**Phase status:** ⏳ PLANNED
**Report destination:** process/features/pair-trading/active/pair-trading_16-11-26/phase-09-integrated-proof_REPORT_16-11-26.md (flat in the program task folder)
**SPEC (frozen):** process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md
**Contracts:** pair-trading-contracts_REF_16-11-26.md. **Ownership:** phase-blast-radius-registry.md (Phase 09 rows)

**TL;DR:** This phase adds no feature. It proves the finished section as a whole: every source is failed in turn on the seeded stack and the section still opens with only that source's area marked; a stale case reads "stale" with its date; the no-verdict gate runs over every response and all rendered text of the three views; all recorded owner-PC probes are re-run in one roll-up; `/pairs` is shown unchanged. It also drafts the context and decision-log text for the Master Planner, which this phase does not edit. Nothing is built until this plan passes validation and you say "ENTER EXECUTE MODE" for Phase 09.

Quick links: [Purpose](#purpose) / [Entry Gate](#entry-gate) / [Checklist](#implementation-checklist) / [Acceptance Criteria](#acceptance-criteria) / [Exit Gate](#exit-gate) / [Verification Evidence](#verification-evidence) / [Handoff](#resume-and-execution-handoff)

---

## Purpose

Each of phases 01-08 proved its own endpoints, its own sources and its own wording. Two SPEC criteria are only true of the whole section and so cannot be closed by any single phase: AC-20 ("when any one source fails or goes stale, the section still opens ... other areas are unaffected") and AC-19 ("nowhere in the section ..."). This phase closes both with tests that enumerate sources and endpoints from the real registries instead of from a hand-kept list, so a source or endpoint added by any phase is covered automatically or the test goes red. It also re-proves, on the owner's PC and on one day, the five Hybrid criteria whose live legs were recorded at different times (AC-3, AC-8, AC-11, AC-14, AC-16), and it confirms the program's standing promises: exactly three views, and `/pairs` untouched.

What this phase is not: it fixes nothing in another phase's files. A failure found here is reported to the owner and goes back to the owning phase (hard stop: edit outside the Phase 09 registry rows). It adds no endpoint, model, view, source or scheduled task.

## Overview

Context to load at RESEARCH: `process/context/all-context.md` (router), `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md` (D-2, D-26, D-32), `data-sources/all-data-sources.md`, `tests/all-tests.md`; the frozen SPEC (outcomes 38-39, AC-19, AC-20, and the Hybrid criteria AC-3, AC-8, AC-11, AC-14, AC-16); the contracts REF (sections 3, 4, 6, 8.6, 10, 13, 14); the VERIFIED reports of phases 01-08.

What exists by this phase (all PROPOSED in the REF on 16-11-26; re-checked at Step 0):

| Need | Contract | Owner |
|---|---|---|
| Source list with families and staleness thresholds | `api/data/pair_trading/sources.json`, `sources.load()`, `sources.record_status(...)`, `SourceStatus` | 01, rows by each phase |
| Value envelope and its invariants | `api/models/pair_trading/common.py :: Sourced`, `Provenance` (incl. `fx_source_id`) | 01 |
| All section endpoints | REF section 10; listed at run time from `app.openapi()` under `/api/pair-trading/` | 01-08 |
| Gate lists | `api/tests/pair_trading/no_verdict.py` (word lists, closed `source_text` list, the `market_cap_rank` exception, section models, seeded requests) | 01, extended by each phase |
| Seeder runner and per-phase seeds | `api/scripts/seed_e2e_pair_trading.py`, `api/scripts/pair_trading_seed/<id>.py`, `web/e2e/.pair-trading-manifest.json` | 01, one call per phase |
| Owner-PC probes | `pair_trading_identity_probe.py` (01), `pair_trading_probe_bars.py` (02), `pair_trading_probe_activity.py` (04), `pair_trading_headline_accuracy.py` (05), `pair_trading_probe_supply.py` (06) | each phase |

How a source fails in this section (design basis for the injection, confirmed at Step 0.3): no request handler calls a provider (REF 10), so a failed source shows up in exactly two ways: its collection run recorded a failure through `sources.record_status` while its last good data stays in the store; or its store file is absent or unreadable. A stale source is one whose newest `observed_at` or `fetched_at` is older than its row's `stale_after_seconds`. The injection therefore writes status records and aged or removed store files under the seeded cache root, through the real writers, and never patches analytics or routers.

Registry rows this plan relies on (requested by this plan on 16-11-26, accepted by the contract owner and now in the registry): the tests `api/tests/pair_trading/test_probe_all.py` and `test_seed_section.py` for this phase's two modules, and the probe roll-up covering Phase 07's governance real-shape pin (REF 11.2 minimum) beside the probes of phases 01, 02, 04, 05 and 06. (superseded by Q1 = A, §11-12: no probe_all)

### Execution strategy (vc-agent-strategy-compare, Simple Mode, recorded 16-11-26)

| Signal | Present | Evidence |
|---|---|---|
| S1 multi-package (3+) | No | `api/` and `web/` |
| S2 schema/API surface | No | no endpoint, model or schema is added or changed |
| S3 3+ viable directions | No | the proof is specified by AC-19, AC-20 and REF 13 |
| S4 phase program | Yes | 9 phases |
| S5 depth requested | No | |
| S6 high-risk class | Yes | the probe roll-up calls real external sources from the owner's PC (trust boundary, venue budget) |
| S7 5+ files | Yes | 6 to 8 new files, one line in the seeder runner, one proposed-text file |

Score 3/7 (MEDIUM).

| Strategy | Agent count | Verdict |
|---|---|---|
| Sequential | 7 (one per loop step) | **Chosen.** The API tests, the seed and the E2E spec all depend on one injection module, and the supervised loop allows one writer; the work is small. |
| Parallel subagents | 1 + 3 (failure, wording, probes) + 1 merge = 5 for EXECUTE | What the score suggests. Rejected for EXECUTE: all three slices share `pair_trading_seed/section.py` and the seeded stack. Acceptable for read-only RESEARCH over the eight upstream reports if the owner allows subagents. |
| Workflow | P7 x A1 x I1 = 7 | Rejected: no workflow runner in this harness. |
| Agent team | M3 x R1 = 3 | Rejected: no mid-run coordination need; team tooling unavailable. |

Recommended: sequential, one agent per loop step, opus only for EXECUTE, sonnet elsewhere; EVL by an independent tester who was not the implementer of any phase's last fix. Cost guard not triggered. The owner confirms this before EXECUTE.

---

## Phase Completion Rules

A phase is NOT complete until:

1. **Integration Test** - Works with other system pieces
2. **Manual Test** - User can perform the action
3. **Data Verification** - Database/state changes confirmed
4. **Error Handling** - Failure cases handled gracefully
5. **User Confirmation** - User says "it works"

Status meanings:
- ⏳ PLANNED - Not started
- 🔨 CODE DONE - Written but not E2E tested
- 🧪 TESTING - Currently being tested
- ✅ VERIFIED - Tested AND confirmed working (user confirmed)
- 🚧 BLOCKED - Has issues

After each phase, document:
- [ ] What was tested manually
- [ ] Data verified in the store (show command + result)
- [ ] Errors encountered and fixed
- [ ] User confirmation received

---

## Entry Gate

- Freshness rules (added 07-12-26): the proof includes umbrella rules F-1..F-8 (`## Global Constraints` > "Freshness and platform rules for Phases 05-09", RFC-004/005): every Pair Trading page/chart appears in `/api/system/status` and `/api/freshness/summary` (`retry_allowed: false`, retry 409), `test_freshness_coverage_guards.py` and `freshness-coverage-guard.test.ts` green, live data root `<DataRoot>\cache`. PVL checks this.
- Phases 01-08 are ✅ VERIFIED (Phase 06 both stages), each with its report and its owner-PC probe record in the program folder.
- No supply family is below its real-data minimum without an owner decision on record (umbrella hard stop).
- This plan's `## Validate Contract` is written by vc-validate-agent (PVL). Today it is a placeholder, so EXECUTE is blocked.
- The owner said "ENTER EXECUTE MODE" for Phase 09.
- The Phase 09 registry rows are re-read at RESEARCH and still list the eight paths under Blast Radius.
- Every source the probe roll-up will call still has its approval record in `sources.json`; every venue host it calls still has its approved row in `budget_shares.json` (REF 9), valid for the day of the roll-up. Steps A-C and E need no provider call and do not wait for the owner's probe day.
- A work branch from the agreed base containing the VERIFIED commits of phases 01-08, with none of the unrelated modified files of the 16-11-26 checkout, and a saved test baseline for that commit (D-32).
- The program base commit (the commit Phase 01 branched from) is recorded in the Phase 01 report; it is the left side of the `/pairs` unchanged diff.

---

## Blast Radius

Exact list: `phase-blast-radius-registry.md`, section "Phase 09". Summary:

- New: `api/tests/pair_trading/test_section_source_failure.py`, `test_section_staleness.py`, `test_section_payload_no_verdict.py`, `test_probe_all.py`, `test_seed_section.py`; `api/scripts/pair_trading_seed/section.py`; `api/scripts/pair_trading_probe_all.py`; `web/e2e/pair-trading-section.spec.ts`. (superseded by Q1 = A, §11-12: no probe_all)
- Edited by transfer: `api/scripts/seed_e2e_pair_trading.py` (one explicit call, last in the chain).
- Phase-owned document in the program folder: `phase-09-proposed-context-text_REF_16-11-26.md` (proposed text only).
- Risk tier: RT3 plus Playwright for the automated part (tests and a seed over the shared seeded stack). The probe roll-up is an owner-PC step with real provider calls inside approved scopes and the venue budget; it registers no task and deploys nothing.
- Not touched: every production module of phases 01-08 (`api/data|analytics|models|routers/pair_trading/**`, `web/app|components|lib/pair-trading/**`), the gate lists file, `sources.json`, `web/playwright.config.ts`, `deploy/**`, `process/context/**`, `process/MASTER-PLAN.md`, the REF, the registry, the umbrella, everything in the registry's forbidden list, the perp lane.

---

## Implementation Checklist

Each step ends with its own test gate. A red result caused by another phase's code is not fixed here: record it, stop, report to the owner.

### Step 0 - Pre-phase research (RESEARCH loop step; present findings and STOP)

- [ ] 0.1 Read the eight VERIFIED reports. Build the section inventory from source, not from this plan: every `sources.json` row (id, family, `stale_after_seconds`, approval), every path under `/api/pair-trading/` from `app.openapi()`, every seeded request in `no_verdict.py`, every store directory under `cache/pair_trading/`, every probe script and its recorded output path. Record drift from the REF.
- [ ] 0.2 Map each source to the response fields it feeds (by `prov.source_id` and `prov.fx_source_id`) and to its store location, from a baseline run of the seeded stack. Sources with no value in any seeded response are a finding (the failure test could not see them) and go to the owning phase's seed.
- [ ] 0.3 Confirm the two failure forms and the stale form described in the Overview against each phase's code: how each analytics module reads status and age, whether any module keeps an in-process cache that would hide a store change from a running API (matters for Step E), and whether "now" is injectable. If a module cannot show a failure without a code change, stop and report.
- [ ] 0.4 Locate the web-side forbidden word list used by the vitest and E2E rendered-copy checks (Phase 01, Step F5 and G3) and confirm how it relates to `no_verdict.py`.
- [ ] 0.5 Read `web/playwright.config.ts` (workers, `fullyParallel`, webServer chain) to confirm Step E can run as its own invocation with serial tests and without a config edit.
- [ ] 0.6 Read each probe script's CLI, exit codes, output path and approval checks, so the roll-up calls them without changing them.
- [ ] 0.7 Record the test baseline. Present findings to the owner. PAUSE.

### Step A - Failure-injection seed

- [ ] A1. `api/scripts/pair_trading_seed/section.py` with the standard `seed(today) -> dict` and `check(facts) -> list[str]`, plus pure helpers used by the tests and the E2E spec: `baseline()`, `fail_source(source_id, *, since)` (records a failed run through `sources.record_status`; data untouched), `drop_store(source_id)` (moves that source's store files aside inside the seeded root), `age_source(source_id, *, by_seconds)` (rewrites that source's seeded rows through the real writers with older `observed_at` and `fetched_at`), `restore()`. Every helper refuses the real cache root and the real identity and source files (the `_guard` rule of the seeder runner).
- [ ] A2. `seed()` leaves the stack in the baseline state and writes into the manifest the inventory of Step 0.2: source ids with family, the fields and surfaces each feeds, and the seeded requests per endpoint. `check()` fails with the names unless every `sources.json` row of the seeded file has at least one fed value in a seeded response and a known store location, and the conversion source is among them.
- [ ] A3. A CLI on the same module (`python -m api.scripts.pair_trading_seed.section --fail <id> | --drop <id> | --age <id> | --restore`) for the E2E spec; same guard.
- [ ] A4. One explicit call added to `api/scripts/seed_e2e_pair_trading.py`, after every other phase's call.
- [ ] A5. `test_seed_section.py`: `check()` fails when a source has no fed value; each helper refuses the real root; `restore()` returns byte-identical responses to the baseline.
- [ ] A6. Run the touched test file - green.

### Step B - Each source failed in turn, and staleness (AC-20)

- [ ] B1. `test_section_source_failure.py`, parametrised over every row returned by `sources.load()` on the seeded file (not a typed list; a test asserts the parameter set equals the registry's ids and is not empty). The conversion source, the governance source, each publisher feed and each announcement venue are therefore included by construction.
- [ ] B2. For each source, in the recorded-failure form: every seeded request of every section endpoint returns 200; that source's `SourceStatus` is `unavailable` with `unavailable_since` set and `last_success_at` kept; every `Sourced` value whose `prov.source_id` or `prov.fx_source_id` is that source has state `source-unavailable`, keeps its last good value with `prov.observed_at` unchanged and has `unavailable_since`; every other `Sourced` value and every other source's status equals the baseline response exactly; all envelope invariants of REF 4 hold; no numeric field that was non-null in the baseline became `0`, and no value appears that the baseline did not have.
- [ ] B3. For each source, in the missing-store form: every seeded request still returns 200 (no 500); values from that source are a named missing state (`source-unavailable` with null value, or `unavailable-input` for a derived figure, with the reason naming the missing input); values from other sources equal the baseline. For the conversion source specifically: native bars remain, every US-dollar figure of that quote reads `conversion-unavailable`, a USD-quoted coin is unaffected, and no figure falls back to a factor of 1 (REF 8.6).
- [ ] B4. Derived figures: for a figure built from two sources (a pair ratio across two quotes, an unlock dollar measure, a conditions number), failing either input marks the figure and never returns a number computed from a substituted, carried or interpolated input. The expected state per figure is taken from the owning phase's plan and asserted by name.
- [ ] B5. `test_section_staleness.py`, parametrised over source families: rows aged to just under the family's `stale_after_seconds` read `ok`; just over read `stale` with the value and its date unchanged and the source status `stale`; other families unaffected. One case combines a stale source with a failed one and shows both marks independently. The threshold is read from the source row, never typed into the test.
- [ ] B6. Both modules use a module-level autouse fixture depending on `isolated_cache`; the `--setup-show` count check of all-tests.md rule 10 is recorded. No test reaches the network.
- [ ] B7. Run the two test files - green. A red case is a finding against the owning phase: record source, endpoint, field, expected and actual; stop.

### Step C - Full payload and schema no-verdict gate (AC-19)

- [ ] C1. `test_section_payload_no_verdict.py`, completeness first: every path under `/api/pair-trading/` in `app.openapi()` has at least one seeded request in `no_verdict.py`; every response model reachable from those paths is in the gate's model list; every field marked `source_text` in any schema is in the closed list and nowhere else. A path, model or marker missing from the lists fails by name.
- [ ] C2. Schema pass over the whole section at once: field names and enum and Literal values against the REF 13 lists; `market_cap_rank` appears on the universe coin model only and the exception list has exactly one entry with its reason.
- [ ] C3. Payload pass: every string value not marked `source_text`, in every seeded response, in the baseline state and in each failure and stale state of Step B (the unavailable and stale wording is site copy and is checked too).
- [ ] C4. Third-party fields: for each adapter family, the owning phase's projection fixture is re-run from here and no vendor judgment field name (score, sentiment, importance, flag and the like, as listed by each adapter) is present in any store file under the seeded root; the scan reads column and key names of the stores, not source code.
- [ ] C5. Planted-label check at section level: planting a forbidden field name on a copy of one model per phase, a forbidden enum value, and a forbidden payload word each turn the gate red; the same word inside a `source_text` field stays green; a verdict placed in a field falsely marked `source_text` turns it red through the closed list.
- [ ] C6. Word-list parity: the web-side list found at Step 0.4 and the `no_verdict.py` lists contain the same words (read as data; a difference fails with the missing words).
- [ ] C7. Run with the three existing guard tests - all green, existing guard files unmodified (`git diff --quiet` on them).

### Step D - Owner-PC probe roll-up (re-proves AC-3, AC-8, AC-11, AC-14, AC-16)

- [ ] D1. `api/scripts/pair_trading_probe_all.py`: runs the recorded probes in order, each as its own invocation with its own approval checks left intact, and writes one dated roll-up under `cache/pair_trading/probe_all/<YYYY-MM-DD>/` (`rollup.json` and `rollup.md`): per probe the command, exit code, output path, sources called, request count and budget use, and per criterion the facts listed in D2. It edits no reviewed file (`identity.json`, `sources.json`, `budget_shares.json`, tag rules, space map, `unlock_schedules/**`), refuses any probe whose source is not approved, stops at the first rate-limit response of a host, and supports `--dry-run` (lists what would be called, no network). (superseded by Q1 = A, §11-12: no probe_all)
- [ ] D2. What the roll-up records per criterion:

| Criterion | Probe | Recorded facts |
|---|---|---|
| AC-3 | `pair_trading_identity_probe.py` | differences between the live venue instrument lists and mapping and the reviewed `identity.json`; the three trap kinds re-checked on real rows (same-ticker different asset, rename with lineage, thousand-unit factor from a venue field); coins still `unverified` listed by name |
| AC-8 | `pair_trading_probe_activity.py` and the Phase 04 `-m integration` shape pins | each approved venue's real response shape matches the pinned fixture; measures a venue does not provide named; no cross-venue total in the real `/pair/activity` response |
| AC-11 | `pair_trading_headline_accuracy.py` on the stored hand-labelled sample | sample date and size; wrong tags on ambiguous coins (must be zero); correct and missed shares; whether the universe gained an ordinary-word ticker or name since the sample was labelled (if so the sample is incomplete: finding for the owner, who confirms new labels) |
| AC-14 | `pair_trading_probe_supply.py` (schedule part) and the newest daily archive | current schedule shape matches the pinned fixture; each kind present in real data named with one example coin; coins with "no unlock schedule in the source" listed by name; archive days present and missed days as recorded gaps |
| AC-16 | `pair_trading_probe_supply.py` (families) | per supply family: approved source, covered universe coins by name, the REF 12.4 minimum and whether it is met today; a family below its minimum is reported as such, never as "unavailable" |
| AC-17 real minimum (REF 11.2) | Phase 07 governance `-m integration` shape pin | real proposals present for at least 3 universe coins with reviewed spaces; the real response shape matches the pinned fixture |

- [ ] D3. Real-stack read, same day, from the owner's running API (store reads only): `/section` source statuses, the universe parity figure, and for each of the three views one response, recorded with their `generated_at`. Any source that is unavailable or stale at that moment is recorded with the exact wording shown. No failure is induced on the real stack.
- [ ] D4. `test_probe_all.py`: with fake probe commands, order, per-probe isolation (one probe failing does not hide the others' results), refusal for an unapproved source, stop on a rate-limit result, `--dry-run` making no call, and the roll-up never writing outside its dated folder. (superseded by Q1 = A, §11-12: no probe_all)
- [ ] D5. HARD STOP: the owner runs `pair_trading_probe_all.py` on the PC (real provider calls). The worker does not run it. The roll-up path is recorded in the report. A criterion whose live leg fails keeps this phase 🚧 BLOCKED and returns to its owning phase. (superseded by Q1 = A, §11-12: no probe_all)

### Step E - Whole-section E2E

- [ ] E1. `web/e2e/pair-trading-section.spec.ts`, tests in serial mode, run as its own Playwright invocation so no other spec sees an injected state.
- [ ] E2. Structure: the section nav has exactly three links (Screen, Pair, Timeline) and each opens; the headline side lane and the status panel are present beside all three; the coin drawer opens from the Screen list; no fourth view link exists; one selection (legs, narrative filter, anchor, timeframe, mode) set on Screen is still in effect on Pair and Timeline and after a reload.
- [ ] E3. Failure walk: for one representative source per family taken from the manifest (bars, conversion, activity, publisher, announcement, unlock, each supply family present, governance), the spec applies `--fail`, reloads, and checks on all three views: the page opens; the status panel shows that source as unavailable with its "since" time; the affected area shows "source unavailable since" with the last good value and its date; an unaffected area's text equals its baseline text; then `--restore`. The conversion source also gets the `--drop` form: US-dollar figures read "conversion unavailable", the BTC-relative same-quote case and a USD-quoted coin still show numbers.
- [ ] E4. Stale walk: one source aged past its threshold shows "stale" with the date on its area and in the status panel; `--restore` afterwards. The exhaustive every-source proof stays in Step B; E3 and E4 prove the wording reaches the screen.
- [ ] E5. Rendered-copy check over the whole section: visible text of the three views, the side lane, the status panel and the drawer, in the baseline and in each injected state, excluding `data-source-text` elements, contains no word from the forbidden lists.
- [ ] E6. `/pairs` unchanged: the spec opens `/pairs` and asserts its nav label, address and heading are the pre-program ones; `web/e2e/pairs.spec.ts` runs in the same gate with no edit.
- [ ] E7. If Step 0.3 found an in-process cache that hides store changes from the running API, the walk uses the smallest existing refresh path that phase provides; if none exists, stop and report (no test hook is added to production code by this phase).
- [ ] E8. Run `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-section` then `-- pairs` - green.

### Step F - Proposed text for the Master Planner (written, not applied)

- [ ] F1. `phase-09-proposed-context-text_REF_16-11-26.md` in the program folder, each block headed by its target file and marked "proposed, not applied":
  - `process/context/architecture.md`: the section's packages, stores under `cache/pair_trading/`, the collector and the one-shot jobs, the three views and shared surfaces.
  - `process/context/data-sources/all-data-sources.md`: one entry per approved source with host, scope, approval record reference and staleness threshold, and the sources rejected or left pending with the reason.
  - `process/context/tests/all-tests.md`: the section's test kinds, the seeder runner and manifest, the failure-injection helpers, the opt-in integration pins, and any Test Infra Improvement Notes collected across the nine reports.
  - `process/context/decisions.md`: proposed entries for the owner decisions actually taken (D-PT-2 collector placement, D-PT-4 retention, P-PT-FX conversion source, D-PT-5 if decided, identity and space-map reviews, any below-minimum supply family decision), each with date and the report that records it; the data-not-verdicts rule restated for this section with the single factual exception `market_cap_rank`.
  - `process/context/north-star.md` or `operating-instructions.md` only where a phase report recorded a needed note (for example retention above the "about 200 bars" note).
  - `deploy/README.md`: the scheduled tasks and launchers under `deploy/pair-trading/`, how to start, stop and check each, and what the owner backs up.
  - `process/MASTER-PLAN.md`: the program's row and status.
  - `phase-blast-radius-registry.md`: final status per phase row ("verified, files as listed" or the differences found).
- [ ] F2. Every statement in the proposed text cites the phase report or the roll-up it comes from. Nothing is asserted that was not recorded. The file is handed to the Master Planner at UPDATE PROCESS; this phase edits none of the target files.

### Step G - Final gates

- [ ] G1. Full gates once (Exit Gate).
- [ ] G2. AC roll-up table in the phase report: all 20 criteria, each with the gate that proved it, the phase, the commit and, for Hybrid ones, the roll-up path and date.

---

## Acceptance Criteria

| ID | Criterion | Proven by |
|---|---|---|
| P09-1 (AC-20) | With any one source failed, every section endpoint answers, that source's area reads "source unavailable since" with the last good data dated, other areas equal the baseline, and no value is fabricated, zero-filled or interpolated | `test_section_source_failure.py` over every registry row, both failure forms; E2E failure walk |
| P09-2 (AC-20) | A stale source reads "stale" with its date; others unaffected | `test_section_staleness.py`; E2E stale walk |
| P09-3 (AC-20, REF 8.6) | With the conversion source failed or missing, US-dollar figures read "conversion unavailable"; no peg or substitute rate is used | B3 conversion case; E3 `--drop` case |
| P09-4 (AC-19) | No verdict field name, enum value, payload value, third-party verdict field or rendered word anywhere in the section, in the baseline or in any failure or stale state; the gate covers every endpoint and model by construction and goes red on a planted label | `test_section_payload_no_verdict.py`; E5; three existing guards unchanged |
| P09-5 (AC-3, AC-8, AC-11, AC-14, AC-16 re-proved) | The live legs of the five Hybrid criteria pass on the owner's PC on one recorded day | `pair_trading_probe_all.py` roll-up (D5), reviewed by the owner (superseded by Q1 = A, §11-12: no probe_all) |
| P09-6 (AC-1, SPEC Out Of Scope) | `/pairs` keeps its name, address and content; no forbidden file changed since the program base | `pairs.spec.ts` unchanged and green; E6; `git diff --stat` on the forbidden list |
| P09-7 (program rule) | The workspace has exactly three views plus the headline side lane; one selection is shared by all three | E2; page-file count gate |
| P09-8 (charter) | Real approved-source data flows for every criterion: no area of the real stack is a blanket "unavailable" panel on the roll-up day, or the exception is named with its owner decision | D3 real-stack read; D2 minimum checks |
| P09-9 | Proposed context, decision-log and deploy text exists, cites its evidence, and no target file was edited by this phase | F1-F2; `git diff --stat` on `process/context`, `deploy/README.md`, `process/MASTER-PLAN.md` |

---

## Exit Gate

Run once, after the last edit, from the repo root (RT3 plus Playwright):

```bash
uv run --project api pytest api/tests/pair_trading -q
# Expected: all passed (includes the three section tests over every source and endpoint)

UV_FROZEN=1 uv run --project api pytest api/ -q
# Expected: no failure beyond the saved baseline

pnpm --filter web test
# Expected: no failure beyond the saved baseline

pnpm --filter web exec tsc --noEmit --incremental false
# Expected: exit 0

cd web && pnpm build:islands
# Expected: exit 0

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-section
# Expected: pass (own invocation, serial)

cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pair-trading-pair pair-trading-timeline pair-trading-headlines pair-trading-supply pairs narrative
# Expected: all pass; pairs.spec.ts and narrative.spec.ts unmodified

uv run --project api python -m api.scripts.pair_trading_probe_all --dry-run  # superseded by Q1 = A, §11-12: no probe_all
# Expected: exit 0; lists each probe and its approved sources; no network call

git ls-files "web/app/pair-trading/**/page.tsx" "web/app/pair-trading/page.tsx"
# Expected: exactly three files (page.tsx, pair/page.tsx, timeline/page.tsx)

git diff --stat <program-base>..HEAD -- api/routers/pairs.py api/models/pairs.py api/analytics/cointegration api/data/pairs_universe.json api/data/pairs_universe.py web/app/pairs web/components/pairs web/lib/api/pairs.ts web/lib/types/pairs.ts web/e2e/pairs.spec.ts api/analytics/attention api/data/attention api/data/ccxt_adapter.py api/data/cache.py api/data/freshness.py api/tests/analytics/test_no_verdict_symbols.py api/tests/routers/test_screener_no_verdict_contract.py api/tests/analytics/test_no_narrative_verdict_fields.py api/scripts/seed_e2e_cache.py api/scripts/seed_e2e_equities.py .github
# Expected: empty

git diff --stat <phase-base>..HEAD -- api/data/pair_trading api/analytics/pair_trading api/models/pair_trading api/routers/pair_trading web/app/pair-trading web/components/pair-trading web/lib process/context deploy process/MASTER-PLAN.md
# Expected: empty (this phase changes no production, context or deploy file)
```

- All checklist items checked, including D5 (owner-run roll-up) with its path and date in the report.
- The AC roll-up table lists all 20 criteria as proven, or names the one that is not and its owning phase.
- Independent tester re-ran the gates; the owner walked the three views on the PC and confirmed (User Confirmation).
- Phase report written to the report destination above; the proposed-text file handed to the Master Planner.

What green proves: on the seeded stack no single source failure or stale source breaks, blanks or falsifies any other area; the whole section carries no verdict; the five live-checked criteria held on one recorded day; `/pairs` is as it was. What it does not prove: behaviour under two simultaneous real outages beyond the one combined case, the correctness of any third-party schedule or label, or that sources will keep their shapes after the roll-up day.

---

## Blockers That Would Justify BLOCKED Status

- Any of phases 01-08 not VERIFIED; the validate-contract still a placeholder; no "ENTER EXECUTE MODE" from the owner.
- A source-failure, staleness or wording case is red because of another phase's code: this phase stops and the fix goes to the owning phase under its own loop; it is never patched or excused here.
- A source has no value in any seeded response, so its failure cannot be observed, and the owning phase's seed has not been extended.
- A module cannot show a failed or stale source without a production code change, or the running API hides store changes and offers no refresh path (Steps 0.3, E7).
- The owner has not run the probe roll-up, or a Hybrid criterion's live leg fails on the roll-up day.
- A supply family is below its real-data minimum with no owner decision on record.
- A source needed by a probe has lost its approval, or the venue budget share is no longer valid.
- A needed edit falls outside the Phase 09 registry rows.

---

## Phase Loop Progress

Orchestrator reads this before deciding which subagent to spawn next. The canonical 7-step inner loop
`R → I → P → PVL → E → EVL → UP` SKIPS SPEC (SPEC ran once in the outer program loop).

- [x] 1. RESEARCH — reports 01-08, umbrella, SPEC, registry, backlog and `main` `bf6ac2f6` read; findings in "Phase 09 Research Findings and Plan Supplement (10-12-26)" (full source inventory from a seeded run stays Step 0 at EXECUTE)
- [x] 2. INNOVATE — n/a: approach fixed by AC-19, AC-20, REF 13; open choices are owner questions Q1-Q7
- [x] 3. PLAN-SUPPLEMENT — section "Phase 09 Research Findings and Plan Supplement (10-12-26)" (10-12-26); next: owner answers, then PVL
- [x] 4. PVL — independent Opus validator 10-12-26 against `main` `bf6ac2f6`: `## Validate Contract (Phase 09, 10-12-26)` at the end of this plan, Gate: PASS (owner answers Q1-Q7 in supplement section 11); STOP for the owner
- [ ] 5. EXECUTE — only after the owner's "ENTER EXECUTE MODE" for Phase 09; all checklist items done; per-step test gates green
- [ ] 6. EVL — independent tester: all gates green; regression checked; EVL HANDOFF SUMMARY written
- [ ] 7. UPDATE PROCESS — phase report written, umbrella state updated, proposed text handed to the Master Planner, commit done; then STOP for the owner

**Validate-contract required before execute.** If step 4 (PVL) is unchecked or `## Validate Contract`
reads "(placeholder — vc-validate-agent writes this section before EXECUTE)", the orchestrator must
spawn vc-validate-agent first. A partial contract missing Plan updates applied / Execute-agent
instructions / Test gates is treated as a placeholder. This program is supervised: a written contract
is still not permission to execute.

---

## Touchpoints

- Created: the Phase 09 rows of `phase-blast-radius-registry.md` (listed under Blast Radius above); the proposed-text file in the program folder.
- Edited by transfer, own line only: `api/scripts/seed_e2e_pair_trading.py`.
- Read only: `api/data/pair_trading/sources.py`, `sources.json`; `api/models/pair_trading/**`; `api/tests/pair_trading/no_verdict.py`; every `api/scripts/pair_trading_seed/<id>.py`; the five probe scripts; `web/e2e/.pair-trading-manifest.json`; `web/playwright.config.ts`; `web/e2e/pairs.spec.ts`; the eight phase reports.
- Proposed text only, never edited: `deploy/README.md`, `process/context/**`, `process/MASTER-PLAN.md`, `phase-blast-radius-registry.md`.

---

## Public Contracts

- New: none visible to users or other packages. Internal: the seed helpers and CLI of `api/scripts/pair_trading_seed/section.py`; the owner-PC command `python -m api.scripts.pair_trading_probe_all` and its roll-up folder `cache/pair_trading/probe_all/<date>/`.
- Unchanged: every route, response, page and env name of the section and of the rest of the site; `/pairs`; the gate lists (read, not edited); the three existing guard tests.
- Standing rule this phase asserts for the future: a new source row or a new path under `/api/pair-trading/` without a seeded value and a gate-list entry turns the section tests red.

---

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| `test_section_source_failure.py`: source-failure scenario, each source of the registry failed in turn on the seeded stack (recorded-failure and missing-store forms, incl. the conversion source) | Fully-Automated | AC-20 |
| `test_section_staleness.py`: stale timestamp case per source family, boundary on each side of the threshold | Fully-Automated | AC-20 |
| `pair-trading-section.spec.ts` failure and stale walks on the three views | Fully-Automated | AC-20 (wording on screen; other areas unaffected) |
| `test_section_payload_no_verdict.py`: completeness of the gate lists, schema pass, payload pass in every state, third-party fields, planted-label check, word-list parity | Fully-Automated | AC-19 |
| `pair-trading-section.spec.ts` rendered-copy check over all views and shared surfaces, in every injected state | Fully-Automated | AC-19 |
| Three existing guard tests unmodified and green | Fully-Automated | AC-19 (existing checks extended, not lowered) |
| Owner-PC `pair_trading_probe_all.py` roll-up: identity matrix | Hybrid | AC-3 (re-proved) (superseded by Q1 = A, §11-12: no probe_all) |
| Roll-up: per-venue activity shapes | Hybrid | AC-8 (re-proved) |
| Roll-up: headline accuracy on the stored labelled sample, ambiguous-coin coverage re-checked | Hybrid | AC-11 (re-proved) |
| Roll-up: current schedule shape, kinds, coins without a schedule | Hybrid | AC-14 (re-proved) |
| Roll-up: supply families against their real minimums | Hybrid | AC-16 (re-proved) |
| `pairs.spec.ts` unchanged and green; `/pairs` assertion in the section spec; forbidden-list diff empty | Fully-Automated | AC-1; SPEC Out Of Scope |
| Section spec structure scenario; page-file count | Fully-Automated | three-view rule (umbrella definition of done 4) |
| `test_seed_section.py`, `test_probe_all.py` | Fully-Automated | AC-20 and Hybrid legs (the proof tools themselves are tested) (superseded by Q1 = A, §11-12: no probe_all) |

Manual test for the owner after EVL: open the three views over Tailscale with two legs chosen; read the status panel; pick three figures of your choice and read each one's source and date; open `/pairs` and confirm it is as before; read the roll-up summary and the proposed context text.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-09-integrated-proof_PLAN_16-11-26.md`
- Last completed step: PVL (10-12-26)
- Validate-contract status: written — `## Validate Contract (Phase 09, 10-12-26)` (end of plan), Gate: PASS
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; `phase-01-identity_PLAN_16-11-26.md` (format); the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, and the reports of phases 01-08.
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-09-integrated-proof_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Open items a fresh agent must check first: that phases 01-08 are VERIFIED; the program base commit recorded by Phase 01; that every probed source still has its approval.
- Next step: when phases 01-08 are VERIFIED and the owner opens Phase 09, spawn the research agent for RESEARCH (Step 0). Do not skip PVL; do not execute without the owner's "ENTER EXECUTE MODE" for Phase 09 (RIPER-5).

---

## Validate Contract

Superseded: see `## Validate Contract (Phase 09, 10-12-26)` at the end of this plan.

---

## Phase 09 Research Findings and Plan Supplement (10-12-26)

Loop steps 1 (RESEARCH) and 3 (PLAN-SUPPLEMENT); INNOVATE n/a (the proof is fixed by AC-19, AC-20, REF 13 and the owner questions below). Read: this plan incl. the 07-12-26 Entry Gate freshness line (F-1..F-8), the umbrella (Global Constraints F-1..F-8, Program Goal Charter, Acceptance Criteria Coverage), the frozen SPEC (AC-1..AC-20), the reports of phases 01-08, the registry (Phase 09 rows, Dependencies), the backlog notes, and `main` `bf6ac2f6` (scripts, specs, `sources.json`, `pyproject.toml`). No code, test or network call was run for this section. This section adds to the plan; where it differs from Steps A-G above, this section governs after the owner's answers.

### 1. Entry gate status (10-12-26)

- Phases 01-08 ✅ VERIFIED (07 on 10-12-26), each with a report in the program folder: **met**.
- Freshness line (F-1..F-8): every Pair Trading page is registered (`serves_sections` incl. `/pair-trading/timeline` since Phase 07); guard tests green at Phase 07 EVL. To re-check live in step R4 below.
- Supply families below minimum: B-1, B-2, B-4, B-5 not built with owner decision on record (Phase 06, no approved source): **met by decision**.
- Validate Contract: placeholder (PVL pending). Owner "ENTER EXECUTE MODE" for Phase 09: not given.
- Probe approvals: every probed source still `approved` in `sources.json` on `bf6ac2f6`; perp bar and perp activity rows (`binance-usdm`, `bybit-linear`, `hyperliquid-perp`, `*-activity`) remain `pending`, so no probe may call them.

### 2. Drift from this plan (found at RESEARCH)

| # | Plan assumption | Reality on `main` `bf6ac2f6` | Effect |
|---|---|---|---|
| R9-1 | Probe for AC-14 = `pair_trading_probe_supply.py` (schedule part) | That script probes only `bybit-margin` and `coingecko-treasury`; schedules are proven by `pair_trading_unlock_review.py check` and the daily archive | AC-14 live leg = curated-file check + newest archive day, not a probe |
| R9-2 | Phase 07 governance `-m integration` real-shape pin | Dropped by CR-P07-3: governance reads Phase 05b stored Snapshot items, no adapter, no pin; REF 11.2 minimum was proven on real data in the 2026-12-10 owner preview (ARB, AAVE, UNI) | AC-17 live leg = live `/timeline` read, not a probe |
| R9-3 | Universe 74 coins | Phase 07 preview shows 72 coins | AC-2 parity is snapshot-relative; re-read live parity (R5) |
| R9-4 | `pair_trading_probe_all.py` roll-up wraps five probes | Probes exist with differing CLIs (`--cg0/--cg6`, `--source`, `--cache-root`); some need a data copy, not the live root | See Q1: run them from a runbook instead of building a wrapper (superseded by Q1 = A, §11-12: no probe_all) |
| R9-5 | Program base for the `/pairs` diff recorded by Phase 01 | Phase 01 baseline commit `149a6c91` (report) | Use as `<program-base>` |
| R9-6 | Seeded E2E deterministic | Backlog `e2e-seed-time-of-day-drift_NOTE_09-12-26.md`: seed windows drift with the clock | Run E2E away from UTC day edges; a drift failure is a known gap, not a Phase 09 fix |

### 3. AC-by-AC proof table

Status: **proven** = automated proof + owner confirmation, no open item; **proven-with-gap** = proven at the decided scope, a recorded limitation remains; **open** = Phase 09 must still produce the proof.

| AC | Phase / evidence | Status | Gap or what 09 adds |
|---|---|---|---|
| AC-1 nav + `/pairs` untouched | 01 nav scenario, `pairs.spec.ts` unchanged; every phase E2E | proven | 09: forbidden-path diff from `149a6c91`, `pairs.spec.ts` in the final E2E run |
| AC-2 coin list = narrative eligible | 01 G7 parity 74 = 74 `match: true` | proven | 09 R5: re-read live parity (universe now 72, R9-3) |
| AC-3 checked identity | 01 identity matrix, 02 probe v2, G6 registry review | proven-with-gap | every perp market `unverified` (perp sources pending, B-e); live re-run in R6 |
| AC-4 anchors 0%, hand values | 03 golden tests, E2E | proven | — |
| AC-5 late start, gaps, counts | 03 golden tests, E2E | proven | — |
| AC-6 ratio only on joint bars | 04 golden tests, E2E | proven-with-gap | K7 two-quote US-dollar case proven on the seed only (no real cross-quote pair) |
| AC-7 three separate figures | 04 golden tests, E2E | proven | — |
| AC-8 activity per exchange | 04 CG0/CG6 owner-PC probes, shape pins | proven-with-gap | perp activity sources pending; CoinGecko activity has no history; `basis` unit not pinned; live re-run in R6 |
| AC-9 per-leg evidence panel | 07 `test_evidence*`, pair E2E, owner preview 2026-12-10 | proven-with-gap | curation 21 of ~74 coins: most legs read "no unlock schedule in the source" (correct state, thin coverage) |
| AC-10 feed refresh | 05b side lane, E2E, owner preview | proven | — |
| AC-11 tagging accuracy on a real sample | 05b rules approved (rules hash `8de3da87`), committed sample | **open** | real 500-title sample collected, not evaluated (owner: collect now, evaluate later); see Q2 |
| AC-12 three empty states | 05a/05b tests, E2E | proven-with-gap | `sec-submissions` off until CIKs; `status-optimism` pending; `gdelt-crypto` rate-limited (24 h marker): shown as named states, by design |
| AC-13 unlock size measures | 06 golden tests, E2E | proven | — |
| AC-14 kinds, no-schedule list | 06 Stage 1/2a, curated file `check` 21 effective | proven-with-gap | coverage 21 of ~74 coins (B03-B08 open); XRP current statements later (B-k) |
| AC-15 revisions, reconstructed | 06 Stage 1/2a tests | proven | archive days only from 2026-11-27 (B01b from 2026-11-29) |
| AC-16 supply families named | 06 Stage 2b (Bybit borrow, CoinGecko row 8), owner-PC probes | proven-with-gap | staking, exchange balances, labelled wallets, buyback/burn not built (no approved source, owner decision) |
| AC-17 timeline | 07 tests, E2E, owner preview (governance ARB/AAVE/UNI; HBAR 3, ENA 4 events) | proven | REF 11.2 minimum met on real data |
| AC-18 conditions numbers | 08 golden tests, E2E, owner preview | proven-with-gap | CoinGecko strip parts not yet viewed on the live page; HYPE/GRAM 1d too short for the 200-bar average; ~9 Bybit-only coins lack trade count |
| AC-19 no verdict anywhere | per-phase gate lists and guards (01-08) | **open** | whole-section proof (all endpoints, all states, rendered copy, planted-label) is Phase 09's |
| AC-20 one source failed or stale | per-phase failure cases (each phase's own sources) | **open** | every registry source failed in turn + stale per family over the whole section is Phase 09's |

Counts: **9 proven**, **8 proven-with-gap**, **3 open** (AC-11, AC-19, AC-20).

Operational gaps outside the ACs (recorded, not Phase 09 work): B-i cold `/collection` (~8-10 s vs 10 s web timeout); B-m screener reads Pair Trading bars; e2e seed time-of-day drift; `api-restart-after-merge` (sync-main does not restart `mysite-api`); `live-checkout-untracked-blocks-sync` (new 10-12-26); `budget-processes-flake`; `uvicorn-log-valueerror`; `supply-e2e-off-windows-skip`.

### 4. What Phase 09 must still produce

1. **AC-20 and AC-19 whole-section tests** (Steps A-C, E as written; registry rows unchanged): `pair_trading_seed/section.py` + one seeder-runner line, `test_section_source_failure.py`, `test_section_staleness.py`, `test_section_payload_no_verdict.py`, `test_seed_section.py`, `pair-trading-section.spec.ts`. Parameter sets come from `sources.load()` and `app.openapi()`; pending/rejected rows are included as "never collected" cases, not skipped.
2. **AC-11 evaluation** on the real 500-title sample (owner labels; `pair_trading_headline_accuracy.py` reports correct/missed shares and zero wrong tags on ambiguous coins), per Q2.
3. **Integrated owner-PC run on live data** (section 5) with its record in the report.
4. **Full gate run once** incl. full `pytest api/` against the saved baseline, and all Pair Trading E2E specs.
5. **Phase report** with the 20-row AC roll-up (section 3 updated with evidence paths) and the proposed context text (Step F, proposal only).

### 5. Integrated owner-PC run (live data; read-only except owner-run probes)

`$API` = the live API base the owner uses on the PC; `$WEB` = the live web base. Agents never run anything in the live checkout; read-only HTTP reads are fine, probes are owner-run (HARD STOP) from a worktree on `main` with `--cache-root` pointing at a copy where the script requires it.

| Step | Command / action | Records |
|---|---|---|
| R1 sync state | `git -C <live checkout> log -1 --format=%h` (owner) and the last `sync-main` log line | live commit = `main` head; no "skipped: not clean" |
| R2 section status | `curl -s $API/api/pair-trading/section` | every source status; any `unavailable`/`stale` with exact wording |
| R3 views | `curl -s "$API/api/pair-trading/screen?..."`, `/pair?...`, `/timeline?...`, `/evidence?...`, `/headlines`, `/conditions` (one seeded-like request each, two real legs) | `generated_at`, HTTP 200, no blanket unavailable panel (P09-8) |
| R4 freshness (F-1..F-8) | `curl -s $API/api/system/status`; `curl -s $API/api/freshness/summary`; one `POST` retry on a Pair Trading dataset expecting 409 | every Pair Trading page present, `retry_allowed: false`, retry 409 |
| R5 parity | `curl -s $API/api/pair-trading/universe` | count and `match: true` vs the narrative snapshot (AC-2) |
| R6 probes (owner) | `uv run --project api python -m api.scripts.pair_trading_identity_probe --sleep 15`; `... pair_trading_probe_activity --cg0` and `--cg6`; `... pair_trading_probe_supply --source bybit-margin` and `--source coingecko-treasury`; `... pair_trading_probe_headlines --cache-root <copy> --phase 05b`; `uv run --project api pytest api/tests/pair_trading -m integration -q` | AC-3, AC-8, AC-16 live legs; report paths |
| R7 schedules | `uv run --project api python -m api.scripts.pair_trading_unlock_review check`; list newest archive day under `<DataRoot>\cache\pair_trading\` | AC-14: effective entries, no-schedule coins by name, archive gaps |
| R8 budget | `curl -s $API/api/pair-trading/collection` -> CoinGecko `month_used` (December) | `month_used` vs 9,500 cap; projected month at the steady 8,336 rate; probes in R6 run only if `month_used` + probe calls stays <= 9,000 |
| R9 owner walk | open `$WEB/pair-trading`, `/pair-trading/pair`, `/pair-trading/timeline`, `/pairs` over Tailscale, two legs chosen | User Confirmation |

### 6. Full gate run (once, after the last edit, worktree on `main` + Phase 09 commits)

Exit Gate above, plus: `UV_FROZEN=1 uv run --project api pytest api/ -q` once (about 57 min single process; baseline `f1512e4c` 7106 / 34 / 13 / 2 pre-existing failures, refreshed at the Phase 09 branch start); `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pair-trading-pair pair-trading-timeline pair-trading-headlines pair-trading-supply pair-trading-section pairs` (Phase 07 base: 53 passed without the section spec). Freshness guards: `uv run --project api pytest api/tests/tooling_guards -q`; `pnpm --filter web test -- freshness-coverage-guard`.

### 7. What Phase 09 must NOT build

No new feature, endpoint, model, view, view link, source row, budget row, collector job, scheduled task or UI change; no fix in another phase's files (a red case goes back to its owning phase); no edit to `process/context/**`, `deploy/**`, `MASTER-PLAN.md`, REF or registry (proposed text only); no change to `sync-main.ps1` (backlog only); no call to a `pending` or `rejected` source; no work in the live checkout.

### 8. Ordered steps

1. Owner answers Q1-Q7; PVL writes the Validate Contract.
2. Branch `claude/pair-trading-p09-proof` from `main`; save baseline (pair_trading + guards; vitest; E2E Pair Trading set).
3. Step 0 inventory from source (sources, endpoints, seeded requests, stores) recorded in the report.
4. Step A seed module + runner line (TDD: `test_seed_section.py` first).
5. Step B failure and staleness tests; a red case stops and goes to the owning phase.
6. Step C payload no-verdict gate.
7. Step E section E2E (serial, own invocation).
8. Full gate run (section 6); push; PR; CI green.
9. Owner-PC integrated run R1-R9 and AC-11 evaluation (HARD STOP, owner).
10. EVL by an independent tester; Step F proposed text; report with the AC roll-up; owner User Confirmation.

### 9. Blast radius (expected tiny)

Phase 09 registry rows only: 5 test files, 1 seed module, 1 E2E spec, one line in `seed_e2e_pair_trading.py`, the proposed-text file and the report. If Q1 = A, `pair_trading_probe_all.py` and `test_probe_all.py` are dropped from the rows (registry change by the contract owner at PVL). No production module, no live restart needed after merge (test-only change: no `mysite-api` restart, no collector restart).

### 10. Owner questions (recommended option first)

- **Q1 Probe roll-up script.** A (recommended): no `pair_trading_probe_all.py`; run the existing probes from the R6 runbook and record paths in the report (less new code, no wrapper over scripts with differing CLIs). B: build the roll-up as planned.
- **Q2 AC-11 (real 500-title sample).** A (recommended): evaluate it inside Phase 09 (owner labels the ambiguous-coin titles; script records correct/missed shares, zero wrong tags required); **blocks VERIFIED** because the SPEC makes it required evidence. B: accept as a dated known gap and close the program without it.
- **Q3 Gaps accepted as known (do not block VERIFIED).** A (recommended): accept and record: `sec-submissions` CIKs, `status-optimism` pending, GDELT rate limit, two-quote US-dollar case seed-only, curation 21 of ~74 coins (B03-B08 continue outside the program), perp sources pending, supply families without a source, B-i, B-m, e2e seed drift, api-restart and untracked-sync process gaps. **Blocking**: AC-11 (Q2), AC-19 and AC-20 tests green, a live source `unavailable` on the run day without a named reason. B: make curation coverage a blocker (would hold the program for B03-B08).
- **Q4 Full pytest.** A (recommended): run `pytest api/` once at EVL on the owner PC against a baseline saved at branch start; only failures beyond the baseline block. B: rely on PR CI `api — pytest` only.
- **Q5 CoinGecko budget during probes.** A (recommended): read `month_used` first (R8); run R6 CoinGecko probes only if `month_used` + their calls <= 9,000 of 9,500, else move them to the next month's first days. B: run regardless.
- **Q6 Proposed context text (Step F).** A (recommended): keep, proposal only, handed to the Master Planner. B: drop it.
- **Q7 Execution strategy.** A (recommended): sequential, one agent per loop step, Opus for EXECUTE (owner rule: Opus only), independent EVL tester. B: parallel subagents for Steps B/C (shared seed module makes this risky).

### 11. Owner answers (2026-12-10)

- **Q1 = A.** No `pair_trading_probe_all.py` and no `test_probe_all.py`; the existing probes run from a written runbook (`phase-09-owner-pc-runbook_10-12-26.md`, process folder).
- **Q2/Q3 = A.** VERIFIED is blocked only by: AC-11 evaluated on the real sample; AC-19 and AC-20 tests green; no live source `unavailable` on the run day without a named reason. Every other gap in section 3 and the operational list is accepted and recorded as a known gap.
- **AC-11 procedure (owner).** Population: the 827 real headlines in the live store on 2026-12-10, read from a read-only copy of `items-2026-12.json`; 500 drawn at random with a fixed seed. The owner checks a table of 50 random rows (title + tags); the agent labels the other 450 against the reviewed rules (hash `8de3da87`); report correct/missed shares per the SPEC threshold.
- **Q4 = A.** Full `pytest api/` once, against a baseline saved at branch start.
- **Q5 = A.** CoinGecko probes only while `month_used` + probe calls <= 9,000 of 9,500.
- **Q6 = A.** Context text as a proposal only. **Q7 = A.** One agent per step, Opus only, independent EVL.

### 12. Reconciled ordered steps (supersedes section 8; Steps A-C, E, F above stand; Step D and `probe_all` are replaced by S7/S9)

| # | Step | Writes | Gate |
|---|---|---|---|
| S0 | Main (contract owner) updates the Phase 09 registry rows: drop `pair_trading_probe_all.py`, `test_probe_all.py`; add the AC-11 rows of S6 and the runbook. HARD STOP until done | registry (Main) | rows read back |
| S1 | Branch `claude/pair-trading-p09-proof` from `main`; save baseline B9 (section V2 of the contract) | `phase-09-baseline_10-12-26.md` | numbers recorded |
| S2 | Step 0 inventory from source (sources, endpoints, seeded requests, stores; 0.1-0.6) | report draft | findings recorded |
| S3 | Step A seed module + one runner line (TDD: `test_seed_section.py` first) | `pair_trading_seed/section.py`, `seed_e2e_pair_trading.py` (1 line), `test_seed_section.py` | file green |
| S4 | Step B failure + staleness | `test_section_source_failure.py`, `test_section_staleness.py` | files green; a red case stops (owning phase) |
| S5 | Step C payload no-verdict | `test_section_payload_no_verdict.py` | green with the 3 guards unmodified |
| S6 | AC-11 tooling (offline, TDD): `api/scripts/pair_trading_headline_sample.py` + `api/tests/pair_trading/test_headline_sample.py` | 2 files | file green |
| S7 | Step E section E2E (serial, own invocation) | `web/e2e/pair-trading-section.spec.ts` | spec green |
| S8 | Full gate run once (contract V4); push; PR; CI green | - | all gates |
| S9 | Owner-PC runbook R1-R9 (read-only live reads; owner-run probes on a copy) + AC-11 draw, owner table, agent labels, measure | runbook, records, sample fixture, owner table | HARD STOP (owner) |
| S10 | Independent EVL (Opus, not the implementer); Step F proposed text; report with 20-row AC roll-up; owner User Confirmation | report, proposed-text REF | EVL PASS |

**AC-11 script (S6), exact reads and writes.**
- Reads only `--copy <path>`: a file the owner copies first (`Copy-Item <DataRoot>\cache\pair_trading\headlines\items-2026-12.json <worktree>\..\p09-ac11\items-2026-12.json`). It refuses any path under the live cache root (`cache.cache_root()` resolved and `<DataRoot>\cache`), opens it read-only, and keeps per item only `id`, `title`, `url`, `publisher_id` (as `source_id`), `published_at`, `first_seen_at` and `coins[].coin_id/rule/matched_text` (the stored tags). The store keeps no body (`headline_store.FIELDS`); none is read.
- `draw --seed 20261210 --n 500`: `random.Random(seed).sample` over items sorted by `id`; writes `api/tests/pair_trading/fixtures/headlines/accuracy/real_sample_2026-12.json` (`kind: "real"`, `note` with copy sha256, population size, seed, date, rules hash; `items` with `title`, `url`, `source_id`, `stored_tags`, `labels: null`) and the owner table `process/features/pair-trading/active/pair-trading_16-11-26/phase-09-ac11-owner-table_10-12-26.md`: 50 rows drawn from the 500 with `Random(seed+1)`, columns # / title / publisher / tags (rule, matched text) / "about these coins (owner)". If the 500 miss an ordinary-word coin with titles in the population, the gap is printed and recorded (SPEC: the sample "includes every universe coin whose ticker or name is an ordinary word"); those titles are added as a named stratum, not silently.
- `merge`: reads the owner-filled table and the agent label file into `labels`; the agent labels the 450 from the title alone (which coins the title is about, per the reviewed rules' coin names/tickers), without looking at the stored or produced tags (05b Q-B8 "labels drafted without the tagger output"); the owner's 50 are compared with the agent's own blind labels for the same 50 and the agreement is reported.
- Measure: existing `pair_trading_headline_accuracy --sample-dir <dir with the real sample only>`; no live write; the only outputs are the committed fixture, the owner table and the report.
- Threshold (SPEC AC-11): the SPEC sets **no pass mark** for the correct/missed shares; they are recorded with date and size. The pass condition is `wrong_on_ordinary_word_coins == []`. Stored `coins` vs re-tagged titles differences (source-tag rules need tags the store does not keep) are listed, not hidden.

---

## Validate Contract (Phase 09, 10-12-26)

**Status:** written by PVL (independent Opus validator, 10-12-26) against `main` `bf6ac2f6` + this plan incl. sections 1-12. Read-only: no source edit, no test, no network.

### V1. AC proof steps (remaining)

| AC | Proof step | Command |
|---|---|---|
| AC-20 | S3-S4: every `sources.load()` row failed (recorded + missing-store) and aged per family | `uv run --project api pytest api/tests/pair_trading/test_section_source_failure.py api/tests/pair_trading/test_section_staleness.py api/tests/pair_trading/test_seed_section.py -q` |
| AC-20 (screen) | S7 | `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-section` |
| AC-19 | S5 + S7 rendered copy | `uv run --project api pytest api/tests/pair_trading/test_section_payload_no_verdict.py api/tests/analytics/test_no_verdict_symbols.py api/tests/routers/test_screener_no_verdict_contract.py api/tests/analytics/test_no_narrative_verdict_fields.py -q`; `git diff --quiet bf6ac2f6 -- <the 3 guard files>` |
| AC-11 | S6 + S9 | `uv run --project api pytest api/tests/pair_trading/test_headline_sample.py api/tests/pair_trading/test_headline_accuracy.py -q`; `uv run --project api python -m api.scripts.pair_trading_headline_sample draw --copy <copy> --seed 20261210 --n 500`; `... merge ...`; `uv run --project api python -m api.scripts.pair_trading_headline_accuracy --sample-dir <real-only dir>` -> `wrong_on_ordinary_word_coins: []`, shares + size + date in the report |
| AC-1 | `/pairs` unchanged | `git diff --stat 149a6c91..HEAD -- <Exit Gate forbidden list>` empty; `pairs.spec.ts` in V4 E2E |
| AC-2, 3, 8, 14, 16, 17 live legs | S9 R5, R6, R7, R3 | runbook commands (V5) |
| Proven / proven-with-gap ACs | no new proof; section 3 rows carried into the report with evidence paths | - |

### V2. Baseline to save (S1, on the branch-start commit; file `phase-09-baseline_10-12-26.md`)

`uv run --project api pytest api/tests/pair_trading api/tests/tooling_guards -q`; `pnpm --filter web test`; `pnpm --filter web exec tsc --noEmit --incremental false`; Pair Trading E2E set (V4 line 7 minus `pair-trading-section`); full `UV_FROZEN=1 uv run --project api pytest api/ -q` once (single process, ~57 min; last known `f1512e4c` 7106 / 34 / 13 / 2 pre-existing failures `test_browser_session.py::test_real_reddit_day_guard_cli_vs_worker_atomic_and_survives_restart`, `test_seed_narrative_fixture.py::test_seed_writes_what_the_manifest_says_via_the_real_readers`). Phase 07 EVL reference: pair_trading+guards 1732/1, vitest 1037, E2E 53.

### V3. F-1..F-8 and scope checks

- F-rules: every Pair Trading page/chart in `/api/system/status` and `/api/freshness/summary` with `retry_allowed: false`, retry -> 409; `test_freshness_coverage_guards.py` and `freshness-coverage-guard.test.ts` green and unmodified; live data root `<DataRoot>\cache` (`C:/Users/jamir/AppData/Local/my_site/data/cache`). Phase 09 adds no page, chart, dataset or job, so no guard line is needed.
- No new feature: no endpoint, model, view, source/budget row, collector job, scheduled task, UI change; `git diff --stat <branch-base>..HEAD -- api/data/pair_trading api/analytics/pair_trading api/models/pair_trading api/routers/pair_trading web/app web/components web/lib process/context deploy process/MASTER-PLAN.md .github` empty.
- No call to a `pending`/`rejected` source; no work, pull, restart or write in the live checkout or live cache.

### V4. Ordered gates (once, after the last edit; S8)

1. `uv run --project api pytest api/tests/pair_trading api/tests/tooling_guards -q` - no failure beyond B9
2. `UV_FROZEN=1 uv run --project api pytest api/ -q` - once; no failure beyond B9 (Q4)
3. `pnpm --filter web test` - no failure beyond B9 (incl. `freshness-coverage-guard`)
4. `pnpm --filter web exec tsc --noEmit --incremental false` - 0
5. `cd web && pnpm build:islands` and `cd web && pnpm build` - 0
6. `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-section` - pass (own invocation, serial)
7. `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e -- pair-trading-screen pair-trading-pair pair-trading-timeline pair-trading-headlines pair-trading-supply` - no failure beyond B9 (run away from UTC day edges, R9-6). The `pairs` filter here meant the Pair Trading specs; `web/e2e/pairs.spec.ts` (the RFC-005 cointegration `/pairs` feature) is not in the seeded stack's `testMatch` (stale fixture date, backlog `pairs-spec-stale-fixture_NOTE_11-12-26.md`); `/pairs` unchanged is proven by the section spec and the Exit Gate diff (11-12-26)
8. `git ls-files "web/app/pair-trading/**/page.tsx" "web/app/pair-trading/page.tsx"` - exactly 3
9. Both `git diff --stat` checks of the Exit Gate (`<program-base>` = `149a6c91`) and V3 - empty
10. Plan validators: `validate-plan-artifact.mjs`, `validate-phase-stub.mjs` (this plan); `validate-umbrella-artifact.mjs`, `validate-umbrella-state.mjs` (umbrella)
11. PR CI green on the exact head SHA

### V5. Owner-PC integrated run (S9; live data read-only; exact commands in the runbook)

Setup (owner, PowerShell): worktree on the merged `main`; `$copy = "C:\Users\jamir\Documents\p09-copy\cache"`; `robocopy C:\Users\jamir\AppData\Local\my_site\data\cache $copy /E /COPY:DAT /DCOPY:T`; `$env:SCREENER_CACHE_ROOT = $copy` for every probe (identity, activity, supply, bars write reports under the cache root, so they must point at the copy); `$API`/`$WEB` = live bases.
- R1 `git -C C:\Users\jamir\Documents\my_site log -1 --format=%h` + last `sync-main` log line = `main` head, no "skipped".
- R2-R3 `curl.exe -s $API/api/pair-trading/section`; `/universe`, `/screen`, `/pair?...`, `/pair/activity`, `/pair/context`, `/timeline`, `/evidence`, `/headlines`, `/conditions`, `/conditions/market`, `/supply/unlocks`, `/supply/coverage`, `/supply/evidence`, `/collection` with two real legs: HTTP 200, `generated_at`, every `unavailable` source with its named reason (Q3 blocker otherwise).
- R4 `curl.exe -s $API/api/system/status`; `curl.exe -s $API/api/freshness/summary`; one guarded retry POST on a Pair Trading dataset -> 409.
- R5 `/universe` parity `match: true` (count vs narrative snapshot).
- R8 first: `/collection` CoinGecko `month_used`; CoinGecko probes (`probe_activity --cg0/--cg6`, `probe_supply --source coingecko-treasury`) only if `month_used` + their calls <= 9,000 (Q5), else deferred and recorded.
- R6 `uv run --project api python -m api.scripts.pair_trading_identity_probe --sleep 15`; `... pair_trading_probe_activity --cg0` / `--cg6`; `... pair_trading_probe_supply --source bybit-margin` / `--source coingecko-treasury`; `... pair_trading_probe_headlines --cache-root $copy --phase 05b`; `uv run --project api pytest api/tests/pair_trading -m integration -q`.
- R7 `uv run --project api python -m api.scripts.pair_trading_unlock_review check`; newest archive day under the live `pair_trading` folder (list only).
- AC-11: `Copy-Item` of `items-2026-12.json` into `..\p09-ac11\`, then the S6 commands; owner fills the 50-row table.
- R9 owner walk of `$WEB/pair-trading`, `/pair-trading/pair`, `/pair-trading/timeline`, `/pairs`: User Confirmation.

### V6. Post-steps

PR merge only under the standing merge gates; test/process-only change, so no `mysite-api`/collector restart; after merge CI on the merge SHA; `sync-main` brings the live checkout forward (no agent action there); umbrella Current Execution State + Program Net Gate updated at UPDATE PROCESS; Step F proposed text handed to Main; known gaps (section 3 + operational list) recorded in the report.

### Findings

| # | Sev | Finding | Resolution in this contract |
|---|---|---|---|
| PVL-09-1 | High | The AC-11 tooling and runbook are outside the Phase 09 registry rows (Q1 also drops `probe_all`/`test_probe_all`) | S0: Main updates the rows before EXECUTE (HARD STOP) |
| PVL-09-2 | Medium | Owner asked for precision/recall "per the SPEC threshold": SPEC AC-11 sets none for the shares; the only pass mark is zero wrong tags on ordinary-word coins | Shares recorded with size/date; gate = `wrong_on_ordinary_word_coins == []` (section 12) |
| PVL-09-3 | Medium | A random 500 may miss an ordinary-word coin the SPEC requires in the sample | Named stratum added and reported (section 12) |
| PVL-09-4 | Medium | Agent labels "against the rules" could copy the tagger output (circular) | Blind labels from the title; owner-vs-agent agreement on the 50 reported |
| PVL-09-5 | Medium | Identity/activity/supply/bars probes write reports under `cache.CACHE_ROOT`; run with the default env they would write into the live cache | Every probe runs with `SCREENER_CACHE_ROOT` = the copy (V5) |
| PVL-09-6 | Low | The store keeps no source tags, so re-tagging cannot reproduce source-tag rules | Stored tags are the measured output; re-tag differences listed |
| PVL-09-7 | Low | Section 6 E2E list omitted `pair-trading-section`'s serial own run in one line; `narrative` dropped vs Exit Gate | V4 lines 6-7 govern; `narrative.spec.ts` is outside the section and not in the gate |

**Plan updates applied:** sections 11-12, this contract. **Execute-agent instructions:** steps S0-S10 in order, one Opus agent per step, TDD, stop on any red case caused by another phase; no edit outside the (updated) registry rows. **High-risk pack:** owner-PC probes = trust boundary + venue budget: runbook + R8 budget check + copy-root rule. **Known gaps:** section 3 proven-with-gap rows and the operational list (Q3 = A). **Accepted by:** pending owner "ENTER EXECUTE MODE" for Phase 09.

Gate: PASS
