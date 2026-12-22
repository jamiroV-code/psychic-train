---
name: plan:step-r-r1-audit
description: "Step R phase R1: Write-Audit-Publish audit before every cache write (audit_batch), series semantic classes on DatasetSpec, the b3 checks, an audit_results table in supervisor.sqlite3, per-sub-source run results, the creator_disabled vs broken split, and a seeded incident corpus. Backend only; no UI, no second sources, no LLM."
date: 22-12-26
status: validated 22-12-26 (Gate PASS), two errors corrected the same day (V7, V8); EXECUTE waits for the owner
metadata:
  node_type: memory
  type: plan
---

# Step R, phase R1: audit and invariants - PLAN

**Date**: 22-12-26  
**Status**: validated 22-12-26 (Gate: PASS after 6 fixes); EXECUTE waits for the owner  
**Complexity**: COMPLEX (about 8 to 10 h, 11 steps, two additive store tables, new dependency)

Spec: `process/research/specs/step-R-data-reliability-layer-spec.md` r3.3 (sections b, d8, e, h). Decision: D-48 (approved
21-12-26, Groq split amended 22-12-26). Written against `main` at `40987387` (22-12-26); the files R1 touches are unchanged at `6e68b9db`. Owner 22-12-26 item 6: R1 is planned
first so the audit protects Step 1's append-only lake from day one; Step 1 EXECUTE starts after R1 merges.

## Overview

Today a wrong value that is well-formed (a 100x unit shift, a stuck feed, a challenge page parsed as data) is written to the
cache and reaches pages. Validation exists only at four call sites (`fred_adapter.py:201`, `defillama_adapter.py:147`,
`supervisor_adapters.py:1538,1552`) and checks shape only; the ccxt OHLCV tail and backfill writes (`ccxt_adapter.py:659,684`) have none.
A failed validation is dropped silently: `quarantine_payload` is never called by an adapter, so nothing records why. R1 adds
one audit gate in front of those writes, records every verdict, and keeps the last good value when a batch fails.

## Scope

In: `audit_batch`, series classes, b3 checks that need no second source, `audit_results`, `DatasetRunResult.subsources`,
the creator_disabled split in the backend, incident corpus seed, wiring at the existing validate sites plus the three ccxt
writes.

Out (later phases): second sources and the cross-venue half of "stuck" and "jump" (R2); UI two-field status, SLO tables,
digest (R3); any LLM, Gemini wiring, L1.5 (R4a); sandbox PRs (R4b); the Step 1 lake writer call (Step 1 plan). No lake
column or `quality_flag` change (G1, spec F6). No narrative-folder edits (`api/data/attention/` belongs to the narrative
thread).

## Decisions taken in this plan (owner may override before EXECUTE)

