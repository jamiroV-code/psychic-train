# my_site: full project handover (written 18-12-26, refreshed 19-12-26 08:00 Brussels)

Read this first in the new place. It states where every workstream stands, what is left to do, and where every file lives. Facts were checked against GitHub on 19-12-26 ~08:00 Brussels (main = `2133073f`, PR #314 merged; open PRs: #316, #317).

## 0. Start here

- Repository: `jamiroV-code/psychic-train` (public). This file is on branch `claude/project-thread-tz4t6a`, folder `process/handover_18-12-26/`. That folder also holds every planning/review file that existed only in the old project folder (see section 6). Nothing in it is on `main`; it is not a PR (owner rule: no PRs unless asked).
- Repo instructions: `CLAUDE.md` / `AGENTS.md` (RIPER-5 harness). Router: `process/context/all-context.md`.
- **Warning: `process/MASTER-PLAN.md` and `process/context/current-state.md` are stale** for this work (no rows for Pair Trading UI upgrade bundles, narrative P0-P5, quant specs). The truth is in the feature folders, PR reports and this file. Updating them is an open task (section 5).
- Three workstreams, one planner thread each: **Pair Trading** (section 2), **Narrative** (section 3), **Quant specs** (section 4). Plus small ops items (section 5).

## 1. Owner standing rules (j, Brussels time)

1. **Merges are j's.** Agents never merge, never push to `main`, never force-push. No new PRs and no GitHub comments unless j asks. Planner threads may push small fixes onto an open builder PR branch.
2. **"Ready to merge" only when**: the full api suite and full web suite (vitest, tsc, island build) have run on the exact head, and all 3 CI checks are green on that head: `api — pytest (1/2)`, `api — pytest (2/2)`, `web — vitest, tsc, island build`. A flaky test is fixed, never re-run away. (j 18-12-26: "too many errors when merging, make sure no more faults".)
3. **Never touch the live PC checkout.** Only `scripts/pc-sync/sync-main.ps1` updates it. No headless browser or heavy jobs on the PC. Agent work happens in worktrees.
4. **Two builders**, both run by j on the Windows PC: one for Narrative, one for Pair Trading. Each planner thread briefs only its own builder, only with its own section's work. Ops/general jobs go elsewhere.
5. **Builder briefs** (PLAN + REF envelope, REF max 8,000 bytes): combine work into few large bundles (one branch, one PR); after each step run only the touched tests; full suites once before the PR; CI is the backstop; pytest with `--tb=short --no-header -rfE 2>&1 | tail -n 60`; parametrize ids deterministic (no uuid4/random, xdist); tests that involve timers wait past the named constant, never 0 ms.
6. **Tokens and money**: j is token-cost sensitive. Keep work lean, short replies, no subagents or PVL loops unless asked. Budget: $0 except the server laptop and a paid research LLM for the quant agent, as cheap as possible (cap 5 USD/month).
7. **Design calls**: j delegates ("you decide"). Bar = most information from the data, highest quality, not the minimum. The site rule stays "data, not verdicts" (no "alpha", "signal", "buy" etc. on pages).
8. **Owner review files**: j often uploads an external review (e.g. `feedbackN.md`). Treat it as approval plus patches: check every point on `main`, take what holds, say what was not taken and why.
9. Verify every fact against `main` before writing it into a spec or brief. Re-read spec files before every write.

## 2. Pair Trading (Timetable v2 + section UI upgrade)

**Done and merged**: PT-UI-1 #295, fixes #296, Timetable Slice 2 #298, PT-UI-2a #299, 2b1 #302, 2b2 #305, 2c1 #307, Bundle B #309, Bundle C #313, data tracks #315 (merge `60bdd4b`, 18-12).

**Now: Bundle D = [PR #317](https://github.com/jamiroV-code/psychic-train/pull/317)**, branch `claude/bundle-d`, head `45188f35`, **no longer a draft, all 3 CI checks green on that head**. It is the final bundle: after it every acceptance row of both specs is built. Owner accepted D-D-1..6 on 18-12.
- The builder finished all 4 parts overnight (18-19 Dec), including Part 4 (axe, 375 px, a11y spec, mutation run, perf record, step 17 gates), fixed the earlier red CI, ran its own reviewer agent ("no findings" on `567aff79`) and fixed what it found. Report: `bundle-D_REPORT_18-12-26.md` on the branch.
- **Not done yet: the planner's independent review.** The Pair Trading planner thread has not reviewed it. Owner rule: before "ready to merge", run the full api + web suites in a cloud worktree, diff against the PLAN "Untouched" list (note commit `db090e96` restored data-tracks files the PLAN commit had reverted; check nothing else from main was reverted), read the runners/routes, and confirm all 3 CI checks green on the final head.
- Known from the report: 3 perf budgets missed, with causes outside this bundle's allowed files (follow-ups below); full E2E on the PC had page-load wait failures that pass alone (low memory, ~1 GB free); `pair-trading-timeline.spec.ts:68` is a seed-clock flake (same class as baseline headlines:68/82).
- **Next steps**: (1) independent review of #317 (first job of the new PT planner thread). (2) j merges. (3) After sync, restart `mysite-api` (j allows a Remote Control session for this when asked).
- Spec and plan files: `process/features/pair-trading/active/pair-trading-ui-upgrade_12-12-26/` (SPEC rev 2.3, `bundle-D_PLAN/REF/REPORT_18-12-26.md` on the PR branch) and `.../pair-trading-timetable-v2_10-12-26/` (SPEC rev 2.1 frozen).

**Left after Bundle D (small, do not forget)**:
- Bundle D follow-ups (report): both-legs double ring on leg rows (Timetable spec 3.5, not folded in); perf: cache or batch `sources.status_rows` per request (context tile warm), vectorise USD tail/conversion in `bar_store`/`usd_conversion` (footprints cold), a short-lived fingerprint cache needs an owner decision (it trades away the never-stale rule); lanes re-measure their band only on scroll/resize; if CI E2E shows hydration waits, add a hydration-ready wait to the shared E2E helpers.
- Owner checks still open: D-9 (site-wide `ChartStatus` shows Brussels time with zone label, UI-60: j confirms on screen); Timetable Slice 2 Step 13 render check of L1/L1b on the data copy (owner preview; see `slice-2-context_REPORT_14-12-26.md` line ~126); `share-above-average` cold read (same report).
- Data tracks (#315): 14 approved B03 rows are placeholders not yet researched; CRO vote follow-up.
- Close-out: UPDATE PROCESS for the PT programs (reports, archive the active folders with j's go, MASTER-PLAN row P15 says "next program: Pair Trading UI upgrade").
- Handoff rules still binding: PT-UI-4 lists "Pair page applies tl_asof"; no second `tl_asof` writer.
- E2E in the cloud: `COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 PAIR_TRADING_COLLECTOR=0 UV_FROZEN=1 PLAYWRIGHT_CHROMIUM_PATH=/opt/pw-browsers/chromium pnpm test:e2e -- --trace off` (~13 min). Known baseline failures are listed in the Bundle D PLAN "Checks at the end"; compare with `main` before blaming a PR.

## 3. Narrative (zero-cost pipeline P0-P5)

**Done and merged**: P0 #297, P1a #300, P1b #303 (+ fixes #306), P1c #310, P1c terms #311, P2 keyed sources #312, P3+P4 #314 (merge `2133073f`, 18-12). Full-year perp OI backfill **finished** 18-12 (~10:30 Brussels): 66 coins, 4,091 days written, 467 404s cached, exit 0. Nothing left there.

**Now: P5 = [PR #316](https://github.com/jamiroV-code/psychic-train/pull/316)**, branch `claude/narrative-p5`, head `40f22d19`. **Not mergeable yet; as of 19-12 08:00 Brussels the builder has not pushed the fixes.** It is the last narrative brief: after it the program is complete in code.
- Review file (the builder's fix brief): `process/handover_18-12-26/project-files/narrative-p5_18-12-26/pr316-review_18-12-26.md`. B-1 blocker: the 24 calibration grid cells all score the same (k only scales; Spearman invariant), so each Sunday run would log 24 copies of one trial and permanently inflate M; fix = re-score each cell through the discovery engine with the cell's settings. S-1: half-written last line of the trial register stays broken. S-2: Telegram note held in quiet hours is never sent later.
- Planner already pushed `ce2344a0` (RUNNERS pin fix for CI api 2/2) and `40f22d19` (YouTube/Farcaster card bug: approving a YT/FC card wrote into the Telegram list; plus seeds: YouTube 64 channels, Farcaster 16 channels, all verified 18-12). The builder must start from `40f22d19` and not touch those files.
- **Deadline**: merge before Sunday 20-12 (tomorrow) (first Sunday calibration run, runner only runs on Sundays UTC or with `--force`).
- **Next steps**: (1) j pastes `pr316-review_18-12-26.md` to the narrative builder. (2) Planner rechecks: full api + web suites in the cloud + all 3 CI checks green on the head. (3) j merges.

**Owner steps after #316 merges and the PC syncs** (from the P3P4 and P5 reports, updated for 40f22d19):
1. Run `api/scripts/propose_list_change.py --initial youtube` and then `--initial farcaster` (with DataRoot set, see item 4). That gives 3 Telegram cards (YouTube split a/b, 45 lines max per card; Farcaster 1). Approve them.
2. Keys via `deploy\set-stream-keys.ps1 -Source github|youtube|neynar|monid` (see `deploy/README.md` "Stream keys"): GitHub (j must create the token himself), YouTube Data API, Neynar (Farcaster, free plan), Monid (TikTok). Then approve the 4 pending terms rows, then switch the sources on in `state/system_toggles.json`.
3. **Toggles file must be saved without a UTF-8 BOM**, or the API ignores it (this kept P1b Telegram off until 16-12). Check that the P1a switches `attention_perp_oi` and `attention_dex_activity` are on (P1b and `attention_dex_volume_ctx` are on).
4. PC scripts need DataRoot set: `C:\Users\jamir\AppData\Local\my_site\data` (else they use the default cache).
5. Run Playwright `web/e2e/narrative.spec.ts` on the PC (Mindshare v2 at 375/768/1280 px; P3P4 owner step).
6. First calibration read-out after **18-01-27** (diagnostics only until T_eff >= 26 per horizon).
7. v3 to v4 switch: a later owner PR moving v4 into `api/data/discovery.json` with the real v3 `until` date, PL-16 and the `test_v3_hash_pin.py` move (`discovery.switch_version` is ready). Only when v4 readiness is good. Telegram approve/reject buttons for weight versions (Q13) stay deferred until a first `suggestion` exists.
8. PC housekeeping: 12 old worktree shells left on the PC (14 already removed). j said he handles disk himself.

Carry items: D5-11 (`discovery.ok_values_by_day` duplicates the `_gather` gate rules; check P5 made them one path, and that backfilled points stay out of the history gate). Recurring builder bug class: runner wiring (args not passed, shared client) hidden by spy tests; check runners first in every review; watch for CRLF commits.

Files: `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/` (all PLAN/REF/REPORT for P0-P5; P5 PLAN/REF/REPORT only on the PR branch until merge).

## 4. Quant platform upgrade (spec-only)

Rule: this thread writes specs only (no code, no spikes). It writes builder briefs later, only when j asks.
- Specs live on **11 branches**: `claude/quant-step1-specs`, `quant-step2-catalog-spec`, `quant-step5-backtest-spec`, `quant-step6-validation-spec`, `quant-step7-ai-firewall-spec`, `quant-step8-ai-discovery-spec`, `quant-step9-exec-core-spec`, `quant-step10-nautilus-hl-spec`, `quant-step11-live-tca-decay-spec`, `ops-linux-laptop-server-spec`, `momentum-factor-spec` (all `claude/`). Folder `process/research/specs/`, start with `quant-upgrade-handover_14-12-26.md` and `README.md`.
- **Sync rule**: any spec change goes to all 11 branches together; check after: `git rev-parse origin/<b>:process/research/specs` must be equal. Verified 19-12 08:00 Brussels: all 11 = `9116bcdb`.
- **D-46 APPROVED 18-12-26** (Step 8A). **D-47 APPROVED 19-12-26** (Step 12). D-44 approved 14-12. Still open (in `governance-d39-d42-draft.md`): **D-39 to D-42** (validated draft, each needs j's explicit approval; D-39 before the Step 1 PLAN) and **D-45** (external dead-man's-switch heartbeat, ops spec section (j)). None of the approved ones is recorded in `decisions.md` yet (done with the first build PR of each).
- **New: Step 12 `/portfolio` own-account trade tracker**, `step-12-portfolio-trade-tracking-spec.md` **r1.1** (19-12-26, applies j's review). Source = j's own Hyperliquid account(s) read by public address (no keys) + CSV import. Parts: 12A archive (independent of Steps 1-11; start early because Hyperliquid only serves the last 10,000 fills), 12B `/portfolio` page (journal, CSV import, EUR export), 12C exec-annotation join (after Steps 9-11). Review items not taken and why are in the spec's review log (house canonical JSON instead of RFC 8785; no ops unit change; links to /workbench, /research, /backtest only once those routes exist; "maker/taker" instead of "passive"). PLAN only when j asks.
- Step 8A research agent spec **r1.3** (`step-08a-research-agent-spec.md`, pushed 18-12 ~14:20 Brussels). It applies j's audit of r1.2; 3 audit claims were checked and not taken (Groq limits unchanged at 10 RPM / 100 RPD / 8K TPM; gpt-oss-120b has no `reasoning_format`, so `reasoning_effort: low`, `include_reasoning: false`, 2,500 completion tokens; `agent_spend.json` stays readable by the API). The review log in the spec lists every item. Budget: cap stays 5 USD/month, worst case about 4.85 USD/month; the cap only delays work, never overspends. Groq's paid Developer Plan is optional, not needed.
- Waiting / to do:
  1. Governance approvals by j: D-39..D-42, D-45 (see above).
  2. Narrative-sync recheck of the rows in Steps 1, 2, 5, 7, 8, 9 + governance (offered after narrative P0, never started; now due because narrative P0-P5 is complete once #316 merges).
  3. Recheck class-2 tags when Pair Trading finalization (Bundle D) lands.
  4. Steps 3-4 spec: waits until Narrative and Pair Trading are done (both close soon). No full step-plan file exists yet.
  5. Builder first actions (later, when j asks): Step 12A archive is a good early candidate (fill history cliff); MF-0 spikes (report only, cloud), MF-1a early Hyperliquid capture (Q6=A approved), then D-39 approval, then Step 1 PLAN. Binance `fapi.binance.com` is geo-blocked (451) from the cloud; Hyperliquid is reachable.
  6. Narrative P0's `test_p0_guards.py` pins `SQLITE_CONNECT_ALLOWLIST=6`, `DUCKDB=2`; Steps 1/6/9/10 add openers and must bump them (in handover s8).
- Older ops spec branch `claude/ops-heartbeat-integration` (14-12, ops r2.2 section (j) external heartbeat, D-45 draft, Healthchecks.io approved): not on the 11-branch list; check whether it is superseded before using it.
- The slice B recheck patch (`quant-specs-sliceB-recheck_14-12-26.patch`) is already applied. Never re-apply.

## 5. Other open items (no thread owns them yet)

- **watch-api grace period** (not briefed): `process/handover_18-12-26/project-files/ops_16-12-26/watch-api-grace_DRAFT_16-12-26.md`. `deploy/watch-api.ps1` restarts mysite-api during its ~3 min startup, which causes a double start, orphan listener and false DOWN alert. Give it to a builder that is not one of the two section builders.
- **Process docs catch-up**: MASTER-PLAN.md and current-state.md (stale), archive finished feature folders with j's go.
- Scheduled checks listed in MASTER-PLAN P10 (`trig_01L2U9sNDtrJ59DCjvXYdBVG` 2027-01-18 calibration, `trig_015hASBMDARhqyxofVKv3Ghd` 2027-04-18 suggestions): confirm they still exist after the move.
- Many old `claude/*` branches (b2-*, inspiring-pasteur, kind-tesla, t61, record-screener, route-source-free-proxies, split-all-context, timetable-v2-slice-1a-step-zero, handover-docs-14-12-26, pair-trading-spec-sync-14-12-26, backlog-narrative-375-overflow): not needed for current work; delete only with j's go.

## 6. Where every file is

On GitHub already (no upload needed):
- All PLAN/REF/REPORT files of Pair Trading and Narrative: `process/features/...` on `main` (Bundle D and P5 files on their PR branches).
- All quant specs: the 11 spec branches.
- The three 14-12 handovers (Pair Trading, narrative, quant): branch `claude/handover-docs-14-12-26` and the quant spec branches.

Pushed with this handover (branch `claude/project-thread-tz4t6a`, `process/handover_18-12-26/project-files/`), previously only in the old project folder:
- `narrative-p5_18-12-26/pr316-review_18-12-26.md` (**needed now**: the builder's fix brief)
- `ops_16-12-26/watch-api-grace_DRAFT_16-12-26.md` (unbriefed task)
- Review history: `pr297-independent-review`, `pr300-independent-review`, `pr300-recheck1`, `pr303-postmerge-review`, `pr310-review`, `pr312-review`, `pr312-recheck1`, `pr314-review`
- Lists research: `gemini-deep-research-brief_yt-fc-lists_17-12-26.md`, `yt-fc-lists-check_17-12-26.md`
- History only: narrative `handover_14-12-26.md`, `quant-specs-sliceB-recheck_14-12-26.patch` (applied), `slice-2-quant-sync-row_DRAFT_14-12-26.md` (applied)

Not pushed (your own uploads, the repo is public; all already digested into specs on GitHub, so optional): your external review/feedback files, the Gemini YouTube/Farcaster research result, and the 665 KB "Autonomous AI Edge Discovery" deep research report (source for Step 8A).
