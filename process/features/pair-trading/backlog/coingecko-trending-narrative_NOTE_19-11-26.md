---
name: note:coingecko-trending-narrative
description: "Backlog: CoinGecko trending searches for the narrative section"
date: 19-11-26
feature: pair-trading
---

# CoinGecko trending searches for the narrative section (backlog note)

- item: B-f (coingecko-trending-narrative)
- status: BLOCKED
- reason: The narrative section's CoinGecko jobs run on GitHub runners, so this needs a GitHub Actions secret for a Demo key (`.github/` and secrets need explicit owner approval) and it belongs to the narrative section, outside the Pair Trading program.
- **Problem:** The owner's 19-11-26 CoinGecko plan names trending searches (`GET /search/trending`, Demo plan) as useful narrative context, but no Pair Trading phase may collect or show it.
- **Source path:** process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md (section 16); https://docs.coingecko.com/demo/reference/trending-search.md.
- **Fix option:** Narrative section owner decides; if yes, a separate key or the same key's budget split agreed with the 9,500/month cap in REF 16, a GitHub Actions secret approved by the owner, and the narrative section's own plan.
