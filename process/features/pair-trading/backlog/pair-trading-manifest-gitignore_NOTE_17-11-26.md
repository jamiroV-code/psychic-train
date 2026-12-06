---
name: note:pair-trading-manifest-gitignore
description: "Backlog: add a .gitignore line for web/e2e/.pair-trading-manifest.json"
date: 17-11-26
feature: pair-trading
---

# Pair Trading E2E manifest needs a .gitignore line (backlog note)

- item: B-a (pair-trading-manifest-gitignore)
- status: BLOCKED
- reason: `.gitignore` is outside every phase's registry rows; only the Master Planner may edit it.
- **Problem:** Every `pair-trading-screen` E2E run writes `web/e2e/.pair-trading-manifest.json`; it is left untracked and must be kept unstaged by hand in every lane.
- **Source path:** `web/e2e/pair-trading-screen.spec.ts`, `api/scripts/seed_e2e_pair_trading.py`; process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md (E12).
- **Fix option:** Master Planner adds `web/e2e/.pair-trading-manifest.json` to `.gitignore`.
