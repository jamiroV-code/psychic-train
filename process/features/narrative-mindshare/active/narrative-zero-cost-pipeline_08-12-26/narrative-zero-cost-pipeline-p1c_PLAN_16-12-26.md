# Zero-cost narrative pipeline P1c: OI archive backfill and DefiLlama DEX volume (PLAN)

**Status**: approved for EXECUTE by the owner's request of 16-12-26 ("builder agent is waiting"; combine slices, save tokens). Lean plan: no PVL loop, the planner checked the anchors at main `bc52b382`. Inputs: INNOVATE-P1 decisions P1-12 and P1-13 (approved 14-12-26), the P1a and P1b plans (patterns), SPEC v2.3 (B5, AC-7).
**Branch**: `claude/narrative-p1c` from `origin/main`. One PR. Gate: PASS (planner check; owner waived PVL for token cost, 16-12-26).

## Overview

Two small additions, one PR:
1. **OI archive backfill (P1-12, G-30).** A one-time, owner-run backfill that fills chart history of `perp_oi_binance` before each coin's first live day, from Binance's public daily `metrics` archive (`data.binance.vision`). Rows are `backfilled=True` only: they never count toward the history gate (B5) or calibration (AC-7).
2. **DefiLlama DEX volume context (P1-13).** A context store `dex_volume_ctx` with daily DEX volume per coin, from the coin's existing DefiLlama choice (`defillama.saved_choice`). It is stored, never scored. Fees already exist in the `defillama` store and stay unchanged.

Out of scope: scoring (P3), Telegram `?before=` backfill (off by owner pin 2), any change to the perp domain's collector or cache.

## Decisions (made here, final)

| Id | Decision | Why |
|---|---|---|
| C-1 | The backfill lives in the attention side: new `api/data/attention/oi_archive.py` (impure) plus a pure helper `oi_archive_parse.py`. It imports only the pure parsers `binance_bulk.read_archive` and `binance_bulk.parse_metrics_csv` (`api/data/perp/sources/binance_bulk.py:142`, `:90`) and never the perp transport, cache or collector. | PL-12 deviation recorded in INNOVATE P1-3; reuses the hardened zip reader with its size caps. |
| C-2 | Daily value = `sum_open_interest_value` of the LAST 5-minute row whose `create_time` is before the next UTC midnight; a day with fewer than 200 of 288 rows is skipped (not written). Base OI from `sum_open_interest` goes in `extra{"base_oi"}`, with `scale` from `tradeable_markets.ALIASES` as in P1a. | Matches P1a's closed-day `openInterestHist` snapshot; a thin day is not a day. |
| C-3 | Only days strictly before the coin's first live (non-backfilled) `perp_oi_binance` point, and at most 365 days back. It never overwrites an existing point (first write wins, as `commit_points` does). | Chart-only history; no gate effect. |
| C-4 | It uses monthly archives for full past months and daily archives for the current month, the same URL scheme as `binance_bulk._url` (`:203`). The market comes from the P1a resolver (`perp_symbols.resolve`, ALIASES), never `f"{sym}USDT"`. Shared tickers are refused through `universe_counts` (None means refuse), as in P1a. | Fewest requests; same mapping rules as live. |
| C-5 | It is an owner-run script, `api/scripts/backfill_oi_archive.py`, with `--symbols`, `--days` (default 365) and `--dry-run`. It is not a launcher step and not scheduled. It prints one fixed-token line per coin and a total. | One-time history fill; the morning and night passes stay unchanged. |
| C-6 | `data.binance.vision` gets a new pending `sources.json` row (`binance-vision-archive`, collect scope false until the owner approves) and a new `budget_shares.json` row (host `data.binance.vision`, rolling 60 s window, share 30, `halt` `utc-day`). The archive is a static file host, not the API, so it never touches the `fapi.binance.com` or `binance_futures_data` rows. | Terms gate (A-02) and ledger (FR-13), the same as every P1 source. |
| C-7 | DEX volume: `api/data/attention/defillama_dex.py` (impure). For a protocol choice it uses `/summary/dexs/<slug>?dataType=dailyVolume`; for a chain choice it uses `/overview/dexs/<chain>?dataType=dailyVolume`. Closed UTC days only, `method="defillama-dex-volume"`, `positive=True`, store `dex_volume_ctx` (`evidence_required=True`, context, not in any weight table). A 402 stops the run with no retry; a 4xx for one coin skips that coin. | Same mapping as the fees source (`defillama._fees_path`, `defillama.py:89`), so no new map; P1-13. |
| C-8 | DEX volume runs inside the existing `defillama` launcher step, after the fees, as one extra token `dexv=<n>` on its summary line. Its own switch is `attention_dex_volume_ctx` in `system_toggles.json`, off by default, gated like P1a's switches. It uses the existing `api.llama.fi` approval and ledger path that the `defillama` source already uses (find it in `defillama.py` and `refresh_attention._run_defillama`). If there is none, add a pending row the same way as C-6. | No new launcher step and no new schedule. |

