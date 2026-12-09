---
name: research:step-09-execution-core-allocator-spec
description: "Step 9 SPEC of the quant-platform roadmap: air-gapped execution package api/execution/ run by mysite-exec, hash-chained append-only exec_ledger.sqlite3, signed armed/disarmed state machine (dry-run only), deterministic top-down Direction Model allocator (Cycle bounds, risk-budgeted HTF/MTF/LTF sleeves, vol target capped by shrunk fractional Kelly, Perp urgency only, Garleanu-Pedersen partial adjustment, deadband, netting), stateless pre-trade risk firewall, three-tier kill switches, the abstract venue gateway contract and the Step 9 hard exit gate."
keywords: step 9, execution, mysite-exec, exec_ledger.sqlite3, hash chain, append-only, air gap, import boundary, d-42, armed, disarmed, ed25519, signed command, kill switch, allocator, cycle bounds, sleeves, volatility targeting, fractional kelly, garleanu pedersen, deadband, netting, perp urgency, risk firewall, price collar, freshness interlock, rate limit, venue gateway, dry run
date: 09-12-26
revision: r1 (09-12-26)
status: DRAFT (PENDING POST-MERGE SYNC). No PLAN, no code. Depends on D-42 approval, Steps 1 and 5, and on Step 6 for validated sleeve drift.
---

# Step 9: Execution core, allocator, risk firewall and kill switches

**STATUS: DRAFT (PENDING POST-MERGE SYNC)**. `[POST-MERGE SYNC]` items are re-checked against `main` after the
Narrative and Pair Trading merges; `[STEP-1 SYNC]`, `[STEP-5 SYNC]`, `[STEP-6 SYNC]` against those steps' merged code;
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
| X1 | D-42 / §1.5: package `api/execution/`. | `test_api_wheel_packages_unchanged` pins `["analytics", "data", "models", "routers"]`; `find_storage_and_db_violations` and `find_raw_atomic_write_violations` scan only `data, analytics, routers, scripts` (governance open question 1). | **Resolved: `api/execution/`** (a). One top-level prefix makes the air gap a one-line AST rule; under `api/data/` the routers' normal `api.data.*` imports would need a per-path carve-out. Cost: the wheel list gains `"execution"` and both scan tuples gain `"execution"` in the same change (E15). |
| X2 | §6.3: block on `stale` / `unreachable` / `quarantined` feeds. | `freshness_supervisor._normalize_status` stores `current` / `warning` / `unavailable` plus `breaker_open`, `upstream_blocked`, `bootstrapping`, `error` and toggle states; quarantines live in `quarantine_log` (`staging_quarantine.quarantine_payload`). | Mapping in (c) F5; an unmapped value counts as `unreachable`. |
| X3 | Firewall reads FreshnessSupervisor "read-only". | `SupervisorStore.__init__` runs `ensure_schema()` (DDL); only `supervisor_store.py` may `sqlite3.connect`. | New `supervisor_store.read_health_snapshot()`: `?mode=ro` URI, no DDL (same pattern as `direction_store.read_events`). |
| X4 | Tier 1 Telegram "bypassing quiet hours". | `TelegramNotifier.record_fault` suppresses only `severity == "warning"` 23:00–07:00 Brussels and persists alert rows in `supervisor.sqlite3`; `find_telegram_leaks` allows `api.telegram.org` only in `telegram_notifier.py`. | Exec never uses `TelegramNotifier` (it would write `supervisor.sqlite3`); it calls the stateless `TelegramBotApi.send_message` + `redact_secrets` after a ledger outbox row, with no quiet-hour check for `urgent`. |
| X5 | §6.2 / request: Bear net `[−1.00x, +0.25x]` (shorts). | D-33 PERP scope is long-only; D-42 draft: "any execution beyond D-33's long-only scope needs its own decision". | Bounds kept as specified; shorts gated by rule-set flag `allow_short` (default `false`, Q1). With `false`, negative targets clamp to 0. |
| X6 | §6.2: Perp ~10 % "standalone or modulator". | Request: Perp modulates urgency only; Perp history is BTC-only (D-33). | Modulator only; the 10 % budget is an unallocated reserve that Narrative / Pair sleeves may use `[POST-MERGE SYNC]`. |
| X7 | §6.3: Linux systemd host, `deploy/systemd/` templates. | Three units exist (`mysite-api/-web/-collector.service`); host rollout is Step 11. | Step 9 runs as a foreground CLI on the PC in `dry_run`; no unit, task or deploy change. |
| X8 | Direction labels for urgency (§6.2 "aggressive"). | `test_perp_label_scope.py` LABEL_PATTERN bans `aggressive`, `passive`, `delta neutral`, `bullish`, `bearish` in scanned trees. | Urgency values `patient` / `normal` / `urgent`; `api/execution/` is added to that guard's scan list (E15). |

