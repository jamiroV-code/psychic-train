---
name: bitcoin-bottom-htf-phase-registry
description: "Flat phase registry for the Bitcoin Bottom HTF program"
date: 26-11-26
metadata:
  node_type: memory
  type: phase-registry
  feature: cycle-regime
---

# Bitcoin Bottom HTF — Flat Phase Registry

Umbrella: `bitcoin-bottom-htf-umbrella_PLAN_26-11-26.md`  
Program status: **BLOCKED — faithful reproduction, not the selected build route.** Owner chose `independent_free`; its scope, source gates and build sequence live in `justowling-htf-cycle-score-independent_PLAN_26-11-26.md`.

| Phase | Plan | Depends on | Status | Green proves / gate |
|---|---|---|---|---|
| 01 — Authoritative contract | `phase-01-authoritative-contract_PLAN_26-11-26.md` | Program plan | BLOCKED; no authoritative algorithm revision/typed schema or executable spec | Authoritative versioned feed exact value/time/provenance and stable contract OR full current executable formula/spec; otherwise remains BLOCKED. No owner contact. |
| 02 — Source/provenance | `phase-02-source-provenance_PLAN_26-11-26.md` | Phase 1 GREEN | BLOCKED pending Phase 1 | Licensed viable path, historic coverage, terms/retention, cache/provenance/freshness all proven; no source operation. |
| 03 — Faithful aggregate | `phase-03-faithful-aggregate_PLAN_26-11-26.md` | Phase 1 AND Phase 2 GREEN | BLOCKED pending both | Faithful verified score, one optional HTF aggregate numeric source; no defaults/config/readings; daily sample date distinct from HTF meaning. |
| 04 — D34 review | `phase-04-d34-review_PLAN_26-11-26.md` | Phase 3 GREEN | BLOCKED pending Phase 3 | Automated + browser/accessibility review, stale/pending/confirmation states, docs and user acceptance. No deployment absent separate allowed gate. |

No per-phase reports exist yet; create only after the corresponding phase actually runs. Validate-contract is pending for each phase; no implementation execution is authorized unless the explicitly required predecessor gates pass and the phase contract is complete.
