---
name: plan:duckdb-201-pin
description: "Move the api's DuckDB pin from 1.5.5 to 2.0.1 LTS in its own PR before Step 1's PLAN (owner 25-12-26), with the scope of Step 1 spec M5a: open results, multi-file types (#28070), SQL search, transactions, Linux fix, live check."
date: 26-12-26
status: built 26-12-26 (steps 1 to 4); PR in review; live check D7 after the merge
metadata:
  node_type: memory
  type: plan
---

# DuckDB 2.0.1 pin - PLAN

**Date**: 26-12-26
**Status**: built 26-12-26 (steps 1 to 4); PR in review; live check D7 after the merge
**Complexity**: SIMPLE (about 2 to 3 h, 5 steps, no new dependency, no data change)

Spec: `process/research/specs/step-01-bitemporal-lakehouse-spec.md` on the spec branches (commit `21c56a32` or newer), F9, M5 and **M5a** (the scope of this PR); change note `~/Documents/duckdb-201-pin-change-note_25-12-26.md`, judged APPROVE by agy (`~/Documents/change-notes-judgement-2_25-12-26.md`). Owner decision 25-12-26: Step 1 is built on DuckDB 2.0.1 LTS, the pin moves first in its own PR. Owner go to write this plan: 26-12-26. Written against `main` at `cdeb25ef`. Builder: Claude; reviewer: agy (D-53).

## Overview

`api/uv.lock` pins `duckdb 1.5.5`; 1.5 support ends 01-03-2027 and DuckLake gets no further 1.5 release. Step 1 needs 2.0.1. DuckDB today serves two readers only (`cache.py`, `pair_trading/bar_store.py`), both in-memory, so the move is small; this PR proves it and closes the 2.0 traps named in M5a before the lake adds more DuckDB code.

## Facts checked for this plan (26-12-26, on the PC)

