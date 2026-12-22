---
name: research:step-C-repository-cleanup-spec
description: "Step C SPEC of the quant-platform roadmap, the last step: retire what the upgrade left behind, remove dead code and unrelated files, shrink the documents agents load, retire the Windows deployment, compact runtime storage where it is safe, and lock the result with guards. Nothing is deleted without proof, and a protected list comes first."
keywords: step c, cleanup, repository hygiene, retirement ledger, protected list, dead code, ruff, vulture, knip, deptry, jscpd, unused dependencies, next.js security, context files, CLAUDE.md, AGENTS.md, catastrophic remembering, archive tags, branches, git history, sqlite vacuum, ducklake maintenance, windows retirement, pc-sync, size guard, d-50
date: 22-12-26
revision: r1 (22-12-26) first draft, from the owner's research "Post-Upgrade Repository Cleanup Blueprint", checked claim by claim against main 6e68b9db and spec set r4 (specs tree 601497e1).
status: DRAFT r1, checked by its author only, not yet validated. No PLAN, no code, nothing deleted. Depends on Step 11 and Step 12C; phase C6 also on ops h8. Owner questions C-Q1 to C-Q5 at the end; C-Q1 should not wait for Step C.
---

# Step C: Repository cleanup

## Summary

Step C is the last step of the big upgrade. It runs on the repository as it will be after Steps R, O, 1 to 12, the
momentum factor and the laptop cutover. It adds no feature. When it is done, the site behaves the same, and the
repository holds only what is used, what is protected, and what is history filed as history.

| Phase | What | Needs |
|---|---|---|
| C0 | Measure, back up, and write the exact deletion list for the owner | Step 11, 12C |
| C1 | End every temporary exception: guard pins, exemptions, compatibility files | C0 |
| C2 | Dead code and dependencies, one subsystem per PR | C1 |
| C3 | Unrelated files, the duplicated skill folder, large evidence files | C0, owner's list |
| C4 | Documents: plans, context files, the instruction files | C0 |
| C5 | Upgrade specs filed on `main`; old branches tagged, then removed | C4, owner's list |
| C6 | Windows deployment retired | ops h8 signed (14-day hold) |
| C7 | Runtime storage and host | C6 |
| C8 | Lock: guards in CI, quarterly review, close | all |

Four ideas carry the step:

1. **Protected list before deletion list** (section (b)). In this repository several things that look dead are the most
   valuable: failed backtest trials, first-seen history, unused kill switches, a parked pull request.
2. **A name proves nothing.** `legacy_ohlcv` is a permanent Step 1 view and `legacy` is a live market status in Pair
   Trading. Removal needs the four proofs in section (c).
3. **A retirement ledger, filled while the steps are built** (section (d)). Whoever adds something temporary writes down
   when it may go. Step C then works through a list instead of guessing.
4. **A rule that a test can check becomes a test.** Prose gets shorter and guards get stricter in the same PR.

**One finding should not wait for this step.** `web/` runs Next.js 15.0.3. `pnpm audit` on 22-12-26 reports 5 critical
advisories for that version, all of the remote-code-execution or authorization-bypass kind. See section (a), F1, and C-Q1.

## (a) Facts, measured on `main` 6e68b9db on 22-12-26

These are today's numbers. C0 measures them again, and the later number wins.

