# Phase 02 - Collection: phase report (UPDATE PROCESS, 21-11-26)

Plan: `process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_PLAN_16-11-26.md`
Umbrella: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
Phase status: ✅ VERIFIED (all gates, H2/H3 owner-PC probes, independent review and EVL done; owner User Confirmation on the PC 2026-11-21, "works", given twice: for the data, then for the reworked collection block)

## 1 Task ID

pair-trading phase-02-collection (inner loop step 7, UPDATE PROCESS). Branch `claude/pair-trading-p02-collection`, worktree `C:/Users/jamir/Documents/my_site-pair-trading`, base `a0315fcb`. Code final `1cab2dac` (API certified at `bc1c6660`, unchanged since); process head before this step `14b07830`.

## 2 Outcome

complete - every checklist step (0.10, A-H) done, F-B built and dry-run, F-A recorded as not built (D-PT-2 = B); H2 and H3 recorded on the owner's PC; independent review findings closed; EVL verdict PASS at `1cab2dac`; owner User Confirmation 2026-11-21 ("works": first the real data in a local preview, then the reworked collection block). Phase 02 is ✅ VERIFIED. The logon-task registration is owner-deferred to after the merge (O-18) and is not part of acceptance.

## 3 Summary

- Identity probe v2 (Step 0.10): per-exchange CoinGecko tickers with paging, Hyperliquid quote from the contract specifications, eligible-list coin set, perp rules 9 and 10 (`price-consistency` for Hyperliquid). Owner-approved registry (0.10f, 2026-11-19): 76 coins, 421 verified / 29 unverified rows; the six USD-quoted spot rows stay unverified and are remembered as "previously rejected" (L6).
- Venue budget ledger `budget.py` + `budget_shares.json`: file ledger per host and cache root, standard-library lock, per-host rolling windows plus a `utc-month` window, 429/403/418 back-off. Shares: api.binance.com 1,200 / 60 s weight; api.bybit.com 50 / 5 s; www.bitstamp.net 600 / 600 s; api.coingecko.com 50 / 60 s and 9,500 per UTC month; api.kraken.com 10 / 60 s; O-19 probe-only rows fapi.binance.com 240 / 60 s and api.hyperliquid.xyz 120 / 60 s. Every program venue call goes `permits` -> `acquire` -> request -> `report`.
- Bar store `bar_store.py` / `bar_derive.py`: 1m, 15m, 1h, 1d stored per series in UTC partitions, 5m and 4h derived at read; gaps kept with real start and end; retention per D-PT-4 A; per-series `_summary.json` (read by `/collection`) and a per-series write lock.
- US-dollar conversion (REF 8.6) through Kraken `USDTUSD` / `USDCUSD` (`kraken-spot`): OHLC adapter plus the trades-to-bars backfill for the last 90 days (O-15); a missing conversion bar reads `conversion-unavailable`, no peg. `btc-reference` resolves to the bitcoin series (no second copy).
- Bar adapters `bars_binance_spot.py`, `bars_bybit_spot.py` (allow-list projection, open bar dropped, per-coin units).
- Collector `python -m api.data.pair_trading.collector` (own process, D-PT-2 B): explicit job list `collector_jobs.py`, heartbeat after every job and during long jobs, single-instance lock with pid-reuse check, `job_runs.json` for daily/weekly jobs, weekly identity probe in proposal-only mode, flag `PAIR_TRADING_COLLECTOR` exactly `1`, exit codes 0/2/3/4.
- `GET /api/pair-trading/collection` and the collection block in the section status panel (`CollectionStatus.tsx`), readable tables per owner request.
- E2E seed `pair_trading_seed/collection.py` with `check()` of every designed state.
- Deploy: `deploy/pair-trading/start-pair-collector.ps1`, `register-collector-task.ps1` (both `-DryRun` only), `README-collector.md`.

## 4 Files changed

- Code: 76 paths in `a0315fcb..1cab2dac` outside `process/`, all inside the Phase 02 registry rows (EVL forbidden-path gate empty at every run). Shared entry files edited by own lines only: `api/routers/pair_trading/__init__.py`, `api/scripts/seed_e2e_pair_trading.py`, `api/data/pair_trading/sources.json`, `identity.json`, `no_verdict.py`, `test_no_verdict_contract.py`, `SectionStatus.tsx`, `universe.py` / `universe.ts` (one value), the four R-1 assertions. `api/main.py` not edited.
- Process (this step): this report; the Phase 02 plan (status, Phase Loop Progress, Resume handoff); the umbrella (status line, Program Status Table, Resume handoff, Current Execution State); the registry (status line, Phase 02 section status); two backlog notes (B-h, B-i).
- Not staged: `web/e2e/.pair-trading-manifest.json` (untracked E2E output; backlog B-a).