| # | Fact | Consequence |
|---|---|---|
| F1 | `uv lock --project api --upgrade-package duckdb==2.0.1` resolves on Python 3.12 (`uv.lock` +11/-25, duckdb only). `api/pyproject.toml` says `duckdb>=1.0` | The lock moves; the floor in `pyproject.toml` moves too (P1) |
| F2 | Whole api suite on 2.0.1 (throwaway worktree): 10,658 passed. Run as CI runs it, the 118 tests of every file that failed in the first run: **3 fail**: `test_duckdb_file_cache_off.py` (2: its helper calls `conn.sql(...).fetchone()`; 2.0 relations have no `fetchone()`) and `test_register_attention_voices_tasks_shape.py` (fails on 1.5.5 too: it reads this PC's Windows tasks). The other 16 failures of the first run came from setting `SCREENER_DATA_ROOT`/`SCREENER_CACHE_ROOT` and fail on 1.5.5 the same way | One test helper to change; nothing in product code fails |
| F3 | DuckDB is opened in two places only (`DUCKDB_CONNECT_ALLOWLIST`): `cache.py:178` (one in-memory connection per thread) and `bar_store.py:71` (a new in-memory connection per call, closed by `with`). No `.duckdb` file anywhere | 2.0's storage format v69 cannot touch us; a revert is clean |
| F4 | `cache.py` reads every result with `.df()`. `bar_store.py` calls `execute(...).fetchone()` at 225, 355, 365 and 464; each is on its own connection and followed only by `execute()` or the end of the `with` (tried 25-12-26: `execute()` after a `fetchone()` works on 2.0.1, `sql()` raises `ResourceInUseException`) | Safe today; made safe for good by P2 and its guard |
| F5 | Multi-file `read_parquet`: `bar_store.py:183` (list, both timestamps cast to `TIMESTAMP`), `:301` (list, `filename = true`, `epoch(ts_open)`), `:463` (list, `min(ts_open)::TIMESTAMP`), `:599`/`:602` (`union_by_name = true`); `cache.py:474` (LiqTide glob, `union_by_name=true`). Every other read is one file | DuckDB issue 28070 (a multi-file read takes its type from the first file; `TIMESTAMPTZ_NS` vs `TIMESTAMPTZ`) can only reach these five |
| F6 | Live data, read-only: all 16,132 Pair Trading bar files store `timestamp[us, tz=UTC]`; screener OHLCV files mix `us` (116) and `ms` (3), read one file per query | No mixed units in any multi-file read today; a guard keeps it so |
| F7 | SQL passed to DuckDB (literals and the `WHERE` fragments of `bar_store`): no `~`, `!~`, factorial `!`, `X'`/`B'` literal, `->` lambda, integer `//` or `%`, `SELECT NULL`, `BEGIN`, `ATTACH`, `INSTALL`; no `begin()`/`commit()`/`rollback()` on a DuckDB connection | M5a points 3 and 4 hold today; recorded in the PR |
| F8 | `scripts/pc-sync/sync-main.ps1:11,190-194`: a changed `uv.lock` runs `uv sync --project api --frozen --group xreader`, then restarts `mysite-api` only if that succeeded. R1's first restart after a new package took about 94 s (`r1-live-check-1h_25-12-26.md`) | The PC picks the pin up by itself; the live check watches that restart |
| F9 | 2.0.1 contains the fix of CVE-2026-97945 (Linux, `MADV_FREE`) | Nothing to set on Debian while the pin is 2.0.x (M5a point 5) |

## Decisions taken in this plan (owner may override before EXECUTE)

| # | Decision | Why |
|---|---|---|
| P1 | `api/pyproject.toml`: `duckdb>=2.0.1,<2.1` | The lock pins 2.0.1; the floor stops a fresh resolve from going back to 1.5, the ceiling stops 2.1 (support and DuckLake version) from arriving without its own PR |
| P2 | `bar_store.py`: one helper `_first_row(conn, sql, params)` that runs `execute(...).fetchall()` and returns the first row or `None`; the four `fetchone()` calls use it | Reads the whole result, so no open result can stay behind (M5a point 1). Each of these queries returns one row, so the cost is nil |
| P3 | A guard test: in the two DuckDB modules, no `.fetchone(` or `.fetchmany(`, and every multi-file `read_parquet` (a list or a glob) is one of a named set of call sites that cast their timestamps or use `union_by_name` | M5a points 1 and 2 stay true when code is added; Step 1's `catalog_store.py` joins the same guard |
| P4 | `allow_extension_repositories = 'forbidden'` (M5a point 6) is **not** in this PR | It belongs to the lake connections and `mysite-research-worker`, which Step 1 creates; today's two connections load no extension |

## Touchpoints

| File | Change |
|---|---|
| `api/uv.lock` | `duckdb` 1.5.5 → 2.0.1 (generated by `uv lock`) |
| `api/pyproject.toml` | `duckdb>=2.0.1,<2.1` (P1) |
| `api/data/pair_trading/bar_store.py` | `_first_row` and its four callers (P2) |
| `api/tests/data/test_duckdb_file_cache_off.py` | `_setting` reads with `fetchall()` |
| `api/tests/data/test_duckdb_2_rules.py` (new) | Open-result test, multi-file type test, guard (P3) |
| Docs | `process/MASTER-PLAN.md` P18, `process/context/current-state.md`, `big-upgrade-map.md` status line; Step 1 F9 needs no edit (it already says the pin PR comes first) |

Not touched: `cache.py` (already reads every result whole), every other module, the deploy scripts.

## Blast Radius

Every DuckDB read of the site: the Screener's price files and LiqTide (`cache.py`), Pair Trading bars (`bar_store.py`), ETF flows and the other `cache._connect()` readers. A wrong result would show as wrong or empty charts, not as stored damage: DuckDB writes nothing (F3). Risks: (1) a 2.0 behaviour change outside the tests: the full suite (F2) and the live check D7 are the nets; (2) the PC restart after `uv sync` takes longer than the sync script's wait, as with R1 (F8): the script retries and alerts; (3) a revert is one PR, clean (F3).

## Implementation Checklist (failing test first, one commit each)

1. `test_duckdb_2_rules.py` and the `test_duckdb_file_cache_off.py` change, on 1.5.5: the guard fails on the four `fetchone()` calls (red), the rest passes.
2. `_first_row` in `bar_store.py`; the guard turns green on 1.5.5.
3. The pin (lock and `pyproject.toml`); the DuckDB tests above, `api/tests/pair_trading`, and the cache and LiqTide tests pass on 2.0.1.
4. Docs (P18, current-state, map).
5. Full api suite in CI on the exact head; PR in draft for the review.

## Acceptance criteria

| ID | Criterion |
|---|---|
| D1 | `uv.lock` resolves `duckdb` 2.0.1 and nothing else changes in it except duckdb's own entries; `pyproject.toml` says `duckdb>=2.0.1,<2.1` |
| D2 | Open results: on a `bar_store` connection, `execute("SELECT 42").fetchone()` followed by `sql("SELECT 1")` raises `ResourceInUseException` on 2.0.1 (the trap is real); `_first_row` followed by `sql(...)` works. No `.fetchone(`/`.fetchmany(` in `cache.py` or `bar_store.py` (guard; a planted call in a temp copy fails it) |
| D3 | Multi-file types: two Parquet files of one bar each, one `ns` and one `us`, read in both orders through `bar_store`'s reader, give the same dtype and values; the same for two LiqTide files through `cache`'s LiqTide read. The guard lists the five multi-file call sites of F5; a new unlisted one fails it |
| D4 | `test_duckdb_file_cache_off.py` passes on 2.0.1 (the external file cache stays off on both connections) |
| D5 | Whole api suite green in CI on the exact head |
| D6 | PR text records the SQL search of F7 for `api/`, `scripts/` and `deploy/`, each hit fixed or explained |
| D7 | Live check (PC, read only, after the merge): `sync-main.log` shows `uv sync ok` and the API listening again; `/api/system/status` lists the same datasets `current` as before; the Screener, Pair Trading bars (one pair, 1h) and LiqTide answer with the same row count and last timestamp as just before the merge; `api.log` holds no new DuckDB error in the first hour |

## Verification Evidence

| Gate / Scenario | Strategy | Proves |
|---|---|---|
| `uv run --project api pytest api/tests/data/test_duckdb_2_rules.py api/tests/data/test_duckdb_file_cache_off.py -q` | automated | D2, D3, D4 |
| `uv run --project api pytest api/tests/pair_trading api/tests/data/test_cache_timezone.py api/tests/tooling_guards -q` | automated | readers and guards unchanged |
| Full api suite, CI on the exact head | automated | D5, merge gate |
| Before the merge: note row counts and last timestamps of the D7 reads; after: the same reads | hybrid, read only | D7 |

Rollback: revert the PR. Nothing writes a DuckDB file (F3), so the lock goes back to 1.5.5 and the PC's next sync reinstalls it.

## Test Infra Improvement Notes

- The full suite on the PC fails 16 tests when `SCREENER_DATA_ROOT`/`SCREENER_CACHE_ROOT` are set (they test the default paths or read shipped data from the cache folder). Comparisons on the PC are made without those variables, as CI runs.
- `test_register_attention_voices_tasks_shape.py` fails on this PC on 1.5.5 too (it reads the machine's tasks). Not this PR's to fix; noted for Step C.

## Entry gate (to EXECUTE)

A fresh session that did not write this plan checks it against the spec, the change note and `main`, and writes the contract below with its `Gate:` line (D-53). Then the owner says ENTER EXECUTE MODE. Branch `claude/duckdb-201-pin` (this plan is its first commit). Before EXECUTE: no open PR touches `api/uv.lock`, `api/pyproject.toml` or `bar_store.py`.

## Resume and Execution Handoff

1. Selected plan file: `process/general-plans/active/duckdb-201-pin_26-12-26/duckdb-201-pin_PLAN_26-12-26.md`
2. Last completed step: checklist step 4 (26-12-26). N1 and N2 of the contract are in the guard.
3. Validate-contract status: `Gate: PASS`.
4. Supporting files: Step 1 spec F9, M5, M5a; the change note and its judgement; `api/data/cache.py:170-185`, `api/data/pair_trading/bar_store.py`; `scripts/pc-sync/sync-main.ps1`.
5. Next step: CI green on the exact head, review, the owner's merge, then the live check D7. No full test run on the owner's PC: on 26-12-26 the load of test runs stalled the live API from about 12:03 to 12:24 UTC.

## Validate Contract

- **Plan validator:** Antigravity (fresh session; did not write the plan, D-53)
- **Date:** 2026-12-26
- **Checked commit:** `c7c54e5d` on `claude/duckdb-201-pin` (against `main` `cdeb25ef` and `origin/claude/quant-step1-specs` `000fc63d`)
- **Report:** `~/Documents/duckdb-pin-plan-check-r1_26-12-26.md`
- **Gate:** `PASS`

### Non-blocking notes for EXECUTE

- **N1 (F5 / D3 count):** `bar_store.py:183, 301, 463, 599, 602` + `cache.py:474` are **6** multi-file `read_parquet` call sites across 5 functions; ensure the guard allowlists all 6 call sites (or all 5 functions) explicitly.
- **N2 (P3 guard scope):** Consider scanning any module calling `cache._connect()` (e.g. `api/data/etf_flows_adapter.py:111`) alongside `cache.py` and `bar_store.py` for `.fetchone(`/`.fetchmany(`.