| # | Fact | Consequence |
|---|---|---|
| F1 | `next` is pinned at 15.0.3. `pnpm audit`: 51 advisories, 5 critical, 17 high (production dependencies). Critical for `next`: GHSA-9qr9-h5gf-34mp / CVE-2025-66478 (fixed in 15.0.5), CVE-2025-29927 (15.2.3), CVE-2026-75604 "on windows-hosted servers" (15.5.24), GHSA-2xp9-vwfh-vxw4 (15.5.24), GHSA-2464-fhr4-w9xw (15.5.28). The Next.js team says of the first one that upgrading is the only fix. | Own small PR now, to 15.5.28 or later. The site is reachable only over Tailscale, which lowers the risk but does not remove it. The code has no middleware file and no `"use server"`, so not every advisory applies; the first one applies to App Router apps in general. |
| F2 | 4,726 tracked files, 91.6 MB. `.agents/skills` and `.claude/skills` are byte-identical copies: 339 files, 16.35 MB each. | The research saw only the first copy. Two of the repository's own validators already fail on this (F9). |
| F3 | Both copies hold 53 screenshots of an unrelated product (14.89 MB per copy, 29.8 MB on disk). Git stores identical files once, so the pack holds them once. Only that folder's own script README mentions them. | C3. |
| F4 | Two Playwright trace files in `daily-data-gap_02-11-26/evidence/` are 5.6 MB together. No other tracked file names them. | C3. A look inside found only local addresses and no cookie or authorization header fields. |
| F5 | `process/` holds 25.5 MB. 709 files are under an `active/` folder: 31 task folders in `general-plans/`, 9 in features. | Most are finished work. C4. |
| F6 | Code, tests and committed data name plan folders by path: 89 references to `pair-trading_16-11-26`, 52 to `pair-trading-timetable-v2_10-12-26`, 12 to `narrative-zero-cost-pipeline_08-12-26`, 2 to `deployability_28-09-26`. | Moving those folders blindly breaks tests and evidence links. C4 rule. |
| F7 | CI has no linter, on purpose (`ci.yml` says so). It has one workflow; `test_no_github_data_jobs.py` allows only `ci.yml` and no `schedule:`. | No scheduled GitHub job. New checks are pytest or vitest guards where possible. |
| F8 | Context documents: `context-changelog.md` 101 KB, `deploy/README.md` 112 KB, `all-tests.md` 67 KB, `decisions.md` 50 KB, `current-state.md` 45 KB, `CLAUDE.md` 15.9 KB (166 lines), `AGENTS.md` 14.9 KB (151 lines). | C4. |
| F9 | Harness validators, run without arguments: 13 of 21 pass. Of the 8 that fail, 4 only need a path argument, `validate-eval-coverage` expects a scenarios folder this project does not have, `validate-guide-sync` wants an agent table in `README.md`, and `validate-skills` and `validate-context-discovery` fail because `.agents/skills` is not a link to `.claude/skills`. The last one also reports that the generated routing table in `all-context.md` is out of date. | C3 and C4 fix the causes; C8 adds only the useful ones to CI. |
| F10 | `test_p0_guards.py` pins the allowlist sizes: 51 legacy cache-root files, 22 legacy path files, 6 SQLite openers, 2 DuckDB openers. | Every removal lowers the pin in the same PR. |
| F11 | 118 tracked text files contain Windows line endings. There is no `.gitattributes`. | C6, after the move to Linux. |
| F12 | The repository is public, has no forks, and has 32 branches. One is a leftover of a merged PR. | C5. |
| F13 | gitleaks 8.30 over the working tree: 11 hits; over 1,786 commits: 164 hits, in the same handful of files plus two moved copies and one handover. The hits outside tests were read and are prose or test strings; the hits in tests sit in fixture files and were not read one by one. | C0 reads each one and records it in a baseline. |

**What the scanners found.** The code is cleaner than the research assumed:

| Tool | Result | What Step C does with it |
|---|---|---|
| Ruff `F401`, `F841` | 30 unused imports and 7 unused variables outside tests; 135 and 10 in tests | Fix by hand-checked PR, then a CI gate (C8) |
| Ruff `RUF100` | 373 "unused noqa", 238 outside tests | **Do not auto-fix.** They count as unused only because the rules they name are not switched on here. Many document a deliberate choice |
| Ruff `C901` > 15 | 120 functions | Not used. Rewriting working code is not cleanup |
| Vulture, confidence 80 (the research's setting) | 0 findings | Useless as a CI gate here |
| Vulture, confidence 60 | 115 functions, classes and methods outside tests, many false (routes, protocols) | One-time reading list in C2 |
| deptry | 1,622 hits with default settings, 28 with `api` marked first-party. Real: `starlette`, `anyio`, `scipy`, `certifi`, `httpcore` are imported but not declared. No unused package: `uvicorn` and `tzdata` are used at run time | Declare the five. No CI gate |
| Knip | 3 unused files; 3 more used only by their own tests (`BtcLegChart.tsx`, `LegEstimate.tsx`, `btc-leg-lines.ts`); 82 unused exports. Its Playwright plugin fails until `COMPARISON_E2E=1` is set | C2, then a CI gate |
| jscpd | 0.6 % duplicated lines | Nothing to do. No CI gate |
| Route scan (regular expressions, lenient) | No API route without a possible caller in `web/`, among 86 found | Repeat in C0 with the app's own route list |

## (b) The protected list

Nothing here is deleted, moved, compacted or "simplified" by Step C, by any tool, whatever a scanner says.

| # | Protected | Why |
|---|---|---|
| K1 | `state/research/experiments.sqlite3`: every campaign, trial, report and access log, **failed, cancelled and interrupted trials included**; dossiers; Step 8A's proposals and motif ledger | The Deflated Sharpe Ratio needs the true number of trials. Removing a failed run makes every later result look better than it is. Step 6 triggers already refuse `UPDATE` and `DELETE` |
| K2 | The lake: all rows, all `knowledge_ts_utc` versions | They are the protection against lookahead. Only `lake_maintenance` touches lake files (Step 1) |
| K3 | Raw archives: `archive/` (Hyperliquid), `cache/perp/`, `cache/pair_trading/` archive, `cache/attention/` including `universe_pit/`, and the files committed under `api/data/cache/{liqtide,narrative,onchain,attention}` | Providers do not serve this history again |
| K4 | Hash-chained and signed records: direction history, perp confirmations, `exec_ledger.sqlite3`, `portfolio.sqlite3`, `llm_onboarding/approved/`, `repair_episodes`, the incident corpus of Step R | Audit trail |
| K5 | All of `api/execution/`, the firewall, kill switches, dead man's switch, flatten, watch and heartbeat code | Emergency code is never executed on a good day, so every coverage tool calls it dead. Step C does not edit this package. A finding there becomes a note for the owner |
| K6 | Things that are off on purpose: the Gemini reserve, the X reader and its `xreader` package group, `mysite-collector`, Step 8A's `off` and `shadow` modes, any system in `system_toggles.json` | Off is a state, not a leftover |
| K7 | Parked work, first of all **PR #339** (Step 12A) and its branch `claude/project-thread-8f6n2c`, until the owner trades again or closes it | Owner decision 22-12-26 |
| K8 | `decisions.md` entries and governance records. A replaced decision gets the status "superseded by D-n" | Otherwise settled questions come back. The status table already exists |
| K9 | Any branch or tag that is the only home of a document (C5) | Today that is true for all upgrade specs |
| K10 | Owner files (`accounts.json`, watchlist, layout, markers, toggles, keys) and `/etc/my_site/` | Not repository content |
| K11 | Step 1's `legacy_*` views, `LEGACY_COIN_CATEGORY_MAP`, the `legacy` market status | In use, despite the name |

C0 writes this list to `process/context/protected-paths.json`. A guard test (C-G2) fails when a listed repository path
disappears. For data on the host the list is a rule for people and agents; the units already limit who can write where.

## (c) How something is removed

**Four proofs.** An item is removed only when all four are written in its ledger row:

- **P1 No reference.** `git grep` for the file name, the dotted module path and each public symbol, over Python,
  TypeScript, Svelte, PowerShell, unit files, JSON, YAML and Markdown. The remaining hits are removed in the same PR.
- **P2 No hidden entry.** Not started by `python -m`, a systemd unit or timer, the dataset registry, a toggle, a route
  registration, an island entry, a pytest fixture, or a name built at run time.
- **P3 No use.** For routes, jobs and units: no run and no request in the last 30 days on the laptop.
  `[PLAN VERIFY: which log on the laptop shows requests per route; if there is none, C0 adds a counter in the existing
  server-timing middleware and waits 30 days]`
- **P4 Not protected**, not parked, and no open PR needs it.

**Rules for every PR.**

1. One subsystem per PR. It only removes, or only moves, or only shrinks a document. It never mixes in a behaviour change.
2. A test goes only together with the thing it tests. A guard goes only when its property is covered elsewhere, and the
   PR names the new place.
3. Pins and allowlists go down in the same PR: `test_p0_guards.py`, `test_freshness_coverage_guards.py`,
   `LLM_CLIENT_IMPORTERS`, the wheel list, `web/e2e/route-inventory.ts`. **No pin ever goes up in Step C.**
4. No automatic fix commands (`knip --fix`, `ruff --fix`, `vulture` scripts) without reading each change. An "unused"
   import can be there because a test replaces it, or because importing it registers something.
5. Full API and web suites on the exact head, all CI checks green, and for `web/` changes the E2E suite. Merge by the
   owner or under the standing merge rule. One PR at a time per subsystem, so a problem has one suspect.
6. Undo is `git revert` of one PR. After a merge that touches running code, the next PR waits until the host has synced
   and a day has passed without a new alert.
7. No Step C merge while the executor has an open order or is between arm and first fill, because a sync restarts services.

**Deletion list.** Deleting is an owner decision (`CLAUDE.md`, hard rules). C0 produces one file,
`step-C-deletion-list.md`: every file, branch, tag, unit and host folder to be removed, with size, reason and proof. The
owner approves it once, per phase. Anything not on the list needs a new approval.

## (d) The retirement ledger

A table in `process/context/retirement-ledger.md` with the columns `id`, `item`, `created by`, `may go when`, `proof`,
`status`. It starts with the rows below. From the first build of the upgrade, every PR that adds something temporary adds
a row (C-Q4). "May go when" must be something one can check, never "later" or "when stable".

**From the upgrade specs.** Each row was found in the spec named; the files do not exist yet.

| Id | Item | Created by | May go when |
|---|---|---|---|
| T1 | `web/public/islands/spread-chart.js` entry, kept as "thin compatibility entry" | Step 3 (d) 4 | Every wrapper uses its own entry in `island-loader.ts` |
| T2 | Pair Trading re-exports of `epoch-sync.ts`, `EpochSyncProvider.tsx`, `ReadoutStrip.tsx` | Step 3 (e) | No import of the old path. Rewrite the imports in the same PR |
| T3 | Pair Trading re-exports of `quant-mode.ts`, and the parts of `keymap.ts`, `SectionKeys.tsx`, `QuantModeToggle.tsx` that only pass through | Step 4 (e) | As T2. The storage key `pt.quantMode` **stays**: renaming it would lose each device's choice |
| T4 | The text `disabled_reason="research lake off until D-39 approval"` | Step 1 | At once: D-39 is approved, so the text is wrong from the first day |
| T5 | `api/scripts/step_o_spikes.py`, its exemption in the provider-host guard and the test that nobody imports it | Step O | Its checks have run and O-4 is live. All three go together |
| T6 | `mysite-narrative-bot` unit and launcher, its row in the d2 table, the `Conflicts=` line, and the bot's own LLM budget file with its separate Cloudflare check | main, replaced by Step O phase O-4 | `mysite-operator-apply` has run 30 days and the bot's own LLM calls go through the LLM task (A20) |
| T7 | `migrate_legacy_etf_budget()` and the fallback to `htf-budget/budget.sqlite3` | main | Ops g1 is settled and the supervisor store holds the value. The ledger file itself moves, it is never reset |
| T8 | `api/scripts/lake_soak.py` | Step 1 | Soak passed on the laptop and its result is in the Step 1 report |
| T9 | `experiments_shadow.sqlite3` and other output of Step 8A's shadow soak | Step 8A | AG-G7 passed and its report is filed. The `shadow` mode stays (K6). Owner's list |
| T10 | Step 10's Windows scripts `register-exec-task.ps1`, `start-exec.ps1`, `set-hl-agent-key.ps1`, and Step 8's `run-discover-propose.ps1` | Steps 10, 8 | With C6. `owner-run` and the units replace them |
| T11 | `mysite-exec-paper`, its user and root `/var/lib/my_site_exec_paper` | Step 10 | **Not automatic.** Useful for testing later changes. Owner's choice in C0; default is to keep it |
| T12 | `process/general-plans/active/external-heartbeat_10-12-26/` | main | Superseded by ops (j). Goes to the archive in C4 |

`lake_backfill_ohlcv.py` and `install_duckdb_extensions.py` are not in this table. They are needed again for a new
instrument or a new machine.

**Already on `main` today.** Candidates; each still needs the four proofs.

| Id | Item | What was seen |
|---|---|---|
| T20 | `deploy/run-htf-refresh.ps1`, `deploy/run-perp-collector.ps1`, `deploy/register-route-feeder-task.ps1` | Their tasks were retired in the RFC-005 cutover. The first is named only in documents; the other two still have shape tests |
| T21 | `components/onchain/SourceMethodBadge.tsx`; `BtcLegChart.tsx`, `LegEstimate.tsx`, `lib/btc-leg-lines.ts` | Unused, or used only by their own tests |
| T22 | 82 unused exports in `web/` | Mostly an `export` keyword too many. Remove the keyword, not the function |
| T23 | One-time scripts with no caller: `migrate_narrative_config`, `backfill_liqtide_series`, `backfill_pytrends_history`, `compare_composite_variants`, `check_component_reproduction`, `diagnose_weekly`, `pair_trading_probe_*`, `pair_trading_{pair,screen}_timing` | No caller in code or deploy files. Some may be hand tools; the owner list says which stay |
| T24 | `COIN_CATEGORY_MAP` alias, the `RefreshWorker` and `SpotVolumeWorker` "compatibility bridges", `excluded_counts` "kept for the old web" in `api/models/discovery.py` | Marked as compatibility in their own comments |
| T25 | The 51 + 22 entries of the two frozen legacy allowlists | The goal is fewer, not zero. Only files that change anyway, and only where the store path stays the same |

## (e) The phases

### C0. Measure, back up, list

- Fill the baseline table: the numbers of section (a), test count and total time, the 50 slowest tests
  (`--durations=50`), bundle size per route, size of each database and lake folder on the laptop.
- Backup: the weekly set of ops g2 has run and been pulled to the PC, and the quarterly restore drill passed this
  quarter. Plus a `git bundle --all` of the repository, kept with that set.
- Write `protected-paths.json` and the deletion list. The list is the only thing the owner has to read.
- **Exit:** the owner has approved the list, whole or in part.

### C1. Temporary exceptions

- Close every ledger row whose condition holds (T1 to T9).
- Read every allowlist and exemption in `api/tests/tooling_guards/` and `web/lib/__tests__/*guard*`. Each entry either has a
  living reason or goes. Lower the pins.
- Read `system_toggles.json` with the owner: for each system that is off, "off on purpose" (K6) or "retire".
- Look for time-limited overrides. None is specified in any step spec today; if a build added one, it is in the ledger
  or it is a defect.

### C2. Dead code and dependencies

Order: `web/` unused files and exports, `api/` unused imports and variables, one-time scripts, Vulture reading list,
dependencies.

- After each PR run the tool again: removing one thing can make another unused.
- Declare the imported but undeclared packages of section (a). A package that arrives only through another one
  disappears without warning when that other one changes.
- `BOOTSTRAP.md` and other runbooks: remove commands of removed scripts in the same PR.
- Tests: remove tests of removed code; look at the 50 slowest and speed up those that rebuild the same data for each
  test. Do not merge or drop assertions to save time. Goldens and fixtures: remove only files no test opens.
- Dependency updates are separate PRs with their own test run, never part of a removal.

### C3. Unrelated and duplicated files

- Delete the 53 screenshots, in both copies.
- **One skill folder.** Best form: `.agents/skills` as a symbolic link to `.claude/skills`. The open question is the
  owner's Windows PC, which stays a workstation after the cutover (backlog note
  `agents-skills-symlink-windows_NOTE_02-10-26.md`). `[SPIKE: on the PC, does the link check out as a link?]` If not,
  both folders stay and a guard compares them, so they can no longer drift apart.