## Implementation Checklist

Conventions: tests first, seen red; PYT is `uv run --project api --frozen python -m pytest --tb=short --no-header -rfE`, read only `2>&1 | tail -n 60`; after each step run only the files that step touched, plus `$PARITY` (the three v3 parity files) at steps 6 and 10; the full suite runs once at step 11. Every new test file carries `deny_network(`; parametrize ids are fixed strings. Name every pin move in the step that causes it and keep `==`.

1. Merge nothing; the branch starts at main. Run `git config core.autocrlf input`. Re-verify these anchors with grep: `binance_bulk.py:90,142,203`, `defillama.py:89-101,116`, `perp_oi.py:15`, `perp_symbols.resolve`, `tradeable_markets.ALIASES`, `web_evidence.commit_points`, and the store-spec and dataset-spec registries P1a used. Stop if any one is missing.
2. **Rows.** Tests first, new `api/tests/pair_trading/test_p1c_rows.py`: the `binance-vision-archive` source row is pending with collect scope false and host `data.binance.vision`; the budget row is as in C-6. Add the rows. Pin moves: the committed-rows tests that P1a and P1b extended (`test_budget.py` with its `P1A_SHARES`-style literal, and the sources row-list tests). Extend them with a `P1C_SHARES` literal and keep `==`.
3. **Pure parse.** Tests first, `api/tests/data/attention/test_oi_archive_parse.py`. Build synthetic metrics CSV bytes with the real `METRICS_COLUMNS`, zipped in memory and read through the real `read_archive`. Cover:
   - The day value is the last row before midnight.
   - A day with 199 rows is skipped.
   - Base OI and scale for an alias market (1000PEPE).
   - Non-finite or negative values are refused.
   - Rows of other symbols are ignored.

   Then write `oi_archive_parse.py`, add it to `PURE_MODULES` in `tooling_guards/test_pc_collector_guards.py` (pin move named), and confirm `api/data/attention` never imports the perp transport.
4. **Fetch and commit.** Tests first, `api/tests/data/attention/test_oi_archive.py`, with a MockTransport client and a real temp sources file through the P1b `approve_rows` helper. Cover:
   - Pending row: zero requests.
   - Approved row: monthly URLs, then daily URLs.
   - Backfill only before the first live point, and never over an existing point.
   - `backfilled=True` on every row, and `registry.clean_rows` excludes them.
   - A shared ticker, or `universe_counts` of None: zero requests.
   - 404 for a month means the coin is not listed yet, so it is skipped quietly.
   - 418 or 429 stops and halts.
   - The size caps are those of `read_archive`.

   Then write `oi_archive.py`. Store names are the literal constant `perp_oi_binance`, with `method="binance-metrics-archive"`, `positive=True` and `extra{"base_oi","scale"}`.
