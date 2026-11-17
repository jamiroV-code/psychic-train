---
name: note:next-build-in-ci
description: "Backlog: CI runs no next build and no Playwright"
date: 17-11-26
feature: pair-trading
---

# CI runs no next build or Playwright (backlog note)

- item: B-c (next-build-in-ci)
- status: BLOCKED
- reason: Changing CI touches `.github/`, which needs explicit owner approval and is outside Phase 01.
- **Problem:** The deploy path (`pnpm --filter web build`) and every E2E spec are gated only by workers and the independent tester, never by CI.
- **Source path:** `.github/workflows/`; process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_PLAN_16-11-26.md (Known gaps); process/features/pair-trading/active/pair-trading_16-11-26/phase-01-identity_REPORT_16-11-26.md.
- **Fix option:** Owner decides whether CI adds `pnpm --filter web build` and a Playwright job (cost: install time and a seeded API in CI).
