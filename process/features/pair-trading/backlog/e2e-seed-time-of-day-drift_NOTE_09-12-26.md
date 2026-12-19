---
name: note:e2e-seed-time-of-day-drift
description: "Backlog (Low): Pair Trading E2E numeric assertions drift with the wall-clock time the seed runs"
date: 09-12-26
feature: pair-trading
---

# Pair Trading E2E numeric drift with the seed's run time (backlog note)

- item: e2e-seed-time-of-day-drift (Low, from the Phase 05b EVL, 09-12-26)
- status: PARTLY RESOLVED 19-12-26 (Pair Trading close-out): the headline seed records its runs and statuses at the seed's wall clock, so `gdelt-crypto` (45-minute stale limit) no longer reads stale after 12:45 UTC (`headlines:82`); the headlines refresh test undoes its appended market-wide item, which had joined the timeline ledger in later specs (`timeline:68`). The numeric drift below was not seen in the 19-12-26 full run; it stays open until seen again.
- observation: during the 05b EXECUTE run three numeric E2E assertions differed (pair spread 2.09 vs expected 2.10; BTC 1 h change -17.26 vs -17.37). In the EVL both the 05b head and the base `916f1a58` passed the same specs (`pair-trading-pair`, `pair-trading-screen`, `COMPARISON_E2E=1`) a few hours later, so the drift is not caused by 05b and depends on when the seed runs.
- **Problem:** the seeded bars or the expected values are anchored to the wall clock, so a run at another time of day can shift a rounded value and fail a spec intermittently.
- **Source path:** `api/scripts/pair_trading_seed/` (bar seed time anchor); `web/e2e/pair-trading-pair.spec.ts`, `web/e2e/pair-trading-screen.spec.ts` (expected values from the seed facts manifest).
- **Fix option:** anchor the seed to a fixed instant (or derive every expected number from the facts manifest written by the same seed run); owner: the next phase that touches the Pair Trading seed.
