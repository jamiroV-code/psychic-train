---
name: research:step-09-execution-core-allocator-spec
description: "Step 9 SPEC of the quant-platform roadmap: air-gapped execution package api/execution/ run by mysite-exec, hash-chained append-only exec_ledger.sqlite3, signed armed/disarmed state machine (dry-run only), deterministic top-down Direction Model allocator (Cycle bounds, risk-budgeted HTF/MTF/LTF sleeves, vol target capped by shrunk fractional Kelly, Perp urgency only, Garleanu-Pedersen partial adjustment, deadband, netting), stateless pre-trade risk firewall, three-tier kill switches, the abstract venue gateway contract and the Step 9 hard exit gate."
keywords: step 9, execution, mysite-exec, exec_ledger.sqlite3, hash chain, append-only, air gap, import boundary, d-42, armed, disarmed, ed25519, signed command, kill switch, allocator, cycle bounds, sleeves, volatility targeting, fractional kelly, garleanu pedersen, deadband, netting, perp urgency, risk firewall, price collar, freshness interlock, rate limit, venue gateway, dry run
date: 09-12-26
revision: r2 (09-12-26) — validator r1 (3 CRITICAL, 5 HIGH, 2 MEDIUM) patched; Q1 and Q2 confirmed; see "Review log"
status: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26). No PLAN, no code. Depends on D-42 (approved 21-12-26), Steps 1 and 5, and on Step 6 for validated sleeve drift.
---

# Step 9: Execution core, allocator, risk firewall and kill switches

**STATUS: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26)** — validator r1 PASS WITH PATCHES; all 10 patches applied in r2. Narrative and Pair Trading items are synced to main 40987387 (22-12-26); `[STEP-1 SYNC]`, `[STEP-5 SYNC]`, `[STEP-6 SYNC]` against those steps' merged code;
`[STEP-7 SYNC]` against Step 7's merged paths; `[STEP-10 SYNC]` marks a contract Step 10's venue adapter must satisfy. All before PLAN.

## Summary

Step 9 builds the deterministic, venue-agnostic core of `mysite-exec`, with **no venue connection and no key**: a new
top-level package `api/execution/`, an append-only, hash-chained ledger `<SCREENER_DATA_ROOT>/state/exec_ledger.sqlite3`,
and a state machine that starts `DISARMED`, can be armed only by an Ed25519-signed owner command and, in Step 9, only
in `dry_run` mode. A pure allocator turns `(approved_rule_version, ingest_cutoff, direction_snapshot, portfolio_state,
market_inputs)` into target weights and order intents: `01 Cycle` sets hard net/gross bounds, HTF/MTF/LTF sleeves are
sized by volatility targeting capped by shrunk ¼-Kelly, `03 Perp` changes only order urgency, and targets move by
Gârleanu–Pedersen partial adjustment with a no-trade deadband and per-instrument netting. Every intent passes a
stateless pre-trade firewall; three kill-switch tiers throttle, flatten and lock, and Tier 3 is an exchange-native
failsafe contract on the abstract `VenueGateway`, which Step 10 implements with NautilusTrader. `mysite-api` can only
**request** a kill; it never opens the ledger, never arms, never resets.

## Source hierarchy and conflicts resolved

Order: (1) code on `main` (`96121ac`, 09-12-26); (2) `process/context/{decisions,north-star,architecture}.md` and
`api/tests/tooling_guards/`; (3) `governance-d39-d42-draft.md` r3 (D-42), Step 1 r5, Step 5 r3; (4) roadmap §1.3,
§1.5, §6.2, §6.3 (the upload; `process/research/quant-platform-roadmap.md` is not on `main`).

| # | Lower source says | Higher source says | Used |
|---|---|---|---|
| X1 | D-42 / §1.5: package `api/execution/`. | `test_api_wheel_packages_unchanged` pins `["analytics", "data", "models", "routers"]`; `find_storage_and_db_violations` and `find_raw_atomic_write_violations` scan only `data, analytics, routers, scripts` (governance open question 1). | **Resolved: `api/execution/`** (a). One top-level prefix makes the air gap a one-line AST rule; under `api/data/` the routers' normal `api.data.*` imports would need a per-path carve-out. Cost: the wheel list gains `"execution"` and both scan tuples gain `"execution"` in the same change (E15). **Governance sync:** the D-42 package-location open question in `governance-d39-d42-draft.md` says `api/execution/` since 10-12-26. |
| X2 | §6.3: block on `stale` / `unreachable` / `quarantined` feeds. | `freshness_supervisor._normalize_status` stores `current` / `warning` / `unavailable` plus `breaker_open`, `upstream_blocked`, `bootstrapping`, `error` and toggle states; quarantines live in `quarantine_log` (`staging_quarantine.quarantine_payload`). | Mapping in (c) F5; an unmapped value counts as `unreachable`. |
| X3 | Firewall reads FreshnessSupervisor "read-only". | `SupervisorStore.__init__` runs `ensure_schema()` (DDL); only `supervisor_store.py` may `sqlite3.connect`. | New `supervisor_store.read_health_snapshot()`: `?mode=ro` URI, no DDL (same pattern as `direction_store.read_events`). |
| X4 | Tier 1 Telegram "bypassing quiet hours". | `TelegramNotifier.record_fault` suppresses only `severity == "warning"` 23:00–07:00 Brussels and persists alert rows in `supervisor.sqlite3`; `find_telegram_leaks` allows `api.telegram.org` only in `telegram_notifier.py`. | Exec never uses `TelegramNotifier` (it would write `supervisor.sqlite3`); it calls the stateless `TelegramBotApi.send_message` + `redact_secrets` after a ledger outbox row, with no quiet-hour check for `urgent`. |
| X5 | §6.2 / request: Bear net `[−1.00x, +0.25x]` (shorts). | D-33 PERP scope is long-only; D-42: "any execution beyond D-33's long-only scope needs its own decision". | Bounds kept as specified; shorts gated by rule-set flag `allow_short` (default `false`, Q1). With `false`, negative targets clamp to 0. |
| X6 | §6.2: Perp ~10 % "standalone or modulator". | Request: Perp modulates urgency only; Confirmed Perp readings are BTC only (D-33); the collected perp history has BTC and ETH. | Modulator only; the 10 % budget stays an unallocated reserve; there are no Narrative or Pair sleeves in this plan `[SYNCED 22-12-26]`. |
| X7 | §6.3: Linux systemd host, `deploy/systemd/` templates. | Three units exist (`mysite-api/-web/-collector.service`); host rollout is Step 11. | Step 9 runs as a foreground CLI on the PC in `dry_run`; no unit, task or deploy change. |
| X8 | Direction labels for urgency (§6.2 "aggressive"). | `test_perp_label_scope.py` LABEL_PATTERN bans `aggressive`, `passive`, `delta neutral`, `bullish`, `bearish` in scanned trees. | Urgency values `patient` / `normal` / `urgent`; `api/execution/` is added to that guard's scan list (E15). |

## Facts on `main` that shape Step 9

