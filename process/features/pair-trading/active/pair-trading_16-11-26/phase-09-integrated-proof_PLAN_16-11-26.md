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

Registry rows this plan relies on (requested by this plan on 16-11-26, accepted by the contract owner and now in the registry): the tests `api/tests/pair_trading/test_probe_all.py` and `test_seed_section.py` for this phase's two modules, and the probe roll-up covering Phase 07's governance real-shape pin (REF 11.2 minimum) beside the probes of phases 01, 02, 04, 05 and 06.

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

- New: `api/tests/pair_trading/test_section_source_failure.py`, `test_section_staleness.py`, `test_section_payload_no_verdict.py`, `test_probe_all.py`, `test_seed_section.py`; `api/scripts/pair_trading_seed/section.py`; `api/scripts/pair_trading_probe_all.py`; `web/e2e/pair-trading-section.spec.ts`.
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

- [ ] D1. `api/scripts/pair_trading_probe_all.py`: runs the recorded probes in order, each as its own invocation with its own approval checks left intact, and writes one dated roll-up under `cache/pair_trading/probe_all/<YYYY-MM-DD>/` (`rollup.json` and `rollup.md`): per probe the command, exit code, output path, sources called, request count and budget use, and per criterion the facts listed in D2. It edits no reviewed file (`identity.json`, `sources.json`, `budget_shares.json`, tag rules, space map, `unlock_schedules/**`), refuses any probe whose source is not approved, stops at the first rate-limit response of a host, and supports `--dry-run` (lists what would be called, no network).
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
- [ ] D4. `test_probe_all.py`: with fake probe commands, order, per-probe isolation (one probe failing does not hide the others' results), refusal for an unapproved source, stop on a rate-limit result, `--dry-run` making no call, and the roll-up never writing outside its dated folder.
- [ ] D5. HARD STOP: the owner runs `pair_trading_probe_all.py` on the PC (real provider calls). The worker does not run it. The roll-up path is recorded in the report. A criterion whose live leg fails keeps this phase 🚧 BLOCKED and returns to its owning phase.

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
| P09-5 (AC-3, AC-8, AC-11, AC-14, AC-16 re-proved) | The live legs of the five Hybrid criteria pass on the owner's PC on one recorded day | `pair_trading_probe_all.py` roll-up (D5), reviewed by the owner |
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

uv run --project api python -m api.scripts.pair_trading_probe_all --dry-run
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

- [ ] 1. RESEARCH — research-agent: Step 0 done; eight upstream reports read; section inventory built from source; test context loaded; findings shown to the owner
- [ ] 2. INNOVATE — innovate-agent: injection approach confirmed against what phases 01-08 actually built; Decision Summary written
- [ ] 3. PLAN-SUPPLEMENT — plan-agent: this plan updated with research gaps; Inner Loop Refresh Note if sections changed (or "n/a — research clean")
- [ ] 4. PVL — vc-validate-agent: full V1-V7; validate-contract written per `.claude/skills/vc-validate-findings/references/example-validate-output.md` (Status / Gate / Plan updates applied / Execute-agent instructions / Test gates / High-risk pack / Backlog artifacts / Known gaps / Accepted by); then STOP for the owner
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
| Owner-PC `pair_trading_probe_all.py` roll-up: identity matrix | Hybrid | AC-3 (re-proved) |
| Roll-up: per-venue activity shapes | Hybrid | AC-8 (re-proved) |
| Roll-up: headline accuracy on the stored labelled sample, ambiguous-coin coverage re-checked | Hybrid | AC-11 (re-proved) |
| Roll-up: current schedule shape, kinds, coins without a schedule | Hybrid | AC-14 (re-proved) |
| Roll-up: supply families against their real minimums | Hybrid | AC-16 (re-proved) |
| `pairs.spec.ts` unchanged and green; `/pairs` assertion in the section spec; forbidden-list diff empty | Fully-Automated | AC-1; SPEC Out Of Scope |
| Section spec structure scenario; page-file count | Fully-Automated | three-view rule (umbrella definition of done 4) |
| `test_seed_section.py`, `test_probe_all.py` | Fully-Automated | AC-20 and Hybrid legs (the proof tools themselves are tested) |

Manual test for the owner after EVL: open the three views over Tailscale with two legs chosen; read the status panel; pick three figures of your choice and read each one's source and date; open `/pairs` and confirm it is as before; read the roll-up summary and the proposed context text.

---

## Test Infra Improvement Notes

(none identified yet)

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-09-integrated-proof_PLAN_16-11-26.md`
- Last completed step: not started (plan drafted 16-11-26)
- Validate-contract status: pending
- Supporting context files loaded: the umbrella plan; `pair-trading-contracts_REF_16-11-26.md`; `phase-blast-radius-registry.md`; `phase-01-identity_PLAN_16-11-26.md` (format); the frozen SPEC. To load at RESEARCH: `process/context/all-context.md`, `architecture.md`, `operating-instructions.md`, `north-star.md`, `decisions.md`, `data-sources/all-data-sources.md`, `tests/all-tests.md`, and the reports of phases 01-08.
- Execute anchor: `process/features/pair-trading/active/pair-trading_16-11-26/phase-09-integrated-proof_PLAN_16-11-26.md`
- Supporting phase files: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md`, `process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md`, `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
- Open items a fresh agent must check first: that phases 01-08 are VERIFIED; the program base commit recorded by Phase 01; that every probed source still has its approval.
- Next step: when phases 01-08 are VERIFIED and the owner opens Phase 09, spawn the research agent for RESEARCH (Step 0). Do not skip PVL; do not execute without the owner's "ENTER EXECUTE MODE" for Phase 09 (RIPER-5).

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE)