- Skills this project does not use: the list for the owner names candidates (`vc-publish`, `vc-setup` with the Bootstrap
  Guard paragraph, media references in `vc-frontend-design`). Run `validate-skill-cross-refs`,
  `validate-skill-dependencies` and the catalog generator after each removal. A harness update can bring files back;
  the size guard (C-G5) catches the large ones.
- The two trace files and evidence images: keep an image when a report shows it, remove it when no file names it.
- **No rewriting of git history.** It would save about 15 MB of a 57 MB pack. It needs a force-push, which the rules
  forbid; it changes every commit id that the specs, decisions and backtest records cite; and GitHub can keep old
  objects of a public repository reachable for a while. A shallow clone solves the download time.

### C4. Documents

**Plans.**
- Every folder under `active/` becomes one of: still open, completed, or archived as superseded. `MASTER-PLAN.md` keeps open
  rows only; closed rows go to `process/archive/`, as was done before.
- A folder that code or data names by path (F6) moves only in a PR that rewrites every reference. When a reference is
  inside a hashed or approved record, the folder stays where it is and gets a one-line `CLOSED.md`.
- Backlog notes: each is either done (remove), still true (keep, with today's date), or no longer wanted (owner's list).

**Context files.** Targets are ceilings, checked by C-G6.

| File | Now | Target | How |
|---|---|---|---|
| `current-state.md` | 45 KB | 15 KB | What runs now, on which host, known gaps. The story of how it got there goes to the changelog |
| `context-changelog.md` | 101 KB | 20 KB | Current quarter only; older quarters in `process/archive/changelog-YYYY-Qn.md`, unchanged |
| `tests/all-tests.md` | 67 KB | 15 KB | Commands, tiers, markers, fixtures, known gaps. No list of tests: `pytest --collect-only` gives that |
| `deploy/README.md` | 112 KB | 30 KB | Linux runbook. The Windows part goes to the archive in C6. Keep what `test_readme_pins_required_operator_facts` pins |
| `decisions.md` | 50 KB | no limit | Nothing deleted (K8). Check that every replaced decision says by what |
| `architecture.md`, `all-context.md`, `north-star.md`, `operating-instructions.md` | 54 KB together | as needed | Checked against the code. The routing table is generated, never edited by hand |

