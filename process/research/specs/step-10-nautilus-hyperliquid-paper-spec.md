---
name: research:step-10-nautilus-hyperliquid-paper-spec
description: "Step 10 SPEC of the quant-platform roadmap: NautilusHyperliquidGateway (NautilusTrader 1.231.0 Hyperliquid adapter, optional uv group `execution`) implementing Step 9's VenueGateway contract, exact meta/market/account/rate-limit/submit/cancel/fill mappings, Tier 3 scheduleCancel and resting reduceOnly stops, agent-wallet key isolation (testnet slot only, mainnet unreachable, DPAPI), armed modes dry_run -> testnet -> shadow_paper, the Phase 1 testnet drill harness and the Phase 2 six-week mainnet-data shadow soak, and the Step 10 hard exit gate."
keywords: step 10, nautilustrader, nautilus_trader 1.231.0, hyperliquid, venue gateway, agent wallet, api wallet, eip-712, testnet, shadow paper, soak, schedulecancel, dead man's switch, reduceonly stop, cloid, alo, ioc, rate limit, userratelimit, dpapi, key isolation, uv group execution, lgpl, fault injection
date: 09-12-26
revision: r1 (09-12-26)
status: DRAFT (PENDING POST-MERGE SYNC). No PLAN, no code. Depends on D-42 approval and Step 9 r2 (VALIDATED-DRAFT, e6b69cb); one owner decision open (Q1, scheduleCancel availability).
---

# Step 10: NautilusTrader Hyperliquid gateway, testnet drills and shadow soak

**STATUS: DRAFT (PENDING POST-MERGE SYNC)**. `[STEP-9 SYNC]` marks an amendment to Step 9 r2 that must land with or
before Step 10; `[SPIKE]` marks a fact that the PLAN must prove on the pinned version before code; `[STEP-11]` marks a
hand-off. Nothing here places a mainnet order.

## Summary

Step 10 adds the first real venue behind Step 9's `VenueGateway`: `api/execution/gateway_nautilus.py`, built on the
**NautilusTrader 1.231.0** Hyperliquid adapter, installed only through a new optional uv dependency group
`execution`, so `mysite-api` and `mysite-research-worker` never install or import it. It signs with a Hyperliquid
**agent (API) wallet** key held only by `mysite-exec` (testnet slot only; the mainnet slot exists and is unreachable).
Two new armed modes follow Step 9's `dry_run`: **`testnet`** (real EIP-712 signed orders on Hyperliquid testnet,
Phase 1, with scripted fault drills) and **`shadow_paper`** (live mainnet public market data, simulated fills in
`exec_ledger.sqlite3`, zero mainnet actions and no key loaded, Phase 2, a 6-week soak). `live` stays rejected.

## Source hierarchy and conflicts resolved

Order: (1) `main` `96121ac` (09-12-26); (2) context docs and `api/tests/tooling_guards/`; (3) governance r3 (D-42),
Step 1 r5, Step 5 r3, Step 9 r2; (4) roadmap §6.1–§6.3 and §8.2 (the upload). External facts were checked 09-12-26
(Sources).

