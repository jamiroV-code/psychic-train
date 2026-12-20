# pair-trading

<!-- Part of my_site -->

## Scope

The Pair Trading section at `/pair-trading` (planned): every coin that passes the narrative top-100 filters compared from a shared starting point, a long/short leg workbench with per-exchange trading activity, a headline feed, unlock and supply evidence, a multi-coin catalyst timeline and market-condition numbers. Data only, free sources only, every value with its source, date and an honest missing state. It is separate from the shipped cointegration page at `/pairs`, which this feature never changes.

## Key Source Files

- API: `api/routers/pair_trading/` (section, screen, pair, supply, headlines, conditions, timeline, export), `api/analytics/pair_trading/` (incl. `timeline_*.py` read model, footprint, study, export), `api/data/pair_trading/` (stores, collectors, `sources.json`, curated `unlock_schedules/`), `api/models/pair_trading/`.
- Web: `web/app/pair-trading/`, `web/components/pair-trading/`, `web/lib/pair-trading/`, islands in `web/islands/`.
- Tests: `api/tests/pair_trading/` (incl. `no_verdict.py`, the "data, not verdicts" gate), `web/e2e/pair-trading-*.spec.ts`; seeds in `api/scripts/pair_trading_seed/`.

## Related Context

- `process/general-plans/active/pair-trading_16-11-26/pair-trading_SPEC_16-11-26.md` -- the frozen SPEC (canonical; not copied here)
- `active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md` -- program order, gates, owner decisions, blockers
- `active/pair-trading_16-11-26/pair-trading-contracts_REF_16-11-26.md` -- shared interfaces for all phases
- `process/context/all-context.md` -- root router
- `process/context/data-sources/all-data-sources.md` -- provider rules and the new-dataset approval workflow
- `process/context/tests/all-tests.md` -- test runners and standing lessons
- `process/features/narrative-mindshare/_GUIDE.md`, `process/features/cointegration-screener/_GUIDE.md` -- neighbouring features (read-only for this one)

## Current Status

Status (19-12-26): **complete; see `pair-trading_CLOSEOUT_19-12-26.md`** (built vs. specs, checks, the last-day flaws and their fixes, open items). Program Phases 01-09 (`active/pair-trading_16-11-26/`), the UI upgrade (`active/pair-trading-ui-upgrade_12-12-26/`, PT-UI-0 to PT-UI-6) and Timetable v2 (`active/pair-trading-timetable-v2_10-12-26/`, Slices 1-7) are all built and merged; Bundle D (PR #317) was the last build. A lean conformance audit on 19-12-26 mapped all 146 acceptance rows (UI-*, TT-*) to tests and traced every briefing pain point (UI-54). The three task folders stay under `active/` because curated data files and code comments cite their paths; they are finished, not in progress. Open items are backlog notes only (`backlog/`).

## Folder Contents

```
process/features/pair-trading/
  active/       -- in-progress plans for this feature (each task lives inside a {slug}_{date}/ task folder)
  completed/    -- archived completed plans (created when first needed)
  backlog/      -- deferred/future plans (created when first needed)
```

All artifacts (plans, specs, reports, references) colocate inside each `{slug}_{date}/` task folder. Do NOT create `reports/` or `references/` sibling dirs.