## Facts on `main` that shape Step 9

| # | Fact | Consequence |
|---|---|---|
| F1 | `direction.evaluate(state, catalogue, now)` is pure apart from `store.digest`; `direction.snapshot()` reads `direction_store.read_events()` (`?mode=ro`) and `direction_sources.build_catalogue()`. Cycle reading `0` ⇒ status `conflicted`, reading `None`. | Exec captures `direction.snapshot()` once per decision and records it verbatim; the allocator consumes the recorded dict, so replay never re-reads history. |
| F2 | Perp readings: `confirmation_log.read()` (hash-chained JSONL, 2 s lock wait, `LogLockError` / `LogUnreadableError`); BTC only, long-only, closed daily UTC (D-33). | Perp input = latest confirmed reading or `unavailable`; never an error path. |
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
what" matrix: `mysite-exec` | `READ_ONLY` | none | none | `read_health_snapshot` only | `read_events` only | none);
`direction.snapshot()`; `confirmation_log.read()`. It writes only `exec_ledger.sqlite3`, `state/exec_heartbeat.json`
(through `cache._atomic_write_json`, every 15 s: state, mode, last decision digest, no sizes) and Telegram.

### `exec_ledger.sqlite3`

Sole opener `api/execution/ledger.py`, added by name to `SQLITE_CONNECT_ALLOWLIST` (D-42). WAL, `busy_timeout=15000`,
every write in `BEGIN IMMEDIATE` with F4's retry loop. `ensure_schema()` creates `user_version = 1`; any other value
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
- `kill_events(row_id, gseq, tier ∈ {1, 2}, trigger, detail_json, source ∈ {internal, api_request})`.
- `control_events(row_id, gseq, cmd ∈ {approve_rule_set, arm, disarm, reset, process_start}, nonce UNIQUE NULL,
  signer_fpr, verdict ∈ {applied, rejected}, reason, state_before, state_after)`.
- `gateway_events(row_id, gseq, kind ∈ {ack, fill, cancel_all, schedule_cancel, protective_stop, reconcile,
  unavailable}, payload_json)`; fills carry venue size, price, fee in integer micro-USDC.
- `alerts(row_id, gseq, severity, code, text_redacted, send_result)`: outbox row first, then the send result row.
- Triggers `BEFORE UPDATE` / `BEFORE DELETE` `RAISE(ABORT)` on every table. `ledger.verify()` walks the chain;
  `python -m api.execution.ledger --verify` is read-only. A broken chain ⇒ state `LOCKED` (`ledger-unverifiable`).
