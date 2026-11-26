---
name: plan:bitcoin-bottom-htf-phase-03-faithful-aggregate
description: "Bitcoin Bottom HTF — Phase 03: gated faithful aggregate implementation"
date: 26-11-26
metadata:
  node_type: memory
  type: plan
  feature: cycle-regime
  phase: phase-03
---

# Phase 03 — Faithful Aggregate Candidate

**Program:** bitcoin-bottom-htf  
**Umbrella plan:** `process/features/cycle-regime/active/bitcoin-bottom-htf_26-11-26/bitcoin-bottom-htf-umbrella_PLAN_26-11-26.md`  
**Phase status:** 🚧 BLOCKED — Phase 1 and Phase 2 evidence gates pending  
**Report destination:** `process/features/cycle-regime/active/bitcoin-bottom-htf_26-11-26/phase-03-faithful-aggregate_REPORT_26-11-26.md` (flat in task folder)

---

## Purpose

Only after the authoritative current score/output contract and viable, licensed source path are proven, implement faithful ingestion of that versioned published composite feed OR exact reproducible raw-source calculations. Register exactly one optional HTF-only aggregate numeric candidate in the existing configurable D34 source catalogue. No model configuration, readings, confirmations or defaults are created. Current upstream evidence is incomplete, so this plan remains blocked and does not grant execution authority.

---

## Entry Gate

- Phase 1 GREEN with exact authoritative current feed contract or full exact current executable spec/source.
- Phase 2 GREEN with licensed viable access, coverage, retention, cache and provenance strategy.
- Both reports/evidence artifacts reviewed; phase-specific full validate-contract written before EXECUTE.
- No approximation unless later explicit owner choice and separately amended/validated plan.

---

## Dependencies and Green-Proves

**Depends on:** Phase 1 AND Phase 2 green.  
**Green proves exactly:** faithfully obtained/derived numeric score agrees with authoritative feed/spec across prescribed fixtures and dates; exactly one aggregate HTF candidate is exposed with source/version/value/observation-time provenance; daily source date remains distinct from HTF meaning; no individual weights are exposed as independently countable confirmations, no model config/readings/defaults exist, and candidate is optional/pending under D34. Does not prove owner acceptance or deploy readiness (Phase 4).

---

## Blast Radius

- Intended code touchpoints, exact paths selected only after Phase 2: one source adapter/cache boundary; direction source catalogue/semantic metadata; minimal direction UI display for provenance/observation date if needed; focused API/web tests and operational docs.
- Do not edit generic cadence maps, D34 model configuration/history/readings, unrelated direction or Perp behavior.

---

## Implementation Checklist

### Step A — Implement verified acquisition/calculation
- [ ] A1. Follow Phase 2 selected path only: ingest the authoritative versioned composite or reproduce exact current executable formulas against proven licensed inputs; no hybrid substitutions.
- [ ] A2. Preserve exact score/value, source/model version, upstream observation timestamp/timezone, fetch timestamp and provenance needed for reproducibility; retain raw upstream payload or inputs according to terms-approved cache policy.
- [ ] A3. Bind upstream algorithm/version (or immutable local spec hash) into source_version, evidence and the direction confirmation token so a methodology revision invalidates old confirmations; do not allow an old confirmation to attach to a changed method.
- [ ] A4. Implement honest missing, stale, unavailable, partial-history, invalid and revision-change states; cache-only D34 reads; no network from direction endpoints. Derive staleness from verified feed update cadence; do not inherit daily-candle 3-day LTF behavior or assume a 48-hour threshold.

### Step B — Register one semantic HTF candidate
- [ ] B1. Register exactly one aggregate numeric source with high score meaning more bottom-like evidence; no 16 separate records/confirmations and no components treated as votes.
- [ ] B2. Mark semantic horizon HTF even if source observations are daily using source-specific exception only; generic 1d→LTF / 1w→MTF / 1m,1q,1y→Cycle+HTF mappings remain untouched.
- [ ] B3. Keep daily source observation date visibly separate from “HTF” horizon meaning.
- [ ] B4. Numeric-to-direction conversion is owner-configured and optional, remains pending until explicit D34 confirmation; create no config, defaults or readings; no automatic Bullish, top probability or action label.

### Step C — Permanent regression and verification
- [ ] C1. Add focused automated backend coverage in existing `api/tests/test_direction.py` conventions for source catalogue, HTF exception, cache-only/no network, provenance, stale/missing and unchanged generic cadence mapping.
- [ ] C2. Add focused web unit/contract coverage using existing web package conventions for one aggregate and separate observation date/HTF label; no fabricated E2E pathname or runner assumptions—discover conventions in phase research.
- [ ] C3. Verify score fidelity against pinned authoritative values/dates, including history edges, missingness, revision/version handling and source timestamp semantics.
- [ ] C4. Prove zero installed models, default settings, owner readings or confirmation/history writes in disposable tests.
- [ ] C5. Independent EVL reviews tests/contracts and report; commit execution changes before Phase 4.

