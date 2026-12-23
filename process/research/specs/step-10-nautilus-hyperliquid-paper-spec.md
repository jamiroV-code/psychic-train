---
name: research:step-10-nautilus-hyperliquid-paper-spec
description: "Step 10 SPEC of the quant-platform roadmap: NautilusHyperliquidGateway (NautilusTrader 1.231.0 Hyperliquid adapter, optional uv group `execution`) implementing Step 9's VenueGateway contract, exact meta/market/account/rate-limit/submit/cancel/fill mappings, Tier 3 scheduleCancel and resting reduceOnly stops, agent-wallet key isolation (testnet slot only, mainnet unreachable, DPAPI), armed modes dry_run -> testnet -> shadow_paper, the Phase 1 testnet drill harness and the Phase 2 six-week mainnet-data shadow soak, and the Step 10 hard exit gate."
keywords: step 10, nautilustrader, nautilus_trader 1.231.0, hyperliquid, venue gateway, agent wallet, api wallet, eip-712, testnet, shadow paper, soak, schedulecancel, dead man's switch, reduceonly stop, cloid, alo, ioc, rate limit, userratelimit, dpapi, key isolation, uv group execution, lgpl, fault injection
date: 09-12-26
revision: r2 (09-12-26) — validator r1 (3 CRITICAL, 5 HIGH, 3 MEDIUM) patched; Q1 = A confirmed with IOC downgrade; see "Review log"
status: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26). No PLAN, no code. Depends on D-42 (approved 21-12-26) and Step 9 r2 (VALIDATED-DRAFT, e6b69cb) plus the `[STEP-9 SYNC]` amendments listed here.
---

# Step 10: NautilusTrader Hyperliquid gateway, testnet drills and shadow soak

**STATUS: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26)** — validator r1 PASS WITH PATCHES; all 11 patches applied in r2. `[STEP-9 SYNC]` marks an amendment to Step 9 r2 that must land with or
before Step 10; `[SPIKE]` marks a fact that the PLAN must prove on the pinned version before code; `[PLAN VERIFY]` marks a guard
re-check at PLAN; `[STEP-11]` marks a hand-off. Nothing here places a mainnet order.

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
| X2 | §6.1: `scheduleCancel` "auto-refreshed … 15 s floor"; Step 9 r2: a refused Tier 3 call ⇒ Tier 2. | NautilusTrader docs: the venue requires **$1,000,000 traded volume** before `scheduleCancel` can be set, caps triggers at **10 per UTC day**, Nautilus "shutdown leaves the last deadline armed", and live arming is "unverified" (mainnet requests were rejected for volume). Hyperliquid's own docs state the 5 s minimum and 10/day cap but not the volume rule. | A fresh account cannot satisfy Step 9's Tier 3 as written. Capability-gated Tier 3 (a5) `[STEP-9 SYNC]`; **owner decision Q1 = A**. |
| X3 | Request: key slots `HL_TESTNET_AGENT_KEY`, `HL_MAINNET_AGENT_KEY`. | Corrected 23-12-26 on the installed 1.231.0 wheel: the Python class for a `TradingNode` is `HyperliquidExecClientConfig` and it **has** `private_key`; only when that is `None` does the client read `HYPERLIQUID_TESTNET_PK` / `HYPERLIQUID_PK` from the environment. Nautilus docs recommend a **separate API wallet for manual scheduled-cancel calls** (nonce collisions). | Our slot names are the stored secrets; `keys.py` passes the testnet value as `private_key` (b); no `HYPERLIQUID_*` variable is ever set. A second slot `HL_TESTNET_CONTROL_KEY`, only for `scheduleCancel` set/clear, comes with a later version that has that call (a5). |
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
| V4 | Nautilus adapter: perps **Stable**; Python `HyperliquidExecClientConfig` fields (read from the wheel 23-12-26): `environment`, `private_key`, `account_address`, `vault_address`, `product_types`, `base_url_ws`, `proxy_url`, `normalize_prices` (5 significant figures), `include_builder_attribution` (mainnet default on), retry and timeout fields. It has **no** `base_url_http`, `base_url_exchange` or `scheduled_cancel_timeout_secs`; those of the docs belong to the Rust configuration or to a later version. `reconciliation_instrument_ids` is a field of `LiveExecEngineConfig`. The data config has no stale-stream settings either. CLOIDs are **hashes of Nautilus client order IDs**; cancels use `cancelByCloid`. Stops: native triggers on mark price, resting until fired regardless of `reduce_only`. Reconciled fills carry no commission. Testnet faucet needs a prior mainnet deposit. | (a), (b), owner prerequisites (c). |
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
`private_key` = the agent key (b); `reconciliation_instrument_ids = rules.instruments` in `LiveExecEngineConfig`. **Nautilus never touches the
dead-man's switch:** on 1.231.0 its Python config has no field for it, and a test fails when a later version adds one (E5). Data client: subscriptions to `l2Book` (book), **`trades`
(`TradeTick`)**, quote ticks and `activeAssetCtx` (mark, index, funding). The Python data config offers no stale-stream recovery, so `ExecDriverActor` does it:
a stream silent for 60 s makes the snapshot `unavailable` (a2), and the actor unsubscribes and subscribes again once a minute until it is back.

### a2. Method mapping (Step 9 r2 `VenueGateway`)