- **State is derived, never stored mutably:** replaying `control_events` and `kill_events` in `gseq` order gives the
  current state; positions and sleeve books are folded from `gateway_events` fills.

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
| `ARMED`, `THROTTLED` | signed `disarm`, or SIGTERM | `DISARMED` | Open dry-run orders cancelled; positions stay (they are reported, never auto-flattened on disarm). |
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
sizes, leverage or levels, D-33) in `api/routers/system.py`. `inbox.py` polls every 1 s, ingests each file once (its
sha256 recorded in `kill_events.detail_json`) and accepts **only** `action == "kill"` without a signature; any other
unsigned content is rejected and recorded. The API therefore can trigger Tier 1 or Tier 2 but cannot arm, reset,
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
unallocated `[POST-MERGE SYNC]`; `sigma_target σ* = 0.15` (annualised); `kelly_fraction κ = 0.25` (max 0.25);
`shrink_T0 = 1000` days; `trade_rate a = 0.5`; `allow_short = false` (Q1); `cycle_bounds` (table below, may only be
tightened); `limits` (c); `required_feeds` (dataset ids); `decision_time_utc` (same `t_k` rule as Step 5 `[STEP-5
SYNC]`). `mu_source ∈ {step6_report, manual}`; `step6_report` references a Step 6 report with `confidence_gate =
clears` `[STEP-6 SYNC]`; `manual` is allowed only in `dry_run` and is recorded as `unvalidated`.

### 1. Cycle bounds (hard, portfolio-wide)

| `lanes.cycle` | Net exposure (× equity) | Gross cap |
|---|---|---|
| `confirmed`, reading `+1` (Bull) | `[−0.25, +1.50]` | `2.0` |
| `confirmed`, reading `−1` (Bear) | `[−1.00, +0.25]` | `1.5` |
| `conflicted`, `stale`, `insufficient`, `cycle-unavailable`, `unconfigured`, snapshot unavailable | `[−0.35, +0.35]` | `1.0` |

`net = Σ_i W_i`, `gross = Σ_i |W_i|` (BTC and ETH both directional; beta-neutral sleeves add to gross only
`[POST-MERGE SYNC]`). With `allow_short = false` every `W_i < 0` is clamped to 0 first.

### 2. Sleeve targets (vol target capped by shrunk ¼-Kelly)

For sleeve `s` on lane `ℓ(s)` and instrument `i`: `r_s = reading` if the lane status is `confirmed`, else `0`
(a degraded lane contributes nothing). `σ̂_i = max(rv10_i, rv30_i)`; missing or `≤ 0` ⇒ target 0,
`sigma-unavailable`.
- Vol target: `w^vt = b_s · |u_{s,i}| · σ* / σ̂_i`.
- Shrunk drift: `μ̃_s = max(0, μ̂_s) · T_s / (T_s + T0)` (annualised; toward zero).
- Kelly cap: `w^k = κ · |u_{s,i}| · μ̃_s / σ̂_i²`. `μ̃_s = 0` ⇒ sleeve flat (no validated edge, no position).
- `w_{s,i} = r_s · sign(u_{s,i}) · min(w^vt, w^k)`; aim `A_{s,i} = φ_s · w_{s,i}`.

A volatility spike raises `σ̂` through `rv10` at once and shrinks both terms.

### 3. Clamp the aggregate aim

`A_i = Σ_s A_{s,i}`. If `net(A) > hi`, scale every positive `A_{s,i}` by `(hi − Σ negatives) / Σ positives`;
symmetric for `net < lo`. Then if `gross(A) > G`, scale all by `G / gross`. Scaling is applied per sleeve, so
attribution is kept. Because every bound interval contains 0 and both constraints are convex, uniform scaling never
re-violates the net bound. Tier 1 overlay: all aims × 0.5 after the clamp.

### 4. Partial adjustment, deadband, netting

- Per sleeve and instrument, current virtual position `x` (× equity): `x' = x + a · (A* − x)` (Gârleanu–Pedersen
  partial adjustment toward the clamped aim `A*`; slower sleeves already carry a smaller `φ`).
- Deadband: if `|A* − x| ≤ δ_s · |A*|`, then `x' = x`. If `A* = 0` and `|x| · equity < min_order_usd`, `x' = 0`
  (snap). If `|A* − x'| · equity < min_order_usd`, `x' = A*`.
- **Breach override:** if the aggregate `Σ_s x'` (or the current portfolio) is outside the active Cycle bounds or gross
  cap (Cycle flip, Tier 1 halving, a deadband freeze), set every `x' = A*` (full adjustment), origin `breach`,
  urgency `urgent`.
