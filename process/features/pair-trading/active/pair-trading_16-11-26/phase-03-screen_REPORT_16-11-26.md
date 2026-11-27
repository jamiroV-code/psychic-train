---
name: report:pair-trading-phase-03-screen
description: "Pair Trading Phase 03 phase report (UPDATE PROCESS 27-11-26, VERIFIED): Screen view, co-movement with BTC, UI adoption, gates, EVL, P4 timing, owner confirmation"
date: 16-11-26
metadata:
  node_type: memory
  type: report
  feature: pair-trading
  phase: phase-03
---

# Phase 03 - Screen: phase report (UPDATE PROCESS, 27-11-26)

Plan: `process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md`
Umbrella: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
Phase status: ✅ VERIFIED (all gates, owner-PC checks, independent review and EVL done; owner User Confirmation on the PC 2026-11-27, "works", after the preview in the new Paper/Dusk UI)

## 1 Task ID

pair-trading phase-03-screen (inner loop step 7, UPDATE PROCESS). Branch `claude/pair-trading-p03-screen`, worktree `C:/Users/jamir/Documents/my_site-pair-trading`, EXECUTE base `3b0855dc`. Code final `ffc3ee90` (API certified at `689dfc97`, unchanged since; `689dfc97..ffc3ee90` is test and process files only). UI adoption: merge `e7dd98ed` of perps commit `63169177`, restyle `0eb4528c`. EVL record `36031f86` (process head before this step). Nothing pushed, no PR, nothing merged to main.

## 2 Outcome

complete - every checklist step (P, A, B, C, W, D, CG, CM, E) done; review findings closed; UI adoption O-UI-26 merged and restyled; independent EVL **PASS_WITH_CONCERNS** at `689dfc97` / `ffc3ee90` (no failure beyond the baseline; concerns recorded in section 9); owner User Confirmation 2026-11-27 ("works") after the preview in the new UI. Phase 03 is ✅ VERIFIED.

## 3 Summary

- **Screen view** on `/pair-trading`: "Returns since anchor" chart (one line per coin, percent return since Today / This week / This month (default) / Last N bars / Custom date and time, in US dollars (default) or relative to BTC, intervals 1m 15m 1h (default) 4h 1d); late start drawn from its own first bar and listed apart; `anchor-not-covered` never shown as a late listing; gaps are breaks, never filled; outliers clipped at an axis scaled to the bulk and listed at the edge (O-MOCKUP-03); BTC dashed reference; long/short legs in leg colours; counts line drawn / hidden / unavailable = total.
- **Controls and coin list:** segmented controls through `usePairSelection()` (defaults not written to the URL); "Since anchor" cell with per-coin show/hide; co-movement columns and "Co-movement with <LEG>"; "Show more columns" toggle (T-P03-2) default off; each state shown once (header announces source state, "since" and newest bar; N1).
- **Co-movement with BTC** (CR-CM-1, REF 17): chart tab (scatter of correlation vs ratio volatility), list columns, drawer block with the 1h/4h/1d x 7d/30d/90d grid and a sparkline on the fixed -0.2..1.0 scale; 80% coverage rule; BTC's own 7d/90d volatility beside them; no verdict, no colour by value.
- **Batched read and cache:** `bar_store.read_usd_bars_many` (one added function, R-P03-5) and the in-process result cache keyed by the store token (P3, single flight).
- **Wording W:** budget cell "no monthly limit (per-minute limit only)" / "(only the per-<window> s limit)" (O-WORDING-03, Q-P03-5 = B).
- **CoinGecko attribution:** "Powered by CoinGecko" once in the section layout (REF 16.4).
- **Transfers:** T-P03-1 (`test_collection_router.py` asserts only its own route), T-P03-2 (more-columns toggle over Phase 01 columns).
- **UI adoption O-UI-26:** perps branch `claude/perp-rfc002-s2` at `63169177` merged (`e7dd98ed`), Pair Trading restyled on the Paper/Dusk tokens (`0eb4528c`: `pair-trading.css`, `chart-ink.ts`), one `/pair-trading` row in `route-inventory.ts`; token guard test `pair-trading-css.test.ts` with helper `css-tokens.ts` (`ffc3ee90`).

## 4 Files changed

Phase 03 registry rows only (registry "Phase 03 - Screen") plus own lines in the shared entry files by transfer: router `__init__`, seeder runner, gate lists, `page.tsx`, `layout.tsx`, `views.ts` + `SectionNav.tsx`, `islands/entry.js`, `pair-trading-screen.spec.ts`, `CoinTable.tsx`, `CoinDetail.tsx`, `selection.ts` (`chart`, `cm`), `bar_store.py` (one added function), `CollectionStatus.tsx` and its test (one line each), O-UI-26 styling transfers (`SelectionBar.tsx`, `MarketCell.tsx`, `SectionStatus.tsx`, styling lines in `CoinDetail.tsx` and `layout.tsx`), and the perps-held files `api/main.py`, `AppNav.tsx`, `playwright.config.ts`, `route-inventory.ts` (Pair Trading lines only; EVL shared-lines check: +28 lines, nothing removed).

