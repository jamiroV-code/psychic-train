# pair-trading

<!-- Part of my_site -->

## Scope

The Pair Trading section at `/pair-trading` (planned): every coin that passes the narrative top-100 filters compared from a shared starting point, a long/short leg workbench with per-exchange trading activity, a headline feed, unlock and supply evidence, a multi-coin catalyst timeline and market-condition numbers. Data only, free sources only, every value with its source, date and an honest missing state. It is separate from the shipped cointegration page at `/pairs`, which this feature never changes.

## Key Source Files

None exist yet. Planned paths (all proposals) are listed per phase in
`active/pair-trading_16-11-26/phase-blast-radius-registry.md`.

## Related Context

- `process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md` -- the frozen SPEC (canonical; not copied here)
- `active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md` -- program order, gates, owner decisions, blockers
- `active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md` -- shared interfaces for all phases
- `process/context/all-context.md` -- root router
- `process/context/data-sources/all-data-sources.md` -- provider rules and the new-dataset approval workflow
- `process/context/tests/all-tests.md` -- test runners and standing lessons
- `process/features/narrative-mindshare/_GUIDE.md`, `process/features/cointegration-screener/_GUIDE.md` -- neighbouring features (read-only for this one)

## Current Status

Status: Phase 01 (Identity) ✅ VERIFIED (owner confirmed 2026-11-17) on branch `claude/pair-trading-p01-identity` (not merged): `/pair-trading` section, coin list, identity registry (`status: reviewed`), source gate; real-store parity 74 = 74. Phase 06 Stage 1 and Phase 02 at RESEARCH (started 2026-11-17); phases 03-05 and 07-09 not started. Report: `active/pair-trading_16-11-26/phase-01-identity_REPORT_16-11-26.md`.

## Folder Contents

```
process/features/pair-trading/
  active/       -- in-progress plans for this feature (each task lives inside a {slug}_{date}/ task folder)
  completed/    -- archived completed plans (created when first needed)
  backlog/      -- deferred/future plans (created when first needed)
```

All artifacts (plans, specs, reports, references) colocate inside each `{slug}_{date}/` task folder. Do NOT create `reports/` or `references/` sibling dirs.
