---
name: plan:step-1-lakehouse
description: "Step 1 of the big upgrade plus MF-1b: a bitemporal DuckLake store on DuckDB 2.0.1 (catalog spec 1.0), full FRED vintages, deep bars, daily snapshots, Hyperliquid universe, perp mirror, the MF-1a archives and full funding history, a research worker and a zero-lookahead canary. Six PRs, everything off by default."
date: 26-12-26
status: written 26-12-26; waits for the plan check (D-53), then the owner's ENTER EXECUTE MODE
metadata:
  node_type: memory
  type: plan
---

# Step 1 + MF-1b: bitemporal lakehouse - PLAN

**Date**: 26-12-26
**Status**: written; waits for the plan check of a fresh session (D-53) and the outside review, then ENTER EXECUTE MODE
**Complexity**: COMPLEX (six PRs in order, four new collectors, one new process, two new database openers)

Spec: `process/research/specs/step-01-bitemporal-lakehouse-spec.md` (spec branches, `000fc63d`), called "S1" below. MF-1b: `momentum-factor_SPEC_14-12-26.md` sections 4, 15 and 18, called "MF". Decision: D-39 (approved 21-12-26). The spec holds the exact schema, rules W1 to W6, read rules and gates G1 to G13. This plan does not repeat them; it fixes the order, the open points and the differences.

## Overview

Every page today stores the latest value and forgets what it said before. A backtest on such data sees corrections that nobody knew at the time. Step 1 adds one store where each value carries two times: when it happened and when it became known. No page reads it yet. Everything ships turned off, and the owner turns it on.

## Scope

In: S1 sections (a) to (e), addendum A3 datasets `lake_hl_perp_bars`, `lake_hl_funding_all`, `lake_hl_ctx_hourly` (lake side, equities DEX `xyz` included) and `lake_xv_binance_usdm`.
Out: the DuckDB pin (own PR first), Step V's V-0 data (A3-8: own plan beside PR 5 and PR 6), any reader route (Step 2), and every S1 non-goal.

## Facts checked for this plan (26-12-26)

Probes ran in a throwaway folder with a private `extension_directory`; nothing was installed on the PC.

| # | Fact | Consequence |
|---|---|---|
| F1 | DuckDB 2.0.1 accepts `DUCKLAKE_VERSION '1.0'`, `META_BUSY_TIMEOUT 15000` and `META_JOURNAL_MODE 'WAL'` in one ATTACH; `lake.options()` gives `version 1.0` and `data_inlining_row_limit 0`; the catalog stays in WAL | Three S1 spikes closed. That the timeout value reaches SQLite is not proven; M2's lock stays the guard |
| F2 | DuckDB 1.5.6 opens and counts that catalog read-only | The way back of S1 F9 works |
| F3 | DuckLake enforces NOT NULL and refuses PRIMARY KEY and CHECK. A one-row insert writes a Parquet file. READ_ONLY refuses writes. `allow_extension_repositories = 'forbidden'` works after LOAD | As S1 assumed; uniqueness stays in `catalog_store` |
| F4 | `sqlite_version()` does not exist in the 2.0.1 extension | Drop that check; record `extension_version` from `duckdb_extensions()` in `ingest_runs.meta_json` |
| F5 | M6 on this PC, 10 minutes, two processes: 569 commits and 2,804 reads, 0 errors, no read went back; commit p95 0.10 s, read p95 0.03 s, largest WAL 0.08 MB | M6 passed |
| F6 | The MF-1a bar archive (57 MB) loaded with W2's comparison, 1 thread, 512 MB, 200,000 rows a commit: 2,139,023 candles, 10,637,604 rows, 3,415 series, 102 s, peak memory 293 MB, slowest commit 2.8 s, 87 MB in 1,275 files; merging took 9 s and left 77 files, 127 MB | Storage budget holds. Peak memory is above MF's 150 MB (P9). The two sizes are kept as measured; the larger one counts |
| F7 | One 1h series (5,114 rows) reads in 0.43 s from the merged lake | Good enough for the worker; Step 2 sets page budgets |
| F8 | Archive lines are not all data: each run also stores a `{"type":"meta"}` answer (a dict), and 243 candle answers are empty lists | Ingest goes by `request.type`, never by position |
| F9 | Funding `time` carries milliseconds of jitter (`1797278400045`) | Hour = `time` floored to the hour; more than 60 s off the hour is flagged |
| F10 | Hyperliquid paid more than 0.5 %/hour before the cap change: OM -0.0132 (13-02-2026), CANTO 0.0104 (12-08-2024), IP -0.0055 (29-06-2026). PNUT hit exactly -0.005 on 16-12-2026 | S1 A3-1 and MF 4.2 ("above 0.005 raises") would stop the full backfill (P5) |
| F11 | All 58 delisted coins still return daily candles to their last day; LOOM funding starts 28-09-2023 | Delisted coins join the funding backfill |
| F12 | The hourly context archive holds `marginTables` and `marginTableId` | Dated margin tiers need no new call |
| F13 | `audit_batch(dataset_id, df, ctx)` is in `api/data/reliability/audit.py:531`; the supervisor opens `audit_run` around each handler. `test_audit_coverage_guard.py` exempts the MF-1a archives and `direction_option_marks` with "the lake audits on ingest (Step 1)" | The lake writer calls it; the guard rows change in PR 2, PR 3, PR 5 and PR 6 |
| F14 | Pins on main: 7 SQLite openers, 2 DuckDB openers (`test_p0_guards.py:146-147`); the `research_lake` set (`test_hl_archive.py:262`); dataset ids (`test_p1a_dataset_specs.py`, `test_p1b_dataset_specs.py`) | Each PR moves its own pins |
| F15 | `C:` has 13 GB free of 119 GB; the PC has 8 GB of memory | P10 |
| F16 | `ci.yml` runs pytest in two shards with `-n auto`; there is no `timing` marker | PR 1 adds the marker and its own `-n 0` step |