| Method | Hyperliquid / Nautilus source | Contract details |
|---|---|---|
| `mode` | `testnet` or `shadow_paper` | `live` raises `ModeUnavailable` in Step 10. |
| `meta()` | Nautilus instrument (`size_increment` → `sz_decimals`, price precision); `meta` info `maxLeverage` and margin tiers | `min_order_usd = 10` (V3) with the Step 9 reduce-only full-close exemption `[SPIKE: confirm on testnet, drill D9]`; tiered max leverage cross-checked against `hl_params` (Step 5 tiers); a mismatch ⇒ arm rejected `venue-meta-mismatch`. |
| `market_snapshot(instruments)` | quote ticks (best bid/ask), L2 book top, `activeAssetCtx` stream (mark, index = oracle `[SPIKE: confirm index price == oraclePx]`, funding) | `staleness_class = live`: snapshot `ts_utc` = the oldest field's `ts_event`; older than **60 s ⇒ `unavailable`** (fail closed, feeds Step 9's 300 s Tier 2 timer); crossed or one-sided book ⇒ `unavailable`. Shadow and testnet both append a `market_sample` row (mark, oracle) once a minute for the Phase 2 cross-check. |
| `account_snapshot()` | `clearinghouseState` / Nautilus account + positions for `account_address`; open orders incl. triggers | Equity = account value in integer micro-USDC; per-instrument `szi`, entry price, leverage mode and value. **At arm**: every instrument's leverage mode is `isolated` and leverage `≤ rules.venue_leverage` (default 3) or arm is rejected `leverage-mismatch` (X5). |
| `rate_limit_headroom()` | `userRateLimit` info every 60 s (weight 20) through the info binding (spike in (b)) `[SPIKE: field names, e.g. cumVlm / nRequestsUsed / nRequestsCap]`; local IP-weight token bucket (1,200 / min, V2 weights, counted for our own calls) | `remaining = min(address_cap − address_used − in_flight, ip_budget_left)`; address cap reported as `10_000 + floor(cum_volume_usd)`. `ShadowGateway` returns the local IP bucket only and makes **no** `userRateLimit` call. |
| `submit(intent)` | Sent by the adapter over the **WebSocket** (`post` message with a signed `action`), not over `POST /exchange`; HTTPS carries `/info` only (tried 23-12-26). `LIMIT` with `post_only` (ALO) or `IOC`; `reduce_only` passed through; never `MARKET` | **Idempotency:** Nautilus `ClientOrderId = "S9" + sha256(client_id)[:32]`; the venue `cloid` (128-bit) is `hl_params.cloid_for(client_order_id)`, either Nautilus's own helper if its Python API exposes it, or a pure re-implementation golden-tested against Nautilus on the pinned version, or an explicit `cloid` passed in order params if supported `[SPIKE]`; recorded with the ack. Before sending, the gateway checks the ledger for an ack, then `orderStatus` by that `cloid` (weight 2) for an un-acked prior send; found ⇒ return the existing ack, never resend. **Prices are set before the firewall** by the pure `hl_params.price_intent` (below) `[STEP-9 SYNC]`; `submit` rejects any price that is not a valid tick (`invalid-tick`) and never changes it. ALO and IOC intents are never batched together (V4, §6.1). |
| `cancel_working(include_protective)` | `cancelByCloid` per known working order (batched) | `false`: every known non-protective order only; resting stops survive (Step 9 flatten loop). `true`: every open order incl. stops. |
| `fills_since(cursor)` | Nautilus `OrderFilled` events, persisted as `gateway_events` `fill` rows on receipt | **Startup reconciliation** first queries `userFillsByTime` for the gap window and appends reconciled `fill` rows **with** their fees. A fee still unknown is appended as `fee_micro = null` and later corrected by a separate immutable `fill_fee_adjustment` row, folded into equity; no row is ever updated (Step 9 triggers). |
| `schedule_cancel(deadline)`, `clear_schedule_cancel()` | (a5) | |
| `place_protective_stop(...)`, `cancel_protective_stop(id)` | `STOP_MARKET` `reduce_only`, trigger on mark (native trigger, `isMarket = true`, `tpsl = "sl"`) | One per open position; resized by cancel-and-replace under a new client id (Nautilus modify can leave the original cancelled, V4). A rejected or failed placement or replace ⇒ **Tier 2 immediately**. A known stop found missing at reconciliation (for example after a fired switch) is re-placed at once, not treated as drift. Active stops are in Step 9's known-order set. |

Errors: Nautilus `OrderDenied` / `OrderRejected` ⇒ `GatewayRejected(code)`; WS disconnect or HTTP failure ⇒
`GatewayUnavailable`; every reconnect triggers Step 9 reconciliation.

### a2b. Price rule and collar-safe placement (`hl_params.price_intent`, pure) `[STEP-9 SYNC]`

- **Valid perp price** (Hyperliquid): any **integer** price is valid; a non-integer price is valid iff it has `≤ 5`
  significant figures and `≤ 6 − sz_decimals` decimals. So BTC at `100,001` is valid (`$1` steps above `100,000`),
  never forced to `$10` steps. `hl_params.is_valid_px`, `floor_tick(x)` (largest valid price `≤ x`) and
  `ceil_tick(x)` (smallest valid price `≥ x`) use exact `decimal.Decimal` arithmetic (Step 9 purity rule 4 is
  widened to allow `decimal` in `hl_params.py` only).
