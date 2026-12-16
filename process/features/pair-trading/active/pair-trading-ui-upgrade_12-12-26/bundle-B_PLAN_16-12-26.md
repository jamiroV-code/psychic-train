---
name: bundle-B_PLAN_16-12-26
description: "Bundle B of the Pair Trading programme: three slices in one builder run, one branch, one PR (owner rule 16-12-26: fewer planner-builder round trips). Part 1 PT-UI-2c2 (coin drawer, island cursor contract, tick rules, the leg-selection race); Part 2 Timetable v2 Slice 3 (look and interaction); Part 3 PT-UI-3 (Pairs tab with `/screen/pairs`, Co-movement matrix with `/screen/co-movement/matrix`). The specs' rows are normative; this PLAN adds only order, open decisions, checks and gates."
status: accepted 16-12-26 (owner card "Accept all eight")
created: 16-12-26
---

# Bundle B: PT-UI-2c2 + TT 3 + PT-UI-3 - PLAN

`U` = `F/pair-trading-ui-upgrade_SPEC_12-12-26.md` (rev 2.3). `T` = `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/pair-trading-timetable-v2_SPEC_10-12-26.md`. F = `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/`. Order is the specs' own (`U` 12 rows 5 to 7, `T` 16).

**How to read this PLAN:** the spec sections and criteria named per part are the requirements; read them, build them, prove them. This file only says what the specs leave open (decisions), what to check first, the order, and the gates. Where the specs and this file seem to differ, stop and report.

## Owner rules for this run (16-12-26)

- One branch `claude/bundle-b`, one draft PR, one report at the end. Commit per step.
- Fix failing checks yourself inside the PLAN (2 fix cycles per check). Stop only on a design question the specs and this PLAN do not answer, an Untouched file you would need, or a check failing twice.
- Tests: after each step only that step's tests; at the end of each part that part's E2E specs; the full suites and the full E2E once at the end. Every pytest run `--tb=short --no-header -rfE 2>&1 | tail -n 60`.
- Report: short (≤ 2 pages): outcome, per part what was built, checks with results, deviations, follow-ups.

## Entry gate

- PR #307 (PT-UI-2c1) merged; first action `git merge origin/main` into `claude/bundle-b`.
- Owner accepts D-B-1 to D-B-8: done 16-12-26.

## Part 1: PT-UI-2c2 (coin drawer, islands)

Normative: `U` 6.3 (island contract), 6.9, 7.6; criteria UI-19, UI-51, UI-64, UI-66, UI-67 (drawer half).

| ID | Decision |
|---|---|
| D-B-1 | The drawer replaces today's inline `CoinDetail` on `/pair-trading` (Screen and Coverage tables open it from the coin name; `pt_coin` holds the open coin, key exists in `view-params.ts`). Contents and order as `U` 7.6; "Events in the event-aligned view" is left out until Timetable Slice 6 (no placeholder). The five newest headlines come from the existing `/headlines?coin=` client; treasury and supply from `SupplyBlock` as served (first 10, "Show all n"). No new API |
| D-B-2 | Island contract (`U` 6.3): the three Pair Trading islands' handles gain `setCursor(epochMs \| null)`, their props `onCursor`; `ScreenChart.tsx` and `CoMoveView.tsx` subscribe them to the page's `createEpochSync` bus. `PairCharts.tsx` (Pair page) is wired in PT-UI-4, not here. Tick rules UI-66 apply to all three islands (they are shared) and are proven on `/pair-trading` and the Pair page |
| D-B-3 | The leg-selection race (2b2 report): two quick leg clicks can drop the first leg. Fix in `web/lib/pair-trading/selection.ts` by deriving each update from the latest pending query, not the rendered one; vitest with two clicks in one tick |

Steps: 1 drawer (vitest, then UI-19/UI-64 E2E); 2 island contract (vitest render counter, UI-51); 3 tick rules (UI-66 E2E at 375, 390, 768, 1440 px); 4 selection race; part check: `pair-trading-screen.spec.ts`, `pair-trading-section.spec.ts`, the islands build.

