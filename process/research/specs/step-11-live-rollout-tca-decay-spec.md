---
name: research:step-11-live-rollout-tca-decay-spec
description: "Step 11 SPEC of the quant-platform roadmap: a private Tailscale-only Linux exec host with hardened systemd units (mysite-exec, mysite-exec-watch, mysite-exec-tca) and a new systemd CI guard, a pull-only feed and signed heartbeat over Tailscale from the Windows PC, a 90 s heartbeat watchdog, micro-live mode = live behind a signed arm(live) that verifies a passing 42-day Step 10 Phase 2 report, mainnet agent/control keys, hard-coded capital tranches with a Phase 3 $500-$2,000 ceiling and signed Phase 4 upgrades, flow-neutral unit accounting with a capital_flows table (exec ledger 2 -> 3), the Step 8 dossier to approve_rule_set hand-off, read-only live TCA reports, CUSUM/SPRT alpha-decay monitors behind DriftSignal.active(), the meta-labeling boundary, the D-42 governance sync and the Step 11 hard exit gate."
keywords: step 11, live, micro-live, mainnet, arm live, gate_report phase 2, linux, systemd, mysite-exec.service, environmentfile 0600, memorymax, socketbinddeny, tailscale only, no listener, exec feed, remote snapshot provider, signed heartbeat, watchdog, telegram, capital tranche, hard notional cap, capital_flows, userNonFundingLedgerUpdates, nav units, daily loss, drawdown, deposit, withdrawal, approve_rule_set, approved_for_paper, dossier, tca, implementation shortfall, markout, adverse selection, alo fill rate, funding drag, cusum, page-hinkley, sprt, alpha decay, driftsignal, meta-labeling, d-42
date: 09-12-26
revision: r1 (09-12-26)
status: DRAFT for validation. No PLAN, no code. Depends on D-42 approval, Step 9 r2 (VALIDATED-DRAFT, e6b69cb) and Step 10 r2 (VALIDATED-DRAFT, ae95f90) plus the sync amendments listed here.
---

# Step 11: Linux exec host, micro-live rollout, live TCA and alpha-decay monitors

**STATUS: DRAFT r1.** `[STEP-n SYNC]` marks an amendment to an earlier validated spec that must land with or before
Step 11; `[SPIKE]` marks a fact the PLAN must prove on the pinned versions before code; `[PLAN VERIFY]` marks a re-check
on `main` at PLAN. This step is the first that can place a **mainnet** order; every such path is behind a signed owner
command and the hard-coded capital ceilings in (b).

## Summary

Step 11 moves `mysite-exec` to a private **Linux host reachable only over Tailscale** and opens `mode = live` for
**micro-live** capital. (a) Three hardened systemd units (`mysite-exec`, `mysite-exec-watch`, `mysite-exec-tca` + timer)
with a new CI guard; the exec host has **no listening socket**: it pulls a hashed input bundle, kill requests and signed
commands from `mysite-api` on the PC over Tailscale HTTP and pushes a signed heartbeat back; a separate watchdog sends
an urgent Telegram alert when the exec heartbeat is older than 90 s while positions are open. (b) A signed `arm(live)`
that verifies a passing 42-day Step 10 Phase 2 report; mainnet agent and control keys (Linux `0600 EnvironmentFile=`,
Windows DPAPI `-Mainnet`); capital tranches **hard-coded** in `firewall.py` (Phase 3: $500–$2,000 equity, $2,000 gross
notional, 1.0×); flow-neutral **NAV-unit accounting** with a `capital_flows` table (ledger `2 → 3`) so deposits and
withdrawals neither trip nor mask the 2 % daily-loss and 10 % drawdown switches; and a manual hand-off from a Step 8
`approved_for_paper` dossier to a signed `approve_rule_set`. (c) `api/execution/tca.py`: versioned, read-only daily
TCA reports (implementation shortfall, slippage vs Step 5, ALO fill rate, 5 m / 1 h markouts, funding drag) that never
change rule sets, Step 5 constants or the lake. (d) `api/execution/decay.py`: two-sided Page CUSUM and Wald SPRT on
per-sleeve vol-normalised daily returns against the Step 6 validation Sharpe, persisted append-only, a breach ⇒ Tier 1
plus an urgent alert; meta-labeling is a size-only multiplier in `[0, 1]`, off by default. (e) The D-42 sync and the
Hard Exit Gate.

## Source hierarchy and conflicts resolved

Order: (1) `main` `96121ac` (09-12-26); (2) `decisions.md`, `north-star.md`, `architecture.md`, `deploy/README.md`,
`api/tests/tooling_guards/` and `api/tests/deploy/`; (3) governance r3 (D-42 draft), Step 1 r5, Step 5 r3, Step 6 r2.2,
Step 8, Step 9 r2, Step 10 r2; (4) roadmap §1.3, §1.5, §6.3 and §7 only (the roadmap has no §6.4).

| # | Lower source says | Higher source / verified fact says | Used |
|---|---|---|---|
| Y1 | Roadmap §6.3: Stage 1 shadow, Stage 2 testnet, Stage 3 micro-live, Stage 4 scaling. | Step 10 r2 X1 runs testnet (Phase 1) before shadow (Phase 2). | Step 11 = **Phase 3** micro-live and **Phase 4** graduated scaling, after Step 10's Phases 1–2. |
| Y2 | §7.6: TCA "automatically feed[s] your real empirical slippage back into Tier-1 and Tier-2 backtesters". | Request (c): reports never auto-mutate rule sets, Step 5 constants or the lake; Step 5 constants are code (`[STEP-5 SYNC]` needs a PR). | Reports carry a `calibration_suggestion` block only; a change to Step 5 is a reviewed PR. Nothing is fed back automatically. |
| Y3 | §7.1: CUSUM/SPRT "automatically down-weighting decaying sleeves". | Request (d) and Step 9 r2: a drift signal drives **Tier 1** through `DriftSignal.active()`. | Breach ⇒ Tier 1 (portfolio aims × 0.5, no new risk) + urgent alert. Per-sleeve down-weighting is a non-goal. |
| Y4 | §7.1 hypotheses are images missing from the upload. | — | `H0: θ = θ0` (validated daily Sharpe) vs `H1: θ = 0` `[ROADMAP CHECK §7.1 images]`. |
| Y5 | §6.1 (via Step 10 X6): one subaccount per sleeve. | Hyperliquid $10 minimum order (Step 10 V3); Phase 3 equity ≤ $2,000 across three sleeves. | **One** isolated subaccount for all sleeves in Phases 3–4 (Step 9 nets per instrument). Per-sleeve subaccounts stay a non-goal. |
| Y6 | Step 9 r2: exec reads `direction.snapshot()`, `confirmation_log.read()`, `read_health_snapshot()` and the lake in-process. | Step 1 N1/N5: data root never on a share; SQLite and `-wal`/`-shm` never copied while open. | Those reads stay on the PC inside `mysite-api` and leave it as one hashed JSON bundle over Tailscale HTTP (a4). No file share, no copied SQLite. `[STEP-9 SYNC]` |
| Y7 | Step 9 r2: a required feed not `ok` for `> 300 s` ⇒ Tier 2. | With a remote host, a PC reboot would flatten every position. | PC unreachable is **control-plane loss**: Tier 1 at 120 s, Tier 2 at `limits.control_plane_max_outage` (default 6 h). A feed the PC reports as not `ok` keeps the 300 s Tier 2; the venue market stream (local) keeps 300 s. `[STEP-9 SYNC]` (Q3) |
| Y8 | Step 9 r2: transfers "shift both baselines by `transfer_micro`". | A shifted baseline lets a deposit dilute a loss and a withdrawal inflate one. | NAV-unit accounting (b4): a pure flow leaves NAV unchanged, so it can neither trip nor mask. `[STEP-9 SYNC]` |
| Y9 | Existing units use `uv run --project api --frozen`. | `ProtectSystem=strict` makes `/opt/my_site` read-only; `uv run` may write the venv or cache. | Exec units run the pre-synced venv interpreter directly (a2). The three existing units are untouched. |

