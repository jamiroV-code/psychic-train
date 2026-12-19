# Pair Trading section: close-out (19-12-26)

Status: **not yet handed over for testing.** PR #322 is live (19-12-26 18:29 UTC); the live check after it found two
API problems (below), which are being fixed before the owner tests. What this file covers: what was built, how it was
checked, what went wrong on the last day and why the tests let it through, and what remains open.

## What was built

| Program | Task folder | Merged |
|---|---|---|
| Base section, Phases 01-09 (Screen, Pair, headlines, supply, collector, conditions) | `active/pair-trading_16-11-26/` | yes |
| Timetable v2, Slices 1-7 (timeline, L1/L1b context, study, gestures) | `active/pair-trading-timetable-v2_10-12-26/` | yes |
| UI upgrade, PT-UI-0 to PT-UI-6, Bundles A-D (last build: PR #317) | `active/pair-trading-ui-upgrade_12-12-26/` | yes |
| Close-out fixes: E2E seed undo, DPAPI skips, GDELT window (PR #320); PC web deps (PR #321) | this folder | yes |
| Last flaws (this file, section below) | this folder | PR open |

The three task folders stay under `active/`: curated data files (`api/data/pair_trading/*.json`, unlock schedules)
and code comments cite their paths, so moving them would break those references. They are finished.

## How it was checked

- Conformance: a lean audit on 19-12-26 mapped all 146 acceptance rows (UI-*, TT-*) to tests and traced every
  pain point in the owner's briefing (UI-54).
- Suites on the final head: api pytest, web vitest, tsc, island build, all three CI checks, and the full
  pair-trading E2E in the cloud container. The four DPAPI-only E2E tests (CoinGecko and supply seeds) skip off
  Windows and passed on the owner's PC on 19-12-26.
- New on 19-12-26: `pair-trading-layout.spec.ts` checks every view (Screen tabs, Pair, Timeline) at 1440, 1024 and
  375 px for text drawn over text and chart lines outside their frame; `pair-trading-timetable-context.spec.ts` and
  `pair-trading-pair.spec.ts` check the L1 band and the market bar at 1440, 768 and 375 px.

## What went wrong on the last day

The section was first called complete on 19-12-26 with flaws visible on the live site.

| Flaw | Cause | Fix |
|---|---|---|
| Timeline L1 legend over the top axis number and the line | plot padding of 10 px under a 16 px legend row | the band measures its legend and footer and keeps the plot clear; grows when they wrap |
| Market line cut off under the Conditions button | one scrolling line, button pinned over its end | whole figures wrap to a second line (spec 6.14 and UI-47 amended, owner 19-12-26) |
| Market context and Co-movement timed out (10 s) | the result cache was dropped on every source status write, several a minute | cache keyed on bars, registries and source states; status rows renewed alone; defaults kept warm; 30 s client limit for computed blocks |
| GDELT 429, then off for 24 h | intermittent refusals; one 429 latched the source for a day (rule of 2026-12-09) | asked hourly; after a refusal it waits 1, 2, 4, 8, 16, then 24 h; an answer resets it (owner 19-12-26) |
| Found while fixing | Conditions chart lines across the side menu; coin-table buttons over the next column at 1024 px; timeline span labels colliding; phone timeline cut on the right and lane names cut; gap phrase over the axis numbers | each fixed and covered by the layout checks |

Why the tests missed them: the E2E suite checked that text was present and that pages had no sideways scroll,
never whether one text covered another; the seeded fixture is small, so the slow cache never showed; and the
live site was not looked at width by width before the section was called complete. The layout specs above close
the first gap; the live check is now part of finishing.

## Found on the live check after #322 (19-12-26 evening)

- The API stopped accepting connections for about 2 minutes (19:32 Brussels); the watchdog restarted it. On a test
  server, uvicorn on the Windows Proactor loop closed its listening socket after accepts failed with WinError 64
  (clients dropping mid-connection). Fix in progress.
- After a restart or a new bar write, the cached answers were recomputed inside the request (Market context once over
  30 s, evidence 23 s). Fix in progress: serve the last result and refresh in the background.
- Two labels were shortened with "…" (a market-wide row name on the Pair page; the L1b label on a phone): names now
  wrap and the L1b row grows; the layout spec now also fails on any text cut with "…".
- The old 24 h GDELT block (set before the new hourly rule) was moved aside with the owner's approval.

## Open after this

- `/evidence` on the Pair page takes about 3 s warm and 6 s cold; it now has a 30 s limit, but it is not faster.
- GDELT may still refuse at times; a refusal now costs an hour, not a day.
- One E2E (`pair-trading-a11y` TT-65, reduced motion) froze once in a full run and passed in every rerun since;
  the likely cause (the L1 band resizing with the page scroll bar) is guarded. Watch it.
- Further site-wide data-feed work is in the site-wide upgrade backlog, not here.
