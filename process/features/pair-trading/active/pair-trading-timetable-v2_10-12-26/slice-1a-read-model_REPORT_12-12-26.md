---
name: slice-1a-read-model-report
description: "Worker report for TTv2-1a, Timetable v2 Slice 1a server read model (PLAN steps 1 to 11): build, tests, timed check on the owner's data copy, deviations"
date: 12-12-26
metadata:
  domain: pair-trading
  task: TTv2-1a
  branch: claude/timetable-v2-slice-1a
---

# TTv2-1a report: Timetable v2 Slice 1a, server read model

## 1. Task ID

TTv2-1a, Timetable v2 Slice 1a, the server read model for `/api/pair-trading/timeline` (PLAN steps 1 to 11, [PLAN](slice-1a-read-model_PLAN_12-12-26.md), slice spec rev 2.4).

## 2. Outcome

**Partial, stopped at review.** Steps 1 to 11 are built, committed and pushed, the draft PR is open, and every new test passes. Two things hold it at review rather than done: the final gate run is recorded in heading 6 (see there for its result), and two existing section-wide gates (R-5 status rows identical on every route; AC-20 recorded failure against a baseline) needed a test-harness change to stay green under the slice's stale-while-revalidate design (deviation D-8). That change needs the owner's or a reviewer's yes.

## 3. Summary

- `/timeline?v=2` serves columnar stubs from an immutable in-memory `IndexSnapshot`; `/timeline/events` serves full detail from pre-encoded segments; `/timeline/ledger` pages the same selection (TT-6 by construction).
- One background writer checks the files (every 2 s after the PV-5 rule, see D-10), rebuilds only changed partitions (15 s hot-only debounce) and publishes by one assignment; readers never wait (TT-67).
- The build reads each partition file once and calls no per-coin loader, bar read or conditions builder (T1a-22); pure mappers were split out of Phase 05 to 07 and v1 keeps calling them.
- "As known on" resolves revisions with `superseded_ms` and tombstones and sizes unlocks at `asof` from an in-memory supply history, equal to Phase 06 for every (row, day) pair (T1a-15).
- v1 stays the default, byte-identical, and runs whole on a worker thread (T1a-1).
- Owner data copy: cold build 1.89 s (first, cold OS cache) and 0.62 to 0.72 s after; `Server-Timing` `tot` p95 4.7 ms over 200 random windows (TT-1, budget 50 ms); 731-day all-coins payload work p95 2.0 ms (T1a-18).
- `Server-Timing` (snap, slice, facets, ser, tot) is site-wide pure ASGI; `Timing-Allow-Origin` echoes configured origins only.

## 4. Files changed

New:
- `api/analytics/pair_trading/timeline_index.py` (partitions, `IndexSnapshot`, `IndexManager`, `StatusOverlay`)
- `api/analytics/pair_trading/timeline_select.py` (`TimelineQuery`, `window`, `known_mask`, `select`, facets, order, page)
- `api/analytics/pair_trading/timeline_wire.py` (scope, rows and coverage, projection, detail, encoder, payloads)
- `api/analytics/pair_trading/timeline_supply.py` (`SupplyArchive`, `SupplyHistory`, sizes at `asof`)
- `api/middleware/__init__.py`, `api/middleware/server_timing.py`
- Tests: `test_timeline_dependencies.py`, `test_timeline_stubs.py`, `test_timeline_time_semantics.py`, `test_timeline_supply_asof.py`, `test_timeline_index.py`, `test_timeline_select.py`, `test_timeline_wire.py`, `test_server_timing.py`, and the helper `timeline_v2_world.py` (D-9), all under `api/tests/pair_trading/`

Changed:
- `api/routers/pair_trading/timeline.py`, `api/models/pair_trading/timeline.py`, `api/main.py`, `api/pyproject.toml`, `api/uv.lock`
- Pure-mapper split (v1 calls them): `api/analytics/pair_trading/{supply,unlock_revisions,headlines,governance}.py`
- Tests: `conftest.py` (Hypothesis profiles, per-test snapshot reset, seed-stack cache clear, D-8), `no_verdict.py`, `test_timeline_router.py`, `test_universe_router.py` (D-9)
- This report and the PLAN's phase-loop and evidence rows