## 5 Commits

Branch `claude/pair-trading-p02-collection`, base `a0315fcb` (baseline taken on `559d1664`, applies to the base). Code commits:

| SHA | What |
|---|---|
| `6076f29a`, `51c4d718`, `d50d9946` | identity probe v2, Demo key header (O-10), fix cycle after the first real run |
| `735345e9` | owner-approved probe-v2 differences in `identity.json` (0.10f) |
| `2caaee3c` | Step A ledger and shares |
| `464c5830`, `327795bb` | Step B bar store, Step C conversion |
| `01785ab7`, `f6179b4a`, `cda232b3`, `4803b41d` | D1 approvals, D0 fill probe, Kraken share (O-12), Kraken adapter and backfill |
| `6e8a984e`, `0b80b18c` | references rows, verified (O-14) |
| `df996d4a`, `3ce77cfe` | Binance/Bybit spot adapters, bar probe |
| `eba2b9e0`, `6ec82e22`, `e4f8595d`, `09cb13c4` | collector core, F-B scripts and README, dry-run evidence |
| `2af7980e`, `f5680213`, `442d1698`, `36bff074` | `/collection`, collection block, seed, test clock |
| `55437799`, `37ab11ee` | H3 findings, seed fix |
| `ed26a430`, `795b33a7` | review fixes H1, H2, M1-M3, L1-L6 |
| `ba73dd08`, `9a9b5f3f`, `2b2de1aa` | review re-check Lows, Medium, `last_notice` |
| `de243b8d` | `/collection` per-series summaries, `sources[]` coverage (preview defect) |
| `52578e52` | `btc-reference` High, write lock, prune |
| `b00499cf` | readable collection block (owner request) |

Process commits: `bc285a46`, `c1aa5895`, `759fdd85`, `a4b41d9a`, `fa7b608d`, `d76b0ac6`, `8ff82a63`, `d2da021e`, `693008e6`, `e52b0cd2`, `91fa5362`, `c9c7d3d8`, `8a749ac3`, `bc1c6660`, `1cab2dac`, `14b07830`, and this report's commit (by Main). Nothing pushed; no PR.

## 6 Tests run

Baseline on `559d1664` (2026-11-18T08:06:36Z-08:38:32Z): pytest 4028 passed / 6 skipped / 6 deselected; vitest 71 files / 704; tsc, islands, `next build` rc 0; E2E `pair-trading-screen pairs screener narrative contrast` 46 passed, 3 failed (`narrative.spec.ts:267`, `:376`, `screener.spec.ts:59`).

| Command | Result | UTC | SHA |
|---|---|---|---|
| `UV_FROZEN=1 uv run --project api pytest api/ -q` (EVL delta run 3) | 4228 passed, 6 skipped, 8 deselected, 0 failed | 21-11-26 16:32:33-17:11:25 | `bc1c6660` |
| `pnpm --filter web test` (run 4) | 72 files, 721 passed | 17:08:49-17:10:14 | `1cab2dac` |
| `pnpm --filter web exec tsc --noEmit --incremental false`, `pnpm build:islands`, `pnpm --filter web build` (run 4) | rc 0 each | 17:10:25-17:11:49 | `1cab2dac` |
| `cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast` (run 4) | 46 passed, 3 failed = the 3 baseline failures | 17:18:59-17:23:34 | `1cab2dac` |
| `git diff --stat a0315fcb..1cab2dac -- <Exit Gate forbidden list>`; `git diff --check` | empty; clean | 17:07:46 | `1cab2dac` |
| H2 `pair_trading_probe_bars.py --bars` (pilot cache root) | shape ok for every source and interval; Binance spot BTCUSDT first bar 2017-08-17; Bybit depth not determinable in one request; Kraken newest 720 bars; used api.binance.com 16 weight, api.bybit.com 4, api.kraken.com 4 requests | 20-11-26 16:29:39 | `a4b41d9a` |
| H3 collector, one hour, pilot cache root | exit code 0; peak rolling use api.binance.com 136 / 1,200, api.bybit.com 12 / 50, api.kraken.com 8 / 10, api.coingecko.com 35 / 50 (month 152 / 9,500), Bitstamp 0; no halt | 20-11-26 20:51:22-22:01:53 | `e4f8595d`/`09cb13c4` |