## 5 Commits

- EXECUTE (22-11-26): d9542f4f P · 75dd1d0d A · b7a5c49a B+P3 · 553467a5 C · f1473f5c W · 630c7ae6 D · 41f3816d CG · 72457d33 CM1 · fe754959 CM2-CM6 + T-P03-1 · c90cb1a5 CM7-CM8 · 4ece457f E1/CM9 · 8692ab0c P4 script · 33d31ca9 E2/CM10 · b841511f readability.
- Fix cycles: 80a60189, af61b5b3, 28527443 (cycle 2); e500b925, cd646152 (cycle 3); 319c777f (cycle 4); 8b740fe2, c6c3b875 (cycle 5).
- UI adoption: e7dd98ed merge · 0eb4528c restyle · 689dfc97 adoption record · db11c529 registry/umbrella O-UI-26 · 93e9d8b0 registry Lows · ffc3ee90 token guard test.
- EVL: 36031f86. This UPDATE PROCESS step: committed by Main.

## 6 Tests run

EVL (independent tester P03EVL, 27-11-26; pinned worktree, `UV_FROZEN=1`; full table in the plan's "EVL" section and in "Fix cycle 5" / "UI adoption" below):

| Gate | Head | Merged-world baseline `63169177` | Verdict |
|---|---|---|---|
| pytest `api/` (`689dfc97`) | 4817 passed / 15 skipped / 8 deselected | 4367 / 15 | PASS |
| vitest (`ffc3ee90`) | 810 passed in 82 files | 662 in 70 | PASS |
| tsc, build:islands, next build | rc 0 | rc 0 | PASS |
| E2E `pair-trading-screen pairs screener narrative contrast perp perp-label-scope` | 91 passed, 1 failed (narrative.spec.ts:192, flake: also fails alone on `63169177`) | 58 passed / 12 failed | PASS |
| Shared-lines check `--ignore-cr-at-eol 63169177..689dfc97` | Pair Trading lines only, nothing removed | - | PASS |
| `bar_store.py` vs `3b0855dc` | 179 insertions, 0 deletions | - | PASS |
| `git diff --check` (`e7dd98ed..689dfc97`, Pair Trading paths vs `3b0855dc`) | clean | - | PASS |
| plan / umbrella validators | 0 failures, 0 warnings | - | PASS |

P4 timings (Step P4, store copy with file times kept; section "P4 timings" below): every limit met, cold `/screen` 3.35-6.31 s, warm 0.29-0.84 s, largest payload 2.62 MB. Owner preview 27-11-26 (ports 8150/3150, copy of the pilot store, cold dev server): chart loaded in 8.9 s, `/screen` 5.1 s and `/screen/co-movement` 4.2 s cold, `/collection` 10.0 s cold (B-i, Phase 02's).

Owner-PC checks E3/CM11 (real store copy): section "Owner-PC checks" below; owner User Confirmation 2026-11-27 on the new UI ("works").

## 7 Tests NOT run

- No re-run after this step: it edits process docs only.
- `daily-data-gap` E2E not collected in the EVL run (outside the spec set).
- No live-site check: Pair Trading is not deployed yet (B-h).

## 8 Deviations

The nine EXECUTE deviations (section "Deviations" below) stand, accepted at review. Later: the original forbidden-path list against `3b0855dc` no longer applies after the merge and was replaced by the shared-lines check against `63169177` (EVL); legend wording "dashed, page text colour" -> "dashed, dark ink" (UI adoption).

Owner decisions behind this phase: O-NEXT-03 (21-11-26, Phase 03 next); O-MOCKUP-03 (21-11-26, mockup approved, outliers clipped at the edge); O-WORDING-03 (21-11-26, refined 22-11-26 by Q-P03-5 = B); Q-P03-1..4 = A (21-11-26); "ENTER EXECUTE MODE" for Phase 03 (2026-11-22); O-UI-26 (26-11-26, adopt the new UI by merging the perps branch); User Confirmation (2026-11-27, "works").

PVL: Gate CONDITIONAL after F1 (22-11-26), fix cycle F2 closed C1-C3: Gate PASS `3b0855dc`.

Fix cycles and review closure:
- Cycle 1 (EXECUTE, `b841511f`): readability fix; T-P03-1.
- Cycle 2 (Main's mockup review + P03Review: 0 Critical, 0 High, 2 Medium, 6 Low): visual points 1-8, T-P03-2, M1, M2, L1-L6 fixed.
- Cycle 3 (coin list fits 1400 px, each state once), cycle 4 (Series cell, leg buttons).
- Cycle 5 (review re-check): M1, M2, L1-L6 and T-P03-2 **closed**; new N1 (Medium, dated "since") and N2 (Low-Medium, merged cell) fixed in `8b740fe2`, line endings `c6c3b875`; **closed**.
- UI cycle (O-UI-26): review Lows closed by `93e9d8b0` (registry styling transfer and perps-name dependency note) and `ffc3ee90` (every `var()` in `pair-trading.css` is a defined token; tolerant palette-block lookup).

## 9 Blockers

None for Phase 03. Known gaps and concerns carried forward:
- **B-i:** cold `/collection` 8.2 s (P4) and 10.0 s on the owner's cold dev preview, at the 10 s web timeout. Phase 02's; fix is the B-h runbook (copy with file times kept or `rebuild_summaries()`).
- **Drawer sparkline near-flat:** on the fixed -0.2..1.0 scale (L6, shared scale kept on purpose) a coin with steady high correlation draws an almost flat line. Accepted as drawn; any change is a new owner decision.
- **EVL concern 1:** ~240 bot data-snapshot files (`api/data/cache/**`, `probe_records.json`, chore commits of 15-16 Nov) are in the diff against `63169177`; not Phase 03 work; the merge must expect them (backlog B-j).
- **EVL concern 2:** four shared files CRLF at `63169177`, LF here (`api/main.py`, `AppNav.tsx`, `islands/entry.js`, `playwright.config.ts`; ~75 files on the perps side overall); whole-file churn at the next meeting of the branches (backlog B-j).
- **Merge order:** this branch contains the unpushed perps branch `claude/perp-rfc002-s2`; Pair Trading reaches main only with or after it (B-j).
- **Go-live:** the live site runs from the perps worktree; Pair Trading goes live when that deployed branch contains it, with the pilot data copy and collector registration (B-h, owner HARD STOP).

## 10 Follow-up

- Next phase: **Phase 06 Stage 1** on a branch from Phase 03's head (`ffc3ee90` code; branch head after this step), then Phase 04. Baseline for it: the Phase 03 EVL numbers (pytest 4817 / 15 skipped / 8 deselected; vitest 810 in 82 files; tsc, islands, next build rc 0; E2E spec set 91 passed with the narrative.spec.ts:192 flake).
- Backlog: B-h (go-live), B-i (cold `/collection`), new B-j (merge order, CRLF and snapshot files with the perps branch).
- Phase 04 reads `anchors.py`, `co_movement.py` and `read_usd_bars_many` (Public Contracts in the plan).

## 11 Context cost

Files loaded in this step: this report, the Phase 03 plan (status, loop progress, handoff, execution record, EVL), the umbrella (status, ordering, state, handoff), the registry (shared entries, Phase 02 and 03 sections), backlog B-h and B-i, the Phase 02 report format. Approximate tokens: unmeasured (about 60k).

---

## Closeout Packet (phase program shape)

1. Selected phase plan path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-03-screen_PLAN_16-11-26.md`
2. Phase status: ✅ VERIFIED (owner User Confirmation 2026-11-27). Exit Gate items hold: gates green on head, owner-PC checks recorded, independent tester re-ran the gates, report written, owner confirmation recorded.
3. What green proves: golden values for every anchor type in both modes from US-dollar prices with a moving conversion; late start, gap, unavailable and anchor-not-covered seeded and shown; co-movement golden values and the 80% rule; no-verdict gates over the new models and copy; the Screen view on the PC on a real store copy. It does not prove the live-site deployment (B-h).
4. Regression status:

```
Regression: /pairs, screener, narrative, contrast, perp, perp-label-scope E2E — PASS
Command: cd web && pnpm test:e2e pair-trading-screen pairs screener narrative contrast perp perp-label-scope (689dfc97)
Result: 91 passed, 1 known flake (narrative.spec.ts:192, also fails on 63169177); baseline 58 passed / 12 failed
```
```
Regression: Phase 01 and 02 gates — PASS
Command: UV_FROZEN=1 uv run --project api pytest api/ -q (4817 passed at 689dfc97); pnpm --filter web test (810 at ffc3ee90)
Result: only T-P03-1, T-P03-2 and the wording line changed earlier-phase tests, each by transfer
```

5. What remains outside this phase: B-h (go-live), B-i (cold `/collection`), B-j (merge order, CRLF, snapshot files), B-c (CI build/Playwright), B-a (manifest `.gitignore`).

---

# Appendix: EXECUTE and fix-cycle record

## EXECUTE (22-11-26)

Original status line: code done at head `b841511f` on base `3b0855dc`. Worker: P03Execute (Opus).

## Steps done

P (P1-P6), A (A1-A5), B (B1-B10), C (C1-C5), W (W1-W2), D (D1-D7), CG (CG1-CG2), CM (CM1-CM11), E (E1-E4). There were no S1-S4 stops. One possible S4 came up: the Phase 02 path test failed once `/screen` existed. Main answered it with transfer **T-P03-1**, and Main recorded it in the registry at 2aa95fa9.

## Commits

d9542f4f P · 75dd1d0d A · b7a5c49a B+P3 · 553467a5 C · f1473f5c W · 630c7ae6 D · 41f3816d CG · 72457d33 CM1 · fe754959 CM2-CM6 + T-P03-1 · c90cb1a5 CM7-CM8 · 4ece457f E1/CM9 · 8692ab0c P4 script · 33d31ca9 E2/CM10 · b841511f readability fix.

These red runs were recorded before the code they test:
- P: 06:49Z, AttributeError
- A: 06:53Z, ImportError
- B: 06:56Z, ImportError
- W: 07:01Z, 1 failed
- CG: 07:09Z, unresolved import
- CM1: 07:10Z, 2 failed

## Gates (Exit Gate on b841511f)

| Command | Result | UTC | SHA |
|---|---|---|---|
| `UV_FROZEN=1 uv run --project api pytest api/ -q` | 4350 passed / 6 skipped / 8 deselected (baseline 4228 + 122 new) | 07:39-08:04Z | b841511f |
| `uv run --project api pytest api/tests/pair_trading -q` | 434 passed + 1 failed (the Phase 02 path test, fixed by T-P03-1); per-file reruns green after the fix | 07:25Z | fe754959 (pre-commit) |
| `pnpm --filter web test` | 769 passed in 77 files (baseline 721 / 72) | 07:40Z | b841511f |
| `pnpm --filter web exec tsc --noEmit --incremental false` | rc 0 | 07:41Z | b841511f |
| `cd web && pnpm build:islands` | rc 0 | 07:41Z | b841511f |
| `pnpm --filter web build` | rc 0 | 07:43Z | b841511f |
| `cd web && SCREENER_REFRESH_WORKER=0 pnpm test:e2e pair-trading-screen pairs screener narrative contrast` | 57 passed (46 + 11 new); 3 failures: narrative.spec.ts:267 and :376 (baseline) and :192 (known flake) | 07:43-07:48Z | b841511f |
| `pnpm test:e2e narrative.spec.ts:192` alone | passed | 07:50Z | b841511f |
| P4 timing script | every limit met (below) | 07:34Z | 8692ab0c code |
| Exit Gate `git diff` checks | forbidden list empty; bar_store.py has additions only (0 removed lines); CollectionStatus.tsx and its test change 1 line each; selection.ts has `chart`/`cm` lines only; the manifest is `??`; `git diff --check` is clean | 07:40Z | b841511f |

`screener.spec.ts:59` is a baseline failure, and it passed in this run.

## P4 timings

These ran on `%TEMP%/pt_p03store`, a copy of `pt_p02preview/store` made with robocopy `/E /COPY:DAT /DCOPY:T`. The copy check found the mtime kept on 3 sampled 1h partitions. Each endpoint ran in a fresh process. The timer wraps `client.get` only. The OS file cache was not flushed.

| Endpoint | Cold | Warm (3rd call) | Size | Limit |
|---|---|---|---|---|
| /screen month 1h usd | 3.35 s | 0.549 s | 716,611 B | met |
| /screen month 1h btc | 4.80 s | 0.579 s | 709,862 B | met |
| /screen bars:2000 1h (MAX_POINTS) | 6.31 s | 0.836 s | 2,623,991 B (< 3 MB, no rounding needed) | met |
| /screen/co-movement 1h 30d | 4.32 s | 0.288 s | 295,781 B | met |
| /screen/co-movement/grid SOL | 1.14 s | 0.340 s | 15,426 B | met |
| /collection (B-i record) | 8.18 s | 0.393 s | 25,694 B | record only |

**B-i (P5):** recorded only, not fixed. The copy kept file times, but the cold `/collection` call still took 8.2 s. The fix belongs to the B-h runbook (R-P03-6).

**Result cache (P3):** a source state change, or a newly written bar, shows on the next call, because the store token changes. A purely time-based `stale` flip can wait up to 300 s (K2).

## Seed facts before and after (E5)

Coins added to the E2E universe (14): TRX, ADA, AVAX, SUI, HBAR, LINK, QNT, FIL, ZRO, XLM, BCH, LTC, ZEC, XMR. They sit in the layer-1, infrastructure, payments and privacy narratives. None is in memecoins or Unassigned, none is on the watchlist (BTC/ETH/THIN), and none is a narrative perp or a pairs symbol.

| Phase 01 fact | Before | After |
|---|---|---|
| universe count | 8 | 22 |
| `narrative_count` | unchanged | unchanged |
| `unassigned_count` | unchanged | unchanged |
| `parity_match` | unchanged | unchanged |

`check()` asserts that the last three are equal, and `test_seed_screen.py` covers that assertion.

No Phase 02 bar was rewritten. Shared series (`btc-reference`, `usdt-usd`, `usdc-usd`) were extended only outside the span the Phase 02 seed had stored. `test_seed_screen.py` asserts that SHIB 1m keeps its gaps and its bar count. No `sources.record_status` was called.

Designed states, at a custom anchor 20 days back:
- Same-period lines in USD (TRX), USDT (AVAX) and USDC (HBAR).
- A late start (LTC).
- A gap (BCH).
- `anchor-not-covered` with an unknown listing date (ZEC).
- `identity-unverified` (XMR) and `no-market-data-source` (QZX).
- An outlier: ZRO, about +240%.
- 12 drawn lines.
- `conversion-unavailable` (HBAR at a second anchor one day later).

Co-movement states:
- TRX: ok, with r and beta worked by plain numpy from the stored closes.
- ADA: 575/720, `not-enough-history`.
- BCH: 717/720.

BTC 7d/90d volatility is present.

## Owner-PC checks: E3 and CM11 (preview on the store copy)

I ran a preview API on port 8130 and the web app on port 3130, both from this worktree and both against `pt_p03store`. Neither the owner's checkout nor the pilot cache was touched. The copy's newest bars date from 2026-11-20 20:00 UTC, the preview store's last sweep, so every source reads `stale`.

**Counts:**
- Each anchor (week, month, bars:48, custom 2026-11-19 08:00Z), in both modes: drawn 61 · unavailable 13 (all `no-market-data-source`) = 74.
- `day` (2026-11-22): 0 drawn, 61 `anchor-not-covered`, 13 no market source. There are no bars today because the store copy is stale.

| Coin | week usd / btc | month usd / btc | bars:48 usd / btc | custom usd / btc |
|---|---|---|---|---|
| SOL | -6.333% / +4.621% | -28.611% / -5.399% | -6.471% / -0.844% | -8.995% / -0.916% |
| ETH | -12.464% / -2.227% | -28.729% / -5.556% | -8.157% / -2.632% | -10.907% / -2.998% |
| DOGE | -11.299% / -0.925% | -29.717% / -6.864% | -7.938% / -2.400% | -10.802% / -2.884% |

Every coin in the table comes from Binance spot (SOLUSDT, ETHUSDT, DOGEUSDT) and is converted with kraken-spot. The newest bar closes at 2026-11-20 20:00Z.

**CM11, co-movement 1h-30d:** the window holds 720/720 returns and ends 2026-11-20 20:00Z. BTC volatility is 3.45%/day over 7d and 2.02%/day over 90d. Counts are 61 stale and 13 `no-market-data-source`.

| Coin | Correlation (95% range) | Beta | Returns used |
|---|---|---|---|
| ETH | 0.922 (0.910–0.932) | 1.222 | 720/720 |
| BNB | 0.852 (0.831–0.871) | 0.949 | 720/720 |
| XRP | 0.802 (0.774–0.827) | 1.075 | 720/720 |

All three are on binance-spot (USDT) and converted with kraken-spot. The BTC row reads 1.00 (1.00–1.00) and is flagged `is_btc_reference`.

## Screenshots (1400 px viewport, preview on the store copy)

- `C:/Users/jamir/AppData/Local/Temp/pt_p03shots/1-screen-default.png`
- `C:/Users/jamir/AppData/Local/Temp/pt_p03shots/2-screen-sol-long-eth-short.png`
- `C:/Users/jamir/AppData/Local/Temp/pt_p03shots/3-co-movement-tab.png`
- `C:/Users/jamir/AppData/Local/Temp/pt_p03shots/4-coin-drawer-SOL.png`
- `C:/Users/jamir/AppData/Local/Temp/pt_p03shots/5-collection-block-expanded.png`

## Deviations

1. **T-P03-1.** `test_collection_router.py` now asserts only its own route. Main approved this transfer.
2. **Axis rule below 11 lines.** With fewer than 11 drawn lines the axis spans every line. This rule comes from the plan's note that the top line stays out of the 90th percentile only from 11 lines, and D6 requires that 5 lines plus a far line widen the axis. With exactly linear p90 and 6 lines, that far line would still be clipped.
3. **Tests written alongside or after code.** In some steps the tests were written with or after the code, not red-first. For C, D, the CM2-CM8 tests, the seed and the P3 cache tests, no separate red run was recorded. Each step's gate ran green.
4. **Grid reads.** The grid endpoint reads 1h, 4h and 1d separately. 4h is derived inside the store reader, not from the same 1h read. It stays within the timing limit.
5. **Ratio volatility.** It uses converted returns everywhere. The plan allows the same-quote shortcut but does not require it, and the shortcut is exactly equal.
6. **Co-movement sharing.** The coin list and the drawer take co-movement data from a page-level `CoMoveProvider`. Outside the page, nothing is fetched. CoinDetail has an optional `fetchCoMoveGrid` prop. Phase 01 tests pass unchanged.
7. **BTC line colour.** The BTC line uses the page's text colour so it stays visible on the site's dark theme. The mockup's "dark dashed" was drawn on a light background.
8. **Late-start date.** The E1 late-start listing date is the anchor date + 3 days, with the first bar 2 h after that date opens.
9. **Payload rounding.** None was needed (2.62 MB < 3 MB).

## What the owner must confirm next

- The Screen view on the PC, using the plan's manual test and the screenshots above, plus "it works" (User Confirmation).
- The dark-theme line colours (deviation 7).
- That the `day` anchor reads all `anchor-not-covered` on a stale store. This is correct behaviour: there is no bar at today's 00:00.
- EVL re-runs the gates.
- B-i: the cold `/collection` call took 8.2 s on a copy with file times kept. This is close to the 10 s web timeout. It belongs to Phase 02 / B-h.


## Fix cycle 2 (22-11-26, Main's mockup review and review P03Review: 0 Critical, 0 High, 2 Medium, 6 Low)

Commits 80a60189 (visual and review fixes), af61b5b3 (E2E waits and plan Defaults text), 28527443 (whitespace). Final SHA 28527443.
- **Visual changes, Main's points 1-8:**
  - Clipped-line notes now sit under the plot on the page background. They were white boxes painted over the plot.
  - Plot margins are wider, and tick labels read like the mockup ("Nov 01", "+10%").
  - Line drawing: BTC is dashed, 2.5 px, in the page text colour, and drawn above the grey lines. The legs are 2.75 px in leg colours and drawn on top. Grey lines are 0.8 px at 35% opacity.
  - "Unavailable" and "Started after anchor" are now one wrapped line each, grouped by state. The co-movement "Not drawn" list is one wrapped line too.
  - Control groups are segmented and separated, and the selected button is filled.
  - The drawer grid is a padded table with one cell per value. The sparkline is 240x60 on the fixed -0.2..1.0 scale, with ticks and window dates.
  - The co-movement window is a select.
  - Page order matches the mockup: the chart sits between the narrative chips and the coin list (CoinTable `chart` slot).
- **Coin list:**
  - Compact styling.
  - L/S labels on the leg buttons.
  - Short state phrases in the cells, with full reasons in footnotes under the list (as in the mockup).
  - Coins with no series read their state once across the co-movement columns.
- **T-P03-2 (Main, 22-11-26):** the per-source market columns and Price source stay in the DOM behind "Show market columns", which is off by default on the Screen view. No Phase 01 assertion changed and none needed the toggle: the Phase 01 E2E reads those cells by text.
- **Review fixes:**
  - M1: the "Co-movement with <LEG>" column matches coin and leg only. Red run 12:14Z showed 717, the fix gives 720.
  - M2: Since-anchor and co-movement cells read "loading" or "not loaded (failed at ...)", and the co-movement error is shown with its time.
  - L1: an empty partition no longer fails with a ValueError. Red run 12:14Z; parity test added.
  - L2: bars:N is refused in check(), after the narrative id. Red run 12:16Z.
  - L3: the legend text now matches the drawing.
  - L4: tests for the BTC window end and the btc-mode break.
  - L5: the hand value is used in the axis test.
  - L6: the sparkline keeps the shared fixed scale.
- **Gates:**
  - pytest api/: 4355 passed / 6 skipped / 8 deselected (12:23-12:49Z, 80a60189; API unchanged after it).
  - vitest: 773 in 77 files.
  - tsc, build:islands and next build: all rc 0 (12:23-12:25Z, 80a60189).
  - E2E spec set (12:25-12:31Z, 80a60189): 55 passed. Failures: narrative.spec.ts:267 and :376 (baseline), screener.spec.ts:59 (baseline), and pair-trading-screen.spec.ts:207 and :260. Those two were test faults: a regex broken by ";" inside reasons, and clicks racing the URL write. Both were fixed in af61b5b3, and the spec re-ran at 12:34Z with 19/19 passed.
  - Diff checks on 28527443: forbidden list empty; bar_store.py additions only; wording 1+1 lines; `git diff --check` clean; manifest untracked.
- **Full-page screenshots:** `%TEMP%/pt_p03shots/v2-*.png`.

## Fix cycle 3 (22-11-26, Main's coin-list review)

Commits: e500b925 (the coin list fits 1400 px; each state shown once) and cd646152 (an E2E break count that depended on the wall clock). Final SHA: see the closing process commit.

**What changed**
- **T-P03-2, extended by Main.** The toggle is now called "Show more columns" and is off by default on the Screen view. Behind it, besides the per-source market columns and Price source, are Phase 01's Name and Market-value position columns. Both stay in the page. The coin's name is the symbol button's title and is also in the drawer. The default order is unchanged: universe (market-value) order. No Phase 01 assertion changed or needed the toggle.
- **Other width fixes.**
  - Series is compact ("Binance spot SOLUSDT → Kraken"); the full label is the title.
  - Narratives wrap, the narrative chips row wraps, and cell padding is smaller.
- **Measured at 1400 px** (with the site sidebar, SOL long and ETH short chosen, so the extra "Co-movement with SOL" column is shown): the table is 1,196 px wide in a 1,196 px container, and the document is 1,400 px wide. Nothing scrolls sideways.
- **Each state shown once (Phase 02 rule).**
  - The Screen header announces each drawn source's state and the newest bar: "Binance spot: stale · Bybit spot: stale · newest bar 2026-11-20 20:00 UTC".
  - A "Since anchor" cell or a line-list entry shows its state only when it differs from its source's state.
  - A missing value still reads its named state.
  - Tested in vitest, in screen-lines and ScreenView.

**Gates**
| Gate | Result | UTC | SHA |
|---|---|---|---|
| pytest api/ | 4355 passed / 6 skipped / 8 deselected | 12:53-13:20Z | e500b925 |
| vitest | 775 passed in 77 files | 12:53Z | e500b925 |
| tsc / build:islands / next build | rc 0 | 12:54-12:56Z | e500b925 |
| E2E spec set | 56 passed; 4 failed | 12:56-13:02Z | e500b925 |
| E2E pair-trading-screen, re-run | 19/19 passed | 13:05Z | cd646152 code |
| diff checks | forbidden list empty; bar_store.py additions only; wording 1+1 lines; `--check` clean; manifest untracked | — | cd646152 |

The four E2E failures:
- narrative:267, narrative:376 and screener:59 are baseline failures.
- pair-trading-screen:207 was a test fault. It counted the hours after the seed's newest bar as breaks, and those hours exist because the E2E API reads the wall clock. Fixed in cd646152, then re-run (19/19 passed).

**Screenshots** (`%TEMP%/pt_p03shots/`):
- v3-1-default-full.png
- v3-2-sol-long-eth-short-full.png
- v3-3-co-movement-sol-eth-full.png
- v3-4-coin-list-1400.png

## Fix cycle 4 (22-11-26, Main: two small coin-list fixes)

- **Commit:** 319c777f.
- **Series cell:** reads "Binance SOLUSDT" on one line, with the full label as the title.
  - The conversion is named ("→ Kraken") only when a row's conversion differs from the one most rows use. The header already announces that one ("in US dollars via ...").
  - A native USD market reads "(USD)".
- **Leg buttons:** the chosen long leg's L button is filled blue and the short leg's S button orange, the same colours as the chart. aria-pressed is kept.
- **Tests:** two vitest cases, written alongside the change; no separate red run was recorded.
- **Gates (319c777f):**
  - vitest: 777 passed in 77 files.
  - tsc, build:islands, next build: rc 0 (13:21-13:24Z).
  - E2E `pair-trading-screen pairs`: 28 passed (13:24-13:26Z).
  - `git diff --check 3b0855dc..HEAD`: clean.
- **Layout at 1400 px:** the table is 1,196 px and the document 1,400 px wide. Rows take more than one line only where Narratives wrap.
- **Screenshot:** `%TEMP%/pt_p03shots/v4-coin-list-1400.png` (SOL long / ETH short).
- **Next:** the full Exit Gate is left to the independent EVL.

## Fix cycle 5 (22-11-26 and 26-11-26, review re-check P03Review: M1, M2, L1-L6 and T-P03-2 closed; new N1, N2)

- Commits 8b740fe2 (N1 and N2; red run 2026-11-22 13:33Z, 3 failing tests) and c6c3b875 (line endings).
- **N1 (Medium): a dated "since" was shown nowhere.**
  - The Screen header now gives, per drawn source, its state, "since <time>" when it is unavailable, and that source's own newest bar. Example: "Binance spot: unavailable since ... · newest bar ...; Bybit spot: ok · newest bar ...".
  - A line keeps its own "since <time>" (line list and "Since anchor" cell) whenever that time differs from its source's (`sinceNote`), outside the stateNote guard.
  - Tests: vitest in screen-lines and ScreenView.
- **N2 (Low-Medium): the merged cell hid the leg column and Series.**
  - The co-movement value columns merge into one cell only when the coin's own state draws nothing: no market data source, identity unverified, not collected yet.
  - Series and "Co-movement with <LEG>" always keep their own cells, so a leg value computed while BTC is unusable (after M1) stays visible.
  - Tests: vitest in co-movement-view.
- **Line endings.** The 8b740fe2 edits were written with CRLF in seven web files, and `git diff --check` flagged them. c6c3b875 restores LF only; `git diff --ignore-cr-at-eol 8b740fe2 c6c3b875` is empty.
- **Gates on c6c3b875 (2026-11-26 17:30-17:33Z)**:
  - vitest: 779 passed in 77 files.
  - tsc, build:islands, next build: all rc 0.
  - `git diff --check 3b0855dc..HEAD`: clean.
  - E2E and pytest: left to the independent EVL.

## UI adoption (owner 26-11-26; worker P03UiMerge, Opus)

- **Merge.** `e7dd98ed` = `git merge --no-ff 63169177` (perps branch `claude/perp-rfc002-s2`, justowling Paper/Dusk UI; the perps branch was only read). Four conflicts, all whole-file because the perps side committed these files with CRLF; resolved by a three-way merge on the CR-stripped perps side, kept LF:
  - `api/main.py`: both router sets (pair_trading import and include_router; perp and direction routers and the perp lifespan).
  - `web/components/shell/AppNav.tsx`: the new rail (OwlMark, ThemeToggle, app-rail classes) with one `ROUTES` row "Pair Trading" after "Pairs".
  - `web/islands/entry.js`: both mount sets (PerpPane; PairTradingScreen and PairTradingCoMovement with their live-props keys).
  - `web/playwright.config.ts`: the perps version plus Pair Trading's env (`PAIR_TRADING_IDENTITY_PATH`, `PAIR_TRADING_SOURCES_PATH`, `PAIR_TRADING_COLLECTOR=0`) and its seeder in the webServer chain.
  - Semantic fix in the merge commit: `web/e2e/route-inventory.ts` gets one `/pair-trading` row (ready `pt-chart`), so the perps route-coverage test and the contrast audit cover the page.
- **Restyle.** `0eb4528c` (Pair Trading files only; red run 18:15:32Z on `e7dd98ed`: chart-ink test unresolved import, leg-button test 1 failed):
  - `web/lib/pair-trading/chart-ink.ts` (new): identities as tokens: long `--series-1`, short `--series-7` (the two-leg pair of the perps simple-lines bands; neither the green nor the red slot), BTC `--an-ink-1` dashed, other coins `--an-ink-3` faint, text on a filled leg `--an-bg`; set once on the section as `--pt-ink-*`. Test `chart-ink.test.ts` reads `globals.css`: tokens only, same value in Paper and Dusk, legs and BTC at least 4.5:1 on the plot ground, mirrors `chart-palette.ts`.
  - `web/app/pair-trading/pair-trading.css` (new, imported by the section layout): layout and type on the shell tokens; underlined chart tabs; segmented controls with the label outside the box and the selected segment raised (sh-3, ink-1, accent rule); narrative chips; leg bar with line-identity swatches; tables; drawer; attribution. The coin list's inline `<style>` block moved here with token colours.
  - Both islands sit on `.analytic-plot` (light in both palettes); every stroke, fill and label comes from `--pt-ink-*` and `--an-*`. Time tick labels 6 px lower, scatter padding wider, drawer sparkline range labels separated: no text overlaps.
  - Wording kept except the legend "BTC (reference): dashed, page text colour" -> "dashed, dark ink" (in Dusk the plot ink no longer equals the page text). The leg-button vitest now expects the tokens.
- **Baseline (temp worktree at 63169177, LF, removed after) vs head `0eb4528c`:**

| Gate | Baseline 63169177 | Head 0eb4528c |
| --- | --- | --- |
| pytest `api/` | 4367 passed, 15 skipped, 5 deselected (38:23) | 4817 passed, 15 skipped, 8 deselected (43:36) |
| vitest | 662 passed, 70 files | 806 passed, 81 files |
| tsc | rc 0 | rc 0 |
| build:islands | rc 0 | rc 0 |
| next build | rc 0 (12 pages) | rc 0 (13 pages) |
| E2E (pairs, screener, narrative, contrast, perp, perp-label-scope; head also pair-trading-screen) | 58 passed, 12 failed | 79 passed, 13 failed: the same 12 plus PT "filter by narrative and list Unassigned coins" |

- **Failure classification:** the 12 shared failures are pre-existing on 63169177 (narrative My baskets x8, contrast "narrative with baskets and rows", screener weekly bars, thin-history symbol, BTC leg chart x2); none touch Pair Trading. The 13th failed once while the full pytest ran in parallel (shown 4, expected 1: the third click read the narrative filter before the second click's URL update landed); `pair-trading-screen.spec.ts` rerun alone at 19:03Z: 19 passed. The contrast audit passed for `/pair-trading` in Paper and Dusk, and perp-label-scope passed for it. Both E2E stacks first timed out starting the web server (120 s) while two pytest runs loaded the PC; the reruns started normally.
- **Preview checks (ports 8140/3140, mtime-preserving copy `%TEMP%/pt_uipreview/store` of `pt_p03preview/store`):** text-overlap audit (every visible text line box, 5 states x 2 palettes): 0 overlaps; contrast audit with the contrast-spec measurement: 0 offenders, minimum 5.50:1 in both palettes. Screenshots at 1400 px: `%TEMP%/pt_p03shots/ui-{paper,dusk}-{1-default,2-sol-long-eth-short,2b-screen-panel,3-co-movement,4-coin-list,5-drawer,5b-drawer-panel,6-status}.png`.
- **Whitespace:** `git diff --check e7dd98ed..0eb4528c` and `git diff --check 63169177 e7dd98ed` clean. `339e6f1d..e7dd98ed` shows the perps side's CRLF in 75 files plus 3 perps findings (blank line at EOF in the direction-instrument plan, trailing spaces in two font OFL texts), all identical to 63169177.
- **Registry:** new Pair Trading files `web/app/pair-trading/pair-trading.css`, `web/lib/pair-trading/chart-ink.ts` and its test, and the shared `web/e2e/route-inventory.ts` row need registry lines (Main). Done: `db11c529` and `93e9d8b0`.