| # | Fact | Consequence |
|---|---|---|
| F1 | `direction.evaluate(state, catalogue, now)` is pure apart from `store.digest`; `direction.snapshot()` reads `direction_store.read_events()` (`?mode=ro`) and `direction_sources.build_catalogue()`. Cycle reading `0` ⇒ status `conflicted`, reading `None`. | Exec captures `direction.snapshot()` once per decision and records it verbatim; the allocator consumes the recorded dict, so replay never re-reads history. |
| F2 | Perp readings: `confirmation_log.read()` (hash-chained JSONL, 2 s lock wait, `LogLockError` / `LogUnreadableError`); BTC only (the collected history has ETH too), long-only, closed daily UTC (D-33). | Perp input = latest confirmed reading or `unavailable`; never an error path. |
| F3 | `perp/volatility.py`: `rv10` = stdev(ddof 1) of 10 daily log returns × √365 (decimal); `rv30` over 30 returns. | `σ̂ = max(rv10, rv30)` is computed outside the allocator with these definitions and passed in. |
| F4 | `supervisor_store.write_tx`: WAL, `busy_timeout=15000`, `BEGIN IMMEDIATE`, 8 jittered retries; 9 tables incl. `supervisor_heartbeat`. | Same connection discipline for `exec_ledger.sqlite3`; exec never writes `supervisor.sqlite3`. |
| F5 | `cryptography 50.0.1` is already in `api/uv.lock` (transitive). | Ed25519 for owner commands with no new package; it becomes a direct dependency at the same version. |
| F6 | `UTILITY_ROUTERS` includes `system.py`; `PAGE_ROUTER_CONTRACTS` covers page routers only. | The kill-request and status routes go in `system.py`; no new page router, no page. |
| F7 | Step 7 spec (`3f1d744`, not merged) takes `experiments.sqlite3` `3 → 4` and puts discovery code in `api/analytics/research/` and `api/data/research/` (`zone_gateway.py`). | Step 9 **does not touch `experiments.sqlite3`** (no `4 → 5`); `exec_ledger.sqlite3` has its own `user_version` sequence starting at 1. Both Step 7 paths are already in boundary rule 2 `[STEP-7 SYNC]`. |

## (a) Air-gapped package, ledger, isolation and the armed/disarmed state machine

### Package and process