| # | Lower source says | Higher source / verified fact says | Used |
|---|---|---|---|
| X1 | Request: roadmap "§6.4 Phases 1–2". | The roadmap has no §6.4; the rollout is §6.3 "Stage 1 Live Shadow Paper (30–60 d)", "Stage 2 Testnet (14–30 d)". | Request order kept: **Phase 1 testnet** (proves signing, failsafes and drills first), **Phase 2 shadow** (6 weeks = 42 d, inside §6.3's 30–60 d). |
| X2 | §6.1: `scheduleCancel` "auto-refreshed … 15 s floor"; Step 9 r2: a refused Tier 3 call ⇒ Tier 2. | NautilusTrader docs: the venue requires **$1,000,000 traded volume** before `scheduleCancel` can be set, caps triggers at **10 per UTC day**, Nautilus "shutdown leaves the last deadline armed", and live arming is "unverified" (mainnet requests were rejected for volume). Hyperliquid's own docs state the 5 s minimum and 10/day cap but not the volume rule. | A fresh account cannot satisfy Step 9's Tier 3 as written. Capability-gated Tier 3 (a5) `[STEP-9 SYNC]`, **owner decision Q1**. |
| X3 | Request: key slots `HL_TESTNET_AGENT_KEY`, `HL_MAINNET_AGENT_KEY`. | Nautilus 1.231 Python `HyperliquidExecutionClientConfig` has **no private-key field**; the Rust client reads `HYPERLIQUID_TESTNET_PK` / `HYPERLIQUID_PK` from the environment. Nautilus docs recommend a **separate API wallet for manual scheduled-cancel calls** (nonce collisions). | Our slot names are the stored secrets; `keys.py` moves the testnet value into `HYPERLIQUID_TESTNET_PK` only around client construction (b). A second slot `HL_TESTNET_CONTROL_KEY` signs only `scheduleCancel` set/clear. |
| X4 | §6.1: ALO maker-first, IOC on urgency, native TWAP. | Nautilus maps `post_only` → `Alo`, supports `GTC` / `IOC` only (no `FOK`/`GTD`); `MARKET` is an IOC limit from the cached quote + `market_order_slippage_bps` (default 50). | Step 9 urgency → `patient` = `LIMIT post_only` (ALO), `normal` / `urgent` = `LIMIT IOC` at the collar-bounded price; never `MARKET`; native TWAP is a non-goal. |
| X5 | Step 9 "leverage cap" assumes the gateway sets leverage. | Nautilus: "Leverage must be set on Hyperliquid directly, not through the adapter." | Leverage and isolated margin are set once by the owner; the gateway **verifies** them at arm (a2). |
| X6 | §6.1: one subaccount per sleeve. | Step 9 nets sleeves per instrument into one order (r2 (b)4). | One testnet (sub)account, one trading agent wallet, one process. Per-sleeve subaccounts `[STEP-11]`. |
| X7 | Nautilus 2.0 is current upstream. | PyPI: `2.0.0rc10` (30-11-26) is a pre-release requiring Python ≥ 3.13; the repo pins Python 3.12 (`.python-version`). Latest stable `1.231.0` (02-08-26): cp312/313/314 wheels for `win_amd64` and `manylinux_2_35_x86_64`, `requires_python >=3.12,<3.15`, LGPL-3.0-or-later. | Pin **`nautilus_trader==1.231.0`**; 2.x re-evaluated at PLAN `[SPIKE]`. |
| X8 | §8.2 lake for history. | Step 1 lake is written only by Step 1 jobs; exec reads it `READ_ONLY` (Step 9 (a)). | Soak telemetry stays in `exec_ledger.sqlite3`; lake reads only for the Step 5 slippage-parity reference and the mark/oracle cross-check against `lake_perp_mirror` (sourced from `hl_snapshot.py`). |

## Facts verified for Step 10

| # | Fact (source) | Consequence |
|---|---|---|
| V1 | `uv lock` spike on a copy of `api/pyproject.toml` + `api/uv.lock` with group `execution = ["nautilus_trader==1.231.0; python_full_version < '3.15'"]` (uv 0.11.32, 09-12-26): resolves; **adds exactly 7 packages** (`nautilus-trader 1.231.0`, `fsspec 2026.2.0`, `msgspec 0.23.0`, `portion 2.6.3`, `pytz 2026.6`, `sortedcontainers 2.4.0`, `tqdm 4.70.1`); `uv.lock` +157 lines, **0 changed lines**. Without the `< 3.15` marker the universal lock (`requires-python >= 3.12`) cannot resolve. | Exact lock diff gate (E15). Licences: LGPL-3.0+ (nautilus-trader, portion), BSD-3 (fsspec, msgspec), MIT (pytz), Apache-2.0 (sortedcontainers), MPL-2.0 AND MIT (tqdm). Used unmodified in a private, undistributed deployment; any redistribution needs a licence review. |
| V2 | Hyperliquid rate limits (official docs): IP 1,200 weight/min; exchange action weight `1 + floor(batch_length / 40)`; `l2Book`, `allMids`, `clearinghouseState`, `orderStatus` weight 2; most other info 20; WS ≤ 10 connections, ≤ 1,000 subscriptions, ≤ 2,000 sent msgs/min, ≤ 100 in-flight posts. Address: 1 request per 1 USDC traded since inception + **10,000 initial buffer**, then 1 per 10 s; a batch of `n` orders counts `n`; cancels `min(limit + 100000, 2·limit)`; stale `expiresAfter` costs 5×. | `rate_limit_headroom()` (a2). |
| V3 | Hyperliquid order wire: `cloid` is an optional 128-bit hex string; `tif ∈ {Alo, Ioc, Gtc}`; trigger orders `{isMarket, triggerPx, tpsl}`; `r` = reduceOnly; minimum order value $10 (error text). Agent wallets: 1 unnamed + 3 named per account (+2 per subaccount), `valid_until` ≤ 180 days. | (a2), (b). |
| V4 | Nautilus adapter: perps **Stable**; Python `HyperliquidExecutionClientConfig` fields incl. `environment`, `account_address`, `vault_address`, `scheduled_cancel_timeout_secs` (≥ 15, refresh every third, pauses while the exec WS is down), `include_builder_attribution` (mainnet default on), `normalize_prices` (5 significant figures), `reconciliation_instrument_ids`, `product_types`; data config has stale-stream recovery settings. CLOIDs are **hashes of Nautilus client order IDs**; cancels use `cancelByCloid`. Stops: native triggers on mark price, resting until fired regardless of `reduce_only`. Reconciled fills carry no commission. Testnet faucet needs a prior mainnet deposit. | (a), (b), owner prerequisites (c). |
| V5 | `api/data/perp/hl_snapshot.py` polls `metaAndAssetCtxs` (`markPx`, `oraclePx`, `midPx`, `impactPxs`, `funding`) for BTC/ETH through `httpx`, mirrored into the lake by Step 1 A1. | Independent cross-check of Nautilus mark/oracle in Phase 2 (E12); file untouched. |

## (a) `NautilusHyperliquidGateway` (`api/execution/gateway_nautilus.py`)

### a1. Hosting

`mysite-exec` in `testnet` or `shadow_paper` mode builds one Nautilus `TradingNode` (`api/execution/host_nautilus.py`)
with in-memory cache (no Redis), `reconciliation = True`, and one `ExecDriverActor` that runs Step 9's loop on Nautilus
clock timers (15 s risk tick, 1 s inbox poll, decision time from the rule set). All gateway calls happen on the node's
event-loop thread, so there is no cross-thread order path. Telegram sends and SQLite appends that may block go through
a bounded worker queue; a ledger write still completes before the call that depends on it returns
`[SPIKE: run Step 9's synchronous VenueGateway calls inside Actor handlers; fallback: node in a dedicated thread with a
thread-safe command queue and 5 s call timeouts]`. Exec starts no subprocess (AST guard).

Execution client config (testnet): `environment = TESTNET`, `account_address` = the (sub)account address from the rule
set (never the agent address, which returns empty state), `vault_address` when trading a subaccount,
`product_types = [PERP]`, `normalize_prices = True`, `include_builder_attribution = False`,
`reconciliation_instrument_ids = rules.instruments`, `scheduled_cancel_timeout_secs = 90` only when Q1 allows it (a5).
Data client: `book_feed = "l2Book"`, stale-stream recovery enabled.

### a2. Method mapping (Step 9 r2 `VenueGateway`)

| Method | Hyperliquid / Nautilus source | Contract details |
|---|---|---|
| `mode` | `testnet` or `shadow_paper` | `live` raises `ModeUnavailable` in Step 10. |
| `meta()` | Nautilus instrument (`size_increment` → `sz_decimals`, price precision); `meta` info `maxLeverage` and margin tiers | `min_order_usd = 10` (V3) with the Step 9 reduce-only full-close exemption `[SPIKE: confirm on testnet, drill D9]`; tiered max leverage cross-checked against `hl_params` (Step 5 tiers); a mismatch ⇒ arm rejected `venue-meta-mismatch`. |
| `market_snapshot(instruments)` | quote ticks (best bid/ask), L2 book top, `activeAssetCtx` stream (mark, index = oracle `[SPIKE: confirm index price == oraclePx]`, funding) | `staleness_class = live`: snapshot `ts_utc` = the oldest field's `ts_event`; older than **60 s ⇒ `unavailable`** (fail closed, feeds Step 9's 300 s Tier 2 timer); crossed or one-sided book ⇒ `unavailable`. |
| `account_snapshot()` | `clearinghouseState` / Nautilus account + positions for `account_address`; open orders incl. triggers | Equity = account value in integer micro-USDC; per-instrument `szi`, entry price, leverage mode and value. **At arm**: every instrument's leverage mode is `isolated` and leverage `≤ rules.venue_leverage` (default 3) or arm is rejected `leverage-mismatch` (X5). |
| `rate_limit_headroom()` | `userRateLimit` info every 60 s (weight 20) `[SPIKE: field names, e.g. cumVlm / nRequestsUsed / nRequestsCap]`; local IP-weight token bucket (1,200 / min, V2 weights, counted for our own calls) | `remaining = min(address_cap − address_used − in_flight, ip_budget_left)`; address cap reported as `10_000 + floor(cum_volume_usd)`. |
| `submit(intent)` | `LIMIT` with `post_only` (ALO) or `IOC`; `reduce_only` passed through; never `MARKET` | **Idempotency:** Nautilus `ClientOrderId = "S9" + sha256(client_id)[:32]`; Nautilus derives the venue `cloid` (128-bit) from it deterministically (V4), recorded with the ack. Before sending, the gateway checks the ledger for an ack, then `orderStatus` by `cloid` (weight 2) for an un-acked prior send; found ⇒ return the existing ack, never resend. Prices are rounded by a pure `hl_params.round_px(px, sz_decimals, side)` (5 significant figures, perp max decimals, buys rounded down, sells up) **before** Step 9's firewall, so normalization can never push a price outside the collar `[STEP-9 SYNC]`. ALO and IOC intents are never batched together (V4, §6.1). |
| `cancel_working(include_protective)` | `cancelByCloid` per known working order (batched) | `false`: every known non-protective order only; resting stops survive (Step 9 flatten loop). `true`: every open order incl. stops. |
| `fills_since(cursor)` | Nautilus `OrderFilled` events, persisted as `gateway_events` fills on receipt; after restart, startup reconciliation fills | A reconciled fill without commission is recorded `fee_unknown` and its fee is filled from `userFillsByTime` `[SPIKE]`. |
| `schedule_cancel(deadline)`, `clear_schedule_cancel()` | (a5) | |
| `place_protective_stop(...)`, `cancel_protective_stop(id)` | `STOP_MARKET` `reduce_only`, trigger on mark (native trigger, `isMarket = true`, `tpsl = "sl"`) | One per open position; resized by cancel-and-replace under a new client id (Nautilus modify can leave the original cancelled, V4). Active stops are in Step 9's known-order set. |

