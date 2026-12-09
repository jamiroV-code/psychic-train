# Phase 06 - Unlock and Supply Archive and Evidence: phase report

Plan: `process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_PLAN_16-11-26.md`
Umbrella: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
Phase status: ✅ VERIFIED 09-12-26. Stage 1 ✅ VERIFIED (owner 2026-11-28; code `31fbc4aa`); Stage 2a ✅ VERIFIED (owner 2026-12-08; PR #265 merged `5155165c`); Stage 2b ✅ VERIFIED (owner preview "works" 2026-12-08/09; PR #271 merged `5c83316e`).

This file has one section per stage (plan, "Report destination"): Stage 1, Stage 2a, Stage 2b, then the phase close.

---

# Stage 1 - curated schedule file, daily archive, page watcher, XRPL check, supply snapshot (UPDATE PROCESS, 28/29-11-26)

## 1 Task ID

pair-trading phase-06-supply, Stage 1 (inner loop step 7, UPDATE PROCESS). Branch `claude/pair-trading-p06-supply-s1`, worktree `C:/Users/jamir/Documents/my_site-pair-trading`, base `2d8734ac` (Phase 03 head on the merged new-UI base; E1: `git diff --stat ffc3ee90..2d8734ac -- api web deploy` empty). Code certified `31fbc4aa` (EVL Run 4); process head before this step `58bc85ec`.

## 2 Outcome

complete - every Stage 1 checklist step (S1-0 to S1-H6) done except S1-G3 (batches B02-B08 continue past Stage 1 by design) and S1-H7 (post-merge, owner HARD STOP, not part of acceptance). Curated batches B01 and B01b approved (11 entries, 11 effective); two consecutive real archive days on the pilot cache root (S1-H4, S1-H5); independent review findings closed; EVL Run 3 PASS_WITH_CONCERNS at `2477968a`, then EVL Run 4 PASS at `31fbc4aa` (manual re-check list), concerns closed in this step. Owner confirmation 2026-11-28: "Confirmed: close Stage 1 (after item 2's fix, if chosen, passes its review)"; item 2 (visible-text watcher fingerprint) and every later fix, including the WhiteBIT manual re-check list, passed independent review with no open findings. Stage 1 is accepted (✅ VERIFIED for Stage 1); Stage 2 is pending. Next phase (owner 2026-11-28): Phase 04 - Pair view.

## 3 Summary

Scope delivered:

- Curated unlock-schedule file `api/data/pair_trading/unlock_schedules/<coin_id>.json` (format 1, decision 16) with validator and reader `unlock_schedules.py` and review script `pair_trading_unlock_review.py` (`show`, `approve`, `check`); approval per entry with a content hash; only approved entries whose hash matches are effective (P06-12).
- Rate entry type (CR-P06-RATE, owner 2026-11-27, REF 12.5): a percentage-stated issuance is stored as rate, base, rule and found-on date with quoted text and no token count; a staked or other base amount only as the page states it (`stated_base`, quoted and dated), never with a total-supply base (P06-18, S1-A7, `81f53410`).
- Immutable daily archive `supply_archive.py`: first write wins, members read-only after the link, a skipped day is a gap, no rewrite of a past day (C-11, C-17).
- Supply-input snapshot (REF 16 row 1, `coingecko-supply`): hourly collector job `supply_inputs_coingecko.py` through the shared Demo-key client `coingecko_client.py` (header key, `budget.acquire` / `budget.report`, REF 16.3 failure states) and the DPAPI store `coingecko_store.py` (24 h stale line, 48 h prune); row 4 coin profile `coingecko_coin_profile.py` (daily refresh, newest copy per coin). The daily one-shot reads the newest row-1 snapshot and makes no CoinGecko call (P06-16).
- XRPL escrow evidence check `onchain_xrpl_escrow.py` (`xrplcluster.com`, Ripple's 20 accounts): `matches`, `differs`, `no-onchain-counterpart`, `onchain-only`; never edits the curated file (P06-14).
- Cited-page watcher `unlock_page_watch.py`: status, `ETag` / `Last-Modified` and a visible-text fingerprint only (CR-P06-WATCH-TEXT, `hash_kind`), robots and per-host pacing, no body or text written (P06-13, P06-19); a manual re-check list `manual_recheck` on the `unlock-page-watch` row (CR-P06-MANUAL-RECHECK): a listed URL is never requested (also not as a redirect target), raises no daily item and is re-checked by hand in the next curation batch; delisting gives a baseline. Listed today: `https://whitebit.com/wbt`.
- Daily one-shot `api/scripts/pair_trading_archive_supply.py` (`--dry-run`, `--review`; exit precedence 1, 3, 2, 0) and owner-PC files `deploy/pair-trading/start-pair-archive.ps1`, `register-archive-task.ps1`, `README-archive.md` (12:00 local, `StartWhenAvailable`; not run by any worker).
- `sources.json` rows `curated-unlock-schedules`, `unlock-page-watch` (with `manual_recheck`), `xrpl-escrow`, `coingecko-supply`, `coingecko-coin-profile`, `defillama-emissions` (rejection record); R-1 own lines in the sources-gate test; R-4 append (`UNLOCK_STAGE1_JOB_FACTORIES`); T-P06-1 (`record_status(ok=True, reason=...)` keeps the caller's reason).

Owner decisions (with dates):

| Decision | Date | Content |
|---|---|---|
| Supply input, `retain_raw`, run time; DefiLlama rejected | 2026-11-17 | CoinGecko `/coins/markets` with a free Demo key (`PAIR_TRADING_COINGECKO_DEMO_KEY`); `retain_raw` no; 12:00 local with catch-up; DefiLlama emissions file rejected |
| Unlock source, watcher, on-chain checks, AC-15 dating, XRPL server, XRP in B01 | 2026-11-18 | Curated schedule file from each project's own documents, per-entry approval; page watcher yes; XRP escrow check first; `xrplcluster.com` approved (`s2.ripple.com` fallback only); XRP in B01; "changed on the date we found it" accepted (B-11 resolved) |
| O-10 / O-11 (CoinGecko, Phase 02) | 2026-11-19 | Demo key in the header (set as a Windows user variable); 9,500 calls per UTC month on the `api.coingecko.com` ledger row |
| O-CG-STORE, O-CG-ENC | 2026-11-20 | Current values refreshed daily, `stale` past 24 h, row-1 snapshots pruned after 48 h, newest profile only; DPAPI per-user encryption |
| O-17 / O-18 | 2026-11-20 | Owner-PC steps by hand from the Stage 1 branch on the pilot cache root; scheduled-task registration after the merge (S1-H7) |
| B01 approvals | 2026-11-27 | "Approve all four as proposed" (dogecoin, tron, whitebit, ripple); ETH moves to the rate type; BTC, BNB, HYPE, LINK to B01b. BNB "Approve all three as proposed" (approved directly, `e98320e3`) |
| CR-P06-RATE (rate type with `stated_base`) | 2026-11-27 | Percentage issuance stored as a rate row; staked base stored only as the page states it |
| B01b approvals | 2026-11-28 | bitcoin, chainlink, solana, near, ethereum "Approve all five as shown"; hyperliquid "Approve as proposed"; B01 re-check rows (dogecoin, tron, ripple, whitebit) re-approved (`d8a05351`) |
| HYPE readable-page correction | 2026-11-28 | The Hyper Foundation genesis post, recorded `unreadable-bot-check` on 27-11, answered 200 on 28-11; the corrected entry (outcome `no-schedule-stated`, still `no-schedule-published`) was shown again and approved |
| LINK as rate row | 2026-11-28 | chainlink stored as a rate row (B01b) |
| O-P06-QUOTE (CR-P06-QUOTE, stat-card quote rule) | 2026-11-28 | A stat-card figure is quoted as value and label joined by one space in display order; the ETH entry stays as approved (REF 12.5) |
| O-P06-WATCH-TEXT (CR-P06-WATCH-TEXT) | 2026-11-28 | The watcher fingerprints only the page's visible text and stores no text (REF 12.1) |
| O-P06-B01B | 2026-11-28 | No extra two-day test for the six B01b coins |
| O-P06-XRP-ONCHAIN | 2026-11-28 | XRP escrow dates stay on-chain evidence only; Ripple's own statements researched later (backlog B-k) |
| O-P06-S1-CONFIRM | 2026-11-28 | "Confirmed: close Stage 1 (after item 2's fix, if chosen, passes its review)" |
| O-BL-OWNER | 2026-11-28 | Decided by Main as contract coordinator: the status reason on the panel belongs to Phase 06 Stage 2 (backlog B-l) |
| WhiteBIT watcher (CR-P06-MANUAL-RECHECK) | 2026-11-28 | "Mark whitebit.com/wbt as 'not watchable' (no daily items); the next curation batch re-checks it by hand" (built as the `manual_recheck` list, outcome `manual-recheck`, `f430a3d9`, `31fbc4aa`; REF 12.1 `1c4d25df`, `bdf96531`) |
| Next phase | 2026-11-28 | Phase 04 - Pair view (not Phase 06 Stage 2) |

Validation before build: PVL Stage 1 written 18-11-26 (CONDITIONAL); refresh F2 (20-11-26, CoinGecko rows 1 and 4), re-check F3 (20-11-26, O-CG-STORE / O-CG-ENC), correction F4 (20-11-26, O-17 / O-18), refresh F5 (27-11-26, merged base: Gate PASS `2d8734ac`, C1 and C3 closed, owner pre-authorized EXECUTE on a PASS). The rate type had its own pre-build validation (REF 12.5 at `1a6d14fd`), PASS per Main, before S1-A7.

### Stage 1 B02

Batch B02 (S1-G3), curated 2026-12-08 by worker CurateB02 (Opus) from each project's own pages only. Owner 2026-12-08: "approve B02 as ticked". `approve --batch B02 --on 2026-12-08`; `check` 21 entries, 0 problems, 21 effective.

- Membership: all 10 coins are in the universe snapshot of 2026-12-06. TON is now listed as symbol GRAM (`the-open-network`; ton.org: "The coin was also known as Toncoin"); the entry carries `GRAM`.
- Approved: litecoin (continuous-emission, 1,314,000 LTC/yr), avalanche-2 (rate row, rule only), bittensor (continuous-emission, 1,314,000 TAO/yr), hedera-hashgraph (has-schedule, 2026-Q4 releases 4,017,764,000 HBAR in three events), ethena (has-schedule, 16 monthly core-contributor tranches of 93,750,000 from 2026-12 to 2028-03), the-open-network (no-schedule-published), aave (no-schedule-published), sui and ondo-finance (not-yet-researched: amounts only in charts or a cumulative API), uniswap.
- Changed by the owner: uniswap from a 2% rate row to `no-schedule-published`. Reason: the 2% is a governance-controlled cap, and no minting is documented. Kind `one-off` confirmed for the HBAR and ENA events. The ENA entry records only the core contributors' share; the investors' share is shown only in the chart (noted in its `recipient_label`).
- Hosts added to `unlock-page-watch`: aave.com, blog.ton.org, blog.uniswap.org, build.avax.network, docs.ethena.fi, docs.ton.org, ethena.fi, hederacouncil.org, ton.org, www.bittensor.com.

## 4 Files changed

- Code: Stage 1 registry rows only (forbidden-path `git diff --stat 2d8734ac..31fbc4aa` empty at every EVL run; 51 changed files, all `i/lf`). Shared entry files by own lines only: `sources.json` (six rows; `manual_recheck` on `unlock-page-watch`), `test_sources_gate.py` (R-1), `collector_jobs.py` and `test_collector.py` (R-4), `sources.py` (T-P06-1: the success-branch reason line plus the `record_status` docstring note, comment only).
- Process (this step): this report (Stage 1 section); the Phase 06 plan (status, S1-G1 and S1-H6 ticked, Phase Loop Progress, Resume handoff); the umbrella (status line, Program Status Table, Resume handoff, Current Execution State); the registry (status line, Phase 06 Stage 1 status and handoffs, T-P06-1 wording).
- Not staged: `web/e2e/.pair-trading-manifest.json` (untracked E2E output; backlog B-a).

## 5 Commits

Code commits on `claude/pair-trading-p06-supply-s1`:

| SHA | What |
|---|---|
| `cf2ced21` | S1-A validator, review script |
| `9c26a075` | S1-B archive store |
| `ef5737d8` | S1-C / S1-CG1 client, DPAPI store, row-1 projection |
| `29c0a354` | S1-D XRPL escrow reader |
| `0b5bcb57` | S1-E page watcher |
| `5eabb195` | S1-F one-shot, launcher, task script, README |
| `2befcf57` | S1-G0 sources rows, R-1 own lines |
| `7fb3d4a8` | S1-CG2 row-1 and row-4 jobs, R-4 append |
| `01dfccac` | S1-G2 B01 approved, watch-row hosts |
| `81f53410` | S1-A7 rate type |
| `e98320e3` | BNB approved |
| `d8a05351` | B01b approved, B01 re-check rows |
| `8e378a7a`, `ebdaed6f`, `f95d8a54` | review M1, L1, L2, N1 |
| `250ba9b6` | visible-text fingerprint (CR-P06-WATCH-TEXT) |
| `2cc77cf6`, `21e07263` | watcher charset Lows |
| `8fedce69` | refused-day status noise |
| `e2f377ef` | T-P06-1 |
| `5cbc8908` | watcher visibility (status reason, exit 2 for refused/failed/robots) |
| `f430a3d9` | manual re-check list, `whitebit.com/wbt` listed |
| `31fbc4aa` | review fix: a listed URL is never requested as a redirect target |

Certified code SHA `31fbc4aa`. Process commits include `0b6aff63`, `f6442ae1`, `923c5172`, `b2bbf8f8`, `a318ff0a`, `c2db4fa6`, `62827155`, `f00c3143`, `747ff492`, `0f07ae2f`, `1c4d25df`, `945fa020`, `bdf96531`, `58bc85ec`, and this report's commit (by Main). Nothing pushed; no PR.

## 6 Tests run

Baseline (Phase 03 EVL, merged world): pytest 4817 / 15 / 8 (`689dfc97`); vitest 810 in 82 files; `tsc`, `build:islands`, `next build` rc 0; E2E `pair-trading-screen pairs screener narrative contrast perp perp-label-scope` 91 passed + flake `narrative.spec.ts:192`.

| Run | Command | Result | UTC | SHA |
|---|---|---|---|---|
| Exit Gate | targeted Stage 1 pytest list / full pytest | 492 passed, 1 skipped, 4 deselected / 5087 passed, 16 skipped, 11 deselected, 0 failed | 28-11 07:39-08:15 | `d8a05351` |
| EVL Run 1 (A) | targeted / `check` / full pytest | 492/1/4; 11 entries, 11 effective; 5087/16/11, 0 failed | 08:21-08:58 | `b2bbf8f8` |
| EVL Run 1 (A) | vitest / `tsc` / `build:islands` / `next build` | 810 in 82 files / rc 0 / rc 0 / rc 0 | 08:24-08:27 | `b2bbf8f8` |
| EVL Run 1 (A) | E2E `pair-trading-screen pairs screener narrative contrast perp perp-label-scope` | 92 passed, 0 failed (flake `:192` passed) | 08:58-09:05 | `b2bbf8f8` |
| EVL Run 2 (B) | targeted / `check` / full pytest | 496/1/4; 11 effective; 5091/16/11, 0 failed | 09:06-09:39 | `923c5172` |
| EVL Run 3 | targeted / `check` / full pytest | 525/1/4; 11 entries, 0 problems, 11 effective; 5120/16/11, 0 failed | 13:07-13:42 | `2477968a` |
| EVL Run 4 | targeted / `check` / full pytest | 531/1/4; 11 entries, 0 problems, 11 effective; 5126/16/11, 0 failed | 19:58-20:33 | `31fbc4aa` |
| EVL Runs 1-4 | forbidden-path diff; own-line diffs; `git diff --check`; eol; E13; archive ignored; manifest unstaged; four validators | empty; added lines only; clean; all `i/lf`; 0 hits; yes; yes; rc 0 each | - | each run |

Hand runs on the owner's PC (pilot cache root `C:/Users/jamir/Documents/my_site-pair-trading-cache`, owner's E6 exception, O-17/O-18):

- S1-H3 (27-11-26): universe snapshot copied from the live cache with Main's approval (SHA-256 `836df311…` before and after; as_of 2026-11-11, 74 eligible). Collector 20:43:27Z-22:18:06Z: row 1 fetched 21:03:46Z and 22:12:34Z (74 coins, ok); row 4 two chunks of 4 coins; no Demo-key failure; Phase 02's weekly identity probe also ran. Pilot ledger 22:18Z: `api.coingecko.com` 4/50 per 60 s, month 314/9,500 (10 from rows 1 and 4, the rest from Phase 02's identity probe). `-m integration` pins (rows 1, 4, XRPL): 3 passed.
- S1-H4, day 1 (2026-11-27, 22:18:55-22:20:20Z): exit 0, 11 members, no flag. Curated 4 approved and effective, 70 not yet researched, 0 invalid; supply snapshot 383 s old, 74 coins, 21 without maximum supply; XRPL ledger 108614661, 99 escrows, `complete`, 32 `onchain-only` dates; watcher 6 URLs fetched, 0 review items; `gaps()` [] for all four sources.
- S1-H5, day 2 (2026-11-28, 00:07:29-00:09:43Z): short collector run first (row-1 snapshot 00:06:43Z; ledger month 315/9,500); exit 0, 11 members; curated schedules byte-identical to day 1; XRPL ledger 108616319, 99 escrows; day-1 files re-hashed unchanged and read-only; `dates()` 2026-11-27 and 2026-11-28, `gaps()` [] for all four sources. Watcher (before the visible-text fingerprint): 5 URLs `changed`, 1 unchanged.
- EVL read-only check of the pilot archive: every member SHA-256 equals the S1-H4/S1-H5 tables; both `supply_inputs.json` decrypt (same Windows user) to `ok` with 74 records.
- Visible-text live check (owner's exception, 28-11-26 12:32-12:36Z): both TRON pages, the Dogecoin FAQ and the Ripple escrow page have stable visible-text hashes; `whitebit.com/wbt` does not (live WBT price block in the visible text), which led to the manual re-check list.

## 7 Tests NOT run

- E2E, vitest and builds after `b2bbf8f8`: `b2bbf8f8..31fbc4aa` changed no `web/` file (EVL Runs 2-4).
- Integration-marked tests in the EVL runs (deselected; no live network). They ran once at S1-H3.
- Two-day archive test for the B01b coins (owner: not needed, O-P06-B01B).
- No real archive day yet with the manual re-check list (first one 2026-11-29 or later; covered by the three/four-day one-shot test).
- S1-H7 (registered task, deployed cache root): post-merge, owner only.

## 8 Deviations

- Keyword-only additions to planned signatures (E10, plan Execution Record); extra watcher outcome `checked-schedule-unchanged`; read-only archive members; same-host `robots.txt` redirects only; XRPL `not-effective-yet` still writes `check.json`.
- Rate type (S1-A7) added mid-stage after CR-P06-RATE, with its own pre-build validation.
- Watcher fingerprint changed from raw-body hash to visible text (CR-P06-WATCH-TEXT) after the day-2 noise; first run after the change is a baseline per URL.
- The owner's "not watchable" for WhiteBIT is built as a new outcome `manual-recheck`, not the existing `not-watchable` (which is the result of a request and counts as a check); a listed URL gets no request.
- T-P06-1 edited a Phase 01 file (`sources.py`) by transfer: one behaviour line plus the `record_status` docstring note (comment only); the registry entry is amended in this step to name both.
- Hand runs on the pilot cache root, not the deployed one (O-17/O-18).

## 9 Blockers

- No blocker. Owner confirmation 2026-11-28 (O-P06-S1-CONFIRM), its condition met (item 2 review clean).
- Review closure: P06S1Review of `2d8734ac..d8a05351` (0 Critical, 0 High): M1 (curated step outside the per-step guard) `8e378a7a`; L1 (validator-only base could be a record without validators) `ebdaed6f`; L2 (redirect paced by the wrong host's pacer) `ebdaed6f` / `8e378a7a`; N1 (from the M1 fix: first-write-wins members written empty after a curated failure) `f95d8a54`. Review of `250ba9b6`: no Critical/High/Medium; Low (no-charset decoding) `2cc77cf6`. Review of `250ba9b6..7bea6b6f`: charset Low `21e07263`, visibility gap `5cbc8908`; refused-day status noise (Main's decision) `8fedce69`; T-P06-1 (success reason dropped) `e2f377ef`. Review of `f430a3d9`: no Critical/High/Medium; redirect into a listed URL `31fbc4aa`. No open finding.
- EVL concerns: S1-G1 untick (closed: ticked in this step); T-P06-1 registry wording "one line" vs the docstring edit (Runs 3 and 4; closed: registry amended in this step, comment only).

## 10 Follow-up

Known gaps (recorded, not hidden):

- The six B01b coins (and the B01 re-check rows of `d8a05351`) are first archived on 2026-11-29; no archive day before that holds them.
- `whitebit.com/wbt` is on the manual re-check list (owner 2026-11-28): the daily watcher does not check it; the next curation batch re-checks it by hand (S1-G3). Question closed.
- The status reason is not shown on the status panel (only in the status file and log); Stage 2 owns it (B-l, O-BL-OWNER).
- The pilot budget ledger keeps only the current window, so the peak rolling minute of the hand runs is not recorded.
- The CoinGecko month count (314, 315 / 9,500) includes Phase 02's weekly identity probe calls, not only rows 1 and 4.
- The ETH rate row's base depends on a stated staked total ("44,188,630 Total ETH staked") checked 2026-11-27.
- S1-H7 (post-merge, owner HARD STOP, backlog B-h): once the deployed code contains Phase 02 and Stage 1 and the B-h launcher gives the collector and archive the same code and cache root, the owner copies the pilot archive folders into the deployed cache root and registers the archive task.
- S1-G3: batches B02-B08 (and review-only batches for watcher, manual re-check and XRPL items) continue after Stage 1; XRP current statements in a later batch (B-k).
- Next phase (owner 2026-11-28): Phase 04 - Pair view. Phase 06 Stage 2 later in the default order.

## 11 Context cost

Files loaded in this step: the Phase 06 plan (header, S1-G/S1-H checklist, Phase Loop Progress, Resume handoff, Execution Record, EVL runs 1-4, owner answers, WBT record), the Phase 02 report (format), the umbrella (status table, Resume handoff, Current Execution State), the registry (Phase 06 section, shared entries), the backlog folder listing, validator scripts. Approximate tokens: unmeasured (about 90k). Tools: read, bash, grep, edit, write.

---

## Closeout Packet (Stage 1)

1. Selected phase plan path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_PLAN_16-11-26.md`
2. Stage status: Stage 1 ✅ VERIFIED (accepted; owner 2026-11-28; code `31fbc4aa`); phase stays below VERIFIED until Stage 2.
3. What green proves: the curated file validates and only approved, hash-matching entries are effective; the archive writes each day once and never rewrites; CoinGecko calls go through the ledger with the key in the header only, stored encrypted, stale past 24 h, pruned at 48 h; the XRPL check and the watcher record evidence without editing the curated file; a manually listed page is never requested; two real consecutive days exist on the pilot root. It does not prove any measure, revision view or drawer block (Stage 2), nor the registered daily task (S1-H7).
4. Regression status:

```
Regression: earlier phases and /pairs — PASS
Command: UV_FROZEN=1 uv run --project api pytest api/ -q (5126 passed at 31fbc4aa); pnpm test:e2e pair-trading-screen pairs screener narrative contrast perp perp-label-scope (92 passed at b2bbf8f8, no web change since)
Result: no failure; forbidden-path diff empty; shared entry files changed by own lines only
```

5. Outside this stage: S1-H7 (B-h); S1-G3 batches; status reason on the panel (B-l, Stage 2); Stage 2.
6. UPDATE PROCESS: this section is that step; done.
7. Next: Phase 04 - Pair view (owner 2026-11-28), its own RESEARCH / PLAN-SUPPLEMENT / PVL loop.
- Model: all Stage 1 work ran on Opus (owner forbids Fable).

---

# Stage 2a - unlock measures, kinds, revisions, coverage, status reason, drawer block (UPDATE PROCESS, 08-12-26)

1. **Task ID:** pair-trading phase-06-supply, Stage 2a. Branch `claude/pair-trading-p06s2a-drawer`, merged by PR #265 as `5155165c`.
2. **Outcome:** complete. Owner User Confirmation 2026-12-08 "works": seed-data preview and real-data preview with the B02 data.
3. **Summary:** S2R-5 steps 3-9 + 13 and the granted `SourceStatus.reason` (closed codes via `sanitize_pair_trading_reason`): measures, kinds (`KindCode`), revisions with stated archive gaps and `last_archive_on`, coverage, status reason on the panel (B-l), drawer block, seeder and E2E. Plan sections: Validate Contract (Stage 2a) and EVL + Review (Stage 2a).
4. **Commits:** Stage 2a commits up to PR #265 merge `5155165c`; review fixes `0b70da4a` (R-1, `last_archive_on` shown), `d9a560ea` (R-2, `gap_days` counts only missing archive days); CI fix `cb4bcc91` (off-Windows skip for the supply seed, DPAPI; review PASS).
5. **Tests:** EVL gates 1-7 once (plan, EVL + Review): targeted pytest 120, guards + no-verdict 62, `api/tests/pair_trading` 991 passed / 1 skipped / 8 deselected, vitest 36, `tsc`, `build:islands` + `next build`, E2E `pair-trading-supply pair-trading-screen` 28 passed; CI on main green at `5155165c`. Gate 8 owner preview: done 2026-12-08.
6. **Deviations:** D-P06S2a-1, `web/playwright.config.ts` testMatch line (granted); display pin `SCOPE_CR` -> `SCOPE_CG` (granted Q8).
7. **Open (Low):** the supply E2E spec has no off-Windows skip, so it runs only locally on Windows (CI skips the seed, not the spec); backlog note `supply-e2e-off-windows-skip_NOTE_08-12-26.md`. R-3 (Low): gate 4 vitest paths need `web/`-relative form.
8. **Related facts:** batch B02 merged `95672a31` (PR #264): 10 coins; HBAR 3 and ENA 16 events; UNI no schedule published; SUI and ONDO not yet researched; TON symbol now GRAM; review label fix `efc949d3`. PR #263 merged `e87ff03f`. Budget-file fix PR #266 merged `832b1ba5` (`REPLACE_RETRY_S` 10 s atomic, `LOCK_STALE_S` 15 s; cause: an outside process held the `_budget` file > 2.6 s [INFERENCE: scanner/indexer]); collector restarted 2026-12-08 18:16Z on the live checkout at `832b1ba5`. The collector task shows "Ready" by design (the hidden launcher exits); an earlier note that it was not running was wrong. Archive gap 2026-11-29..2026-12-06 is permanent (stated as a gap, never filled).
9. **Stage 2b:** closed 09-12-26 (section below).
10. **Next (at the time):** Phase 08 (owner choice 2026-12-08), RESEARCH.
- Model: Opus only.

---

# Stage 2b - Bybit borrow, CoinGecko public treasury (row 8), evidence block (UPDATE PROCESS, 09-12-26)

1. **Task ID:** pair-trading phase-06-supply, Stage 2b (CR-P06-2B). Branch `claude/pair-trading-p06s2b`, PR #271 merged as `5c83316e`; PR head `995acebd` CI green; CI on main green.
2. **Outcome:** complete. Owner User Confirmation 2026-12-08/09 "works" (preview on a data copy; borrow and treasury read "not collected yet", as expected before the first real run).
3. **Summary:** `bybit-margin` borrow adapter (daily, keyless, existing `api.bybit.com` share) and forward sample store; CoinGecko row 8 public treasury (`/{entity}/public_treasury/{coin_id}`, companies and governments) as a collector job; evidence block in the coin drawer; seeder and E2E. `okx-margin` rejected (OKX API Agreement 9.4). Plan sections: Validate Contract (Stage 2b), EVL + Review (Stage 2b).
4. **Commits:** execute `7af2a9db`..`85996655` (10 commits, strict TDD, red first each step); EVL + review fixes `12d7c0a9` (Bybit reasons mapped to closed codes), `4bcaadbe` (row 8: only a 4xx or an empty list = "not covered"; 5xx / no answer retried next run), `3407e2cf` (mutation tests).
5. **Tests:** targeted 204 passed / 1 skipped; guards + no-verdict 72; `api/tests/pair_trading` 1161 passed / 1 skipped; vitest 963 in 101 files; `tsc`, `build:islands`, `next build` rc 0; E2E 42 passed. Mutation testing: 31 mutants, all killed after the fixes. EVL + review: PASS.
6. **Flakes outside the diff:** `pair-trading-screen` "filter by narrative" E2E failed once under load (passes alone and on re-run). Linux CI `test_budget_processes.py::test_two_processes_never_jointly_exceed_the_share` failed once, passed on re-run (budget code changed in PR #266; backlog note `budget-processes-flake_NOTE_09-12-26.md`).
7. **Owner-PC probes (Main, 2026-12-08 22:08Z, live cache root, one call each):** `bybit-margin` universe 72, listed 51, borrowable 51, allow-list missing []. `coingecko-treasury` `bitcoin/companies` 200, fields as pinned (plus `total_current_value_usd`, `market_cap_dominance`).
8. **Deviations (accepted at review):** store key `coin__entity` (no `:` on NTFS); one `test_universe_router.py` line (R-1 route inventory, shared entry); two files edited by string replace, whole-file diffs verified. Row 8 covers only bitcoin, ethereum, solana, binancecoin (the documented coins); others read "not covered".
9. **Live:** sync-main to `5c83316e` 2026-12-09 00:44; collector restarted 2026-12-09 00:00Z (single instance, heartbeat ok). First real borrow archive expected 2026-12-09 12:00.
First live data: <pending>
10. **Not built (no approved source):** B-1 staking, B-2 exchange balances, B-4 labelled transfers, B-5 buyback/burn. `okx-margin` rejected.
11. **Open (Low):** supply E2E spec has no off-Windows skip (`supply-e2e-off-windows-skip_NOTE_08-12-26.md`, still open); budget-processes flake note (investigate if it recurs).
- Model: Opus only.

---

# Phase 06 close (09-12-26)

Phase 06 ✅ VERIFIED: Stage 1 (28-11-26), Stage 2a (08-12-26), Stage 2b (08/09-12-26), each with owner User Confirmation, EVL PASS and CI green on main. AC-13 to AC-16 proven at the decided scope (unlocks, Bybit borrow, row 8 treasury; families without an approved source stated "not built"). Holder transfers released: `collector_jobs.py`, the R-4 job-list pin, the R-1 assertions, `CoinDetail.tsx` and `sources.json` rows carry only Phase 06's own lines; nothing is held by Phase 06 any more. Curation batches (B03 onward) continue outside the phase loop. Next phase: owner choice (07 Timeline is not yet enterable: its entry gate needs 05 VERIFIED; candidates 05 Headlines, B03 curation; 09 last).
