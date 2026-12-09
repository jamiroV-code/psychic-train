---
name: report:pair-trading-phase-05-headlines
description: "Pair Trading Phase 05 phase report: 05a section (UPDATE PROCESS 09-12-26, 05a VERIFIED): Bybit announcements + instruments diff, 6 status feeds, tagging, clustering, pair_scope, /headlines; Phase 05 stays IN PROGRESS until 05b"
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
Phase status: 🧪 IN PROGRESS (05a ✅ VERIFIED 09-12-26; 05b plan supplement written, PVL pending). Phase 05 is VERIFIED only after 05b proves AC-10 and AC-11 accuracy.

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