Errors: Nautilus `OrderDenied` / `OrderRejected` ⇒ `GatewayRejected(code)`; WS disconnect or HTTP failure ⇒
`GatewayUnavailable`; every reconnect triggers Step 9 reconciliation.

### a3. Shadow gateway (`api/execution/gateway_shadow.py`)

Same data client on **mainnet public data**, **no execution client and no key**. Fills are simulated by
`sim_fills.py` from live data: `IOC` walks the L2 book from the touch, VWAP over consumed levels, partial fill when
depth is short; `ALO` fills only after trade prints at or through the limit exceed `queue_ahead + size`, with
`queue_ahead` = displayed size at that price when placed. Fees: Tier-0 from `hl_params`; funding accrues hourly from
the funding stream on the simulated position. Simulated account starts at `rules.shadow_equity_usd`. Reconciliation runs
against the simulated account (same code path). The gateway makes no `exchange` request (E8).

### a4. Contract suite

Step 9's `test_gateway_contract.py` is parametrised over `DryRunGateway`, `FakeGateway`, `ShadowGateway` and
`NautilusHyperliquidGateway`. The Nautilus cases run in CI against **`fake_hl_venue.py`**, a local Hyperliquid stub
(`info`, `exchange`, WS on `127.0.0.1`, recorded testnet fixtures) wired through the config's `base_url_http`,
`base_url_ws`, `base_url_exchange`, with outbound network denied. No pytest test ever calls Hyperliquid (CLAUDE.md);
real testnet runs are the manual drills in (c).

