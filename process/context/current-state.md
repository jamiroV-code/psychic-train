---
name: context:current-state
description: "Observed, timestamped state of the repo: commit, what runs, what is open and what is unverified. Rewritten in place, at most 8,000 bytes. Re-verify when stale."
keywords: current state, status, branch, commit, validators, baseline, ground truth, stale, verified, unverified, snapshot, live, host, known gaps
date: 22-12-26
---

# Current State

**Stamp:** `origin/main` `46970e2a` (merge of PR #347), read 2026-12-22 ~18:45 UTC.

**Stale when** the stamp is not an ancestor of HEAD, or more than 10 commits landed since: `git log 46970e2a..HEAD --oneline -- . ':(exclude)api/data/cache' | wc -l`.

**How to read it:** "read" = checked in git or on GitHub for this stamp. "reported" = taken from a merged report or from the owner or a session on the owner's PC, not checked again here. Older states, word for word: `process/archive/current-state-archived_*.md` (newest 22-12-26).

## Repository (read)

- Step 12A (#339, Hyperliquid account archive) is merged. It has nothing to archive until the owner writes an `accounts.json`; the `/portfolio` page is not built.
- One workflow, `ci.yml`, with three checks: `api — pytest (1/2)`, `api — pytest (2/2)`, `web — vitest, tsc, island build`. All three passed on `6e68b9db`. `46970e2a` was red because of an extra workflow file for code scanning; the PR that wrote this line removes it. Code scanning runs through GitHub's own default setup, without a file.
- No data job runs on GitHub (D-36).
- Next.js is 15.5.31 since #345. `web/next-env.d.ts` is no longer tracked; `web/next-types.d.ts` must stay, CI's type check needs it.
- `decisions.md` ends at D-38. D-39 to D-50 are approved and kept in the governance draft on the spec branches; each is added here with the first build PR that needs it.

## What runs (reported, owner's PC)

- **Where:** the live checkout on the owner's Windows PC, reached over Tailscale only. Data sits outside the checkout, in `SCREENER_DATA_ROOT`. `scripts/pc-sync/sync-main.ps1` is the only thing that updates the checkout (D-37).
- **Scheduled tasks:** `mysite-api` (with the `FreshnessSupervisor` inside), `mysite-web`, `mysite-pair-collector`, `mysite-pair-archive`, `mysite-watch-api` (every 2 minutes, Telegram alert), `mysite-narrative-bot`, `mysite-attention-refresh` (daily 07:40 Brussels), `mysite-attention-voices` (hourly 01:30 to 06:30 since 22-12-26). `mysite-collector` (own X and Reddit accounts) exists and is paused.
- **Pages:** `/`, `/screener`, `/equities`, `/narrative`, `/regime`, `/bitcoin-context`, `/pairs`, `/onchain`, `/perp`, `/pair-trading`, `/system`.

| Part | State | Detail |
|---|---|---|
| Pair Trading | Complete and live; last bundle #317, last fixes #331. The owner's own test is still to come. | `process/features/pair-trading/pair-trading_CLOSEOUT_19-12-26.md` |
| Narrative | v4 weights live since 20-12-26 (#333). #334 to #337 and #341 to #344 merged: Reddit and TikTok through Monid, Bybit and OKX open interest, coverage table, coins outside the tracked exchanges stay in with a tag. On 22-12-26 live weight was 39 of 100, from 5 of 13 sources; the others are new and still collecting. | `process/features/narrative-mindshare/narrative_CLOSEOUT_20-12-26.md` (state of 20-12) |
| Hyperliquid history | Raw archive since 21-12-26 (#338, #340): bars, funding, hourly contexts. Backfill done, except full funding history (later, MF-1b). | `api/data/hl_archive.py` |
| Perp | Live. Model registry is empty, so it shows data and no signals. | `deploy/README.md` |
| Homepage direction | Live. No model settings and no readings are installed. | D-34 |
| Onchain, freshness system | Live | P12 and P13 in `process/MASTER-PLAN.md` |

## Big upgrade (Steps R, O, 1 to 12, C)

Specs only, except the Hyperliquid archive above, and Step 12A's archive, which were built early. **Nothing else starts before the owner says go.** First build: Step R, phase R1. Only R1 has a PLAN; no other PLAN is written without the owner's approval. No owner decision is open.

Start at `process/research/specs/quant-upgrade-handover_14-12-26.md` on branch `claude/quant-step1-specs` (the same specs folder is on all spec branches). Step C (cleanup) is last; its Wave 0, which shortened this file, is the only part done early.

## Tests and validators

- **Ready to merge** = full api and web suites on the exact head, and all three checks green. A flaky test is fixed, never just run again.
- In the cloud container the full api suite takes about 29 minutes. Two tests fail there because of the container, not the code: `test_supply_archive::test_members_are_read_only...` and `test_fixture_seams::test_fake_x_cookie_recorder_reports_duplicate_ct0`.
- E2E, not part of CI: `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e --trace off <name>`. `narrative.spec.ts` is outside the default list and needs its own config.
- Harness validators (read, 22-12-26): 14 of 23 pass. The nine failures are older than this file: `validate-context-discovery`, `-backlog-notes`, `-eval-coverage`, `-phase-plan-completeness`, `-phase-reports`, `-umbrella-state`, `-guide-sync`, `-skills`, `-risk-artifacts`.
- Planner entry set: this file and `MASTER-PLAN.md` are within D-12. `north-star.md` (6,629 of 6,000) and the router part of `all-context.md` (7,708 of 7,000) are over their own limits; the total is within 56,000.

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
2. Narrative: check the first full Monid night on 23-12-26, and GitHub's first data after the night of 23 to 24-12-26.
3. First weekly calibration run on `main`: Sunday 27-12-26. First useful read-out after 18-01-27.
