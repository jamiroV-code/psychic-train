---
name: context:retirement-ledger
description: "Every temporary item of the big upgrade, with a condition one can check for its removal (D-50, Step C section (d))."
keywords: retirement ledger, temporary, shadow, compatibility, removal, cleanup, step c, d-50
date: 25-12-26
---

# Retirement Ledger

Rules: D-50 and the Step C spec, section (d). Every PR that adds something temporary adds a row here. "May go when" is something one can check, never "later" or "when stable". Rows T1 to T26 come from the Step C spec; their files do not all exist yet, and Step C phase C0 gives each its real path.

| Id | Item | Created by | May go when | Proof | Status |
|---|---|---|---|---|---|
| TR-1 | Shadow mode of the Step R checks `unit-shift`, `jump` and `shrunk` (`CHECK_MODES` in `api/data/reliability/audit.py`): counted and written, never refused | Step R, R1 (P1) | Each check moves to `enforce` in its own PR; `unit-shift` only once the owner can accept a real change of unit without touching files. The row goes when all three say `enforce` | - | open |
| TR-2 | `gh_snapshot_sync` in `api/data/supervisor_adapters.py` with its two shape checks, and its entry for `merge_onchain_series` in the audit coverage guard (`test_audit_coverage_guard.py`, `WRITERS`) | main; kept unaudited by Step R R1 | Nothing calls it since D-36: remove the function, its tests and the guard entry together, with the four proofs (Step C) | - | open |
| TQ-0 | 5 temporary F28 CoinGecko entries in `web/e2e/skipped-tests-allowlist.json` (`pair-trading-pair`, `pair-trading-screen`, `pair-trading-section`, `pair-trading-supply` x2) | Step Q E-1 PR 1 | Step Q E-1 PR 2 installs `coingecko_store.DEFAULT_CODEC` test codec in `comparison_e2e` and removes all 5 `test.skip` calls | `web/e2e/skipped-tests-allowlist.json` is `[]` and `pnpm --filter web test -- e2e-inventory-guard` passes | open |
| T1 | `web/public/islands/spread-chart.js` entry, kept as "thin compatibility entry" | Step 3 (d) 4 | Every wrapper uses its own entry in `island-loader.ts` | - | not built yet |
| T2 | Pair Trading re-exports of `epoch-sync.ts`, `EpochSyncProvider.tsx`, `ReadoutStrip.tsx` | Step 3 (e) | No import of the old path. Rewrite the imports in the same PR | - | not built yet |
| T3 | Pair Trading re-exports of `quant-mode.ts`, and the parts of `keymap.ts`, `SectionKeys.tsx`, `QuantModeToggle.tsx` that only pass through | Step 4 (e) | As T2. The storage key `pt.quantMode` **stays**: renaming it would lose each device's choice | - | not built yet |
| T4 | The text `disabled_reason="research lake off until D-39 approval"` | Step 1 | Corrected in the Step 1 spec on 23-12-26, before anything was built. C0 only checks that the old text is nowhere | - | not built yet |
| T5 | `api/scripts/step_o_spikes.py`, its exemption in the provider-host guard and the test that nobody imports it | Step O | Its checks have run and O-4 is live. All three go together | - | not built yet |
| T6 | `mysite-narrative-bot` unit and launcher, its row in the d2 table, the `Conflicts=` line, and the bot's own LLM budget file with its separate Cloudflare check | main, replaced by Step O phase O-4 | `mysite-operator-apply` has run 30 days and the bot's own LLM calls go through the LLM task (A20) | - | not built yet |
| T7 | `migrate_legacy_etf_budget()` and the fallback to `htf-budget/budget.sqlite3` | main | Ops g1 is settled and the supervisor store holds the value. The ledger file itself moves, it is never reset | - | not built yet |
| T8 | `api/scripts/lake_soak.py` | Step 1 | Soak passed on the laptop and its result is in the Step 1 report | - | not built yet |
| T9 | `experiments_shadow.sqlite3` and other output of Step 8A's shadow soak | Step 8A | AG-G7 passed and its report is filed. The `shadow` mode stays (K6). Owner's list | - | not built yet |
| T10 | Windows scripts of Step 10 (`register-exec-task.ps1`, `start-exec.ps1`, `set-hl-agent-key.ps1`), Step 11 (`register-exec-watch-task.ps1`) and Step 8 (`run-discover-propose.ps1`) | Steps 8, 10, 11 | With C6. `owner-run` and the units replace them | - | not built yet |
| T11 | `mysite-exec-paper`, its user and root `/var/lib/my_site_exec_paper` | Step 10 | **Not automatic.** Useful for testing later changes. Owner's choice in C0; default is to keep it | - | not built yet |
| T12 | `process/general-plans/active/external-heartbeat_10-12-26/` | main | Superseded by ops (j). Goes to the archive in C4 | - | not built yet |
| T20 | `deploy/run-htf-refresh.ps1`, `deploy/run-perp-collector.ps1`, `deploy/register-route-feeder-task.ps1` | main | Its four proofs (Step C (c)) pass and it is on the approved deletion list. Seen: Their tasks were retired in the RFC-005 cutover. The first is named only in documents; the other two still have shape tests. Only the launchers: `route_feeder.py` stays (K6) | - | candidate |
| T21 | `components/onchain/SourceMethodBadge.tsx` | main | Its four proofs (Step C (c)) pass and it is on the approved deletion list. Seen: No import | - | candidate |
| T22 | Unused exports in `web/` | main | Its four proofs (Step C (c)) pass and it is on the approved deletion list. Seen: Mostly an `export` keyword too many. Remove the keyword, not the function. Skip K12 files | - | candidate |
| T23 | One-time scripts with no caller: `migrate_narrative_config`, `backfill_liqtide_series`, `backfill_pytrends_history`, `compare_composite_variants`, `check_component_reproduction`, `diagnose_weekly`, `pair_trading_probe_*`, `pair_trading_{pair,screen}_timing` | main | Its four proofs (Step C (c)) pass and it is on the approved deletion list. Seen: No caller in code or deploy files; the first three have their own tests. Some may be hand tools; the owner list says which stay | - | candidate |
| T24 | `COIN_CATEGORY_MAP` alias; the three "compatibility bridges" in `refresh_worker.py`, `spot_volume_refresh.py` and `equities_refresh.py`; `excluded_counts` "kept for the old web" in `api/models/discovery.py` | main | Its four proofs (Step C (c)) pass and it is on the approved deletion list. Seen: Marked as compatibility in their own comments | - | candidate |
| T25 | The 51 + 22 entries of the two frozen legacy allowlists | main | Its four proofs (Step C (c)) pass and it is on the approved deletion list. Seen: The goal is fewer, not zero. Only files that change anyway, and only where the store path stays the same | - | candidate |
| T26 | `override-dependencies` for `certifi`, `multidict` and `urllib3` in `api/pyproject.toml` (PR #347) | main | Its four proofs (Step C (c)) pass and it is on the approved deletion list. Seen: `ccxt` is locked at a release that asks for fixed versions itself (4.5.98 does): then remove the override and run `uv lock` | - | candidate |