### a5. Tier 3 on Hyperliquid (capability-gated, Q1) `[STEP-9 SYNC]`

- **Capability probe at arm:** the control wallet sends one `scheduleCancel(now + 90 s)` and then clears it. Accepted ⇒
  `dms = available`; rejected for volume ⇒ `dms = unavailable-volume`. Recorded as a `gateway_events` row.
- **`dms = available`:** `scheduled_cancel_timeout_secs = 90` (Nautilus refreshes every 30 s ⇒ deadline 60–90 s ahead,
  inside Step 9's `[now + 60, now + 120]`); the refresh pauses while the exec WS is down, so the switch fires on real
  loss. Clean `disarm` / SIGTERM: `cancel_working(false)`, then `clear_schedule_cancel()` (control wallet, omit `time`)
  so resting stops on kept positions survive. A fired switch cancels **every** open order on the account, stops
  included, and never closes positions (V4): after a hard crash, protection is Step 9's restart path (stops re-placed,
  `restart-with-positions` alert). Trigger budget: drills may fire it at most 2 times per UTC day (cap 10).
- **`dms = unavailable-volume` (default per Q1):** arm is allowed only if the rule set says
  `dms_policy = no_resting_entries`: `patient` (ALO) entries are disabled (the intent waits for the next decision),
  every entry is `IOC`, so no entry order can rest while the process is down; protective `reduce_only` stops still rest
  and still count as Tier 3. Step 9's "refused Tier 3 call ⇒ Tier 2" then applies to the stops only. With
  `dms_policy = require_dms`, arm is rejected `dms-unavailable`.
