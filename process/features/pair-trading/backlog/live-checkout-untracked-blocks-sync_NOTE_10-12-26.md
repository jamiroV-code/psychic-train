---
name: note:live-checkout-untracked-blocks-sync
description: "Backlog (Medium, process gap): untracked files left in the live checkout block sync-main.ps1 silently; propose a Telegram alert after N 'skipped: not clean' runs"
date: 10-12-26
feature: pair-trading
---

# Untracked files in the live checkout block sync-main (backlog note)

- item: live-checkout-untracked-blocks-sync (Medium, process gap; found at the Phase 07 go-live, 10-12-26)
- status: OPEN (proposal only; nothing built)
- reason: on 2026-12-10 `scripts/pc-sync/sync-main.ps1` skipped every 15-minute run from 07:58 to 14:17 because the live checkout was not clean: another session had left an untracked owner folder `process/general-plans/active/external-heartbeat_10-12-26/` there. The script correctly refused to fast-forward, but nobody was told; the Phase 07 merge (`8d275deb`) stayed off the live site for about six hours. The folder was preserved byte-identical via PR #280 (merged `bf6ac2f6`) and deleted from the live checkout by Main on the owner's explicit instruction; sync then ran 14:17 and the web served 14:19.
- **Lesson:** no session (agent or tool) may create, leave or edit files in the live checkout. All work happens in separate worktrees (CLAUDE.md owner standing permissions); owner notes go through a branch and PR like any other change.
- **Problem:** a dirty live checkout blocks sync silently; merged work looks "not deployed" and can be mistaken for a failed merge.
- **Source path:** `scripts/pc-sync/sync-main.ps1` (clean check and skip path); umbrella Current Execution State, update 10-12-26; `process/features/pair-trading/active/pair-trading_16-11-26/phase-07-timeline_REPORT_16-11-26.md` (Live).
- **Fix option (propose, do not build):** have `sync-main.ps1` count consecutive "skipped: not clean" runs and, after N runs (suggest N = 4, one hour at the 15-minute cadence), send one Telegram alert naming the blocking paths (`git status --porcelain`, names only), repeating at most once a day until clean. Building it is a separate owner-approved task outside Pair Trading; agents never edit or run anything in the live checkout.
