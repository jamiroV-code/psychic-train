---
name: note:source-status-reason-on-panel
description: "Backlog: show a source's status reason (for example the watcher's review and refusal counts) on the section status panel"
date: 28-11-26
feature: pair-trading
---

# Source status reason on the status panel (backlog note)

- item: B-l (source-status-reason-on-panel)
- status: CLOSED 2026-12-08 (done in Phase 06 Stage 2a, PR #265 merged `5155165c`: `SourceStatus.reason` with closed codes via `sanitize_pair_trading_reason`, fixed phrases on the panel, CR-P06-REASON). History below.
- reason: Since 2026-11-28 (T-P06-1, REF 12.1 run reason) a successful run keeps its reason in the source status file, for example the watcher's "<n> cited pages changed: review needed; <n> refused, <n> failed, <n> robots-disallowed". The API's `SourceStatus` has no reason field and the web panels do not show it, so the owner sees it only in the log and the status file. Owner: Phase 06 Stage 2 (Main as contract coordinator, 2026-11-28); blocked until Stage 2 is planned and its PVL grants the transfers listed in the registry (Phase 06 Stage 2, pending transfers).
- **Problem:** `SourceStatus` (`api/models/pair_trading/common.py`, mirrored in `web/lib/types/pair-trading/common.ts`) carries `source_id`, `label`, `family`, `state`, `last_success_at`, `unavailable_since`, `covered`, `total`, but no reason. A watcher run with open review items or blocked pages reads plain `ok` on `/section` and in the status panel.
- **Source path:** api/models/pair_trading/common.py; web/lib/types/pair-trading/common.ts; api/data/pair_trading/sources.py (`record_status`, status file); web/components/pair-trading/status/SectionStatus.tsx; web/components/pair-trading/status/CollectionStatus.tsx; process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md (sections 4 and 12.1, REF 15 CR-P06-WATCH-TEXT); process/features/pair-trading/active/pair-trading_16-11-26/phase-blast-radius-registry.md (shared-entry rows for `SectionStatus.tsx`, `CollectionStatus.tsx`, `common.py`).
- **Fix option:** The contract owner adds `reason: str = ""` to `SourceStatus` in REF 4 and the frozen `common.py` / `common.ts` (a REF 15 entry); `/section` fills it from the status file; `SectionStatus.tsx` (and `CollectionStatus.tsx` where it lists sources) renders it as plain text next to the state; the reason text and its rendering pass the no-verdict gate (section 13: payload values and rendered copy; the reason is site copy built from counts, not source text). Owner phase: Phase 06 Stage 2 (decided 2026-11-28 by Main as contract coordinator). The Stage 2 plan includes the contract-owner change (REF 4 and `common.py` / `common.ts`) and the registry transfers for the reason lines in `SectionStatus.tsx` and `CollectionStatus.tsx`; the transfers are listed as pending in the registry and are granted at Stage 2 PVL.