## Decisions taken in this plan (owner may override before EXECUTE)

| # | Decision | Why |
|---|---|---|
| P1 | Six PRs, each off by default and mergeable alone (table below) | One PR would be too large to review on one exact head |
| P2 | **MF-1b is a separate dataset `lake_archive_ingest`** (no provider call, disabled by default). It reads finished archive files and writes the lake. The three capture jobs do not change | Capture must never fail because of the lake: a missed context hour is lost for good. Differs from S1's sync log ("gain lake ingest") |
| P3 | Live or backfill is decided per archive answer. Go-live = start of the first `lake_archive_ingest` run, stored once in `ingest_runs.meta_json`. Answers received before it give `backfill` rows; later answers give live rows at commit time. `first_live_mirror` is the first live event per series; a backfill row at or after it is refused | Same meaning as MF 4.3, without tying it to the fetch job |
| P4 | A bar enters the lake only if its close time `T` is before the answer's `received_at_utc` | Archives also hold the bar that was still forming |
| P5 | Funding is stored as received. A rate above the cap of its date gets `quality_flag = 'provider_flagged'`, keeps its value and is counted; the run goes on. Cap: 0.04 until the first proven 0.005 cap (16-12-2026 18:00 UTC), 0.005 after it | F10. **Depends on agy's judgement of change note H1**; the build follows the judged text |
| P6 | W2 compares only within the batch's own event range and uses the row with the greatest `knowledge_ts_utc`. Backfills are sorted by series and time, in parts of at most 200,000 rows | F6 was measured this way; the partition filter keeps old months closed |
| P7 | The full funding backfill is a job inside `lake_archive_ingest`'s own CLI (`lake_backfill_funding.py`), archive first, then lake; all listed and delisted names; resumable by cursor; at most 235 weight a minute through the shared bucket | MF 4.6 |
| P8 | `lake_xv_binance_usdm` reads `data.binance.vision` for the past and `fapi` for the newest days. The two must agree on 20 overlapping days, else `venue-mismatch` and no write | The bulk files keep delisted symbols (MF spike) and their terms allow personal backtests |
| P9 | Memory limit for a lake job: 300 MB peak, measured in PR 5, one heavy job at a time through `hl_archive.HEAVY_LOCK`, deferred below 512 MB free | F6 measured 293 MB with pandas-free Arrow batches. MF's 150 MB is kept for fetch jobs |
| P10 | Lake jobs refuse to start with `low-disk` (status `warning`) when the data disk has less than 3 GB free. Captures are not touched | F15. A full disk would also stop the captures that cannot be repeated |
| P11 | Lake timestamps are read through Arrow or `.df()`, never `fetchall()` | S1 audit fixes; also keeps the pin PR's rule |
| P12 | D-39 is recorded in `decisions.md` and moved in `north-star.md` by PR 1 | "Every build PR" rule |