- Netting: `Δ_i = Σ_s (x'_{s,i} − x_{s,i}) · equity`; one intent per instrument if `|Δ_i| ≥ min_order_usd`, else
  none and the sleeve books do not move. Fills are attributed back to sleeves pro rata to their deltas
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
| F1 Order notional | `size · limit_px ≤ limits.max_order_usd` | Exempt; flatten is split into chunks `≤ limits.max_flatten_chunk_usd`. |
| F2 Per-asset leverage | `|position_after| · mark / equity ≤ min(limits.max_asset_leverage, venue max_leverage tier)` | Exempt. |
| F3 Portfolio leverage | `net_after` within the active Cycle bounds; `gross_after ≤` Cycle cap and `limits.max_gross` | Exempt. |
| F4 Price collar | `|limit_px / oracle − 1| ≤ 0.02` **and** `|limit_px / mark − 1| ≤ 0.02`; a marketable order carries a protective limit at the collar edge | Applies. |
| F5 Health interlock | Every `required_feed` is `ok` in `read_health_snapshot()`: `current` ⇒ `ok`; `warning` ⇒ `stale`; `unavailable`, `breaker_open`, `upstream_blocked`, `error`, `bootstrapping`, any `turned_off_*` or unknown value ⇒ `unreachable`; a `quarantine_log` entry newer than `last_success_utc` ⇒ `quarantined`; no row ⇒ `unknown`; supervisor heartbeat older than 60 s ⇒ all `unreachable` | Exempt (closing risk is always allowed). |
| F6 Rate headroom | `headroom.remaining − 1 ≥ limits.rate_reserve` (default 50 requests) | May use the reserve, never below 0. |

Unknown inputs block (fail closed) for risk-increasing intents only.

### Kill switches (`killswitch.py`, pure; evaluated every 15 s and at every decision)

Daily loss = `(E_day_start − E_now) / E_day_start`, `E` in micro-USDC marked at `mark`, `E_day_start` = equity at the
first tick after 00:00 UTC. Drawdown = `(HWM − E_now) / HWM`, HWM since the last signed `reset` or first arm.

| Tier | Triggers (strict `>`) | Action |
|---|---|---|
| **1 Soft throttle** | daily loss `> 2 %`; external drift signal (interface `DriftSignal.active() -> bool`; Step 9 sources: `api_request` tier 1 only; Step 11 adds CUSUM/SPRT) | `THROTTLED`: risk-increasing intents blocked (`tier1-no-new-risk`); allocator aims × 0.5 (reducing intents flow); `urgent` alert via `alerts.py`, sent at any hour. |
| **2 Hard flatten** | daily loss `> 4 %`; drawdown `> 10 %`; reconciliation drift; a required feed or the gateway market data not `ok` for `> 300 s`; `api_request` tier 2; chain break | `gateway.cancel_all()`; one `reduce_only` `urgent` flatten intent per open position (firewall F4/F6 only); `LOCKED` persisted as a `kill_events` row; `urgent` alert. Signed `reset(lock_digest)` only. |
| **3 Exchange-native failsafe** | Contract, not a trigger | While `ARMED` / `THROTTLED` with any open order or position: `gateway.schedule_cancel(now + 120 s)` refreshed every 30 s (deadline never closer than 60 s); one resting `reduce_only` protective stop per open position at `limits.catastrophic_stop` (default 15 % adverse from entry VWAP), resized on every position change. A refused or failed Tier 3 call ⇒ Tier 2. Step 10 implements it on Hyperliquid (`scheduleCancel`, trigger orders) `[STEP-10 SYNC]`. |

