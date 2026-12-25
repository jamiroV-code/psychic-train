---
name: plan:step-v-v0a-option-marks
description: "Step V phase V-0a: capture Binance BTC and ETH option marks every 4 hours into a write-once archive (no lake, no key, no cost), with slot retries, lost-slot records, two stop rules and a lost-slot line on /system."
date: 25-12-26
status: written 25-12-26; waits for the plan check (D-53), then the owner's ENTER EXECUTE MODE
metadata:
  node_type: memory
  type: plan
---

# Step V, phase V-0a: early capture of option prices - PLAN

**Date**: 25-12-26
**Status**: written; waits for the plan check of a fresh session (D-53), then ENTER EXECUTE MODE
**Complexity**: SIMPLE+ (about 4 to 6 h, 7 steps, one new adapter, one small web change, no new table, no new dependency)

Spec: `process/research/specs/step-V-direction-model-spec.md` (spec branches, commit of 25-12-26 "Binance facts for V-0a"), section (c) "V-0a Early capture of option prices", facts X5 to X7, question V-Q4 (answered 25-12-26), guard table in (j). Decision recorded by this PR: none (D-52 comes with V-1; V-0a is archive-only, like MF-1a). Written against `main` at `f015a32d`. Builder: Claude (owner 25-12-26: "go for the V-0a plan, Claude builds"); reviewer: Antigravity in a new conversation, so the builder never approves its own work.

## Overview

Binance's per-strike option marks exist only as present values: a 4-hour slot that nobody stores is lost for good (spec X5). H-V-SKEW needs 12 months of them. V-0a stores them now, before the lake and the laptop, the same way MF-1a stores Hyperliquid data: gzip JSON Lines under `<DataRoot>/archive/`, write-once, with a sha256 sidecar. Nothing reads the archive yet; nothing may use it as a live order input (terms clause 6.1).

## Scope

In: one supervisor dataset `direction_option_marks`, one adapter `api/data/binance_option_marks_adapter.py`, its row in the source terms register, slot retries and lost-slot records, two stop rules, a lost-slot line on `/system`, tests.
Out: any reader of the archive, the lake, the skew calculation, H-V-SKEW, Deribit, `/eapi/v1/ticker`, other underlyings (BNB, SOL, XRP, DOGE, XAU, XAG), backfill of the 2023 `EOHSummary` sample, any page other than `/system`.

## Facts checked for this plan (25-12-26)

