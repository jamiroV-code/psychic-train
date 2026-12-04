---
name: note:perps-branch-merge-coordination
description: "Backlog: Pair Trading reaches main only with or after the perps branch; CRLF/LF churn and committed data snapshots to settle before the branches meet"
date: 27-11-26
feature: pair-trading
---

# Merge coordination with the perps branch (backlog note)

- item: B-j (perps-branch-merge-coordination)
- status: BLOCKED
- reason: Phase 03 adopted the new UI by merging the unpushed perps branch `claude/perp-rfc002-s2` at `63169177` (O-UI-26, merge `e7dd98ed`). The merge order, line endings and the committed snapshot files need a decision with the perps session; Pair Trading phases must not edit perps files.
- **Problem:** (1) `claude/pair-trading-p03-screen` contains the perps commits, so Pair Trading can reach main only together with or after `claude/perp-rfc002-s2`. (2) About 75 files are stored with CRLF at `63169177` and LF on this branch; four are shared (`api/main.py`, `web/components/shell/AppNav.tsx`, `web/islands/entry.js`, `web/playwright.config.ts`). A plain diff shows each as fully rewritten; the next merge either way will see whole-file conflicts unless one side is normalised first. (3) The diff against `63169177` carries ~240 committed data snapshots (`api/data/cache/**`, `api/data/attention/probe_records.json`) from the bot `chore:` snapshot commits of 2026-11-15/16 on this branch's history; not Pair Trading work (Phase 03 EVL concern).
- **Source path:** process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_REPORT_16-11-26.md (section 9); process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md (EVL); process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md (Current Execution State: merge order, line endings).
- **Fix option:** Main tells the perps session and agrees one normalisation (for example a `.gitattributes` `text=auto eol=lf` plus a renormalise commit on the perps branch, owner approval needed because `.gitattributes`-level config is shared) before the branches meet again; decide whether the 15-16 Nov snapshot commits belong in the merge to main or are dropped by the snapshot owner; merge perps first, then Pair Trading. Owner of the decision: Main / Master Planner with the owner.
- **Update 2026-12-04:** the perps branch `claude/perp-rfc002-s2` has advanced 8 commits past `63169177` to `d9987338` (2026-11-27; Bitcoin Context HTF evidence, Core 13 history and BTC price comparison, axis fixes; 47 files), including changes to `api/main.py` and `web/components/shell/AppNav.tsx`, both shared files where Pair Trading holds its own lines (registry). The live site runs from the perps worktree at `d9987338`. Before Pair Trading goes live, Pair Trading must re-merge the perps branch head (or be merged after it) with those two files resolved keeping both sides, then re-baseline. No action now.