**Reconciliation:** every 60 s and after every gateway reconnect, venue positions from `account_snapshot()` vs
positions folded from ledger fills; drift `> max(1 lot, 0.1 % of position notional)` on any instrument, or an unknown
open order, ⇒ Tier 2 (`reconciliation-drift`). In Step 9 the venue is `DryRunGateway` / `FakeGateway`.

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
| `market_snapshot(instruments)` | mark, oracle, best bid/ask, funding rate, `ts_utc` | Stale (`> 60 s`) ⇒ treated as unavailable. |
| `account_snapshot()` | equity (micro-USDC), positions, open orders, `ts_utc` | Reconciliation source. |
| `rate_limit_headroom()` | `remaining`, `reset_hint_utc` | F6. |
| `submit(intent)` | `Ack(client_id, accepted, reason)`; idempotent on `client_id` | |
| `cancel_all()`, `fills_since(cursor)` | | Fills are appended to `gateway_events`. |
| `schedule_cancel(deadline_utc)`, `place_protective_stop(instrument, side, trigger_px, size)` | Tier 3 | `reduce_only` always. |

Errors: `GatewayUnavailable` (counts toward the 300 s outage), `GatewayRejected(code)`. Step 9 implementations:
`DryRunGateway` (deterministic: fills `normal` / `urgent` at the collar-bounded limit or the opposite best, `patient`
only when the next snapshot trades through; Hyperliquid Tier-0 fees from `hl_params.py`, parity-tested against Step 5's
constants `[STEP-5 SYNC]`; market data from lake `lake_perp_mirror` / daily bars `as_of(now, ingest_cutoff)`) and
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
| E1 Deterministic replay | `test_determinism.py`, `test_replay.py` | 10,000 seeded random `AllocatorInput`s: two in-process runs and one fresh-subprocess run give byte-identical `canonical(output)`; a 90-day `FakeGateway` dry run, then `python -m api.execution.replay --verify`, recomputes every decision: 100 % `outputs_sha256` match; the same suite on the owner PC (Windows) matches the CI (Linux) digests for a fixed seed set. |
| E2 Purity | `test_execution_boundary.py` | Rule 4 modules pass; planted `datetime.now()`, `random.random()`, `open()` each fail red. |
| E3 Cycle bounds | `test_allocator.py` (property, 5,000 cases) | `net(W) ∈` bounds and `gross(W) ≤` cap for every Cycle status in the table; `allow_short = false` ⇒ no `W_i < 0`; Bull → Bear flip reaches the Bear bounds in one decision via `breach`. |
| E4 Perp never rewrites | `test_allocator.py` | Over all Perp inputs (`+1`, `0`, `−1`, `unavailable`, lock error) targets, aims and sizes are bit-identical; only `urgency` / `tif` differ. |
| E5 Sizing | `test_sizing.py` | Golden values for `w^vt`, `μ̃`, `w^k`, `min`; `σ̂` uses `max(rv10, rv30)`; `μ̂ ≤ 0` ⇒ flat; `σ̂` missing ⇒ `sigma-unavailable`. |
| E6 Adjustment and netting | `test_allocator.py` | Golden sequences: partial step `a = 0.5`; a deviation exactly `δ·|A*|` holds; snap rules; two sleeves with opposite equal deltas on BTC emit no intent; fill attribution sums exactly to the fill. |
| E7 Ledger | `test_ledger.py` | `UPDATE` / `DELETE` raise on every table; a one-byte edit fails `verify()` and forces `LOCKED`; a crash injected between a row and its `chain` row leaves neither; `SchemaVersionError` on `user_version = 2`; no file outside `api/execution/ledger.py` mentions `exec_ledger`. |
| E8 Isolation | `test_execution_boundary.py` | Rules 1–3 and 5 pass on `main` + Step 9; planted `from api.execution import allocator` in `api/routers/system.py`, `import api.data.attention.llm_client` in `api/execution/main.py`, and an Ed25519 private-key load in `api/analytics/` each fail red. |
| E9 State machine | `test_state_machine.py`, `test_commands.py`, `test_inbox.py` | Exhaustive (state × event) table equals (a); restart after `ARMED` ⇒ `DISARMED`; restart after Tier 2 ⇒ `LOCKED`; forged, expired, replayed-nonce, stale-`control_head` and `mode = live` commands are rejected and recorded; an unsigned inbox file with `action` `arm`, `reset` or `disarm` is rejected; `POST /api/system/exec/kill` reaches `THROTTLED` / `LOCKED` within 2 s and no API route can produce any other transition. |
| E10 Firewall | `test_firewall.py` | Each rule at its boundary (collar exactly 2 % passes, `2 % + 1e-9` blocks); every F5 status value blocks a risk-increasing intent and passes a `reduce_only` close; a flip through zero is risk-increasing; F6 reserve honoured. |
| E11 Tier 1 | `test_killswitch.py`, `test_alerts.py` | Daily loss 2.01 % ⇒ `THROTTLED`, aims halved, no risk-increasing intent passes; exactly 2.00 % does not trigger; at 02:00 Brussels the fake Telegram transport receives the `urgent` alert, and the outbox row precedes the send. |
| E12 Tier 2 | `test_killswitch.py`, `test_scenarios.py` | Each trigger (4.01 % day, 10.01 % drawdown, injected position drift, 301 s feed outage, 301 s gateway outage, API request) ⇒ `cancel_all` called, `reduce_only` flatten intents pass the firewall, `LOCKED` persisted and kept after restart; only `reset(lock_digest)` clears to `DISARMED`. |
| E13 Tier 3 contract | `test_gateway_contract.py` | Over a 24 h fake clock while armed with positions: every `schedule_cancel` deadline is in `[now + 60 s, now + 120 s]`; exactly one protective stop per open position, resized on change; a refused Tier 3 call ⇒ Tier 2. Runs against `DryRunGateway` and `FakeGateway`. |
| E14 Shock scenarios | `test_scenarios.py` | Golden ledger sequences for: −15 % in one hour, supervisor heartbeat stale, duplicate and out-of-order fills, rate headroom at 0, Cycle `stale` mid-position. |
| E15 Guards | full `api/tests/tooling_guards/` + `pnpm --filter web test` | All green with only the guard diffs under Touched; `find_telegram_leaks` clean; `test_perp_label_scope.py` green with `api/execution` scanned. |
| E16 Live systems untouched | `test_scenarios.py` | Across the dry-run suite: `history.sqlite3`, `supervisor.sqlite3` and `confirmations.jsonl` sha256 unchanged; no write under `lake/`. |
| E17 Dependencies and network | `uv lock --check`, `test_execution_boundary.py` | `uv lock --check` passes; no package added or version changed in `uv.lock`; with `socket.socket` patched to raise, a full dry run makes no connection except through `TelegramBotApi`. |