Every command in the runbook is run once, as written, on the laptop or in a clean clone. A wrong command costs an agent
more than a missing one.

**The two instruction files.** Today `CLAUDE.md` and `AGENTS.md` repeat each other, and a guard keeps one block
byte-identical.
- `AGENTS.md` becomes the only full text: at most 200 lines and 12 KB. `CLAUDE.md` becomes `@AGENTS.md` plus the few lines
  that apply only to Claude Code, at most 1 KB. Claude Code documents this import. The other way round, as the research
  proposes, does not work: Codex would read only the pointer. `[PLAN VERIFY: Codex does not expand @ imports]`
- An import does not save tokens, since the text is still loaded. What saves tokens is the shorter text.
- Each line stays only if an agent cannot see it from the code, it matters in most sessions, and no test enforces it.
- Each rule that stays gets a short reason with a date or decision number. Research on 1,867 repositories found that rules
  pile up because nobody remembers why they are there and nobody dares to remove them; in its test setting, reasons next
  to the rules removed almost all of that growth.
- `test_git_flow_guard.py` compares the two files and pins exact sentences. It changes in the same PR: the sentences are
  looked up in `AGENTS.md`, and all of them stay. The owner checks this diff, as the rules require.
- Rules for one folder go in that folder's own document. `.claude/rules/` is read by Claude Code only, so it is never the
  only home of a rule.

### C5. Specs and branches

Today the specs live only on branches. That is the biggest risk in this step: a tidy-minded branch cleanup would delete them.

1. **File the specs on `main`.** One PR adds the specs, governance text, handover, plans and briefs to
   `process/archive/big-upgrade/` with an `INDEX.md` that gives, per step, the PRs that built it and where it differs from
   the spec. Leave out the PDF of Step O (the text version stays), the spike script and the two raw research files of 1.9 MB.
2. **Tag before removing.** For each branch that holds something `main` does not, an annotated tag `archive/<branch>` on
   its last commit. A tag costs nothing, keeps every commit, and cannot be lost in a branch cleanup. The raw research
   files stay reachable this way.
3. **Prove it.** For each tag: `git ls-remote --tags` shows it at the branch's commit. For the specs: every file of the final
   specs tree is on `main` or on the written list of files left out.
4. **Remove branches** on the owner's list only. Never `main`, never a branch with an open PR (K7), never one without a tag
   or a merged PR.

`archive/` folders are left out of the default search of `discover-context.mjs`, `discover-skills.mjs` and the plan inventory,
so agents do not read finished plans as open work.

### C6. Windows deployment (only after ops h8 is signed)

