---
name: note:api-restart-after-merge
description: "Backlog (Medium, process gap): sync-main.ps1 does not restart mysite-api on code-only API changes; every phase needs an owner-approved API restart step after merge"
date: 09-12-26
feature: pair-trading
---

# sync-main.ps1 does not restart mysite-api on code-only API changes (backlog note)

- item: api-restart-after-merge (Medium, process gap; found at the Phase 05a go-live, PR #275 merged `916f1a58`, 09-12-26)
- status: OPEN
- reason: after the 05a merge, `scripts/pc-sync/sync-main.ps1` fast-forwarded the live checkout (06:32) but did not restart the live API task `mysite-api`, because it restarts a service only when that service's dependency step ran (web rebuild, `uv sync`); a merge that changes only API Python code leaves the old code running. `/api/pair-trading/headlines` answered only after Main restarted `mysite-api` with the owner's approval (then 200, 18 announcements, 13 status items).
- **Problem:** every future phase that adds or changes an API route ships "merged but not live" until someone restarts the API by hand; a preview on the live site then shows the old behaviour and can be mistaken for a failed merge.
- **Source path:** `scripts/pc-sync/sync-main.ps1` (restart conditions); process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_REPORT_16-11-26.md (05a, Live).
- **Fix option:** until the script changes, every phase plan's post-merge step lists "owner-approved `mysite-api` restart after sync-main, then check the new route" next to the collector restart (F-5). A script change (restart `mysite-api` when `api/**` changed in the fast-forward range) is a separate owner-approved task; agents do not edit or run anything in the live checkout.