## The six PRs

| PR | Content | Gates |
|---|---|---|
| 1 Core | `catalog_store.py` (bootstrap, attach, writer lock, lake gate M7, `append_batch`, `as_of`, `latest`, `legacy_views`, `normalize_instrument`), `install_duckdb_extensions.py`, one CI install step, `timing` marker and step, lake guard, canary, D-39 | G1, G2, G8 (lock, gate), G9, G10 |
| 2 Existing feeds | `lake_ingest.py`, `hl_universe_adapter.py`; datasets `lake_ohlcv_mirror`, `lake_snapshot_archive`, `lake_hl_universe`, `lake_perp_mirror`, `lake_maintenance` | G4, G5, G6, G6b, G8 (maintenance), G11 |
| 3 FRED | `fred_alfred_adapter.py`, `set-fred-key.ps1`, key load in `start-api.ps1`, the notice in `web/app/layout.tsx`; dataset `lake_fred_alfred` | G3, G12 |
| 4 Worker | `experiments_queue.py`, `research_worker.py`, start and register scripts, systemd unit, `lake_soak.py` | G7 |
| 5 MF-1b | `lake_archive_ingest`, `lake_backfill_ohlcv.py`, `lake_backfill_funding.py` | G4b, AC-MF-4 (with P5), 5, 6 |
| 6 Binance | `binance_usdm_xv_adapter.py`, dataset `lake_xv_binance_usdm` | P8, AC-MF-5 for the new series |

PR 2 needs PR 1. PR 3, 4 and 5 need PR 2. PR 6 needs PR 5. After PR 6: the owner's switch-on, then G13 and AC-MF-7.

## Touchpoints

- **New:** the files in the table above; tests as named in S1 (e), plus `api/tests/data/test_lake_archive_ingest.py`, `test_lake_backfill_funding.py`, `test_binance_usdm_xv.py`.
- **Changed:** `api/data/dataset_registry.py`, `api/data/supervisor_adapters.py` (`build_default_handlers`), `api/tests/tooling_guards/{test_freshness_coverage_guards,test_p0_guards,test_audit_coverage_guard}.py`, the dataset pins of F14, `test_cache_split_roots.py`, `api/pyproject.toml` (marker only), `.github/workflows/ci.yml`, `deploy/start-api.ps1`, `deploy/README.md`, `api/scripts/BOOTSTRAP.md`, `web/app/layout.tsx`.
- **Docs per PR:** `current-state.md`, `MASTER-PLAN.md` (P18), within the D-12 sizes. PR 1 also `decisions.md` and `north-star.md`.
- **Untouched:** the S1 "Strictly untouched" list, and the MF-1a capture modules `hl_archive.py`, `hl_perp_bars_adapter.py`, `hl_funding_all_adapter.py`, `hl_ctx_hourly_adapter.py`.

## Blast Radius

- With every lake dataset off (default), no lake, queue or new archive file is opened (G11). A merge changes no page and no running job.
- When on: up to seven more supervisor datasets share the four job threads of `mysite-api`. Limits: 1 DuckDB thread, 512 MB, one heavy job at a time, disk stop (P10).
- `web/app/layout.tsx` changes every page by one line (PR 3).
- **Shared files with Antigravity:** E-1 PR 2 changes `api/pyproject.toml`; E-1 PR 3 changes `ci.yml`. PR 1 changes both. Only one of them may be open at a time: PR 1 opens after E-1 PR 2 has merged, and E-1 PR 3 and PR 1 agree on the order in MASTER-PLAN before either opens.
- Way back: turn the datasets off, or delete `lake/`. The archives stay and can fill a new lake.

## Implementation Checklist (failing test first, one commit each)

**Step zero (before PR 1 code; results go into the PR text)**
1. On merged DuckDB 2.0.1, repeat F1 to F3 against the locked version.
2. Data-root move: copy a lake to another path and attach it. Record whether `OVERRIDE_DATA_PATH` is needed on every attach.
3. Orphan delete on Windows with `dry_run`, then for real, with a trailing `/`.
4. Time of `audit_batch` for 3,415 series of one batch. Above 30 s, group series of the same class in one call, still with one verdict per series, and record it.

