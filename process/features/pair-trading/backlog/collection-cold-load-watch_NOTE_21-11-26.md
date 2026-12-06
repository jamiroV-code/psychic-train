---
name: note:collection-cold-load-watch
description: "Backlog: first /collection call can exceed the 10 s web timeout under heavy disk/CPU load on a cold cache"
date: 21-11-26
feature: pair-trading
---

# /collection cold load under heavy PC load (backlog note)

- item: B-i (collection-cold-load-watch)
- status: done-with-gap
- reason: Phase 02 fixed the read path (per-series `_summary.json`, 25.0 s -> 0.47 s in process); Phase 03 RESEARCH (21-11-26) found the cause of the remaining slow first call; the fix is a runbook step (B-h), owned by the Phase 02 runbook / Master Planner. Phase 03 endpoints do not read summaries.
- **Problem:** In Main's preview (2026-11-21) the first `/api/pair-trading/collection` call took 22-23 s twice while a full test suite ran in parallel on the PC; on a cold cache otherwise it took 0.85 s. The web client times out at 10 s, so the collection block can show its error note on a first load under heavy disk/CPU load. Cause (found 21-11-26 by Phase 03 RESEARCH): the first /collection call recomputes every series summary when file times no longer match (28.9 s, then 5.9 s, then 0.35 s on a copy made without file times).
- **Source path:** api/analytics/pair_trading/collection.py; api/data/pair_trading/bar_store.py (`series_stats`, summaries, `rebuild_summaries`); web/components/pair-trading/status/CollectionStatus.tsx; process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_REPORT_16-11-26.md (section 10); process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md (Step P5, R-P03-6).
- **Fix option:** Fix in the B-h runbook: copy the pilot data with file times kept (robocopy /COPY:DAT /DCOPY:T) or run bar_store.rebuild_summaries() once after the copy, before the first page load. Owner of the fix: Phase 02 runbook / Master Planner; Phase 03 endpoints do not read summaries.
