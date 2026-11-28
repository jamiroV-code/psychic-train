---
name: note:ripple-escrow-current-statements
description: "Backlog: research Ripple's own current statements about the monthly XRP escrow releases and propose an XRP entry update for owner review in a later curation batch"
date: 28-11-26
feature: pair-trading
---

# Ripple's current statements on monthly XRP escrow releases (backlog note)

- item: B-k (ripple-escrow-current-statements)
- status: BLOCKED
- reason: Owner 2026-11-28 at the Phase 06 Stage 1 confirmation: the XRP escrow dates stay on-chain evidence only (`xrpl-escrow`, REF 12.1); they never become schedule events by themselves. The curated XRP entry cites Ripple's 2017 insight article, whose 55-month schedule has ended, so a schedule event needs a current statement Ripple itself publishes. No curation batch is assigned to this yet.
- **Problem:** The curated XRP entry rests on `https://ripple.com/insights/explanation-ripples-xrp-escrow/` (2017: 55 billion XRP placed in 55 monthly escrows, one released each month). That 55-month schedule ended. On chain (XRPL `account_objects`, Phase 06 Stage 1 check) Ripple's escrow accounts still show escrows of 1 billion XRP finishing on the 1st of each month, but on-chain data is evidence only, not the project's statement of a schedule, so the entry cannot list those releases as events.
- **Source path:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md (sections 12.1 on-chain evidence, 12.3, 12.5 source text); process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_PLAN_16-11-26.md (design decisions 17 and 19, Stage 1 execution record); api/data/pair_trading/unlock_schedules/ripple.json; process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md (Owner Decisions, XRP escrow dates).
- **Fix option:** In a later curation batch, a curation worker reads Ripple-controlled pages only (ripple.com insights and press pages, Ripple's quarterly XRP Markets Reports, `ripple.com/.well-known/xrp-ledger.toml`), page by page, robots and bot checks respected, for a current statement of the monthly escrow release (amount, cadence, what happens to unreleased XRP, start date). If one exists, the worker proposes an updated XRP entry (quoted verbatim, one link per event, `checked_at`), and the owner reviews it entry by entry in `show`; the escrow check keeps comparing it with the on-chain escrows. If none exists, the entry records "checked, no current schedule statement" in `checked_sources` and the on-chain dates stay evidence only. Owner of the work: Phase 06 curation (Stage 1 later batch or Stage 2).
