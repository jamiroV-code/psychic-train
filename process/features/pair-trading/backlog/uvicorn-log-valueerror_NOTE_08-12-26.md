---
name: note:uvicorn-log-valueerror
description: "Backlog (Low): pre-existing uvicorn log ValueError on all API routes, seen during the Phase 08 preview"
date: 08-12-26
feature: pair-trading
---

# uvicorn log ValueError on all routes (backlog note)

- item: uvicorn-log-valueerror (Low, seen during Phase 08 EVL/preview, 08-12-26)
- status: OPEN
- reason: the API's uvicorn log shows a `ValueError` on every route, not only Pair Trading routes; it predates Phase 08.
- **Problem:** log noise hides real errors; root cause not investigated.
- **Source path:** API logging setup (uvicorn); process/features/pair-trading/active/pair-trading_16-11-26/phase-08-conditions_REPORT_16-11-26.md (item 9).
- **Fix option:** reproduce on `main` with one route, find the logging call raising it, fix in a platform task (not a Pair Trading phase).
