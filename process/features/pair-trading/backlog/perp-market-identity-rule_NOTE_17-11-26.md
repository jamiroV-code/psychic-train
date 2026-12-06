---
name: note:perp-market-identity-rule
description: "Backlog: perp-market identity rule needed before Phase 02/04 perp data"
date: 17-11-26
feature: pair-trading
---

# Perp-market identity rule needed before Phase 02/04 perp data (backlog note)

- item: B-e (perp-market-identity-rule)
- status: BLOCKED
- reason: Owner decision 2026-11-17 (D-PT-PERP): deferred to Phase 02 research.
- **Problem:** The CoinGecko free mapping covers spot tickers only, so the G6 registry (`c3792419`) leaves every perp market `unverified` (308 unverified rows in total). No perp bar or activity figure can attach until a perp identity rule exists.
- **Source path:** `api/data/pair_trading/identity.json`, `api/scripts/pair_trading_identity_probe.py`, contracts REF section 5; process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_PLAN_16-11-26.md.
- **Fix option:** Phase 02 research proposes a verification rule for perp markets (venue contract fields, underlying asset, multiplier evidence) and the owner approves it before Phase 02 or 04 shows perp data.
