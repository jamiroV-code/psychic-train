---
name: handover:pair-trading-timetable-and-ui
description: "Handover of the Pair Trading Timetable v2 and section UI upgrade work as of 14-12-26 03:55 Brussels: where every spec, plan, briefing and report lives, what is merged, what is open (PR 293 ready, PT-UI-1 draft PR 295 awaiting review), the next slices in order, the owner's locked decisions, standing rules, the build and deploy loop, and known risks."
date: 14-12-26
---

# Handover: Pair Trading Timetable v2 and the section UI upgrade

Written 14-12-26, 03:55 Brussels (02:55 UTC), from the thread "Spec the Pair Trading timetable and UI upgrade".
Project memory is off, so this file is the record. Everything a new session needs is here or linked from here.

## 1. What this workstream is

Two linked programmes on the Pair Trading section of the site (repo `jamiroV-code/psychic-train`, owner "j"):

1. **Timetable v2**: the five-layer timetable on `/pair-trading/timeline`, rebuilt as a research instrument. It has a
   server read model, placement and gestures, then L1 and L1b series, look and feel, layers 2 to 4, the ledger, a
   late quant research layer (footprints, event view, export), and small screens and gates. It ships in Slices 1a, 1b
   and 2 to 7.
2. **Pair Trading UI upgrade**: one design system and shell for the whole section (Screen, Pair, Timeline,
   Conditions and so on), aimed at pattern discovery for a quant, within D-2 (no verdicts on monitoring pages). It
   ships in PT-UI-0 to PT-UI-6, interleaved with the timetable slices.

Both stay on the monitoring side of D-2. Statistics, bands, labels and backtests belong to the quant platform
(Steps 1 to 11), which these specs hand work to through the export and deep links.

## 2. Where things stand (02:55 UTC, 14-12-26)

`main` = `5d4b4b7` (merge of PR 292).