Until then the Windows scripts are the way back, and they stay untouched.

1. **Table first.** Every property that a Windows shape test protects gets a line: covered by Linux guard X, or no longer
   relevant because Y. Without a line, the test stays.
2. **Then remove together:** the launchers, registrars and key setters in `deploy/*.ps1` and `deploy/pair-trading/*.ps1`,
   `run-hidden.vbs`, `scripts/pc-sync/sync-main.ps1`, T10 and T20.
3. **Tests and guards that name these files:** `test_attention_refresh_deploy_shape`, `test_attention_voices_deploy_shape`,
   `test_register_attention_voices_tasks_shape`, `test_perp_launcher_shape`, `test_live_checkout_safeguards_shape`,
   `test_deploy_config_shape`, `test_deploy_collector_shape`, `test_stream_keys_shape`, `test_llm_deploy_shape`,
   `test_supply_archive_launcher`, `test_collector_deploy`, `test_collector_doctor`, `test_pytrends_available`,
   `test_git_flow_guard`, and `test_no_github_data_jobs`, whose `PC_OWNERS` table points at `run-attention-refresh.ps1`.
   The last one changes its path to the Linux driver; its rule stays.
4. **Keep on the PC side:** the weekly backup pull (ops g2), and `push-task-branch.ps1` if the owner still uses it.
5. **Text:** `CLAUDE.md`/`AGENTS.md`, D-28 and D-37 as ops i1 already describes. If the cutover changed them, only check.
6. **Line endings:** add `.gitattributes` (`* text=auto eol=lf`, binaries marked) and normalise the 118 files in one PR
   that changes nothing else. Files whose bytes are hashed or compared by a test are marked `-text` first.
7. **On the PC**, by the owner: the old data folder and disabled tasks. The cold copy goes only after one full backup
   set and one restore drill from the laptop. DPAPI key files are deleted last.

### C7. Runtime storage and host

| Store | Rule |
|---|---|
| Lake (DuckLake) | Nothing new. Step 1's `lake_maintenance` already merges, expires after 30 days and cleans after 7. Step C checks that it ran, and that the size of files on disk and in the catalog agree. No outside tool deletes lake files. No "orphan cleanup" script |
| `lake/catalog.sqlite3` | Only through `lake_maintenance`. Never a hand-run `VACUUM`: two SQLite libraries must not hold the file at once |
| Ledgers (`experiments`, `exec_ledger`, `portfolio`, direction) | No `VACUUM`. They only grow, so there is nothing to win back |
| `supervisor.sqlite3`, `llm_buckets.sqlite3` | Only when `freelist_count / page_count` is above 25 % **and** more than 100 MB would come free. Then, with the owning services stopped and a fresh backup: `VACUUM`, `PRAGMA wal_checkpoint(TRUNCATE)`, `PRAGMA integrity_check`, row count per table equal before and after |
| DuckDB files | None exist today: `cache.py` and `bar_store.py` use in-memory connections. The research's copy-and-swap does not apply |
| Step 2's `job_blobs/`, `tmp`, staging folders | Step 2 housekeeping already removes blobs after 7 days. Check that it does |
| Old web builds, old log files | Kept as the d5 sync port and journald define |

Host:
- `systemctl --failed` is empty, `systemctl list-timers --all` equals the ops table, no unit file without an owner row, no dangling
  link under `*.wants/`. A retired unit goes in this order: stop, disable, remove file, `daemon-reload`, `reset-failed`.
- journald: check that the limit of the ops spec (`SystemMaxUse=2G`, c2 and d2) is in force. Nothing new.
- `systemd-analyze security` per unit is recorded once as a baseline. It is information, not a gate.
- No `systemd-tmpfiles` rule for anything under `/var/lib/my_site*`.

### C8. Lock and close

**In CI, blocking:**

| Check | Form |
|---|---|
| New file above 500 KB, or a new archive, video, PDF or database file | pytest guard over `git ls-files`, with a short list of allowed files (`api/uv.lock`, goldens) |
| Protected repository paths exist | pytest guard on `protected-paths.json` |
| Retired names do not come back | pytest guard: module paths and unit names of closed ledger rows. It replaces Ruff's `TID251`, which sees only Python imports |
| Ledger is honest | pytest guard: every row has a condition; no row marked "gone" still has its file |
| Document ceilings and `@AGENTS.md` | pytest guard on the table in C4 |
| Relative links in `process/context/`, `AGENTS.md`, `README.md`, `deploy/README.md` | pytest guard, offline. No link-checking service |
| Unused Python imports and variables | Ruff with exactly `F401` and `F841`, pinned version. No formatter, no other rule |
| Unused files, exports and packages in `web/` | Knip, pinned as a dev dependency, with `COMPARISON_E2E=1`. No suppressions file: the list is empty after C2 or an entry has a reason in the config |
| Harness validators | `validate-skills`, `validate-context-discovery`, `validate-skill-cross-refs`, `validate-agent-parity`, `validate-plan-inventory` |