## Part 2: Timetable v2 Slice 3 (look and interaction)

Normative: `T` 8 (visual language), 9 (interaction incl. 9.2 key map, DF-4), 16 row "3"; criteria TT-31 to TT-39, TT-72. Earlier slice PLANs in the timetable folder show the code layout.

| ID | Decision |
|---|---|
| D-B-4 | `tl_asof` has one writer, the shell's `AsofControl` (PT-UI-2a D-P2-4): Slice 3's control deck shows it and links to it; it adds no second control. The 1Y preset and the 731-day range use `timeline.MAX_DAYS`; the `headlines_not_retained` band starts at the snapshot's retention cutoff as served (2b1 used `snap.retention_cutoff_ms`); if `/timeline` does not serve the cutoff yet, add it to the timeline response as one field (allowed API change) |
| D-B-5 | Colour encodes the leg only (TT-31): any existing kind colour in `timeline/**` becomes a shape; the token test pins `T` 8.2's contrasts and CVD distances in both themes |

Steps: 5 visual language and tokens (TT-31, TT-32, TT-33); 6 gestures and key map (TT-34, TT-35); 7 live region, scope, pickers, URL round trip (TT-36 to TT-39); 8 control deck with 1Y, 731 days and the retention band (TT-72); part check: the timetable E2E specs (`pair-trading-timetable*.spec.ts`), `contrast.spec.ts`.

## Part 3: PT-UI-3 (Pairs tab, Co-movement matrix)

Normative: `U` 7.2, 7.3, 5.2 (matrix ramp, |Δr| bins, sign hatch), 8.2; criteria UI-21 to UI-28, UI-48, UI-49.

| ID | Decision |
|---|---|
| D-B-6 | Both endpoints as `U` 7.2 / 7.3 specify, in `routers/pair_trading/screen.py`, sync `def`, cached through `screen.cached` (fingerprints and every parameter). Functions are reused, never re-implemented: the timetable 5.1/5.2 functions in `timeline_context.py` for z and β, Phase 04 for `corr_legs`, spread vol, ratio change; a parity test per reused function (UI-21). `share_below` exactly as `U` 7.2 (daily, 365 days, ties half, 180-day minimum). Matrix orders with `numpy` and `scipy.cluster.hierarchy` (`scipy` is in `api/uv.lock`; no new dependency) |
| D-B-7 | `distribution_short_history` joins `PAIR_TRADING_CLOSED_CODES` in `api/data/supervisor_adapters.py` with its phrase (one entry; the only `api/data` change allowed), as Slice 2 added `bars_not_retained` |
| D-B-8 | Tabs: `ScreenTabs.tsx` adds Pairs and Co-movement to the built tabs (`pt_set`, `pt_cmo`, `pt_cmd` exist in `view-params.ts`). The matrix uses the existing `MatrixCanvas` primitive and its twin table; the scan table reuses 2b2's `RangeTrack` cell and `Sparkline`. "Add to journal" is left out until PT-UI-5 (no placeholder) |

Steps: 9 closed code and scan analytics with golden and property tests (UI-21, UI-22, UI-48); 10 scan route, paging, cache, `Server-Timing` budget record (UI-23, UI-24); 11 matrix analytics, orders, difference mode (UI-25 to UI-27, UI-49); 12 matrix route; 13 gates (below); 14 Pairs tab; 15 Co-movement tab (UI-28); part check: the touched pytest files, `test_section_source_failure.py` once, `contrast.spec.ts`, the section and screen E2E specs.

## Gates for every new API value (the 2b1 lessons, decided up front)

