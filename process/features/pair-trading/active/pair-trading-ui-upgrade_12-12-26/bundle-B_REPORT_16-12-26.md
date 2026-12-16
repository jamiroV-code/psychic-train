---
name: bundle-B-report
description: "Worker report for Bundle B (PT-UI-2c2, Timetable Slice 3, PT-UI-3). Interim: Part 1 code is built and its unit tests pass. The run stopped on the envelope's memory rule (free memory 0.3-0.5 GB for many minutes) before Part 1's E2E check and before Parts 2 and 3."
date: 16-12-26
metadata:
  domain: pair-trading
  task: Bundle B
  branch: claude/bundle-b
---

# Bundle B report (interim: stopped on low memory)

## Outcome

**Stopped at review on the memory rule.**
- **Part 1 (PT-UI-2c2):** steps 1 to 4 are built, committed and pushed. The steps' vitest and `tsc` are green. The part check (the islands build and the screen, section and supply E2E specs) has **not run**: free memory was below 1.5 GB for most of the session and fell to 0.3–0.5 GB for many minutes before the check could start (03:55–03:59 UTC).
- **Parts 2 and 3:** not started.
- **Next:** resume on this branch from Part 1's check when the PC has memory, or run the check in the cloud.

## What was built (Part 1)

| Step | Commit | What |
|---|---|---|
| 1 | `f8cf671d` | **Coin drawer** (`coin/CoinDrawer.tsx`): it replaces the inline `CoinDetail`, which is deleted.<br>• Opened from the coin name in the Screen and Coverage tables. `pt_coin` holds the open coin, so the table keeps its sort and scroll and focus returns to the name.<br>• Header: "Set as long", "Set as short", "Open in timetable". Below it, the price line (the Screen answer's since-anchor line with `ChartStatus`).<br>• Five disclosures, closed on open: identity (one `<dl>` per registry row; evidence links named "host · method · checked date" with a Copy button, never the raw URL; lineage), markets per venue, co-movement (`CoMoveBlock` plus a readout strip printing the exact r under the pointer), supply (`SupplyBlock`), and the five newest headlines (`/headlines?coin=`).<br>• The parts that make requests load when first opened.<br>• Treasury holders show the first 10, then "Show all n" (UI-67). |
| 2 | `c24c09ee` | **Island contract** (UI-51):<br>• `EpochSyncProvider` gives one bus per page (mounted in `app/pair-trading/page.tsx`).<br>• The three island handles gain `setCursor`; the screen and ratio islands report the bar under the pointer through `onCursor`, at most once per frame.<br>• `ScreenChart` and `CoMoveView` subscribe their handles to the bus.<br>• **Tick rules** (UI-66): the x-tick count follows the plot width; under 640 px the screen island's end labels move to a line under the plot. |
| 3 | `0b2443f0` | E2E for UI-66 (tick and end-label boxes at 375, 390, 768 and 1440 px, on `/pair-trading` and the Pair page). Written, **not run**. |
| 4 | `894e3079` | **Leg-selection race** (D-B-3): `usePairSelection().update` accepts a function of the latest selection, which starts from its writer's pending write until the URL renders. The leg buttons (table, drawer) and swap use it. |

## Checks run

| Command | Result | UTC | SHA |
|---|---|---|---|
| vitest: `coin`, `EvidenceBlock`, `CoinTable`, `co-movement-view`, `SectionShell`, `coverage` | 6 files, 67 passed | 03:07 | pre-`f8cf671d` |
| vitest: `ScreenView` (incl. the UI-51 render counter), `co-movement-view`, `shared` | 77 passed; `ScreenView` 20 passed | 03:1x | `c24c09ee` |
| vitest: `components/pair-trading lib/pair-trading` | 564 passed, 2 failed (see deviations) | 03:20 to 03:28 | pre-`894e3079` |
| vitest: `PairView`, `shell`, `CoinTable`, `lib/pair-trading` after the fix | 15 files, 201 passed | 03:3x | `894e3079` |
| `tsc --noEmit` after each step | clean | 03:0x to 03:3x | each step |

**Not run:**
- R1's baseline (cancelled: no memory). The unit baseline is the PT-UI-2c1 exit gate on main's code (vitest 922 passed, tsc clean, pytest pair_trading + guards 2460 passed).
- R2: read only. `/headlines?coin=` exists; items are taken as served, five first.
- R3 to R5: not reached.
- Part 1's E2E and `build:islands`.

## Deviations

- **Open coin key.** `pt_coin` was already defined in `view-params.ts`; the drawer reads and writes it through `writeViewParams`.
- **Two hosts.** There are two drawer hosts, one in the Screen table and one in the Coverage tab, so the drawer has the Screen tab's providers. Only one tab is mounted at a time.
- **Price line outside Screen.** Outside the Screen tab, the drawer's price line makes one `/screen` request with the URL's anchor, interval and mode, and no narrative filter.
- **Evidence method words.** Methods print as words ("venue announcement", not "venue-announcement"). The screen E2E assertion is updated to match.
- **Scatter cursor.** The scatter island has no time axis. Its `setCursor` does nothing and it never calls `onCursor`; the handle exists so the bus treats the three islands alike.
- **Ratio island padding.** The ratio island's right pad without right ticks is now 28 px (was 16), so the last x label stays inside the host. This affects the Pair page; the PLAN applies the tick rules to all three islands.
- **Race fix scope.** Only function-form changes build on the pending write. My first version made every write compose, which broke `PairView.test.tsx` (in `pair/**`, Untouched) and `shell.test.tsx`; I reverted both test edits and narrowed the fix.
- **Commit order.** The tick-rule island code landed in step 2's commit; step 3's commit holds its E2E.
- **Tool slip.** One `sed` edit (the drawer sparkline width), where the edit tool should have been used.

## Gate choices

None yet: no new API values in Part 1.

## Follow-ups

- **Resume:** Part 1's check:
  ```
  pnpm build:islands
  E2E pair-trading-screen.spec.ts pair-trading-section.spec.ts pair-trading-supply.spec.ts
  ```
  Then Parts 2 and 3 in PLAN order. They need the PC's free memory above 1.5 GB, or the cloud.
- **Part 2 starting point:** Timetable Slice 3. Every criterion (TT-31 to TT-39, TT-72) is open. `Timetable.tsx` already draws one neutral ink with kind by shape. The key map, live region, scope control, picker reasons, the "filters on" marker, the 1Y preset and the retention band are not built.