- **Placement:** the collar interval `[lo, hi]` is F4's interval for the intent (risk-increasing: intersection of the
  ±2 % oracle and mark bands; risk-reducing: the protective collar). The valid interval is
  `[ceil_tick(lo), floor_tick(hi)]`; empty ⇒ the intent is not sent (`no-valid-tick`). The desired price from urgency
  (`patient`: near-side best; `normal` / `urgent`: collar edge on the far side) is snapped to a valid tick and then
  clamped into the valid interval: buys `min(floor_tick(desired), floor_tick(hi))`, sells
  `max(ceil_tick(desired), ceil_tick(lo))`, both then checked `≥ ceil_tick(lo)` and `≤ floor_tick(hi)`. Every placed
  price is therefore a valid tick inside the collar by construction, and F4 runs on that final price.

### a3. Shadow gateway (`api/execution/gateway_shadow.py`)

Same data client on **mainnet public data** (`l2Book`, `trades`, quotes, `activeAssetCtx`), **no execution client
and no key**. Fills are simulated by `sim_fills.py` from live data and appended as `sim_fill` rows:
- `IOC`: walks the L2 book from the touch, VWAP over consumed levels within the limit, partial fill when depth is
  short, remainder cancelled.
- `ALO`: fills only after `TradeTick` prints at or through the limit exceed `queue_ahead + size`, with `queue_ahead`
  = displayed size at that price when placed (conservative; no queue improvement assumed).
