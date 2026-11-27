---
name: note:pair-collector-post-merge-setup
description: "Backlog: when the deployed (perp-site) code contains Pair Trading, copy the pilot cache data and register the pair collector logon task from that same code and cache root"
date: 21-11-26
feature: pair-trading
---

# Pair collector post-merge setup: pilot data copy and logon task (backlog note)

- item: B-h (pair-collector-post-merge-setup)
- status: BLOCKED
- reason: Owner decision O-18 (2026-11-20): registration waits until the code the live site runs contains Phase 02. Since 2026-11-26 (O-UI-26) the live site runs from the perps worktree `C:/Users/jamir/Documents/my_site-perp-stance-s1` (branch `claude/perp-rfc002-s2`, unpushed) through `%LOCALAPPDATA%/my_site/perp-site/start-api.ps1` and `start-web.ps1` (Task Scheduler `mysite-api`, `mysite-web`), not from the `deploy.psd1` `RepoRoot` checkout; that branch has no Pair Trading code yet, so registering a collector now would crash-loop.
- **Problem:** Phase 02 is ✅ VERIFIED (2026-11-21) but its collector has run only by hand on the pilot cache root `C:/Users/jamir/Documents/my_site-pair-trading-cache`, which holds the H3 bars and the 90-day Kraken conversion backfill. The live API reads production data from the owner checkout's `api/data` (cache root `C:/Users/jamir/Documents/my_site/api/data/cache` unless `CacheRoot` is set), which has none of it, and no collector task exists (`Get-ScheduledTask mysite-pair-collector` count 0). `deploy/pair-trading/start-pair-collector.ps1` takes its repo from `deploy.psd1` `RepoRoot`, which is not where the live site runs.
- **Source path:** process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_REPORT_16-11-26.md (section 10); deploy/pair-trading/README-collector.md; deploy/pair-trading/start-pair-collector.ps1; `%LOCALAPPDATA%/my_site/perp-site/start-api.ps1`; process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md (O-UI-26).
- **Fix option (go-live steps for the real deployment):**
  1. Pair Trading goes live when the deployed branch (today `claude/perp-rfc002-s2`, run from the perps worktree by the perp-site launchers) contains it, and the API is restarted through `mysite-api`.
  2. The collector and the Phase 06 daily supply archive must start from that same deployed code, run as the same Windows user as the live API (DPAPI per-user encryption of stored CoinGecko values, REF 16.4) and use the same cache root the live API uses. Before go-live, `deploy/pair-trading/start-pair-collector.ps1` and Phase 06's `deploy/pair-trading/start-pair-archive.ps1` (with `register-archive-task.ps1`) need the same fix: a `RepoRoot` / `CacheRoot` option, or perp-site-style launchers next to `start-api.ps1` (a future task, not done now; owner of the task: the Phase 02 runbook / Master Planner, with Phase 06 for the archive launcher).
  3. With no collector running: copy `pair_trading/bars/` and `pair_trading/_backfill/` from the pilot cache root into the live cache root with file times kept (`robocopy /E /COPY:DAT /DCOPY:T`), or run `bar_store.rebuild_summaries()` once after the copy, before the first page load (B-i).
  4. Registration stays an owner HARD STOP for both tasks: the owner runs `register-collector-task.ps1` and `register-archive-task.ps1` with `-DryRun`, then without it, each pointing at the same deployed code, user and cache root as the live API; log off and on and check `/api/pair-trading/collection` reads `running` (P02-9 Hybrid leg) and that the next archive run writes its date folder under that cache root.
  5. Restart the collector after any pull that adds job lines to `collector_jobs.py` (registry R-4). Run exactly one collector per PC.
