---
name: handover:quant-platform-upgrade
description: "Start here for the quant platform upgrade (Steps G, R, O, 1-12, V, Q, C, ops, governance D-39..D-52, momentum factor): what it is, step order, where every file lives, decisions, open items, rules."
date: 14-12-26
---

# Handover: quant platform upgrade (Steps G, R, O, 1-12, V, Q, C, ops, momentum factor)

Written 14-12-26, final step plan 22-12-26, Steps Q and V added 23-12-26, every spec checked against all the others the same day (section 17), deep check 24-12-26 (section 18). Repo `jamiroV-code/psychic-train` (public), owner j. Only MF-1a is
live; every document below is a validated spec. Read the repo's `CLAUDE.md` first.

## 0. Sequencing and status (read this first)

1. **The step plan is final (22-12-26).** Every step has a validated spec, rechecked against main `40987387` (and the audit findings against `6e68b9db`) after the
   Narrative and Pair Trading sections were merged. The build order is in section 2.
2. **Nothing is built until j says so** (j, 22-12-26: "no building yet"). The first build is Step R phase R1; its PLAN is
   corrected and checked by a fresh session 24-12-26 (D-53, `Gate: PASS`); it waits for PR 360 and j's go. **No other PLAN is written without j's approval** (j, 22-12-26: "no plan making without my
   approval").
3. No open design question is left in any spec. The markers `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` are checks each
   step's own PLAN runs; they are not questions for j. What only j can do is in section 4, with the step that needs it.
4. Two small parts were built early: MF-1a (Hyperliquid archive, live) and the archive half of Step 12A (PR #339, merged 22-12-26). 12A
   has nothing to collect until j writes an `accounts.json`; its accounting and routes, and 12B, are not built.
5. **Wave 0 of Step C is done** (PRs #346 and #348, 22-12-26).
6. **Step Q (UI craft and verification) is approved** (23-12-26): row 11 in section 2, with an early part before Step 3. It has no PLAN and is no go for
   a build. Section 15 has the details.
7. **Step V (Direction Model, second version) is approved** (23-12-26). It has no row of its own: its seven phases stand beside rows 2, 5, 6 and 7, in two blocks with
   a go for each. No other step waits for it. It has no PLAN and is no go for a build. Section 16 has the details.

## 1. What the upgrade is

It turns the site from a market tracker into a solo-quant research, backtest and Hyperliquid execution platform. It
follows the owner's research roadmap ("Institutional Quantitative Engineering Roadmap for justowling", 09-12-26),
at `process/research/quant-platform-roadmap.md` on every spec branch (not on `main`). Every step goes through RIPER-5 (`process/MASTER-PLAN.md`): RESEARCH > INNOVATE > PLAN > PVL >
EXECUTE tests-first > EVL > owner preview > merge.

## 2. Step order and status

**Build order (final, 22-12-26; Steps Q and V added 23-12-26).** One main line; the "beside it" work touches other files and may run in parallel.

| # | Main line | Beside it | Why here |
|---|---|---|---|
| 1 | **Step R, phase R1** (check every feed's data before it is saved) | nothing | Step 1's writer calls R1's `audit_batch` |
| 2 | **Step 1** + MF-1b | R2, R3; Step O phase O-0; MF-2a; Step V phase V-0 (with MF-1b) | Everything after it reads the lake. O-0 needs R1 only. First, before Step 1's PLAN: the DuckDB 2.0.1 pin PR (owner 25-12-26, Step 1 F9) |
| 3 | **Step 2** + MF-3 + S34 | O-1, then R4a; MF-2b | O-1 builds the shared Groq ledger once, R4a uses it |
| Q early | **Step Q, early part** (E-1, E-2; about 8 PRs) | any row before it, as long as no open PR touches the same files | Any time after j's go for its PLAN; **at the latest before Step 3**. Steps 3 and 4 rely on browser tests that do not run today |
| 4 | **Step 5** + MF-4 | Step 3, then Step 4 (web only); O-2 | Both sides need only Step 2 |
| 5 | **Step 6** + MF-5, then MF-6 | O-3 (after O-2 and R4a); Step V phase V-1 (needs Step 5 and V-0) | MF-6 reuses Step 6's `/backtest` components |
| 6 | **Step 7** + MF-7a | Step 9 (needs Steps 1, 5, 6); Step V phase V-2 (needs V-1 and Step Q's early part) | Different packages |
| 7 | **Step 8** + MF-7b | Step 10 (needs Step 9; if it runs on the laptop, its first PR also builds the feed over HTTP of Step 11 a4); Step V block 2, after its own go: V-3, then V-4; V-5 beside Step 10 | |
| 8 | **Laptop cutover** (ops) | | May move earlier; **recommended before Step 6**. The PC has 0.6 to 1.0 GB of its 8 GB free (24-12-26). The replays of MF-4/5 wait for 1.5 GB free and would be put off every time; Step 6 needs up to 1.5 GB, Step 7 up to 2 GB. When to buy is j's choice. At the latest here |
| 9 | **Step 8A** | R4b, R5; O-4 | All of them run only on the laptop |
| 10 | **Step 11**, then **12C** | | Needs Step 10's soak and the laptop |
| 11 | **Step Q** (UI craft and verification), phases Q-0 to Q-5 | | After Step 11 and 12C, because it checks the finished site. If Step 12 is still parked, 12C is parked with it and Step Q may start |
| 12 | **Step C** (repository cleanup) | | After Step Q; C6 and C7 after ops h8. If Step 12 is still parked, 12C is parked with it and Step C may start |

**Step V beside the main line.** 20 PRs, and one more only if a brake passes its test. Block 1 is useful without block 2.

| Phase | When | Needs | PRs | Content |
|---|---|---|---|---|
| **Block 1, the core** | | **j's go to build** | **13** | |
| V-0a | Any time after the go | Terms line approved 25-12-26 (private research only); probe from the PC passed 25-12-26 | 1 | Keep option prices, which nobody can fetch later |
| V-0 | Row 2, with Step 1 and MF-1b | Step 1's writer, R1 | 2 | Hourly Binance data; new FRED series, two MF fields, 15-minute bars |
| V-1 | Row 5 | Step 5, V-0 | 5 | Calculated readings, the fast lane, the list of sources, the replay, the page `/research/direction` |
| V-2 | Row 6 | V-1, Step Q's early part | 5 | The new instrument and editor on Home |
| **Block 2, the tests** | | **A second go, after 60 days of live history** | **7** | |
| V-3 | Row 7 | Step 7 | 2 | Input screener per lane |
| V-4 | Row 7, after V-3 | Steps 5 and 6, MF-4 and MF stage 1 | 4 | The three campaigns and the table per state |
| V-5 | Row 7, beside Step 10 | Step 9, V-1 | 1 | Calculated readings in the dry run, on testnet and in the shadow |

If V-1 or V-2 is late, no row waits. If the second go never comes, nothing else changes. If block 2 gets too much, cut in this order: campaign K, V-5, campaign C, the
screener per lane.

**Wave 0 is done.** It is the small early part of Step C that j approved on 22-12-26: `current-state.md` and `MASTER-PLAN.md` are
short again, 106 unrelated screenshots are gone, and the three GitHub security settings are on. The next build is row 1.

Step G has no build of its own: each decision is recorded in `decisions.md` with the first PR of its step. Step 12A/12B
fit anywhere, when j trades again. Every step still goes PLAN, PVL, EXECUTE tests-first, EVL, owner preview, merge.

**Status and dependencies.** Every spec is validated and synced; no PLAN yet except R1.

| Step | What | Spec (rev) | Depends on |
|---|---|---|---|
| G (governance) | Governance D-39..D-52 | `governance-d39-d42-draft.md` (r3 + syncs) | all approved |
| R (data reliability) | Self-healing feeds: audit before write, second sources, deterministic repair, 0 USD LLM diagnosis then Draft PRs | `step-R-data-reliability-layer-spec.md` (r3.6, validated; R1 PLAN corrected and checked by a fresh session 24-12-26 (D-53, `Gate: PASS`); it waits for PR 360 and j's go) | D-48; phase R1 before Step 1 |
| O (site operator) | Automatic coin onboarding and upkeep on free AI: phases O-0 to O-4 | Step O r2.1 + r2.3 amendments, branch `claude/project-thread-war057`, plus `step-O-audit-amendments_22-12-26.md` in this folder | O-0: R1; O-1: D-49 (approved 22-12-26), PRs #343 and #344 (both merged 22-12-26; Groq key and model checks done 22-12-26); O-2: O-1, the venue terms and probe S9 (open interest venues, run by an agent); O-3: O-2, R4a; O-4: laptop |
| 1 | Bitemporal lakehouse (DuckDB + DuckLake, ALFRED, deep OHLCV, research worker) + addendum A3 (momentum data) | `step-01-bitemporal-lakehouse-spec.md` (r5) | D-39 |
| 2 | Series catalog + causal transforms (+ MF-3) | `step-02-catalog-transforms-spec.md` (r3) | Step 1, D-39 |
| 3 | Synced chart stack: site-wide epoch bus, Lightweight Charts v5 N-pane stack, `/workbench`, island live props, per-route bundles | `step-03-synced-chart-stack-spec.md` (r1.2, validated; owner decisions 22-12-26) | Step 2 (+ addendum S34), D-40 |
| 4 | Site-wide Quant Mode, site keymap and palette, transform dock (band-free monitoring subset), `/api/workspaces` | `step-04-quant-mode-workspaces-spec.md` (r1.2, validated; owner decisions 22-12-26) | Step 3, Step 2 S34, D-40 |
| 5 | Backtest engine, perp realism (+ MF-4 `xs_factor`) | `step-05-backtest-engine-spec.md` (r3) | Step 1 (+ `lake_perp_mirror`), D-40 |
| 6 | Validation: CPCV, DSR, PBO, trial ledger, `/backtest` (+ MF-5) | `step-06-validation-cpcv-dsr-spec.md` (r2.2) | Steps 1, 2, 5, D-40 |
| 7 | AI firewall (three zones) + causal DSL (+ MF-7a) | `step-07-ai-firewall-dsl-spec.md` (r2.1) | Steps 1, 2, 5, 6, D-41 |
| 8 | AI discovery + dossiers (+ MF-7b) | `step-08-ai-discovery-dossiers-spec.md` (r2.1) | Steps 1, 2, 5, 6, 7, D-40, D-41 |
| 8A | Autonomous research agent (scheduled controller, Zone-1 inspections, rationed Zone-2 nominations, placebo, capped paid LLM spend) | `step-08a-research-agent-spec.md` (r1.3.1, validated) | Steps 1, 2, 5, 6, 7, 8, D-40, D-41, D-46 |
| 9 | Execution core + allocator, `api/execution/` (+ MF guard) | `step-09-execution-core-allocator-spec.md` (r2) | Steps 1, 5, (6), D-42 |
| 10 | NautilusTrader + Hyperliquid paper/testnet soak | `step-10-nautilus-hyperliquid-paper-spec.md` (r2) | Step 9, D-42 |
| 11 | Micro-live rollout, TCA, decay monitors | `step-11-live-rollout-tca-decay-spec.md` (r2.1) | Steps 9, 10, D-42 |
| 12 | `/portfolio` trade tracker: account archive by address, round trips, % PnL, NAV, journal, CSV import, EUR export (12A/12B); exec join (12C) | `step-12-portfolio-trade-tracking-spec.md` (r1.1.1, validated) | 12A/12B none; 12C Steps 9-11; D-47 approved |
| ops | Single Linux laptop production host (D-43, D-45 heartbeat) | `ops-linux-laptop-server-spec.md` (r2.2) | the laptop; amends D-42 and Step 11 |
| V (Direction Model, second version) | Readings calculated from j's own rules beside the confirmed ones, a 4-hour fast lane, seven market states as a description, three fair tests, a new instrument on Home | `step-V-direction-model-spec.md` (r3.1, final, approved 23-12-26; **no PLAN yet**) | D-52 approved. Block 1: j's go, Steps 1 and 5, Step Q's early part. Block 2: a second go, Steps 6, 7, 9, MF stage 1 |
| Q (UI craft, verification) | Every page shows its answer first, one page frame, the 91 flaws of the live audit; browser tests in CI, three made-up stories through all steps | `step-Q-ui-craft-and-verification-spec.md` (r3.1, final, approved 23-12-26; **no PLAN yet**) | D-51 approved. Early part: j's go only. The rest: Step 11, 12C and the laptop cutover |
| C (cleanup) | Retire what the upgrade left behind: dead code, unrelated files, long documents, the Windows deployment; then guards in CI | `step-C-repository-cleanup-spec.md` (r3.2, final; its PLAN and VALIDATE come later) | Step 11, 12C, Step Q; C6 and C7 also ops h8; D-50 approved |
| MF | Momentum factor, slices MF-0..MF-7 woven into Steps 1, 2, 5-9 | `momentum-factor_SPEC_14-12-26.md` (r1.2), sequencing in its section 14 | D-39, D-40, D-44 |

## 3. Where every file lives

**GitHub (source of truth).** Folder `process/research/specs/` on each of these 11 branches. All carry the same full set,
with `README.md` as the index:
`claude/quant-step1-specs`, `claude/quant-step2-catalog-spec`, `claude/quant-step5-backtest-spec`,
`claude/quant-step6-validation-spec`, `claude/quant-step7-ai-firewall-spec`, `claude/quant-step8-ai-discovery-spec`,
`claude/quant-step9-exec-core-spec`, `claude/quant-step10-nautilus-hl-spec`, `claude/quant-step11-live-tca-decay-spec`,
`claude/ops-linux-laptop-server-spec`, `claude/momentum-factor-spec`.
The folder holds everything listed in its `README.md`: the step specs, the governance draft, `narrative-sync_14-12-26.md`, the momentum spec, the owner's
momentum research (`momentum-factor-research-source_14-12-26.md`), the ops spec and this handover. One level up,
`process/research/quant-platform-roadmap.md` is the owner's roadmap.

**Other workstreams' handovers** are on branch `claude/handover-docs-14-12-26`, index `process/handovers/README_14-12-26.md`.

**Project files (old project, copies synced to GitHub on 14-12-26):**
- `quant-platform-step{1,2,5,6,7,8,9,10,11}_09-12-26/` : one spec each; step 1's folder also holds
  `governance-d39-d42-draft.md`, `narrative-sync_14-12-26.md` and this handover.
- `momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`; `ops-linux-laptop-server_10-12-26/ops-linux-laptop-server-spec.md`.
- The roadmap upload: `uploads/hearth/6b0b8f14-f18f-4757-aa3f-057fc3580b4f`, pushed 14-12-26 as
  `process/research/quant-platform-roadmap.md` on all 11 branches. Steps 3-4 must be specified from its section 4 and Phase 1.
- Momentum validator review r1.2 and the briefs `feedback1.md` to `feedback3.md` were uploads in the old project. They are
  history: what was taken from them is written out in the momentum spec's review log.

## 4. Decisions made, and what only j can do

Made (all 14-12-26): momentum Q2-Q9 all as recommended (Q2 A `/research/momentum`, Q3 A 4h grid, Q4 A funding columns,
Q5 A, Q6 A early capture, Q7 A Binance USD-M validation, Q8 B no blended score, Q9 A); **D-44 approved** (record in
`decisions.md` with the MF-2a PR). Ops Q1 = B (one Linux laptop runs P3 and P4*). Narrative class 4 items: "apply all
three" (S1-07, S1-08, S8-04; see `narrative-sync_14-12-26.md`).

Decided 21-12-26 (owner decisions brief, `briefs/big-upgrade-open-decisions_21-12-26.md` in the project files):
D-39, D-40, D-41, D-42, D-43, D-45 and D-48 approved, with syncs in their status lines (D-40: band-free statistics that
pass `no_verdict.py`, monitoring pages = every route except `/backtest`, `/research/*`, `/workbench`; D-41: provider
clause aligned with D-46). Steps renamed: governance = Step G, data reliability = Step R. Timing: MF-1a (archive-only
Hyperliquid capture) and Step 12A/12B (fill archive by public address) start now as small isolated PRs, because
Narrative P5 merged 20-12-26 (#316); Steps 3-4 specs are written now, before Step 2 PLAN.

**Decided 23-12-26 (Step Q, section (m)), all A:**

| # | Decision |
|---|---|
| Q-D1 | Pair Trading keeps its six tabs, in two groups: Coins, Pairs, Co-movement; and Conditions, Headlines, Coverage. The first tab, Screen until now, is called "Coins" |
| Q-D2 | The menu gets four groups with small headings; `/pairs` is called "Cointegration"; Workbench moves to Research |
| Q-D3 | Plots, menu and sliders are dark in Dusk |
| Q-D4 | The early part: browser tests before Step 3, and the bugs that show something wrong today |
| Q-D5 | j's outside agent reviews at four fixed moments, with a model of another family |
| Q-D7 | D-51 rules 1 to 6 and the place in the build order |
| Q-D8 | D-51 rule 7: no raise of Step 11's capital limit before the tests of `api/execution/` have been measured |

There is no Q-D6; it was withdrawn.

**Decided 23-12-26 (Step V, section (q)), all A, with all six defaults:**

| # | Decision |
|---|---|
| V-Q1 | The site may calculate readings beside the confirmed ones: on Home, in research, in the dry run, on testnet and in the shadow. Real money follows confirmed readings only (D-52) |
| V-Q2 | A market state is a description, with a table per strategy. A brake only for a strategy with which it passed its test, and never to raise exposure |
| V-Q3a, V-Q3b | No leverage above 1x, no altcoins, no share broker now. US shares only as a description per state |
| V-Q4 | Option prices are stored right after the go, once the terms line and the probe from the PC are done |
| V-Q5 | The engraved instrument |
| V-Q6 | Two blocks: the core first, the tests after a second go |

**What only j can do (complete list, 22-12-26; Steps Q and V added 23-12-26).** Nothing here holds back the start: R1 needs only j's go.

| Action | Needed for | Holds back |
|---|---|---|
| Say "go" for the build | R1, then each step's PLAN and EXECUTE | that step |
| Run the DuckDB extension install once on the PC (ducklake, sqlite, parquet) | Step 1 going live (not its build) | the lake on the PC |
| Free FRED key (terms line and the notice on every page approved 25-12-26) | Step 1's FRED history dataset | that one dataset |
| Read the CoinGecko, Gate and Coinbase terms, and those of the open interest venues that pass probe S9 (Bitget, Bitfinex, WhiteBIT, Gate); one card for all of them, after the probe (Step O A13b) | O-2 | hourly prices for the few coins those venues serve (they keep a daily price), and open interest for the coins that no other venue has |
| Buy the laptop, NVMe drive and router mini-UPS with cable; router and Tailscale settings; heartbeat accounts | ops cutover | 8A, R4b, R5, O-4, Step 11 |
| Create the signing key and approve the rule set | Step 9 dry-run | running it, not building it |
| Hyperliquid testnet deposit and test keys | Step 10 | the test soak, not the build |
| Anthropic key and spend limit (5 USD a month) | Step 8A | nothing if left out: 8A has a Groq-only mode |
| GitHub token for draft repair PRs | R4b | R4b |
| Mainnet sub-account, keys, leverage, and a signature per tranche | Step 11 | Step 11 |
| Check Gemini's free limits and EEA terms | Step R reserve | nothing: it stays off |
| Hyperliquid address, CSV venues | Step 12 | nothing until j trades again |
| Look at the before and after pictures (six sets), and say yes to three short runs on the laptop | Step Q, phases Q-2 to Q-5 | the page group in question |
| Have the outside agent review at the four fixed moments; read the final list of small defects | Step Q | its close |
| Sign the measured strength of the order program's tests | Step 11, before each raise of the capital limit | that raise |
| Say yes to the terms line of `eapi.binance.com` (done 25-12-26: private research only, no live order input) | V-0a | that one capture |
| Set the limits of the fast lane and choose inputs in the editor | Using V-1 and V-2 | only that lane; it shows "Not set up" until then |
| Look at the preview of the instrument | V-2 | its merge |
| Lock the map of the states, and give the second go (after 60 days of live history) | Step V block 2 | block 2 only |
| Approve the deletion list | Step C, end of phase C0 | every removal after it |

## 5. First actions once building starts (only after j's go)

1. Step R phase R1: EXECUTE its PLAN, corrected and checked by a fresh session 24-12-26 (D-53, `Gate: PASS`); it waits for PR 360 and j's go (project file `plans/step-r-r1-audit_PLAN_22-12-26.md`;
   source: branch `claude/project-thread-qzpjxr`, `process/features/data-reliability/active/step-r-r1-audit_22-12-26/`; not on
   main). R1's PR updates `current-state.md` and `MASTER-PLAN.md`, which Wave 0 of Step C made short, and keeps them
   within the D-12 limits (8,000 and 19,000 bytes).
2. After j approves it: Step 1 PLAN (with addendum A3 = MF-1b and the remaining MF-0 checks as step zero), written against main after R1.
3. Beside Step 1: R2, R3, O-0 and MF-2a, each as its own small PR.
4. After j approves it: the PLAN of Step Q's early part. It may also come first; it waits for nothing but j's go, and must be merged before Step 3.
5. After j approves it: the PLAN of V-0a (option prices). It needs no lake and no laptop, only its terms line and a probe from the PC (both done 25-12-26). Every month without it is lost.

## 6. Dependencies on other work

- **Narrative slice B** merged (PR #294, `1c6bb9fd`). Its 12-item recheck of the quant specs is **done and pushed**
  (commit "docs(specs): slice B recheck against merged 1c6bb9fd", 14-12-26 13:11 UTC, on all 11 branches). The patch
  `narrative-zero-cost-pipeline_08-12-26/quant-specs-sliceB-recheck_14-12-26.patch` is now history; do not re-apply it.
  Results: `narrative-sync_14-12-26.md`, section "Slice B merged".
- **Narrative and Pair Trading are merged.** The recheck of every spec against main `40987387` is done (22-12-26): the
  8 class-2 tags (S1-01, S1-10, S2-01, S2-04, S5-01, S5-03, S9-01, S9-02) are closed, and each spec ends with a
  "Post-merge sync log (22-12-26)".
- Narrative PRs #343 and #344 are merged (main `6e68b9db`). They only change collectors; the night voices task is hourly
  now, and Monid calls carry `maxCost: 0`.
- **Database openers.** `test_p0_guards.py` pins 7 SQLite and 2 DuckDB openers since PR #339. Still to come, in build order:

  | Step | SQLite | DuckDB | Module |
  |---|---|---|---|
  | R (R1 to R5) | 0 | 0 | uses `supervisor_store.py` |
  | 1 | +2 | +1 | `experiments_queue.py`, `catalog_store.py` |
  | O-1 | +1 | 0 | `api/data/attention/llm_buckets.py` |
  | 9 | +1 | 0 | `api/execution/ledger.py` |
  | 2 to 8, 8A, 10, 11, 12, V | 0 | 0 | 12A's `api/data/portfolio/store.py` is already counted |

  Every PR takes the count on main at that moment and adds its own; the order of merging does not matter.
- **`llm_client.py` is edited three times, in this order:** O-1 (shared ledger, importer list), R4a (Gemini host), 8A (Anthropic).
  Step 8 only calls it.
- `sources.json` still lists the `hyperliquid-perp`, `binance-usdm` and `bybit-linear` bars as pending. That governs what
  Pair Trading shows. Research capture is approved by D-39 and momentum Q6 and Q7, so no step waits for it.
- When main moves before a step's PLAN, that PLAN re-reads the files it touches; the specs are not re-synced each time.

- **Gaps between steps, closed 23-12-26** (found while Step Q was written): the encrypted CoinGecko store on Linux (ops e4), a Step 6 report as proof
  without a dossier (Step 9 "Rule set", Step 11 b5), and shadow fills on `/portfolio` (Step 12 (j)). None changes a scope or needs a decision from j.

## 7. Standing rules from j

- **Sync rule:** any change that matters for the quant upgrade (any step, G, R, O, 1-12, V, Q, C, ops, the momentum factor) updates the affected step specs,
  the governance draft and the step order together, in the same piece of work, then pushes the updated documents to
  **every** branch in section 3 (`process/research/specs/`, plus the README index). Other threads (momentum, Pair
  Trading, ops, narrative) edit the same files: re-read the branch before writing, check all 11 branches share one
  specs tree, merge by hand and never overwrite their edits.
- Naming: `collected_at`, `backfilled`, `method`; never `first_seen`.
- $0 budget: no paid APIs, no live provider calls from tests, no secrets anywhere.
- Never push to `main`, never force-push; docs go on `claude/...` branches; merges only by PR with evidenced gates.
  CLAUDE.md or AGENTS.md changes need j's diff check.
- Never touch j's live checkout `C:\Users\jamir\Documents\my_site`. Read-only probes go through Remote Control from TEMP.
- **Retirement ledger** (j, 22-12-26, C-Q4): from the first build on, every PR that adds something temporary adds one row to
  `process/context/retirement-ledger.md`, with a condition for its removal that one can check. The first PR that needs it creates
  the file, with the columns and starting rows of Step C section (d).
- **Removal** (D-50): nothing is removed without the four proofs and j's approved list. Step C section (b) lists what is never removed.
- **New pages** (j, 23-12-26, D-51 rule 1): a step that adds a page writes down its question, its main surface and a budget file for it, in its PLAN. The questions of
  the pages planned so far are in Step Q section (b); each step's spec names its own.
- **"Calculated" and "confirmed" are never the same word** (D-52). A reading that the site works out is "calculated", everywhere: page, API, file, log and spec. Only j confirms.
- **No strategy return on real prices, nor one per state, before Step V's campaigns run** (Step V section (g)). Looking early spoils them. Made-up prices and counts are fine.
- **The site's private address stays out of files.** Write `<private-address>`.
- Keep token use low: short replies, few subagents.

**Sections 8 to 11 are history.** What they call a draft, proposed or open is closed: D-46, D-47 and D-48 are approved, the probe from the PC and the narrative sign-off are done, and
Steps 3 and 4 are validated (r1.2). Sections 0 to 7 say how things stand now.

## 8. Addendum 15-12-26: Step 8A research agent

j uploaded the research "Autonomous Quant AI Agent Design" (15-12-26) and asked for a deep spec on top of Steps 7-8.
Result: `step-08a-research-agent-spec.md` r1.1 (draft, independent review applied) and draft **D-46** in the
governance draft. Owner direction 15-12-26: paid LLM use is allowed for research only, "as cheap as possible, the only
thing I will pay for besides the server laptop, don't overdo it" (default cap 5 USD a month). Open owner items: D-46,
the caps, strategist model, nomination rate (spec "Open questions"). Found while checking main: narrative P0's
`test_p0_guards.py` pins `SQLITE_CONNECT_ALLOWLIST` at 6 and `DUCKDB_CONNECT_ALLOWLIST` at 2; Steps 1, 6, 9 and 10
add openers (corrected 22-12-26: Steps 1, 9, O-1 and 12A; table in section 6).

16-12-26: j reviewed r1.1 (verdict PASS WITH PATCHES: 3 CRITICAL, 4 HIGH, 1 MEDIUM). r1.2 applies them (see the spec's
review log for what was taken as written, changed, or not taken, and why). Defaults now: 2 cycles a day, 1 proposal,
1 inspection, budgets paced over 26 weeks, worst case 4.34 USD a month under the 5 USD cap. The ops umask defect
(API + worker on `state/research/`) exists without 8A and is noted in the ops spec. Open owner item: approve D-46.

18-12-26: j sent an audit of r1.2 (PDF; verdict: D-46 conditionally approvable, spec on hold until r1.3). r1.3
applies what held after checking it; the spec's review log lists what was not taken and why (the Groq limit-cut claim
is not on the live page, `reasoning_format` is unsupported on gpt-oss-120b, `agent_spend.json` is already `0644` on
main). j approved D-46 as drafted 18-12-26 (5 USD cap, 2 cycles a day; Groq Developer Plan not adopted). Next for 8A: PLAN
and builder brief only when j asks, after Step 8 merges.

## 9. Addendum 18-12-26: Step 12 `/portfolio` trade tracker

j uploaded "Justowling Trade Tracking Cockpit" (18-12-26) and asked to spec it into the quant upgrade ("the best way to
track all my trades, %pnl, etc in a clean/smooth UI"). Result: `step-12-portfolio-trade-tracking-spec.md` r1 and draft
**D-47**. Main change from the upload: the source is the owner's own Hyperliquid account read by public address (no
key), so every trade is tracked now, not only future exec trades; the exec ledger only annotates exec trades later
(12C). 12A/12B depend on no other step and should start early, because Hyperliquid serves only the latest 10,000
fills and 5,000 candles per interval. j chose Hyperliquid + CSV import (card 18-12-26). 19-12-26: j reviewed r1 (PASS WITH PATCHES) and approved D-47;
r1.1 applies the review (whole-account equity with backward anchoring, perps-only checks + spot lots, ledger key fix,
bucket/paging fixes, rollup, UI replay contract, 12C payload/idempotency). Not taken, with reasons in the spec's review
log: RFC 8785 (house canonical JSON kept), ops Bind paths (mysite-api already has ReadWritePaths=/var/lib/my_site).
No open owner item; PLAN only when j asks.

## 10. Addendum 19-21-12-26: Step R (data reliability) and validations

j asked (19-12-26) why feeds look switched off and for a self-healing data layer with an unsupervised repair agent on a
Groq key, at 0 USD. Gemini Deep Research → `step-R-data-reliability-layer-spec.md` r1, owner audit (PASS WITH MAJOR
PATCHES) → r2, spikes + inline validation → r3 (Gate PASS), decision renumbered D-48 (D-47 is Step 12) → r3.1. Owner
answers Q1-Q4 are in the spec (j). Local model dropped by j. Open at that time, closed since: D-48, the S1 reachability probe on the PC (the cloud
container cannot reach providers; Bybit is limiting EEA access), narrative sign-off for the Gemini host, the names: governance is "Step G", data reliability "Step R" (owner, 21-12-26). 21-12-26: Step 8A (r1.3.1) and Step 12 (r1.1.1) validated against `main`
5f330572, both PASS (`validation-step08a-step12_21-12-26.md`). One-text list of every open decision for j:
project file `briefs/big-upgrade-open-decisions_21-12-26.md`.

## 11. Addendum 21-12-26: Steps 3-4 specs written

Written after Narrative P5 (#316) and Pair Trading (#331) merged and before Step 2 PLAN (owner decision 11). Both are
r1 DRAFT, not yet validated. They lock Step 2's catalog contract as **addendum S34** in the Step 2 spec (R1-R9: `scope`
field defaulting to monitoring, `MONITORING_OPS` with band-free aliases `standardized` and `share_below`, `ids` lookup,
`native_step_ms`, error codes, narrative and pair-trading inventory rows). Governance D-40's two `[ROADMAP CHECK]`
markers (`/workbench` scope, Quant Mode subset) are resolved by them. Validated the same day (one lean pass: 3 HIGH, 7 MEDIUM, all fixed; r1.1). Owner decisions S34-Q1..Q5 taken 22-12-26:
all A as recommended (brief `briefs/steps-3-4-open-decisions_21-12-26.md`); specs r1.2. Then Step 2 PLAN takes S34.

## 12. Addendum 22-12-26: step plan final

j (22-12-26): no building yet; first make the whole step plan ready, with no open questions or decisions. Done in one lean
pass: all specs rechecked against main `40987387`, the open tags closed, the last approach choices settled (ops d2, d3,
d5, d7, g2), Step 8's Groq numbers brought in line with the approved split (18 calls and 63K tokens a day, 2,500
completion tokens), Step O placed in the order, and one owner list written (section 4). Sections 0, 2, 4, 5 and 6 were
rewritten; sections 8 to 11 are history. D-49 (Step O's rules) approved by j the same day: no decision is open.
The Groq key is in place and the model checks ran the same afternoon (Step O r2.3 A16): all three Groq models gave valid
strict JSON at 100 requests a day and 8K tokens a minute; Gemma 4 failed, so Qwen stays Step O's primary model.

## 13. Addendum 22-12-26: the owner's audit

j had an agent audit the full spec set against main `6e68b9db`. Every finding was checked against the code and the specs.
Each changed spec ends with "Audit fixes (22-12-26)".

| Finding | Verdict | Where fixed |
|---|---|---|
| Step 4 `PUT` refused by CORS | Real | Step 4: now `POST /api/workspaces/{id}` |
| `api/operator/`, `api/research_agent/` outside wheel list and guard scans | Real | Step O audit amendments, Step 8A (m) |
| `llm_buckets.sqlite3` opener not in the pinned list | Real | Step O audit amendments; table in section 6 |
| Opener counts for Steps 6 and 10 | Real | Steps 6, 10; section 6 |
| Two writers to `llm_onboarding_store.py` | Real | Step O audit amendments: the bot stays the only writer |
| `/system/operator` freshness strip, route inventory, router class | Real | Step O audit amendments |
| `run-discover-propose.ps1` against the key guard | Real | Step 8 |
| `step_o_spikes.py` against the provider-host guard | Already covered | The exemption and its test are on Step O's branch, in the same change as the script |
| Step R, Step O and ops units | Real | Ops section (k), Step R d5 and (g) |
| Step 11 data root | Real | Step 11 (a) |
| Queue path | Real | Step 1; also Step 2's `job_blobs/` |
| `llm_client.py` edited by four steps | Partly | The split was approved; order, bucket and importer list are now explicit |
| Step 8 gate S8-G2 | Real | Step 8 |
| `g` keys, rail height | Real, small | Step 4. The rail already scrolls |
| Step 12 "no second chart library" | Wording | Step 12: `/portfolio` only |
| PR #344 called open | Real | Section 6, ops a2, Step O audit amendments |
| R1 PLAN not findable | Real | Section 5; in the zip |
| `current-state.md` behind | Real | Done by Wave 0 of Step C (PR #346) |
| S4, S9, owner actions | Already covered | Section 4, Step O r2.3 A16 |
| PR #339 timing | Closed | Merged 22-12-26; the opener count on main is now 7 (section 6) |
| Hyperliquid address, CSV formats | Already decided | Not needed until j trades again |
| Anthropic model ids, stacked discounts | Partly | `[PLAN VERIFY]` in Step 8A; the 5 USD cap does not move |
| Gemma retry | Already covered | Step O r2.3 A16: Qwen is primary; a retry is optional |

Found while checking: a package named `api/operator/` hides Python's own `operator` module when Python starts in `api/`,
and then nothing imports. It is renamed `api/site_operator/`.

### Second audit (same day, on the r3 set)

The same agent confirmed the first round and found two errors in the R1 PLAN and six groups of smaller ones. All were real.

| Finding | Where fixed |
|---|---|
| R1 PLAN stores sub-sources in a column that does not exist | R1 PLAN: new additive table `dataset_subsources` |
| R1 PLAN misses `run_onchain_growth` (`supervisor_adapters.py:607`) | R1 PLAN, Step R F5 |
| Python cannot set persistent WAL | Step 8A (i), ops |
| AGENT guard says one bind, the unit has two | Step 8A (i) |
| `backups/` and `workspaces/` missing in ops c4 | Ops c4 |
| Repair test output, writer of `repair_episodes`, proposer as root | Ops (k), Step R d5 |
| Step 4 chord test and `DELETE` | Step 4 |
| Old guard file on Step O's branch; Step 11 a3 columns | Step O A22, Step 11 a3 |

Found in the last pass over the set: on the laptop the API could not write its watchlist, equities, layout and marker files; the
research worker could not see `research/`, where its results go; it could not write into job folders made by the API; and the
publisher had no way to return a PR number. All are fixed in ops c4, d2 and (k), and Step 2.

## 14. Addendum 22-12-26: Step C and D-50

j approved all five open questions of Step C on 22-12-26 (18:06 UTC): D-50, one instruction file, the retirement ledger, the three
GitHub settings and Wave 0. This is not a go for R1 or for any other build.

- **New:** `step-C-repository-cleanup-spec.md`, D-50 in the governance draft, row 11 in section 2 (row 12 since 23-12-26), two rules in section 7.
- **One instruction file:** Step C phase C4 makes `AGENTS.md` the full file and `CLAUDE.md` a pointer to it. Until then both stay as they are.
- **Backup gap found by Step C:** the weekly set in ops g2 left out the lake's Parquet files, `archive/` and `cache/attention/`. Fixed.
- **Next.js update** (PR #345) is merged: main is `87df5dd6`. It changes only `web/` and one deploy shape test, so the checks against `6e68b9db` still hold for
  the backend. Steps 3 and 4 read `web/package.json` again in their PLAN.

### What changed on main the same evening (87df5dd6 to 4c576136)

| PR | What | Effect on the specs |
|---|---|---|
| #339 | Step 12A archive: dataset `portfolio_hl`, `api/data/portfolio/` | SQLite pin 6 to 7. Texts that called it parked are corrected (sections 0 and 6, Step 12, Step C, R1 PLAN) |
| #346, #348 | Wave 0 of Step C; an extra code scanning workflow removed | Section 2 |
| #347 | Python security updates, with `override-dependencies` in `api/pyproject.toml` | Step C ledger row T26. A step that adds packages (Step 1, R1, Step 10) keeps the override |
| #349 | `GET /api/screener/{symbol}/chart` refuses an impossible coin name (422) | None |
| #351, #353 | Small fixes from GitHub's code scanning | None |

PRs #350 and #352 (more code scanning fixes) were open at that moment. They were replaced by #356 (section 15).

## 15. Addendum 23-12-26: Step Q and D-51

j approved Step Q as final on 23-12-26, with A on all seven questions and D-51 with all seven rules. **No PLAN and no build follows from it without j's go.**

- **New:** `step-Q-ui-craft-and-verification-spec.md` (r3.1), D-51 in the governance draft, row 11 and the early row in section 2, the answers in section 4, one rule in
  section 7. Its evidence (scripts, raw numbers, pictures) is in the project files and in the zip from revision 7 on, not on the branches.
- **Changed because of it** (Step Q section (k)): Steps 3, 4, 6, 8, 10, 11, 12, R, C, the ops spec, the momentum spec and the Step O amendments (A24). In each spec the
  rows "Step Q (approved 23-12-26)" say what; in Step C the text itself is changed (r3.2).
- **The one safety point:** the filter that keeps trading keys out of the logs moves to the whole output of the order program, and may neither end nor block it
  (Step 10 (b) and E6, Step 11 a2, b2 and L6).
- **Pair Trading and Timeline.** Their specs live on `main` under `process/features/pair-trading/active/`, not in this folder. Decided (Q-D1): the first tab is called
  "Coins", and the six tabs stand in two groups. This line is the record until the PR of Step Q that builds it, which also changes the text on `main`, so that spec and site
  change together. The other rows of "Approved places that would change" (Step Q section (c)) wait for j's yes at a preview.

### What changed on main (4c576136 to f6bd9a94)

| PR | What | Effect on the specs |
|---|---|---|
| #354 | Reddit runs before TikTok in `deploy/run-attention-voices.ps1`, waits up to 120 s for a free Monid slot and makes 84 calls a night; news feeds page back to the start of the day | The laptop unit `mysite-attention-voices` copies order and schedule from `main` at its PLAN, as the ops spec says. Step O still has no Monid room |
| #355 | An unknown narrative on the Timeline answers 422 and not 500; the access log no longer writes an error block per request; the D-33 browser test runs again, and CI fails when a page is missing from `route-inventory.ts` | Step 4 S4-G7 means the file as it is now. Step Q E-1 point 1 is done |
| #356 | `cache.safe_cache_path()` refuses names that leave the cache folder; four DuckDB reads pass the path as a parameter; one helper for inline scripts. Replaces #350 and #352 | A PLAN that cites a line of `api/data/cache.py` reads it again; new store code uses the helper for paths under the cache folder |

## 16. Addendum 23-12-26: Step V and D-52

j approved Step V as final (r3.1) on 23-12-26, with A on every question, all defaults and D-52. **No PLAN and no build follows from it without j's go,** and its second
block needs a go of its own.

- **New:** `step-V-direction-model-spec.md` (r3.1), D-52 in the governance draft (it amends D-34, and D-2 for the direction area of `/` only), the phases in section 2, the
  answers and actions in section 4, three rules in section 7. Its evidence, reviews, sketches and worked examples in code are in the zip from revision 8 on, not on the branches.
- **Changed because of it** (Step V section (m)): Steps 1, 2, 4, 5, 6, 7, 8, 8A, 9, 10, 11, Q, R, the ops spec and the momentum spec. In each of them "Step V (approved 23-12-26)"
  says what. Step C only names the option archive among the things that are never removed.
- **Two things the wiring had to settle.** V-1 comes after Step 5, so it moves Step 5's rule for "accept" to its own file, and Step 5 imports it from there. V-5 may come before
  the PR that builds Step 11's decision feed; then V-5 delivers the block as a function, and that PR adds it to the feed.
- **The AI search gets nothing from Step V:** no state, no table per state and no result of campaign T, because that campaign reads days which Step 7 seals.
- **The site's private address** stood in the ops spec. It is masked there now, and in every file of the zip from revision 8 on.

## 17. Addendum 23-12-26: every spec checked against all the others

j asked for one check of the whole set, step by step, for mistakes, contradictions, duplicates and old references. Every document was read in full and compared with the others, with this
handover and with main `f6bd9a94`. All 53 versions of this folder were also searched for text that had fallen out by accident. **No decision, scope or order changed, and nothing new is open for j.**
No PLAN and no build follows from it.

**Mistakes that would have hurt a PLAN**

| Where | What was wrong | Now |
|---|---|---|
| Step 8A (c) | Four rules (how inspections count, their caps, the short summaries a model sees, never a sealed day) had fallen out between r1.2 and r1.3 | Back in the text, with today's limit of 2,500 completion tokens |
| Steps 1, 2 | The id grammar did not know `8h`, so the 8-hour funding series of addendum A3 would have been refused | `8h` in both |
| Steps 10, 11, D-42 | "Two agent wallets" beside "one, not two" | One, until a later version of the exchange library can use a second |
| Step 10 | Its phase 1 report asked for nine passed drills, while drill D7 cannot run on the installed version: it could never pass | D7 is recorded as not applicable, the other eight pass |
| Step 10 on the laptop | It reads site data through a part that Step 11 builds later | The first PR that runs Step 10 (or V-5) on the laptop builds that part |
| Step 11 a1 | Described a second machine for the order program | The one laptop (Ops Q1 = B); the units stay separated |
| Ops c4, e1 | Two rows allowed only tranche `P3` on the laptop | `P3` and `P4*` |
| Momentum 8.4, AC-MF-24, AC-MF-4 | Another decision time and flag than 5.1, and 60 seconds missing | As in 5.1 and 4.2 |
| Step R | R4a named beside Step 1, before the shared ledger it needs; Gemini starting at 20 requests a day, while j has it switched off | After O-1; off until j has read the limits |
| Steps 5, 7 | Polars and a registry of transforms claimed by two steps; the calendar table missed the momentum funding series; `panel_dag` missing in the file list | Step 2 owns both; added |
| Steps 6, V | One field under two names; a job status of Step 2 missing | `carried_looks`; `pending_input` stays |
| Section 4 | The terms of the open interest venues were missing among the owner's actions | Added, on the same card |

**Words that lagged behind the decisions.** D-39 to D-48 were still called draft or proposed in the governance file and in Steps 1, 2, 5 to 9, 11, R, ops and the momentum spec, as were
the addenda A3, MF-3 to MF-7b and S34. The Groq ledger is Step O's `llm_buckets.sqlite3` everywhere, the split is that of Step O r2.3 A6, and the pin on SQLite openers is 7 on main. Wave 0 of Step C and
the changes that Step Q asked of Steps 10 and 11 are marked as done. Step Q's list of pages has `/research/direction`. The Step 8A settings table names six settings that stood in the text only.

Each changed spec has a row "Consistency check (23-12-26)" in its table "Audit fixes"; Steps 5, 7, V, Q and C, which have no such table, are listed here only.

## 18. Addendum 24-12-26: deep check before the start

j asked for one more deep check of everything the upgrade depends on. A session that wrote none of the specs read them all again, checked them against main `740ef160`, built the R1 PLAN as a
throwaway copy, replayed it over the prices stored on the PC, and tried DuckLake and the package lock. **The order, the scope and the decisions stand. Nothing new is open for j.** The findings with
their evidence are in the project file `briefs/deep-check-corrections_24-12-26.md` (parts A to F) and `briefs/r1-plan-check-findings_24-12-26.md`; both are in the zip from revision 10 on.

| Where | What changed |
|---|---|
| R1 PLAN | Corrected, and its check by a fresh session passed. The first version would have refused nearly every price update, because the newest bar is always still forming |
| Step R (r3.6) | b1, b3, b4, b5 and row R1 follow the PLAN: a bad row is refused alone, a feed whose newest values are bad does not stay green |
| **Step 1, W3 (a rule)** | A cut-off answer or a refused row no longer counts as "withdrawn by the provider". The lake never deletes, so false withdrawals would stay for good |
| **Step 6, `SR₀` (a rule)** | The hurdle for luck was too low: 9 to 17 % of worthless campaigns passed it, now 1 to 3 %. The gate as a whole also asks for a low PBO |
| Steps 1, 2, 6, 8 | Spikes answered; `narwhals` may change in the lock; scikit-learn comes along with `purgedcv`, in the worker only; the catalog's builders need the "cache only" switch |
| Steps 7, 8A, V, momentum, Step 5 | Numbers and wording that did not fit their own formula or map; the field `measure`, without which trial M3 could not be written down |
| Step 9 | A note for its PLAN: count how often each proposed required feed would have closed everything, before j signs the list |
| Section 2, row 8 | The laptop is recommended before Step 6, because the PC is short of memory |

**Second pair of eyes.** The thread that owns this set tested the points again before writing them in. All held. Four were made more exact:

- **Step 1, moving window (new).** FRED shows only the last three years of `BAMLH0A0HYM2` and ten of `SP500`. By the old W3 each day would have withdrawn the oldest stored day, although Step V keeps
  these series on purpose. Days before the first day of an answer are never withdrawn. The limit for a cut-off answer also holds for the names of the Hyperliquid universe (b4).
- **Step 6, tests.** H6 contradicted the new rule (one group of trials gave a hurdle of 0). The limits of H1 have room for chance: 8 % and 75 % instead of 5 % and 80 %. H1 and H1b make their returns themselves, because 600 campaigns through the engine would take many hours; one small
  campaign of each kind goes through the whole chain (project file `briefs/step-6-h1-text_24-12-26.md`).
- **Step 7.** Its Zone 2 report named Step 6's hurdle; it now says which part of it holds there.
- **Step 2.** `build_etf_flows` needs an `EtfFlowsResult`; `read_cached()` gives only the table.