## Facts verified for Step 11 (09-12-26)

| # | Fact (source) | Consequence |
|---|---|---|
| W1 | Hyperliquid `userNonFundingLedgerUpdates` (official API only): `startTime` required, `endTime` optional, ≤ 2,000 events per response; delta types `deposit`, `withdraw` (+`fee`), `accountClassTransfer` (`toPerp`), `spotTransfer`, `spotGenesis`, `subAccountTransfer` (`user`, `destination`), `internalTransfer` (+`fee`), `liquidation`, `cStakingTransfer`; each with `time` and `hash`. | Source of `capital_flows` (b4). `liquidation` is never a flow (⇒ Tier 2). |
| W2 | `userFills` / `userFillsByTime`: fields `px, sz, side, time, startPosition, dir, closedPnl, hash, oid, crossed, fee, tid, feeToken, builderFee?`; ≤ 2,000 per response; **only the 10,000 most recent fills** are retrievable. | TCA reads the exec ledger, never venue history; `crossed = true` ⇒ taker. |
| W3 | Step 10 V2/V3/V4 (still current): info weight 20 for most endpoints, 2 for `clearinghouseState`; 1,200 weight/min per IP; agents `valid_until ≤ 180` days; `scheduleCancel` needs $1M traded volume. | Ledger-update polling every 15 s costs 80 weight/min. A micro-live account runs with `dms = unavailable-volume` ⇒ `dms_policy = no_resting_entries` (Step 10 Q1 = A), so no entry order ever rests and ALO fill rate is reported as `not-applicable-dms` until the probe passes. |
| W4 | Linux `/proc/<pid>/environ` keeps a process's **initial** environment; `os.environ.pop` does not erase it. It is readable by the same UID and root. | Dedicated service user, `ProtectProc=invisible`, nothing else runs as `mysite-exec` (a2). |
| W5 | `EnvironmentFile=` is read by the service manager (root) before privileges drop, so a `root:root 0600` file works for a non-root `User=`. `SocketBindDeny=any` (systemd ≥ 249) refuses `bind()` on IP sockets; Debian 12 ships 252, Ubuntu 24.04 ships 255. | Key file unreadable by the service user; no listener possible (a2) `[SPIKE: outbound httpx, websockets and DNS work under SocketBindDeny=any]`. |
| W6 | Sequential-test power at daily frequency (Siegmund approximation, unit variance; computed for this spec): for a validated annual Sharpe 1.5 (`θ0 = 0.07851`/day), CUSUM `k = θ0/2` with in-control ARL 3,650 days needs `h = 33.29`; mean delay is ≈ 575 days if the edge goes to 0 and ≈ 257 days if it inverts to `−θ0`; SPRT (`α = 0.01`, `β = 0.10`) needs ≈ 1,240 days on average under `θ = 0`. | Decay monitors catch persistent decay, not crashes. Fast protection remains the Step 9 kill switches and stops. Stated to the owner (Q5). |

## (a) Linux exec host, systemd units, topology and watchdog

### a1. Host and network boundary

- The exec host runs only `mysite-exec`, `mysite-exec-watch`, `mysite-exec-tca.timer`, `tailscaled` and the OS. No
  API, web, collector, research worker or lake on it. Data root `/var/lib/my_site` holds only `state/` (ledger, inbox,
  heartbeat, reports, daily ledger snapshots).
- **Inbound:** nothing. No process binds an IP socket (`SocketBindDeny=any` in every exec unit; AST guard in a3). Owner
  access is Tailscale SSH only. Tailscale ACL (owner-side, documented in `deploy/README.md`): `tag:mysite-exec` may
  reach the PC's `ApiPort` only; owner devices may reach `tag:mysite-exec` on SSH only.
- **Outbound:** the Hyperliquid mainnet API and WS hosts, `api.telegram.org`, the PC's tailnet address, and Tailscale
  coordination/DERP. No Funnel, no `tailscale serve`, no port forwarding, no dynamic DNS, no subnet router, no exit
  node, no `0.0.0.0` bind (deploy/README hard stops, D-1). `api/scripts/exec_host_preflight.py` (run by the owner as
  root; it imports nothing from `api.execution`) checks: `tailscale funnel status` and `tailscale serve status` empty,
  no advertised routes or exit node, `ss -ltnu` shows no listener on a non-loopback address except `tailscaled`,
  `/etc/my_site/exec.env` and `exec-watch.env` are `root:root 0600`, the units' hardening lines are present, systemd
  ≥ 249. Exit 0 only if every check passes; the report is a required `arm(live)` input (b1).
- **Host class:** Linux is the live target. A Windows PC may run `live` only for Phase 3 and only if the owner allows
  it (Q2); Phase 4 tranches require `host_class = linux` (b3).

### a2. Unit contract (`deploy/systemd/`, LF-only ASCII, same layout as the existing three)

