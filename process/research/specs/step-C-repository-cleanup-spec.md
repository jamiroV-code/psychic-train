---
name: research:step-C-repository-cleanup-spec
description: "Step C SPEC of the quant-platform roadmap, the last step: retire what the upgrade left behind, remove dead code and unrelated files, shrink the documents agents load, retire the Windows deployment, compact runtime storage where it is safe, and lock the result with guards. Nothing is deleted without proof and owner approval, and a protected list comes first."
keywords: step c, cleanup, repository hygiene, retirement ledger, protected list, dead code, ruff, vulture, knip, deptry, unused dependencies, secret scan, context files, CLAUDE.md, AGENTS.md, archive tags, branches, git history, sqlite vacuum, ducklake maintenance, windows retirement, pc-sync, size guard, planted violation, d-50
date: 22-12-26
revision: r3.2 (23-12-26), follows the approval of Step Q (row 12 in the build order, E1, C0, C8; no question changed). r3.1 (22-12-26) records the owner's answers to C-Q2 to C-Q6, all A. r3 applied the owner's agent's review of r2 (section (k)). r2 merged two rival drafts after two independent reviews.
status: FINAL as a spec, no open owner question (all answered 22-12-26, 18:06). Each review point was checked against the code; the VALIDATE step comes with its PLAN. No PLAN, no code. Wave 0 is done (22-12-26, PRs #346 and #348). Depends on Step 11, Step 12C and Step Q; phase C6 also on ops h8.
---

# Step C: Repository cleanup

## Summary

Step C is the last step of the big upgrade. It runs on the repository as it will be after Steps R, O, 1 to 12, the
momentum factor, Step V, the laptop cutover and Step Q. It adds no feature. When it is done, the site behaves the same, and the
repository holds only what is used, what is protected, and what is history filed as history.

| Phase | What | Needs |
|---|---|---|
| Wave 0 | Three small jobs that pay off during the whole upgrade, before Step 1 | **Done 22-12-26** (PRs #346, #348) |
| C0 | Measure, back up, check security, write the deletion list for the owner | Step 11, 12C, Step Q |
| C1 | Close security findings; end every temporary exception | C0 |
| C2 | Dead code, dependencies and test hygiene, one subsystem per PR | C1 |
| C3 | Unrelated files, the two skill folders, large evidence files | C0, owner's list |
| C4 | Documents: plans, context files, instruction files, agent prompts | C0 |
| C5 | Upgrade specs filed on `main`; old branches tagged, then removed | C4, owner's list |
| C6 | Windows deployment retired | ops h8 signed (14-day hold) |
| C7 | Runtime storage and host | C6 |
| C8 | Lock: guards in CI, quarterly review, close | all |

Five ideas carry the step:

1. **Protected list before deletion list** (section (b)). Several things that look dead here are the most valuable:
   failed backtest trials, first-seen history, unused kill switches, a parked pull request, code the owner chose to keep.
2. **A name proves nothing.** `legacy_ohlcv` is a permanent Step 1 view and `legacy` is a live market status in Pair
   Trading. Removal needs the four proofs in section (c).
3. **A retirement ledger, filled while the steps are built** (section (d)). Whoever adds something temporary writes down
   when it may go. Step C then works through a list instead of guessing.
4. **A rule that a test can check becomes a test, and every new test is first shown to fail** (section (g)).
5. **No second owner for a job another step already does.** Ops and Steps 1 and 2 own backups, timers, unit hardening, the
   journal limit, lake maintenance and blob cleanup. Step C checks them. It adds no unit, timer or lake deleter.

## (a) Facts, measured on `main` 6e68b9db on 22-12-26

These are today's numbers. C0 measures them again, and the later number wins. "2x" means two parties measured it separately.

| # | Fact | Consequence |
|---|---|---|
| F1 | `next` is pinned at 15.0.3. `pnpm audit --prod`: 51 advisories, 5 critical, 17 high (2x). j approved the update; PR #345 (merged 22-12-26) moves it to 15.5.31. Its author reports 0 critical and 3 high after it, all in packages pinned inside Next.js (`postcss`, `source-map-js`, `semver`) and probably used only while building. Development-only packages still have critical and high advisories. | Entry condition E6. C1 confirms and writes down the reason for what is left (C-G7). The project uses pnpm; `npm audit` stops with `ENOLOCK`. |
| F2 | 4,726 tracked files, 91.6 MB. `.agents/skills` (read by Codex) and `.claude/skills` (the source) are byte-identical: 339 files, 16.35 MB each (2x). | Every change to a skill is made in both. |
| F3 | Both copies hold the same 53 screenshots of an unrelated product: 106 files, 29.8 MB on disk. Git stores identical files once. The skill's script README tells agents to save new screenshots in that folder, and `.vc-installed-files` lists the old ones. | C3 removes the files **and** the instruction, or they come back. |
| F4 | Two Playwright traces in `daily-data-gap_02-11-26/evidence/` are 5.6 MB together. No other tracked file names them. A look inside found only local addresses and no cookie or authorization header fields. | C3. |
| F5 | `process/` holds 25.5 MB; 709 files are under an `active/` folder. | Most are finished work. C4. |
| F6 | Code, tests and committed data name plan folders by path: 89 references to `pair-trading_16-11-26`, 52 to `pair-trading-timetable-v2_10-12-26`, 12 to `narrative-zero-cost-pipeline_08-12-26`, 2 to `deployability_28-09-26`. | Moving those folders blindly breaks tests and evidence links. C4 rule. |
| F7 | CI has one workflow, `ci.yml`: pytest in two halves, vitest, `tsc`, the island build. No linter, no E2E, **no `next build`** and no browser tests, so faults there show only in local runs. `test_no_github_data_jobs.py` allows only `ci.yml` and no `schedule:`. | No second workflow, no scheduled job. A web removal can pass CI today and still fail to build on the host. |
| F8 | `context-changelog.md` 101 KB, `deploy/README.md` 112 KB, `all-tests.md` 67 KB, `decisions.md` 50 KB, `current-state.md` 45 KB, `MASTER-PLAN.md` 27 KB, `CLAUDE.md` 15.9 KB, `AGENTS.md` 14.9 KB, `.claude/agents/` 349 KB in 15 files with mirrors in `.codex/agents/`. Decision D-12 already sets limits: `current-state.md` 8,000 bytes, `MASTER-PLAN.md` 19,000, router part of `all-context.md` 7,000, `north-star.md` 6,000, and 56,000 for the set a planner loads. No test checks them, and several are broken. | C4 goes back to the D-12 limits; C8 adds the test. |
| F9 | Harness validators, run without arguments: 13 of 21 pass (2x). Four only need a path argument, `validate-eval-coverage` expects a folder this project does not have, `validate-guide-sync` wants an agent table in `README.md`. `validate-skills` and `validate-context-discovery` fail because `.agents/skills` is a copy and not a link; j decided on 03-10-26 to leave the copy (T17). | C3 changes the check, not the folder. |
| F10 | Pins in `test_p0_guards.py`: 51 cache-root files, 22 legacy path files, 6 SQLite openers (7 since PR #339, merged 22-12-26), 2 DuckDB openers. After the upgrade: 11 SQLite openers and 3 DuckDB. Wheel packages go from 4 to 7. | Never write a literal target. The rule is "the number on `main` at C0, or lower". |
| F11 | 118 tracked text files contain Windows line endings. There is no `.gitattributes`. | C6, after the move to Linux. |
| F12 | The repository is public, has no forks, 33 branches and no tags. GitHub's secret scanning, push protection and Dependabot alerts were off when measured; the owner switched them on the same day (C-Q5). | C5. |
| F13 | gitleaks 8.30 over the working tree: 11 hits; over 1,786 commits: 164 hits, in the same handful of files plus two moved copies and one handover. The hits outside tests were read and are prose or test strings; those in tests were not read one by one. | C0 reads each one. |
| F14 | FastAPI serves `/docs`, `/redoc` and `/openapi.json` (`api/main.py:113` uses the defaults). No route uses `include_in_schema=False`. Tests call `app.openapi()` in Python, not over HTTP. | C1. The site is reachable only over Tailscale, so this is a small risk. |
| F15 | The weekly backup in ops g2 left out the lake's Parquet files, the Hyperliquid `archive/` and `cache/attention/` with `universe_pit/`. **Corrected 22-12-26** on all spec branches (specs tree `741cf4ed`): it now takes the whole data root minus a named list, mirrors the lake and `archive/`, and the restore drill opens the lake and compares the number of trials. | A catalog without its Parquet files restores nothing. E7 checks that the corrected backup really ran. |
| F16 | First Dependabot alerts, 22-12-26 (after #345): 125 open, of which 12 critical and 59 high. 54 of them are 27 alerts counted twice, for the two copies of the `vc-agent-browser` skill. For the API: 26 on `api/uv.lock`, mostly `aiohttp` 3.14.3 (fixed in 3.14.4), plus `urllib3` (2.8.0), `certifi` (2026.10.18), `multidict` (6.9.1) and `soupsieve` (4.0.0). `orjson` has a critical advisory and no fixed release yet (3.13.0 is the newest and affected). The site cannot trigger the critical one: it needs about 90 nested lists closing at once, the deepest here is 2. PR #347 takes the available fixes. The critical ones in `web/` are test and build tools (`vitest`, `vite`, `tinypool`). | C0, C1. `aiohttp` comes with `ccxt`; no part of the site loads it. |

**What the scanners found.** The code is cleaner than the research behind both drafts assumed:

| Tool | Result | What Step C does with it |
|---|---|---|
| Ruff `F401`, `F841` | 30 unused imports and 7 unused variables outside tests; 135 and 10 in tests (2x) | Fix by hand-checked PR, then a CI gate |
| Ruff `RUF100` | 373 "unused noqa" | **Do not auto-fix.** They count as unused only because the rules they name are not switched on here. Many document a deliberate choice |
| Ruff `C901` > 15 | 120 functions (2x) | Not used. Rewriting working code is not cleanup |
| Vulture | Confidence 80: 0 findings, and it cannot see an unused function, which scores 60. At 60: 115 to 199, depending on the folders scanned, many false (routes, protocols) | One-time reading list. No CI gate |
| deptry | 28 hits with `api` as first party (2x). `starlette`, `anyio`, `scipy`, `certifi`, `httpcore` are imported but not declared. Its two "unused" packages, `uvicorn` and `tzdata`, are used at run time | Declare the five. No CI gate |
| Knip | A few unused files and 82 to 137 unused exports, depending on version and settings. Its Playwright plugin fails until `COMPARISON_E2E=1` is set. A configuration that leaves out `web/islands/` reports `layerchart`, which draws the charts, as unused | One-time clean-up, then a CI gate with the islands in it |
| jscpd | 0.6 to 1.3 % duplicated lines | Nothing to do. No CI gate |
| Route scan (regular expressions, lenient) | No API route without a possible caller in `web/`, among 86 found | Repeat in C0 with the app's own route list (97) |

## (b) The protected list

Step C does not delete, move, rewrite or "simplify" anything here, by any tool, whatever a scanner says. For databases this
is about **content**: no row goes or changes. `VACUUM`, which keeps every row, is allowed only for the two files C7 names.

| # | Protected | Why |
|---|---|---|
| K1 | `state/research/experiments.sqlite3`: every campaign, trial, report and access log, **failed, cancelled and interrupted trials included**; the placebo ledger; dossiers; Step 8A's proposals and motif ledger | The Deflated Sharpe Ratio needs the true number of trials. Removing a failed run makes every later result look better than it is. Step 6 triggers already refuse `UPDATE` and `DELETE` |
| K2 | The lake: all rows, all `knowledge_ts_utc` versions | They are the protection against lookahead. Only `lake_maintenance` touches lake files (Step 1, N3) |
| K3 | Raw archives: `archive/` (Hyperliquid, and Step V's option prices), `cache/perp/`, `cache/pair_trading/` archive, `cache/attention/` including `universe_pit/`, and the files committed under `api/data/cache/{liqtide,narrative,onchain,attention}` | Providers do not serve this history again |
| K4 | Hash-chained and signed records: direction history, perp confirmations, `exec_ledger.sqlite3`, `portfolio.sqlite3`, `llm_onboarding/approved/`, `repair_episodes`, the incident corpus of Step R; both exec roots `/var/lib/my_site_exec` and `_exec_paper`; Step V's `state/direction_computed/` | Audit trail |
| K5 | All of `api/execution/`, the firewall, kill switches, dead man's switch, flatten, watch and heartbeat code | Emergency code is never executed on a good day, so every coverage tool calls it dead. Step C does not edit this package; a finding becomes a note for the owner. In `api/site_operator/` and Step R's repair code nothing goes without its own line on the owner's list |
| K6 | Things that are off on purpose: the Gemini reserve, the X reader and its `xreader` group, `mysite-collector`, the route feeder's Python code (D-33), Step 8A's `off` and `shadow` modes, any system in `system_toggles.json` | Off is a state, not a leftover |
| K7 | Parked work: Step 12A's archive code (`api/data/portfolio/`, dataset `portfolio_hl`, merged with PR #339), which collects nothing until the owner writes `accounts.json`; and plans marked paused in `MASTER-PLAN.md` (today P8, the market framework) | Owner decisions |
| K8 | `decisions.md` entries and governance records. A replaced decision gets the status "superseded by D-n" | Otherwise settled questions come back. The index and status table already exist |
| K9 | Any branch or tag that is the only home of a document (C5) | Today that is true for all upgrade specs |
| K10 | Owner files (`accounts.json`, watchlist, layout, markers, toggles, keys) and `/etc/my_site/` | Not repository content |
| K11 | Step 1's `legacy_*` views, `LEGACY_COIN_CATEGORY_MAP`, the `legacy` market status | In use, despite the name |
| K12 | Code the owner chose to keep unused. First case, **D-35**: `BtcLegChart.tsx`, `LegEstimate.tsx`, `lib/btc-leg-lines.ts`, `GET /api/regime/btc-legs` and their tests | "Delete" was offered and refused; the owner wants to bring the strip back |

C0 writes the repository part of this list to `process/context/protected-paths.json`, and searches `decisions.md` and the
backlog for more K12 cases. A guard test fails when a listed path disappears. For data on the host the list is a rule for
people and agents; the units already limit who can write where.

## (c) How something is removed

**Four proofs.** An item is removed only when all four are written in its ledger row:

- **P1 No reference.** `git grep` for the file name, the dotted module path and each public symbol, over Python,
  TypeScript, Svelte, PowerShell, unit files, JSON, YAML, TOML and Markdown. Remaining hits go in the same PR.
- **P2 No hidden entry.** Not started by `python -m`, a systemd unit or timer, the dataset registry, a toggle, a route
  registration, an island entry, a pytest fixture, or a name built at run time.
- **P3 No use.** For jobs, units and hand-run scripts: no run in the last 30 days on **the host that serves the site at that
  time**, PC or laptop, from the scheduler or journal that already records it. For something used once a quarter or by hand, 30 days
  prove nothing: ask. For API routes P1 and P2 are enough: there is one user and one web app, both in this repository, and no
  request counter exists. The search then includes `web/`, `deploy/`, `scripts/`, `api/scripts/` and the bot. No route waits 30 days.
- **P4 Not protected**, not parked, no open PR needs it, and `decisions.md` and the backlog do not say to keep it.

**Rules for every PR.**

1. One subsystem per PR. It only removes, or only moves, or only shrinks a document. It never mixes in a behaviour change.
   Security fixes and file removals are separate PRs, so undoing one never brings back the other.
2. A test goes only together with the thing it tests. A guard goes only when its property is covered elsewhere, and the
   PR names the new place.
3. Pins and allowlists go down in the same PR (they are exact, `== n`, and stay exact; never change one to `<=`): `test_p0_guards.py`, `test_freshness_coverage_guards.py`,
   `LLM_CLIENT_IMPORTERS`, the wheel list, `web/e2e/route-inventory.ts`. **No pin ever goes up in Step C.**
4. No automatic fix commands (`knip --fix`, `ruff --fix`, `vulture` scripts) without reading each change. An "unused"
   import can be there because a test replaces it, or because importing it registers something.
5. Full API and web suites on the exact head and all CI checks green. For `web/` changes also `pnpm build` (islands and
   Next.js) and the E2E suite. Independent review, then merge by the owner or under the standing merge rule. A PR that touches
   `CLAUDE.md` or `AGENTS.md` waits for the owner's diff check.
6. Undo is `git revert` of one PR. The next PR always waits until the host has synced and its health check is green. It also waits
   a day without a new alert after a PR that changes a dependency, a unit or launcher, a store, a router, the supervisor or a
   collector. Unused imports, `export` keywords, unreferenced files, tests and documents do not need that day.
7. No Step C merge while the executor has an open order or is between arm and first fill, because a sync restarts services.
8. A skill, agent or hook change is made in `.claude/` first, then in `.agents/skills` or `.codex/`, in the same PR.
9. A run of `vc-update` is a PR of its own. It overwrites harness files, brings removed ones back, and its step 7 replaces
   `.agents/skills` by a link, against T17. So: read its dry run against the closed ledger rows, skip step 7, redo our edits.

**Deletion list.** Deleting is an owner decision (`CLAUDE.md`, hard rules). C0 produces one file,
`step-C-deletion-list.md`: every file, branch, unit and host folder to be removed, with size, reason and proof. The
owner approves it once, per phase. Anything not on the list needs a new approval.

## (d) The retirement ledger

A table in `process/context/retirement-ledger.md` with the columns `id`, `item`, `created by`, `may go when`, `proof`,
`status`. It starts with the rows below. From the first build of the upgrade, every PR that adds something temporary adds
a row (C-Q4, approved 22-12-26). "May go when" must be something one can check, never "later" or "when stable".

**From the upgrade specs.** Each row was found in the spec named; the files do not exist yet.

| Id | Item | Created by | May go when |
|---|---|---|---|
| T1 | `web/public/islands/spread-chart.js` entry, kept as "thin compatibility entry" | Step 3 (d) 4 | Every wrapper uses its own entry in `island-loader.ts` |
| T2 | Pair Trading re-exports of `epoch-sync.ts`, `EpochSyncProvider.tsx`, `ReadoutStrip.tsx` | Step 3 (e) | No import of the old path. Rewrite the imports in the same PR |
| T3 | Pair Trading re-exports of `quant-mode.ts`, and the parts of `keymap.ts`, `SectionKeys.tsx`, `QuantModeToggle.tsx` that only pass through | Step 4 (e) | As T2. The storage key `pt.quantMode` **stays**: renaming it would lose each device's choice |
| T4 | The text `disabled_reason="research lake off until D-39 approval"` | Step 1 | Corrected in the Step 1 spec on 23-12-26, before anything was built. C0 only checks that the old text is nowhere |
| T5 | `api/scripts/step_o_spikes.py`, its exemption in the provider-host guard and the test that nobody imports it | Step O | Its checks have run and O-4 is live. All three go together |
| T6 | `mysite-narrative-bot` unit and launcher, its row in the d2 table, the `Conflicts=` line, and the bot's own LLM budget file with its separate Cloudflare check | main, replaced by Step O phase O-4 | `mysite-operator-apply` has run 30 days and the bot's own LLM calls go through the LLM task (A20) |
| T7 | `migrate_legacy_etf_budget()` and the fallback to `htf-budget/budget.sqlite3` | main | Ops g1 is settled and the supervisor store holds the value. The ledger file itself moves, it is never reset |
| T8 | `api/scripts/lake_soak.py` | Step 1 | Soak passed on the laptop and its result is in the Step 1 report |
| T9 | `experiments_shadow.sqlite3` and other output of Step 8A's shadow soak | Step 8A | AG-G7 passed and its report is filed. The `shadow` mode stays (K6). Owner's list |
| T10 | Windows scripts of Step 10 (`register-exec-task.ps1`, `start-exec.ps1`, `set-hl-agent-key.ps1`), Step 11 (`register-exec-watch-task.ps1`) and Step 8 (`run-discover-propose.ps1`) | Steps 8, 10, 11 | With C6. `owner-run` and the units replace them |
| T11 | `mysite-exec-paper`, its user and root `/var/lib/my_site_exec_paper` | Step 10 | **Not automatic.** Useful for testing later changes. Owner's choice in C0; default is to keep it |
| T12 | `process/general-plans/active/external-heartbeat_10-12-26/` | main | Superseded by ops (j). Goes to the archive in C4 |

`lake_backfill_ohlcv.py` and `install_duckdb_extensions.py` are not in this table. They are needed again for a new
instrument or a new machine.

**Already on `main` today.** Candidates; each still needs the four proofs.

| Id | Item | What was seen |
|---|---|---|
| T20 | `deploy/run-htf-refresh.ps1`, `deploy/run-perp-collector.ps1`, `deploy/register-route-feeder-task.ps1` | Their tasks were retired in the RFC-005 cutover. The first is named only in documents; the other two still have shape tests. Only the launchers: `route_feeder.py` stays (K6) |
| T21 | `components/onchain/SourceMethodBadge.tsx` | No import |
| T22 | Unused exports in `web/` | Mostly an `export` keyword too many. Remove the keyword, not the function. Skip K12 files |
| T23 | One-time scripts with no caller: `migrate_narrative_config`, `backfill_liqtide_series`, `backfill_pytrends_history`, `compare_composite_variants`, `check_component_reproduction`, `diagnose_weekly`, `pair_trading_probe_*`, `pair_trading_{pair,screen}_timing` | No caller in code or deploy files; the first three have their own tests. Some may be hand tools; the owner list says which stay |
| T24 | `COIN_CATEGORY_MAP` alias; the three "compatibility bridges" in `refresh_worker.py`, `spot_volume_refresh.py` and `equities_refresh.py`; `excluded_counts` "kept for the old web" in `api/models/discovery.py` | Marked as compatibility in their own comments |
| T25 | The 51 + 22 entries of the two frozen legacy allowlists | The goal is fewer, not zero. Only files that change anyway, and only where the store path stays the same |
| T26 | `override-dependencies` for `certifi`, `multidict` and `urllib3` in `api/pyproject.toml` (PR #347) | `ccxt` is locked at a release that asks for fixed versions itself (4.5.98 does): then remove the override and run `uv lock` |

**Reconcile before use.** Step specs are plans, and names change during a build. C0 lists every file added since
`6e68b9db` (`git diff --diff-filter=A --name-only`) and every new entry in an allowlist, and gives each temporary one a
ledger row with its real path. A name that exists only in a document is never searched for by likeness.

## (e) The phases

### Wave 0. Before Step 1 (approved and done 22-12-26)

These parts of C3 and C4 touch no running code and no step spec, and waiting means paying for them in every session of the upgrade.
1. **GitHub settings** of C-Q5. **Done 22-12-26:** the owner switched on all three.
2. **`current-state.md` and `MASTER-PLAN.md` back to the D-12 limits**, as C4 describes; the old text goes to `process/archive/`. **Done 22-12-26** (PR #346). That was
   about 45 KB, roughly 11,000 tokens, less in each planner session. Step R phase R1's PR also updates both files, so this
   went first.
3. **The screenshots, in both copies, with their cause**, as C3 describes. **Done 22-12-26** (PR #346). This saves download time and disk, no tokens.

The owner's yes to C-Q6 is also the approval to delete the 106 screenshot files. Whatever Wave 0 does, C3 and C4 only check. Nothing else moves forward: code removal waits for C0.

### C0. Measure, back up, check, list

**Baseline table**, with the command and its raw output kept next to each number:
- the numbers of section (a), the opener, wheel and allowlist pins, `git count-objects -vH`;
- test count and total time, the 50 slowest tests (`--durations=50`);
- JavaScript size per route, and the size of each file in `web/public/islands/` separately, because Next.js tools do not see the
  Vite bundles;
- on the host: size of each database with its `-wal`, of each lake and cache folder and of the journal; the
  `systemd-analyze security` score per unit.

**Backup.** The ops g2 set has run, been pulled to the PC, and the quarterly restore drill passed this quarter. On top of it:
- E7 is met: the manifest of that set names the files of K2 and K3;
- for each database, from the **restored** copy: `integrity_check`, `foreign_key_check`, and the row count per table equal to
  or higher than the last one. For `experiments.sqlite3` that includes the number of trials;
- `git bundle create --all` from a fresh **full** `--mirror` clone (`git rev-parse --is-shallow-repository` says `false`; a shallow clone
  gives a bundle without its history), then `git bundle verify`, kept with that set. Never copy a live database file by hand.

**Security check.**
- gitleaks over the full history and the working tree. Read every hit. A real secret is **revoked at the provider first**,
  then handled. False hits go into `.gitleaksignore` by fingerprint, so no string is repeated in a public file.
- Web: `pnpm audit --prod` and `pnpm audit` for the development packages.
- Python: `pip-audit` over `uv export --project api --frozen --no-dev --group xreader --no-emit-project`, and a second time with Step 10's
  `--group execution`. The default set is 64 packages, with `xreader` 76. CI does not install those groups; the host does.
  `twscrape` is pinned to a commit, which no advisory list covers: read its changes by hand. `[PLAN VERIFY: use uv audit if it is out of
  preview by then. Dependabot gave a first list on 22-12-26, F16; it does not cover `twscrape`]`

**Snapshot script for C-G1.** The script exists: Step Q phase Q-0 made it, on this seed. C0 checks it against the list below and commits a new first output, the
baseline, taken **after** Step Q is closed:
- the seeded E2E data with a fixed `E2E_EPOCH`, which `seed_e2e_cache.py` already accepts;
- a written list of GET addresses with their parameters, at least one per route in the inventory of C8, `/api/pairs/{a}/{b}` and the Pair
  Trading routes included;
- a written list of ignored fields (`server_time`, `generated_at`, ages).

It is good when two runs on the same commit, some hours apart, show no difference. Two browser tests are known to drift with the
clock (`section:390`, `timeline:68`), so this has to be shown, not assumed.

**Lists.** `protected-paths.json`, the reconciled ledger, and the deletion list. The deletion list is the only thing the
owner has to read.

**Exit:** the owner has approved the list, whole or in part.

### C1. Security and temporary exceptions

Security first, as separate PRs:
- Fix or explain in writing every critical or high advisory, in production dependencies and in the Python groups the host installs.
- Development packages (`vitest`, `vite`, `jsdom`, `playwright`) never reach the site but do run on the owner's PC and in CI. A critical one
  that lets others run code gets the same treatment; the rest is updated with the next normal update.
- `/docs`, `/redoc` and `/openapi.json` off by default, on with an environment variable for development. This is a small
  behaviour change, so it is one named PR of its own. Tests that call `app.openapi()` keep working. One test fetches the address
  and must change in the same PR: `test_timeline_router.py:138`. `[PLAN VERIFY: nothing on the host reads these addresses]`

Then the exceptions:
- Close every ledger row whose condition holds (T1 to T9, T26).
- Read every allowlist and exemption in `api/tests/tooling_guards/` and `web/lib/__tests__/*guard*`. Each entry either has a
  living reason or goes. Lower the pins.
- Read `system_toggles.json` with the owner: for each system that is off, "off on purpose" (K6) or "retire".
- Look for time-limited overrides. None is specified in any step spec today; if a build added one, it is in the ledger
  or it is a defect.

### C2. Dead code, dependencies, tests

Order: `web/` unused files and exports, `api/` unused imports and variables, one-time scripts, the reading lists,
dependencies, tests.

- **Web.** `web/knip.config.ts` names both island entries (`islands/entry.js`, `islands/pair-trading-entry.js`), the `.svelte` files,
  the Vite island config and the K12 files with their reason. First proof that it is right: `layerchart` is not reported. Run it
  once with `--production` too: that finds code kept alive only by its own test. Then read each hit; K12 is exactly such a case.
  `web/next-types.d.ts` (from PR #345) looks unused and must stay: `tsc` in CI needs it before any build.
- **Python.** Two one-time reading lists, no gates: Vulture at confidence 60, and coverage with every package named
  (`--cov=api --cov-branch`; a bare `--cov` skips files that are never imported). A file at 0 % is dead, or it is untested emergency
  code (K5) that needs a test.
- After each PR run the tool again: removing one thing can make another unused.
- **Dependencies.** Declare the five packages of section (a). A package that arrives only through another one disappears without
  warning when that other one changes. Before removing any web package, `pnpm build` must pass without it.
- Dependency updates are separate PRs with their own test run, never part of a removal. Apart from security fixes, take no version
  younger than 3 days, so that a poisoned release has time to be found.
- **Bundles.** Step 3's gate S3-G8 still holds: a route without a chart stack loads no `lightweight-charts` chunk. No route and no
  island file is larger than at C0.
- **Tests.** Remove tests of removed code. Look at the 50 slowest and speed up those that rebuild the same data for each test. Find
  session-wide fixtures that a test changes, and give those a reset per test: they make results depend on the order. Do not merge or
  drop assertions to save time. Remove a golden or fixture only when no test opens it.
- `BOOTSTRAP.md` and other runbooks: remove commands of removed scripts in the same PR.

### C3. Unrelated and duplicated files

- Delete the 53 screenshots in **both** copies. In the same PR change the line in `vc-agent-browser/scripts/README.md` that tells
  agents to save there, add the folder to `.gitignore`, and take the entries out of `.vc-installed-files`.
- **The two skill folders stay two folders.** j declined the link on 03-10-26 (T17) and nothing has changed since. Instead a guard
  compares the folders byte for byte, so they cannot drift, and the one check in `validate-skills` and in
  `validate-context-discovery` accepts "a link, or an identical copy". Both can then pass.
- Skills and files this project does not use: candidates for the owner's list are `vc-publish`; `vc-setup` with the Bootstrap Guard
  paragraph that names it; `export-benchmark-kit.mjs`; the media references in `vc-frontend-design` (animejs, magicui, bento,
  3d, video, immersive); and `inspect-chat-page.js`, `ws-debug.js`, `ws-full-debug.js` in `vc-agent-browser`. Not candidates: `vc-update`,
  while harness updates are wanted, and the two example PRDs, which `CLAUDE.md` and `vc-generate-plan` point to.
- After each removal run `validate-skill-cross-refs`, `validate-skill-dependencies` and the catalog generator. A harness update can
  bring files back: rule 9 in section (c), and the guards of C8.
- The two trace files and evidence images: keep an image when a report shows it, remove it when no file names it.
- **No rewriting of git history.** It needs a force-push, which the rules forbid; it changes every commit id that the specs,
  decisions and backtest records cite; and GitHub can keep old objects of a public repository reachable for a while. A shallow
  clone solves the download time.

### C4. Documents

**Plans.**
- Every folder under `active/` becomes one of: still open, paused by the owner (K7), completed, or archived as superseded.
  `MASTER-PLAN.md` keeps open and paused rows; closed rows go to `process/archive/`, as was done before.
- A folder that code or data names by path (F6) moves only in a PR that rewrites every reference. When a reference is
  inside a hashed or approved record, the folder stays where it is and gets a one-line `CLOSED.md`.
- Backlog notes: each is either done (remove), still true (keep, with today's date), or no longer wanted (owner's list).

**Context files.** Targets are ceilings, checked by a guard. Where D-12 has a number, that number counts; Step C does not raise it.

| File | Now | Target | How |
|---|---|---|---|
| `current-state.md` | 45 KB before Wave 0, which shortened it and `MASTER-PLAN.md` | 8,000 bytes (D-12) | What runs now, on which host, known gaps. The story of how it got there goes to the changelog |
| `MASTER-PLAN.md` | 27 KB | 19,000 bytes (D-12) | Open and paused rows only |
| `context-changelog.md` | 101 KB | 20 KB | Current quarter only; older quarters in `process/archive/changelog-YYYY-Qn.md`, unchanged |
| `tests/all-tests.md` | 67 KB | 15 KB | Commands, tiers, markers, fixtures, known gaps. No list of tests: `pytest --collect-only` and `playwright --list` give that |
| `deploy/README.md` | 112 KB | 30 KB | Linux runbook. The Windows part goes to the archive in C6. Keep what `test_readme_pins_required_operator_facts` pins |
| `decisions.md` | 50 KB | no limit | Nothing deleted (K8). Check that every replaced decision says by what, and that the index is complete |
| `architecture.md`, `all-context.md`, `north-star.md`, `operating-instructions.md` | 54 KB together | D-12 for the router part (7,000) and `north-star.md` (6,000); the others as needed | Checked against the code; lasting facts from the upgrade specs go here. The routing table is generated, never edited by hand |

Every command in the runbook is run once, as written, on the laptop or in a clean clone. A wrong command costs an agent
more than a missing one.

**The two instruction files.** Today `CLAUDE.md` and `AGENTS.md` repeat each other, and a guard keeps one block
byte-identical.
- `AGENTS.md` becomes the only full text: at most 200 lines and 12 KB. `CLAUDE.md` becomes `@AGENTS.md` plus the few lines
  that apply only to Claude Code, at most 1 KB. Claude Code documents this import. The other way round, Codex would read only a
  pointer. `[PLAN VERIFY: Codex does not expand @ imports]`
- An import does not save tokens, since the text is still loaded. What saves tokens is the shorter text.
- Each line stays only if an agent cannot see it from the code, it matters in most sessions, and no test enforces it.
- Each rule that stays gets a short reason with a date or decision number, **as normal text**. Claude Code strips HTML comments
  before the model sees the file, so a reason in a comment helps nobody.
- **The byte budget moves with the text.** The PLANNER-BUDGET block in `master-planner.md` section 12 counts `CLAUDE.md` only. Left as it is, it
  would miss 12 KB. In the same PR it counts both files: `AGENTS.md` 12,000 and `CLAUDE.md` 1,000, together less than the 16,000 of today. The
  WORKER set in D-8 names both as well.
- **Which program reads what.** j also uses omp and Antigravity. Before the PR, note for each of the four programs which file it loads,
  asked in a fresh session. `[PLAN VERIFY]` A program that loads both files and follows the import reads the text twice, about
  25 KB; today the two files are 31 KB together, so no program gets worse. Two slim copies would not solve that case, since
  such a program would read both of them too.
- Two tests read these files and change in the same PR: `test_git_flow_guard.py` compares the two files and pins sentences in
  `CLAUDE.md`, and `test_live_checkout_safeguards_shape.py::test_rule_in_both_entry_docs` wants two strings in both files. The
  sentences are looked up in `AGENTS.md`, and `CLAUDE.md` must hold the import line. No pinned sentence is lost.
- **Two of those sentences are about Windows** ("keep the PC checkout fast-forwarded at least daily", "updated ONLY by
  `scripts/pc-sync/sync-main.ps1`"). C4 moves them unchanged, unless the cutover has already rewritten them (ops i1). Only C6 may change
  them, because until h8 is signed the PC is the way back.
- Rules for one folder go in that folder's own document. `.claude/rules/` is read by Claude Code only, so it is never the
  only home of a rule.

**Agent prompts.** `.claude/agents/` is 349 KB; four files are 36 to 53 KB each (`vc-update-process-agent`, `vc-plan-agent`,
`vc-execute-agent`, `vc-validate-agent`). Replace text that repeats a protocol document by a pointer to it. Remove no gate, output format
or safety rule. Mirror each change in `.codex/agents/` and run `validate-agent-parity`. One agent per PR, with the size before and
after. Stop when only unique text is left; there is no target number.
The size after trimming becomes that file's ceiling in C8, so an update that puts the old text back fails red (rule 9).

### C5. Specs and branches

Today the specs live only on branches. That is the biggest risk in this step: a tidy-minded branch cleanup would delete them.

1. **File the specs on `main`.** One PR adds the specs, governance text, handover, plans and briefs to
   `process/archive/big-upgrade/` with an `INDEX.md` that gives, per step, the PRs that built it and where it differs from
   the spec. Leave out the PDF of Step O (the text version stays), the spike script, the old branch copy of the guard test, and the two
   raw research files of 1.9 MB. The repository is public: read the
   briefs and the ops spec for personal details first.
2. **Tag before removing.** For each branch that holds something `main` does not, an annotated tag `archive/<branch>` on
   its last commit. A tag costs nothing, keeps every commit, and is not touched by a branch cleanup. The raw research
   files stay reachable this way. The branches are public today, so a tag shows nothing new, but it keeps it in sight. If a branch holds
   personal details the owner does not want kept in public, it gets **no tag**: its commits stay in the C0 bundle only, and the list
   says so. GitHub may still show old commits of a pull request; a real secret is revoked, not hidden.
3. **Prove it.** For each tag: `git ls-remote --tags` shows it at the branch's commit. For a branch without a tag: `git bundle list-heads` shows it. For the specs: every file of the final
   specs tree is on `main` or on the written list of files left out.
4. **Remove branches.** Merged task branches fall under the standing consent (D-7). Every other branch needs the owner's list. Never
   `main`, never a branch with an open PR (K7), never one without a tag, a merged PR or a line that names the bundle.

`process/archive/` is already outside the default search: `discover-context.mjs`, `discover-plans.mjs` and `validate-plan-inventory.mjs` walk named folders
and it is not one of them (run on 22-12-26: no hit). Nothing to build; one test keeps it so.

### C6. Windows deployment (only after ops h8 is signed)

Until then the Windows scripts are the way back, and they stay untouched. The hold is 14 days, as ops h8 fixes it.

1. **Table first.** Every property that a Windows shape test protects gets a line: covered by Linux guard X, or no longer
   relevant because Y. Without a line, the test stays. One line is certain: "LLM keys reach only the bot's launcher" must be covered by
   the env-file and path rules in `test_systemd_units_guard.py`.
2. **Then remove together:** the launchers, registrars and key setters in `deploy/*.ps1` and `deploy/pair-trading/*.ps1`,
   `run-hidden.vbs`, `scripts/pc-sync/sync-main.ps1`, T10 and T20.
3. **Tests and guards that read these files.** Make the list fresh: `git grep -lE '\.(ps1|vbs)' -- api/tests web`. Today it gives 20
   test files:
   - `deploy/`: `test_attention_refresh_deploy_shape`, `test_attention_voices_deploy_shape`, `test_deploy_collector_shape`,
     `test_deploy_config_shape`, `test_deploy_lse_key_shape`, `test_deploy_r12_guards_shape`, `test_live_checkout_safeguards_shape`,
     `test_llm_deploy_shape`, `test_perp_launcher_shape`, `test_register_attention_voices_tasks_shape`, `test_stream_keys_shape`;
   - `tooling_guards/`: `test_cli_guard`, `test_git_flow_guard`, `test_no_github_data_jobs`, `test_p1c_guards`;
   - elsewhere: `test_pytrends_available`, `test_collector_deploy`, `test_supply_archive_launcher`, `test_pair_trading_freshness`,
     `test_collector_doctor`.

   In `test_no_github_data_jobs` the `PC_OWNERS` table points at `run-attention-refresh.ps1`: the path changes to the Linux driver, the
   rule stays.
4. **Keep on the PC side:** the weekly backup pull (ops g2), and `push-task-branch.ps1` if the owner still uses it.
5. **Text:** `CLAUDE.md`/`AGENTS.md`, D-28 and D-37 as ops i1 already describes. If the cutover changed them, only check.
6. **Line endings:** add `.gitattributes` (`* text=auto eol=lf`, binaries marked) and normalise the 118 files in one PR
   that changes nothing else. Files whose bytes are hashed or compared by a test are marked `-text` first.
7. **On the PC**, by the owner: the old data folder and disabled tasks. The cold copy goes only after one full backup set **that
   includes K2 and K3** and one restore drill from the laptop. DPAPI key files are deleted last.

### C7. Runtime storage and host

| Store | Rule |
|---|---|
| Lake (DuckLake) | Nothing new. Step 1's `lake_maintenance` already merges, expires after 30 days and cleans after 7. It runs inside `mysite-api` because another process cannot take the lake gate (ops K5). Step C checks that it ran, and that the size of files on disk and in the catalog agree. A difference is reported, never deleted by hand |
| `lake/catalog.sqlite3` | Only through `lake_maintenance`. Never a hand-run `VACUUM`: two SQLite libraries must not hold the file at once |
| Ledgers (`experiments`, `exec_ledger`, `portfolio`, direction) | No `VACUUM`. They only grow, so there is nothing to win back |
| `supervisor.sqlite3`, `llm_buckets.sqlite3` | Only when `freelist_count / page_count` is above 25 % **and** more than 100 MB would come free. Then, with the owning services stopped and a fresh backup, in this order: free space at least 3 times the file on its own volume, and `SQLITE_TMPDIR` on that volume too, because `/tmp` on Debian 13 is in memory; `integrity_check` (not `ok`: stop and restore, never vacuum a damaged file); `wal_checkpoint(TRUNCATE)`; `VACUUM`; `wal_checkpoint(TRUNCATE)` again, or the space stays in the `-wal` file; `integrity_check`, `foreign_key_check`, row count per table equal before and after |
| DuckDB files | None exist: `cache.py` and `bar_store.py` use in-memory connections and the lake uses Parquet |
| Step 2's `job_blobs/`, `tmp`, staging folders | Step 2 housekeeping already removes blobs after 7 days. Check that it does |
| Old web builds, old log files | Kept as the d5 sync port and journald define |

Host:
- `systemctl --failed` is empty, `systemctl list-timers --all` equals the ops table, no unit file without an owner row, no dangling
  link under `/etc/systemd/system/*.wants/`.
- A retired unit goes in this order: `stop`, `disable`, remove the file and its `<unit>.d/` folder, remove dangling links
  (`find /etc/systemd/system/*.wants -xtype l`, read the output, then delete), `daemon-reload`, `reset-failed`. Its row in ops d2 and
  the name in `test_systemd_units_guard.py` change in the same PR.
- journald: check that the limit of the ops spec (`SystemMaxUse=2G`, c2 and d2) is in force. Nothing new.
- `systemd-analyze security` per unit against the C0 baseline. It is information, not a gate.
- No `systemd-tmpfiles` rule that ages or removes anything under `/var/lib/my_site*`. The one line that **creates** `state/research`
  (Step 8A, ops) stays.

### C8. Lock and close

**In CI, blocking, as steps of `ci.yml`.** Pytest guards go in `api/tests/tooling_guards/test_repo_hygiene.py` and run without a new job.
Step Q already brought three of them: the build step, the guard on the list of routes and the guard on the steps of `ci.yml`. Step C adds its own rules to those and makes no
second copy. It weakens none of Step Q's checks (D-51 rule 6).

| Check | Form |
|---|---|
| No tracked file above 500 KB, and no new archive, video, PDF or database file | pytest guard over `git ls-files`, with a short list of allowed files by exact path. Today that is only `api/uv.lock` (567 KB). `web/pnpm-lock.yaml` is 135 KB and the largest committed cache file 186 KB; either joins the list when it gets there, in the PR that does it. The files of Step Q section (f) are known to it: up to 20 reference pictures of at most 150 KB each |
| Protected repository paths exist | pytest guard on `protected-paths.json` |
| Retired names do not come back | pytest guard: module paths and unit names of closed ledger rows. Ruff's `TID251` would see only Python imports |
| Ledger is honest | pytest guard: every row has a condition; no row marked "gone" still has its file |
| Every route is known (exists since Step Q; add what is missing) | pytest guard: every method and path in the running app is on a written list, the way `route-inventory.ts` does it for pages; a new or forgotten route fails. Walk the routes with FastAPI's own iterator, so nested routers count. Also no `include_in_schema=False`: the "no verdict" tests read `app.openapi()`, and a hidden route would escape them |
| Document ceilings and `@AGENTS.md` | pytest guard on the tables in C4, `AGENTS.md` and `CLAUDE.md` counted together, the trimmed agent prompts, and on the 56,000 bytes a planner loads (D-12) |
| Relative links and heading links in `process/context/`, `AGENTS.md`, `README.md`, `deploy/README.md` | pytest guard, offline. No link-checking service |
| The two skill folders are identical | pytest guard |
| Secrets in the commits of the PR | gitleaks, pinned version and checksum, with the `.gitleaksignore` of C0, over `base..head` of the PR. Its checkout step sets `fetch-depth: 0`: `ci.yml` uses the default of one commit, and the scan would then miss the earlier commits of the PR |
| Unused Python imports and variables | Ruff with `select = ["F401", "F841"]`, pinned version. Not `extend-select`: on top of the defaults that gives more than 3,000 findings. The two rules join the list of bug rules that Step Q selected; they do not replace it. No formatter |
| Unused files, exports and packages in `web/` | Knip, pinned as a dev dependency, with `COMPARISON_E2E=1` and the configuration of C2. No suppressions file: the list is empty after C2 or an entry has a reason in the config. It knows the files of Step Q section (f): the browser tests, their shared base, `budgets/` and `capabilities/` |
| The web app builds (exists since Step Q; add the last part) | `pnpm build` in place of the island build alone, without `NEXT_PUBLIC_API_BASE_URL` (the code then uses `http://127.0.0.1:8000`), followed by `git diff --exit-code`. Tried on 22-12-26 on the head of PR #345: about 1 minute, no API and no proxy, no tracked file changed |
| Harness validators | `validate-skills`, `validate-context-discovery`, `validate-skill-cross-refs`, `validate-agent-parity`, `validate-plan-inventory` |

Each check lands green first and becomes blocking in the same PR. A change under `.github/` needs a guard test: the test of Step Q that names the
steps `ci.yml` must keep gets the steps of Step C, so a later edit cannot drop one unseen.

**Security warnings.** A CI job that fails on a newly published advisory would turn every open PR red for a reason that has
nothing to do with it. So:
- a PR that changes a lockfile must not add a critical or high advisory in production dependencies or in a Python group the host
  installs (the tools of C0);
- GitHub's Dependabot **alerts** tell the owner about new ones. They need no workflow file. Automatic update PRs stay off.
  One advisory in F1 is a year old, which is the reason for this line.

**No local commit hooks.** Work is done by agents in fresh clones where hooks are not installed. CI is the one gate.

**Quarterly review.** Together with the restore drill of ops g2, so there is one date to remember. An agent runs the C0
measurements, compares them with the last ones, and gives the owner at most ten lines: what grew (disk space, slow tests, bundles,
documents), which ledger rows are due, which allowlist entry or rule in `AGENTS.md` has lost its reason. It proposes and
deletes nothing.

**Close.** The gates below pass, `current-state.md` and `MASTER-PLAN.md` say the upgrade is finished, D-50 is recorded, and the
final numbers stand next to the baseline.

## (f) Entry conditions

| # | Condition |
|---|---|
| E1 | Step 11 is live and signed off by the owner, 12C is merged, **and Step Q is closed**. A step that was not built counts as done only when the owner has said it is parked; its spec and branches then fall under K7 and K9. **Steps 12A and 12B may still be parked at that time. Then 12C is parked with them, and Step C may start** |
| E2 | No other upgrade PR is open, apart from parked ones |
| E3 | 14 days without a quarantined dataset caused by our own code and without an unplanned executor stop |
| E4 | C6 and C7 only: ops h8 signed, 14-day hold over. The other phases do not wait for it |
| E5 | The owner approved this step's PLAN, and later the deletion list |
| E6 | The separate Next.js update (PR #345) is merged |
| E7 | Before C1 and before anything on a host is touched: a backup set made by the corrected ops g2, K2 and K3 included, is on the PC, and its restore drill passed (F15). Files that are only in git (C3, C4, Wave 0) do not wait for it: git is their undo |

Wave 0 needs nothing more. If Step 11 is put off for a long time, the rest of C3 and C4 can run earlier too; they touch no running code and
no unbuilt step. That is the owner's choice, not the default. The archive tags of C5 can be made at any time; they change nothing.

## (g) Hard Exit Gate

Each gate closes with the command and its output in the closing report. "Planted violation" is the deliberate mistake that must make
the new check fail, shown once in the PR that adds it.

| Gate | Pass condition | Planted violation |
|---|---|---|
| C-G1 Behaviour | JSON of every page router on the seeded E2E cache is the same before and after each of C1 and C2, by the snapshot script of C0, against its first output. Full API, web and E2E suites and `pnpm build` green on the final head | Change one number in a router's output: the comparison fails |
| C-G2 Protected | `protected-paths.json` guard green. On the host, before and after C7: trial count, rows per lake table and all hash chains equal or higher, `verify()` ok | Remove `BtcLegChart.tsx` in a scratch branch: red |
| C-G3 Ledger | Every row is "gone" with proof, or "kept" with a reason and the owner's name on it | Mark a row "gone" while its file exists; import a retired module: both red |
| C-G4 Pins | Every allowlist pin is equal to or lower than at C0 | Add one `sqlite3.connect` in a new file: red |
| C-G5 Files | No screenshot of another product; no tracked file above 500 KB outside the list; both skill folders identical | Track a 600 KB PNG; change one skill in one folder: both red |
| C-G6 Documents | Ceilings of C4 hold; no broken relative link; no finished task under `active/`; the listed harness validators pass | Add lines to `AGENTS.md` until it is over 200; add a link to a missing file: both red |
| C-G7 Dead code and dependencies | Ruff and Knip clean. No critical or high advisory in production dependencies or in `xreader` and `execution`, or a written reason why it does not apply. Every direct import is declared | Add an unused import and an unused `web/` export: both red |
| C-G8 Branches | Every removed branch has a merged PR, a verified tag, or a line that names the bundle; every spec file is on `main` or on the list of files left out | One-time check, no guard |
| C-G9 Windows | No `.ps1` or `.vbs` outside the kept list; every removed guard has its line in the C6 table; after the removal the laptop syncs one harmless merge (a line in a document), before any code change follows | Give a second unit the LLM env file: `test_systemd_units_guard.py` red |
| C-G10 Host | No failed or unknown unit; backup and restore drill passed after C7, K2 and K3 included | One-time check, no guard |
| C-G11 Security | gitleaks has no unread hit; `/docs`, `/redoc` and `/openapi.json` answer 404 on the host; every route is on the list | Commit a made-up key in the **first** of two commits of a scratch PR; add a route that is not on the list, with the default settings: both red |

## (h) Governance: D-50 "What may be removed, and how" (approved 22-12-26)

> Nothing on the protected list is removed, and no protected record is changed. Removal needs the four proofs and an approved
> deletion list. Every temporary item gets a row in the retirement ledger with a condition one can check. Git history is not
> rewritten; branches that hold unique work are tagged before removal. Allowlist pins and checks may get stricter, not looser,
> without an owner decision. CI may use Ruff (`F401` and `F841` only), Knip and gitleaks. This changes the note in `ci.yml` that the
> repository has no linter, for these checks only.

It amends two decisions, and D-50 names them:
- **D-12:** the ceiling "`CLAUDE.md` 16,000" becomes "`AGENTS.md` 12,000 and `CLAUDE.md` 1,000". The total of 56,000 stays.
- **D-8:** both entry sets start with `AGENTS.md`, loaded through `CLAUDE.md`. The block that had to be identical in both files exists once.
  D-8 rejected `@` imports because they pulled in extra documents; this one import brings only the instruction text itself.

D-28 and D-37 are changed by the ops spec, not here.

**Files.** New: `process/context/{retirement-ledger.md, protected-paths.json}`, `process/archive/big-upgrade/`,
`api/tests/tooling_guards/test_repo_hygiene.py`, `web/knip.config.ts`, `.gitattributes`, `.gitleaksignore`. Edited: `ci.yml`,
`api/pyproject.toml` and lockfile, `web/package.json` and lockfile, `api/main.py` (docs addresses only), `process/development-protocols/master-planner.md` (section 12), `.gitignore`,
`.vc-installed-files`, the guards named above, the documents of C4 with their `.codex/` mirrors.
Untouched: `api/execution/`, every page router's output, every store's schema, `no_verdict.py`, all runtime data formats.

**Non-goals.** New features; refactoring for style or complexity; renaming packages, routes, storage keys or dataset ids; a
formatter; a version prefix for the API; a coverage target; new units or timers; a secrets rotation (unless C0 finds a real
leak: then rotate first).

## (i) What other documents must change

The sync rule (handover section 7) asks for this together with the spec, on every spec branch.

| Document | Change | When |
|---|---|---|
| Handover section 2 | "Step C, after Step 11 and 12C; C6 and C7 after ops h8". Row 11 at first, **row 12 since 23-12-26**, after Step Q | Done |
| Handover section 7 | "Every PR that adds something temporary adds a row to the retirement ledger" | Before the first build (C-Q4 approved) |
| Ops g2 | Backup covers the lake, `archive/` and `cache/attention/`; the drill opens the lake and compares trials | Done 22-12-26 (specs tree `741cf4ed`) |
| Governance draft and specs `README.md` | D-50; this file in the index | With this spec |
| Step 1 | T4: the wrong `disabled_reason` text | Done in the spec 23-12-26 |
| `MASTER-PLAN.md`, `current-state.md` | Step C as last row; "upgrade finished" at the close | First build PR; C8 |
| R1 PLAN | Its update of the two files above follows Wave 0 and keeps to the D-12 limits | Before R1 is built |

## (j) What was taken from the research, and what was not

The research is right on principles and on what it could measure. Its list of upgrade leftovers is not usable: its author
could not open the code and says so, and the names in the list are not in the specs either.

**Checked name by name against spec set r4 and `main`, three times by different readers:** `raw_ticks`, `raw_candles`,
`symbol_metadata_legacy`, `backfill_step_r_lakehouse.py`, `legacy_reader_shim.py`, `alerts_allowlist_step_o.json`,
`market_data_realtime`, `migrate_bitemporal_history.py`, `legacy_transform_adapter.py`, "Canvas-Render v1",
`/api/v1/user/workspace/config`, `legacy_backtest/`, `allow_dsr_p_value_override`, `validation_guards.json`, `/api/v1/ai/prompt`,
`migrate_legacy_notes.py`, `legacy_router.py`, `hyperliquid_legacy_adapter.py`, `live_rollout_allowlist.json`,
`portfolio_positions_v1`, `trade_blotter_legacy`, `backfill_v2_positions.py`, `legacy_momentum.py`. **None occurs in either.** So
its three "P0" overrides, among them a 48-hour bypass for live trading, do not exist and were never planned. This project has no
`/api/v1` routes; the string on `main` is only in addresses of outside providers. Two names come close to real files that must
stay: Step 2 has a permanent `transforms/pipeline.py`, and Step 1 has permanent `legacy_*` views.

| Research advice | Here | Why |
|---|---|---|
| Red lines: trials, knowledge times, decisions, kill switches, live state | Taken, extended to K1 to K12 | The best part of the research |
| Small removal-only PRs, baseline first, objective exit criteria, a planted mistake per check | Taken | |
| Rules with reasons; checks instead of prose | Taken, reasons as visible text | HTML comments are stripped |
| Delete 53 screenshots | Taken, times two, with their cause | It missed the second copy |
| `AGENTS.md` as a pointer to `CLAUDE.md`; rules in `.claude/rules/` | Turned around; not taken | Codex reads `AGENTS.md` and not `.claude/rules/` |
| Secret scan in CI; docs addresses off; route test | Taken, as a full route list | |
| Ruff with six rule groups, Vulture 80, deptry, jscpd, Skylos in CI | Only `F401` and `F841`; the rest once, by hand, or not | Measured: noise, or nothing to find |
| `npm audit`, `uv audit` weekly in GitHub Actions | `pnpm audit` on lockfile changes, Dependabot alerts | The only `package-lock.json` files are in the skill folders; scheduled workflows are forbidden by a guard |
| Knip with the given configuration and a suppressions file | Own configuration, no suppressions | The given one calls the chart library unused |
| pre-commit hooks, a link-checking service | Not taken | CI and an offline test do the work |
| Rewrite git history | Not taken | See C3. The research itself advises it only for a private repository |
| SQLite maintenance on a timer; `PRAGMA optimize` on open | Only on a measured need, never on ledgers | Nothing is deleted from append-only files |
| DuckDB copy-and-swap; own Parquet orphan removal | Not taken | No DuckDB files; a second lake deleter could remove files in use |
| `410 Gone` period for old routes | Not taken | One user, one web app, deployed together |
| tmpfiles rules, journal limits, unit hardening | In the ops spec already | Only checks here |

**How strong the evidence is.** The study of instruction files (arXiv 2602.11988) found no general gain in success and
over 20 % more cost. The growth study (2608.11095) is large, but its result on reasons next to rules comes from a
synthetic test. The study of outdated documents (2610.32578) is one repository of one author, who calls it exploratory;
35 of its 48 cases were logged on one day. They support shorter files. They do not prove any exact limit; the ceilings
in C4 are our choice, or D-12's.

## (k) Review log: the owner's agent on r2 (22-12-26)

| Point | Verdict | What r3 does |
|---|---|---|
| D-12 budget counts `CLAUDE.md` only; D-8 and D-12 change | Real | C4, C8, (h) |
| A program may load both instruction files | Worth checking, but harmless | C4: a check. Its fallback, two slim files, would not help such a program |
| Windows sentences between C4 and C6 | Real | C4 |
| 30-day wait for routes | Real | P3: its second option, so no counter is built |
| Hidden-route test checks the wrong thing | Mostly real | C8: a full route list. The hidden check stays, because other tests read the schema |
| A test may fetch `/openapi.json` | Real, one test | C1 |
| gitleaks and `fetch-depth` | Real | C8, C-G11 |
| `pnpm build` in CI | Checked by running it | C8: works offline and changes no tracked file |
| Wave 0 | Good idea; owner's choice | (e), C-Q6. The screenshots cost no tokens; the two documents do |
| One day of waiting after every merge | Real | Rule 6 |
| `xreader` not audited | Real | C0, C1, C-G7; `execution` added |
| Archive tags and personal details | Partly | C5. The branches are already public |
| `discover-context.mjs` does not leave out the archive | Not a problem | It never reads that folder. One test keeps it so |
| Fixed contract for the JSON comparison | Real | C0 |
| `vc-update` undoes the trimming | Real, and more | Rule 9: it would also replace the second skill folder by a link |
| `VACUUM` safety | Real | C7 |
| Pins are exact | Already so | Rule 3 says it |
| `pnpm-lock.yaml` near 500 KB | Not now: 135 KB | C8 |
| Full clone for the bundle | Real | C0 |
| Harmless commit for the sync test | Real | C-G9 |

## Owner decisions

**None open.** The owner approved option A on C-Q2 to C-Q6 on 22-12-26 at 18:06. The three GitHub settings of C-Q5 are
switched on since the same evening. This is not a go for building any step.

Also closed: C-Q1, update Next.js now: yes (PR #345). Not asked, because they are already settled: the 14-day hold (ops h8), no rewriting of git
history (no force-push), two skill folders (T17).

| # | Question | Approved |
|---|---|---|
| C-Q2 | Approve D-50 (section (h)), with its changes to D-8 and D-12? | A: yes. B: change it |
| C-Q3 | One instruction file: `AGENTS.md` full, `CLAUDE.md` importing it? | A: yes. B: keep two files and shorten both |
| C-Q4 | From the first build on, does every PR that adds something temporary add a ledger row? | A: yes, one line per item. B: Step C searches for them at the end |
| **C-Q5** | Turn on three free GitHub settings for this public repository now: secret scanning, push protection, Dependabot alerts? | **A: yes, all three.** B: only Dependabot alerts. C: none |
| **C-Q6** | Do Wave 0 before Step 1: shorten the two documents every planner session loads, and delete the 106 screenshot files? | **A: yes.** B: only the documents. C: leave both for Step C |

Later, not now: the deletion list of C0, whether `mysite-exec-paper` stays (T11), and the old data folder on the PC (C6).

## Sources (read 22-12-26)

- Owner's research "Post-Upgrade Repository Cleanup Blueprint" (22-12-26), and the two drafts this file replaces.
- Next.js advisory: https://nextjs.org/blog/CVE-2025-66478. Other advisories: output of `pnpm audit` on `web/pnpm-lock.yaml`.
- Claude Code memory files, imports, stripped comments, `AGENTS.md`: https://code.claude.com/docs/en/memory
- `uv audit` in preview: https://astral.sh/blog/uv-audit
- GitHub security features: https://docs.github.com/en/code-security/getting-started/github-security-features
- Debian 13 keeps `/tmp` in memory: https://www.debian.org/releases/trixie/release-notes/issues.en.html
- SQLite `VACUUM` in WAL mode: https://photostructure.com/coding/how-to-vacuum-sqlite/
- https://arxiv.org/abs/2602.11988 (abstract only), https://arxiv.org/html/2608.11095v1, https://arxiv.org/html/2610.32578v1
- The review of r2 by the owner's agent (22-12-26).
- Tools run on scratch copies of `main` 6e68b9db: Ruff, Vulture, deptry, Knip, jscpd, gitleaks 8.30 (first draft's author only),
  `pnpm audit`, the harness validators.