Not touched: `web/**`, `api/data/**`, collectors and jobs, `sources.json`, `unlock_measures.py`, `conditions.py`, v1 `timeline.py`, both specs, `CLAUDE.md`, `AGENTS.md`, `.github/**`, `process/context/**`.

## 5. Commits

Branch `claude/timetable-v2-slice-1a` (from `origin/claude/timetable-v2-slice-1a-step-zero` at `e23ac0b`):

| SHA | Step |
|---|---|
| `9c63a3f` | 1 dependencies and Hypothesis profiles (T1a-21) |
| `8fd8000` | 2 models (T1a-13, TT-4 schema) |
| `0826589` | 3 partitions, ingest once, pure-mapper split (TT-5, T1a-9) |
| `c2af0d9` | 4 supply at `asof` (T1a-15) |
| `5d8efcb` | 5 and 8 snapshot and writer tests (T1a-7, -8, -14, -22; TT-3, TT-67, T1a-2 to -6, -19) |
| `dd63abd` | 6 selection core (TT-2) |
| `4a79130` | 7 wire layer (TT-4, T1a-10, -11, -16, -17, -20) |
| `e3ab804` | 9 Server-Timing (T1a-12) |
| `746597b` | 10 routes, `main.py`, gate lists (T1a-1, T1a-18, TT-6) |
| `5cb3c88` | whitespace |
| (this commit) | 11 report and PLAN rows |

Draft PR: see heading 6 and the PR body.

## 6. Tests run

All from the worktree root with `UV_FROZEN=1`. Times UTC.

| Command | Result | When | SHA |
|---|---|---|---|
| `uv run --project api python -m pytest api/tests/pair_trading/test_timeline_*.py test_server_timing.py ...` (the new files, per step) | all passed; final pass of the touched files: 123 passed (wire, router, select, time semantics, server timing, stubs, supply) and 128 passed (index, no-verdict contract, universe router, section payload) | 12-12, per step between about 11:40 and 15:40 (not logged one by one) | working tree before `746597b` |
| `... pytest api/tests/pair_trading/test_section_source_failure.py test_section_staleness.py test_seed_section.py` | 171 passed (after D-8) | 12-12, about 15:00 to 15:32 | working tree before `746597b` |
| `... pytest api/tests/pair_trading api/tests/tooling_guards -q` (first full pair-trading run) | timed out at 3,600 s at 99 %: 66 section failures (fixed by D-8 and the manager data key), 1 tooling guard (`test_api_wheel_packages_unchanged`, fixed: wheel list reverted), then an interpreter-exit crash from leaked writer threads (fixed: `IndexManager.close`) | 12-12 13:59 to 14:59 (timeout) | working tree before `746597b` |
| `uvx ruff check --isolated --select E4,E7,E9,F api/analytics/pair_trading api/middleware api/routers/pair_trading api/scripts/pair_trading_timeline_step_zero.py` | 1 finding, pre-existing, in v1 `timeline.py:246` (F841 `order`, a forbidden file); nothing in new or changed code. Ruff 0.17.7's own default rule set flags 132 findings, almost all in untouched files (D-11) | 12-12, about 15:20 | working tree |
| `uv export --project api --frozen --no-dev --no-hashes \| grep -E "orjson\|hypothesis"` | `orjson==3.11.9` only, no marker | 12-12 15:48 | `746597b` |
| `git diff --check e23ac0b` | clean | 12-12 15:50 | `5cb3c88` |
| `cd web; pnpm tsc --noEmit` | exit 0 (no web file changed) | 12-12, about 14:05 | working tree |
| `cd web; pnpm vitest run` | 106 files, 1,047 passed | 12-12 14:06 (120 s) | working tree |
| Full backend `uv run --project api python -m pytest api/ -q` (gate run 1 of 2) | FILLED BELOW | | `5cb3c88` |
| `cd web; pnpm build:islands` | FILLED BELOW | | |
| `cd web; pnpm test:e2e` | FILLED BELOW | | |

