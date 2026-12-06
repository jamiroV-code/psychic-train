---
name: note:narrative-e2e-ranking-off-state
description: "Backlog: the seeded E2E stack can no longer reach the narrative 'ranking is off' state"
date: 17-11-26
feature: pair-trading
---

# Narrative 'ranking is off' state in the seeded E2E (backlog note)

- item: B-b (narrative-e2e-ranking-off-state)
- status: BLOCKED
- reason: Fixing it needs an edit to the narrative E2E or its seeding, which Phase 01 must not touch.
- **Problem:** The Pair Trading seeder writes an attention universe snapshot into the shared E2E cache, so the live "ranking is off" basket state of the narrative page is reachable only by route mock (`narrative.spec.ts` already mocks it). No real-stack E2E covers that state.
- **Source path:** `api/scripts/seed_e2e_pair_trading.py`, `web/e2e/narrative.spec.ts`; process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md (Inner Loop Refresh Note).
- **Fix option:** Narrative section owner decides whether a seeded-stack case without a snapshot is worth a separate project or env switch.