| # | Decision | Why |
|---|---|---|
| P1 | Checks run in two modes per check id: `enforce` (failing batch quarantined, not written) and `shadow` (verdict recorded, batch written). Defaults: schema contract, soft-403, unclosed bar = `enforce`; unit shift, stuck, jump = `shadow`. A check moves to `enforce` only by a code change after a replay over the PC caches shows 0 false hits (spec S2 rule) | S2 found 0 false hits on 44 cloud-side series; the PC caches are larger and unseen. Shadow first cannot hide data |
| P2 | Jump check in R1: with no second source, a held extreme is published with reason `unverified-extreme` (spec b3 "none exists" branch). Quarantine-on-disagreement arrives with R2 | No `SourceSpec` until R2 |
| P3 | Stuck check in R1: timestamp-not-advancing for 2 TTLs only. The "venue A flat while venue B moved" half waits for R2 | Needs a verified second venue |
| P4 | Series class is declared per column: `DatasetSpec.series_classes: tuple[tuple[str, SeriesClass], ...]`, default `()`. A guard test fails when an enabled dataset whose handler writes through an audited site has no classes | Datasets mix classes (OHLCV: price_level + flow_volume) |
| P5 | `audit_results` and `dataset_subsources` live in the existing `SupervisorStore` (`supervisor.sqlite3`) as additive `CREATE TABLE IF NOT EXISTS` in `_SCHEMA_SQL`. `SCHEMA_VERSION` stays 1 (V2 below). No new SQLite opener | `test_p0_guards.py:146-147` pins the SQLite allowlist at 6; the store only stamps `user_version` on a new file and refuses a higher one, so a bump would break a revert |
| P6 | Pandera is added as a main dependency, exact pin, hash-locked in `uv.lock` | S5: +0.54 s import, +12.5 MB; under the 2 s / 50 MB limits. Fallback if `uv lock` fails or the PC import exceeds the limits: the ≤ 150-line plain validator (spec b4) |
| P7 | A quarantined batch calls `staging_quarantine.quarantine_payload` with a new closed reason per check (`soft-403`, `unclosed-bar`, `unit-shift`, `stuck`, `jump-unverified`) added to `QUARANTINE_REASONS`; only `schema-drift` and `unit-mismatch` keep the "never self-clears" rule. `unit-shift` with all tickers of one provider is `unit-mismatch` scope; one ticker is `escalate-l3` | Spec b3 "scope of a unit shift"; reuses the existing log and action_required path |
| P9 | Audit persistence is injected: `AuditContext.store: SupervisorStore | None`. Supervisor-run paths pass the store; an on-demand ccxt read with no store still enforces, and logs the verdict instead of writing `audit_results` / `quarantine_payload`. The rejected frame is serialised to bounded JSON bytes for `quarantine_payload` | The ccxt write sites have no store handle (V4) |
| P8 | `creator_disabled` in R1 is a backend mapping only: `turned_off_manual` and `turned_off_cascade` map to it in a new `reliability.status.data_state()` helper; they never reach `notifier.record_fault`, the breaker or audit. The UI keeps today's labels until R3 | R3 owns the UI; the "owner switches never alert" acceptance is a backend property |

## Touchpoints