- **Protective stops:** a resting simulated `reduce_only` stop triggers when the mainnet **mark** crosses its trigger
  (long: `mark ≤ trigger`; short: `mark ≥ trigger`), then fills as an IOC limit at `trigger ∓ 50 bps`
  (Nautilus's stop-to-limit buffer) by walking the L2 book; any remainder is cancelled and the position stays, and
  Tier 3 re-places a stop for it. Each trigger is a `sim_stop_trigger` row.
- Fees: Tier-0 from `hl_params`; funding accrues hourly from the funding stream on the simulated position. The simulated
  account starts at `rules.shadow_equity_usd`.
- **Ledger fold `[STEP-9 SYNC]`:** in a ledger whose recorded mode is `shadow_paper`, Step 9's position fold reads
  `sim_fill` rows instead of `fill` rows; a `fill` row in a shadow ledger (or a `sim_fill` row in any other) breaks an
  invariant checked by `ledger.verify()` ⇒ `LOCKED` (`mode-ledger-mismatch`). Reconciliation then compares the
  simulated account with the same fold, so a shadow trade never looks like drift.
- `rate_limit_headroom()` is the local IP bucket only (no account). The gateway sends no signed action on either channel, HTTP or WebSocket (E8).

### a4. Contract suite

Step 9's `test_gateway_contract.py` is parametrised over `DryRunGateway`, `FakeGateway`, `ShadowGateway` and
`NautilusHyperliquidGateway`. The Nautilus cases run in CI against **`fake_hl_venue.py`**, a local Hyperliquid stub
(`info`, `exchange`, WS on `127.0.0.1`, recorded testnet fixtures), with outbound network denied. The config has no HTTP address to change, so the
client is led there by `proxy_url`: a small local proxy answers for `api.hyperliquid-testnet.xyz` and, for shadow mode, `api.hyperliquid.xyz`, with a certificate made for the
test run, trusted through `SSL_CERT_FILE` in the test process only. The stream goes to the stub through `base_url_ws`. **The stub answers orders and cancels on its WebSocket**,
because that is where the adapter sends them. The Step Q thread ran all of this on 23-12-26, a filled order included `[PLAN VERIFY: repeat it on the pinned version]`.
`host_nautilus.py` takes the two addresses as arguments of its node builder. Only tests and drill D1 (testnet) pass them; `main.py` never does. A guard rejects them anywhere else in
`api/execution/`, and rejects `SSL_CERT_FILE` and `HTTPS_PROXY` in every unit and launcher, because on a real host they could redirect orders. `main.py` exits 4 when one of these two variables is set. No pytest test ever calls Hyperliquid (CLAUDE.md);
real testnet runs are the manual drills in (c).

### a5. Tier 3 on Hyperliquid (capability-gated, Q1 = A) `[STEP-9 SYNC]`

**On `nautilus_trader` 1.231.0 the answer is known (23-12-26): `dms = unavailable-binding`.** No Python class of the wheel can send `scheduleCancel`,
and signed actions are never written by hand. So the last bullet block of this section is what runs, exactly as j chose in Q1: no resting entry orders, and
protective stops that do rest. Not built on this version: the control client, `HL_TESTNET_CONTROL_KEY`, the refresh timer and drill D7. **The owner creates
one agent wallet, not two.** The text for `dms = available` stays as the contract for a later version, tested with `FakeGateway` only. A version bump is its own PR,
and its first check is whether the binding exists.

- **Ownership:** only `ExecDriverActor` sets, refreshes and clears `scheduleCancel`, through the dedicated **control
  client** (`HL_TESTNET_CONTROL_KEY`); Nautilus's own timer is disabled (a1). The switch is set only while
  `state ∈ {ARMED, THROTTLED}` and `dms = available`; in `DISARMED` and `LOCKED` it is always clear (a `LOCKED` account
  has no entry orders; its stops must survive while the flatten loop runs).
- **Capability probe at arm:** the control client sends `scheduleCancel(now + 90 s)` and clears it at once (no trigger
  consumed). Accepted ⇒ `dms = available`; rejected for volume ⇒ `dms = unavailable-volume`; no Python binding or no
  explicit-key path (spike in (b)) ⇒ `dms = unavailable-binding`. Recorded as a `dms_probe` row.
- **`dms = available`:** on arm, set `now + 90 s`; a 30 s actor timer refreshes to `now + 90 s` (deadline 60–90 s
  ahead, inside Step 9's `[now + 60, now + 120]`), and **skips the refresh while the exec WS is down or the market
  snapshot is unavailable**, so the switch fires on genuine loss. Clean `disarm` / SIGTERM: cancel the refresh timer
  **first**, then `cancel_working(false)`, then `clear_schedule_cancel()` (omit `time`), so nothing re-arms it and the
  stops on kept positions survive. Entering `LOCKED`: cancel the timer and clear. On every `process_start` with
  `dms = available`: clear any leftover schedule **before** re-placing stops, so an old deadline cannot wipe them.
- **WS-drop window:** a fired switch cancels **every** open order, stops included, and never closes positions (V4). With
  the exec WS down, the switch fires 60–90 s after the last refresh while Step 9's Tier 2 outage trigger waits 300 s.
  Therefore: exec WS down `> 45 s` with open positions ⇒ `urgent` alert `exec-ws-down`; on reconnect, reconciliation
  finds the known stops missing and re-places them immediately (a2); at 300 s Tier 2 runs as specified. After a hard
  crash, protection is Step 9's restart path (clear, stops re-placed, `restart-with-positions` alert).
- **Trigger budget:** the venue allows 10 fires per UTC day; `drills.py` refuses D7 when the ledger already holds 2 D7
  `drill` rows for the current UTC day.
- **`dms = unavailable-*` (Q1 = A):** arm is allowed only with `dms_policy = no_resting_entries`. Every intent with
  `urgency = patient` is **downgraded deterministically** to `normal` (`LIMIT IOC` at the collar-bounded price, a2b)
  before the firewall; the `intents` row keeps `urgency = normal`, `tif = IOC` and `note = dms-downgraded-to-ioc`
  (new nullable column in the `1 → 2` migration). Every approved target still executes and no entry order ever rests;
  protective `reduce_only` stops still rest and still count as Tier 3, so Step 9's "refused Tier 3 call ⇒ Tier 2"
  applies to the stops only. With `dms_policy = require_dms`, arm is rejected `dms-unavailable`.
- Agent wallets: `valid_until` of the wallet (of both, when `dms = available`) read from `extraAgents` at arm; `< 3 days` ⇒ arm rejected; `< 14 days` ⇒
  daily `info` alert.

## (b) Key and wallet isolation (`api/execution/keys.py`)

- **Agent wallets only.** The owner creates one named agent wallet (a second one only when `dms = available`, a5) for the testnet (sub)account in the Hyperliquid
  web app with the master wallet (approveAgent); the master private key is never typed into, stored on, or read by
  any my_site machine or script. Agents can sign orders, cancels and leverage updates and cannot withdraw (§6.1). At
  arm the gateway checks that the signer address appears in `extraAgents(account_address)` and differs from
  `account_address`; equality ⇒ arm rejected `master-key-detected`.
- **Slots:** `HL_TESTNET_AGENT_KEY` (trading), `HL_TESTNET_CONTROL_KEY` (only `scheduleCancel` set/clear; not created or stored on 1.231.0, X3),
  `HL_MAINNET_AGENT_KEY` (defined, unreachable). `keys.MAINNET_ENABLED = False`; `keys.load(MAINNET)` raises
  `MainnetDisabled`; a guard asserts the constant is `False` and that no module but `keys.py` names the mainnet slot.
  `shadow_paper` never calls `keys.load` (E8).
- **Storage:** Windows: `deploy/set-hl-agent-key.ps1` (same shape as `set-telegram-key.ps1`: clipboard or hidden
  prompt, `-Status`, `-Remove`) writes DPAPI blobs `%LOCALAPPDATA%\my_site\hl-testnet-agent.dat` and
  `hl-testnet-control.dat` (the second one only when `dms = available`); `-Mainnet` exits with "not available in Step 10". `deploy/start-exec.ps1` decrypts them into
  the **exec child process environment only**, and **only when `-Testnet` is passed**; `dry_run` and `shadow_paper`
  launches decrypt nothing. At startup `mysite-exec` exits 4 (`unexpected-key-env`) if any `HL_*` or `HYPERLIQUID_*`
  variable is set in `dry_run` or `shadow_paper`. Linux: `0600 EnvironmentFile=` `[STEP-11]`. `start-api.ps1`,
  `start-collector.ps1` and every other launcher never reference `HL_` names (text guard).
- **In process:** `keys.load(TESTNET)` pops its variables from `os.environ` on startup, validates 32-byte hex, wraps
  them in `Secret` objects whose `repr`/`str` are `Secret(****)`. A key with a typing mistake is refused here, before anything else happens;
  the message names the variable and never the value, because the filter below would not recognise such a value as a key.
- **Answered on the wheel, 23-12-26:** (i) yes, `HyperliquidHttpClient` and the exec config both take `private_key`. (ii) Order status and fills are there
  (`request_order_status_report`, `request_fill_reports`), and so is `hyperliquid_cloid_from_client_order_id` (V4, a2). `userRateLimit`, `extraAgents`
  and `scheduleCancel` are not: the first two go through `hl_info.py`, which is therefore needed, and the third gives a5. (iii) is still open.
- **`[SPIKE]` before PLAN freezes, on Nautilus 1.231.0:** (iii) a Nautilus logging configuration (Rust
  log level, no request-payload debug logging, file output off) under which no key or signed payload is printed.
- **Key hand-off:** the exec client gets its key as `private_key` in the config; `HYPERLIQUID_*` variables are never set. The `Secret` is unwrapped only in the
  call that builds the config. The config's `repr` **shows the key in clear** (tried 23-12-26 with a made-up value), so it is never logged, printed, put in an
  exception text or in the ledger, and is dropped after the node is built. **Only one function** unwraps the `Secret` and builds the exchange client; a guard (AST) allows
  no log call, no `print` and no turning into text (`str`, `repr`, `format`, f-string, JSON) in it. E6 plants a key and searches the whole output and the ledger for it.
- **Missing bindings fallback:** an info endpoint absent from the Python bindings is served by **one** allowlisted
  module, `api/execution/hl_info.py`: `httpx`, unsigned `POST /info` only, hosts pinned to the Hyperliquid testnet and
  mainnet API hosts, no `/exchange` string and no key import (Step 9 boundary rule 2 gets this single named exception,
  guarded by AST and text checks). Signed actions are never hand-rolled (§6.1): a missing `scheduleCancel` binding ⇒
  `dms = unavailable-binding`.
- **Filter for keys, on the whole output (corrected 23-12-26, Step Q F32 and F37).** The earlier text put it in Python's logging. The library's own lines do not pass
  there: 0 of 433 did; they go straight to the output of the process.
  1. The filter sits on stdout **and** stderr of the order program, so on the lines of Python and of the library, before anything reaches a file (`start-exec.ps1`)
     or the systemd journal. It masks the exact key values and every run of 64 hex digits, with or without `0x`. Every alert text still passes `redact_secrets` plus the same mask.
  2. **The filter can neither end nor block the program**, and it also protects the program from a full disk of the log and from a launcher that has gone. This matters because
     the library ends the whole process on the spot when it cannot write a line, without the orderly stop that takes back open orders. One way was tried on Linux, in 14 runs: the
     program holds the reading end of the pipe too and starts the filter again when it has gone or no longer reads; the filter ignores the stop signal; a write error costs it a
     line and not its life. The PLAN picks the way, and tries it on Windows too if phase 1 or 2 is to run on the owner's PC
     `[PLAN VERIFY: scripts/exec/mask_output_stops.py in the Step Q evidence, on the pinned version]`.
  3. On the laptop the unit has `KillMode=mixed`, so a stop goes to the order program alone and not to its filter (Step 11 a2; the same for `mysite-exec-paper.service`).
- **Boundary (extends Step 9 `test_execution_boundary.py`):** `nautilus_trader` may be imported only by
  `api/execution/{host_nautilus,gateway_nautilus,gateway_shadow}.py`; `api.execution.keys` only by `host_nautilus.py`;
  nothing outside `api/execution/` imports either (Step 9 rule 1 already bans `api.execution` there). Subprocess
  checks: `import api.main` and `import api.scripts.research_worker` leave `nautilus_trader` and `api.execution*` out of
  `sys.modules`. Planted violations fail red.

## (c) Modes, Phase 1 testnet drills and Phase 2 shadow soak

### Mode progression `[STEP-9 SYNC]`

Step 9's `mode` enum becomes `{dry_run, testnet, shadow_paper, live}`; `live` is rejected (`live-not-available`).
Signed `arm(mode)` preconditions add: `testnet` ⇒ Step 9's Hard Exit Gate passed, keys present, agent check, leverage
check, Tier 3 capability per a5; `shadow_paper` ⇒ a passing Phase 1 report. Signed commands gain an optional field
**`gate_report: {phase, report_sha256, report_path}`**; `target` stays the `rule_version`. `arm(shadow_paper)`
requires `gate_report.phase = 1`; the shadow process reads the JSON at `report_path` (copied by the owner into the
shadow data root's `state/exec_reports/`), checks its SHA-256 equals `report_sha256`, `status == "pass"` and
`phase == 1`, and records the digest in `control_events`. The ledger gains `gateway_events` kinds `ws_disconnect`,
`ws_reconnect`, `dms_probe`, `dms_refresh`, `dms_clear`, `sim_fill`, `sim_funding`, `sim_stop_trigger`, `market_sample`,
`market_stale`, `fill_fee_adjustment`, `drill`, plus `intents.note` and the ledger's recorded mode, through a
sequential `user_version 1 → 2` migration (Step 6 r2.2 pattern). One process, one mode, one data root; `testnet` and `shadow_paper` use separate data roots so their ledgers
never mix.

Owner prerequisites (not code): a mainnet deposit so the testnet faucet works (V4), testnet USDC, an isolated-margin
testnet (sub)account with leverage set per X5, one agent wallet (a5), and `deploy/register-exec-task.ps1` registered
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
| D7 DMS fire | Only if `dms = available` and fewer than 2 D7 rows today: block the exec WS until the deadline passes | `exec-ws-down` alert at 45 s; every open order incl. the stop is cancelled at the deadline; on reconnect the stop is re-placed; `drills.py` refuses a third D7 the same UTC day. |
| D8 Idempotency | Resubmit an intent with a used `client_id` after a simulated crash between send and ack | One venue order (`orderStatus` by `cloid`), one ack row. |
| D9 Dust close | Leave a 1-lot position worth < $10 and target 0 | `reduce_only` full close accepted, or the exemption is recorded as false and Step 9's dust rule is amended `[STEP-9 SYNC]`. |

**Phase 1 report** (`python -m api.execution.soak_report --phase 1`, read-only over the ledger): every drill `pass`, and D7 recorded as `not-applicable` while
`dms = unavailable-binding`; over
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
| Slippage parity vs Step 5 | Per fill: simulated slippage `sim_bps` (vs mid at decision) and Step 5's model slippage `model_bps` for the same order (impact-spread ladder `[STEP-5 SYNC]`); ratio `= sim_bps / model_bps`, and a fill with `sim_bps ≤ max(2 bps, model_bps)` counts as ratio `≤ 1` | **Upper-bound (degradation) gate only:** median ratio `≤ 2.0` and p90 `≤ 3.0`; better-than-model fills never fail and the lower tail is reported descriptively. Minimum **10 fills**; fewer after 42 days ⇒ extend 14 days, **at most twice** (70 days); still fewer ⇒ status `pass-insufficient-slippage-sample` (other metrics must pass), which Step 11 treats as not validated for TCA. |
| Mark / oracle cross-check | For each `lake_perp_mirror` `oracle_px` point (from `hl_snapshot.py`, whatever its cadence; at least one per UTC day), the nearest Nautilus `market_sample` within **±60 s** | **≥ 35 matched days**; median abs deviation ≤ 5 bps; p95 ≤ 25 bps; max reported. |
| Reconciliation | Simulated account vs ledger fold | 0 unexplained drifts. |
| Kill switches | Tier 1 / Tier 2 events | Every event has a recorded trigger; no `flatten-not-converged`. |
| Live-path isolation | Signed actions sent | **0** key loads and no execution client or signer in the process, recorded by a self-check at start and once a day. Not a network capture: orders would travel inside the encrypted stream, where a capture cannot see them (E8). |

The Phase 2 report is the input to Step 11; nothing in Step 10 consumes it automatically.

## (d) Files, non-goals and the Hard Exit Gate

### Touched (Step 10)

New `api/execution/{host_nautilus, gateway_nautilus, gateway_shadow, sim_fills, keys, drills, soak_report}.py` and,
only if the spike in (b) requires it, `api/execution/hl_info.py`; `[STEP-9 SYNC]` edits to `state_machine.py`, `commands.py`
(`gate_report`, modes), `ledger.py` (`1 → 2`, shadow fold), `hl_params.py` (`price_intent`, tick rules, `cloid_for`),
`main.py` and to Step 9's boundary guard (rule 2 `hl_info.py` exception, rule 4 `decimal` in `hl_params.py`);
tests `api/tests/execution/nautilus/` (contract cases, `fake_hl_venue.py`, fixtures) and
`api/tests/execution/test_{keys, sim_fills, soak_report, drills_dry}.py`; guards: `test_execution_boundary.py`
(nautilus/keys rules), new `test_exec_dependency_group.py`; `api/pyproject.toml` (group `execution` only);
`api/uv.lock` (V1 additions only); `deploy/set-hl-agent-key.ps1`, `deploy/start-exec.ps1`,
`deploy/register-exec-task.ps1` (new); `.github/workflows/ci.yml` (one new job `exec-gateway`: `uv sync --project api
--group execution`, runs only `api/tests/execution/nautilus/`, network denied; the existing `api` job unchanged and
asserted by guard not to install the group). `[PLAN VERIFY]` (checked on `main` 09-12-26, re-run at PLAN):
`test_no_github_data_jobs.py` allows only `ci.yml`, no `schedule:` / `cron:`, no `git add|commit|push` or
`contents: write`, so the new job must live inside `ci.yml` with none of those; `test_tooling_isolation.py`'s
`FORBIDDEN` set (`scrapling`, `playwright`, `patchright`, `rea-agents`) is unchanged and does not cover
`nautilus-trader`; `find_unlisted_loader_workflows` only flags `python -m api.scripts.*` loader scripts, which the job
does not run. No guard is loosened.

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
| E3 Idempotent submit | same | `client_id → ClientOrderId → cloid` (`hl_params.cloid_for`) matches Nautilus on a golden table of 1,000 ids on the pinned version; a crash between send and ack never yields a second order; ALO and IOC never share a batch; reconciled fills carry fees or a later `fill_fee_adjustment` row, never an update. |
| E4 Price rounding | `test_hl_params.py` (property, 100,000 cases incl. prices around `100,000` and both collar edges) | Every placed price `is_valid_px` (integers always valid; otherwise ≤ 5 significant figures and ≤ `6 − sz_decimals` decimals) and lies in `[ceil_tick(lo), floor_tick(hi)]`, hence passes F4 by construction; `100,001` is accepted; an interval with no valid tick ⇒ `no-valid-tick`; `submit` rejects any non-tick price. |
| E5 Tier 3 | contract + `fake_hl_venue` | No field of `HyperliquidExecClientConfig` has `scheduled_cancel` in its name (a version that adds one fails red and needs a decision). `dms` is `unavailable-binding` on 1.231.0; the `available` cases run on `FakeGateway`. `dms = available`: the actor sets the switch only in `ARMED` / `THROTTLED`, deadlines in `[now + 60, now + 90]`, refresh every 30 s, skipped during WS loss; clean disarm cancels the timer before `clear_schedule_cancel()` and no refresh follows (stub sees zero set calls after the clear); `LOCKED` clears; `process_start` clears before re-placing stops; `exec-ws-down` alert at 45 s. `dms = unavailable-*` + `no_resting_entries`: every `patient` intent is submitted as `IOC` with `note = dms-downgraded-to-ioc`, none dropped, no ALO ever sent, stops placed; + `require_dms`: arm rejected. A rejected stop replace ⇒ Tier 2. |
| E6 Keys | `test_keys.py`, Phase 1 log scan | Secrets popped from the environment, `repr` redacted; `HYPERLIQUID_TESTNET_PK` absent after client construction; `MAINNET_ENABLED is False` and `load(MAINNET)` raises; signer == account ⇒ `master-key-detected`; startup in `dry_run` / `shadow_paper` with any `HL_*` or `HYPERLIQUID_*` variable exits 4; `start-exec.ps1` decrypts only with `-Testnet` (text guard); a log record and an alert containing a planted key come out redacted; the Phase 1 exec log (Python and captured Rust output), ledger and alerts contain zero key or signature material. **In CI, with a made-up key (23-12-26):** (1) *the key:* a setting is printed on purpose; the start fails in five ways (a wrong letter in the key, a letter too few, an unknown setting, a value of the wrong kind, a wrong argument); an error that holds a setting is raised and not caught; the program is stopped the hard way. In none of them does the key, or the mistyped one, stand in the caught output, the ledger or an alert. (2) *the filter:* it is killed, frozen, told to stop together with the program, its disk is full, its reader has gone. Each time the program lives on, and on a stop it still takes back its open orders. Planted mistakes: without the filter the test finds the key; with a simple filter the program ends; a `print` in the function that unwraps the key makes the guard red. |
| E7 Isolation | `test_execution_boundary.py` | Nautilus/keys import rules pass; planted `import nautilus_trader` in `api/routers/system.py`, `api/analytics/direction.py` or `api/scripts/research_worker.py`, and `from api.execution import keys` in `gateway_shadow.py` each fail red; subprocess checks of `api.main` and `research_worker` are clean; no launcher other than the exec scripts names an `HL_` variable. |
| E8 Shadow never trades | `test_sim_fills.py`, Phase 2 capture | In CI against the stub in `shadow_paper`: zero `post` messages of type `action` on the WebSocket, zero `exchange` and zero `userRateLimit` requests over HTTP, zero `keys.load` calls, and no `HyperliquidExecClientConfig` or client with a `private_key` is built; planted violation: a shadow node with an execution client that sends one order fails red; simulated IOC VWAP, ALO queue (from `TradeTick`) and mark-triggered stop rules match goldens; a shadow ledger folds `sim_fill` rows, a planted `fill` row ⇒ `mode-ledger-mismatch`; a shadow trade followed by reconciliation raises no drift. |
| E9 Mode progression | `test_state_machine.py`, `test_commands.py` | `live` rejected; `testnet` arm rejected without Step 9 gate evidence, keys or capability; `arm(shadow_paper)` rejected without `gate_report`, with a wrong SHA-256, a `status` other than `pass` or `phase ≠ 1`, and `target` remains the `rule_version`; ledger `1 → 2` migration sequential and idempotent. |
| E10 Phase 1 | Phase 1 report (manual, on the host that runs it: PC or laptop) | Status `pass` per (c), all nine drills recorded; on Nautilus 1.231.0 eight pass and D7 is `not-applicable`. |
| E11 Phase 2 | Phase 2 report (manual, on the same host) | Status `pass` per the Phase 2 table over 42 days. |
| E12 Cross-check | Phase 2 report | Mark/oracle agreement with `lake_perp_mirror` within the table's bounds. |
| E13 Guards | full `api/tests/tooling_guards/` + web tests | All green; only the guard diffs under Touched. |
| E14 CI split | `test_exec_dependency_group.py` | `nautilus-trader` appears only in group `execution`; the `api` CI job's install step has no `--group execution`; the `exec-gateway` job runs with network denied. |
| E15 Lock | `uv lock --check`, lock-diff script | Lock diff adds exactly V1's 7 packages and changes no existing line; wheels exist for `cp312-win_amd64` and `cp312-manylinux_2_35_x86_64` for every added binary package; `requires_python` marker `< 3.15` present. |

## Owner decisions

| # | Question | Decision / default |
|---|---|---|
| Q1 | `scheduleCancel` needs $1M traded volume (V4/X2). | **Decided (owner, 09-12-26): A** — `dms_policy = no_resting_entries` with `patient` intents downgraded to `IOC`; the switch is used automatically once the probe reports `available`. |
| Q2 | Testnet needs a prior mainnet deposit for the faucet (V4). | Owner prerequisite; Step 10 code never touches mainnet funds. |

## Review log (r1 → r2)

| # | Sev | Finding | Fix in r2 |
|---|---|---|---|
| 1 | CRITICAL | Nautilus's own `scheduleCancel` timer would run while `DISARMED` and re-arm after a clean clear. | `scheduled_cancel_timeout_secs = None`; the actor owns set / refresh / clear through the control client only in `ARMED` / `THROTTLED`; timer cancelled before clear; clear on `LOCKED` and at start (a5, E5). |
| 2 | CRITICAL | "Buys down, sells up" could leave the collar; integer prices were forced to 5 significant figures. | Exact Hyperliquid price rule and collar-safe placement in `[ceil_tick(lo), floor_tick(hi)]`, `no-valid-tick` (a2b, E4). |
| 3 | CRITICAL | Shadow `sim_fill` rows not folded (instant drift); no `trades` stream; no stop simulation. | Shadow ledger folds `sim_fill`, mode invariant; `TradeTick` subscription; mark-triggered stop simulation (a1, a3, E8). |
| 4 | HIGH | `patient` entries were dropped under `no_resting_entries`. | Deterministic downgrade to `IOC` with `note = dms-downgraded-to-ioc` (a5, E5). |
| 5 | HIGH | Env-var key swap and missing bindings unverified. | Spike items (i)–(iii); explicit-key or read-once hand-off; single `hl_info.py` info-only fallback; signed actions never hand-rolled (b). |
| 6 | HIGH | Fee backfill would update rows; `cloid` pre-computation unverified. | Fees fetched before reconciled rows, else `fill_fee_adjustment` rows; `cloid_for` spike and golden (a2, E3). |
| 7 | HIGH | Slippage lower bound failed better fills; cross-check ignored the snapshot cadence. | Upper-bound gate, 10-fill minimum, at most two 14-day extensions; ±60 s matching on `oracle_px` points, ≥ 35 days (Phase 2). |
| 8 | HIGH | `target` overloaded for the Phase 1 report; CI/guard effects unverified. | `gate_report` field; report file checked by SHA-256; guards checked on `main`, `[PLAN VERIFY]` (c, d). |
| 9 | MEDIUM | Launcher decrypted keys in every mode. | Decrypt only with `-Testnet`; exit 4 on key variables in other modes (b, E6). |
| 10 | MEDIUM | 90–300 s unprotected window; drill budget unenforced; failed replace unspecified. | `exec-ws-down` alert at 45 s and stop re-placement on reconnect; ledger-enforced D7 cap; failed replace ⇒ Tier 2 (a2, a5, D7). |
| 11 | MEDIUM | Shadow `userRateLimit` undefined. | Local IP bucket only, zero calls (a2, a3, E8). |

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

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | Decided | Effect |
|---|---|---|
| Spikes | Step zero of this step, on the pinned `nautilus_trader` and on testnet | The testnet deposit and agent key (owner) are needed for the soak, not for the PLAN or the build |
| Main | No change on main touches this step | None |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Openers | This step adds 0 SQLite openers; it uses Step 9's `ledger.py`. |
| Data root on the laptop | `/var/lib/my_site_exec_paper`. `testnet` and `shadow_paper` each get their own subfolder under it. Site data comes only over HTTP through Step 11's `RemoteSnapshotProvider` (ops c4). **Who builds it:** Step 11 comes later, so the first PR that runs this step on the laptop builds that part early: `api/data/exec_feed.py` with both parts of its route (Step 11 a4) and the `RemoteSnapshotProvider`. On the PC the in-process reads of Step 9 are enough, and the part comes with Step 11. |
| Shadow fills on `/portfolio` (found 23-12-26) | Step 12 (j) defines the signed messages `sim_fill` and `sim_funding`. This step only makes sure that its ledger rows carry what they need: `client_id`, price, size, fee, book time and the `sim_stop_trigger` that caused a stop fill; and one `sim_funding` row per funding hour. The sender is built in 12C. |
| Nautilus 1.231.0 as installed (23-12-26) | The spec followed the online docs. The wheel was installed and read; X3, V4, a1, a4, a5, (b) and E5 are corrected. No order or request was sent to Hyperliquid. |
| Orders travel over the WebSocket (23-12-26) | E8 and the Phase 2 check looked at HTTP only, so they would have passed even if shadow mode had sent orders. Both corrected, and the stub answers orders on its stream (a4). |
| Step Q (approved 23-12-26): keys in the output | (b) and E6: the filter moves from Python's logging to the whole output of the program, must survive its own failure, and gets CI cases with planted mistakes (Step Q F32, F37). |
| Step V (approved 23-12-26) | During the 42 days of the shadow, confirmed and calculated readings run side by side, and the Phase 2 report shows how often they differ and what the difference would have cost. Only one of them, `lane_source`, drives the simulated orders. The evaluations come over HTTP in the decision bundle, like all site data. If a brake was built, the report also shows weekly how often it changed an order and what its trades cost; above 1 % of the account a year the owner decides again. |
| Consistency check (23-12-26) | One agent wallet everywhere, not "two" or "both"; D7 is recorded as not applicable on the installed version, because the report could otherwise never pass; the feed over HTTP that the laptop needs has a builder. |
