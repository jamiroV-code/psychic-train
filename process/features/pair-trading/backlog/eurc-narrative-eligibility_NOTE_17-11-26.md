---
name: note:eurc-narrative-eligibility
description: "Backlog: EURC (euro stablecoin) passes narrative eligibility"
date: 17-11-26
feature: pair-trading
---

# EURC passes narrative eligibility (backlog note)

- item: B-d (eurc-narrative-eligibility)
- status: BLOCKED
- reason: Eligibility belongs to the narrative section; Pair Trading mirrors it by contract and must not change `api/analytics/attention/`.
- **Problem:** Owner observation 2026-11-17 during Phase 01: EURC, a euro stablecoin, is in the narrative eligible list (74 coins on the real store, snapshot 2026-11-11) and therefore in the Pair Trading coin list. Pair Trading keeps mirroring.
- **Source path:** `api/analytics/attention/discovery.py` (`eligibility`), `api/data/attention/discovery.json` class rules; process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_REPORT_16-11-26.md.
- **Fix option:** Narrative section owner decides whether stablecoins pegged to non-USD currencies are excluded by the class rules; Pair Trading follows automatically through parity.
