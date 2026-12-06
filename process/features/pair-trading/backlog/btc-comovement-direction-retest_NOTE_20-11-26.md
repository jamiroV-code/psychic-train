---
name: note:btc-comovement-direction-retest
description: "Backlog: re-run the pre-registered BTC co-movement direction test on the site's own bars after six months"
date: 20-11-26
feature: pair-trading
---

# BTC co-movement direction re-test on the site's own bars (backlog note)

- item: B-g (btc-comovement-direction-retest)
- status: BLOCKED
- reason: Owner decision 2026-11-20: research candidate, not a feature. Blocked until six months of Phase 02 1h bars exist for the eligible list (Phase 02 is still in EXECUTE).
- **Problem:** The pre-registered study (`research-btc-correlation.md`, 2026-11-20) found no direction result that survives costs: decorrelation follow and fade, residual momentum and reversal, and residual baskets failed in-sample correction, the holdout, or both. It used outside data. The owner wants the same test re-run on the site's own collected bars before any direction is ever considered.
- **Source path:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md (section 17.5); process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md (research candidate RC-CM-1).
- **Fix option:** Once six months of own 1h bars exist, re-use the original pre-registration (`PREREG.md`) unchanged, with costs and funding, out of sample. Report the result to the owner as research. The site shows no direction unless the owner later decides otherwise under the SPEC's research-candidate rules.