`api/execution/` (X1), run only as `python -m api.execution.main --dry-run` (process name `mysite-exec`), one instance
per data root (OS lock on `state/exec.lock`, Step 1 M2 pattern; a second instance exits 3). Modules: `types`,
`canonical`, `rules`, `allocator`, `sizing`, `firewall`, `killswitch`, `state_machine`, `commands`, `owner_cli`,
`ledger`, `gateway`, `gateway_dryrun`, `inputs`, `alerts`, `inbox`, `main`, `replay`, `hl_params`. The process reads:
the lake `READ_ONLY` through `catalog_store.as_of` under its own M7 gate `[STEP-1 SYNC]` (new row in Step 1's "who opens
what" matrix: `mysite-exec` | `READ_ONLY` | none | none | `read_health_snapshot` only | `read_events` only |
**read-only** through `direction.snapshot()` (`direction_sources.build_catalogue()` page-cache reads)); the Perp log
through `confirmation_log.read()` (takes its 2 s advisory lock, never writes records). Both reads sit behind an
injectable **`SnapshotProvider`** in `inputs.py`: `direction(t) -> dict` and `perp(t) -> dict`. `LiveSnapshotProvider`
(forward `dry_run`) calls `direction.snapshot()` / `confirmation_log.read()` at wall-clock `t`;
`RecordedSnapshotProvider` (historical stepping, `replay`, E1's 90-day run, all tests) returns recorded snapshots for
`t`, so no test or replay depends on today's caches. It writes only `exec_ledger.sqlite3`, `state/exec_heartbeat.json`
(through `cache._atomic_write_json`, every 15 s: state, mode, last decision digest, no sizes) and Telegram.

### `exec_ledger.sqlite3`

Sole opener `api/execution/ledger.py`, added by name to `SQLITE_CONNECT_ALLOWLIST` (D-42). WAL, `busy_timeout=15000`,
every write in `BEGIN IMMEDIATE` with `supervisor_store.write_tx`'s retry loop (fact F4). `ensure_schema()` creates `user_version = 1`; any other value
⇒ `SchemaVersionError`, file preserved, process exits `DISARMED`.

- **Global chain** `chain(gseq PK, tbl, row_id, prev_digest, digest UNIQUE)`. Every row of every table below is
  appended with the next `gseq` in the same transaction; `digest = sha256(prev_digest ‖ tbl ‖ canonical(row))`
  (canonical JSON: sorted keys, `(",", ":")`, `allow_nan=False`, as `confirmation_log`). Genesis `prev = 0×64`.
- `rule_sets(row_id, rule_version UNIQUE, rules_json, approved_cmd_digest)`.
- `decisions(row_id, gseq, t_decision_utc, rule_version, ingest_cutoff, inputs_sha256, inputs_blob (zlib of canonical
  inputs), outputs_sha256, outputs_json, allocator_version, code_commit)`.
- `intents(row_id, gseq, decision_row_id NULL for kill/flatten, client_id UNIQUE, instrument, side, size_lots,
  limit_px, tif, reduce_only, urgency, sleeve_attribution_json, origin ∈ {allocator, tier1, tier2, breach})`.
- `risk_checks(row_id, gseq, intent_client_id, verdict ∈ {pass, block}, rule_codes_json, inputs_sha256)`.
- `kill_events(row_id, gseq, tier ∈ {1, 2}, trigger, detail_json, source ∈ {internal, api_request},
  inbox_request_id UNIQUE NULL, inbox_sha256 UNIQUE NULL)`; the two inbox columns are set for `api_request` rows only.
- `equity_marks(row_id, gseq, ts_utc, utc_day, equity_micro, hwm_micro, day_start_equity_micro, transfer_micro
  (default 0), reason ∈ {day_roll, new_hwm, arm, reset, decision, restart, transfer})`: the kill-switch baselines (c),
  so `E_day_start` and `HWM` survive restarts.
- `control_events(row_id, gseq, cmd ∈ {approve_rule_set, arm, disarm, reset, process_start}, nonce UNIQUE NULL,
  inbox_sha256 UNIQUE NULL, signer_fpr, verdict ∈ {applied, rejected}, reason, state_before, state_after)`.
- `gateway_events(row_id, gseq, kind ∈ {ack, fill, cancel_working, schedule_cancel, clear_schedule_cancel,
  protective_stop, protective_stop_cancel, reconcile, unavailable, flatten_attempt}, payload_json)`; fills carry venue size, price, fee in integer micro-USDC.
- `alerts(row_id, gseq, severity, code, text_redacted, send_result)`: outbox row first, then the send result row.
- Triggers `BEFORE UPDATE` / `BEFORE DELETE` `RAISE(ABORT)` on every table. `ledger.verify()` walks the chain;
  `python -m api.execution.ledger --verify` is read-only. A broken chain ⇒ state `LOCKED` (`ledger-unverifiable`).
- **State is derived, never stored mutably:** replaying `control_events` and `kill_events` in `gseq` order gives the
  current state; positions and sleeve books are folded from `gateway_events` fills; kill baselines come from
  `equity_marks` (c).

### Import boundary (`api/tests/tooling_guards/test_execution_boundary.py`, modelled on `test_import_boundary.py`)

AST over every `.py` file, `imported_modules()` semantics (absolute and `from` imports), plus a subprocess check:

1. **Nothing outside `api/execution/` imports `api.execution`** (routers, analytics, data, models, scripts, web
   build scripts). The API side of the kill switch is `api/data/exec_kill_request.py`, which imports only stdlib and
   `api.data.cache`.
2. `api/execution/` imports none of: any module whose dotted path contains `llm`; `api.data.attention.*`;
   `api.data.research.*` and `api.analytics.research.*` (D-41 discovery); `api.analytics.backtest.*`;
   `api.data.experiments_queue`; `api.scripts.research_worker`; `openai`, `anthropic`, `groq`; network roots
   (`httpx`, `requests`, `socket`, `websockets`, `urllib.request`, `http.client`, `ccxt`, `aiohttp`). The single
   network path is `api.data.telegram_notifier.TelegramBotApi` (allowed by name).
3. `api/routers/`, `api/analytics/`, `api/models/` never import `cryptography.hazmat.primitives.asymmetric.ed25519`,
   `serialization.load_pem_private_key`, `eth_account`, `hyperliquid`, `nautilus_trader`, or any module named
   `*keys*` / `*signer*` (signing clients and key loaders, incl. Step 10's).
4. `allocator.py`, `sizing.py`, `firewall.py`, `killswitch.py`, `state_machine.py` import only stdlib `math`,
   `dataclasses`, `enum`, `typing` and `api.execution.{types, canonical, hl_params}`, and contain no call to
   `datetime.now`, `time.*`, `random.*`, `os.*`, `open`, `sqlite3.*` (purity).
5. Subprocess: `import api.main` leaves no `api.execution*` in `sys.modules`; `import api.execution.main` leaves no
   module matching rule 2 in `sys.modules`.

Each rule has a planted-violation test that must fail red.

### Armed / disarmed state machine (`state_machine.py`, pure)

States: `DISARMED` (default), `ARMED` (with `mode = dry_run`; `live` exists in the enum and is unreachable in Step 9),
`THROTTLED` (Tier 1, armed), `LOCKED` (Tier 2). Events and transitions:

| From | Event | To | Condition |
|---|---|---|---|
| any | `process_start` | `DISARMED`, or `LOCKED` if a Tier 2 or chain break has no later valid `reset` | Never resumes `ARMED` after a restart. |
| `DISARMED` | signed `arm(mode, rule_version)` | `ARMED` | `mode == dry_run`; rule set approved; ledger verifies; health interlock passes; gateway `meta()` answers. Else `rejected`. |
| `DISARMED`, `LOCKED` | signed `approve_rule_set(rule_version)` | unchanged | Records the rule set; `applied`. |
| `ARMED`, `THROTTLED` | signed `approve_rule_set` | unchanged | `rejected` (`disarm-first`). |
| `ARMED`, `THROTTLED` | signed `disarm`, or SIGTERM | `DISARMED` | `gateway.cancel_working(include_protective = false)`, then `gateway.clear_schedule_cancel()`; positions stay and **keep their resting protective stops** (never auto-flattened on disarm). |
| `ARMED` | Tier 1 trigger | `THROTTLED` | (c) |
| `THROTTLED` | UTC-day roll with no active Tier 1 trigger, or signed `reset` | `ARMED` | An `api_request` Tier 1 clears only by signed `reset`. |
| `ARMED`, `THROTTLED`, `DISARMED` | Tier 2 trigger | `LOCKED` | Flatten runs if positions exist. |
| `LOCKED` | signed `reset(lock_digest)` | `DISARMED` | Never straight to `ARMED`. |

**Signed commands** (`commands.py`): canonical JSON `{cmd, nonce (UUID4), issued_utc, expires_utc ≤ issued + 300 s,
control_head (digest of the latest `control_events` or `kill_events` row), target (rule_version or lock digest),
mode}` and an Ed25519 signature over its canonical bytes. Accepted only if the signature verifies against the pinned
public key `state/exec_owner_pubkey.pem` (fingerprint recorded on `process_start`), the nonce is new, the command is
unexpired and `control_head` is current. Every attempt, accepted or not, is a `control_events` row. The private key is
created by `owner_cli keygen` encrypted with a passphrase (`BestAvailableEncryption`) at an owner-chosen path outside
the repo and outside `<SCREENER_DATA_ROOT>`; `owner_cli sign …` prompts for the passphrase (`getpass`) and drops the
command into `state/exec_inbox/`. Neither the key nor the passphrase is ever read by `mysite-api`.

**Kill-request interface for `mysite-api`:** `api/data/exec_kill_request.py::request_kill(tier: 1 | 2, reason: str)`
writes `state/exec_inbox/kill-<uuid4>.json` = `{"action": "kill", "tier", "reason" (≤ 200 chars, redacted),
"requested_utc"}` through `cache._atomic_write_bytes`; rate limit 1 per second. Exposed as
`POST /api/system/exec/kill` and `GET /api/system/exec` (reads `exec_heartbeat.json`: state, mode, heartbeat age; never
sizes, leverage or levels, D-33) in `api/routers/system.py`. The POST uses the existing `_json` content-type dependency
pattern (`api/routers/direction.py`) and a strict model `ExecKillRequest` (`ConfigDict(extra="forbid", strict=True)`,
`tier: Literal[1, 2]`, `reason: str` 1–200 chars): 415 for non-JSON, 422 for extra or invalid fields, 429 above
1 per second. `inbox.py` polls every 1 s and accepts **only** `action == "kill"` without a signature; any other unsigned
content is rejected and recorded. **Atomic, idempotent consumption:** parse and validate the file; in one
`BEGIN IMMEDIATE` insert the `kill_events` row with `inbox_request_id` (the UUID4, which must match the file name)
and `inbox_sha256` (or the `control_events` row for a signed or rejected file, keyed by `nonce` / `inbox_sha256`);
commit; then unlink the file. A `UNIQUE` conflict means "already ingested": no state change, just unlink. A Windows
`PermissionError` on unlink is non-fatal and retried on the next poll; the `UNIQUE` keys guarantee a re-read file never
re-applies, so a restart after a signed `reset` cannot re-lock from an old file. The API therefore can trigger Tier 1 or Tier 2 but cannot arm, reset,
disarm-and-rearm or change rules.

## (b) Deterministic top-down allocator (`allocator.py`, `sizing.py`)

### Contract

`allocate(inp: AllocatorInput) -> AllocatorOutput`, pure. `inp = (rules, ingest_cutoff, direction_snapshot,
portfolio_state, market_inputs, kill_overlay)`, where `rules` is the approved rule-set dict (its digest is
`approved_rule_version`), `portfolio_state` = equity (micro-USDC), per-sleeve per-instrument virtual positions,
venue positions; `market_inputs` = per instrument `mark`, `oracle`, `best_bid`, `best_ask`, `rv10`, `rv30`, `sz_decimals`,
`min_order_usd`, `max_leverage`, lake `data_day`s. Identical `canonical(inp)` ⇒ byte-identical `canonical(output)`:
only `+ − × ÷`, `sqrt`, `min`, `max`, `abs` on IEEE doubles (correctly rounded on every platform; no `log` / `exp`
inside the allocator), fixed iteration order (sleeves `htf, mtf, ltf, …`, instruments sorted), sizes quantised to
venue lots with round-half-even, notionals to integer micro-USDC. `rv10` / `rv30` are computed upstream with F3's
definitions on lake daily bars `as_of(t_decision, ingest_cutoff)` and recorded as inputs.

### Rule set (owner-approved by signed `approve_rule_set`; values below are defaults to approve)

`instruments` (default `BTC`; `ETH` allowed), `sleeves[{id, lane, budget b_s, instrument_weights u_{s,i}
(Σ|u| = 1), aim_weight φ_s, deadband δ_s, mu_hat_s, mu_source, T_s}]` with `htf` `b = 0.40`, `φ = 1.00`; `mtf`
`b = 0.30`, `φ = 0.90`; `ltf` `b = 0.20`, `φ = 0.75`; `δ_s = 0.075` (allowed `[0.05, 0.10]`); reserve `0.10`
unallocated `[SYNCED 22-12-26]`; `sigma_target σ* = 0.15` (annualised); `kelly_fraction κ = 0.25` (max 0.25);
`shrink_T0 = 1000` days; `trade_rate a = 0.5`; `allow_short = false` (Q1); `cycle_bounds` (table below, may only be
tightened); `limits` (c); `required_feeds` (dataset ids); `lane_source` and `profile_id` (Step V, see "Audit fixes"); `decision_time_utc` (same `t_k` rule as Step 5 `[STEP-5
SYNC]`). `mu_source ∈ {step6_report, manual}`; `step6_report` references a Step 6 report with `confidence_gate =
clears` `[STEP-6 SYNC]`; `manual` is allowed only in `dry_run` and is recorded as `unvalidated`.

**How a Step 6 report reaches exec (added 23-12-26).** Exec never opens `experiments.sqlite3`, so the report travels as a file, the same way as
a dossier in Step 11 b5:
1. On the site side the owner runs `python -m api.scripts.research_worker export-report --report <report_id> --trial <trial_id>`. It refuses unless the ledger
   verifies, `confidence_gate = clears`, the trial is in the report, the report is the **newest** of its campaign, and it counts every try:
   its `n_raw` equals the number of `trials` rows of the campaign, failed, cancelled and interrupted ones included (else `report-outdated`), and no job of the campaign is queued or
   claimed (else `campaign-busy`). Step 6 writes a report only when a validation run starts, so tries can be added after it, and its DSR then rests on too few. A new validation run
   decides again. It writes `report_proposal-<report_id>.json` (exclusive create): `report_id`,
   report digest, campaign id and `kind`, trial id with `spec_hash` and `run_digest`, instrument, cadence, `ingest_cutoff`, `confidence_gate` and `θ0` (Step 11 (d)).
   It imports nothing from `api.execution`.
2. The owner copies the file to the exec data root's `state/exec_reports/`. `owner_cli compose-rule-set` reads it as plain JSON, and the signed rule set
   carries per sleeve `provenance = {source: "step6_report", report_id, report_digest, trial_id, report_proposal_sha256}`.
3. On `approve_rule_set`, exec hashes the file and `rules.py` checks its content. Codes: `report-file-missing`, `report-hash-mismatch`,
   `report-not-clears`, `report-instrument-mismatch`, `xs-factor-not-executable` (from `kind`). A sleeve with `step6_report` and no provenance is
   rejected in every mode, `dry_run` included.

### 1. Cycle bounds (hard, portfolio-wide)

| `lanes.cycle` | Net exposure (× equity) | Gross cap |
|---|---|---|
| `confirmed`, reading `+1` (Bull) | `[−0.25, +1.50]` | `2.0` |
| `confirmed`, reading `−1` (Bear) | `[−1.00, +0.25]` | `1.5` |
| `conflicted`, `stale`, `insufficient`, `cycle-unavailable`, `unconfigured`, snapshot unavailable | `[−0.35, +0.35]` | `1.0` |

`net = Σ_i W_i`, `gross = Σ_i |W_i|` (BTC and ETH both directional; beta-neutral sleeves add to gross only
`[SYNCED 22-12-26]`). `allow_short = false` is applied **per sleeve** in step 2, so `Σ_s A*_{s,i} = W_i ≥ 0` holds
identically and sleeve books never drift from venue positions.

### 2. Sleeve targets (vol target capped by shrunk ¼-Kelly)

For sleeve `s` on lane `ℓ(s)` and instrument `i`: `r_s = reading` if the lane status is `confirmed`, else `0`
(a degraded lane contributes nothing). `σ̂_i = max(rv10_i, rv30_i)`; missing or `≤ 0` ⇒ target 0,
`sigma-unavailable`.
- Vol target: `w^vt = b_s · |u_{s,i}| · σ* / σ̂_i`.
- Shrunk drift: `μ̃_s = max(0, μ̂_s) · T_s / (T_s + T0)` (annualised; toward zero).
- Kelly cap: `w^k = b_s · κ · |u_{s,i}| · μ̃_s / σ̂_i²`. `μ̃_s = 0` ⇒ sleeve flat (no validated edge, no position).
  Because `Σ_s b_s ≤ 1`, the sleeves on one instrument together never exceed `κ = 0.25` of the largest sleeve's full
  Kelly fraction.
- `w_{s,i} = r_s · sign(u_{s,i}) · min(w^vt, w^k)`; if `allow_short = false`, `w_{s,i} = max(0, w_{s,i})`; aim
  `A_{s,i} = φ_s · w_{s,i}`.

A volatility spike raises `σ̂` through `rv10` at once and shrinks both terms.

### 3. Clamp the aggregate aim

`A_i = Σ_s A_{s,i}`. If `net(A) > hi`, scale every positive `A_{s,i}` by `(hi − Σ negatives) / Σ positives`;
symmetric for `net < lo`. Then if `gross(A) > G`, scale all by `G / gross`. Scaling is applied per sleeve, so
attribution is kept. Because every bound interval contains 0 and both constraints are convex, uniform scaling never
re-violates the net bound. **Tier 1 overlay (`THROTTLED`):** the active net bounds and gross cap are halved
(`[lo/2, hi/2]`, `G/2`) before the clamp, and all aims are × 0.5 after it.

### 4. Partial adjustment, deadband, netting

- Per sleeve and instrument, current virtual position `x` (× equity): `x' = x + a · (A* − x)` (Gârleanu–Pedersen
  partial adjustment toward the clamped aim `A*`; slower sleeves already carry a smaller `φ`).
- Deadband: if `|A* − x| ≤ δ_s · |A*|`, then `x' = x`. If `A* = 0` and `|x| · equity < min_order_usd`, `x' = 0`
  (snap). If `|A* − x'| · equity < min_order_usd`, `x' = A*`.
- **Breach override:** if the aggregate `Σ_s x'` (or the current portfolio) is outside the active Cycle bounds or gross
  cap (Cycle flip, Tier 1 halved caps, a deadband freeze), set every `x' = A*` (full adjustment), origin `breach`,
  urgency `urgent`. Under `THROTTLED`, every sleeve with `|x| > |A*|` or a sign opposite to `A*` also moves to `A*` in
  one step (origin `tier1`), so the exposure cut executes at once instead of decaying.
- Netting: `Δ_i = Σ_s (x'_{s,i} − x_{s,i}) · equity`; one intent per instrument if `|Δ_i| ≥ min_order_usd`, else
  none and the sleeve books do not move. **Dust exemption:** when the netted target `Σ_s x'_{s,i} = 0` and the venue
  position is non-zero and `≥ 1 lot`, a `reduce_only` full-close intent is emitted whatever its notional (Hyperliquid
  accepts `reduceOnly` closes below the $10 minimum `[STEP-10 SYNC]`).
- **Flip decomposition:** if the venue position `q_i` and the netted target `q'_i` have opposite signs, emit two
  ordered intents: (1) `reduce_only` close of `|q_i|` (`<client_id>-close`), (2) a separate risk-increasing open of
  `|q'_i|` (`<client_id>-open`), submitted only after (1) is fully filled. Each is checked by the firewall on its own,
  so a blocked open (Tier 1, F5, F2, F3) never blocks the close to flat. Fills are attributed back to sleeves pro rata to their deltas
  (largest-remainder on lots, sleeve order fixed), so opposite sleeve moves on one instrument never cross the spread.

### 5. Perp urgency (never bounds, sizes or signs)

Perp applies only to `BTC` intents. A risk-increasing intent of sign `d`: Perp confirmed reading `== −d` ⇒ `patient`
(post-only `ALO` at the near-side best quote; if unfilled by the next decision it is cancelled, not chased); otherwise
`normal`. Risk-reducing intents are `normal`; Tier 2 and `breach` intents are `urgent`. Urgency maps to `tif` and limit
price in the gateway within the collar (c). Changing the Perp input changes only `urgency` / `tif` (E4).

### Output

`AllocatorOutput = {targets W_i, sleeve_aims, sleeve_positions_next, intents[], codes[] (e.g. sigma-unavailable,
breach, deadband-hold, below-min-notional), bounds_applied}`; `outputs_sha256` is recorded with the decision.

## (c) Stateless pre-trade firewall and three-tier kill switches

### Firewall (`firewall.py`, pure)

`check(intent, portfolio, market, health, headroom, bounds, limits) -> Verdict(pass | block, rule_codes)`. Every intent
(allocator, Tier 1, Tier 2, breach) is checked and recorded in `risk_checks` before `gateway.submit`. **Risk-reducing**
means `reduce_only = true` and the position after fill has the same sign and a smaller or equal absolute size (a flip
through zero is risk-increasing).

| Rule | Check | Risk-reducing intents |
|---|---|---|
| F1 Order notional | `size · limit_px ≤ limits.max_order_usd` | Tier 2 flatten chunks must be `≤ limits.max_flatten_chunk_usd` (chunking by `killswitch.py`, below); other risk-reducing intents are exempt. |
| F2 Per-asset leverage | `|position_after| · mark / equity ≤ min(limits.max_asset_leverage, venue max_leverage tier)` | Exempt. |
| F3 Portfolio leverage | `net_after` within the active Cycle bounds; `gross_after ≤` Cycle cap and `limits.max_gross` | Exempt. |
| F4 Price collar | Risk-increasing: `|limit_px / oracle − 1| ≤ 0.02` **and** `|limit_px / mark − 1| ≤ 0.02`; a marketable order carries a protective limit at the collar edge | **Protective collar** `limits.reduce_collar` (default `0.08`, allowed `[0.05, 0.10]`) around the executable reference only: near-side best (best bid for a sell, best ask for a buy) when the snapshot is fresh, else `mark`. The oracle is never required, so a mark/oracle dislocation cannot block a flatten. No fresh book and no mark ⇒ `no-executable-reference`: not submitted, retried by the flatten loop. |
| F5 Health interlock | Every `required_feed` is `ok` in `read_health_snapshot()`: `current` ⇒ `ok`; `warning` ⇒ `stale`; `unavailable`, `breaker_open`, `upstream_blocked`, `error`, `bootstrapping`, any `turned_off_*` or unknown value ⇒ `unreachable`; a `quarantine_log` entry newer than `last_success_utc` ⇒ `quarantined`; no row ⇒ `unknown`; supervisor heartbeat older than 60 s ⇒ all `unreachable`. **Step R's `data_state` (R3, added 23-12-26):** each row of the snapshot carries it beside `status`. `dual_verified`, `healthy_single` ⇒ `ok`; `fallback_active` ⇒ `stale`; `stale_last_good` ⇒ `stale`, past the TTL `unreachable`; `quarantined_broken` ⇒ `quarantined`; `creator_disabled` or an unknown word ⇒ `unreachable`. Both fields are mapped and the **worse** result counts (`ok` < `stale` < `quarantined` < `unreachable`); without a `data_state` (R3 not merged) `status` decides alone | Exempt (closing risk is always allowed). |
| F6 Rate headroom | `headroom.remaining − 1 ≥ limits.rate_reserve` (default 50 requests) | May use the reserve down to 0; at 0 ⇒ `rate-exhausted`, retried by the flatten loop. |

Unknown inputs block (fail closed) for risk-increasing intents only.

### Kill switches (`killswitch.py`, pure; evaluated every 15 s and at every decision)

Daily loss = `(E_day_start − E_now) / E_day_start`, `E` in micro-USDC marked at `mark`. Drawdown = `(HWM − E_now) /
HWM`, HWM since the last signed `reset` or first arm. **Both baselines are ledger state** (`equity_marks`): a mark is
appended at the first tick after 00:00 UTC (`day_roll`), at `arm`, `reset`, every decision, every process start
(`restart`), and whenever equity exceeds the recorded HWM by more than 1 bp (`new_hwm`; at most one per minute, and the
kill check uses `max(recorded HWM, in-memory HWM)`). On restart, `E_day_start` = the `day_roll` mark of the current UTC
day; if the process was down at 00:00, the last mark of the previous day if it is within 1 h of 00:00, else the first
mark after restart, flagged `day-start-late`. HWM = max `hwm_micro` since the last `reset` / first arm. Deposits and
withdrawals shift both baselines by `transfer_micro` (`transfer` rows); none exist in `dry_run`, and Step 10 must emit
them for live USDC transfers `[STEP-10 SYNC]`.

| Tier | Triggers (strict `>`) | Action |
|---|---|---|
| **1 Soft throttle** | daily loss `> 2 %`; external drift signal (interface `DriftSignal.active() -> bool`; Step 9 sources: `api_request` tier 1 only; Step 11 adds CUSUM/SPRT) | `THROTTLED`: risk-increasing intents blocked (`tier1-no-new-risk`); allocator aims × 0.5 (reducing intents flow); `urgent` alert via `alerts.py`, sent at any hour. |
| **2 Hard flatten** | daily loss `> 4 %`; drawdown `> 10 %`; reconciliation drift; a required feed or the gateway market data not `ok` for `> 300 s`; `api_request` tier 2; chain break | `LOCKED` persisted as a `kill_events` row; `urgent` alert; then the **flatten-convergence loop** below. Signed `reset(lock_digest)` only. |
| **3 Exchange-native failsafe** | Contract, not a trigger | While `ARMED` / `THROTTLED` with any open order or position: `gateway.schedule_cancel(now + 120 s)` refreshed every 30 s (deadline never closer than 60 s); one resting `reduce_only` protective stop per open position at `limits.catastrophic_stop` (default 15 % adverse from entry VWAP), resized on every position change. On clean `disarm` / SIGTERM: `cancel_working(include_protective = false)` then `clear_schedule_cancel()`, so kept positions keep their stops. On every `process_start` with open positions, protective stops are re-placed (risk-reducing, allowed in any state) and an `urgent` `restart-with-positions` alert is sent. A refused or failed Tier 3 call ⇒ Tier 2. Step 10 implements it on Hyperliquid `[STEP-10 SYNC]`: a fired `scheduleCancel` cancels **all** open orders, trigger stops included, so after a hard crash the switch only stops stale entry orders; stop protection after a crash depends on the restart path above plus Step 11's process watchdog and alert. |

**Flatten-convergence loop (`LOCKED`).** `killswitch.flatten_plan(positions, market, limits, lock_digest, attempt k)`
(pure) emits, per open position, `reduce_only` `urgent` chunks `≤ limits.max_flatten_chunk_usd` with deterministic
client ids `<base>-a<k>-c<i>`, `base = sha256(lock_digest ‖ instrument)[:24]`; F1 checks each chunk against that cap.
While `LOCKED` and any position or working non-protective order remains, `main` runs attempts `k = 0, 1, 2, …`:
`cancel_working(include_protective = false)`, fresh `account_snapshot()`, `flatten_plan`, firewall, submit; then waits
`min(5 · (k + 1), 15)` s (5, 10, 15, 15, … s). Every attempt is a `flatten_attempt` row. Protective stops stay until
the instrument is flat, then are cancelled. If positions remain open 60 s after the lock, an `urgent`
`flatten-not-converged` alert is sent, repeated every 10 min until flat. Outages and `rate-exhausted` only delay
attempts; the loop never stops while exposure remains.

**Reconciliation:** every 60 s and after every gateway reconnect, venue positions from `account_snapshot()` vs
positions folded from ledger fills; drift `> max(1 lot, 0.1 % of position notional)` on any instrument, or an open
order outside the **known-order set**, ⇒ Tier 2 (`reconciliation-drift`). Known orders = acked, non-terminal intents
from `intents` / `gateway_events` **plus** active protective stops (`protective_stop` rows not followed by a
`protective_stop_cancel` or fill). In Step 9 the venue is `DryRunGateway` / `FakeGateway`.

**Alerts (`alerts.py`):** `AlertSink.send(severity ∈ {info, urgent}, code, text)`. Write the `alerts` outbox row, then
`TelegramBotApi(token).send_message(chat_id, redact_secrets(text))` with the existing `TELEGRAM_BOT_TOKEN` /
`TELEGRAM_CHAT_ID` from the exec process environment, then record the result. No quiet-hour check for `urgent` (X4);
unset credentials ⇒ `not_configured` recorded, trading logic unaffected.

## (d) Venue gateway, files, non-goals and the Hard Exit Gate

### `VenueGateway` (`gateway.py`, `typing.Protocol`)

| Method | Returns / effect | Notes |
|---|---|---|
| `mode` | `"dry_run"` in Step 9 | `live` only from Step 10, behind a new signed `arm` mode. |
| `meta()` | instruments, `sz_decimals`, `min_order_usd`, max-leverage tiers | |
| `market_snapshot(instruments)` | mark, oracle, best bid/ask, funding rate, `ts_utc`, `staleness_class ∈ {live, dry_run_bar}`, `flags` | `live`: older than 60 s ⇒ unavailable. `dry_run_bar`: older than two bar intervals (2 h for 1 h bars) ⇒ unavailable. The 300 s Tier 2 outage counts only `unavailable` snapshots. |
| `account_snapshot()` | equity (micro-USDC), positions, open orders, `ts_utc` | Reconciliation source. |
| `rate_limit_headroom()` | `remaining`, `reset_hint_utc` | F6. |
| `submit(intent)` | `Ack(client_id, accepted, reason)`; idempotent on `client_id` | |
| `cancel_working(include_protective: bool)`, `fills_since(cursor)` | | Fills are appended to `gateway_events`. |
| `schedule_cancel(deadline_utc)`, `clear_schedule_cancel()`, `place_protective_stop(instrument, side, trigger_px, size)`, `cancel_protective_stop(id)` | Tier 3 | Stops are `reduce_only` always. |

Errors: `GatewayUnavailable` (counts toward the 300 s outage), `GatewayRejected(code)`. Step 9 implementations:
`DryRunGateway` (deterministic: fills `normal` / `urgent` at the collar-bounded limit or the opposite best, `patient`
only when the next snapshot trades through; Hyperliquid Tier-0 fees from `hl_params.py`, parity-tested against Step 5's
constants `[STEP-5 SYNC]`; synthetic snapshot from the lake `as_of(t, ingest_cutoff)`, `staleness_class = dry_run_bar`:
`mark` = close of the latest closed Hyperliquid perp 1 h bar (the execution-bar series Step 5 uses `[STEP-5 SYNC]`);
`oracle` = latest `perp:hyperliquid:<COIN>:-:oracle_px` snapshot `≤ t`, else `mark` flagged `oracle-proxy`;
`best_bid` / `best_ask` = `mark · (1 ∓ 0.5 · s / 1e4)` with `s` = latest `…:1d:impact_spread_bps`, else 10 bps flagged
`spread-proxy`; funding from the lake funding series; `ts_utc` = bar close. `t` is wall clock in forward `dry_run` and
an injected clock in historical stepping) and
`FakeGateway` (tests: scripted shocks, outages, drifts, rejections). Step 10's `NautilusHyperliquidGateway` must pass
the same contract suite (`test_gateway_contract.py`, parametrised by implementation) `[STEP-10 SYNC]`.

### Touched (Step 9)

New `api/execution/` (modules in (a)); `api/data/exec_kill_request.py`; `api/routers/system.py` (two routes) and its
model; `api/data/supervisor_store.py` (`read_health_snapshot()` only); tests `api/tests/execution/test_{allocator,
sizing,determinism,replay,ledger,state_machine,commands,inbox,firewall,killswitch,alerts,gateway_contract,dryrun,
scenarios}.py`; guards: new `test_execution_boundary.py`; `test_tooling_isolation.py` (wheel list +
`"execution"`); `test_freshness_coverage_guards.py` (`"execution"` in both scan tuples; `SQLITE_CONNECT_ALLOWLIST +=
"api/execution/ledger.py"`); `test_perp_label_scope.py` (scan `api/execution`); `api/pyproject.toml` (wheel packages;
`cryptography==50.0.1` as a direct dependency); `api/uv.lock` (root requirement line only); `.gitignore`
(`*.exec-owner-key.pem`) with a tracked-file guard like `test_no_tracked_approval_files`.

### Strictly untouched

`api/analytics/direction.py`, `direction_sources.py`, `api/data/direction_store.py`, `api/data/perp/*`,
`freshness_supervisor.py`, `telegram_notifier.py`, `catalog_store.py`, `experiments_queue.py`, `api/analytics/backtest/`,
every page and component under `web/`, `deploy/` (no task, unit or launcher), `process/context/decisions.md` and
`north-star.md` (D-42 is recorded at UPDATE PROCESS after owner approval).

### Non-goals

Step 10: NautilusTrader Hyperliquid adapter, EIP-712 / agent wallets, any venue key or signing client, testnet,
paper/shadow soak, live mode. Step 11: Linux host and systemd rollout, micro-live capital, TCA calibration, CUSUM/SPRT
alpha-decay monitors, meta-labeling. Also: Narrative / Pair Trading sleeve logic (slot and reserve only `[POST-MERGE
SYNC]`), any page showing size, leverage or levels (D-33), multi-venue routing, HIP-3, intraday sleeves, optimisers.

### Hard Exit Gate (all must pass)

| Gate | Test | Pass condition |
|---|---|---|
| E1 Deterministic replay | `test_determinism.py`, `test_replay.py` | 10,000 seeded random `AllocatorInput`s: two in-process runs and one fresh-subprocess run give byte-identical `canonical(output)`; a 90-day `FakeGateway` dry run with `RecordedSnapshotProvider`, then `python -m api.execution.replay --verify`, recomputes every decision: 100 % `outputs_sha256` match; the same suite on the owner PC (Windows) matches the CI (Linux) digests for a fixed seed set. |
| E2 Purity | `test_execution_boundary.py` | Rule 4 modules pass; planted `datetime.now()`, `random.random()`, `open()` each fail red. |
| E3 Cycle bounds | `test_allocator.py` (property, 5,000 cases) | `net(W) ∈` bounds and `gross(W) ≤` cap for every Cycle status in the table; `allow_short = false` ⇒ no `W_i < 0`; Bull → Bear flip reaches the Bear bounds in one decision via `breach`. |
| E4 Perp never rewrites | `test_allocator.py` | Over all Perp inputs (`+1`, `0`, `−1`, `unavailable`, lock error) targets, aims and sizes are bit-identical; only `urgency` / `tif` differ. |
| E5 Sizing | `test_sizing.py` | Golden values for `w^vt`, `μ̃`, `w^k` (with `b_s`), `min`; three active BTC sleeves never exceed `κ` × the largest sleeve's full Kelly; `σ̂` uses `max(rv10, rv30)`; `μ̂ ≤ 0` ⇒ flat; `σ̂` missing ⇒ `sigma-unavailable`. |
| E6 Adjustment and netting | `test_allocator.py` | Golden sequences: partial step `a = 0.5`; a deviation exactly `δ·|A*|` holds; snap rules; two sleeves with opposite equal deltas on BTC emit no intent; fill attribution sums exactly to the fill; with `allow_short = false` and one sleeve short-signalled, `Σ_s A*_{s,i} = W_i ≥ 0` exactly and sleeve books equal venue positions after 1,000 random decisions; a 1-lot position worth less than `min_order_usd` with target 0 emits one `reduce_only` full close; under `THROTTLED` a `+0.80x` Bull position reaches its halved aim in one decision. |
| E7 Ledger | `test_ledger.py` | `UPDATE` / `DELETE` raise on every table; a one-byte edit fails `verify()` and forces `LOCKED`; a crash injected between a row and its `chain` row leaves neither; `SchemaVersionError` on `user_version = 2`; `equity_marks` and the `UNIQUE` inbox columns exist and are chained; no file outside `api/execution/ledger.py` mentions `exec_ledger`. |
| E8 Isolation | `test_execution_boundary.py` | Rules 1–3 and 5 pass on `main` + Step 9; planted `from api.execution import allocator` in `api/routers/system.py`, `import api.data.attention.llm_client` in `api/execution/main.py`, and an Ed25519 private-key load in `api/analytics/` each fail red. |
| E9 State machine | `test_state_machine.py`, `test_commands.py`, `test_inbox.py` | Exhaustive (state × event) table equals (a); restart after `ARMED` ⇒ `DISARMED`; restart after Tier 2 ⇒ `LOCKED`; forged, expired, replayed-nonce, stale-`control_head` and `mode = live` commands are rejected and recorded; an unsigned inbox file with `action` `arm`, `reset` or `disarm` is rejected; `approve_rule_set` is applied in `DISARMED` / `LOCKED` and rejected in `ARMED` / `THROTTLED`; a kill file whose unlink fails with `PermissionError` (and a crash after the ledger commit) is re-read after a signed `reset` without re-locking; the POST route returns 415 for non-JSON and 422 for an extra field; `POST /api/system/exec/kill` reaches `THROTTLED` / `LOCKED` within 2 s and no API route can produce any other transition. |
| E10 Firewall | `test_firewall.py` | Each rule at its boundary (collar exactly 2 % passes, `2 % + 1e-9` blocks); every F5 status value and every `data_state` that does not map to `ok` blocks a risk-increasing intent and passes a `reduce_only` close; `current` with `healthy_single` or `dual_verified` passes; `current` with `quarantined_broken` blocks; the test walks Step R's own list of states, so a new word without a mapping fails red; a flip through zero is risk-increasing; a `+q → −q'` flip under Tier 1 (and under a stale F5 feed) with `allow_short = true` decomposes into a passing close to flat and a blocked open; a flatten with `|mark / oracle − 1| = 0.06` passes the protective collar; F6 reserve honoured and `rate-exhausted` at 0. |
| E11 Tier 1 | `test_killswitch.py`, `test_alerts.py` | Daily loss 2.01 % ⇒ `THROTTLED`, aims halved, no risk-increasing intent passes; exactly 2.00 % does not trigger; at 02:00 Brussels the fake Telegram transport receives the `urgent` alert, and the outbox row precedes the send. |
| E12 Tier 2 | `test_killswitch.py`, `test_scenarios.py` | Each trigger (4.01 % day, 10.01 % drawdown, injected position drift, 301 s feed outage, 301 s gateway outage, API request) ⇒ `cancel_working` called, chunked `reduce_only` flatten intents with ids `<base>-a<k>-c<i>` pass the firewall, `LOCKED` persisted and kept after restart; only `reset(lock_digest)` clears to `DISARMED`. **Restart persistence:** a −3 % day then restart then −1.1 % trips Tier 2 (daily loss 4.1 % from the persisted `E_day_start`); a −9 % drawdown then restart then −1.2 % trips the drawdown switch. **Convergence:** with the gateway down for 10 min, or headroom 0 for 2 min, the loop retries on the 5/10/15 s schedule and is flat within one attempt of recovery; positions still open at 60 s ⇒ one `flatten-not-converged` alert. |
| E13 Tier 3 contract | `test_gateway_contract.py` | Over a 24 h fake clock while armed with positions: every `schedule_cancel` deadline is in `[now + 60 s, now + 120 s]`; exactly one protective stop per open position, resized on change; a refused Tier 3 call ⇒ Tier 2; a clean `disarm` calls `cancel_working(include_protective = false)` then `clear_schedule_cancel()` and leaves every stop resting; a restart with open positions re-places stops and alerts; active stops are in the known-order set and never trigger `reconciliation-drift`. Runs against `DryRunGateway` and `FakeGateway`. |
| E14 Shock scenarios | `test_scenarios.py` | Golden ledger sequences for: −15 % in one hour with a 6 % mark/oracle dislocation (flatten completes), supervisor heartbeat stale, duplicate and out-of-order fills, rate headroom at 0, Cycle `stale` mid-position. |
| E15 Guards | full `api/tests/tooling_guards/` + `pnpm --filter web test` | All green with only the guard diffs under Touched; `find_telegram_leaks` clean; `test_perp_label_scope.py` green with `api/execution` scanned. |
| E16 Live systems untouched | `test_scenarios.py` | Across the dry-run suite: `history.sqlite3`, `supervisor.sqlite3` and `confirmations.jsonl` sha256 unchanged; no write under `lake/`. |
| E17 Dependencies and network | `uv lock --check`, `test_execution_boundary.py` | `uv lock --check` passes; no package added or version changed in `uv.lock`; with `socket.socket` patched to raise, a full dry run makes no connection except through `TelegramBotApi`. |
| E18 Dry-run gateway | `test_dryrun.py` | A 90-day historical stepping run on a fixture lake raises no Tier 2 outage; snapshot fields follow the mapping exactly (`oracle-proxy` and `spread-proxy` when those series are missing); a bar older than 2 h makes the snapshot `unavailable`; the 60 s `live` rule is exercised only through `FakeGateway` (E12, E14). |

## Owner decisions (resolved in r2)

| # | Item | Decision |
|---|---|---|
| Q1 | Shorts vs D-33 long-only. | `allow_short = false` by default (Bear caps net at `+0.25x`) until a dedicated D-number approves shorts; unit tests also run `allow_short = true` to prove the flip decomposition (E10). |
| Q2 | Rule-set defaults. | Confirmed: `σ* = 0.15`, `φ` 1.00 / 0.90 / 0.75, `a = 0.5`, `T0 = 1000` days, `catastrophic_stop = 15 %`, all stored in signed `rule_sets`, never hard-coded. |

## Narrative sync log (14-12-26)

Checked against `origin/main` 5d4b4b7e (full 5d4b4b7e4ab030b571f1b6d952a4dd00de466750). Slice A = PR #289, merge commit 91eb1ed5 (pre-slice-A parent 5c391563). Slice B (branch `claude/narrative-onboarding-followup-b`, PLAN-B 13-12-26) is planned, not built, so class 3 rows describe the plan and must be rechecked after it merges. Class: 1 resolved by slice A, 2 unchanged by slice A and still pending Pair Trading or slice B, 3 affected by slice B, 4 real conflict or needed spec change. Summary and recheck list: `quant-platform-step1_09-12-26/narrative-sync_14-12-26.md`. The status line is unchanged.

| ID | Where (section, line) | Class | Fact on main | Effect on this step |
|---|---|---|---|---|
| S9-01 | Rule set l.191 reserve `0.10 unallocated [SYNCED 22-12-26]`; Facts X6, l.42 | 2 | No Narrative or Pair Trading sleeve code exists on main. Collected perp history is BTC and ETH only (`perp.paths.SYMBOLS`); confirmed Perp readings are BTC only. | Closed 22-12-26: the 10 % reserve stays unallocated; sleeves are BTC and ETH. A Narrative or Pair sleeve would be a new spec. |
| S9-02 | Cycle bounds, l.206 beta-neutral sleeves add to gross only `[SYNCED 22-12-26]` | 2 | Beta definition lives in `co_movement.py` and `pair_context.btc_exposure` (pair_context.py:60), unchanged. | Closed 22-12-26: definitions unchanged; no beta-neutral sleeve exists in this plan, so the rule is only a bound. |
| S9-03 | Non-goals, l.372 `Narrative / Pair Trading sleeve logic (slot and reserve only)` | 3 | Slice B makes pair activation zero-touch (approved overlay identity rows, rolling probation) and changes which coins enter the Pair Trading list, but keeps `hyperliquid-perp` bars `pending` and adds no Hyperliquid mapping or execution field. | Still slot and reserve only. A future Pair sleeve must read membership from `attention/universe_pit` (point in time) and map coin id to a Hyperliquid name through Step 1's universe, not the identity registry. Recheck OD-B14 at slice B merge. |


### Slice B merged, 1c6bb9fd

Checked 14-12-26 against the merged code (PR #294, merge 1c6bb9fd, includes the review fixes after 755e9c96). Merged code, not the plan. Tags above changed from `[SLICE-B SYNC]` to `[SYNCED 14-12-26 (slice B, 1c6bb9fd): ...]`.

| Item | Result | Effect |
|---|---|---|
| S9-03 | `hyperliquid-perp`, `binance-usdm`, `bybit-linear` still `pending`; no Hyperliquid mapping or execution field added by slice B. The overlay validator would accept an overlay row naming a pending source (see Step 5 S5-06), but nothing collects or executes from it. | Still slot and reserve only. Class 4 caveat: a future sleeve must gate on `sources.json` approval, not on the presence of a registry row. |

## Review log (r1 → r2)

| # | Sev | Finding | Fix in r2 |
|---|---|---|---|
| 1 | CRITICAL | F4 needed oracle and mark within 2 % for a flatten; F6 could block it; no retry while `LOCKED`. | Protective collar 5–10 % (default 8 %) on the executable reference only; `rate-exhausted` / `no-executable-reference` retried by a 5/10/15 s flatten-convergence loop with a 60 s alert (E10, E12, E14). |
| 2 | CRITICAL | A netted sign flip was blocked whole under Tier 1 or F5. | Flip decomposed into a `reduce_only` close then a separate open (E10). |
| 3 | CRITICAL | `E_day_start` and HWM lived only in memory. | `equity_marks` table and restart rules; `transfer_micro` `[STEP-10 SYNC]` (E12). |
| 4 | HIGH | `scheduleCancel` wipes resting stops; stops missing from reconciliation's known set. | `clear_schedule_cancel()` on clean disarm; crash behaviour documented `[STEP-10 SYNC]`; stops re-placed on restart; stops in the known-order set (E13). |
| 5 | HIGH | Unsigned kill files had no idempotency or consumption rule; route validation unspecified. | `inbox_request_id` / `inbox_sha256` `UNIQUE`; ingest in `BEGIN IMMEDIATE`, then unlink with non-fatal retry; `_json` + strict `ExecKillRequest` (E9). |
| 6 | HIGH | Short clamp broke sleeve attribution; Kelly cap ignored `b_s`; Tier 1 cut decayed slowly. | Per-sleeve `max(0, ·)`; `b_s` in `w^k`; halved caps and one-step cut under `THROTTLED` (E5, E6). |
| 7 | HIGH | `DryRunGateway` snapshot contradicted the 60 s rule and the lake schema. | Exact synthetic mapping; `staleness_class` `live` vs `dry_run_bar` (E18). |
| 8 | HIGH | `direction.snapshot()` reads page caches and blocks historical stepping. | Matrix cell `cache/` read-only; injectable `SnapshotProvider` (live vs recorded). |
| 9 | MEDIUM | Dust positions could never close; `approve_rule_set` missing from the state table. | `reduce_only` full-close exemption from `min_order_usd`; rows for `approve_rule_set` (E6, E9). |
| 10 | MEDIUM | Flatten chunking owner and ids unspecified; governance not synced. | `killswitch.flatten_plan` chunks with `<base>-a<k>-c<i>` ids checked by F1; D-42 location sync note in X1. |

## Sources checked (09-12-26)

`main` `96121ac`: `api/analytics/direction.py`, `api/data/perp/confirmation_log.py`, `api/data/freshness_supervisor.py`,
`api/data/supervisor_store.py`, `api/data/telegram_notifier.py`, `api/analytics/perp/volatility.py`,
`api/tests/tooling_guards/{test_import_boundary,test_tooling_isolation,test_freshness_coverage_guards}.py`,
`api/pyproject.toml`, `api/uv.lock`, `deploy/systemd/`; `governance-d39-d42-draft.md` r3; Step 1 r5 (`2ab12e5`);
Step 5 r3; Step 7 (`3f1d744`, paths and schema only); roadmap §1.3, §1.5, §6.2, §6.3.

---

## Addendum MF: factor results never reach the allocator (approved with D-42, validated with the MF spec r1.2)

Source: MF spec (`momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`, r1.2) section 12. `rules.py` rejects a
rule set whose `mu_source = step6_report` references a report of kind `xs_factor` (code `xs-factor-not-executable`);
test AC-MF-29. Execution scope stays D-42 (BTC, ETH, long-only); a live factor needs a new owner decision.

## Note: Step 12 (18-12-26)

`step-12-portfolio-trade-tracking-spec.md` (r1.1.1, D-47 approved 19-12-26) slice 12C reuses `GET /api/system/exec` and
`POST /api/system/exec/kill` unchanged for a kill-request dialog on `/portfolio`, and asks that the import boundary list
the pure module `api/analytics/portfolio/nav_units.py` if Step 11 reuses it `[STEP-9 SYNC]`.

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | On main | Effect |
|---|---|---|
| Sleeves | No Narrative or Pair Trading sleeve; perp history is BTC and ETH | S9-01, S9-02 closed: reserve stays unallocated, sleeves are BTC and ETH |
| Guard pins | SQLite opener count pinned | The PLAN raises it for the ledger opener |
| Source approval | Hyperliquid bars pending in `sources.json` (Pair Trading display only) | Execution uses its own venue data under D-42; not a gate |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Openers | This step adds one SQLite opener, `api/execution/ledger.py`. |
| Data root | `<SCREENER_DATA_ROOT>` of the exec units is `/var/lib/my_site_exec` (live) or `/var/lib/my_site_exec_paper` (Step 10), never the site's own data root (ops c4). |
| Step 6 report without a dossier (found 23-12-26) | The spec allowed `mu_source = step6_report` but did not say how exec sees the proof. Now a file whose hash is in the signed rule set. New: `export-report` in `research_worker.py`; tests in `test_commands.py` for each exec code, with one changed byte in the file as the planted violation, and in `test_research_worker.py` for `export-report`: a failed try added after the report gives `report-outdated`, a queued job gives `campaign-busy`. |
| F5 and Step R's states (found 23-12-26) | F5 knew only today's status words, so with Step R's new words every healthy feed would have read as `unreachable` and Tier 2 would have closed the positions after 300 s. Both fields are mapped now. |
| Step V (approved 23-12-26): two fields | Phase V-5 adds `lane_source` (`confirmed`, the default, or `computed`) and `profile_id` (needed with `computed`) to the rule set. With `confirmed` the block of calculated readings is ignored and nothing in it can change an order. |
| Step V (approved 23-12-26): statuses | With `computed`, `calculated` counts as this step's `confirmed`, `open` as `conflicted`, everything else as `insufficient`. Then the rules of (b) do the rest. |
| Step V (approved 23-12-26): fails closed | No block, an evaluation older than 8 hours, another profile (`profile-mismatch`) or a block that does not fit the schema: every lane is `insufficient` (`computed-unavailable`). The program never falls back to the confirmed readings by itself. With `computed`, `decision_time_utc` is 00:45 or later (`decision-before-evaluation`). |
| Step V (approved 23-12-26): never with real money | `computed` and every brake are refused with `mode = live` at `approve_rule_set`, at `arm` and at each decision (`computed-not-allowed-live`). |
| Step V (approved 23-12-26): a brake, only if campaign T finds one (T5) | One PR more, and not before that pass: field `sleeves[].brake`, a factor from 0 to 1; the line `A_{s,i} ← f_s · A_{s,i}` after step 2 and before the clamp; a lower factor is followed in one step, before the deadband (origin `brake`); the last valid factor and the time of its evaluation stand in every decision row; codes `factor-range`, `brake-missing` (nothing is bought) and `brake-expired` (after 72 hours the lowest factor). A brake can only lower exposure (D-52). |
| Step V (approved 23-12-26): Binance | It does **not** join `required_feeds`: a missing required feed closes every position after 300 seconds, and a late reading may not do that. |
| Consistency check (23-12-26) | "BTC only" (confirmed Perp readings) and "BTC and ETH" (collected history) stood side by side without saying that they are two things. They now do. |
| For the PLAN (24-12-26) | `required_feeds` has no default list in any spec. The PLAN proposes one, and the owner signs it with the rule set. A required feed that is not `ok` for 300 s closes every position and locks (owner, Step 11 Q3). The supervisor tries again after 60, 120 and 240 s, so three failed tries of one provider, about 7 minutes, are enough, also for a feed whose newest value is good for a day; and with Step R a switch to the second source (`fallback_active`) counts as `stale` too. Before the owner signs, the PLAN counts in `supervisor_events` (kept 14 days) how often each proposed feed would have done this, and puts the number beside it. No rule changes. |