- Agent wallets: `valid_until` of both wallets read from `extraAgents` at arm; `< 3 days` ⇒ arm rejected; `< 14 days` ⇒
  daily `info` alert.

## (b) Key and wallet isolation (`api/execution/keys.py`)

- **Agent wallets only.** The owner creates two named agent wallets for the testnet (sub)account in the Hyperliquid
  web app with the master wallet (approveAgent); the master private key is never typed into, stored on, or read by
  any my_site machine or script. Agents can sign orders, cancels and leverage updates and cannot withdraw (§6.1). At
  arm the gateway checks that the signer address appears in `extraAgents(account_address)` and differs from
  `account_address`; equality ⇒ arm rejected `master-key-detected`.
- **Slots:** `HL_TESTNET_AGENT_KEY` (trading), `HL_TESTNET_CONTROL_KEY` (only `scheduleCancel` set/clear, X3),
  `HL_MAINNET_AGENT_KEY` (defined, unreachable). `keys.MAINNET_ENABLED = False`; `keys.load(MAINNET)` raises
  `MainnetDisabled`; a guard asserts the constant is `False` and that no module but `keys.py` names the mainnet slot.
  `shadow_paper` never calls `keys.load` (E8).
- **Storage:** Windows: `deploy/set-hl-agent-key.ps1` (same shape as `set-telegram-key.ps1`: clipboard or hidden
  prompt, `-Status`, `-Remove`) writes DPAPI blobs `%LOCALAPPDATA%\my_site\hl-testnet-agent.dat` and
  `hl-testnet-control.dat`; `-Mainnet` exits with "not available in Step 10". `deploy/start-exec.ps1` decrypts them into
  the **exec child process environment only**. Linux: `0600 EnvironmentFile=` `[STEP-11]`. `start-api.ps1`,
  `start-collector.ps1` and every other launcher never reference `HL_` names (text guard).
- **In process:** `keys.load(TESTNET)` pops both variables from `os.environ` on startup, validates 32-byte hex, wraps
  them in `Secret` objects whose `repr`/`str` are `Secret(****)`; `host_nautilus` sets `HYPERLIQUID_TESTNET_PK` only for
  the exec-client construction and deletes it immediately after `[SPIKE: confirm the Rust client reads it only at
  construction]`; the control key signs through a separate `HyperliquidHttpClient` instance. A `RedactingFilter` (exact
  key values and any 64-hex string) is attached to the root and Nautilus Python loggers, and every alert text passes
  `redact_secrets` plus that filter.
- **Boundary (extends Step 9 `test_execution_boundary.py`):** `nautilus_trader` may be imported only by
  `api/execution/{host_nautilus,gateway_nautilus,gateway_shadow}.py`; `api.execution.keys` only by `host_nautilus.py`;
  nothing outside `api/execution/` imports either (Step 9 rule 1 already bans `api.execution` there). Subprocess
  checks: `import api.main` and `import api.scripts.research_worker` leave `nautilus_trader` and `api.execution*` out of
  `sys.modules`. Planted violations fail red.

## (c) Modes, Phase 1 testnet drills and Phase 2 shadow soak

### Mode progression `[STEP-9 SYNC]`