| # | Fact | Consequence |
|---|---|---|
| F1 | Probe from the PC: `GET https://eapi.binance.com/eapi/v1/exchangeInfo` and `/eapi/v1/mark`, both HTTP 200, no key; `x-mbx-used-weight-1m: 6` after both; `rateLimits` REQUEST_WEIGHT 400/min | Two calls per slot, no token bucket needed. The weight header is logged, not enforced |
| F2 | `mark` returns 1,652 rows, all underlyings, fields `symbol, markPrice, bidIV, askIV, markIV, delta, theta, gamma, vega, highPriceLimit, lowPriceLimit, riskFreeInterest` | Filter to BTC and ETH, keep every field |
| F3 | `exchangeInfo.optionSymbols[]` has `symbol, expiryDate (ms), side, strikePrice, underlying, unit`, plus `filters`, margins and scales; underlyings BNB, BTC, DOGE, ETH, SOL, XAG, XAU, XRP (`…USDT`); BTC and ETH expire at 08:00 UTC | Keep the six named fields only |
| F4 | Kept rows: 890 (BTC and ETH, expiry at most 100 days after the slot). One slot gzipped: mark only 47.2 KB, mark plus trimmed symbol rows 52.8 KB, full symbol rows 61.5 KB | **116 MB a year** with trimmed symbol rows, not the spec's 30 to 60 MB; below its 150 MB limit (decision P3) |
| F5 | MF-1a writer `hl_archive.ArchiveWriter` writes `archive/<dataset>/<YYYY>/<YYYY-MM-DD>/<HH>[.<n>].jsonl.gz` + `.sha256.json` through `cache._atomic_write_bytes`/`_atomic_write_json`, but stamps `schema: "hl_archive_v1"` on every line (`add`, `hl_archive.py:291`) and in the sidecar (`flush`, `:324`) | Reused with a `schema` argument (default unchanged), used at both places |
| F6 | Supervisor (`freshness_supervisor.py:1088-1180`): `current` sets `last_success_utc` to the run time, resolves the alert and schedules at `expiry_utc`; `warning` honours `next_attempt_utc` and counts a fault (`:1132-1140`); `unavailable` honours `next_attempt_utc` only with `skip_breaker=True`, else the breaker backoff decides. `record_fault` (`telegram_notifier.py:233`) sends on the 2nd fault (hysteresis 2); `action_required` makes it immediate and `urgent`, and only `warning` is held in Brussels quiet hours; a held warning cleared by `resolve_alert` before 07:00 is never sent | The adapter's result sets `skip_breaker=True` always and passes its own times. A lost slot carries `action_required`, so it always alerts (P6) |
| F7 | `permanent_gaps` is stored and served (`api/routers/system.py:192`, `web/lib/types/freshness.ts:117`) but no component renders it | The lost-slot line is a small web change in `SystemStatusView.tsx` |
| F8 | `api/data/pair_trading/sources.json` is the terms register (`sources.permits`, `gated_client`). The coverage and collection views filter by family, but `sources.status_rows()` (`sources.py:219-250`) returns every row, so the Pair Trading `/section` status list shows every source, as it does for the narrative-only rows (`binance-vision-archive`, `defillama-dex-volume`). `test_section_staleness.py:24` takes every family with a `stale_after_seconds` | The row joins `STATUS_ONLY` in `api/scripts/pair_trading_seed/section.py:34-66` (shown as a status row, no served value) with `"stale_after_seconds": null`, like `binance-vision-archive` (`sources.json:499`); staleness is the dataset's job (`DatasetSpec.stale_after_seconds`) |
| F9 | Pins: dataset ids in `test_p1a_dataset_specs.py:84`, `test_p1b_dataset_specs.py:92`, `test_hl_archive.py::test_registry_and_handlers_wired` (research_lake set), `test_audit_coverage_guard.py` `EXEMPT`; approved source ids in `test_sources_gate.py:45-100` (`test_real_file_rows_pending_except_probe_and_internal`); `section.check` in `test_seed_section.py:150` fails for an approved row that is neither served nor in `STATUS_ONLY` | Each gets a pin move with a comment (`V0A_APPROVED_IDS` in `test_sources_gate.py`) |
| F10 | `/system` shows `data_day` = `last_bar_utc[:10]` (`api/routers/system.py:75`), a date only, and "Last success" = the time of the last `current` run (F6), which also moves on a run that captures nothing | The slot time is shown from `last_bar_utc` (P9) |

## Decisions taken in this plan (owner may override before EXECUTE)