**Security warnings.** A CI job that fails on a newly published advisory would turn every open PR red for a reason that has
nothing to do with it. So:
- a PR that changes a lockfile must not add a critical or high advisory in production dependencies (`pnpm audit --prod`,
  and `uv audit` or `pip-audit` for Python `[PLAN VERIFY: uv audit was still marked experimental on 22-12-26]`);
- GitHub's Dependabot **alerts** tell the owner about new ones. They need no workflow file. Automatic update PRs stay off.
  The first advisory in F1 is a year old, which is the reason for this line.

**No local commit hooks.** Work is done by agents in fresh clones where hooks are not installed. CI is the one gate.

**Quarterly review.** Together with the restore drill of ops g2, so there is one date to remember. An agent runs the C0
measurements, compares them with the last ones, and gives the owner at most ten lines: what grew, which ledger rows are
due, which rule in `AGENTS.md` has had no use. It proposes and deletes nothing.

**Close.** The gates below pass, `current-state.md` and `MASTER-PLAN.md` say the upgrade is finished, D-50 is recorded, and the
final numbers stand next to the baseline.

## (f) Entry conditions

| # | Condition |
|---|---|
| E1 | Step 11 is live and signed off by the owner, and 12C is merged. A step that was not built counts as done only when the owner has said it is parked; its spec and branches then fall under K7 and K9. **Steps 12A and 12B may still be parked at that time. Then 12C is parked with them, and Step C may start** |
| E2 | No other upgrade PR is open, apart from parked ones |
| E3 | 14 days without a quarantined dataset caused by our own code and without an unplanned executor stop |
| E4 | C6 only: ops h8 signed, 14-day hold over. The other phases do not wait for it |
| E5 | The owner approved this step's PLAN, and later the deletion list |

If Step 11 is put off for a long time, C3 and C4 can run earlier. They touch no running code and no unbuilt step. That is
the owner's choice, not the default.

## (g) Hard Exit Gate

| Gate | Pass condition |
|---|---|
| C-G1 Behaviour | JSON of every page router on the seeded E2E cache is byte-identical before and after each of C1 and C2, apart from fields on the approved list. Full API, web and E2E suites green on the final head |
| C-G2 Protected | `protected-paths.json` guard green; a planted removal fails red. On the laptop, before and after C7: trial count, rows per lake table and all hash chains equal or higher, `verify()` ok |
| C-G3 Ledger | Every row is "gone" with proof, or "kept" with a reason and the owner's name on it |
| C-G4 Pins | Every allowlist pin is equal to or lower than at C0 |
| C-G5 Files | No screenshot of another product; no tracked file above 500 KB outside the list; `.agents/skills` equals `.claude/skills` by link or guard |
| C-G6 Documents | Ceilings of C4 hold; no broken relative link; no finished task under `active/`; the listed harness validators pass |
| C-G7 Dependencies | No critical or high advisory in production dependencies, or a written reason why it does not apply. Every direct import is declared |
| C-G8 Branches | Every removed branch has a merged PR or a verified tag; every spec file is on `main` or on the list of files left out |
| C-G9 Windows | No `.ps1` or `.vbs` outside the kept list; every removed guard has its line in the C6 table; the laptop syncs a real merge after the removal |
| C-G10 Host | No failed or unknown unit; backup and restore drill passed after C7 |
| C-G11 Locks | Each C8 guard fails on a planted violation |

## (h) Governance: draft D-50 "What may be removed, and how" (needs the owner's approval)

> Nothing on the protected list is removed or compacted. Removal needs the four proofs and an approved deletion list. Every
> temporary item gets a row in the retirement ledger with a condition one can check. Git history is not rewritten; branches
> that hold unique work are tagged before removal. CI may use Ruff (`F401` and `F841` only) and Knip. This changes the
> note in `ci.yml` that the repository has no linter, for these checks only.

It changes no other decision. D-28 and D-37 are changed by the ops spec, not here.

**Files.** New: `process/context/{retirement-ledger.md, protected-paths.json}`, `process/archive/big-upgrade/`,
`api/tests/tooling_guards/test_repo_hygiene.py`, `web/knip.config.ts`, `.gitattributes`. Edited: `ci.yml`, `api/pyproject.toml` and lockfile,
`web/package.json` and lockfile, the guards named above, the documents of C4.
Untouched: `api/execution/`, every page router's output, every store's schema, `no_verdict.py`, all runtime data formats.

**Non-goals.** New features; refactoring for style or complexity; renaming packages, routes, storage keys or dataset ids; a
formatter; a version prefix for the API; a coverage target; a secrets rotation (unless C0 finds a real leak: then rotate first).

## (i) What was taken from the research, and what was not

The research is right on principles and on what it could measure. Its list of upgrade leftovers is not usable: its author
could not open the code and says so, and the names in the list are not in the specs either.