Step 9's `mode` enum becomes `{dry_run, testnet, shadow_paper, live}`; `live` is rejected (`live-not-available`).
Signed `arm(mode)` preconditions add: `testnet` ⇒ Step 9's Hard Exit Gate passed, keys present, agent check, leverage
check, Tier 3 capability per a5; `shadow_paper` ⇒ the command's `target` names a Phase 1 report whose recorded status is
`pass` (digest checked). The ledger gains `gateway_events` kinds `ws_disconnect`, `ws_reconnect`, `dms_probe`,
`dms_refresh`, `sim_fill`, `market_stale`, `drill` through a sequential `user_version 1 → 2` migration (Step 6 r2.2
pattern). One process, one mode, one data root; `testnet` and `shadow_paper` use separate data roots so their ledgers
never mix.

Owner prerequisites (not code): a mainnet deposit so the testnet faucet works (V4), testnet USDC, an isolated-margin
testnet (sub)account with leverage set per X5, the two agent wallets, and `deploy/register-exec-task.ps1` registered
for logon start (no admin; same shape as `register-collector-tasks.ps1`; `testnet` / `shadow_paper` only).

### Phase 1: Hyperliquid testnet (≥ 14 days, then drills)

Daily Step 9 decisions trade testnet BTC (and ETH if in the rule set) through `NautilusHyperliquidGateway`. Drills run by
`python -m api.execution.drills --testnet <drill>` (manual, owner-started, each a `drill` row with outcome):

| Drill | Action | Pass |
|---|---|---|
| D1 WS drop | Route `base_url_ws` through a local TCP relay and kill it for 60 s, then 330 s | 60 s: reconnect, reconciliation clean, no Tier 2. 330 s: Tier 2, flatten loop converges after recovery. |
| D2 Rate exhaustion | Lower the local headroom budget to the reserve (the real address buffer is never spent) | Risk-increasing intents blocked `rate-exhausted`; reducing intents use the reserve; recovery without manual action. |
| D3 Tier 1 | `POST /api/system/exec/kill` tier 1 | `THROTTLED` within 2 s, exposure halved on testnet in one decision, urgent alert received. |
| D4 Tier 2 | `POST /api/system/exec/kill` tier 2 with open positions | `cancel_working(false)`, chunked IOC `reduce_only` closes, flat within the loop's schedule, `LOCKED`, stops cancelled once flat. |
| D5 Process kill | `taskkill /F` the exec process with an open position | Restart: `DISARMED`, stops re-placed, `restart-with-positions` alert, reconciliation clean. |
| D6 Clean disarm | Signed `disarm` with an open position | Working orders cancelled, schedule cleared (if `dms = available`), stop still resting (`openOrders`). |
| D7 DMS fire | Only if `dms = available`: block the exec WS until the deadline passes | Every open order incl. the stop is cancelled at the deadline; `restart-with-positions` path re-places the stop; at most 2 fires that day. |
| D8 Idempotency | Resubmit an intent with a used `client_id` after a simulated crash between send and ack | One venue order (`orderStatus` by `cloid`), one ack row. |
| D9 Dust close | Leave a 1-lot position worth < $10 and target 0 | `reduce_only` full close accepted, or the exemption is recorded as false and Step 9's dust rule is amended `[STEP-9 SYNC]`. |

**Phase 1 report** (`python -m api.execution.soak_report --phase 1`, read-only over the ledger): every drill `pass`; over
the ≥ 14 days: **0** unexplained reconciliation drifts, **0** duplicate venue orders, **0** missed DMS refreshes when
`dms = available` (a refresh gap > 40 s while armed and the exec WS was connected), every submit `ack` p95 ≤ 2 s from
decision, every alert redaction-clean.

### Phase 2: mainnet-data shadow soak (42 days)

`shadow_paper` runs the same rule set on mainnet data with simulated fills. Telemetry is derived from ledger
timestamps by `soak_report --phase 2`:

| Metric | Definition | Pass |
|---|---|---|
| Uptime | Minutes with a live (≤ 60 s) snapshot / minutes in the window | ≥ 95 %; every gap > 5 min explained in the report (reboot, network, venue). |
| Decision-to-simulated-fill latency | `sim_fill.ts − decision.ts` for `normal` / `urgent` intents | p95 ≤ 5 s. |
| Slippage parity vs Step 5 | Per fill, simulated slippage (bps vs mid at decision) ÷ Step 5's model slippage for the same order (impact-spread ladder `[STEP-5 SYNC]`) | ≥ 20 fills; median ratio in `[0.5, 2.0]`, p90 ≤ 3.0. Fewer fills ⇒ `insufficient-sample`, the soak extends by 14 days. |
| Mark / oracle cross-check | Nautilus mark and oracle vs `lake_perp_mirror` `oracle_px` (from `hl_snapshot.py`) at matched minutes | Median abs deviation ≤ 5 bps, p99 ≤ 25 bps. |
| Reconciliation | Simulated account vs ledger fold | 0 unexplained drifts. |
| Kill switches | Tier 1 / Tier 2 events | Every event has a recorded trigger; no `flatten-not-converged`. |
| Live-path isolation | Exchange actions sent | **0** `exchange` requests and 0 key loads (network capture of the exec process, E8). |

The Phase 2 report is the input to Step 11; nothing in Step 10 consumes it automatically.

## (d) Files, non-goals and the Hard Exit Gate

### Touched (Step 10)

New `api/execution/{host_nautilus, gateway_nautilus, gateway_shadow, sim_fills, keys, drills, soak_report}.py`;
`[STEP-9 SYNC]` edits to `api/execution/{state_machine, commands, ledger (1 → 2), hl_params (round_px), main}.py`;
tests `api/tests/execution/nautilus/` (contract cases, `fake_hl_venue.py`, fixtures) and
`api/tests/execution/test_{keys, sim_fills, soak_report, drills_dry}.py`; guards: `test_execution_boundary.py`
(nautilus/keys rules), new `test_exec_dependency_group.py`; `api/pyproject.toml` (group `execution` only);
`api/uv.lock` (V1 additions only); `deploy/set-hl-agent-key.ps1`, `deploy/start-exec.ps1`,
`deploy/register-exec-task.ps1` (new); `.github/workflows/ci.yml` (one new job `exec-gateway`: `uv sync --project api
--group execution`, runs only `api/tests/execution/nautilus/`, network denied; the existing `api` job unchanged and
asserted by guard not to install the group).

### Strictly untouched