Step 11, timed check on the owner's data copy (`C:\Users\jamir\Documents\step0-copy\cache`, API on `127.0.0.1:8150`, `SCREENER_REFRESH_WORKER=0`, `PAIR_TRADING_COLLECTOR=0`, fresh process), 12-12 15:43 to 15:48 UTC:

| Measure | Value | Budget |
|---|---|---|
| Cold build, first process (OS file cache cold) | 1.887 s (1,334 rows, 22 partitions, 0 ingest anomalies, 8 supply days) | ≤ 3 s (TT-1) |
| Cold build, later fresh processes | 0.624 s and 0.722 s | |
| Rebuild from cached partitions | 0.024 s | |
| TT-1: `Server-Timing` `tot`, 200 random windows (1 to 731 days) | p50 3.02 ms, p95 4.70 ms (wall p95 incl. HTTP 32 ms) | ≤ 50 ms p95 |
| T1a-18: 731-day all-coins query (32 stubs) | loop side (`snap`) p95 0.08 ms; payload work (`slice+facets+ser`, worker thread) p95 2.04 ms; `tot` p95 4.26 ms | ≤ 10 ms |
| `/timeline/events` (the 32 event ids of the 731-day window) | `tot` p95 2.86 ms | ≤ 20 ms |
| Discovery check | p50 4.98 ms, p95 6.24 ms (22 sources, 52 stats) | 5 ms: over, so the check interval is widened to 2 s (PV-5 rule, D-10) |

The first measurement round on this copy found 17 ms of payload work per request in re-parsing headline run records; runs are now reduced once per build (`LaneRuns`), which gave the figures above.

Recorded on fixtures (not gates): 20,000-event fixture snapshot and partitions under 64 MB by `tracemalloc` (T1a-14 passes); its 731-day all-coins payload 8.9 ms p50, 12.5 ms p95 wall on this workstation (runs on a worker thread, D-6); TT-1 CI smoke over 200 random windows p50 4.5 ms, p95 8.9 ms; a synthetic two-year archive (730 curated and 730 supply days) builds in 15 to 16.6 s on Windows, of which 14.4 s is `open()` itself (about 5 ms per file on this host; the cause is not measured, an on-access scanner is likely) and about 1 s is the build (PV-2 follow-up).

## 7. Tests NOT run (and why)

- T1a-6 on Linux: the simulated half runs everywhere; the real same-size `os.replace` half runs on this Windows host only (no Linux host here). The PLAN carries it to the laptop preview.
- The `orjson` install check on the Debian 13 laptop: no laptop here (PLAN blocker list, laptop preview).
- A second full backend run: budget 2; one used for the exit gate (heading 6).

## 8. Deviations

