---
name: report:pair-trading-phase-05-headlines
description: "Pair Trading Phase 05 phase report: 05a (Bybit announcements + instruments diff, 6 status feeds, tagging, clustering, pair_scope, /headlines) and 05b (publishers, governance, side lane, tag rules, E2E); Phase 05 VERIFIED 09-12-26"
date: 16-11-26
metadata:
  node_type: memory
  type: report
  feature: pair-trading
  phase: phase-05
---

# Phase 05 - Headlines: phase report

Plan: `process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_PLAN_16-11-26.md`
Umbrella: `process/features/pair-trading/active/pair-trading_16-11-26/pair-trading-umbrella_PLAN_16-11-26.md`
Phase status: ✅ VERIFIED 09-12-26 (05a + 05b; owner preview "works" for both; PR #275 `916f1a58`, PR #276 `8c12a093`, live fix PR #277 `5c60ce53`).

## Phase 05a (UPDATE PROCESS, 09-12-26)

### 1 Task ID

pair-trading phase-05a-headlines (inner loop step 7, UPDATE PROCESS). Branch `claude/pair-trading-p05-headlines`, worktree `C:/Users/jamir/Documents/my_site-pair-trading`, base `main` `8b406b99`. PR #275 head `543c5f12` (CI green), merged as `916f1a58` (CI on main green). This closeout: branch `claude/pair-trading-p05b`.

### 2 Outcome

complete - EXECUTE done; independent EVL + review **PASS** with mutation testing; PR #275 merged; live sync, collector restart and API restart done; owner preview "works" 2026-12-09 (API on a data copy). 05a is ✅ VERIFIED; Phase 05 stays 🧪 IN PROGRESS.

### 3 Summary

- **Exchange announcements:** Bybit `/v5/announcements/index` (title, time, link, venue category -> neutral `event_type`; no body) and the Bybit instruments-info listing/delisting diff (spot + linear, cursor paging up to 3 pages, first snapshot baseline-only), inside the shared `api.bybit.com` share.
- **Service status lane:** 6 status hosts (Kraken, Coinbase, Solana, Base: Statuspage v2; Arbitrum, Optimism: disabled, see Deviations); incident words verbatim in `source_state`.
- **Pipeline:** models, rule-ladder tagging (`headline_tag_rules.json`, status `proposed`), clustering, `pair_scope`, store with 90-day prune, collector jobs (R-4 append), `GET /api/pair-trading/headlines`, no-verdict gate lists (CR-P05-6, CR-P05-9).
- **No UI in 05a** (owner Q8): preview = `/headlines` + the existing status panel.

### 4 Files changed

Phase 05a registry rows only (registry "Phase 05a") plus own lines by transfer: `sources.json`, `budget_shares.json` (6 status rows), `collector_jobs.py` + `test_collector.py` pin, `test_sources_gate.py`, `test_budget.py`, `test_universe_router.py`, router `__init__`, `seed_e2e_pair_trading.py`, `no_verdict.py`; one granted `PAGE_ROUTER_CONTRACTS` line in `api/tests/tooling_guards/test_freshness_coverage_guards.py` (PVL-05a-1).

### 5 Commits

- EXECUTE: `f2fba868`..`c67043fc`.
- EVL + review fixes: `9d7970d9` (instruments cursor paging up to 3 pages, incomplete -> `source_unavailable`; `FORMAT_DISABLED` arbitrum/optimism), `29238502` (`url` as source text, CR-P05-9), `32cbe33d` (mutation tests).
- PR #275 head `543c5f12`, merged `916f1a58`. This UPDATE PROCESS step: branch `claude/pair-trading-p05b`.

### 6 Tests run

| Gate | Result | Verdict |
|---|---|---|
| G1 targeted (12 files) | 130 passed | PASS |
| G2 guards + no-verdict + pins | 161 passed | PASS |
| G3 `api/tests/pair_trading` | 1334 passed / 1 skipped | PASS |
| G5 vitest | 963 passed in 101 files | PASS |
| G6-G8 tsc, build:islands, next build | rc 0 | PASS |
| Mutation testing (EVL) | 29 mutants; 5 survivors killed by `32cbe33d` | PASS |
| CI | PR head `543c5f12` green; main `916f1a58` green | PASS |

Owner-PC probes (Main, data copy, one read-only call per host): `bybit-announcements` 20 records; `bybit-instrument-changes` linear 955; `status-kraken`, `status-coinbase`, `status-base` 50 each; `status-solana` 30; `status-arbitrum`, `status-optimism` 200 with a different body shape (`format_ok: false`) -> disabled.

Live (2026-12-09): `sync-main` 06:32; Pair collector restarted 05:45Z; after 15 min 6 sources `ok`, arbitrum/optimism `source_unavailable`. Live API `mysite-api` restarted by Main with owner approval (sync-main does not restart the API when no dependency changes) -> `/api/pair-trading/headlines` 200, 18 announcements, 13 status items.

### 7 Tests NOT run

- E2E: not required (no web file in 05a); 05b adds `pair-trading-headlines.spec.ts`.
- No re-run after this step: it edits process docs only.

### 8 Deviations

- **Arbitrum/Optimism status off:** real `/v3/summary.json` bodies differ from the research shape (keys `generalNotices`, `page` / `page`); rows stay `approved`, jobs report `source_unavailable` every run without a request (`FORMAT_DISABLED`, PVL-05a-7 rule).
- **Runtime disabled marker** `headlines/disabled/<id>.json` latches a host off after one bad body, with no expiry (EVL-05a-4, accepted; 05b owner question).
- **Pin lines by transfer:** `test_budget.py` narrowed `added_by` assert with an equal-strength 05a assert; `test_collector.py` job list extended (`PHASE05A_JOB_FACTORIES`).

### 9 Blockers

None for 05a. Known gaps (all 05b): AC-10 refresh UI; AC-11 accuracy sample (`headline_tag_rules.json` still `proposed`, owner review); E2E; disabled-marker permanence; Arbitrum/Optimism real format check. Process gap: sync-main does not restart `mysite-api` on code-only API changes (backlog `api-restart-after-merge_NOTE_09-12-26.md`).

### 10 Follow-up

- 05b: plan supplement `## Phase 05b Plan Supplement (09-12-26)` in the phase-05 plan; owner answers Q-B1..Q-B10, then PVL.
- Registry: 05a by-transfer holds released (except `sources.json`, `budget_shares.json`, kept for 05b).
- Baseline for the next step: the 05a EVL numbers above.

### 11 Context cost

Files loaded: Phase 08 report (format), Phase 05 plan (header, loop, handoff, supplements, 05a contract and EVL), umbrella (table, state), registry (Phase 05 section), backlog listing. Approximate tokens: unmeasured (about 40k).

---

### Closeout Packet (05a)

1. Selected phase plan path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_PLAN_16-11-26.md`
2. Status: 05a ✅ VERIFIED (owner preview "works" 2026-12-09); Phase 05 🧪 IN PROGRESS.
3. What green proves: tagging rule ladder and fail-closed rows, clustering windows, `pair_scope`, baseline-only instruments diff with paging, status shapes, gate/budget order, 90-day prune, no-verdict over the new models; real records from 6 hosts on the live collector. It does not prove AC-10 (no UI), AC-11 accuracy (no labelled sample) or the Arbitrum/Optimism feeds.
4. Regression status: earlier-phase tests changed only by the granted pin lines; CI green on PR head and main.
5. What remains: 05b (publishers, side lane, accuracy, E2E), the API restart process gap, B-i, B-j, B-m and the other open backlog items.

---

## Phase 05b (UPDATE PROCESS, 09-12-26)

### 1 Task ID

Pair Trading Phase 05b - publishers, governance, side lane, tag rules, E2E. Branch `claude/pair-trading-p05b`, PR #276.

### 2 Outcome

✅ VERIFIED. Owner preview "works" 2026-12-09; owner approved the tag rules (Q-B9; `headline_tag_rules.json` status `reviewed`, `a8028040`, rules hash `8de3da87`). PR #276 merged `8c12a093` (head `a8028040` CI green), CI main green.

### 3 Summary

Publisher lanes (SEC, Fed, CFTC, BLS, ECB, GDELT, rekt.news, GitHub releases/advisories, Snapshot governance), XML safety layer, Arbitrum notices, disabled-marker 24 h expiry, side lane UI (AC-10), accuracy script and committed sample (AC-11), E2E.

### 4 Files changed

As in registry section "Phase 05b"; no file outside the granted rows (G-a used; G-b `snapshot-governance` 07 -> 05).

### 5 Commits

EXECUTE on PR #276; CFTC UA fix `ddcd7fcc` (D-P05b-3); EVL + review fixes to `698d99e5`; tag rules reviewed `a8028040`; merge `8c12a093`. Live fix: github-releases rotation PR #277 merged `5c60ce53` (review found CRLF, renormalized `74ba309a`).

### 6 Tests run

- G2 guards + no-verdict + pins 416; G3 `api/tests/pair_trading` 1605 passed / 1 skipped.
- vitest 976 in 102 files; tsc, islands, next build rc 0.
- E2E: all 46 Pair Trading tests passed; `chart-comparison.spec.ts:51` equities hydration timeout, outside the diff.
- EVL + review PASS `698d99e5`: EVL-05b-1 Medium (UTF-16/32 NUL-byte bypass of the DOCTYPE/ENTITY check) fixed; EVL-05b-2 Low (Arbitrum notice url http(s) check) fixed; mutation 31 mutants, 5 of 6 survivors killed, the 6th equivalent.
- Probes (Main): P-1 13 calls (CFTC 200 with a descriptive UA, contradicting research "disabled Oct 2026"; BLS ok with UA; GDELT 429; Arbitrum notices ok; Optimism page only); re-probe on `698d99e5` (CFTC 403 with the default httpx UA -> fixed `ddcd7fcc`; GDELT 429).

### 7 Tests NOT run

AC-11 on a real 500-title sample (collected now, evaluated later). No live provider calls from tests.

### 8 Deviations

- D-P05b-1: two stale `pt-headline*` assertions narrowed.
- D-P05b-2: one Playwright `testMatch` line.
- D-P05b-3: CFTC blocks the default httpx UA; descriptive UA used (`ddcd7fcc`).

### 9 Blockers

None. Live bug found and fixed after merge: github-releases read 10 repos per run against the `github.com` share 6 / 60 s with a 30 s acquire timeout -> `budget_exhausted`; fixed by rotation (max(1, share-1) urls per run, persisted cursor), PR #277; lesson in backlog `per-run-burst-vs-share_NOTE_09-12-26.md`.

### 10 Follow-up

- AC-11 real 500-title accuracy sample: collect now, evaluate later.
- `sec-submissions` job off until CIKs are chosen; Optimism status pending (page only); GDELT may stay rate-limited (shared IP?).
- Backlog: `e2e-seed-time-of-day-drift_NOTE_09-12-26.md`, `api-restart-after-merge_NOTE_09-12-26.md`, `per-run-burst-vs-share_NOTE_09-12-26.md`.
- Live (Main 2026-12-09): sync-main to `8c12a093` 12:56; collector + `mysite-api` restarted with owner approval 12:11Z; after ~17 min all sources ok except gdelt-crypto `rate_limited` (24 h marker, owner rule) and github-releases `budget_exhausted` (fixed, PR #277; collector restarted; `last_success_at` 2026-12-09T13:19:23Z). Live `/headlines` 178 items. `SEC_EDGAR_USER_AGENT` set as a Windows user env var by Main (value never in the repo).
- Phase 06 live data confirmed 2026-12-09: bybit-margin first sample (BTC borrowable, hourly 5.52e-7); treasury BTC companies 181 / governments 13; archive task 12:00 LastTaskResult 2 (cause not checked by Main).

### 11 Context cost

Files loaded: Phase 05 report, plan (header, loop, handoff), umbrella (status, handoff, state), registry (Phase 05), Phase 07 entry gate, `sources.json` row `snapshot-governance`, one backlog note. Approximate tokens: unmeasured (about 25k).

---

### Closeout Packet (Phase 05)

1. Selected phase plan path: `process/features/pair-trading/active/pair-trading_16-11-26/phase-05-headlines_PLAN_16-11-26.md`
2. Status: Phase 05 ✅ VERIFIED 09-12-26 (05a + 05b).
3. What green proves: publisher, governance and announcement lanes with XML safety and marker expiry; side lane refresh and missing states (AC-10, AC-12); owner-approved tag rules on the committed sample (AC-11 Hybrid); real records on the live collector. It does not prove accuracy on a real 500-title sample.
4. Regression status: earlier-phase tests changed only by granted lines (D-P05b-1, D-P05b-2); CI green on PR head and main.
5. What remains: AC-11 real sample evaluation, SEC submissions CIKs, Optimism, GDELT rate limit, the three backlog notes. Next for the program: Phase 07 Timeline (entry gate: phases met, governance source approved) or curation batches B03-B08; 09 last.