| Item | State | Link or ref |
|---|---|---|
| Timetable Slice 1a: server read model | **Merged** 13-12 as `5c39156` (PR 291; includes my idle-writer fix `7eac674`) | [PR 291](https://github.com/jamiroV-code/psychic-train/pull/291) |
| PT-UI-0: repo checks (orjson lock, island bundles, inventory) | **Done**; record in `pt-ui-0/` | project files, UI folder |
| Timetable Slice 1b: placement, gestures, v2 client | **Merged** 13-12 23:02 UTC as `5d4b4b7` (PR 292); deployed to the PC and checked from the phone | [PR 292](https://github.com/jamiroV-code/psychic-train/pull/292) |
| Conditions lane fix: one retry after 5 s, honest "not loaded: the request failed" note, "loading the figures" while it runs | **Merged** 14-12 03:06 UTC as `1a0a932`. Not yet synced to the PC at handover: run the normal sync (web rebuild only, **no API restart**). | [PR 293](https://github.com/jamiroV-code/psychic-train/pull/293), branch `claude/timetable-v2-conditions-retry` |
| **PT-UI-1: shared look, shell and Quant Mode** | **Built** by the omp builder as **draft PR 295** (branch `claude/pt-ui-1-shell`, head `a0e897b`, 13 commits, 76 files). Web CI green; API pytest was still running at handover. **Needs review.** | [PR 295](https://github.com/jamiroV-code/psychic-train/pull/295) |
| Timetable Slice 2 (L1 and L1b) | Not started. Next timetable slice after PT-UI-1. | Frozen spec §16 |

Unrelated open PR in the same repo: PR 294 (narrative slice B), owned by the narrative thread.

## 3. Files

### Project files (`/mnt/project-files/`, the source of truth for specs)

`pair-trading-timetable-v2_10-12-26/`
- `pair-trading-timetable-v2_SPEC_10-12-26.md`: **frozen spec, revision 2.1**. The freeze items FZ-1 to FZ-5 are at
  the top. §16 is the delivery plan, §17 the acceptance criteria TT-1 to TT-77, and §19 the owner decisions Q1 to
  Q12, locked 10-12-26.
- `pair-trading-timetable-v2_slice-1a_SPEC_12-12-26.md`: Slice 1a spec (patched from the owner's audit, CR-1a-12 and
  QU-7 locked).
- `slice-1a-read-model_PLAN_12-12-26.md`, `slice-1a-read-model_REF_12-12-26.md` (builder briefing),
  `slice-1a-read-model-pvl-iteration-001_REPORT_12-12-26.md`, `slice-1a-step-zero_REPORT_12-12-26.{md,json}`.
- `slice-1b-client_PLAN_13-12-26.md`, `slice-1b-client_REF_13-12-26.md`.
- `references/` (prototypes such as `pava_proto.py`), `archive/` (superseded revisions).

`pair-trading-ui-upgrade_12-12-26/`
- `pair-trading-ui-upgrade_SPEC_12-12-26.md`: **UI spec, revision 2.3**, with owner decisions QU-1 to QU-7 locked. §12
  is the combined delivery order, and its acceptance criteria are UI-1 to UI-69.
- `PT-UI-1_PLAN_14-12-26.md` (decisions D-P1-1 to D-P1-8, 11 steps, criteria P1-1 to P1-10) and
  `PT-UI-1_REF_14-12-26.md` (builder briefing).
- `pt-ui-0/` (report, jsonl, `measure_islands.py`, `tokcheck_pt-ui-0.py`), `references/prototypes/` (`hatch.py`,
  `ramp.py`, `share_below_bench.py`, `tokcheck.py`), `archive/`.

Also: `step_zero.md` and `step_zero.json` (Slice 1a Step Zero output from the owner's data copy) and
`pair-trading-ui-briefing.zip` (the section briefing bundle of 10-12: inventory, contracts, pydantic models; the
UI research was checked against it).

### Repo copies

Task folders on `main`:
- `process/features/pair-trading/active/pair-trading-timetable-v2_10-12-26/`: frozen spec, 1a spec, PLANs, REFs and
  the 1a and 1b REPORTs.
- `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/`: arrives on `main` with PR 295. It holds
  the UI spec, the PT-UI-1 PLAN and REF, `pt-ui-0/` and `PT-UI-1_REPORT_14-12-26.md`.

**Pending sync:** the project-file copies of the frozen spec (FZ-5, §4.6, Appendix A and D rows) and of the UI spec
(one line in §9, the export hand-off) are newer than the repo copies. Copy both into the repo with the next Pair
Trading docs commit, for example the Slice 2 PLAN commit, after PR 295 merges.

## 4. Delivery order (UI spec §12, owner-approved)

1. TT 1a ✓
2. PT-UI-0 ✓
3. TT 1b ✓
4. **PT-UI-1** (PR 295, review next)
5. **TT Slice 2**: L1 and L1b, anchor-pinned series, tiers and tiles, `spread-standardized` with centred windows and
   `z_fit`, L1b channels incl. `hedge-ratio`, bar-close stamping and `inside_bar`, the "as known on" mode, the
   context twin table, the overview sparkline. Criteria TT-17 to TT-30 and TT-69 to TT-71.
6. PT-UI-2
7. TT 3: look and interaction, keyboard, control deck, 1Y and 731-day range with the `headlines_not_retained` band
8. PT-UI-3
9. TT 4: layers 2 to 4 depth
10. PT-UI-4
11. TT 5: ledger UI and the compact timetable on the Pair page
12. TT 6: quant research layer (footprints incl. TT-48 ledger sorting, point-in-time days of volume, event view,
    spans, export)
13. PT-UI-5 and PT-Supply-PIT
14. TT 7 and PT-UI-6: small screens, axe, screenshots, perf and mutation gates

Only one PR at a time may own `web/app/pair-trading/pair-trading.css`, `web/app/pair-trading/layout.tsx` and
`LegEvidencePanel.tsx`.

Data-depth tracks, outside this programme's zero-new-collector rule (frozen §12, owner decision Q6):
- T-1 (unlock curation B03 to B08, 21 of about 74 coins covered) starts now.
- T-2 (every universe coin with a verified Snapshot space, per-space paging) starts after Slice 4.
- Both should finish before Slice 6.

### Carry items for the next slices

- **FZ-3, into the Slice 2 PLAN:** centred `sliding_window_view` moments with NaN-aware reductions (paired
  `valid_count ≥ 0.8 × L`, `ddof = 1` on the valid count), so that one missing bar neither zeroes a window nor
  spreads NaN.
- **FZ-4, into the Slice 2 or 6 RESEARCH:** confirm on the owner's data that `load_supply(coin, now)` is point-in-time
  for `asof`. It takes the newest archived `coingecko-supply` snapshot on or before `now`. Check the archive's first
  date and coverage.
- **Slice 1b follow-up:** Slice 2 adds the context tiles to `useTileLoader` and the L1 parts of the readout. Re-measure
  frame times once the archive mounts far more than today's 18 marks (target: 2,000).
- **Slice 1a follow-up (PV-2):** a two-year archive would cost about 15 s cold on Windows, almost all of it in
  `open()`. Re-measure on the Debian laptop. If it is still above 3 s, use the slice spec §8 levers.

## 5. Next actions, in order

1. PR 293 is merged: run the regular sync on the PC (web rebuild only, no API restart).
2. **Review PR 295 (PT-UI-1).**
   - Use the same loop as PRs 291 and 292: fetch the branch, read `PT-UI-1_REPORT_14-12-26.md` (deviations and open
     points), diff against the PLAN's owned and forbidden file lists, re-run vitest, tsc and the tooling guards, and
     wait for the API pytest.
   - The open points the builder raised:
     - D-3: the frozen `LegEvidencePanel.tsx` still prints its error message.
     - D-7: Dusk leg inks on table rows.
     - D-9: the site `ChartStatus` uses a Brussels clock, against the UTC rule.
     - D-10: `selection.ts` drops other keys on Clear and on swap.
   - Also ask where the builder ran its full E2E (178 passed): see the PC risk in §8.
3. After PR 295 merges: sync the two pending spec copies into the repo (§3), deploy (sync, no API restart unless API
   code changed), and do a phone check.
4. **Write the Slice 2 RESEARCH check and PLAN**, then its REF briefing for the omp builder. Fold in FZ-3 and FZ-4, and
   follow the frozen spec §5.1, §4.1, §4.2, §4.5 and TT-17 to TT-30.
5. Optional, needs the owner's ask (project rule: no PRs unless asked): fix the Monday test fragility (§8).

## 6. How the work loop runs

- **RIPER-5** with the repo's skills: RESEARCH → INNOVATE → PLAN → EXECUTE → REVIEW. Each slice gets a PLAN and then a
  REF briefing in the repo's worker-envelope shape (`process/development-protocols/master-planner.md`: envelope,
  lanes, isolation, report format).
- **The builder** is an Opus 5.5 agent in the owner's omp harness (`omp-setup.md` in the repo). It works on the branch
  named in the REF, opens one **draft** PR and writes a `_REPORT_` file. The owner pastes the report back for review.
- **Review:** CI has two jobs, "api — pytest" and "web — vitest, tsc, island build". CI has no E2E and no lint.
  Re-run only what failed.
- **Merge:** the owner's call only. Nothing read on GitHub authorizes a merge.
- **Deploy**, on the owner's PC through Remote Control, folder `C:\Users\jamir\Documents\my_site`:
  - Run `scripts/pc-sync/sync-main.ps1`. It pulls and rebuilds and restarts the web.
  - It restarts `mysite-api` **only** when `api/pyproject.toml` or `api/uv.lock` changed. Any other API code change
    needs a manual `mysite-api` restart, which is an owner-approved step after a merge.
  - The live API is `100.112.66.11:8000` (Tailscale only) and the web is `:3000`. Owner previews on a data copy use
    API `:8150` (with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`) and web `:3150`.
- **Live check:** the owner checks on the phone. The Timeline should show four labelled bands (conditions context,
  headlines, governance, supply) and the marks. The v2 timeline answered in 4 to 14 ms after the 1b deploy.

## 7. Standing rules (owner and repo)

- **Quant sync (owner, 14-12-26):** whenever Pair Trading work changes something the quant upgrade depends on
  (Steps 1 to 11 or the governance draft), update those step specs and the governance draft in the same pass. There
  is no separate step-plan file; the step order lives in the step specs. Other threads (momentum, narrative) edit the
  same files, so re-read before writing, make anchored edits only, tell those threads, and check afterwards that both
  sets of edits survived.
  - Done on 14-12: governance D-40 (the `/pair-trading/timeline` route, plus a note that the section-scoped Quant
    Mode, keymap, palette and epoch bus are adopted by Steps 3–4) and a "Pair Trading sync (14-12-26)" table before
    "Open questions".
  - Also done on 14-12: Step 1 (the F11 row and the "Pair Trading ids" row), Step 6 C7 (the keymap; `T` stays free),
    and FZ-5 in the frozen spec.
  - **Watch for:** PT-UI-1 merging (Step 6 C7 and D-40 then describe code on `main`), and the Slice 6/7 export (Step
    1 row schema and W4 to W6).
- **The live checkout** `C:\Users\jamir\Documents\my_site` changes only through `sync-main.ps1`. Agents never pull,
  build, edit or restart services there, apart from the owner-approved API restart after a merge.
- **No PRs unless the owner asks.** Never push to `main`, force-push or bypass a PR. Comment on GitHub only when asked.
- **Python:** `uv run` with `UV_FROZEN=1`. Never `uv sync` in a way that drops dependency groups. **Web:** never
  `pnpm add` or `pnpm update`.
- **F-3:** never write or print CoinGecko values. No live provider calls in tests. Do not commit secrets.
- **Repo guard:** `api/tests/tooling_guards/test_perp_label_scope.py` forbids the word "passive" anywhere in tracked
  source, including event-listener options.
- **D-2:** no verdicts, thresholds, signal labels or backtest statistics on monitoring pages. Those go to the quant
  platform.
- **Commits** end with the session's `Co-Authored-By` and `Claude-Session` lines, and PR bodies end with the "Generated
  with Claude Code" line.

## 8. Known risks and issues

- **Owner PC stability.**
  - The PC rebooted uncleanly twice on 14-12 (00:13 and 00:30 local, no bugcheck), while a web build, headless
    Chromium and the services were all running.
  - Free memory was about 0.9 GB of 8 GB.
  - The system log also shows 177 corrected PCIe errors from port 0x0:0x1C:0x3 throughout 13-12.
  - Rule since then: **no headless browser tests on the PC**, run heavy jobs one at a time, and stop when free memory
    is under 1.5 GB (also in the PT-UI-1 REF).
  - The owner was advised to check memory use in Task Manager, and the device on that PCIe port in Device Manager
    (View → Devices by connection).
- **Sporadic 10 s timeouts** on the live site under memory pressure: the web client's limit is 10 s. PR 293 covers
  the conditions lane, which used to read "source unavailable" after one failed request.
- **Monday test fragility (pre-existing on `main`).**
  - The section seed requests `/api/pair-trading/screen?anchor=week&mode=btc`, and the screen seed writes 1h bars up
    to the newest completed hour. On Mondays 00:00 to 01:00 UTC (01:00 to 02:00 Brussels) the week has no completed
    bar yet, so the app correctly answers 422 and the seed exits.
  - `build_stack` in `api/tests/pair_trading/test_seed_section.py` does not undo its `pytest.MonkeyPatch` when
    `runner.main()` raises, so `SCREENER_DATA_ROOT` leaks and the nine `test_daily_gap_e2e.py` tests fail too.
  - Seen on PR 293 at 00:49 UTC, and it passed on the re-run after 01:00. A fix should pin the seed's clock or the
    request so it does not depend on the hour, and undo the MonkeyPatch in a `try/finally`.
- **`api/middleware/`** (Server-Timing, Slice 1a) is outside the wheel package list and outside the storage-guard
  scans. It opens no storage, and this is recorded in the quant governance draft.
- **Cold first load:** with the prewarm off (tests and previews), `/conditions` and the first `/timeline` request race
  the first snapshot build. Production prewarms, and PR 293 adds a retry.

## 9. Owner decisions to respect (all locked)

- **Timetable** (frozen §19, locked 10-12-26 21:47):
  - Q7: slice order 1a, 1b, 2 to 7, with TT-48 in Slice 6.
  - Q8: a 1Y preset and a 731-day range with the hatched `headlines_not_retained` band.
  - Q9: the default L1 anchor is `month`.
  - Q10: footprint horizons are [−7 d, 0], [−24 h, 0], [0, +24 h], [0, +72 h], [0, +7 d] and [0, +14 d].
  - Q11: quantiles need a minimum n of 5.
  - Q12: the export is download only, with the Step 1 field mapping in `manifest.json`.
  - FZ-1 to FZ-5 from the freeze.
- **Slice 1a:** the D-8 change to the test setup was approved. CR-1a-12 and QU-7 were locked on 12-12.
- **Slice 1b:**
  - B-1: the E2E agenda follows the v2 stub order.
  - B-2: the conditions lane reads `fetchConditions("1d")`.
  - D-3: `getJson` takes an optional `AbortSignal`.
- **UI** (QU-1 to QU-7, UI spec rev 2.3), among them:
  - QU-6: the section ships its own Quant Mode now (CSS only, `data-quant-mode` on `<html>`, the `q` key). Quant
    Steps 3 and 4 adopt it.
  - QU-2: a draggable Pair workbench at 68 / 32, and 72 / 28 in Quant Mode.
  - A Headlines tab replaces the bottom lane.
  - A one-line market context bar.
- **PT-UI-1 PLAN** (D-P1-1 to D-P1-8):
  - ExportMenu and JournalTray move to PT-UI-5.
  - The keymap is a registry with only the actions that exist today.
  - `PairTradingFetchError.message` keeps its current text.
  - MarketContextBar is built but not mounted.
  - The palette lists coins and views.