`api/data/perp/hl_snapshot.py` and all of `api/data/perp/`; `api/routers/`, `api/analytics/`, `api/models/` (beyond Step
9's two routes); `catalog_store.py`, `experiments_queue.py`, `research_worker.py`; `deploy/start-api.ps1`,
`start-collector.ps1`, `start-web.ps1`, `register-tasks.ps1`; `deploy/systemd/`; `web/`; `decisions.md`,
`north-star.md`.

### Non-goals

Step 11: Linux host and systemd units, `0600 EnvironmentFile=`, mainnet keys or any mainnet order, micro-live
capital and scaling, live TCA calibration loop, CUSUM/SPRT alpha-decay monitors, meta-labeling, process watchdog.
Also: native TWAP, per-sleeve subaccounts, builder codes, HIP-3 / spot / outcome markets, Nautilus 2.x, Redis cache,
backtesting inside Nautilus, any page showing size, leverage or levels (D-33).

### Hard Exit Gate (all must pass)

| Gate | Test | Pass condition |
|---|---|---|
| E1 Contract parity | `test_gateway_contract.py` (CI, `fake_hl_venue`) | All Step 9 contract cases pass for `NautilusHyperliquidGateway` and `ShadowGateway` with the same expectations as `DryRunGateway`. |
| E2 Mapping goldens | `api/tests/execution/nautilus/test_mapping.py` | `meta`, `market_snapshot`, `account_snapshot`, `rate_limit_headroom` decode recorded testnet fixtures exactly; a 61 s-old field ⇒ `unavailable`; crossed book ⇒ `unavailable`; leverage not isolated ⇒ arm rejected. |
| E3 Idempotent submit | same | `client_id → ClientOrderId → cloid` matches a golden table for 1,000 ids on the pinned version; a crash between send and ack never yields a second order; ALO and IOC never share a batch. |
| E4 Price rounding | `test_hl_params.py` | `round_px` output always has ≤ 5 significant figures and valid decimals, rounds buys down and sells up, and a rounded price never fails F4 when the unrounded one passed. |
| E5 Tier 3 | contract + `fake_hl_venue` | `dms = available`: deadlines in `[now + 60, now + 90]`, refresh every 30 s, paused during WS loss, cleared on clean disarm with stops still resting; `dms = unavailable-volume` + `no_resting_entries`: no ALO entry ever submitted, stops placed, arm accepted; + `require_dms`: arm rejected. |
| E6 Keys | `test_keys.py` | Secrets popped from the environment, `repr` redacted; `HYPERLIQUID_TESTNET_PK` absent after client construction; `MAINNET_ENABLED is False` and `load(MAINNET)` raises; signer == account ⇒ `master-key-detected`; a log record and an alert containing a planted key come out redacted. |
| E7 Isolation | `test_execution_boundary.py` | Nautilus/keys import rules pass; planted `import nautilus_trader` in `api/routers/system.py`, `api/analytics/direction.py` or `api/scripts/research_worker.py`, and `from api.execution import keys` in `gateway_shadow.py` each fail red; subprocess checks of `api.main` and `research_worker` are clean; no launcher other than the exec scripts names an `HL_` variable. |
| E8 Shadow never trades | `test_sim_fills.py`, Phase 2 capture | In CI with a patched transport: zero `exchange` requests and zero `keys.load` calls in `shadow_paper`; simulated IOC VWAP and ALO queue rules match goldens. |
| E9 Mode progression | `test_state_machine.py` | `live` rejected; `testnet` arm rejected without Step 9 gate evidence, keys or capability; `shadow_paper` arm rejected without a passing Phase 1 report digest; ledger `1 → 2` migration sequential and idempotent. |
| E10 Phase 1 | Phase 1 report (owner PC, manual) | Status `pass` per (c), all nine drills recorded. |
| E11 Phase 2 | Phase 2 report (owner PC, manual) | Status `pass` per the Phase 2 table over 42 days. |
| E12 Cross-check | Phase 2 report | Mark/oracle agreement with `lake_perp_mirror` within the table's bounds. |
| E13 Guards | full `api/tests/tooling_guards/` + web tests | All green; only the guard diffs under Touched. |
| E14 CI split | `test_exec_dependency_group.py` | `nautilus-trader` appears only in group `execution`; the `api` CI job's install step has no `--group execution`; the `exec-gateway` job runs with network denied. |
| E15 Lock | `uv lock --check`, lock-diff script | Lock diff adds exactly V1's 7 packages and changes no existing line; wheels exist for `cp312-win_amd64` and `cp312-manylinux_2_35_x86_64` for every added binary package; `requires_python` marker `< 3.15` present. |

## Owner decisions

| # | Question | Default in this spec |
|---|---|---|
| Q1 | `scheduleCancel` needs $1M traded volume (V4/X2), so a new account has no dead-man's switch. Arm without it under `no_resting_entries`, or refuse to arm until it is available? | `dms_policy = no_resting_entries` (IOC-only entries, resting stops kept); the probe records the capability so the switch is used automatically once the account qualifies. |
| Q2 | Testnet needs a prior mainnet deposit for the faucet (V4). | Owner prerequisite; Step 10 code never touches mainnet funds. |

## Sources checked (09-12-26)

`main` `96121ac`: `api/data/perp/hl_snapshot.py`, `api/tests/tooling_guards/test_tooling_isolation.py`,
`api/pyproject.toml`, `api/uv.lock`, `.python-version`, `.github/workflows/ci.yml`, `deploy/set-telegram-key.ps1`,
`deploy/_common.ps1`, `api/data/logging_config.py`; Step 9 r2 (`e6b69cb`), governance r3 (D-42), Step 1 r5, Step 5 r3;
roadmap §6.1–§6.3, §8.2. External: [PyPI nautilus_trader](https://pypi.org/project/nautilus_trader/) (1.231.0,
2.0.0rc10); [NautilusTrader Hyperliquid integration](https://nautilustrader.io/docs/latest/integrations/hyperliquid/);
[HyperliquidExecutionClientConfig (Rust)](https://nautilustrader.io/docs/rust-api-latest/nautilus_hyperliquid/config/struct.HyperliquidExecutionClientConfig.html);
[Nautilus Python adapter API](https://nautilustrader.io/docs/python-api-nightly/adapters/hyperliquid.html);
[Hyperliquid rate limits](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/rate-limits-and-user-limits);
[Hyperliquid exchange endpoint](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/exchange-endpoint);
`uv lock` spike (V1).
