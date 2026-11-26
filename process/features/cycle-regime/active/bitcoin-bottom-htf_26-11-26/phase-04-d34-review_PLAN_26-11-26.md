---
name: plan:bitcoin-bottom-htf-phase-04-d34-review
description: "Bitcoin Bottom HTF — Phase 04: D34 homepage end-to-end review"
date: 26-11-26
metadata:
  node_type: memory
  type: plan
  feature: cycle-regime
  phase: phase-04
---

# Phase 04 — D34 Homepage and User Acceptance Review

**Program:** bitcoin-bottom-htf  
**Umbrella plan:** `process/features/cycle-regime/active/bitcoin-bottom-htf_26-11-26/bitcoin-bottom-htf-umbrella_PLAN_26-11-26.md`  
**Phase status:** 🚧 BLOCKED — Phase 3 candidate not implemented/verified  
**Report destination:** `process/features/cycle-regime/active/bitcoin-bottom-htf_26-11-26/phase-04-d34-review_REPORT_26-11-26.md` (flat in task folder)

---

## Purpose

After Phase 3 has passed and committed, conduct an end-to-end review of the actual D34 homepage candidate. Validate clear HTF meaning versus daily observation date, one aggregate score and provenance, optional/pending/explicit confirmation, stale/unavailable/missing states, accessibility/contrast and responsive layouts, plus private website operational integrity and docs. Obtain user acceptance of the actual candidate. This plan does not authorize accessing production, editing private configuration/history, making owner decisions or deploying; any production/private operational check or deployment requires a separate explicit allowed gate.

---

## Entry Gate

- Phase 3 green and committed, with exact feed/spec fidelity, backend and web tests, no defaults/config/readings, one aggregate candidate.
- Phase 4 validate-contract complete before any EXECUTE; any production or private owner data operation explicitly excluded absent separate authorization.

---

## Dependencies and Green-Proves

**Depends on:** Phase 3 green.  
**Green proves exactly:** the candidate’s semantics, provenance, freshness/error and owner-confirmation flow are reviewed end-to-end in permitted test/disposable environments; focused permanent backend and web coverage pass; responsive homepage/browser agent-probe and accessibility/contrast evidence are reviewed; docs match verified behavior; user acceptance is recorded. It does not authorize a deployment, real owner confirmation/configuration, source activation or production history/config write.

---

## Blast Radius

- Only D34 homepage direction instrument UI and focused tests/docs as identified by Phase 3; operational evidence stays within task folder.
- No production configuration/history changes, provider activation, collector, live data collection or deploy.

---

## Implementation Checklist

### Step A — State and semantic review
- [ ] A1. Confirm single aggregate numeric score and source/model version/time provenance; score high means more bottom-like evidence, no components presented as confirmations.
- [ ] A2. Show the daily observation date separately from its HTF horizon meaning; no conversion to automatic Bullish, top probability or action label.
- [ ] A3. Verify optional numeric-to-direction mapping is owner-configured and pending until explicit D34 confirmation; no default or installed readings.
- [ ] A4. Verify unavailable, missing, stale, revision-changed, pending and prior-confirmed states remain distinct; methodology revisions invalidate old confirmations via source_version/evidence/token binding; freshness follows verified feed cadence, not assumed 3-day or 48-hour thresholds.

### Step B — Automated + browser/accessibility review
- [ ] B1. Run permanent focused backend and web tests from their researched package conventions; assert stale/pending, source-version binding, no defaults and no automatic direction.
- [ ] B2. Perform actual homepage responsive/browser agent-probe in a disposable/local environment and verify controls, date/horizon separation, provenance and navigation; do not invent test file/runner path before phase research.
- [ ] B3. Review keyboard/accessibility semantics, screen-reader naming, focus order, contrast in both Paper/Dusk palettes, and responsive overflow at target widths; report measured results and limitations honestly.
- [ ] B4. Verify no regression to Cycle/MTF/LTF/Perp flows and no other page classification scope.

### Step C — Docs and acceptance
- [ ] C1. Update relevant operational/data-source/D34 docs only with verified source/version/terms/freshness/cadence and confirmation rules.
- [ ] C2. Request and record user acceptance of the reviewed actual candidate, clearly distinguishing acceptance from model approval/reading confirmation.
- [ ] C3. Any requested private website operational verification or deploy is STOPPED unless separately authorized with scope and rollback; no deploy in this phase by default.
- [ ] C4. Write phase report and update umbrella state; keep deploy gate separate.

