---
name: note:supply-e2e-off-windows-skip
description: "Backlog (Low): the Pair Trading supply E2E spec has no off-Windows skip, so it only runs locally on Windows"
date: 08-12-26
feature: pair-trading
---

# Supply E2E spec has no off-Windows skip (backlog note)

- item: supply-e2e-off-windows-skip (Low, from the CI-fix review of `cb4bcc91`, 08-12-26)
- status: RESOLVED 19-12-26 (Pair Trading close-out): `pair-trading-supply.spec.ts` skips its two seeded-value tests when the manifest's `supply.supply_seeded` is false; the same named skip now guards `pair-trading-pair.spec.ts` (activity table, `pair.coingecko_seeded`) and `pair-trading-section.spec.ts` ("source unavailable since", `conditions.coingecko_seeded`), as `pair-trading-screen.spec.ts` already did.
- reason: CI fix `cb4bcc91` skips the supply seed off Windows (DPAPI is Windows-only), but `web/e2e/pair-trading-supply.spec.ts` has no matching skip; the spec only runs locally on Windows.
- **Problem:** off Windows the spec is not guarded the same way as its seed, so its behaviour there depends on the seed skip rather than an explicit, named skip.
- **Source path:** `web/e2e/pair-trading-supply.spec.ts`; the supply seed in `api/scripts/pair_trading_seed/supply.py`; process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_REPORT_16-11-26.md (Stage 2a, item 7).
- **Fix option:** add an explicit off-Windows `test.skip` with a stated reason (DPAPI seed is Windows-only), matching the seed skip; owner: Phase 06 Stage 2b (holder of the supply spec).
