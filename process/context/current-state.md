---
name: context:current-state
description: "Observed, timestamped state of the repo: commit, what runs, what is open and what is unverified. Rewritten in place, at most 8,000 bytes. Re-verify when stale."
keywords: current state, status, branch, commit, validators, baseline, ground truth, stale, verified, unverified, snapshot, live, host, known gaps
date: 24-12-26
---

# Current State

**Stamp:** `origin/main` `8fa7200b` (merge of PR #357), read 2026-12-24 ~15:30 UTC.

**Stale when** the stamp is not an ancestor of HEAD, or more than 10 commits landed since: `git log 8fa7200b..HEAD --oneline -- . ':(exclude)api/data/cache' | wc -l`.

**How to read it:** "read" = checked in git or on GitHub for this stamp. "reported" = taken from a merged report or from the owner or a session on the owner's PC, not checked again here. Older states, word for word: `process/archive/current-state-archived_*.md` (newest 22-12-26).

## Repository (read)

- Step 12A (#339, Hyperliquid account archive) is merged. It has nothing to archive until the owner writes an `accounts.json`; the `/portfolio` page is not built.
- One workflow, `ci.yml`, with three checks: `api — pytest (1/2)`, `api — pytest (2/2)`, `web — vitest, tsc, island build`. All three passed on `8fa7200b`. Code scanning runs through GitHub's own default setup, without a file.
- No data job runs on GitHub (D-36).
- Next.js is 15.5.31 since #345. `web/next-env.d.ts` is no longer tracked; `web/next-types.d.ts` must stay, CI's type check needs it.
- `decisions.md` holds D-0 to D-38, D-48, D-50, D-51 and D-53 (D-48 and D-50 added by R1; D-51 by Step Q E-1 PR 1). The other approved upgrade decisions are added by the first build PR that needs each (`planning/big-upgrade-map.md`). The next free number is D-54. Temporary items: `retirement-ledger.md`.
- Since 22-12-26: code scanning fixes (#349, #351, #353, #356), the Timeline answers 422 to an unknown narrative and CI fails when a page is missing from `route-inventory.ts` (#355), the narrative night run (#354, #357).

## What runs (reported, owner's PC)

- **Where:** the live checkout on the owner's Windows PC, reached over Tailscale only. Data sits outside the checkout, in `SCREENER_DATA_ROOT`. `scripts/pc-sync/sync-main.ps1` is the only thing that updates the checkout (D-37).
- **Scheduled tasks:** `mysite-api` (with the `FreshnessSupervisor` inside), `mysite-web`, `mysite-pair-collector`, `mysite-pair-archive`, `mysite-watch-api` (every 2 minutes, Telegram alert), `mysite-narrative-bot`, `mysite-attention-refresh` (daily 07:40 Brussels), `mysite-attention-voices` (hourly 01:30 to 06:30 since 22-12-26). `mysite-collector` (own X and Reddit accounts) exists and is paused.
- **Pages:** `/`, `/screener`, `/equities`, `/narrative`, `/regime`, `/bitcoin-context`, `/pairs`, `/onchain`, `/perp`, `/pair-trading`, `/system`.

| Part | State | Detail |
|---|---|---|
| Pair Trading | Complete and live; last bundle #317, last fixes #331. The owner's own test is still to come. | `process/features/pair-trading/pair-trading_CLOSEOUT_19-12-26.md` |
| Narrative | v4 weights live since 20-12-26 (#333). Night of 23 to 24-12-26: Reddit (50 subreddits), news (53 of 54 feeds) and GitHub (15 coins) saved; TikTok got 41 coins before Monid refused, so #357 lowers the hourly share to 40. Live weight 39 of 100; 45 of 69 coins can be scored. Most new sources count from about 01-01-27. | `process/features/narrative-mindshare/narrative_CLOSEOUT_20-12-26.md` (state of 20-12) |
| Hyperliquid history | Raw archive since 21-12-26 (#338, #340): bars, funding, hourly contexts. Backfill done, except full funding history (later, MF-1b). | `api/data/hl_archive.py` |
| Perp | Live. Model registry is empty, so it shows data and no signals. | `deploy/README.md` |
| Homepage direction | Live. No model settings and no readings are installed. | D-34 |
| Onchain, freshness system | Live | P12 and P13 in `process/MASTER-PLAN.md` |

## Big upgrade

Specs final, checked against each other and against `f6bd9a94` on 23-12-26. Built early: the Hyperliquid archive above, Step 12A's archive and V-0a's Binance option marks (`direction_option_marks`, every 4 h). **Step R phase R1** (branch `claude/step-r-r1-audit`): one audit (`api/data/reliability/`) runs before every write of provider data, refuses malformed rows or batches, keeps the last good value and counts each verdict in two new tables of `supervisor.sqlite3` (`audit_results`, `dataset_subsources`). `unit-shift`, `jump` and `shrunk` only count for now (shadow). Pandera 0.37.1 is a new dependency. DuckDB is pinned to 2.0.1 LTS (rules: `api/tests/data/test_duckdb_2_rules.py`). Live check 1 h and 24 h after the merge. **Step Q E-1 PR 1** (PR #363, agy): shared `web/e2e/test-base.ts`, `humanClick`/`humanHover` + `Anchor here` fix, 5 unlisted specs + `B2_E2E` mode, `e2e-inventory-guard`, D-51 recorded, `TQ-0` in `retirement-ledger.md`. No other step starts before the owner says go. Order, files and how to read them: `process/context/planning/big-upgrade-map.md`.

## Tests and validators

- **Ready to merge** = full api and web suites on the exact head, and all three checks green. A flaky test is fixed, never just run again.
- In the cloud container the full api suite takes about 29 minutes. Two tests fail there because of the container, not the code: `test_supply_archive::test_members_are_read_only...` and `test_fixture_seams::test_fake_x_cookie_recorder_reports_duplicate_ct0`.
- E2E, not part of CI: `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e --trace off <name>`. All 30 `web/e2e/*.spec.ts` files are listed (`e2e-inventory-guard` enforces inventory, skips, `retries: 0`, and `./test-base`); `pnpm --dir web test:e2e-selftest` verifies `test-base.ts`.
- Harness validators (22-12-26): 14 of 23 pass; the nine failures are older: `validate-context-discovery` (now only the `.agents/skills` copy, declined in T17), `-backlog-notes`, `-eval-coverage`, `-phase-plan-completeness`, `-phase-reports`, `-umbrella-state`, `-guide-sync`, `-skills`, `-risk-artifacts`.
- Planner entry set: every file is within D-12 since 24-12-26.

## Known gaps

- The PC starts its tasks at logon, so a power cut keeps the site down until someone logs on. An outside heartbeat (D-45) comes with the upgrade.
- `deploy/watch-api.ps1` can restart the API during its start-up of about 3 minutes (P19).
- No backup of the data folder is established yet; ops g2 in the upgrade does this.
- GDELT sometimes refuses; it is then asked again after 1, 2, 4, 8, 16 and 24 hours. `/evidence` on the Pair page takes 3 to 6 seconds.
- The site runs on plain http, so `crypto.subtle` and `navigator.clipboard` are missing in the browser: always give a fallback.
- GitHub secret scanning, push protection and Dependabot alerts are on since 22-12-26. The first package alerts are not worked through yet: see the repository's Security tab.
- The owner's PC may still hold a local branch that was never pushed, `claude/live-comparison-20261206` (2 commits, last seen 07-12-26). Ask the owner before any branch cleanup.
- Owner probes from October (screener batches, equities, data-integration tooling) were never reported back: UNVERIFIED.
- The X and Reddit collector is not live-ready: no live run and no firewall rule. See `process/general-plans/active/collector-identity-pool_02-11-26/`.

## Next

1. Owner: test Pair Trading; approve the extra YouTube and Farcaster channels; say when Step R phase R1 may start.
2. Narrative: on 25-12-26, check that TikTok gets every coin under the new hourly share.
3. First weekly calibration run on `main`: Sunday 27-12-26. First useful read-out after 18-01-27.