- **D-1 Revision rows.** A new version row is written whenever any detail-visible field of a curated event changes (date, precision, end, tokens, published-on, `checked_at`, recipient, source URL, the record's `revision`), not only on moved or resized, because the v1 record shows `checked_at` and the recipient. The stub's `revised` bit is therefore the v1 meaning (`record.revision` is set) instead of `rev_seq > 0`.
- **D-2 A third splice in unlock detail.** v1 dates an unlock's `record.prov.observed_at` on the newest effective schedule day of the coin, which moves every archive day. The detail store cuts unlock segments at that day as well as at `record.size` and `draw_scale`; the request writes the newest effective day known at `asof`. Needed for TT-4 (detail equals v1 field by field).
- **D-3 Watched inputs.** Only `curated-unlock-schedules` and `coingecko-supply` day folders are watched (the other two unlock sources produce no Timeline rows); the source registry is a watched fixed file (it gates display and staleness).
- **D-4 v2 response scope.** `TimelineResponseV2` carries the Slice 1a fields; `planned`, `emission_segments`, `spans` and `families` come with Slices 4 and 6 (frozen section 6). `in_span` stays 0; `span_h` is validated (6 to 168) and echoed; `news` is not added (Slice 4 families). Exchange items the v1 Timeline does not draw (single-coin "other") and unmapped Snapshot proposals are not indexed; a service incident without `starts_at` is placed at `published_at`.
- **D-5 Coverage in the snapshot.** The snapshot holds the inputs of the coverage notes (reduced runs, space map, newest schedule coverage) rather than precomputed spans per (family, coin): the notes depend on the request range, the legs and the sources' state at `now`.
- **D-6 Payloads off the loop.** On the 20,000-event fixture the 731-day all-coins payload exceeds the 10 ms cap on this workstation (Windows `thread_time` ticks every 15.6 ms, so T1a-18 measures wall time there), so `/timeline?v=2` and `/timeline/ledger` build their payload through `anyio.to_thread.run_sync`, the remedy slice spec 4.10 names. `/timeline/events` stays on the loop. On the owner's data the payload is 2 ms.
- **D-7 Ledger semantics the spec leaves open.** `facets` is `name:value` pairs (OR within a name, AND across names) over kind, family, coin, layer, basis and known_after_event; `in_window` counts the window's events, `total` those left after the facet filters; facet counts are over the window, before paging.
- **D-8 Section-wide gates (needs a yes).** R-5 (status rows identical on every route) and AC-20 (recorded failure against a baseline) write status files and read every route at once. The v2 routes serve the snapshot, refreshed in the background (CR-1a-3), so their status rows lagged the files and 66 cases failed. The fix lives in the test harness only: `section._clear_caches`, which those tests already call after every change to drop the section's caches, also drops the timeline snapshot (session fixture in `conftest.py`). With it 171 of 171 pass. The manager is also keyed to its data root now (a new root starts a new manager). Production behaviour is unchanged: status rows on v2 routes can trail a status write by up to the check interval plus a build.
- **D-9 Two test files outside the PLAN list.** `timeline_v2_world.py` (shared fixture writers) is new; `test_universe_router.py` gains the two new paths in its section path list.
- **D-10 Check interval 2 s.** The discovery check measured p95 6.24 ms on the owner's data copy, above 5 ms, so the PV-5 rule widens it from 1 s to 2 s (`CHECK_EVERY_S`).
- **D-11 Ruff.** The repo has no ruff config, and ruff 0.17.7's default set is much wider than the classic one; the gate is reported with the classic set (`E4,E7,E9,F`).
- **D-12 Commits.** `timeline_index.py` was written whole in step 3 (its assembly and writer are exercised by steps 5 and 8), so steps 5 and 8 share one test file and one commit. The TT-3 state machine runs the profile's 200 examples with 8 steps each.
- **D-13 Snapshot scope details.** The manager closes its writer thread when replaced (tests, a re-pointed root) and at lifespan shutdown; partitions that fail to read are retried under the hot debounce (not every check).

## 9. Blockers

None that stops the code. D-8 is a test-harness change to two Phase 09 gates that the reviewer or owner should accept or replace.

## 10. Follow-up

- Slice 1b: F-3 (keep the conditions lane until Slice 2), remove `?v=2` and the v1 branch.
- PV-2: on Windows a two-year archive would cost about 15 s cold, almost all in `open()` (about 5 ms per file on this host); the Debian laptop is expected to be far cheaper (not measured). Re-measure there; if it is still above 3 s, the slice spec 8 levers apply (skip unchanged members, two-stage prewarm), and, if an on-access scanner is the cause, excluding the data folder from it on Windows would remove most of the cost.
- PV-3: a per-run finish time in the archive job would let archive days be known about 13 h earlier.
- `uvicorn` started directly (as in step 11) logs a formatting error per access line under the service logging filter; `deploy/start-api.ps1` is unaffected. Pre-existing, outside this slice.

## 11. Context cost

Read: the envelope, the PLAN, the slice spec (whole), the PVL report, the frozen spec sections 4, 7, 10, R.0 and 6; `process/context/tests/all-tests.md` (baseline row) and `.github/workflows/ci.yml` (ruff note), both on demand. Code read: the v1 timeline path (`timeline.py`, router, models), Phase 05 to 07 producers, `supply_archive`, `headline_store`, `coingecko_store`, `sources`, `identity`, `universe`, `cache`, `main.py`, the seed scripts and the existing timeline, section and no-verdict tests.