5. **Script.** Tests first, `api/tests/scripts/test_backfill_oi_archive.py`, through the real `main([...], client=..., today=...)`. Cover `--dry-run` (prints the plan, makes zero requests), fixed tokens per coin, and exit codes. Then write `api/scripts/backfill_oi_archive.py`. It reads the universe snapshot (None means refuse) and never runs from the launcher.
6. Gate: steps 2 to 5 test files plus `$PARITY`.
7. **DEX volume store.** Tests first, `api/tests/data/attention/test_defillama_dex.py`. Cover:
   - Protocol and chain paths.
   - Closed days only.
   - A 402 stops with no retry.
   - A 4xx skips the coin.
   - The switch off means zero requests.
   - Pending or approved gate behaviour through a real temp sources file.
   - The StoreSpec is `evidence_required`, and no weight table names `dex_volume_ctx`.

   Then write `defillama_dex.py`, the StoreSpec, the DatasetSpec (disabled, no handler) and the switch row. Pin moves: the store-spec and dataset-spec id sets (`test_p1a_dataset_specs.py` `EXISTING_DATASET_IDS`, and the P1b equivalents) extended with `==`.
8. **Runner.** Tests first in `api/tests/scripts/test_refresh_attention_p1c.py`, through the real `refresh_attention.main(["--sources","defillama"], client=..., today=..., sleep=...)`. With the switch on, the summary line ends in `dexv=<n>`. With the switch off, the line has `dexv=0` and no volume request is made. The existing fees behaviour is byte-identical. Then edit `_run_defillama`.
9. **Sources panel.** Add one helper row for `dex_volume_ctx` like the P1a/P1b helper rows (state off while the switch is off). Pin move: the panel row list.
10. Gate: steps 7 to 9 test files, `test_p1a_guards.py`, `test_p1b_guards.py`, a new `tooling_guards/test_p1c_guards.py` (honest User-Agent, no `first_seen`, no perp-cache write, no `CACHE_ROOT`, no `os.replace(`/`.to_parquet(`), and `$PARITY`.
11. **Close-out.**
   - Run the full suite once: `PYT api -q --deselect api/tests/data/attention/test_fixture_seams.py::test_fake_x_cookie_recorder_reports_duplicate_ct0`.
   - Add a P1c section to `all-tests.md` and a line in `context-changelog.md`.
   - Write the REPORT, including the owner steps below.
   - Open the PR, then stop at `review`.

## Owner steps after merge (OH-P1c)

1. Approve the `binance-vision-archive` row (and the `api.llama.fi` row if step 7 added one) in one reviewed commit.
2. Run `uv run --project api --frozen python api/scripts/backfill_oi_archive.py --dry-run`, then run it without `--dry-run`, once. Expect at most about 12 monthly and 15 daily files per coin.
3. Switch on `attention_dex_volume_ctx`.

## Acceptance Criteria (SPEC)

- AC-7 and B5: backfilled rows never count toward the gate (step 4 test with `clean_rows`).
- AC-6: every request goes through the ledger, and 418/429 halts (steps 4 and 7).
- AC-17: guards (step 10).
- AC-18: rows pending until the owner approves (step 2).
- B9: v3 stays byte-identical (`$PARITY`).

## Touchpoints

New:
- `api/data/attention/oi_archive_parse.py`, `oi_archive.py`, `defillama_dex.py`
- `api/scripts/backfill_oi_archive.py`
- The test files named in steps 2 to 10

Edited:
- `api/data/pair_trading/sources.json`, `budget_shares.json`
- The store-spec and dataset-spec registries, `system_toggles` defaults (wherever P1a added its switch rows)
- `api/scripts/refresh_attention.py` (`_run_defillama` only)
- `api/analytics/attention/sources.py` (one helper row)
- `tooling_guards/test_pc_collector_guards.py` (`PURE_MODULES`), and the pin-move tests named in steps 2, 7 and 9
- `process/context/tests/all-tests.md`, `process/context/context-changelog.md`

Forbidden:
- `api/data/perp/**` (import only)
- The perp cache
- `discovery.json`
- Existing source or budget rows
- `web/**`, `.github/**`, `deploy/**`

## Validate Contract

Gate: PASS (planner check, PVL waived by the owner for token cost, 16-12-26).
- Step gates: as listed in steps 2 to 10. Full suite: once, at step 11. CI on the PR head: "api — pytest (1/2)", "(2/2)" and web green.
- What this does not prove: real archive files and DefiLlama payloads (the owner's dry run, OH-P1c 2).