| File | Change |
|---|---|
| `api/data/reliability/__init__.py`, `classes.py`, `checks.py`, `audit.py`, `status.py` | New. `SeriesClass` literal; check functions (pure, no I/O); `audit_batch(dataset_id, df, ctx) -> AuditVerdict`; `data_state()` |
| `api/data/reliability/contracts.py` | New. Pandera `DataFrameModel` per class (price_level OHLC order and > 0, volume ≥ 0, increasing UTC timestamps, `event_ts ≤ now + 120 s`, no 0 where null was sent, funding bounds) |
| `api/data/dataset_registry.py` | `series_classes` field + validation in `__post_init__`; values filled for every registry entry |
| `api/data/staging_quarantine.py` | New closed reasons (P7); `validate_staging_frame` unchanged (audit calls it first) |
| `api/data/supervisor_store.py` | `audit_results(dataset_id, subsource_id, run_id, verdict, reasons_json, checked_utc)`, index on `(dataset_id, checked_utc)`; `record_audit_result`, `prune_audit_results(retention_days=90)` called beside `prune_events` in `staging_quarantine.prune_bounded_artifacts` (:353); `dataset_subsources(dataset_id, subsource_id, status, reason, last_bar_utc, detail_json DEFAULT '{}', updated_at_utc, PRIMARY KEY (dataset_id, subsource_id))` with `replace_subsources(dataset_id, rows)` (deletes and inserts in one `write_tx`) and `list_subsources(dataset_id)`; `EXPECTED_TABLES` 9 to 11; `SCHEMA_VERSION` unchanged |
| `api/data/freshness_supervisor.py` | `DatasetRunResult.subsources: tuple[SubsourceResult, ...] = ()`; after each finished run written with `store.replace_subsources` (a run that reports none clears the old rows); `dataset_state` is not changed; turned-off states routed through `data_state()` |
| `api/data/fred_adapter.py:201`, `api/data/defillama_adapter.py:147`, `api/data/supervisor_adapters.py:1538,1552` | Replace the bare `validate_staging_frame` call with `audit_batch`; on a quarantine verdict call `quarantine_payload` instead of silently dropping |
| `api/data/ccxt_adapter.py:659,684` | `audit_batch` on `fetched` (with `cached` as history) before `cache.write_ohlcv`. A quarantined batch writes nothing and returns `_result(symbol, timeframe, cached, _tail_status(cached, timeframe), fetched_at, note="audit:<check>")`: the `Status` literal (:96) is unchanged and the age shows the truth. `:584` (weekly built from the audited daily leg) is derived and not audited again; the unclosed-bar check keeps the still-forming week (carve-out `:468-485`) |
| `api/data/supervisor_adapters.py:113,197,263,292,495,607` | The six partial paths (`:607` is `run_onchain_growth`, one entry per `SeriesSummary`, with source, chain and metric in the id) also fill `subsources` (one entry per sub-source with its own status) |
| `api/pyproject.toml`, `api/uv.lock` | Pandera pin (P6) |
| `api/tests/data/reliability/` | New tests (see Verification Evidence) |
| `api/tests/fixtures/reliability_incidents/` | New corpus: `gdelt-timespan`, `l2beat-partial`, `narrative-proxies-partial`, `gbp-gbx-100x`, each with `payload.json` (redacted), `expected.json` (verdict, check id, fix class) |
| `api/tests/data/test_supervisor_store.py:104-105`, `test_quarantine_staging.py`, `test_logbook_and_hardening.py` | Table count 11 and the sorted list; new reasons; a v1 file from the old code gains both tables on open and keeps `user_version` 1 |
| `api/tests/data/test_ccxt_tail_fetch.py`, `test_ccxt_fallback.py` | Quarantined tail keeps cache, note `audit:<check>`; fallback provider batches are audited too |

## Public Contracts

- `audit_batch(dataset_id: str, df: pd.DataFrame, ctx: AuditContext) -> AuditVerdict`; `AuditVerdict(verdict: Literal["pass","shadow_fail","quarantine","escalate"], reasons: tuple[AuditReason, ...])`. Never raises past itself: an internal error returns `pass` with reason `audit-internal-error` recorded (fail-open on audit bugs, never on data). `fred_adapter.py:203-205` and `defillama_adapter.py` already catch `Exception` around the validate call, so the wiring keeps those `except` arms for the parse step only.
- `AuditContext(provider, subsource_id, now_utc, history: pd.DataFrame | None, timeframe | None, run_id, store: SupervisorStore | None)`.
- `SubsourceResult(subsource_id, status: NormalizedStatus, reason | None, last_bar_utc | None)`.
- `/api/system/status` and `/api/freshness/*` JSON: unchanged in R1 (R3 adds the two fields). The `subsources` list is stored, not served.
- Step 1 will call `audit_batch` before `append_batch` (contract consumer; signature frozen at R1 merge).

## Blast Radius

Backend only: 4 adapters, the supervisor result type, the supervisor store schema, the registry. Risks: (1) a false
`enforce` quarantine blanks a live feed: limited to the three structural checks, which mirror rules the adapters already
assume; (2) the PC's live `supervisor.sqlite3` gains two tables on the first open; no version bump, and no runtime code compares
the table list (only tests read `EXPECTED_TABLES`), so a revert leaves two harmless extra tables; (3) audit cost on the 15m loop: checks are
vectorised over at most `RETAIN_BARS` rows, budget < 5 ms per batch measured in a test; (4) new dependency on the PC:
`sync-main.ps1` runs `uv sync --frozen` with the owner's groups, so the lock must hold the pin.

## Phase Completion Rules

Each step is done when its failing test was written first, now passes, and is in its own commit. R1 is done when
A1-A12 hold, the full api suite and the 3 CI checks pass on the exact head SHA, and an independent review's findings are
fixed. Post-phase testing follows `process/context/tests/all-tests.md` (context router: `process/context/all-context.md`).