H2 report: `C:/Users/jamir/Documents/my_site-pair-trading-cache/pair_trading/probe_bars/2026-11-20/bars-162939/report.md`. H3 evidence: `C:/Users/jamir/Documents/my_site-pair-trading-cache/_h3/` (`h3-report.json`, `collection.json`, `usd-reads.json`, `grants.jsonl`). H3 US-dollar reads (1m, 21:40Z): BTCUSDT 58,946.57 x usdt-usd 0.99802 = 58,829.86 USD; BTCUSDC 58,842.17 x usdc-usd 0.9998 = 58,830.40 USD. Bars written in the hour (mostly backfill at half share): 1m Binance 559,942 (103 markets), Bybit 542,756 (100), Kraken 1,046. D0 report `api/data/cache/pair_trading/probe_bars/2026-11-20/055013/report.md`: Bitstamp 1m fill `usdtusd` 37.74%, `usdcusd` 15.64% (both under 90% -> Kraken). Kraken 90-day trades backfill: 4,611 requests (estimate 4,616), 31-day 1m minutes with a trade 99.75% (USDT) / 96.85% (USDC); the rest are real gaps.

Flaky E2E cases beyond the baseline, each shown to pass alone on head and on base: `narrative.spec.ts:192` (run 1, under load; 3/3 twice on `a0315fcb` and `ba73dd08`), `screener.spec.ts:79` (run 2; `screener.spec.ts` 11/11 twice on base and on `e52b0cd2`), `screener.spec.ts:102` (run 3, during a parallel `next build`; 11/11 twice on `bc1c6660`, twice on base). Phase 02 changes no screener or narrative file.

## 7 Tests NOT run

- Full pytest after `bc1c6660`: `bc1c6660..1cab2dac` changed only `CollectionStatus.tsx`, its test and the plan.
- P02-9 Hybrid leg (logon task fires at logon, `/collection` reads `running`): deferred with the registration to after the merge (O-18; known gap K2).
- Collection-block E2E assertion: carried by Phase 03 Step E2 (K1).
- CI runs no `next build` or Playwright (B-c).

## 8 Deviations

- Conversion moved from Bitstamp to Kraken for both quotes (D0 result; O-12), plus the 90-day trades backfill (O-13/O-15) instead of forward-only collection.
- H2/H3 ran on the pilot cache root `C:/Users/jamir/Documents/my_site-pair-trading-cache`, not the deployed cache root (O-17); the backfill moved there after its writes tripped the Phase 01 real-file guard.
- O-19 added probe-only share rows for fapi.binance.com and api.hyperliquid.xyz (review L4).
- `/collection` reads per-series summaries (preview defect) and `btc-reference` reads the bitcoin series (CR-PT-02-6, REF 5 rule 8 ruling). All within the Phase 02 registry rows.

## 9 Blockers

- No blocker. Owner User Confirmation 2026-11-21 ("works", twice).
- Owner HARD STOP answers: 0.10f differences approved except the six USD-quoted spot rows (2026-11-19); S3 Kraken share and `kraken-spot` approval (O-12, 2026-11-20); backfill estimate stop (37,571 requests over 15,000) answered with the 90-day scope (O-15, 2026-11-20); references review C5/C5a approved (O-14, 2026-11-20); H2/H3 runner and registration (O-17, O-18, 2026-11-20); probe shares (O-19, 2026-11-21).
- Registry-update request: Phase 02 row -> ✅ VERIFIED (recorded in this step).

## 10 Follow-up

- **Logon task after the merge (O-18), owner:** from the deployed checkout, once it runs Phase 02 code: `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\register-collector-task.ps1` (`-DryRun` first to preview). Restart rule: the collector reads `collector_jobs.py` once at start, so after any pull that adds or changes job lines (Phases 06 Stage 1, 04, 08, 06 Stage 2) stop and start it. Run exactly one collector per PC.
- **Pilot data copy after the merge:** copy `pair_trading/bars/` (H3 bars and the Kraken conversion backfill) and `pair_trading/_backfill/` from `C:/Users/jamir/Documents/my_site-pair-trading-cache` into the deployed cache root before the first registered start, as Phase 06 S1-H7 does for its archive. Backlog B-h.
- **`/collection` cold load, watch item for Phase 03 (owns the Screen page):** Main's preview saw the first call take 22-23 s twice while a full test suite ran in parallel on the PC; 0.85 s on a cold cache otherwise; the web client times out at 10 s. Backlog B-i.
- Perp bar sources (`binance-usdm`, `bybit-linear`, `hyperliquid-perp`) still not approved; perp identity is verified by rules 9-10 but nothing perp is collected (B-e).
- Bitstamp share stays unused (D0 below 90%); the row can be removed by the share-file holder if the owner wishes.
- 1m history in the pilot reaches back only to 2026-11-16; backfill continues toward 31 days whenever the collector runs.
- Recorded, not fixed: the Bybit adapter makes one extra request when a page holds exactly 1,000 bars.
- Next phase (owner decision 2026-11-21): Phase 03 - Screen, base = Phase 02 head, starting with a mockup of the Screen and Pair views; Phase 06 Stage 1 follows Phase 03. See the umbrella Current Execution State.

