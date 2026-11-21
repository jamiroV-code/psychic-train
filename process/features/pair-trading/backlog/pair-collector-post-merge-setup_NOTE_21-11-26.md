---
name: note:pair-collector-post-merge-setup
description: "Backlog: after the Phase 02 merge, copy the pilot cache data and register the pair collector logon task"
date: 21-11-26
feature: pair-trading
---

# Pair collector post-merge setup: pilot data copy and logon task (backlog note)

- item: B-h (pair-collector-post-merge-setup)
- status: BLOCKED
- reason: Owner decision O-18 (2026-11-20): registration waits until Phase 02 is merged into the code the deployed checkout runs; `start-pair-collector.ps1` runs from the deployed checkout, which has no Phase 02 code yet, so registering now would crash-loop.
- **Problem:** Phase 02 is ✅ VERIFIED (2026-11-21) but its collector has run only by hand on the pilot cache root `C:/Users/jamir/Documents/my_site-pair-trading-cache`, which holds the H3 bars and the 90-day Kraken conversion backfill. The deployed cache root has none of it and no collector task exists (`Get-ScheduledTask mysite-pair-collector` count 0).
- **Source path:** process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_REPORT_16-11-26.md (section 10); deploy/pair-trading/README-collector.md.
- **Fix option:** After the merge, with no collector running: copy `pair_trading/bars/` and `pair_trading/_backfill/` from the pilot cache root into the deployed cache root (as Phase 06 S1-H7 does for its archive); then run `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\register-collector-task.ps1 -DryRun`, then without `-DryRun`; log off and on and check `/api/pair-trading/collection` reads `running` (P02-9 Hybrid leg). Restart the collector after any pull that adds job lines to `collector_jobs.py`. Run exactly one collector per PC.
