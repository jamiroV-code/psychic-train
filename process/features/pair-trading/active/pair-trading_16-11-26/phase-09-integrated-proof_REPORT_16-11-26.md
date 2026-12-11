# Phase 09 - Integrated Proof - REPORT (draft, 10-12-26)

Status: 🚧 BLOCKED at S4 (red cases in other phases' code, plan B7). Done: S1 baseline, S2 inventory, S6 AC-11
tooling, S9 runbook. Not written (Main decision 10-12-26, option a): S3-S5 tests, S7 E2E, S8 full gate.

Branch `claude/pair-trading-p09-proof` from `main` `aafcca1c`. Baseline: `phase-09-baseline_10-12-26.md`.
Runbook: `phase-09-owner-pc-runbook_10-12-26.md`.

## S2 - Inventory (from source, seeded stack, 10-12-26)

Method: the full seeder chain (`seed_e2e_pair_trading.main`) into a throwaway root, then every request in
`no_verdict.SEEDED_REQUESTS` through the FastAPI app with every router `_now` fixed (baseline responses are stable
across two reads). Scratch scripts outside the repo; nothing committed from them.

- Registry: 57 rows (seeded file: 46 approved, 7 pending, 4 rejected). Endpoints under `/api/pair-trading/`: 20; every one has a seeded request.
- Seed time ~42 s; one warm pass over all seeded requests ~3 s (first pass ~21 s).
- In-process caches: `screen` result cache (keyed on a store token that includes source status files and bar
  files, so a status write or a moved file is seen) and `supply_archive` day cache (keyed on the folder listing).
  No hidden cache found for the failure forms (0.3, E7).
- Stores under `cache/pair_trading/`: `_budget`, `_collector`, `_status`, `bars`, `coingecko`, `headlines`, `supply`.

## Red-case classification (recorded-failure form, S4/B2)

Injection: `sources.record_status(<id>, ok=False, at=now-1h, reason="timeout")` on the seeded stack; then each
`Sourced` value whose `prov.source_id` or `prov.fx_source_id` is that id. Every request still returned 200 for
every source (no 500). Bars (`binance-usdm`, `binance-spot`, `bybit-linear`, `bybit-spot`, `hyperliquid-perp`) and
part of `kraken-spot` switch their values to `source-unavailable` with `unavailable_since`; the groups below do not.

Contract text used:
- SPEC outcome 38: "A failed source shows 'source unavailable since' with the last good data still shown and dated."
- SPEC AC-20: "When any one source fails or goes stale ... that source's area reads 'source unavailable since' or
  'stale' with the last good data dated, other areas are unaffected".
- REF 4 `ValueState`: `"source-unavailable"  # source failed; last good value may still be carried, dated`;
  invariant 3: a carried value under `source-unavailable` needs `unavailable_since`; invariant 6: staleness
  thresholds per source family, "the envelope only reports the result".
- REF 6: the gate rules govern approval only; per-row `stale_after_seconds` is the staleness threshold. Neither REF 4
  nor REF 6 says that a value inside its stale window may stay `ok` while its source row reads `unavailable`.
- REF 8.6: "The conversion series is a source like any other: identity row, approval, staleness, source status,
  and its provenance (`fx_source_id`, `fx_observed_at`) on every converted value."
- REF 16.3 (CoinGecko rows): `source-unavailable` for budget refusal, key missing, key rejected and an unreadable
  stored file, each with an exact reason; 429 = back-off; ">24 h" = `stale`; "Dated history records ... are never
  `stale` for age: they are shown as dated history". A generic failed run (timeout, 5xx) is not listed.

Answer to the general question: the contract does not allow "ok + prov of the last good fetch + failure shown only
on the source row" as a stated rule. REF 4 names `source-unavailable` as the state of a value whose source failed,
and AC-20 requires the area to read "source unavailable since". Where a phase keeps `ok`, AC-20 can only be met if
the page derives the mark from the status row; the value payload itself then contradicts its own source row.

| # | Group (owning phase) | Values that stay `ok` | Classification |
|---|---|---|---|
| R-1 | `kraken-spot` conversion: `/screen` `list[].change`; `/screen/co-movement` rows (corr, beta, vol, ratio vol) and `reference`; `/screen/co-movement/grid` vol; `/pair/context` `reference` (Phases 03, 04); `/conditions` `btc_vs_average`, dispersion, co-movement, relative volume and trade count, volatility (Phase 08); `/timeline` `conditions_context` (Phase 07, reusing 08) | 186 values with `fx_source_id = kraken-spot` | **Contract violation** (owning phases 03, 04, 08; 07 follows 08). REF 8.6 makes the conversion series "a source like any other" with source status and provenance on every converted value; the same stack already marks `kraken-spot` values `source-unavailable` in `/collection` and `/pair` (24 values), so the section is inconsistent with itself. |
| R-2 | CoinGecko rows 5-7: `coingecko-global` (`/conditions/market` `global_figures`, 7), `coingecko-categories` (`/conditions/market` categories, 7), `coingecko-market-chart` (`/conditions/aggregate-prices` `price_usd`, 1) (Phase 08) | 15 | **Contract silent (owner decision)**, leaning violation. REF 16.3 defines `source-unavailable` only for budget, key and unreadable-file conditions and `stale` for >24 h; a generic failed run is not listed, so the value-level state is not contracted. AC-20 still requires the area to read "source unavailable since": if the page does not show it from the status row (S7 would check), it is an AC-20 violation of Phase 08. |
| R-3 | `coingecko-supply`: `/timeline` `rows[].events[].record.size` (Phase 06 data, Phase 07 view) | 18 | **Contract silent (owner decision)**, leaning conform. The size is a dated record from the daily supply archive; REF 16.3 treats dated history records as shown dated history, not current values; neither REF 4 nor 12 states a failure state for an archived record. Recommend: conform, with the area marked from the status row. |
| R-4 | `binance-usdm` / `binance-spot`: `/universe` `coins[].price_source` (Phase 01) | 2 + 13 | **Contract silent (owner decision)**, leaning conform. `price_source` is `Sourced[str]` (REF 10 row 01) naming which approved venue prices the coin, a registry/routing fact rather than a market value; REF 4 does not say a routing label changes state when the venue's run fails. If the owner reads it as a value, it is a Phase 01 violation. |

## Sources that feed no seeded value (S2 finding, A2)

Confirmed: these approved rows appear in no seeded response except the status lists (`sources[]` of each
response, `/evidence` `*.sources[]` id lists): `coingecko-coin-detail`, `binance-spot-instruments`,
`binance-usdm-instruments`, `bybit-instruments`, `hyperliquid-meta` (identity probe rows; their data is reviewed
into `identity.json`, not served), `coingecko-coin-profile`, `coingecko-tickers`, `unlock-page-watch`,
`xrpl-escrow`, `bitstamp-spot` (conversion fallback not used by the seed, `kraken-spot` is), `sec-submissions`
(off until CIKs). `coingecko-treasury` and several headline feeds (`sec-filings`, `fed-press`, `cftc-press`,
`bls-latest`, `ecb-press`, `github-advisories`) appear only as ids in `/evidence` source lists, with no item.
Pending/rejected rows (11 in the seeded file) never have a value by design.

For these, the failure can only be proven on the status rows. Proposed S4 assertion per such source: from a
baseline where the row is `ok` (a success recorded first), a recorded failure makes the `SourceStatus` row in
`/section` and in every response's `sources` list read `state: "unavailable"`, `unavailable_since` = the injected
time, `last_success_at` unchanged, `reason` = the closed code of the injected reason (`timeout`); every other
value and every other row equals the baseline; every request returns 200. Pending/rejected rows stay
`not-approved` with no other change. Whether the seed should add served values for the approved rows above is an
owner/owning-phase decision (01, 04, 06, 02, 05b); A2 `check()` as written would fail on them.

Why `snapshot-governance`, `github-releases` and `github-advisories` showed zero diff even on the status rows: the
Phase 07 timeline seed already records them as failed (`last_success_at: null`, `unavailable_since` = seed time,
reason `timeout`; "protocol lane recorded as failed" by design). `record_status` keeps the first
`unavailable_since`, and the injected reason equals the stored one, so the second failure changes nothing. Seed
design, not a status-row bug. S4 must inject from an `ok` state (record a success first) for these rows.

## S6 - AC-11 tooling

`api/scripts/pair_trading_headline_sample.py` + `api/tests/pair_trading/test_headline_sample.py` (TDD: red on the
missing module, then 12 passed with `test_headline_accuracy.py`). Reads only `--copy`; refuses any path under the
active cache root, the checkout default root and the OS default data root; keeps only the listed fields; fixed-seed
draw with a named ordinary-word stratum (PVL-09-3); owner table round trip; owner-vs-agent agreement (PVL-09-4);
stored-vs-retagged differences (PVL-09-6).

## Resume after PR #283 (owner decision 2026-12-10)

Owner: `coingecko-supply` timeline record `size` (REF 16.3, dated history) and `/universe` `price_source` (routing
label naming the pricing venue) are contract-conform; the kraken conversion and CoinGecko rows 5-7 groups are fixed by
PR #283. S3 done: `pair_trading_seed/section.py`, one runner call, `test_seed_section.py` (12 passed, red first).
`STATUS_ONLY` holds 18 rows: the 11 named above plus 7 named only in an `/evidence` lane source list
(`coingecko-treasury`, `sec-filings`, `fed-press`, `cftc-press`, `bls-latest`, `ecb-press`, `github-advisories`).
Test-side: the seeders' screen result cache is cleared before the baseline read (cache keyed without the clock).

### New red cases (S4/S5 written, not committed; stop per plan B7)

| # | Case | Owning phase | Evidence |
|---|---|---|---|
| R-5 | Status rows for `attention-universe` and `attention-narratives` read `not-collected-yet` on `/screen`, `/screen/co-movement`, `/grid`, `/pair`, `/pair/activity`, `/pair/context`, `/conditions`, `/conditions/market`, `/conditions/aggregate-prices`, while `/section`, `/universe`, `/identity` read `ok` from the snapshot date (`internal_success` passed only by the universe analytics). A status file for them (recorded failure) turns those rows `unavailable`; `/section` ignores it. | 03, 04, 08 (status-row call sites); 01 owns `status_rows` | `test_recorded_failure[attention-universe]`, `[attention-narratives]` |
| R-6 | Universe snapshot store missing: 17 coin-specific requests (`/identity`, `/pair*`, `/screen/co-movement?with=`, `/grid`, `/supply/*?coin=`, `/headlines?coin=`, `/timeline?long=`, `/evidence`) return 404 "X is not in the Pair Trading list" instead of 200 with a named missing state. `/section`, `/universe`, `/screen` stay 200. | 01 (list lookup used by every phase); owner decision whether 404 for an unknown coin is conform when the list itself is missing | `test_missing_store[attention-universe]`, `test_payload_pass_every_store_dropped` |

Everything else in S4 and S5 is green on the current code: every other source in the recorded-failure and missing-store
forms (115 cases), staleness per family (under/over) and the stale + failed case, the AC-19 completeness, schema,
payload (baseline, all failed, all stale), store-field scan, planted-label and word-parity checks.

## Resume after PR #284 (11-12-26)

R-1..R-4 closed by PR #283 (R-1, R-2 fixed; R-3, R-4 contract-conform by owner decision); R-5 and R-6 fixed by PR #284
and asserted as fixed (`test_status_rows_are_identical_on_every_route`, `test_missing_coin_list_keeps_every_route_open_with_a_named_state`,
and every route 200 with every store dropped). Test-side: the clock is fixed after the seeder chain (rows are stamped
at the real minute). Finding F-9-1: `covered`/`total` of a status row count the route's own scope and differ between
routes; every other field is identical.

S3-S5 run 11-12-26: 186 passed, 2 failed (new red case R-7). S7 spec written, not run; S8 not started.

| # | Case | Owning phase | Evidence |
|---|---|---|---|
| R-7 | A recorded failure of `attention-universe` / `attention-narratives` (status file) now turns their status row `unavailable` on every route (PR #284), but the values they feed stay `ok`: `/section` `universe_as_of`, `eligible_count`, `/universe` `as_of`, `narratives_as_of`, coin names. Status row and values contradict each other (REF 4 `source-unavailable`, AC-20). In production these two sources get no status file from the attention jobs, so the case only arises if one is written. | 01 (universe analytics; PR #284 status-row change) | `test_recorded_failure[attention-universe]`, `[attention-narratives]` |

## Resume after PR #285 and S8 gates (11-12-26)

R-7 fixed by PR #285 (both R-7 cases green). F-9-1 accepted by the owner as a note: `covered`/`total` of a status
row count each route's own scope. S7: the seed reads the app through its ASGI callable in process (the E2E offline
guard blocks every httpx send, `TestClient` included); the section spec has a 15 min timeout (the family walk takes
about 3.5 min). Deviation: `web/playwright.config.ts` `testMatch` gains `pair-trading-section.spec.ts` and
`pairs.spec.ts` (owner instruction).

S8 gates on `31429292` (branch = `main` `88e4aeeb` + Phase 09 commits), against B9:

| Gate | Result | vs B9 |
|---|---|---|
| Full `pytest api/` (single process, 1:29:09) | 7967 passed, 1 failed, 34 skipped | the one failure is B9's `test_browser_session.py::test_real_reddit_day_guard...`; no new failure |
| Vitest | 106 files, 1046 passed | B9 1037 (tests added on `main` since) |
| tsc / `build:islands` / `next build` | 0 / 0 / 0 | - |
| E2E `pair-trading-section` (own run, serial) | 6 passed | new |
| E2E screen, pair, timeline, headlines, supply, pairs | 61 passed, 1 failed | the failure: `pairs.spec.ts` "cointegrated pair detail" expects sample window `2024-06-20 → 2026-12-06`, receives `2024-06-11 → 2026-11-27`. `pairs.spec.ts` was never collected under COMPARISON before (no B9 number); the received end equals the COMPARISON fixture epoch `2026-11-27`, the expected one the pairs manifest's date. Phase 09 changes no `/pairs` file (own diff vs `main`: 13 files, tests/scripts/process only) |
| Plan validators (plan, phase stub, umbrella artifact, umbrella state) | all exit 0 | - |
| Scope: own diff vs `main` touches no production, context, deploy or `.github` file; 3 Pair Trading pages | met | - |
