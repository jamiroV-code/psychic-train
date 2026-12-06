---
name: report:pair-trading-phase-04-pair
description: "Pair Trading Phase 04 phase report (UPDATE PROCESS 06-12-26, VERIFIED): Pair view, ratio with real-width gaps, three figures, per-venue activity with CoinGecko rows 2 and 3, pair context, gates, EVL, owner confirmation"
date: 16-11-26
metadata:
  node_type: memory
  type: report
  feature: pair-trading
  phase: phase-04
---

# Phase 04 - Pair: phase report (UPDATE PROCESS, 06-12-26)

Plan: `process/features/pair-trading/active/pair-trading_16-11-26/phase-04-pair_PLAN_16-11-26.md`
Umbrella: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
Phase status: ✅ VERIFIED (all gates, owner live steps CG0, CG6 and F4, independent EVL and review done; owner User Confirmation 2026-12-06, "It works: close Phase 04")

## 1 Task ID

pair-trading phase-04-pair (inner loop step 7, UPDATE PROCESS). Branch `claude/pair-trading-p04-pair`, worktree `C:/Users/jamir/Documents/my_site-pair-trading`, EXECUTE base `1785e033` (code equal to Phase 06 Stage 1's `31fbc4aa`). Code final `4161679e` (EVL + review PASS at `8f88b043`; `4161679e` closes the two EVL Lows with targeted tests green). Nothing pushed, no PR, nothing merged to main.

## 2 Outcome

complete - every checklist step (0, P, M, A-F, E2 incl. CG0-CG6) done; review findings closed; independent EVL + review **PASS** at `8f88b043`; the two final Lows fixed in `4161679e`; owner User Confirmation 2026-12-06 ("It works: close Phase 04"). Phase 04 is ✅ VERIFIED.

## 3 Summary

- **Pair view** at `/pair-trading/pair` (sub-navigation "Pair", query kept; "Open in Pair view" on Screen when both legs are chosen): ratio of the two US-dollar prices on a true time axis, a missing bar on either leg drawn as a gap at its real width (island `mountPairTradingRatio`).
- **Three figures since the anchor** (REF 8.5): ratio change, the fixed-amount result at the chosen split and notional `n` ("before fees, funding, borrowing and slippage"), and each leg's own change; never called profit or loss; one `prov` per value with the limiting leg named.
- **Per-venue activity** (O-P04-ACTIVITY, O-P04-TABLE): each exchange row from Phase 02 bars (price, volume, buyer-/seller-initiated volume), directly under it a separate dated "via CoinGecko" row (row 2: spread, ±2% depth, volume); perp rows from CoinGecko row 3 (funding, open interest, basis, volume) attached only to `verified` perp rows; never added together.
- **Pair context** (CR-CM-1): each leg's correlation with BTC (7d/30d/90d), beta, residual volatility, the legs' correlation, trailing 30-day spread volatility and BTC exposure at the split with its arithmetic printed; no "neutral" split.
- **CoinGecko rows 2 and 3:** sources `coingecko-tickers`, `coingecko-derivatives`; two job lines in `collector_jobs.py`; row 2 page 1 per coin, at most 4 coins per hourly tick; row 3 capped at 5 pages per run with a named `capped` state.
- **Add-only shared reads:** `bar_store.read_usd_markets_many` (CR-P04-3) and `co_movement.leg_rows` (CR-P04-4).
- **Speed:** in-process caches without `wl`/`n` in the key; P4 on a store copy: `/pair` cold 0.81 s, warm 0.19 s; `/pair/activity` 0.72 / 0.105 s; `/pair/context` 0.74 / 0.106 s; mockup cross-check 19 of 19 numbers equal.

## 4 Files changed

Phase 04 registry rows only (registry "Phase 04 - Pair") plus own lines by transfer: router `__init__`, `seed_e2e_pair_trading.py` (three lines), `sources.json` (two rows), gate lists (`no_verdict.py`, `test_no_verdict_contract.py`, R-1 paths in `test_sources_gate.py`, `test_universe_router.py`), `collector_jobs.py` (import, two job lines, docstring) and the R-4 job-list pin, `views.ts` + `SectionNav.tsx`, `SelectionBar.tsx` (link), `web/islands/entry.js`, two `route-inventory.ts` rows (R-P04-10), the two R-P04-9 one-view cases, the granted `SectionShell.test.tsx` mock line, `pair-trading-screen.spec.ts` (4 granted lines), add-only `bar_store.py` (+80 / -0) and `co_movement.py` (0 removed lines). Forbidden-path diffs empty.

## 5 Commits

- EXECUTE (04-12-26): 27752218 C2a · b8a340c8 B1a · 3076a863 A+P1 · 5fa57365 B+P3 · 43521d87 C+P2 · bbd8d64b D · ca46cfc7 CG1 · 6144ce7f CG2/CG3/CG5 · 92803eaa C7 · f7af7000 CG6 · bca85264 row-3 cap · ec682e0f CG4 · da9e8c56 E · 99601cb6 F1 · 6806c006 F2 · b524f1d5 P4.
- Records: 8803a689, 4936f5b2, 12c299aa (to F5), a1705528 (F4, EXECUTE done), efdaed1a (backlog B-m), 6b206ec0 (REF 16.2 row 3).
- Review fixes 8f88b043; EVL record b3873cf4; EVL Lows 4161679e. This UPDATE PROCESS step: not committed (Main commits).

## 6 Tests run

EVL + review (independent P04EVLReview, Opus, 05-12-26; pinned temp worktree at `8f88b043`):

| Gate | Head | Baseline (Phase 06 Stage 1 EVL Run 4) | Verdict |
|---|---|---|---|
| pytest `api/` | 5285 passed / 16 skipped / 13 deselected, 0 failed | 5126 / 16 / 11 (`31fbc4aa`) | PASS |
| vitest | 833 passed in 84 files | 810 in 82 | PASS |
| tsc, build:islands, next build | rc 0 | rc 0 | PASS |
| E2E `pair-trading-pair pair-trading-screen pairs screener narrative contrast perp perp-label-scope` | 106 of 106 (92 baseline + 8 Pair + 4 contrast + 2 perp-label-scope); `narrative.spec.ts:192` known flake, 3 of 3 alone | 92 passed (`b2bbf8f8`) | PASS |
| Forbidden-path and own-lines diffs vs `1785e033` | empty; shared files own lines only | - | PASS |
| `git diff --check`, `ls-files --eol`, manifest | clean, `i/lf`, manifest untracked | - | PASS |

After EVL: `4161679e` (EVL Lows 1 and 2): red 20:31:17 (2 failed), green 20:32:11 (`test_activity.py` + `test_pair_router.py` 44 passed). Exit Gate F5 earlier at `b524f1d5`: pytest 5282/16/13, vitest 833/84, builds rc 0, E2E 106 passed.

Owner live steps (owner go 04-12-26, pilot root):
- **CG0:** 74 page-1 row-2 calls, all ok, no stop; 42 of 74 coins have more than one page (page 1 only, as designed); 189 of 202 verified Binance/Bybit spot venues on page 1, the 13 others (all Bybit USDC) read `missing`.
- **CG6:** 2 calls; allow-lists complete; maps kept (`binance`, `bybit_spot`; `binance_futures`, `bybit`, `hyperliquid`); Hyperliquid symbol `<market>-USD` pinned; row 3 page 1 full (250 rows), so Main set the 5-page cap.
- **F4:** collector 24 h from this worktree (2026-12-04 19:22:37Z to 2026-12-05 19:22:29Z, exit 0); CoinGecko ledger 76 -> 420 (344 calls in 24 h, all rows); row 2 74 of 74 coins readable; row 3 six runs of 2 pages, 271 rows, not capped; 210 of 218 verified perp markets matched; row 3 = 372 calls a month, all rows 8,336 of 9,500 (headroom 1,164; worst case at the cap 8,894); one Phase 02 Bybit rate-limited sweep, recovered.

## 7 Tests NOT run

- No re-run after this step: it edits process docs only.
- Full suites not re-run on `4161679e` (targeted tests only; the change touches `activity.py` alone).
- No live-site check: Pair Trading is not deployed yet (B-h).

## 8 Deviations

- **TDD order missed:** C7 (probe written before `test_activity_probe.py`) and most of Step E (web files written before their tests; only `ratio-geometry.test.ts` ran red first). Recorded in the Execution Record; accepted at review.
- **Units:** `funding_rate` read as percent per funding interval [INFERENCE from one Binance BTCUSDT sample; no venue called]; `basis` unit not pinned (does not equal `(price - index) / index` on one sample), shown "as CoinGecko states it".
- **Row 3 paging:** planned 1 page (186 calls a month); measured 2 pages (372).

Owner decisions and Main rulings behind this phase:
- Owner: O-NEXT-P06S1 (2026-11-28, Phase 04 next); O-P04-ACTIVITY (Q-P04-1 = A, 2026-11-29: activity from own bars and CoinGecko rows 2 and 3 only, no venue collectors); O-P04-TABLE (Q-P04-2 = A, 2026-11-29: separate "via CoinGecko" row directly under each exchange row); "ENTER EXECUTE MODE" (2026-11-29); go for CG0, CG6 and F4 (2026-12-04); User Confirmation "It works: close Phase 04" (2026-12-06), next go-live prep.
- Main as contract coordinator: Q-P04-3 = A (CR-P04-3, add-only `read_usd_markets_many`) and Q-P04-4 = C (CR-P04-4, add-only `leg_rows`), 29-11-26; `SectionShell.test.tsx` line 9 mock adds `useSearchParams` (04-12-26, part of R-P04-9); row-3 cap 5 pages per run with universe `coin_ids` (04-12-26); web after CG6 and CG4 (E1 order, 04-12-26).

PVL: Gate PASS after fix cycle F1 (29-11-26, `1785e033`).

Review closure: Mediums (exposure provenance, double bar read) and Low (spec line split) fixed in `8f88b043`; the activity-cache Low withdrawn (already covered); EVL Lows 1 and 2 fixed in `4161679e`; Low 3 (private calls) recorded below.

## 9 Blockers

None for Phase 04. Known gaps carried forward:
- **K7 two-quote case proven on the seed only:** no real cross-quote pair exists (every universe coin's first series is USDT).
- **Three private calls recorded:** `co_movement._validate` and `_Ctx` in `pair_context.py`, `sources._read_status` in `activity.py`; fix only by a public name in the owning phase.
- **CoinGecko activity has no history** (O-CG-STORE: current values refreshed daily, `stale` past 24 h).
- **B-i:** cold `/collection` ~8 s (7.87 s at P4) also slows the Pair view's status panel; fix in the B-h runbook (copy with file times kept or `rebuild_summaries()`).
- **Merge and go-live:** B-j (perps branch now at `d9987338`), B-h (launchers, pilot data copy, owner task registration).

## 10 Follow-up

- Next (owner 2026-12-06): **go-live prep** - re-merge the perps head `d9987338` (B-j), B-h launchers, pilot data copy with file times kept, owner task registration (owner HARD STOP). Then Phase 08 in the default order.
- Baseline for the next step: the Phase 04 EVL numbers (pytest 5285 / 16 skipped / 13 deselected at `8f88b043`; vitest 833 in 84 files; tsc, islands, next build rc 0; E2E spec set 106 of 106 with the `narrative.spec.ts:192` flake).
- Backlog: B-h, B-i, B-j, B-m (screener reads Pair Trading bars). Candidates in the plan's Test Infra notes (test-only API clock; venue names in REF 13 `source_text`).
- Phases 07 and 08 read `read_usd_markets_many`, `leg_rows` and add to `pair/page.tsx` and `pair-trading-pair.spec.ts` with their own lines.

## 11 Context cost

Files loaded in this step: the Phase 04 plan (header, loop, Execution Record, EVL, handoff), the umbrella (status, table, handoff, state), the registry (Phase 03 and 04 sections), the Phase 03 report format, the backlog folder listing. Approximate tokens: unmeasured (about 50k).

---

## Closeout Packet (phase program shape)

1. Selected phase plan path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-04-pair_PLAN_16-11-26.md`
2. Phase status: ✅ VERIFIED (owner User Confirmation 2026-12-06). Exit Gate items hold: gates green, owner live steps recorded, independent tester re-ran the gates, report written, owner confirmation recorded.
3. What green proves: ratio, gaps and the three figures equal REF 8.5 and both worked checks; activity rows stand alone, never summed, missing values read their state; pair context golden values and the 80% rule; no-verdict gates over the new models and copy; CoinGecko rows 2 and 3 live for 24 h inside the budget; the Pair view on a real store copy. It does not prove the live-site deployment (B-h) or a real two-quote pair (K7).
4. Regression status:

```
Regression: /pairs, Screen, screener, narrative, contrast, perp, perp-label-scope E2E — PASS
Command: cd web && pnpm test:e2e pair-trading-pair pair-trading-screen pairs screener narrative contrast perp perp-label-scope (8f88b043)
Result: 106 of 106, known flake narrative.spec.ts:192 passed 3 of 3 alone
```
```
Regression: earlier-phase gates — PASS
Command: UV_FROZEN=1 uv run --project api pytest api/ -q (5285 passed at 8f88b043); pnpm --filter web test (833 in 84 files)
Result: earlier-phase tests changed only by transfer (R-1, R-4, R-P04-9, granted mock line)
```

5. What remains outside this phase: B-h (go-live), B-i (cold `/collection`), B-j (perps merge, `d9987338`), B-m, B-c (CI build/Playwright), B-a (manifest `.gitignore`).
