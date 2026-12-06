---
name: plan:bitcoin-bottom-htf-phase-02-source-provenance
description: "Bitcoin Bottom HTF — Phase 02: source, coverage, terms and provenance feasibility"
date: 26-11-26
metadata:
  node_type: memory
  type: plan
  feature: cycle-regime
  phase: phase-02
---

# Phase 02 — Source, Coverage and Provenance Feasibility

**Program:** bitcoin-bottom-htf  
**Umbrella plan:** `process/features/cycle-regime/active/bitcoin-bottom-htf_26-11-26/bitcoin-bottom-htf-umbrella_PLAN_26-11-26.md`  
**Phase status:** ⏳ PLANNED — blocked pending Phase 1  
**Report destination:** `process/features/cycle-regime/active/bitcoin-bottom-htf_26-11-26/phase-02-source-provenance_REPORT_26-11-26.md` (flat in task folder)

---

## Purpose

Prove a viable source path only after Phase 1 establishes an authoritative current feed or exact reproducible source specification. Decide between feed ingestion and source calculation strictly from evidence, then prove data terms, access mode, historic coverage, freshness, retention, cache and provenance strategy. This is desktop/read-only research and design only: no provider acceptance/contact, live collection, production access, or source configuration.

---

## Entry Gate

- Phase 1 exit gate GREEN with its evidence matrix and accepted contract; otherwise Phase 2 is BLOCKED, may record the dependency but MUST NOT select a source path.
- Phase 1 validate-contract and research report are complete.

---

## Dependencies and Green-Proves

**Depends on:** Phase 1 green only.  
**Green proves exactly:** the chosen path can legally and technically supply the exact authoritative score or every required raw input, with enough historical coverage and explicit missingness/freshness semantics; terms and retained-data rights are evidenced; cache/refresh and immutable provenance/version/date plan is compatible with D34 cache-only observations. It does not authorize source activation or implementation.

---

## Blast Radius

- This phase creates report and evidence updates in task folder only.
- No adapter/config/cache/production/source files are touched; exact implementation paths remain deferred until phase 3 research and PVL.

---

## Implementation Checklist

### Step A — Verify data and rights
- [ ] A1. For Phase 1’s accepted source path, document exact source endpoints/artifacts and access limitations based only on allowed read-only evidence.
- [ ] A2. Evidence per-source/provider terms, private display/retention rights, applicable derivative restrictions, and history retention; do not infer permission from free/keyless access.
- [ ] A3. If exact formula route, map every required input, denominator, event, source cadence and history need to an available source; no formula substitution.

### Step B — Establish coverage and storage strategy
- [ ] B1. Evidence historic start/end, gaps, revisions, expected daily observation timing and source's time-zone conventions; distinguish actual history from a claimed date range.
- [ ] B2. Specify cache key/storage location, first-write/archive and refresh behavior, source-version binding, timestamps, immutable provenance, missing/stale/error states and retention.
- [ ] B3. Define how daily sample date is shown independently from HTF semantic horizon; no generic cadence remapping.
- [ ] B4. Document limitations of existing sources: existing Farside adapter uses 5-day sums vs methodology's 10-trading-day/weekly claim; provider terms/entitlements unresolved until individually evidenced. No silent substitution.

### Step C — Gate and handoff
- [ ] C1. Select either verified published aggregate-feed ingestion or exact reproducible raw-input calculation only if every source/terms/history requirement is supported.
- [ ] C2. If evidence is incomplete, mark BLOCKED, list each precise unresolved provider, entitlement, history or retention item; no code.
- [ ] C3. Write report stating gate status and evidence handoff for Phase 3 if green.

---

## Exit Gate

```text
# Research/design gate; no live source or shell command.
Evidence matrix covers exact source, full required historical inputs, coverage, terms/retention, cache/freshness/missingness and reproducible provenance strategy.
Expected: every mandatory requirement evidenced for GREEN. No provider call, account acceptance, source setup, collection or production access.
```

- Green proves viable source and data-governance design; no live operation authorization.
- Must use Phase 1 contract exactly; no formula approximation or unverified public endpoint assumption.
- Phase 3 requires both Phase 1 and 2 green and a complete separate validate-contract.
- Phase report written to report destination above.

---

## Blockers That Would Justify BLOCKED Status

- Phase 1 has not passed.
- Missing provider terms, retention rights or access evidence; licensing concerns include Farside personal-use-only context and unresolved provider terms/entitlements.
- Historic coverage, denominator, required input, timing or event-series gap makes faithful score reproduction impossible.
- Cache/provenance/revision contract cannot distinguish source observation date from HTF meaning or preserve exact upstream version/value/time.

---

## Phase Loop Progress

- [ ] 1. RESEARCH — confirm Phase 1 gate and investigate source facts; no external operations
- [ ] 2. INNOVATE — compare only feed ingestion versus exact reproduction consistent with Phase 1
- [ ] 3. PLAN-SUPPLEMENT — record unresolved sources/terms/coverage or “n/a — research clean”
- [ ] 4. PVL — full V1–V7 validate-contract before any execution
- [ ] 5. EXECUTE — research/design evidence only, no integration implementation
- [ ] 6. EVL — independent evidence and gate review
- [ ] 7. UPDATE PROCESS — report and umbrella state update

**Validate-contract required before execute.** Placeholder/partial contract blocks execution; this phase has no implementation execution.

---

## Touchpoints

- Evidence/reference in task folder only.
- Existing source context `process/context/data-sources/all-data-sources.md`; D34 source catalogue and cache-only contract in `process/context/decisions.md` and direction instrument plan.
- Implementation paths are TBD until green; do not edit catalogue or providers here.

---

## Public Contracts

- No public or internal API contract changes in Phase 2.
- Generic cadence mappings remain unchanged. Any daily source classified as HTF is a specific, evidence-backed semantic exception, with source observation date separately rendered.

---

## Verification Evidence

| Evidence | Green condition |
|---|---|
| Source feasibility | Exact feed or every exact formula input is available under evidence-backed terms. |
| Historic coverage | Required windows, endpoints, daily cadence and gaps are documented and sufficient. |
| Terms/retention | Provider terms and storage/display rights explicitly evidenced, no unresolved entitlement assumed. |
| Cache/provenance | Version, raw score/value, source observation timestamp, fetch time and source identity retained/replayable; missing/stale semantics defined. |
| Path decision | One path chosen with evidence, or BLOCKED; no alternative approximation. |

---

## Test Infra Improvement Notes

No test-infrastructure changes in this research phase. If Phase 3 passes gates, add permanent focused automated backend tests in the existing `api/tests/test_direction.py` conventions and focused web unit/contract coverage in established web package conventions. Re-discover exact commands during phase research; do not guess runner/file paths. Test fixtures must be deterministic and must not contact providers.

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/cycle-regime/active/bitcoin-bottom-htf_26-11-26/phase-02-source-provenance_PLAN_26-11-26.md`
- Last completed step: not started
- Validate-contract status: pending
- Next step: only after Phase 1 green; document source, terms, history and provenance evidence.
- If blocked: Phase 3 and Phase 4 remain blocked; request missing material through owner, no external contact or provider operation.

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE; no provider configuration, live collection, production access or implementation is permitted.)