## Implementation Checklist (failing test first, one commit each)

1. (removed at VALIDATE: no schema bump, V2)
2. `reliability/classes.py` + `series_classes` on `DatasetSpec`, values for all registry entries; guard test (P4).
3. `checks.py`: soft-403, unclosed bar, unit shift (10^k, rolling 24-point median, class-scoped), stuck (timestamp half), jump (MAD, `unverified-extreme`), feed-specific (TGA millions vs RRP dollars; the ALFRED vintage check waits until an ALFRED feed exists, none on main). Pure fixture tests per check, including the spec's negative cases.
4. `contracts.py` (Pandera) + `uv lock`; import-time and RSS check test (skipped in CI if the measure is noisy; recorded in the report).
5. `audit.py` (`audit_batch`, modes P1, scope rule P7, P9) + both tables and the audit prune.
6. `staging_quarantine` reasons (P7).
7. Wire the four validate sites; silent drops become `quarantine_payload` calls.
8. Wire the two ccxt writes (`:659`, `:684`); weekly `:584` stays derived.
9. `subsources` on `DatasetRunResult` + `dataset_subsources` writes + the six partial paths, on failure and on full success.
10. `status.data_state()` + creator_disabled routing (P8).
11. Incident corpus + `test_incident_corpus.py` running every check over it.
12. Full api suite; report.

## Acceptance criteria (spec h, R1 row)

| ID | Criterion |
|---|---|
| A1 | Every b3 check in scope has at least one pass and one fail fixture test |
| A2 | Injected 100x, 1e-3x and 1e6x on a `price_level` series give `quarantine` in enforce mode and `shadow_fail` in shadow mode |
| A3 | A 100x spike on a `flow_volume` column and a −45 % price move are not flagged by the unit-shift check |
| A4 | A shift on one ticker of a multi-ticker provider gives `escalate` (L3); all tickers shifted gives `unit-mismatch` scope |
| A5 | Weekend zero-volume identical bars on an alt are not `stuck` |
| A6 | `turned_off_manual` / `turned_off_cascade` datasets produce no `record_fault`, no breaker failure, no audit row |
| A7 | A quarantined batch leaves the cache byte-identical and writes one `quarantine_log` row with the closed reason |
| A8 | `audit_results` and `dataset_subsources` exist, `EXPECTED_TABLES` = 11, `SCHEMA_VERSION` still 1, P0 SQLite allowlist still 6, DuckDB still 2 |
| A9 | `audit_batch` < 5 ms median on a 1,000-row OHLCV frame |
| A10 | Corpus test: each of the 4 seeded incidents yields its expected verdict |
| A12 | A partial run of each of the six handlers leaves one `dataset_subsources` row per sub-source with its own status; the next full run replaces them |
| A11 | No file under `api/data/attention/` changes; no lake column changes; no live provider call in any test |

## Verification Evidence

| Gate / Scenario | Strategy | Proves SPEC criterion |
|---|---|---|
| `uv run --project api pytest api/tests/data/reliability -q` | fully automated, fixtures only | b3 checks, A1-A5, A9 |
| `uv run --project api pytest api/tests/data/test_supervisor_store.py api/tests/data/test_quarantine_staging.py -q` | fully automated | A7, A8, b5 |
| `uv run --project api pytest api/tests/data/test_freshness_supervisor.py -q` | fully automated, fake notifier | A6, A12 |
| `uv run --project api pytest api/tests/tooling_guards -q` | fully automated | A8, A11, provider-host and P0 guards |
| `uv run --project api pytest api/tests/data/reliability/test_incident_corpus.py -q` | fully automated, recorded payloads | A10, d8 |
| `git diff --name-only origin/main -- api/data/attention` is empty | scripted check | A11 |
| Full api suite, then the 3 CI checks green on the exact head SHA | fully automated | merge gate |
| Shadow replay over the PC caches (read-only, owner item 7: Windows PC, no live services touched) | hybrid, after merge | P1 promotion from shadow to enforce |