## 11 Context cost

Files loaded in this step: the Phase 02 plan (status, checklist, exit gate, execution record, EVL), the Phase 01 report, the umbrella (status, state, handoff), the registry (shared entries, Phase 02 header), Phase 03 and Phase 06 plan excerpts (ownership, C1/C3), `README-collector.md`, two backlog notes, `plan-lifecycle.md`, the backlog validator. Approximate tokens: unmeasured (about 90k). Tools: read, bash, grep, edit, write.

---

## Closeout Packet (phase program shape)

1. Selected phase plan path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-02-collection_PLAN_16-11-26.md`
2. Phase status: ✅ VERIFIED (owner User Confirmation 2026-11-21). Classification: Ready for UPDATE PROCESS archival — Exit Gate items hold (gates green, H2/H3 recorded, independent tester re-ran the gates, report written, owner confirmation recorded); registration owner-deferred (O-18).
3. What green actually proves: collection stays inside the approved share of every host (fake-clock day and the H3 hour); bars and conversion bars round-trip the store; US-dollar values match hand-computed values with a moving rate; a missing conversion bar reads "conversion unavailable"; gaps are reported, never filled; real bars and real conversion bars are on the owner's PC. It does not prove any chart, return, ratio or activity figure, nor that callers outside the ledger stay within their own use.
4. Regression status:

```
Regression: /pairs (cointegration page) — PASS
Command: cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast; git diff --stat a0315fcb..1cab2dac -- <Exit Gate forbidden list>
Result: pairs.spec.ts green and unmodified; forbidden-path diff empty
```
```
Regression: Phase 01 gates — PASS
Command: UV_FROZEN=1 uv run --project api pytest api/ -q (4228 passed at bc1c6660); pnpm test:e2e pair-trading-screen
Result: only the four R-1 assertions changed, each in the step that changed its data
```
```
Regression: narrative, screener, contrast E2E — PASS
Command: same E2E run at 1cab2dac
Result: exactly the 3 baseline failures; extra failures in runs 1-3 shown flaky on base and head
```

5. What remains outside this phase: logon task and pilot data copy after the merge (B-h); `/collection` cold load (B-i, Phase 03 watch); collection-block E2E (Phase 03 Step E2); perp bar sources (B-e); CI build/Playwright (B-c); manifest `.gitignore` (B-a).
6. UPDATE PROCESS: this report is that step; done. Owner User Confirmation received 2026-11-21.
7. Next phase: `process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md` (owner decision 2026-11-21), on a branch from Phase 02's head, starting with a mockup of the Screen and Pair views for the owner, then its RESEARCH / PLAN-SUPPLEMENT / PVL loop. Phase 06 Stage 1 runs after Phase 03 (its C3 closes with this phase; its C1 then needs Phase 03's exit numbers or a fresh baseline).

Additional closeout items:

- Validate-contract compliance: present inline in the Phase 02 plan, Gate CONDITIONAL (18-11-26), conditions R-1 to R-3 and the baseline met before EXECUTE.
- Owner decisions with dates: O-1 to O-9 (2026-11-17: D-PT-2 B, D-PT-4 A, P-PT-INV and shares, P-PT-FX, source approvals, D-PT-PERP, probe fix, caller answer, Kraken share asked only on fallback); O-10, O-11 (2026-11-19: Demo key, 9,500/month); O-12 to O-18 (2026-11-20); O-19 (2026-11-21). Full text in the plan's Decision Summary.
- Review closure: H1, H2, M1-M3, L1-L6 (`795b33a7`); re-check Lows 1-3 (`ba73dd08`); Medium + Lows A, B (`9a9b5f3f`); `last_notice` Low (`2b2de1aa`); `/collection` 21-37 s preview defect (`de243b8d`: 25.0 s -> 0.47 s in process); `btc-reference` High + write-lock and prune Lows (`52578e52`); readability (`b00499cf`, owner request).
- Commit checkpoint: process commit after UPDATE PROCESS by Main.
- Drift score: MEDIUM (76 code files, backlog NOTEs written). Recommend UPDATE PROCESS -- done.
- Model: all phase work ran on Opus (owner forbids Fable).