**PR 1 Core**
5. Guard tests first: opener lists (8 SQLite with `catalog_store.py`, 3 DuckDB; the ninth SQLite opener comes with PR 4), no `INSTALL` at runtime, no `AUTOMATIC_MIGRATION` or `ducklake_default_version`, no lake write outside `catalog_store.py`; each red on a planted file.
6. `install_duckdb_extensions.py`, the CI step, the `timing` marker and its `-n 0` step.
7. Bootstrap, attach, version check, writer lock (killed child process frees it), lake gate.
8. `normalize_instrument` and the `series_id` rules, including `8h` and `xyz:AAPL` to `xyz.AAPL`.
9. `append_batch` with W1 to W6, `audit_batch`, cut-off answer, moving window; then `as_of`, `latest`, `legacy_views`.
10. The canary with N1 to N5 red as specified. Record D-39.

**PR 2 Existing feeds**
11. OHLCV mirror with gaps. 12. Snapshot archive and `first_seen_audit`. 13. Universe adapter, with `margin_table_id` (F12, if agy approves H4). 14. Perp mirror. 15. Maintenance, disk stop, 14 backups. 16. Registry rows, handlers, audit guard rows, rollback test G11.

**PR 3 FRED**
17. Recorded fixtures and the vintage pull with stitch, retraction, `count` and pacing tests. 18. The two PLAN VERIFY probes of S1 b1 with the owner's key; without a key they are marked open and the dataset stays off. 19. Key script, notice line and its test.

**PR 4 Worker**
20. Queue with leases (fake clock), then the worker with `lake_probe` and `canary_selftest`. 21. Start and register scripts, systemd unit, isolation guard, `lake_soak.py`.

**PR 5 MF-1b**
22. Archive reader: by request type (F8), closed bars only (P4), sha256 checked, a damaged file is reported and skipped. 23. Bars, funding (F9, P5, spreading before 2023-06-08) and contexts, with P3. 24. BTC and ETH agree with the b2 and b5 series. 25. `lake_backfill_ohlcv.py`. 26. `lake_backfill_funding.py` with kill-and-resume test. 27. Load a copy of the real archive in a scratch data root on the PC; record rows, size, time and memory against F6.

**PR 6 Binance**
28. Bulk and REST readers, checksum check, overlap check (P8), delisted symbols, 8h funding.

## Public Contracts

- Python, for later steps: `catalog_store.as_of(series_ids, t0, *, ingest_cutoff, start, availability)`, `catalog_store.append_batch(...)`, `catalog_store.normalize_instrument(raw, source_id)`, `CAUSAL_READERS`, and the six observation columns, exactly as in S1 (a).
- New dataset ids shown on `/system`, all turned off: `lake_ohlcv_mirror`, `lake_snapshot_archive`, `lake_hl_universe`, `lake_perp_mirror`, `lake_maintenance`, `lake_fred_alfred`, `lake_archive_ingest`, `lake_xv_binance_usdm`, and the worker `mysite_research_worker`.
- No HTTP route is added or changed.

## Phase Completion Rules

A PR counts as done only when all of these hold:
1. Its gates pass on the exact head in CI, and the tests were seen failing before the code existed.
2. A reviewer who built nothing in this step has approved that head, and every finding is fixed.
3. It is merged by the owner, main's CI is green, and the live site still answers with the lake off.
4. `current-state.md` and P18 say what is built. "Built" is not "live": Step 1 is live only after the switch-on and the 72-hour check.

The next PR starts after that. Test context: `process/context/all-context.md` and `process/context/tests/all-tests.md`.

## Acceptance criteria

- Every gate G1 to G12 of S1 (e) passes in the PR named above, with the numbers measured in S1's table. AC-MF-4 is read with P5.
- Canary: largest difference exactly 0.0 for every series class, never skipped.
- With everything off, page answers are byte-identical to the state before Step 1.
- Loading the real archive gives 0 new rows on the second run.
- After switch-on: 72 hours with no API restart caused by lake jobs and a supervisor heartbeat gap under 60 s (G13); lake size within 1.5 times the MF 4.5 estimate after 30 days (AC-MF-7).

