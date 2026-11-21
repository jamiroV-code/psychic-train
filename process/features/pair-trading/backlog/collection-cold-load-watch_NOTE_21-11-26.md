---
name: note:collection-cold-load-watch
description: "Backlog: first /collection call can exceed the 10 s web timeout under heavy disk/CPU load on a cold cache"
date: 21-11-26
feature: pair-trading
---

# /collection cold load under heavy PC load (backlog note)

- item: B-i (collection-cold-load-watch)
- status: done-with-gap
- reason: Phase 02 fixed the read path (per-series `_summary.json`, 25.0 s -> 0.47 s in process); the residual is a watch item, not owned by any phase plan yet. Phase 03 holds the Screen page next.
- **Problem:** In Main's preview (2026-11-21) the first `/api/pair-trading/collection` call took 22-23 s twice while a full test suite ran in parallel on the PC; on a cold cache otherwise it took 0.85 s. The web client times out at 10 s, so the collection block can show its error note on a first load under heavy disk/CPU load.
- **Source path:** api/analytics/pair_trading/collection.py; api/data/pair_trading/bar_store.py (`series_stats`, summaries); web/components/pair-trading/status/CollectionStatus.tsx; process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_REPORT_16-11-26.md (section 10).
- **Fix option:** Phase 03 measures the first call on the PC during its owner-PC checks; if it recurs without parallel suites, consider caching the built response for a short time or loading the block after the page, without changing the `/collection` contract.