| Directive | `mysite-exec.service` | `mysite-exec-watch.service` | `mysite-exec-tca.service` (+ `.timer`) |
|---|---|---|---|
| `User=` / `Group=` | `mysite-exec` | `mysite-exec-watch` (+ `SupplementaryGroups=mysite-exec-hb`) | `mysite-exec` |
| `EnvironmentFile=` | `/etc/my_site/exec.env` (**no `-`**: missing file ⇒ unit fails); `root:root 0600`; holds `HL_MAINNET_AGENT_KEY`, `HL_MAINNET_CONTROL_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | `/etc/my_site/exec-watch.env` (no `-`); Telegram names only | none |
| `Environment=` | `SCREENER_DATA_ROOT=/var/lib/my_site`, `EXEC_FEED_BASE_URL=http://100.x.y.z:8000` (placeholder, like the existing units), `PYTHONDONTWRITEBYTECODE=1` | `SCREENER_DATA_ROOT=…` | `SCREENER_DATA_ROOT=…` |
| `ExecStart=` | `/opt/my_site/api/.venv/bin/python -m api.execution.main --mode live --host-class linux` | `… -m api.execution.watch` | `… -m api.execution.tca --daily` |
| Restart | `Restart=on-failure`, `RestartSec=15`, `RestartPreventExitStatus=3 4 5` (second instance, unexpected key env, config/preflight failure), `StartLimitIntervalSec=600`, `StartLimitBurst=5` | `Restart=always`, `RestartSec=5` | `Type=oneshot`; timer `OnCalendar=*-*-* 00:20:00 UTC`, `Persistent=true` |
| Stop | `KillSignal=SIGTERM`, `TimeoutStopSec=60` (Step 9 clean disarm: cancel working orders, clear schedule) | default | default |
| Memory | `MemoryMax=1G` `[SPIKE: set to max(1 GiB, 2 × p99 RSS of the Phase 2 shadow process)]`, `TasksMax=256` | `MemoryMax=256M` | `MemoryMax=512M` |
| Hardening (all three) | `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `PrivateDevices=yes`, `ProtectProc=invisible`, `ProcSubset=pid`, `CapabilityBoundingSet=` (empty), `RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6`, `SocketBindDeny=any`, `LockPersonality=yes`, `RestrictRealtime=yes`, `SystemCallArchitectures=native`, `UMask=0077` | same; `ReadOnlyPaths=/var/lib/my_site/state/hb` | same + `RestrictAddressFamilies=AF_UNIX`, `IPAddressDeny=any` (no network at all) |
| Writable | `ReadWritePaths=/var/lib/my_site/state` | none | `ReadWritePaths=/var/lib/my_site/state/exec_reports` |
| `[Install]` | `WantedBy=multi-user.target`; `After=`/`Wants=network-online.target tailscaled.service` | same | timer `WantedBy=timers.target` |

The venv is built by the owner's deploy step (`uv sync --project api --frozen --group execution`); units never run
`uv`. The heartbeat is written to `state/hb/exec_heartbeat.json` (dir `0750 mysite-exec:mysite-exec-hb`, file `0640`,
set explicitly by the writer). No secret appears on an `Environment=` line.

### a3. New CI guard `api/tests/deploy/test_systemd_units_guard.py`

Scans **every** `deploy/systemd/*.service` and `*.timer` (the existing three included; `test_deploy_config_shape.py`
is unchanged): LF-only ASCII; `[Unit]`/`[Service]`/`[Install]` (timers: `[Timer]`); no `0.0.0.0`, `::`-wildcard,
`--host 0`, `ListenStream=`/`ListenDatagram=`; none of `PUBLIC_EXPOSURE_WORDS` (imported from
`test_deploy_config_shape.py`) or `tailscale serve`; no `Environment=` line naming `HL_`, `HYPERLIQUID_`, `TELEGRAM_`,
`_KEY`, `_TOKEN` or `_PK`; every `EnvironmentFile=` path is under `/etc/my_site/`. For each `mysite-exec*` unit: the
exact `User=`, `EnvironmentFile=` (no `-`), `Restart=`, `RestartSec=`, `MemoryMax=`, the full hardening set,
`SocketBindDeny=any`, `ExecStart` starting `/opt/my_site/api/.venv/bin/python -m api.execution.`, and
`EXEC_FEED_BASE_URL` matching `http://100.` or `.ts.net`; `exec.env` is named only by `mysite-exec.service`; the TCA unit
has `IPAddressDeny=any`. No tracked file matches `*.env` (`.gitignore` already lists `.env`) `[PLAN VERIFY]`. Planted violations (a `0.0.0.0` bind, `EnvironmentFile=-/etc/my_site/exec.env`, a missing
`MemoryMax=`, `Environment=HL_MAINNET_AGENT_KEY=x`, the word `funnel`) each fail red.

### a4. Topology: the PC publishes, the exec host pulls

New PC-side module `api/data/exec_feed.py` (imports `direction`, `confirmation_log`, `supervisor_store`,
`catalog_store`; never `api.execution`, never a key) and four routes in `api/routers/system.py`:

| Route | Body | Notes |
|---|---|---|
| `GET /api/system/exec/feed?part=fast` | `{schema, built_utc, health: read_health_snapshot(), supervisor_heartbeat_age_s, direction: direction.snapshot(), perp: confirmation_log.read() head, sha256}` | Pulled every 15 s. No lake read. |
| `GET /api/system/exec/feed?part=decision&t=…&ingest_cutoff=…` | fast part + lake rows `catalog_store.as_of(t, ingest_cutoff)`: per rule-set instrument the last 61 closed daily bars and 49 closed Hyperliquid 1 h bars, plus `data_day`s | Pulled at each decision time. `READ_ONLY` under M7 (new row in Step 1's "who opens what": `mysite-api` exec-feed route, `READ_ONLY`, bounded window) `[STEP-1 SYNC]`, same pattern as Step 2's catalog router. |
| `GET /api/system/exec/inbox` | pending files of the PC's `state/exec_inbox/` (`name`, base64 bytes, `sha256`) | Kill requests (Step 9 `request_kill`) and owner-signed commands (`owner_cli sign` on the PC). |
| `POST /api/system/exec/inbox/ack`, `POST /api/system/exec/heartbeat` | signed by the **exec host key** | See a5. |

- Exec side: `RemoteSnapshotProvider` in `inputs.py` implements Step 9's `SnapshotProvider` from the decision bundle;
  the whole bundle is stored as the decision's `inputs_blob`, so `replay` and `RecordedSnapshotProvider` are unchanged
  `[STEP-9 SYNC]`. `rv10`/`rv30` are computed on the exec host from the bundled bars (Step 9 F3).
- `api/execution/feed_client.py` is the **only** new network module (named exception to Step 9 boundary rule 2, like
  Step 10's `hl_info.py`): `httpx` with `trust_env=False`, `follow_redirects=False`, 5 s timeout; host taken from
  `EXEC_FEED_BASE_URL`, accepted only if it is in `100.64.0.0/10` or ends in `.ts.net`; the five paths above only; it
  never sends a key or a size.
- Health mapping: the fast part older than 60 s or unreachable ⇒ every required feed `unreachable` for F5 (risk-increasing
  blocked). Control-plane loss (no successful pull) `> 120 s` ⇒ Tier 1 `control-plane-unreachable`; `>
  limits.control_plane_max_outage` (default 6 h, allowed `[1 h, 24 h]`) ⇒ Tier 2. A feed the PC reports not `ok` for
  `> 300 s` ⇒ Tier 2 as in Step 9 (Y7). Kill switches, stops and reconciliation use venue data only and keep running.
- A decision whose bundle cannot be pulled is retried every 60 s for up to 2 h, then skipped with code
  `decision-skipped-feed-unreachable`.

### a5. Kill requests, signed commands and heartbeat over Tailscale

- Step 9's `request_kill` and `POST /api/system/exec/kill` are unchanged and still write to the **PC** inbox. The exec
  process polls `GET /api/system/exec/inbox` every 1 s and ingests each file with Step 9's atomic, idempotent rules
  (`UNIQUE inbox_request_id / inbox_sha256`; unsigned content accepted only for `action == "kill"`). It then posts a
  signed ack; `api/data/exec_link.py` verifies it and deletes the acked files. A lost ack only re-delivers a file that
  the `UNIQUE` keys reject. A local inbox `/var/lib/my_site/state/exec_inbox/` is also polled (owner fallback over
  Tailscale SSH when the PC is down); same rules.
- **Exec host key:** Ed25519, created by `owner_cli host-keygen` on the Linux host at `state/exec_host_key` (`0600`
  `mysite-exec`, unencrypted, signs heartbeats and acks only, never commands). Its public key is pinned on the PC at
  `state/exec_host_pubkey.pem`. `exec_link.py` loads only public keys (`load_pem_public_key`); a guard rejects
  `load_pem_private_key` there.
- **Heartbeat:** every 15 s the exec writes `state/hb/exec_heartbeat.json` locally and POSTs the same signed body to
  the PC: `{seq, ts_utc, state, mode, positions_open: bool, last_decision_digest, ledger_head_digest, watch_alive:
  bool}`; no sizes, leverage or levels (D-33). The PC writes it to its own `state/exec_heartbeat.json` (Step 9's `GET
  /api/system/exec` keeps its fields: state, mode, heartbeat age). `seq` must increase; a replay or bad signature is
  dropped and counted.
- Target: a PC kill request reaches `THROTTLED` / `LOCKED` on the exec host within 3 s p95 while the tailnet link is up.

### a6. Watchdog (`api/execution/watch.py`, `mysite-exec-watch.service`)

- Imports only stdlib, `api.execution.hl_info` (unsigned info), `api.data.telegram_notifier`, `api.data.cache`; never
  `keys`, `nautilus_trader`, `ledger` (guard).
- Every 10 s: heartbeat age from `state/hb/exec_heartbeat.json`; when age `> 90 s`, read the account's positions with
  unsigned `clearinghouseState` (weight 2). Positions open, or the venue unreachable, or the last heartbeat said
  `positions_open` ⇒ `urgent` Telegram `exec-heartbeat-stale` (bypasses quiet hours), repeated every 10 min while
  stale; `info` `exec-heartbeat-recovered` once fresh. Alert latency ≤ 100 s after the last heartbeat.
- It writes its own `state/hb/watch_heartbeat.json`; the exec reports `watch_alive` and `arm(live)` requires it fresh
  (`< 60 s`).
- PC backstop for host or network loss: `api/scripts/probe_api_health.py` (run by `watch-api.ps1`) gains an `exec`
  target: received-heartbeat age `> 90 s` with the last `positions_open = true` ⇒ urgent alert (latency ≤ 90 s + the
  probe interval).
- Windows `live` (Q2): the same `watch.py` runs as a scheduled task `deploy/register-exec-watch-task.ps1`.

## (b) Micro-live: `mode = live`, keys, capital ceilings, capital flows and rule-set hand-off

### b1. `arm(live)` `[STEP-9 SYNC]` `[STEP-10 SYNC]`

`mode` enum `{dry_run, testnet, shadow_paper, live}`; `live` becomes reachable. One process, one mode, one data root:
the live data root is never used by another mode. A signed `arm(mode = live, target = rule_version, gate_report =
{phase: 2, report_sha256, report_path})` is applied only if **all** hold, else `rejected` with the first failing code:

1. Phase 2 report at `state/exec_reports/` hashes to `report_sha256`; `phase == 2`, `status == "pass"` (not
   `pass-insufficient-slippage-sample`), window ≥ 42 days, and its `strategy_digest` equals the rule set's
   (`strategy_digest` = digest of the rule set minus `limits`, `capital_tranche`, `meta_label.enabled`); the digest is
   recorded in `control_events` (`phase2-*` codes).
2. Every sleeve has live-eligible provenance (b5) and `mu_source ≠ manual`.
3. Keys present, `signer ∉ {account_address, master}` (`master-key-detected`), both agents in `extraAgents` with
   `valid_until ≥ 3 days`; daily `info` alert when `< 14 days`, `urgent` when `< 3 days`.
4. Account is an isolated subaccount; venue leverage per instrument is isolated and `≤ tranche.max_leverage`
   (exec sends `updateLeverage` and verifies) `[PLAN VERIFY: account mode; a unified or portfolio-margin account ⇒
   account-mode-unsupported]`.
5. Equity `E` within `[tranche.min_equity, tranche.max_equity]` (`equity-above-ceiling` / `equity-below-floor`).
6. Preflight report (a1) from the last 24 h passes; watch heartbeat fresh; feed reachable; ledger verifies; Tier 3 probe
   recorded and `dms_policy` per Step 10 a5.
7. `host_class` allowed for the tranche (b3, Q2).

### b2. Mainnet keys (`keys.py`) `[STEP-10 SYNC]`

- Slots `HL_MAINNET_AGENT_KEY` (orders, cancels, leverage) and `HL_MAINNET_CONTROL_KEY` (only `scheduleCancel`
  set/clear). Both are agent (API) wallets approved by the owner from the master wallet in the Hyperliquid app; agents
  cannot withdraw. The master key never touches a my_site machine.
- `keys.MAINNET_ENABLED = True`, but `keys.load(MAINNET, token)` requires an `ArmLiveToken` that only
  `state_machine` mints after (b1) succeeds; without it it raises `MainnetDisabled`. At startup with `--mode live` the
  values are popped from `os.environ` into `Secret` objects; Nautilus clients are built only after the token exists,
  with Step 10's explicit-key or read-once hand-off (`HYPERLIQUID_PK`).
- Storage: Linux `0600 EnvironmentFile=` (a2). Windows: `deploy/set-hl-agent-key.ps1 -Mainnet` writes DPAPI blobs
  `hl-mainnet-agent.dat` / `hl-mainnet-control.dat`; `deploy/start-exec.ps1 -Mainnet` decrypts them into the exec child
  only. Startup in any non-`live` mode with an `HL_MAINNET_*` or `HYPERLIQUID_PK` variable set exits 4; `--mode live`
  with a testnet variable set exits 4.
- Names `HL_MAINNET_*` appear only in `keys.py`, the two deploy scripts, `deploy/README.md` and tests (text guard).

### b3. Capital tranches (hard-coded, `firewall.py` constants; `rules.py` validates)

| Tranche | Phase | Equity used `E_alloc = min(E, max_equity)` | Arm equity range | Hard gross notional cap | Max order notional | Max leverage (asset and gross) | Host |
|---|---|---|---|---|---|---|---|
| `P3` | 3 micro-live | ≤ $2,000 | $500–$2,000 | **$2,000** | $1,000 | 1.0× | linux (windows if Q2) |
| `P4a` | 4 | ≤ $5,000 | $500–$5,000 | $5,000 | $2,500 | 1.0× | linux |
| `P4b` | 4 | ≤ $12,500 | $500–$12,500 | $12,500 | $5,000 | 1.0× | linux |
| `P4c` | 4 | ≤ $25,000 | $500–$25,000 | $25,000 | $10,000 | 1.0× | linux |

- These are module constants, not rule-set values; a rule set names one `capital_tranche` and may only tighten its
  limits. Raising any value or adding a tranche is a code change through a reviewed PR (Q4).
- **F7 Capital hard cap (new firewall rule):** a risk-increasing intent is blocked `capital-hard-cap` if
  `gross_notional_after > cap` or `order_notional > max_order`; the active Cycle and Tier 1 caps apply on top (the
  tighter wins). If price moves push `gross_notional > 1.10 × cap`, the allocator emits a `reduce_only` trim to the cap
  (origin `breach`). Risk-reducing intents are exempt.
- **Phase 4 upgrade:** only through signed `approve_rule_set` (so only in `DISARMED` / `LOCKED`) naming the next
  tranche, one step at a time; a lower tranche is always allowed. Exec recomputes the gate from its own ledger (pure
  `scaling.py`) and also writes `scaling_report` for the owner; all must hold in the window since the current tranche's
  first arm: ≥ 30 UTC days, armed ≥ 95 % of them; ≥ 20 live fills; **zero incidents** (any Tier 2; any Tier 1 except a
  logged drill; any decay breach; `exec-heartbeat-stale`; `master-key-detected`; ledger verify failure;
  `capital-flow-unknown`; `flatten-not-converged`); the latest 30-day TCA report `status = pass` (slippage ratio median
  ≤ 2.0 and p90 ≤ 3.0, Step 10's definition); every decay monitor `ok`. Failure ⇒ `rejected` with the failing items.

### b4. Capital flows and flow-neutral kill baselines; ledger `2 → 3`

- Each 15 s tick: (1) `account_snapshot()` (perp `accountValue` of the subaccount, micro-USDC); (2)
  `userNonFundingLedgerUpdates(account, startTime = last_seen − 60 s, endTime ≥ snapshot time)` via `hl_info.py`;
  (3) append new `capital_flows` rows; (4) evaluate kill switches. Before any loss-based Tier 1/2 transition, the tick
  re-fetches (2) up to now and re-evaluates.
- Classification (relative to the subaccount `A`): `deposit` +; `withdraw` − (usdc + fee); `subAccountTransfer` and
  `internalTransfer` + if `destination == A`, − if the source is `A` (fee on the source side); `accountClassTransfer`
  + if `toPerp`, else −; `spotTransfer`, `spotGenesis`, `cStakingTransfer` neutral; `liquidation` is **not** a flow ⇒
  Tier 2 `venue-liquidation`; any other type ⇒ `capital-flow-unknown` (Tier 1 + urgent). Sign conventions are proved
  on recorded fixtures `[PLAN VERIFY]`.
- **NAV units:** `equity_marks` gains `units_micro` (and `flow_row_id NULL`). At first arm `units = E`. A flow `F`
  observed at equity `E` (after the flow) adds `ΔU = round_half_even(F · U / (E − F))`. NAV `= E / U`. Daily loss
  `= 1 − NAV_now / NAV_day_start`; drawdown `= 1 − NAV_now / max NAV` since reset or first arm. Comparisons are done by
  integer cross-multiplication, so they are exact and platform-independent. A pure flow leaves NAV unchanged, so it can
  neither trip nor mask. Step 9's thresholds (2 % / 4 % / 10 %), `day_roll` and restart rules are unchanged.
- If the ledger-update fetch fails, loss checks use `E_eval = min(E_now, E_eval_prev)` (gains are not trusted, so
  nothing is masked); a loss beyond a threshold with the fetch failing for 60 s still trips.
- **Ledger `user_version 2 → 3`** (sequential, idempotent; raise only `< 0` or `> 3`; Step 6 r2.2 pattern):
  `capital_flows(row_id, gseq, venue_hash, venue_time_ms, delta_type, direction ∈ {in, out, neutral}, usdc_micro
  (signed), fee_micro, raw_json, UNIQUE(venue_hash, delta_type, usdc_micro))`; `decay_state` (d); `equity_marks.units_micro`,
  `equity_marks.flow_row_id`; new `gateway_events` kinds `funding_payment` (from `userFunding`), `markout_sample`,
  `feed_unreachable`, `feed_recovered`, `ledger_snapshot`; new `kill_events` triggers `decay-cusum-lo`, `decay-cusum-hi`,
  `decay-sprt`, `control-plane-unreachable`, `venue-liquidation`, `capital-flow-unknown`; new `control_events` cmd
  values carried in existing columns. Enum sets are validated in `ledger.py`; if Step 9's PLAN chose SQL `CHECK`
  constraints, the migration uses Step 10's rebuild pattern `[STEP-9 SYNC]`.
- At each `day_roll`, after the decay rows, the exec writes `state/exec_reports/snapshots/exec_ledger-<utc_day>.sqlite3`
  with the SQLite backup API (write-once, Step 1 N5), recorded as a `ledger_snapshot` row with its SHA-256.

### b5. Step 8 dossier → signed `approve_rule_set` (manual, never automatic)

1. On the PC the owner runs `python -m api.scripts.research_worker export-sleeve --dossier <id>` `[STEP-8 SYNC]`: it
   refuses unless revision 2 carries an `approved_for_paper` decision and `verify()` passes; it writes
   `sleeve_proposal-<dossier_id>.json` (exclusive create) with `dossier_id`, revision, `file_sha256`, the decision row
   digest, `candidate_hash`, the Step 6 `validation_report` id and digest, and the decay reference `θ0` (d). It
   imports nothing from `api.execution` and names no `exec_ledger` (Step 8 S8-G7 holds).
2. The owner copies the file to the exec data root's `state/exec_reports/`, then `owner_cli compose-rule-set` reads
   it as plain JSON and builds the sleeve entry; `owner_cli sign approve_rule_set` signs a command whose rule set
   carries `provenance = {dossier_id, dossier_digest, decision_digest, validation_report_digest,
   sleeve_proposal_sha256}` per sleeve.
3. Exec checks the file hash against `sleeve_proposal_sha256`. A dossier sleeve is live-eligible only after a Phase 2
   report with the same `strategy_digest` (b1). Nothing on the exec host reads research files on its own; the PC never
   pushes a rule set.

## (c) Live TCA (`api/execution/tca.py`)

- Runs as `mysite-exec-tca.service` (no network) over the day's **ledger snapshot** (opened read-only and immutable
  through `ledger.open_snapshot()`); never opens the live ledger, never writes the ledger, rule sets, Step 5 code or the
  lake. Output per UTC day: `state/exec_reports/tca/tca-<day>-v1.json` (canonical JSON) and
  `tca-fills-<day>-v1.parquet` (one row per fill), exclusive create, plus a manifest with both SHA-256s. Header:
  `tca_version`, `ledger_snapshot_sha256`, `ledger_head_gseq`, `step5_constants_digest`. Same snapshot ⇒
  byte-identical JSON. Reports are files on the exec host; no route serves them (D-33).
- Per intent (parent), with side `s = +1` buy / `−1` sell, decision mid `m_d` (from the decision's recorded book),
  submit mid `m_s`, fill VWAP `p̄`, filled qty `q_f`, intended qty `q`, mid at cancel `m_c`:
  - delay `= s · (m_s − m_d) / m_d`; execution `= s · (p̄ − m_s) / m_d`; slippage vs decision `= s · (p̄ − m_d) / m_d`;
  - fees `= Σ fee / (q_f · p̄)`; opportunity `= s · (m_c − m_d) · (q − q_f)` in USDC;
  - implementation shortfall `IS_usd = s · (p̄ − m_d) · q_f + Σ fee + opportunity`; `IS_bps = 10⁴ · IS_usd / (q · m_d)`.
- Slippage vs Step 5: per fill `model_bps = σ_d / 2` (`hl_impact_spread` of the latest closed day, Step 5 d1);
  `ratio = realised_bps / model_bps` (realised = slippage vs decision) with Step 10's rule (a fill with `realised_bps ≤ max(2, model_bps)` counts as
  `≤ 1`); split maker / taker by `crossed`.
- ALO fill rate (patient intents): filled qty / intended qty, and counts of full, partial and unfilled-cancelled;
  `not-applicable-dms` while `dms_policy` downgrades every patient intent (W3).
- Adverse selection: for each maker fill, markouts at `h ∈ {5 m, 1 h}`: `s · (m_{t+h} − p) / p` in bps (positive =
  favourable). The exec records `markout_sample` mids at fill + 5 m and fill + 1 h; a sample further than ±30 s (5 m)
  or ±120 s (1 h) from target ⇒ `markout-missing`.
- Funding drag: `funding_payment` rows attributed to sleeves pro rata to their position at the funding hour, in bps
  per day of gross notional, next to Step 5's model funding for the same hours.
- Rolling 30-day block: notional-weighted mean, median and p90 of `IS_bps` by instrument, sleeve, urgency and maker /
  taker; status `pass` / `fail` / `insufficient` (< 20 fills) on the slippage ratio gate (b3). `calibration_suggestion`:
  the slippage multiplier `m` that would match the 30-day median, shown for the owner only (Y2).

## (d) Alpha-decay monitors (`api/execution/decay.py`) and the meta-labeling boundary

- **Observation** per sleeve `s` and closed UTC day `t`: `x_t = PnL_{s,t} / Σ_i (|N_{s,i}| · σ̂_i / √365)` where
  `PnL` is the sleeve's attributed price, fee and funding PnL for the day and `N` its start-of-day notional; `σ̂` is
  Step 9's `max(rv10, rv30)` at the last decision. Denominator `< $1` ⇒ `skip_flat`; missing input ⇒ `skip_missing`.
  `x_t` is clipped to `[−5, 5]`. Under the validated edge `E[x] ≈ θ0`, variance ≈ 1.
- **Reference** (in the signed rule set, from the sleeve proposal or Step 6 report): `θ0 = min(CPCV median path daily
  Sharpe, walk-forward daily Sharpe)` of the validated trial; `θ0 ≤ 0` ⇒ monitor `not-applicable` (the sleeve is flat
  under Step 9's `μ̃ = 0` anyway).
- **Two-sided Page CUSUM** (reflecting at 0; Page-Hinkley form), `k = θ0 / 2`: `L_t = max(0, L_{t−1} + θ0 − x_t − k)`
  (decay), `U_t = max(0, U_{t−1} + x_t − θ0 − k)` (excess, a sizing or data error). Breach when `> h`. `h` is solved by
  `owner_cli` with the Siegmund approximation for in-control ARL `decay.arl0_days` (default 3,650, allowed `[1,095,
  7,300]`), stored in the rule set as a decimal string; exec re-solves and rejects the rule set if `|Δh| > 1e−6`.
- **Wald SPRT**, `H0: θ = θ0` vs `H1: θ = 0`, unit variance: `λ_t = −θ0 · x_t + θ0² / 2`, `Λ_t = Λ_{t−1} + λ_t`;
  `Λ ≥ ln((1 − β) / α)` ⇒ breach; `Λ ≤ ln(β / (1 − α))` ⇒ accept H0 and restart (`Λ = 0`, new cycle); `α = 0.01`,
  `β = 0.10`.
- **Persistence:** at each `day_roll`, one `decay_state(row_id, gseq, sleeve_id, utc_day, x, L, U, Λ, sprt_cycle,
  verdict ∈ {ok, breach_lo, breach_hi, breach_sprt, skip_flat, skip_missing, not_applicable, reset}, ref_digest,
  params_digest, UNIQUE(sleeve_id, utc_day))` row per sleeve, chained. State on restart = the last row; a day already
  recorded is never recomputed; a missed day is computed from the ledger in order, so restarts give identical rows.
- **`DriftSignal.active()`** returns true while any sleeve's latest verdict is a breach not followed by a `reset` row.
  A breach appends a Tier 1 `kill_events` row (`decay-cusum-lo` / `-hi` / `decay-sprt`) and sends an `urgent` alert.
  It clears only by signed `reset(target = that kill_events digest)`, which appends `verdict = reset` (state zeroed)
  for that sleeve. Diagnostic: if the sample SD of `x` over ≥ 60 observations is outside `[0.67, 1.5]`, an `info`
  `decay-scale-mismatch` alert is sent (no trigger).
- **Meta-labeling boundary** (`api/execution/meta_label.py`): `MetaLabelGate.multiplier(features) -> float in [0, 1]`;
  default `NullMetaLabel` returns `1.0`. Enabled only by a rule-set block `meta_label = {enabled, model_digest, form ∈
  {depth2_tree, logistic_l2}, coefficients, features}` and only if the verified ledgers (`live` or `shadow_paper`,
  never `testnet`) hold ≥ 100 closed trades (`meta-label-insufficient-history` otherwise). Features are causal (as of
  the decision bundle). `m` is computed outside the allocator (logistic needs `exp`), rounded to 1e−6, recorded as an
  input, and applied as `A_{s,i} ← m · A_{s,i}` after sizing step 2: it can only reduce size, never increase or flip
  it. Training is a deferred research job fed by an owner-run export of closed trades; not built in Step 11.

## (e) D-42 governance sync, files, non-goals and the Hard Exit Gate

### D-42 sync note (resolves every D-42 `[ROADMAP CHECK]`)

| D-42 item / tag | Resolution in Steps 9–11 |
|---|---|
| Venues | Hyperliquid perps only, BTC and ETH (Step 9 rule set). HIP-3, spot and other venues need a new decision. |
| Wallets | One isolated subaccount; two agent wallets per environment (trading, control); master key never on a my_site machine (b2, Y5). |
| Sleeves | `htf` / `mtf` / `ltf` per Step 9, long-only (`allow_short = false`, D-33); live sleeves need Step 6 `clears` or Step 8 `approved_for_paper` provenance (b5). |
| Limits | Step 9 firewall F1–F6 + F7 and the hard tranche table (b3); kill switches 2 % / 4 % / 10 % on NAV units (b4). |
| Rollout phases | Phase 1 testnet, Phase 2 shadow (Step 10), Phase 3 micro-live, Phase 4 tranches (Step 11) (Y1). |
| Open question 1, package location | `api/execution/` (Step 9 X1). |
| Open question 1, paid host | Owner decision Q1; the spec is host-agnostic. |
| Host option (item 4) | Add: "The host runs only the `mysite-exec*` units, binds no IP socket, and reaches only Hyperliquid, Telegram and the PC's tailnet address." |
| Guards "new at that step" | a3 systemd guard (no `0.0.0.0`, no exposure words), Step 9 boundary guard + Step 11 rules, `exec_ledger` opener unchanged in `SQLITE_CONNECT_ALLOWLIST`. |
| D-33 | Unchanged: no route or page shows size, leverage or levels; Step 11 adds no page. |
| D-1, D-28, D-36, D-37 | Unchanged: Tailscale-only; branch + PR; nothing runs on GitHub; nothing runs from the live checkout. |

### Touched (Step 11)

- New: `api/execution/{feed_client, capital, scaling, tca, decay, meta_label, watch}.py`;
  `api/data/{exec_feed, exec_link}.py`; `api/scripts/exec_host_preflight.py`;
  `deploy/systemd/{mysite-exec.service, mysite-exec-watch.service, mysite-exec-tca.service, mysite-exec-tca.timer}`;
  `deploy/register-exec-watch-task.ps1` (only if Q2 allows Windows live);
  `api/tests/deploy/test_systemd_units_guard.py`; tests under `api/tests/execution/` (`test_capital_flows`,
  `test_tranches`, `test_arm_live`, `test_tca_golden`, `test_decay`, `test_meta_label`, `test_watch`, `test_feed_link`,
  `test_ledger_v3`).
- Edited `[STEP-9 SYNC]` / `[STEP-10 SYNC]`: `api/execution/{keys, state_machine, commands, ledger, firewall, rules,
  killswitch, inputs, allocator, main, hl_info, host_nautilus, gateway_nautilus, owner_cli}.py`;
  `api/tests/tooling_guards/test_execution_boundary.py` (named exceptions `feed_client.py`, `watch.py` imports; no
  `bind` / `listen` / `start_server` / `http.server` / `uvicorn` in `api/execution/`); `api/routers/system.py` (four
  routes, a4); `api/scripts/probe_api_health.py` (exec target); `api/scripts/research_worker.py` (`export-sleeve`,
  `[STEP-8 SYNC]`); `deploy/set-hl-agent-key.ps1` and `deploy/start-exec.ps1` (`-Mainnet`); `deploy/README.md` (Linux
  exec host section, ACL, hard-stop exception text after D-42 approval `[PLAN VERIFY: test_readme_pins_required_operator_facts]`).

### Strictly untouched

`deploy/systemd/mysite-{api,web,collector}.service`, `api/tests/deploy/test_deploy_config_shape.py`,
`test_cloud_guard.py`, `test_resource_host_guard.py`, `api/data/perp/`, `catalog_store.py`, `experiments_queue.py`,
`telegram_notifier.py`, `direction*.py`, `confirmation_log.py`, `api/analytics/backtest/` (Step 5 constants), the
lake, `web/`, `process/context/decisions.md` and `north-star.md` (D-42 is recorded at UPDATE PROCESS after owner
approval).

### Non-goals

Leverage above 1.0×, shorts (D-33), per-sleeve subaccounts, per-sleeve automatic down-weighting, nightly live-vs-backtest
replay parity (§7.1), meta-label training, any automatic Step 5 recalibration, a TCA or exec page, any page showing size,
leverage or levels, HIP-3 / spot / other venues, cloud object storage, a public endpoint of any kind.

### Hard Exit Gate (all must pass)

| Gate | Test | Pass condition |
|---|---|---|
| L1 systemd static guards | `test_systemd_units_guard.py` | All a3 assertions pass on the four new and three existing units; each planted violation fails red. |
| L2 Flow invariance | `test_capital_flows.py` (golden + property, 5,000 random paths) | Golden: E 1,000 → loss 15 (1.5 %) → withdraw 500 ⇒ daily loss stays 1.5 %, no trip; loss 30 (3 %, Tier 1) → deposit 1,000 ⇒ loss stays 3 %, Tier 1 stays; deposit 1,000 at zero PnL ⇒ 0 %. Property: inserting any pure flow into any path changes no kill decision; `liquidation` ⇒ Tier 2; unknown delta ⇒ Tier 1; fixtures of every W1 delta type classify as specified. |
| L3 Phase 3 hard cap | `test_tranches.py`, `test_firewall.py` | Under `P3` a risk-increasing intent taking gross notional to $2,000.01 is blocked `capital-hard-cap`; an order of $1,000.01 is blocked; $2,000.00 passes; equity $5,000 sizes on `E_alloc = 2,000`; `arm(live)` with equity $2,500 or $400 is rejected; a rule set with `capital_tranche = P4a` is rejected without the scaling gate, and with each single incident type in the window; a price move to 1.11 × cap emits one `reduce_only` trim; reducing intents always pass. |
| L4 Decay → Tier 1 | `test_decay.py` | With `θ0 = 1.5 / √365`, `arl0 = 3,650` (`h = 33.2873 ± 1e−4`): constant `x = −0.5` breaches CUSUM-lo on day 62 and SPRT on day 107; constant `x = +1.0` breaches CUSUM-hi on day 38; each breach appends one Tier 1 row and one `urgent` alert, `DriftSignal.active()` is true until a signed `reset`; a restart at any day yields byte-identical `decay_state` rows; 200 seeded `N(θ0, 1)` paths of 365 days give a CUSUM-lo false-alarm share within the Siegmund prediction ± 5 points. |
| L5 TCA golden math | `test_tca_golden.py` | Buy 0.03 BTC, `m_d = 100,000`, `m_s = 100,010`, fills 0.01 @ 100,030 and 0.01 @ 100,050 (taker, fee 4.5 bps), 0.01 cancelled at `m_c = 100,100`: delay 1.0 bps, execution 3.0 bps, slippage vs decision 4.0 bps, fees 4.5 bps = fees $0.90036, opportunity $1.00, `IS_usd = 2.70036`, `IS_bps = 9.0012`; with `σ_d = 6` bps the ratio is 1.333; a maker sell at 100,050 with 5 m mid 100,020 has markout +2.9985 bps; a long 0.02 BTC at funding 0.0000125/h for 24 h costs 3.0 bps/day; same snapshot ⇒ byte-identical JSON; the TCA process has no network and no write outside `exec_reports/tca/`. |
| L6 Key and network boundaries | `test_keys.py`, `test_execution_boundary.py`, `test_feed_link.py`, log scan | `keys.load(MAINNET)` without `ArmLiveToken` raises; testnet/mainnet cross-mode variables exit 4; `HL_MAINNET_*` names only where (b2) allows; planted key strings in logs, alerts, heartbeats, TCA and ledger come out redacted; `feed_client` refuses a non-tailnet host, redirects and other paths; `exec_link` rejects a forged or replayed heartbeat or ack; no `bind` / `listen` in `api/execution/` (AST) and a Linux CI dry run shows no LISTEN socket owned by the exec PID (`/proc/net/tcp*`); with `socket.socket` patched, only `feed_client`, `hl_info` and `TelegramBotApi` connect. |
| L7 `arm(live)` | `test_arm_live.py` | Rejected with each single (b1) condition missing (wrong SHA, `phase ≠ 2`, `pass-insufficient-slippage-sample`, window 41 days, `strategy_digest` mismatch, `manual` sleeve, master key, agent expiring in 2 days, non-isolated leverage, stale watch, failed preflight, Windows host for a `P4*` tranche); applied when all hold, and the Phase 2 digest is in `control_events`. |
| L8 Ledger `2 → 3` | `test_ledger_v3.py` | Sequential and idempotent from 1 and 2; raise on `> 3`; new tables append-only and chained; a v2 ledger verifies before and after. |
| L9 Watchdog | `test_watch.py` (fake clock and transport) | Heartbeat age 91 s with an open position ⇒ one `urgent` `exec-heartbeat-stale` within 10 s, repeated at 10 min; age 91 s and flat with a fresh venue read ⇒ no alert; venue unreachable ⇒ alert; recovery ⇒ one `info`. PC probe raises the same alert from a stale received heartbeat. |
| L10 Remote topology | `test_feed_link.py`, `test_scenarios.py` | A PC kill request reaches `THROTTLED` within 3 s with the 1 s poll; a lost ack re-delivers without re-applying; PC unreachable 121 s ⇒ Tier 1, 6 h ⇒ Tier 2, while a reported-stale required feed for 301 s ⇒ Tier 2; decision bundles replay to identical `outputs_sha256`. |
| L11 Meta-label boundary | `test_meta_label.py` | Default multiplier 1.0 and decisions unchanged; enabled with 99 trades ⇒ rule set rejected; with any model output `m ∈ [0, 1]` sizes never grow and signs never change (property, 10,000 cases); a non-causal feature name is rejected. |
| L12 Guards | full `api/tests/tooling_guards/`, `api/tests/deploy/`, web tests | All green with only the diffs under Touched; `test_cloud_guard.py`, `test_resource_host_guard.py`, `test_deploy_config_shape.py` unchanged and green. |
| L13 Host preflight (owner, manual) | `exec_host_preflight.py` on the Linux host | Exit 0 before the first `arm(live)`. |

## Owner questions

| # | Question | Default until decided |
|---|---|---|
| Q1 | Exec host: home Linux mini-PC (UPS, no new spend) or a rented Tailscale-only VPS (spend, D-42 open question)? | Home mini-PC; a VPS needs your spend approval and the same unit contract with all inbound blocked. |
| Q2 | Allow `live` on the Windows PC (DPAPI `-Mainnet`) as a Phase 3 fallback? | Allowed for `P3` only; every `P4*` tranche requires Linux. |
| Q3 | PC (control plane) outage policy. | Tier 1 at 120 s, Tier 2 at 6 h; positions keep stops and local kill switches meanwhile. |
| Q4 | Tranche ladder `P3` $2k → `P4a` $5k → `P4b` $12.5k → `P4c` $25k, 1.0× throughout, ≥ 30 days each. | As tabled; higher values only by code PR. |
| Q5 | Decay monitors detect slow decay in hundreds of days at daily frequency (W6). Keep `arl0 = 3,650` days (≈ 10 % false Tier 1 per monitor per year)? | 3,650; a shorter ARL raises false Tier 1s. |

## Sources checked (09-12-26)

`main` `96121ac`: `deploy/systemd/mysite-{api,web,collector}.service`, `deploy/README.md` (hard stops, Linux section),
`deploy/watch-api.ps1`, `deploy/start-api.ps1`, `api/tests/deploy/test_deploy_config_shape.py`,
`api/tests/tooling_guards/{test_cloud_guard,test_resource_host_guard}.py`, `api/data/supervisor_store.py`; governance r3
(D-42), Step 1 r5 (who-opens-what, M7, N1–N6), Step 5 r3 (d1), Step 6 r2.2 (`1776745`), Step 8 (`approved_for_paper`),
Step 9 r2 (`e6b69cb`), Step 10 r2 (`ae95f90`); roadmap §1.3, §1.5, §6.3, §7. External:
[Hyperliquid userNonFundingLedgerUpdates (Chainstack reference)](https://docs.chainstack.com/reference/hyperliquid-info-user-non-funding-ledger-updates),
[Hyperliquid userFillsByTime (Chainstack reference)](https://docs.chainstack.com/reference/hyperliquid-info-user-fills-by-time),
[Hyperliquid userFunding (Chainstack reference)](https://docs.chainstack.com/reference/hyperliquid-info-user-funding);
Step 10's Hyperliquid and NautilusTrader sources; W6 computed in a local script (Siegmund approximation, bisection).