---

## Exit Gate

```text
# Commands are selected during phase RESEARCH from existing project conventions and written into validate-contract.
Focused backend and web tests: green; browser agent-probe: reviewed; contrast/accessibility evidence: recorded; no writes to production/private model history.
Expected: all visible semantics, missing/stale/pending/confirmation behavior and D34 isolation verified; docs correct; user acceptance captured; no deployment implied.
```

- Green proves user-reviewed candidate behavior and evidence as above, not that model performance is validated or deployment authorized.
- A browser probe without actual user acceptance is not complete.
- A deployment or live operation is not permitted absent its separate allowed gate.
- Phase report written to report destination above.

---

## Blockers That Would Justify BLOCKED Status

- Phase 3 is not green, exact score/version/provenance is not preserved, or any default/config/readings appeared.
- Browser surface cannot distinguish daily sample date from HTF semantics or owner pending state from confirmation.
- Accessibility/contrast or responsive issues remain unresolved; source freshness/missingness behavior is ambiguous.
- User acceptance is absent, or private-site operation would require unauthorized access/write/deployment.

---

## Phase Loop Progress

- [ ] 1. RESEARCH — review current homepage test/accessibility patterns and Phase 3 contract
- [ ] 2. INNOVATE — select permitted browser/probe approach, no production assumptions
- [ ] 3. PLAN-SUPPLEMENT — exact paths/commands and evidence checklist
- [ ] 4. PVL — full V1–V7 contract, isolate all consequential operations
- [ ] 5. EXECUTE — tests/docs and disposable/local review only; no deploy
- [ ] 6. EVL — independent results/review, user acceptance status
- [ ] 7. UPDATE PROCESS — report and umbrella state update

**Validate-contract required before execute.** Deployment/private writes remain explicitly outside contract unless separately authorized.

---

## Touchpoints

- Existing D34 components: `web/components/direction/DirectionWorkbench.tsx`, `DirectionConfigEditor.tsx`, `DirectionDial.tsx`.
- Existing backend test anchor: `api/tests/test_direction.py`.
- No targeted direction component test files or named direction E2E spec found in initial repository scope; discover exact placement/commands during research.
- D34 plan: `process/general-plans/active/market-framework_13-10-26/market-framework_direction-instrument_PLAN_22-11-26.md`.

---

## Public Contracts

- No changes to D34 or public API except those already delivered and validated in Phase 3.
- No publish/deploy; deployment is separate and requires a distinct allowed gate.
- No changes to Cycle, MTF, LTF or Perp semantics.

---

## Verification Evidence

| Evidence | Green condition |
|---|---|
| Permanent tests | Focused backend and web unit/contract tests pass from commands confirmed in research. |
| User-visible browser probe | Actual homepage in responsive sizes and both palettes; HTF meaning/source date/provenance and all states correctly represented. |
| Accessibility/contrast | Keyboard/focus, accessible names and contrast reviewed; measured failure/uncertainty reported. |
| Owner flow | Pending vs confirmed states and explicit confirmation are clear; no default reading/config. |
| Operations/docs | Private operational check only if explicitly allowed; otherwise clearly recorded as not performed. Docs match verified behavior. |
| Acceptance | User acceptance recorded separately from model confirmation and deployment permission. |

---

## Test Infra Improvement Notes

Keep permanent focused backend/web tests added in Phase 3. No invented E2E path or runner; discover existing conventions and document exact invocation in PVL. Browser agent-probe complements, never replaces, permanent automated coverage. Add only narrowly needed test affordances; do not seed or write real owner history/config.

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/cycle-regime/active/bitcoin-bottom-htf_26-11-26/phase-04-d34-review_PLAN_26-11-26.md`
- Last completed step: not started
- Validate-contract status: pending; Phase 3 gate pending
- Next step: remain blocked until Phase 3 green; then research actual UI/test conventions and write full validate-contract before execution.
- Execution instruction: review actual candidate; do not deploy or access/change production/private configuration/history without a separate allowed gate. Obtain user acceptance; acceptance does not auto-confirm a model reading.

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE; Phase 3 green is required; deployment/private owner data changes excluded absent separate authorization.)