---

## Exit Gate

```text
# Exact commands are selected by phase research from repository test conventions; do not invent now.
Focused backend tests: pass; focused web unit/contract tests: pass; required type/build gates only as specified by valid contract.
Expected: exact current authoritative fixtures match; single aggregate HTF candidate/provenance semantics pass; generic cadence maps unchanged; no model/default/readings; no network from direction endpoint.
```

- Green requires all Phase 1+2 gates still valid and execution matches accepted contracts.
- Green proves only faithful aggregate candidate registration, not user acceptance, model approval, or deployment.
- Commit phase execution before Phase 4. Record reports and test evidence.

---

## Blockers That Would Justify BLOCKED Status

- Either Phase 1 or Phase 2 not green; no formula replica or “reasonable approximation.”
- Authority/source version changes or exact output/required inputs cease to be accessible/allowed.
- Reproducibility fails, terms restrict necessary cache/retention, or score cannot be aligned to observation time.
- D34 would require default model/config/readings, multiple confirmations, automatic direction conversion, generic cadence change or unapproved production operation.

---

## Phase Loop Progress

- [ ] 1. RESEARCH — confirm Phase 1+2 evidence and determine exact code/test locations and current conventions
- [ ] 2. INNOVATE — select only verified feed adapter vs exact calculation path
- [ ] 3. PLAN-SUPPLEMENT — update exact implementation/test paths and gates
- [ ] 4. PVL — full V1–V7 validate-contract; confirm both upstream gates and exact risk boundary
- [ ] 5. EXECUTE — implement faithfully; no owner config/readings
- [ ] 6. EVL — targeted tests and independent review
- [ ] 7. UPDATE PROCESS — phase report and umbrella state

**Validate-contract required before execute.** Until phases 1+2 pass, phase remains blocked regardless of placeholder completion.

---

## Touchpoints

- Existing `api/tests/test_direction.py` covers backend source catalogue/config/confirmation flow (verified repo evidence).
- UI components include `web/components/direction/DirectionWorkbench.tsx`, `DirectionConfigEditor.tsx`, `DirectionDial.tsx`; no targeted direction component test file was found. Add coverage in established web conventions after phase research determines placement.
- No named direction E2E spec found; discover appropriate browser test conventions rather than assuming an exact path/runner.

---

## Public Contracts

- Additive source candidate only after gates; all existing D34 behavior remains cache-only and owner-configured.
- Generic cadence mapping unchanged; daily Bitcoin Bottom is a specific semantic HTF exception.
- No separate component signals, top probability, action label, automatic direction reading or default configuration.

---

## Verification Evidence

| Evidence | Green condition |
|---|---|
| Authority and source version | Matches phase 1 exact version/contract and phase 2 path. |
| Score fidelity | Pinned authoritative expected values match within precision explicitly specified by upstream contract; no invented tolerance. |
| Registration | Exactly one aggregate numeric HTF source, optional and owner configurable. |
| Cadence semantics | Daily observation date separately visible; generic mappings unchanged. |
| Safety | No automatic bullish/directional interpretation; no config/readings/confirmation history writes or endpoint network. |
| Regression | Focused permanent backend and web tests pass; independent EVL evidence recorded. |

---

## Test Infra Improvement Notes

Add permanent focused tests rather than one-off test-only probes. Backend source/catalogue tests extend existing `api/tests/test_direction.py`; web tests belong in current package conventions, determined during research. Tests use frozen fixtures, assert provenance/time and stale/pending states, and guard no default config/readings. Do not introduce a new test framework or run live provider tests. Exact commands and RT tier come from the phase validate-contract after research.

---

## Resume and Execution Handoff

- Selected plan file path: `process/features/cycle-regime/active/bitcoin-bottom-htf_26-11-26/phase-03-faithful-aggregate_PLAN_26-11-26.md`
- Last completed step: not started
- Validate-contract status: pending; upstream gates pending
- Next step: remain blocked until Phase 1 and 2 green. After both pass, RESEARCH exact source paths/test conventions and PVL before any implementation.
- Execute-agent instruction: no model config or readings; one aggregate HTF numeric candidate; if upstream prerequisites absent, stop and report BLOCKED.

---

## Validate Contract

(placeholder — vc-validate-agent writes this section before EXECUTE; Phase 1 and Phase 2 green gates are hard prerequisites.)