- New routes: one line each in `test_universe_router.py` `PHASE_01_PATHS`; `SEEDED_REQUESTS`, `SECTION_MODELS`, and for both new routes `COMOVE_PATHS` / `COMOVE_MODELS` in `no_verdict.py`.
- AC-20 (`test_section_source_failure.py`): every new value either names its sources (a `source_id` or `prov` in its own dict, or a block with a `sources` list of ids, columnar like 2b1's `families`) or is a cross-coin summary added as one `SUMMARY` pattern with a one-line reason in the report. No `CONFORM` rows. The builder decides which per value; no stop for this.
- `"passive"` nowhere in tracked source; no verdict word in visible text or payloads ("alpha" is a `COMOVE_WORDS` entry, hence the `symbol` order name).

## Untouched

`api/main.py`, `api/pyproject.toml`, `api/uv.lock`, `api/data/**` except D-B-7's one entry; the timetable read model files (`timeline_index.py`, `timeline_wire.py`, `timeline_supply.py`) except D-B-4's one field if needed; `web/app/pair-trading/pair/**`, `web/components/pair-trading/pair/**`, `evidence/LegEvidencePanel.tsx` (PT-UI-4); `web/package.json`, `web/pnpm-lock.yaml` (no new dependency); `.github/**`; the specs.

## Step 0 checks (record in the report; stop only where marked)

| ID | Check | Stop if |
|---|---|---|
| R1 | On `main` after #307: `tsc`, vitest of `components/pair-trading` and `lib`, tooling guards, the E2E specs named in the part checks; record failures as the baseline | never (baseline) |
| R2 | `/headlines?coin=` gives the five newest stored items for one coin | no such parameter: stop |
| R3 | The timetable 5.1/5.2 and Phase 04 functions D-B-6 reuses are importable without I/O beyond bar reads | they need a refactor of an Untouched file: stop |
| R4 | `share_below` for 435 pairs cold on this machine (`U` 7.2 measured 219 ms in the cloud) | over 2 s: report and go on |
| R5 | `/timeline` serves the retention cutoff (D-B-4) | never (add the field) |

## Exit gate (once, at the end)

```
UV_FROZEN=1 uv run --project api python -m pytest api/tests -q --tb=short --no-header -rfE 2>&1 | tail -n 60
pnpm --filter web exec tsc --noEmit
pnpm --filter web exec vitest run
pnpm --filter web build:islands
COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 PAIR_TRADING_COLLECTOR=0 UV_FROZEN=1 pnpm --filter web test:e2e -- --trace off   # second stack or cloud, never the live checkout
git diff --name-only origin/main -- api/main.py api/pyproject.toml api/uv.lock web/package.json web/pnpm-lock.yaml web/app/pair-trading/pair web/components/pair-trading/pair .github   # empty
git diff --check origin/main
```

E2E failures are compared by name with the known baseline (`pair:140`, `pair:221`, `section:121`, `supply:44`, `supply:82`; flaky `onchain:291`, `onchain:462`, `headlines:68`, `timetable-context:33`).

## Phase loop progress

| Step | State | Evidence |
|---|---|---|
| PLAN, PVL | done 16-12-26 | this file |
| Owner decisions D-B-1 to D-B-8 | accepted 16-12-26 | owner card, 01:03 UTC |
| Part 1 steps 1 to 4 | built and checked 16-12-26 (paused 03:55–05:00 UTC on free memory) | `bundle-B_REPORT_16-12-26.md`; `f8cf671d` to `aeab6bb3` |
| Part 2 steps 5 to 8 | built and checked 16-12-26 | `1e35df57` to `91c01db8` |
| Part 3 steps 9 to 15 | built and checked 16-12-26 | `5ab28aa7`, `051f3830` |
| Exit gate | run 16-12-26 on `47a4fb32` (main `e848ddfa` merged); results in the report | `bundle-B_REPORT_16-12-26.md` |
| Review, merge | open: draft PR #309 | |

## Handoffs

- PT-UI-4 wires `PairCharts.tsx` to the island contract, takes UI-47/UI-59/UI-67 Pair halves, and applies `tl_asof` on the Pair page.
- Timetable Slice 4 follows (layers 2 to 4); the next bundle should pair TT 4 with PT-UI-4.
