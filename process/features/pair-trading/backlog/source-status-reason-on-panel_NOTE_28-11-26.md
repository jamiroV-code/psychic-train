---
name: note:source-status-reason-on-panel
description: "Backlog: show a source's status reason (for example the watcher's review and refusal counts) on the section status panel"
date: 28-11-26
feature: pair-trading
---

# Source status reason on the status panel (backlog note)

- item: B-l (source-status-reason-on-panel)
- status: BLOCKED
- reason: Since 2026-11-28 (T-P06-1, REF 12.1 run reason) a successful run keeps its reason in the source status file, for example the watcher's "<n> cited pages changed: review needed; <n> refused, <n> failed, <n> robots-disallowed". The API's `SourceStatus` has no reason field and the web panels do not show it, so the owner sees it only in the log and the status file. Adding the field changes the frozen `common.py` / `common.ts` (contract owner) and needs a registry transfer of the status panel files to the phase that builds it; no phase holds them next yet.
- **Problem:** `SourceStatus` (`api/models/pair_trading/common.py`, mirrored in `web/lib/types/pair-trading/common.ts`) carries `source_id`, `label`, `family`, `state`, `last_success_at`, `unavailable_since`, `covered`, `total`, but no reason. A watcher run with open review items or blocked pages reads plain `ok` on `/section` and in the status panel.
- **Source path:** api/models/pair_trading/common.py; web/lib/types/pair-trading/common.ts; api/data/pair_trading/sources.py (`record_status`, status file); web/components/pair-trading/status/SectionStatus.tsx; web/components/pair-trading/status/CollectionStatus.tsx; process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md (sections 4 and 12.1, REF 15 CR-P06-WATCH-TEXT); process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md (shared-entry rows for `SectionStatus.tsx`, `CollectionStatus.tsx`, `common.py`).
- **Fix option:** The contract owner adds `reason: str = ""` to `SourceStatus` in REF 4 and the frozen `common.py` / `common.ts` (a REF 15 entry); `/section` fills it from the status file; `SectionStatus.tsx` (and `CollectionStatus.tsx` where it lists sources) renders it as plain text next to the state; the reason text and its rendering pass the no-verdict gate (section 13: payload values and rendered copy; the reason is site copy built from counts, not source text). Owner phase: the registry names no later holder of `SectionStatus.tsx` (01 -> 02, styling 03) or `CollectionStatus.tsx` (02 -> 03), and neither Phase 06 Stage 2 nor Phase 09 holds them; proposed owner Phase 06 Stage 2 (it is the first phase whose sources write such reasons and it already edits the drawer), which needs a registry transfer of both files and the contract owner's `common.py` / `common.ts` change before it starts. Main decides the owner phase.
