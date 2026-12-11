# Backlog note - `pairs.spec.ts` stale against the seeded E2E stack (11-12-26)

Found in Phase 09 S8 (`phase-09-integrated-proof_REPORT_16-11-26.md`).

- What fails: `web/e2e/pairs.spec.ts` "cointegrated pair detail: chart range matches the sample window ..." expects
  `Sample: 2024-06-20 → 2026-12-06 (900 days)` and the page shows `Sample: 2024-06-11 → 2026-11-27 (900 days)`.
- Why: the spec belongs to the older cointegration `/pairs` feature (RFC-005, 2026-09-28), not Pair Trading. Its
  expected window predates the fixed E2E epoch `2026-11-27` (`web/e2e/fixture-config.ts` `E2E_EPOCH`) of the seeded
  stack, which ends the sample on that date.
- Status: excluded from the seeded stack. It was never in the `COMPARISON_E2E` `testMatch` of
  `web/playwright.config.ts`; Phase 09 added it for one run and removed it again.
- Phase 09 plan V4 line 7: the `-- pairs` filter meant the Pair Trading specs. `/pairs` unchanged is proven by the
  section spec (`/pairs` opens with its table) and the Exit Gate forbidden-path diff.
- Fix belongs to the `/pairs` feature owner: align the spec's expected window with the fixture epoch and decide
  whether it joins the seeded stack.