## Owner questions

| # | Question | Default in this spec |
|---|---|---|
| Q1 | D-33 keeps execution long-only unless a new decision says otherwise. Allow shorts (Bear net down to `−1.00x`) in `dry_run` and later? | `allow_short = false`; the Bear row still caps net at `+0.25x`. Flipping it needs a recorded D-number. |
| Q2 | Default `σ* = 0.15`, `φ` (1.00 / 0.90 / 0.75), `a = 0.5`, `T0 = 1000` days, `catastrophic_stop = 15 %`. | As listed; all are rule-set fields approved by signed `approve_rule_set`. |

## Sources checked (09-12-26)

`main` `96121ac`: `api/analytics/direction.py`, `api/data/perp/confirmation_log.py`, `api/data/freshness_supervisor.py`,
`api/data/supervisor_store.py`, `api/data/telegram_notifier.py`, `api/analytics/perp/volatility.py`,
`api/tests/tooling_guards/{test_import_boundary,test_tooling_isolation,test_freshness_coverage_guards}.py`,
`api/pyproject.toml`, `api/uv.lock`, `deploy/systemd/`; `governance-d39-d42-draft.md` r3; Step 1 r5 (`2ab12e5`);
Step 5 r3; Step 7 (`3f1d744`, paths and schema only); roadmap §1.3, §1.5, §6.2, §6.3.