## Test Infra Improvement Notes

(none identified yet)

## Entry gate (to EXECUTE)

VALIDATE writes the contract below with `Gate: PASS`; the owner says ENTER EXECUTE MODE for this plan. Branch:
`claude/step-r-r1-audit` from `main`. Opus for EXECUTE (model policy).

- Wave 0 of Step C (branch `claude/project-thread-4naemf`, approved by the owner 22-12-26) is merged first. It shortens `process/context/current-state.md`
  and `process/MASTER-PLAN.md`. This phase's PR then updates both, adds Step C as the last row of the big upgrade, and keeps them within the D-12
  limits: 8,000 and 19,000 bytes (check with `wc -c`).

## Resume and Execution Handoff

1. Selected plan file: `process/features/data-reliability/active/step-r-r1-audit_22-12-26/step-r-r1-audit_PLAN_22-12-26.md`
2. Last completed phase or step: VALIDATE 22-12-26 (Gate PASS); no step of the build started.
3. Validate-contract status: written 22-12-26, Gate: PASS.
4. Supporting context files: the Step R spec (above); `api/data/staging_quarantine.py`; `api/data/supervisor_store.py`; `api/data/freshness_supervisor.py:46-63`; `api/tests/tooling_guards/test_p0_guards.py:146-147`; operating-instructions.md (test tiers).
5. Next step for a fresh agent: after the owner's ENTER EXECUTE MODE, branch from current `main`, re-check the cited line numbers (main moves daily), then start at checklist step 2.

## Validate Contract

Validated 22-12-26 against `main` at `40987387`, one lean inline pass (owner: lean, no subagent loops).

Gate: PASS

Findings, all fixed in this plan:
- V1 Line cites re-checked: `fred_adapter.py:201`, `defillama_adapter.py:147`, `supervisor_adapters.py:1538,1552` and partial reasons `:113,197,263,292,495`, `freshness_supervisor.py:46-63`, `staging_quarantine.py:19,150`, `test_p0_guards.py:146-147`, `test_supervisor_store.py:104-105`: correct.
- V2 Schema bump was unsafe: `SupervisorStore` stamps `user_version` only when it is 0 and raises when it is higher than `SCHEMA_VERSION`, so v2 would never be stamped on the PC file and a revert would refuse a stamped file. Fixed: additive table, no bump; step 1 removed.
- V3 `ccxt_adapter.py:584` is the derived weekly write, not a fetch. Fixed: audit `:659` and `:684` only.
- V4 The ccxt sites have no store handle and `Status` is a closed literal. Fixed: P9 (injected store, log-only without one) and a `note="audit:<check>"` with the age-based status.
- V5 `quarantine_payload` sets `inspect-schema-drift` only for `schema-drift` / `unit-mismatch` (`:214`), so the new reasons do not pin a wrong owner action. No change needed; recorded.
- V6 `test_logbook_and_hardening.py:82` builds a v1 file by hand: added to touchpoints so the open-time upgrade is tested.
- V7 (owner's audit, 22-12-26) `dataset_state` has no detail column (`supervisor_store.py:39-59`), and its upsert rewrites the whole row from several call sites. Fixed: own table `dataset_subsources` (P5), same additive way as `audit_results`; no `ALTER TABLE`, no version bump.
- V8 (owner's audit, 22-12-26) V1 missed the sixth partial path, `supervisor_adapters.py:607` (`partial_chain_failure`), the L2BEAT case of the corpus. Fixed. A search for `partial` in that file shows exactly these six.

Gates EXECUTE must run (all must pass): the Verification Evidence rows 1 to 6, then the full api suite and the 3 CI checks on the exact head SHA. Live provider calls in tests: none allowed.