## Verification Evidence

| What | Command or check | Tier | Result |
|---|---|---|---|
| Core, guards, canary | `uv run --project api pytest api/tests/data/test_catalog_store.py api/tests/tooling_guards -q` | Fully-Automated | pending |
| Each PR's own test files | `uv run --project api pytest <files> -q` | Fully-Automated | pending |
| Timing tests | `uv run --project api pytest api -m timing -n 0 -q` | Fully-Automated | pending |
| Whole suite | GitHub CI on the exact head | Fully-Automated | pending |
| No page change | Playwright `freshness-all-pages`, `system-status`; Vitest | Fully-Automated | pending |
| FRED probes | one hand run with the owner's key | Hybrid | pending |
| Real archive load | step 27 on the PC | Hybrid | pending |
| Switch-on and 72 h | `/system`, API log, heartbeat | Agent-Probe | pending |

## Test Infra Improvement Notes

- CI needs the DuckLake, SQLite and Parquet extensions: one install step, no runtime download. A missing extension fails the canary; it never skips it.
- Tests build their lakes under `tmp_path` and never use the real data root.
- The local full suite has known failures from this PC's environment; CI decides.

## Open items for the owner

1. The free FRED key: needed for step 18 and for turning on `lake_fred_alfred`, not for merging.
2. One run of the extension install on the PC, at switch-on.
3. Disk space: 13 GB free is enough for the first year (about 1 GB once and 2 GB a year), but it is also shared with everything else on `C:`.

## Entry gate (to EXECUTE)

1. The DuckDB 2.0.1 PR is merged and its live check is done.
2. agy has judged `wave3-hyperliquid-charts-terms-change-note_26-12-26.md`, items H1 and H4.
3. This plan's check gives `Gate: PASS`, and the outside review of Step 1 (D-53, point 4) is answered.
4. The owner types ENTER EXECUTE MODE.

## Resume and Execution Handoff

- Branch `claude/step1-lakehouse`, worktree `C:\Users\jamir\Documents\my_site-step1`. Each PR gets its own branch from the newest `main`: `claude/step1-pr<n>-<slug>`.
- Read S1 and MF sections 4, 15 and 18 again before each PR; the code moves.
- The builder writes no Gate line. A reviewer who built nothing checks each PR's exact head.

## Validate Contract

- **Validator:** Antigravity (D-53 independent plan check, round 1, 26-12-26)
- **Checked head:** `4a6cab10` on `claude/step1-lakehouse` (base `main` `cdeb25ef`)
- **Report:** `~/Documents/step1-plan-check-r1_26-12-26.md`
- **Gate: CONDITIONAL**
- **Required repairs before `Gate: PASS`:**
  - **F-1 (HIGH):** P3's `received_at_utc >= go_live` live rule misclassifies `lake_backfill_funding.py` (P7) runs after `go_live` as live (`ok`) instead of `backfill`, breaking `as_of(..., availability='exchange_close')` visibility and `first_live_mirror`. Exempt backfill-origin writes, enforce chronological archive processing, and state `knowledge_ts_utc = commit_time` (W6).
  - **F-2 (HIGH — lookahead/off-by-one):** F9 floors funding `time` to the payment hour `h` instead of rounding to nearest hour and subtracting `1h` (`event_ts_utc = payment_hour - 1h`, S1 A3-1 / MF 4.2); negative millisecond jitter causes a 1-hour lookahead. State the same period-open rule (`- 8h`) for PR 6 Binance funding (S1 A3-7).
  - **F-3 (MEDIUM):** Change P4 from `T < received_at_utc` to `t + step <= received_at_utc` (1 ms forming-bar edge); clarify P6 so W3 withdrawal checks load all active stored dates `>= min(batch.event_ts_utc)` (no upper bound that misses a withdrawn trailing date).
  - **F-4 (MEDIUM):** Specify `lake_archive_ingest`'s cadence/upstream (P2) and 20-min `HEAVY_LOCK` yield (P9); account for `AC-MF-2`, `AC-MF-3`, and `AC-MF-35`; record the S1 (c) N5 `deploy/migrate-data-root.ps1` verification; add `lake_backfill_funding.py` to `require_single_root()` / `test_cache_split_roots.py` and `enable_external_file_cache=false` for legacy views.