**Checked name by name against spec set r4 and `main`:** `raw_ticks`, `raw_candles`, `symbol_metadata_legacy`,
`backfill_step_r_lakehouse.py`, `legacy_reader_shim.py`, `alerts_allowlist_step_o.json`, `market_data_realtime`,
`migrate_bitemporal_history.py`, `legacy_transform_adapter.py`, "Canvas-Render v1", `/api/v1/user/workspace/config`,
`legacy_backtest/`, `allow_dsr_p_value_override`, `validation_guards.json`, `/api/v1/ai/prompt`, `migrate_legacy_notes.py`,
`legacy_router.py`, `hyperliquid_legacy_adapter.py`, `live_rollout_allowlist.json`, `portfolio_positions_v1`,
`trade_blotter_legacy`, `backfill_v2_positions.py`, `legacy_momentum.py`. **None occurs in either.** So its three "P0"
overrides, among them a 48-hour bypass for live trading, do not exist and were never planned. This project has no
`/api/v1` routes; the string on `main` is only in addresses of outside providers. Of its table only the two Step O files are
real. Two names come close to real files that must stay: Step 2 has a permanent `transforms/pipeline.py`, and Step 1 has
permanent `legacy_*` views.

| Research advice | Here | Why |
|---|---|---|
| Red lines: trials, knowledge times, decisions, kill switches, live state | Taken, extended to K1 to K11 | The best part of the research |
| Small removal-only PRs, baseline first, objective exit criteria | Taken | |
| Rules with reasons; checks instead of prose; progressive loading | Taken | Supported by the papers below, with their limits |
| Delete 53 screenshots | Taken, times two | It missed the second copy |
| `AGENTS.md` as a pointer to `CLAUDE.md` | Turned around | Codex reads `AGENTS.md` |
| Status and index for `decisions.md` | Already there | |
| Ruff with six rule groups, Vulture 80, deptry, jscpd, Skylos in CI | Only `F401` and `F841`; the rest once, by hand, or not | Measured: noise, or nothing to find |
| `npm audit`, `uv audit` weekly in GitHub Actions | `pnpm audit` on lockfile changes, Dependabot alerts | No `package-lock.json`; scheduled workflows are forbidden by a guard |
| Knip with a suppressions file | Knip without one | 3 files and 82 exports can simply be fixed |
| pre-commit hooks | Not taken | See C8 |
| Rewrite git history | Not taken | See C3. The research itself advises it only for a private repository |
| SQLite `VACUUM` on a schedule; `PRAGMA optimize` on open | Only on a measured need, never on ledgers | Nothing is deleted from append-only files |
| DuckDB copy-and-swap; own Parquet orphan removal | Not taken | No DuckDB files; DuckLake does its own cleanup |
| `410 Gone` period for old routes | Not taken | One user, one web app, deployed together |
| tmpfiles rules, unit hardening | Mostly in the ops spec already | Only checks here |

**How strong the evidence is.** The study of instruction files (arXiv 2602.11988) found no general gain in success and
over 20 % more cost. The growth study (2608.11095) is large, but its result on reasons next to rules comes from a
synthetic test. The study of outdated documents (2610.32578) is one repository of one author, who calls it exploratory;
35 of its 48 cases were logged on one day. They support shorter files. They do not prove any exact limit; the ceilings
in C4 are our choice.

## Owner decisions

| # | Question | Recommendation |
|---|---|---|
| **C-Q1** | Update Next.js now, as its own small PR, instead of waiting for Step C? | **A: yes, now.** B: wait for the cleanup |
| C-Q2 | Approve D-50 (section (h))? | A: yes, after your agent's review. B: change it |
| C-Q3 | One instruction file: `AGENTS.md` full, `CLAUDE.md` importing it? | A: yes. B: keep two files and shorten both |
| C-Q4 | From the first build on, does every PR that adds something temporary add a ledger row? | A: yes, one line per item. B: Step C searches for them at the end |
| C-Q5 | Turn on Dependabot alerts in the GitHub settings of the repository? | A: yes, alerts only. B: no |

Later, not now: the deletion list of C0, whether `mysite-exec-paper` stays (T11), and the old data folder on the PC (C6).

## Sources (read 22-12-26)

- Owner's research "Post-Upgrade Repository Cleanup Blueprint" (22-12-26).
- Next.js advisory: https://nextjs.org/blog/CVE-2025-66478. Other advisories: output of `pnpm audit` on `web/pnpm-lock.yaml`.
- Claude Code memory files and imports: https://code.claude.com/docs/en/memory
- SQLite `VACUUM` in WAL mode: https://photostructure.com/coding/how-to-vacuum-sqlite/
- DuckDB space: https://duckdb.org/docs/1.4/operations_manual/footprint_of_duckdb/reclaiming_space
- https://arxiv.org/abs/2602.11988 (abstract only), https://arxiv.org/html/2608.11095v1, https://arxiv.org/html/2610.32578v1
- Tools run on a scratch copy of `main` 6e68b9db: Ruff 0.16.9, Vulture, deptry, Knip, jscpd 4, gitleaks 8.30, `pnpm audit`. `uv audit`
  could not reach its database from the cloud container, so the Python packages are **not** checked for advisories yet.