| # | Decision | Why |
|---|---|---|
| P1 | Domain `research_lake`, report group "Research Archive (Binance options)", serves `/system` only | Same as MF-1a. Domain `direction` would put the capture into the Direction page's freshness summary, which it does not feed |
| P2 | Two lines per slot: the filtered `mark` response, then the trimmed `optionSymbols` rows of the kept symbols | The expiry time is in `exchangeInfo`, not in the symbol name |
| P3 | Size: keep all mark fields and the six symbol fields (116 MB a year measured). The live check after one week measures it again; above 150 MB a year, the symbol line is written only when the kept symbol set changes (a follow-up PR, owner's go) | Spec says "each with its fields as they come" |
| P4 | `mark` first, then `exchangeInfo`. If `exchangeInfo` fails after `mark` succeeded, the slot is still captured, filtered by the symbol name (`BTC-`/`ETH-`, `YYMMDD` at 08:00 UTC), status `warning`, reason `expiry_from_symbol` | The mark response is the part that cannot be fetched later |
| P5 | Shape drift in `mark` (not a list of objects with `symbol`): the raw response is archived unfiltered with `"filtered": false` in the request record, status `warning`, reason `shape_drift`; the slot counts as captured | No data is lost to a renamed field |
| P6 | A failed try at :10 or :25 reports `warning` (`slot_retry:<cause>`). A lost slot (after :40, on 429/418, or `not_run`) reports `unavailable` with `action_required` ("Option-price slot <time> UTC lost (<reason>); it cannot be fetched later. Nothing to do unless it repeats."), so it is sent at once as `urgent`, also at night, and is never dropped by hysteresis or quiet hours (agy F-2b, F-2c). The next captured slot resolves it | The spec asks for an alert per lost slot. A lost slot is data that is gone; a few a year is the expected rate. Several `not_run` slots found in one run make one alert |
| P7 | No in-call retry loop: the :25 and :40 tries are the retries | Never hammer a host that answers 418 or 429 |
| P8 | A run outside every window with no slot handled yet returns `current` (`updated=False`, reason `waiting_for_slot`), not `warning` (agy F-2a) | A `warning` counts a fault, so a second restart before the first slot would alert for nothing, or the first real failure would alert at once |
| P9 | `/system` data-day cell: `data_day` plus ` HH:MM UTC` when `last_bar_utc` has a time other than 00:00:00, for every dataset | Shows the last slot (spec) without a special case; intraday datasets gain their time too. No API change |

## Behaviour

**Slots.** Slot times are 00:10, 04:10, 08:10, 12:10, 16:10 and 20:10 UTC (`hl_archive.next_slot(now, 4h, 10min)`). A run belongs to slot `s` when `s <= now < s + 50 min` (the same clock hour). The archive file of slot `s` is `archive/direction_option_marks/<YYYY>/<YYYY-MM-DD>/<HH>.jsonl.gz` with `HH` the slot hour. A file there means "captured"; nothing else does.

**A run in a slot's window:**

1. Stop marker `state/binance_option_marks/stopped.json` present: no request; `unavailable`, reason from the marker, `action_required` set, next attempt = next slot.
2. Terms gate: `sources.gated_client("binance-option-marks", "collect", …)`. Refused: no client, no request; `unavailable`, reason `not_approved`.
3. Slot already captured: no request, nothing written; `current`, `updated=False`.
4. `GET /eapi/v1/mark`, then `GET /eapi/v1/exchangeInfo` (httpx, timeout 20 s, no redirects, body capped at 16 MB while streaming). Kept: `underlying` in {`BTCUSDT`, `ETHUSDT`} and `0 <= expiryDate - slot <= 100 days`.
5. Write both lines through `ArchiveWriter("direction_option_marks", slot_time, schema="binance_option_marks_v1")`. Each line: `schema, dataset, received_at_utc, request` (`{"path": "/eapi/v1/mark", "slot_utc": …, "filtered": true, "max_days": 100}`) and `body`. Then `current`, `last_bar_utc` = slot time, `expiry_utc` = next slot.

**Failures in the window** (cause = `http-5xx`, `http-403`, `http-<other 4xx>`, `transport`, `bad_json`, `body_too_large`):

| When | Result |
|---|---|
| Try at :10 or :25 fails | `warning`, reason `slot_retry:<cause>`, next attempt :25 or :40 of the same hour |
| Try at :40 or later fails | Slot lost: one entry `{slot, reason}` in `state/binance_option_marks/slots.json`; `unavailable`, reason `slot_lost:<cause>`, `action_required` (P6), next attempt = next slot |
| HTTP 429 | No further request in this slot. Slot lost (`rate_limited`), `action_required` (P6), next attempt = next slot |
| HTTP 418 | As 429 (`ip_banned`); next attempt = the later of the next slot and `now + Retry-After` |
| HTTP 451 | Stop marker `region_blocked`; `unavailable`, `action_required`: "Binance blocks option data for this region (HTTP 451). Capture stopped; delete `state/binance_option_marks/stopped.json` to resume." |
| HTTP 401, or a body `code` in {-1002, -1022, -2014, -2015} | Stop marker `key_or_payment_required`, same text. A source that asks for a key or payment is a stop, never a workaround |

**Missed slots.** Every run first records as lost (`not_run`) each slot of the last 7 days after the newest handled slot that has no archive file and no ledger entry (PC off, supervisor down). The ledger keeps 7 days. Every result carries `permanent_gaps` = the lost slots of the last 7 days (ISO `…Z`, sorted).

**A run outside every window** (startup, manual Retry): no request. Newest slot captured: `current`, `updated=False`. Newest slot lost: `unavailable` with its reason and `action_required`. No slot yet: `current`, `updated=False`, reason `waiting_for_slot` (P8). Next attempt = next slot. `skip_breaker=True` in every result. (A `current` here moves "Last success" to the run time, F6; the slot time stays in `last_bar_utc`, P9.)

**/system.** A dataset row with `permanent_gaps` inside the last 7 days shows one line under its name: "Lost (7 days): N · 24 Dec 04:10, …" (at most 6 times, then "…"). Older or no gaps: nothing. The data-day cell shows the slot time (P9).

## Touchpoints

| File | Change |
|---|---|
| `api/data/binance_option_marks_adapter.py` | New: slots, ledger, stop marker, fetch, filter, `run(now, *, transport=None) -> RunSummary` (`hl_archive.RunSummary` plus `permanent_gaps`, `action_required`) |
| `api/data/hl_archive.py` | `ArchiveWriter(…, schema: str = SCHEMA)`, stored as `self.schema` and used in `add` (`:291`) and in the sidecar of `flush` (`:324`); nothing else |
| `api/data/dataset_registry.py` | `DatasetSpec("direction_option_marks", domain="research_lake", provider="binance_options", recovery_mode="forward_only", calendar_profile="crypto_24x7", freshness_ttl_seconds=14400, stale_after_seconds=28800, proactive_lead_seconds=0, priority=3, handler_id="direction_option_marks", display_name="Binance Option Marks Archive (BTC/ETH, 4h)", report_group="Research Archive (Binance options)", serves_sections=("/system",))` |
| `api/data/supervisor_adapters.py` | `run_direction_option_marks` and its own result mapper (passes `permanent_gaps`, `action_required`, `skip_breaker=True`, logs the weight header); handler entry |
| `api/data/pair_trading/sources.json` | Row `binance-option-marks`, family `options`, host `eapi.binance.com`, `key_required: false`, phase `V-0a`, approved 2026-12-25, scope collect/retain/retain_raw true, display false, `record_ref` = the spec's terms line (Binance API Market Data Terms v1.0 of 04-12-2026, clauses 1.4, 3.1, 3.3, 4.1, 4.2, 4.3, 6.1, 7.1; Prohibited Use Policy 05-01-2026 section I; private research only, not a live order input), `"stale_after_seconds": null` (F8) |
| `api/scripts/pair_trading_seed/section.py` | `STATUS_ONLY` entry: `"binance-option-marks": "Step V V-0a source; collect-only archive, not served in pair-trading"` |
| `web/components/system/SystemStatusView.tsx` | The lost-slot line; the slot time in the data-day cell (P9) |
| Tests | New `api/tests/data/test_binance_option_marks.py`; pin moves in `test_p1a_dataset_specs.py`, `test_p1b_dataset_specs.py`, `test_hl_archive.py`, `test_audit_coverage_guard.py` (`EXEMPT`: "raw copy; the lake audits on ingest (Step 1)"), `api/tests/pair_trading/test_sources_gate.py` (`V0A_APPROVED_IDS` subtracted in `test_real_file_rows_pending_except_probe_and_internal`, plus one case: the row loads, permits collect, not display); two cases in `SystemStatusView.test.tsx` (B12) |
| Docs | `process/MASTER-PLAN.md` row P18, `process/context/current-state.md` (D-12 sizes), `big-upgrade-map.md` status line |

Not touched: `api/data/attention/**`, `api/analytics/**`, every Pair Trading module except the one `STATUS_ONLY` line in the seed script, `freshness_supervisor.py`, `telegram_notifier.py`, `supervisor_store.py`, any page other than `/system` and the Pair Trading `/section` status list (one status row, as for the narrative-only sources).

## Public Contracts

- New dataset id `direction_option_marks` in `/api/system/status` (additive row).
- Archive format `binance_option_marks_v1`: path and line shape above. Step 1 / V-0 will ingest it; changing it later needs a new schema name.
- No new endpoint, no type change in `web/lib/types/freshness.ts`.

## Blast Radius

Backend: one new supervisor job, two small requests every 4 hours on an IP limit of 400 weight a minute (uses 6). Web: one conditional line on `/system`; it may also show recent gaps of other datasets that report them (today only `pair_trading_supply_archive`, whose gaps are older than 7 days); the data-day cell of intraday datasets gains `HH:MM UTC`. Pair Trading `/section`: one more status row (F8). Disk: about 116 MB a year. Revert: remove the row and the handler; the archive files stay as data.

## Implementation Checklist (failing test first, one commit each)

1. `ArchiveWriter` `schema` argument, in the lines and in the sidecar; MF-1a tests unchanged and green.
2. Adapter: slot maths, window, archive-presence check, filter, two-line write (fake transport). B1, B2, B9.
3. Failures, retries, 429/418, ledger, missed slots, `permanent_gaps`. B3, B4, B8.
4. Stop rules and terms gate. B5, B6, B7.
5. Registry row, handler, result mapper, `sources.json` row (`stale_after_seconds` null), `STATUS_ONLY` entry in `pair_trading_seed/section.py`, pin moves (incl. `V0A_APPROVED_IDS` in `test_sources_gate.py`), coverage-guard exemption, scope guard. B10, B11, B13, B15.
6. `/system` lost-slot line and slot time in the data-day cell, with their tests. B12.
7. Docs (P18, current-state, map), api tests of the gates below, web test, `tsc`; PR in draft for the review.

## Acceptance criteria

| ID | Criterion |
|---|---|
| B1 | A run at 04:10:30 with fake answers makes exactly two requests (`mark`, then `exchangeInfo`) and writes `direction_option_marks/2026/2026-12-26/04.jsonl.gz` + sidecar: 2 lines, sha256 matches, line and sidecar `schema` = `binance_option_marks_v1`, mark rows only BTC/ETH with `0 <= expiry - 04:10 <= 100 days` (an already-expired and a 101-day contract in the fake answer are dropped), every mark field kept, symbol rows with exactly the six fields; `current`, `last_bar_utc` 04:10, `expiry_utc` 08:10 |
| B2 | Window edges: 04:09:59 is outside, 04:10:00 and 04:59:59 belong to slot 04:10, 05:00:00 is outside. Outside with no slot handled yet: `current`, `updated=False`, reason `waiting_for_slot`, zero requests; through the supervisor with a fake notifier, two such runs record no fault (P8) |
| B3 | 503 at 04:10 → `warning`, next 04:25; 503 at 04:25 → next 04:40; 503 at 04:40 → `unavailable` `slot_lost:http-503` with `action_required`, ledger entry, next 08:10, `skip_breaker` true. Same chain for a transport error and bad JSON. Through the supervisor with a fake notifier at 00:40 UTC (Brussels quiet hours): the lost slot is sent at once as `urgent`; a capture at 04:10 resolves it (P6) |
| B4 | 429 at 04:10: one request only, slot lost `rate_limited` with `action_required`, next 08:10; with a fake notifier the alert is sent on this first fault. 418 with `Retry-After: 36000`: next = 14:10 |
| B5 | 451: marker written; `unavailable` `region_blocked` with `action_required`; the next run, in a later window, makes zero requests; after the marker is deleted it captures again |
| B6 | 401, and a 400 with body `{"code": -2014}`, each write the marker `key_or_payment_required` with zero further requests |
| B7 | `sources.json` row set to `pending` (temp registry via `PAIR_TRADING_SOURCES_PATH`): zero requests, `unavailable` `not_approved` |
| B8 | Ledger says the newest handled slot is 25-12 20:10; a run at 26-12 08:15 records 26-12 00:10 and 04:10 as lost `not_run` (no files), captures 08:10, and returns both in `permanent_gaps`; a lost slot 8 days old is pruned and absent |
| B9 | A second run in the same window after a capture makes zero requests and writes nothing; the file stays byte-identical |
| B10 | `exchangeInfo` fails after `mark`: slot captured, filtered from the symbol names, `warning` `expiry_from_symbol`. `mark` not a list: raw body archived with `filtered: false`, `warning` `shape_drift` |
| B11 | Registry, handler and pins: `direction_option_marks` in `research_lake`, enabled, handler wired; audit coverage guard passes with its exemption; `git diff origin/main --name-only -- api/data/attention api/analytics` is empty |
| B12 | `/system`: a row with gaps 2 and 9 days old shows "Lost (7 days): 1" and the 2-day time only; a row without recent gaps shows no line. A row with `last_bar_utc` `2026-12-26T04:10:00Z` shows `2026-12-26 04:10 UTC` in the data-day cell; one with `…T00:00:00Z` shows the date only |
| B13 | Scope guard (clause 6.1): the scan root is `api/`, `api/tests/` excluded; only `api/data/binance_option_marks_adapter.py`, `api/data/dataset_registry.py` and `api/data/supervisor_adapters.py` contain the string `direction_option_marks`; a planted reference in a temp file fails the guard |
| B14 | No test makes a live request (the network guard of `api/tests/conftest.py` holds) |
| B15 | Pair Trading: `test_seed_section.py` (`section.check` empty), `test_sources_gate.py`, `test_section_staleness.py` pass with the new row; the row is `STATUS_ONLY` and carries `"stale_after_seconds": null` |

## Verification Evidence

| Gate / Scenario | Strategy | Proves |
|---|---|---|
| `uv run --project api pytest api/tests/data/test_binance_option_marks.py -q` | automated, `httpx.MockTransport`, `isolated_cache` | B1 to B10, B13, B14 |
| `uv run --project api pytest api/tests/data/test_hl_archive.py api/tests/data/test_p1a_dataset_specs.py api/tests/data/test_p1b_dataset_specs.py api/tests/tooling_guards -q` | automated | B11, MF-1a unchanged |
| `uv run --project api pytest api/tests/pair_trading/test_sources_gate.py api/tests/pair_trading/test_seed_section.py api/tests/pair_trading/test_section_staleness.py -q` | automated | B15 |
| `pnpm --filter web test -- SystemStatusView` and `pnpm --filter web exec tsc --noEmit` (the repo has no linter) | automated | B12 |
| Full api suite, then CI green on the exact head SHA | automated | merge gate |
| **Live check on the PC, read only, at the first slot after the merge and again after 7 days:** the slot file exists with a matching sidecar and 2 lines; `/system` row `current` with the slot as data day; 7 days later: 42 slots expected, lost slots listed with reasons, total archive size × 52 ≤ 150 MB | hybrid | capture works live; P3 size rule |

## Test Infra Improvement Notes

- `test_hl_archive.py` builds its fake Hyperliquid inline; the new test file keeps its own small `FakeBinance` (`httpx.MockTransport`) instead of sharing one, since the two hosts share no request shape.
- Slot times are passed as `now`; no test sleeps or reads the wall clock.

## Entry gate (to EXECUTE)

A fresh session that did not write this plan checks it against the spec and `main` and writes the contract below with its `Gate:` line (D-53). Then the owner says ENTER EXECUTE MODE. Branch `claude/step-v-v0a-option-marks` (this plan is its first commit). Before EXECUTE: no open PR touches `dataset_registry.py`, `supervisor_adapters.py`, `sources.json` or `SystemStatusView.tsx`.

## Resume and Execution Handoff

1. Selected plan file: `process/general-plans/active/step-v-v0a-option-marks_25-12-26/step-v-v0a-option-marks_PLAN_25-12-26.md`
2. Last completed step: plan written 25-12-26; repaired after round 1 of the plan check (F-1 to F-3); nothing built.
3. Validate-contract status: round 1 `CONDITIONAL` (agy, `7ccf298f`); repairs below; round 2 pending.
4. Supporting files: Step V spec section (c), X5 to X7, (j); `api/data/hl_archive.py`, `hl_ctx_hourly_adapter.py`, `supervisor_adapters.py:1678-1750`, `freshness_supervisor.py:1088-1180`, `pair_trading/sources.py`; `operating-instructions.md` (test tiers).
5. Next step: round 2 of the plan check (F-1 to F-3 only). After `Gate: PASS` and ENTER EXECUTE MODE: re-read the touchpoints on current `main`, start at checklist step 1.

## Validate Contract

- **Plan validator:** Antigravity (fresh session; did not write the plan, D-53)
- **Date:** 2026-12-25
- **Checked commits:** r1 `7bdd46c9` (`CONDITIONAL`, `7ccf298f`); r2 `be21eda7` (against `main` `f015a32d` and `origin/claude/quant-step1-specs` `a46f0ef3`)
- **Reports:** `~/Documents/v0a-plan-check-r1_25-12-26.md`, `~/Documents/v0a-plan-check-r2_25-12-26.md`
- **Gate:** `PASS` (all round-1 findings F-1 to F-3 verified repaired in r2; P6 hysteresis/quiet-hours bypass and P9 zero web-test breakage verified against `main` `f015a32d`)

### Required plan updates before `ENTER EXECUTE MODE`

1. **F-1 (`sources.json` & Pair Trading pins):**
   - Add `api/scripts/pair_trading_seed/section.py` (`STATUS_ONLY`) and the `api/tests/pair_trading/test_sources_gate.py:45–100` (`test_real_file_rows_pending_except_probe_and_internal`) pin move to Touchpoints, F9, and Checklist step 5; otherwise `test_seed_section.py:150`, `seed_e2e_pair_trading.py`, and `test_sources_gate.py` fail.
   - Set `"stale_after_seconds": null` on the `binance-option-marks` row in `sources.json` (matching `binance-vision-archive` and the other non-Pair-Trading rows; dataset staleness is already governed by `DatasetSpec.stale_after_seconds=28800`) and correct Fact `F8` (`sources.status_rows` returns all rows unfiltered).
2. **F-2 (Supervisor hysteresis & alerting edges):**
   - **F-2a:** Outside a window with no prior slot yet, return `current` (`updated=False`, `reason="waiting_for_slot"`, `expiry_utc=next_slot`) instead of `warning`, so startup/manual-retry before the first slot does not increment `alert_state` hysteresis (`freshness_supervisor.py:1132–1140`).
   - **F-2b & F-2c:** Explicitly document and accept (or handle via `action_required`) that (b) a single 429/418 lost slot stops at `count=1` (`pending_hysteresis`, no alert unless a second consecutive fault occurs) and (c) a 00:10 UTC lost slot during Brussels quiet hours is cleared by `resolve_alert` if 04:10 UTC succeeds before 07:00 Brussels (visible on `/system`, no Telegram replay).

### Minor precision items (non-blocking; fold in at the same time)

- **F-3.1:** `ArchiveWriter.flush()` (`api/data/hl_archive.py:324`) also stamps `"schema": SCHEMA` into `.sha256.json`; use `self.schema` at both L291 and L324.
- **F-3.2:** Clarify B13 scope-guard scan root is `api/` (excluding `api/tests/`).
- **F-3.3:** Add lower bound `0 <= expiryDate - slot <= 100 days` in Behaviour step 4.
- **F-3.4:** Note `api/routers/system.py:75` renders `data_day` as `YYYY-MM-DD` (`last_bar_utc[:10]`).

### Builder repairs after round 1 (Claude, 25-12-26; for round 2)

| Finding | Repair | Where |
|---|---|---|
| F-1 | `STATUS_ONLY` entry in `pair_trading_seed/section.py`; `V0A_APPROVED_IDS` pin move in `test_sources_gate.py`; `"stale_after_seconds": null`; F8 corrected (`status_rows` returns every row, so the row shows on the `/section` status list like the narrative-only rows); new F9 pins | F8, F9, Touchpoints, Not touched, Blast Radius, checklist 5, B15, gate list |
| F-2a | Taken: `current`, `updated=False`, reason `waiting_for_slot` | P8, Behaviour, B2 |
| F-2b, F-2c | Handled, not only documented: every lost slot (after :40, 429, 418, `not_run`) carries `action_required`, so `record_fault` sends it at once as `urgent`; `urgent` is not held in quiet hours, so a later `resolve_alert` cannot drop it. Cost: a lost slot can alert at night, a few times a year | F6, P6, failure table, B3, B4 |
| F-3.1 | `self.schema` in `add` and in the `flush` sidecar | F5, Touchpoints, checklist 1, B1 |
| F-3.2 | Scan root `api/`, `api/tests/` excluded, full paths | B13 |
| F-3.3 | `0 <= expiryDate - slot <= 100 days` | Behaviour step 4, B1 |
| F-3.4 | Recorded as F10; the slot time is shown in the data-day cell from `last_bar_utc` (P9), because "Last success" also moves on runs that capture nothing | F10, P9, B12 |
