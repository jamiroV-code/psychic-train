---
name: research:ops-linux-laptop-server-spec
description: "Ops SPEC: move the justowling production stack from the owner's Windows PC to a 24/7 headless Debian 13 business laptop on mains power (battery capped at 45-55 % as a built-in DC UPS), reachable only over Tailscale. Covers the host role and topology against D-42 and Step 11, hardware requirements and purchase acceptance tests, the OS and power baseline, the systemd unit set with cgroup v2 slices (prod-core, research-batch, exec-isolated), per-service 0600 secrets, the nftables + Tailscale boundary, Linux ports of sync-main and watch-api, storage and backups, the zero-data-loss Windows-to-Linux cutover with a 48 h rollback, the [STEP-n SYNC] and [SYNCED 22-12-26] amendments, and the hard exit gate."
keywords: linux, laptop, server, 24/7, headless, debian 13, trixie, ubuntu 24.04, systemd, cgroup v2, slice, memorymax, tlp, charge threshold, battery, dc ups, power-watch, ac power on, ac recovery, rj45, nvme, tbw, ext4, noatime, tailscale, nftables, magicdns, environmentfile 0600, systemd-creds, unattended-upgrades, chrony, sync-main, watch-api, live checkout, d-37, d-42, step 11, exec host, host_role, migration, cutover, sqlite backup, sha256 manifest, rollback
date: 10-12-26
revision: r2.2 (14-12-26, adds section (j) external heartbeat); previously r2.1 (10-12-26) — owner review r2 (1 CRITICAL, 1 HIGH, 1 MEDIUM) patched on top of r2; see "Review log"
status: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26; spikes run on the real laptop). No PLAN, no code. Q1 = B (one Linux laptop runs P3 and P4* co-hosted with same-box isolation, amending D-42 and Step 11, 14-12-26); Q2–Q6 decided 10/14-12-26.
---

# Ops: 24/7 Linux laptop server for the site and the quant platform

**STATUS: VALIDATED-DRAFT (SYNCED to main 40987387, 22-12-26; spikes run on the real laptop)** — owner reviews r1 and r2 PASS WITH PATCHES; all 12 patches applied (r2, r2.1); Q1–Q5 decided. Spec only: requirements, contracts and acceptance
gates; no implementation plan, no production code. Tags: `[STEP-n SYNC]` an amendment to an earlier quant spec that
must land with or before the step that needs it; Narrative and Pair Trading rows are synced to main 40987387 (22-12-26); `[SPIKE]` a fact the PLAN must prove on the
real laptop or pinned versions before code; `[PLAN VERIFY]` re-check on `main` at PLAN; `[OWNER]` an owner action or
purchase that no agent performs; the former INNOVATE choices were settled 22-12-26.

## Summary

The site (API with the FreshnessSupervisor, web, pair collector, narrative bot, attention refresh, watchdog, sync)
runs today as Windows Task Scheduler tasks on the owner's desktop PC, which "does not have to be always on"
(`deploy/README.md`). This spec moves all of it to **one dedicated x86_64 business laptop running headless Debian 13,
always on mains power, wired Ethernet, Tailscale-only**, and makes that laptop the host that the quant specs call
"the PC" for Steps 1–10 (lake, research worker, exec testnet and shadow). The Windows PC becomes a development
workstation only.

What it fixes: NTFS sharing violations around `os.replace` and lock files, Windows Update reboots, a PC that sleeps or
logs off, DPAPI secrets bound to one Windows user, and a second machine to buy later for Step 11. What it keeps: every
`deploy/README.md` hard stop (no Funnel, no port forwarding, no `0.0.0.0`, no cloud or paid hosting), D-1, D-28, D-36,
the one-writer rules of Step 1, and the exec isolation of D-42.

(a) Host role and topology. (b) Hardware requirements and acceptance tests. (c) OS, power and filesystem baseline.
(d) Systemd units, slices and the two Linux ports (`sync-main`, `watch-api`). (e) Secrets. (f) Network boundary,
time and updates. (g) Storage, backups and the DC-UPS power watch. (h) Zero-data-loss cutover and rollback.
(i) Governance and sync amendments, files, non-goals, the Hard Exit Gate and open questions.

## Source hierarchy and conflicts resolved

Order used: (1) `main` `bf6ac2f` (10-12-26); (2) `decisions.md`, `north-star.md`, `architecture.md`,
`deploy/README.md`, `api/tests/tooling_guards/`, `api/tests/deploy/`; (3) governance r3 (`governance-d39-d42-draft.md`,
`claude/quant-step1-specs` `8f3e8e0`), Step 1 r5, Step 9 r2, Step 10 r2 (`ae95f90`), Step 11 r2.1 (`b755217`);
(4) the owner-supplied research "Justowling 24/7 Laptop Server Plan" (translated, 10-12-26). Where the research
disagrees with a higher source, the higher source wins and the row below says so.

| # | Research says | Higher source / verified fact says | Used |
|---|---|---|---|
| K1 | One laptop runs production **and** Steps 9–11 including `mysite-exec` live, isolated by `exec-isolated.slice`. | The first draft of D-42 item 4 and of Step 11 a1: the live exec host "runs only the `mysite-exec*` units"; default host a home mini-PC on UPS. Step 11 Q2 allows a co-hosted host for `P3` only; `P4*` needed a dedicated box under Q1 = A. | **Owner Q1 = B (14-12-26, supersedes 10-12-26 A):** one Linux laptop (`justowling`) runs Steps 1–11 including **`P3` and `P4*` live**, isolated by `exec-isolated.slice`, separate `/var/lib/my_site_exec*` roots, and Healthchecks.io off-host alerting (Q6), amending D-42 and Step 11 `[STEP-11 SYNC]`. |
| K2 | Inventory: api, web, watch-api, pair-collector + archive, narrative-bot, attention-refresh, collector, sync-main. | `main`: also `mysite-collector-doctor` (daily, offline) and the Windows Firewall rule `mysite-collector-browser-block`; `mysite-htf-refresh`, `mysite-perp-collector`, `mysite-route-feeder` were **retired** into the supervisor at the RFC-005 cutover (06-12-26) and must not come back as units. | Full inventory in a2 from `register-*.ps1`, `current-state.md` and the live task list (h1 reads it from the PC, never from docs). |
| K3 | `mysite-sync-main.timer` runs `git pull --ff-only`. | `scripts/pc-sync/sync-main.ps1` also stages a web build under a lock, swaps and smoke-checks it with rollback, runs `uv sync --frozen --group xreader` only when the lock changed, restarts only after success, keeps per-step progress files, backs off 15 m / 1 h / 4 h / daily and alerts once a day; `test_live_checkout_safeguards_shape.py` pins all of it. D-28 and D-37 name the script and the Windows path. | A Linux port with the **same contract** (d5) and its own guard; D-28 / D-37 amended to name both (i1). A bare `git pull` timer is rejected. |
| K4 | `mysite-api.service` gets `WatchdogSec=`. | `WatchdogSec=` kills a service that never calls `sd_notify(WATCHDOG=1)`; uvicorn and `api.main` do not. | No `WatchdogSec=`. Liveness stays `probe_api_health.py` + a timer (d6), as on Windows. |
| K5 | `mysite-lake-compact.timer` runs DuckLake compaction at 03:15. | Step 1: compaction is a FreshnessSupervisor job inside `mysite-api` that takes the **in-process** lake gate (M7) and waits for `READ_ONLY` readers; a second process cannot take that gate. | No separate compaction unit. The supervisor job may get an ECO-window schedule `[STEP-1 SYNC, optional]`. |
| K6 | Research worker `TempDirectory=/var/lib/my_site/tmp`, `MemoryHigh=12G`. | `TempDirectory=` is not a systemd directive. Step 1: DuckDB `temp_directory = lake/tmp/research-worker/`, `memory_limit = '2GB'`, `threads = cpu_count − 2`. | Step 1 settings; the unit sets `Environment=TMPDIR=` to a path under the data root and a `MemoryMax=` sized from the Step 1 soak `[SPIKE]` (d3). |
| K7 | Secrets via `systemd-creds --with-key=host+tpm2` "even stronger". | Step 11 a2/a3 (validated): `EnvironmentFile=/etc/my_site/exec.env`, `root:root 0600`, pinned by the CI guard; code reads environment variables. TPM-bound credentials are lost with a mainboard swap. | `0600 EnvironmentFile=` per service is the contract. `systemd-creds` is a non-goal for r1 (e3). |
| K8 | `mysite-exec.service MemoryMax=4G`. | Step 11 a2: `MemoryMax=1G`, `[SPIKE: max(1 GiB, 2 × p99 RSS of the Phase 2 shadow)]`. | Step 11 value. |
| K9 | OpenSSH on `tailscale0:22` with keys only. | Step 11 a1: owner access to the exec host is Tailscale SSH only. | Tailscale SSH on this host too; no `sshd` listener (f2). Local console + HDMI is the break-glass path. |
| K10 | Exec feed between "API" and "exec" is a Tailscale HTTP pull. | Step 11 a4: `feed_client.py` accepts only `100.64.0.0/10` or `*.ts.net`. On a shared host the exec pulls from the laptop's own tailnet address. | Allowed unchanged; the self-pull path is a `[SPIKE]` (loopback routing of the own 100.x address under the nftables table, f3). |
| K11 | Ubuntu 26.04 mounts `/tmp` as a RAM `tmpfs`. | Not stated in Canonical's 26.04 release notes (checked 10-12-26). | Unverified; irrelevant on Debian 13. Every DuckDB/Polars temp path is explicit anyway (d3). |
| K12 | Groq key belongs to the narrative env. | `deploy/_common.ps1` loads an **optional** `groq_api_key` for the narrative bot; D-41 (approved 21-12-26) gives discovery its own Groq budget through `llm_client.py`. | Narrative env may hold an optional Groq key `[SYNCED 22-12-26]`; the discovery CLI gets a separate env file `[STEP-8 SYNC]` (e1). |
| K13 | Existing units are ready to copy. | `deploy/systemd/mysite-{api,web,collector}.service` have **no `User=`** (they would run as root), use `uv run` (writes caches), bind `100.x.y.z` with no wait for the Tailscale address, and the web unit has no writable `.next/cache`. | The three units are hardened in place (d4) `[STEP-11 SYNC: Y9 and "strictly untouched" lifted for this spec]`; `test_deploy_config_shape.py`'s existing assertions stay true. |
| K14 | Several POSIX defaults "just work". | `refresh_htf.py` and `supervisor_store.migrate_legacy_etf_budget()` resolve the ETF budget ledger under `LOCALAPPDATA` or **`~/.local/share/my_site/htf-budget`**; with `ProtectHome=yes` and a system user that path is wrong or unreadable, and the README says never reset that ledger. | No store may resolve under `$HOME` on the server: a new guard and an explicit data-root path for the budget ledger (g1, i3). |
| K16 | Every service writes under one `SCREENER_DATA_ROOT`; co-hosted exec shares it. | Step 11 a2 gives `mysite-exec` `ReadWritePaths=/var/lib/my_site/state` and a local `state/exec_inbox/`, while the API keeps its own `state/exec_inbox/` and `state/exec_heartbeat.json` there: on one host the paths collide and exec could write prod databases. | Separate roots `/var/lib/my_site_exec` and `/var/lib/my_site_exec_paper`; exec talks to the API only over HTTP (c4) `[STEP-10/11 SYNC]`. |
| K17 | One `mysite` user for every prod service, polkit rights for it. | Polkit authorises by UID; whatever `mysite` may do, a compromised API, web or bot process may do. | Separate users for unit control (`mysite-power`, `mysite-deploy`, `mysite-watch`) and the d8 table; `mysite` may control nothing. |
| K18 | Wired gigabit to "the router"; A4 expects ≥ 900 Mbit/s. | The owner's router is a Teltonika RUT241: LTE Cat 4 uplink, **2 × 10/100 Mbit/s** RJ45 (1 WAN, 1 LAN), 9–30 VDC on a 4-pin socket, < 6.5 W max (Teltonika datasheet). | b5 network section; A4 rewritten for a 100 Mbit/s link. |
| K15 | Cost numbers (kWh tariffs, TCO, Hetzner prices, idle watts). | The research cites an unrecoverable source (`unknown_url`) for its own model and dates several prices to late 2026. | Kept as **estimates** in b4 only; the acceptance gate measures watts at the wall instead (b3). Hetzner is out of scope anyway (`deploy/README.md` hard stop, D-1). |

## Facts verified for this spec (10-12-26)

| # | Fact (source) | Consequence |
|---|---|---|
| V1 | TLP battery care (linrunner.de, TLP 1.11 docs): **ThinkPad** `thinkpad_acpi`, start 0..99 / stop 1..100. **Dell** `dell_laptop` in kernels ≥ 6.12, TLP ≥ 1.8, start 50..95 / stop 55..100 with start ≤ stop − 5; switches charge type to Custom; a BIOS Admin password must be removed while writing thresholds. **HP**: not supported by TLP. **Framework**: `cros_charge-control`, recent EC firmware broke it (TLP issue #814). | Only ThinkPad and Dell meet R5 (b1). Dell floor is 50/55, ThinkPad can do 45/50. |
| V2 | Debian 13 "trixie" released 09-08-2025 with Linux 6.12 LTS and systemd 257 (debian.org release notice). | Meets V1's Dell kernel floor and Step 11 W5's `SocketBindDeny=` (systemd ≥ 249). |
| V3 | Ubuntu 26.04 LTS ships Linux 7.0 and systemd 259 (Canonical release notes). | Fallback only (c1). |
| V4 | `tailscaled` picks iptables by default, nftables when forced or by `auto` heuristic (`TS_DEBUG_FIREWALL_MODE`, Tailscale docs). | The host firewall lives in its own nftables table and never flushes the whole ruleset (f3). |
| V5 | `cache.py`: data root order is `SCREENER_DATA_ROOT`, then `%LOCALAPPDATA%\my_site\data` on Windows, `/var/lib/my_site` on POSIX when writable, else `~/.local/share/my_site/data`; `_validate_external_root()` refuses symlinks, junctions and the checkout. | Units set `SCREENER_DATA_ROOT=/var/lib/my_site` explicitly; the data root is a real directory, never a symlink (g1). |
| V6 | `direction_store.database_path()` and `htf_store.private_root()` follow `SCREENER_DATA_ROOT` when it is set (`<root>/direction/history.sqlite3`, `<root>/htf`); `SCREENER_DIRECTION_DB_PATH` / `SCREENER_HTF_ROOT` override. | Linux keeps the overrides unset and lets both follow the data root; the cutover maps the Windows files there (h4). |
| V7 | `current-state.md`: one Windows-only test failure from `bash` missing on PATH (`test_trends_step_propagates_the_fetcher_exit_code`); CI already runs on `ubuntu-latest`. | That test is expected green on the laptop (gate X9). |
| V9 | `test_deploy_config_shape.py` (read 10-12-26): the systemd test asserts substrings only (`api.main:app`, `next start`, `api.data.attention_collector`, the `SCREENER_DATA_ROOT` and `EnvironmentFile=-/etc/my_site/` lines, no `0.0.0.0`, no `TELEGRAM_BOT_TOKEN=`); the `python -m uvicorn` module-form test reads `start-api.ps1` only. | d4's `ExecStart=` and `User=` changes keep it green; re-run at PLAN. |
| V10 | Teltonika RUT241 datasheet v1.60 / flyer 2025: LTE Cat 4 (150 Mbit/s down), 2 × RJ45 10/100 Mbit/s (1 WAN, 1 LAN), passive PoE input on LAN1, 9–30 VDC with reverse-polarity protection, 4-pin industrial DC socket, < 6.5 W max, 9 W PSU in the box, −40 to 75 °C. | b5. |
| V8 | Existing systemd units: `User=` absent, `ExecStart=/usr/local/bin/uv run --project api --frozen …`, `--host 100.x.y.z`; guard `test_systemd_units_syntax_and_environment_file_isolation` requires LF-only ASCII, the three sections, `SCREENER_DATA_ROOT=/var/lib/my_site`, `EnvironmentFile=-/etc/my_site/`, no `0.0.0.0`, no `TELEGRAM_BOT_TOKEN=`. | d4 keeps every asserted line. |

## (a) Host role and topology

### a1. Roles

| Machine | Role after cutover | Runs |
|---|---|---|
| **Laptop** (`justowling`, Debian 13) | Production host = "the PC" in Steps 1–11. `host_role = cohosted_p3`. | API + supervisor, web, collectors, narrative bot, timers, `mysite-research-worker` (Steps 1–8), exec `dry_run` / `testnet` / `shadow_paper` (Steps 9–10), and **`P3` + `P4*` live** (Q1 = B, 14-12-26). |
| Windows PC | Development workstation. | Agent worktrees, owner browser, Claude Code. No `mysite-*` task enabled (h8). Never a second writer. |
| Dedicated exec host | *Not used (Q1 = B, 14-12-26).* | `dedicated_exec` remains only as an unused preflight profile; no second box is bought for `P4*`. |

Under **Q1 = B (14-12-26)**, one physical Linux laptop (`justowling`) runs the site/research stack and all live tranches (`P3` and `P4*`), with same-box isolation (`mysite-exec` and `mysite-exec-watch` under their own Linux users, `exec-isolated.slice`, and separate `/var/lib/my_site_exec*` roots) so the web/API/research processes cannot touch trading keys or stop `mysite-exec`.

**Watchdog and residual risk (stated explicitly).** On the laptop, `mysite-exec-watch.service` (and the same-host `probe_api_health.py` exec target, Step 11 a6) runs 24/7, and the DC-UPS power watch (d7) covers a power cut with an orderly, alerted shutdown. Because everything shares one physical machine, a kernel panic or hardware failure on that laptop affects both the site/research stack and live execution; the owner accepts this residual risk for all tranches (`Q1 = B`).

**External backstop (section (j)).** A free off-host dead-man's-switch (Healthchecks.io, Q6; outbound HTTPS pings from `mysite-watch-api`, `mysite-power-watch` and `mysite-boot-report`) alerts the owner's phone when the laptop goes silent, independent of the Windows PC and of the house power (within ~8–10 minutes). It replaces the second-host watchdog requirement in D-42 and Step 11 `[STEP-11 SYNC]`. It does not replace `mysite-exec-watch`, whose 100 s alert latency for open positions stays the primary control.

### a2. What runs where (Windows today → Linux unit)

| Windows task / launcher (main) | Linux unit | Schedule / type | Slice | Tag |
|---|---|---|---|---|
| `mysite-api` (`start-api.ps1`, `run-hidden.vbs`) | `mysite-api.service` | simple, `Restart=on-failure` | prod-core | |
| `mysite-web` (`start-web.ps1`, `next start`) | `mysite-web.service` | simple | prod-core | |
| `mysite-watch-api` (`watch-api.ps1` every 2 min) | `mysite-watch-api.service` + `.timer` | oneshot, `OnUnitActiveSec=2min` | prod-core | |
| `my_site sync-main` (`sync-main.ps1` every 15 min) | `mysite-sync-main.service` + `.timer` | oneshot, `OnUnitActiveSec=15min` | prod-core | |
| `mysite-pair-collector` (`deploy/pair-trading/start-pair-collector.ps1`) | `mysite-pair-collector.service` | simple | prod-core | `[SYNCED 22-12-26]` |
| `mysite-pair-archive` (daily 12:00 local) | `mysite-pair-archive.service` + `.timer` | oneshot, `OnCalendar=*-*-* 12:00:00 Europe/Brussels`, `Persistent=true` | prod-core | `[SYNCED 22-12-26]` |
| `mysite-narrative-bot` (at logon, 3 restarts) | `mysite-narrative-bot.service` | simple, `Restart=on-failure` | prod-core | `[SYNCED 22-12-26]` |
| `mysite-attention-refresh` (daily 07:40 local) | `mysite-attention-refresh.service` + `.timer` | oneshot, `OnCalendar=*-*-* 07:40:00 Europe/Brussels`, `Persistent=true` | prod-core | `[SYNCED 22-12-26]` (calibration is a Sunday step inside this task, not a unit of its own) |
| `mysite-attention-voices` (hourly 00:30 to 05:30 UTC; `deploy/run-attention-voices.ps1`) | `mysite-attention-voices.service` + `.timer` | oneshot, `OnCalendar=` in UTC copied from the registrar on main at PLAN, `Persistent=true`, `flock` on `attention-voices.lock` | prod-core | `[SYNCED 22-12-26]` new task |
| `mysite-collector` (paused `turned_off_manual`) | `mysite-collector.service` | simple; **installed disabled** | prod-core | stays off (D-36 switch) |
| `mysite-collector-doctor` (daily, offline) | `mysite-collector-doctor.service` + `.timer` | oneshot; installed disabled with the collector | prod-core | |
| Windows Firewall rule `mysite-collector-browser-block` | nftables `meta skuid` rule for the harvest browser's user | only if the collector is ever enabled | — | `[SPIKE]` |
| — (Step 1, not yet deployed) | `mysite-research-worker.service` | simple, `Nice=10` | research-batch | `[STEP-1 SYNC]` |
| `deploy/register-exec-task.ps1` (Step 10, testnet / shadow) | `mysite-exec-paper.service` | simple, `KillMode=mixed` (Step 10 (b)) | exec-isolated | `[STEP-10 SYNC]` |
| Step 11 units | `mysite-exec{,-watch,-tca}.service`, `mysite-exec-tca.timer` | Step 11 a2 | exec-isolated | `P3` and `P4*` on this host (`Q1 = B`) |
| — (new) | `mysite-power-watch.service` | simple, 30 s loop | prod-core | g3 |
| — (new) | `mysite-backup.service` + `.timer` | oneshot, weekly | research-batch | g2 |
| — (new) | `mysite-boot-report.service` | oneshot after `network-online.target`, `User=mysite-watch` | prod-core | j4 |

Retired names (`mysite-htf-refresh`, `mysite-perp-collector`, `mysite-route-feeder`) never get a Linux unit; the
systemd guard rejects unknown files (i3).

## (b) Hardware requirements and purchase acceptance

### b1. Hard requirements (all must hold before purchase)

| # | Requirement | Why |
|---|---|---|
| R1 | x86_64 (AMD Zen 4/5 or Intel 13th gen / Meteor Lake / Arrow Lake U/H). No ARM64, no Snapdragon. | NautilusTrader and DuckDB ship `manylinux` x86_64 wheels (Step 10 X7); ARM64 Linux laptops still lack mature power management. |
| R2 | **Two SO-DIMM slots**, ≥ 32 GB fitted (2 × 16 GB, dual channel), upgradable to 64 GB. No soldered-only RAM (excludes T14 Gen 4 AMD unless bought with 32 GB, and every Lunar Lake model). | DuckDB 1–4 GB per thread, Polars CPCV matrices, PySR workers; the unit memory budget in d2 assumes 32 GB. |
| R3 | **Built-in RJ45** on the mainboard (Intel I219 preferred; Realtek RTL8111 with in-tree `r8169` acceptable). No USB-C dongle as the primary link. | A dongle adds 1–3 W idle and has recurring Linux reset reports; a 24/7 host needs a NIC that never disappears. |
| R4 | One M.2 2280 NVMe slot taking a **TLC + DRAM** drive, 1–2 TB, ≥ 600 TBW (2 TB ≥ 1,200 TBW preferred). No QLC, no DRAM-less system disk. | Small random WAL writes; research estimate ≈ 1.44 TB/year logical, write amplification ≈ 4× on TLC+DRAM vs ≈ 10× on QLC. |
| R5 | Battery charge **start/stop thresholds settable from Linux** (V1): Lenovo ThinkPad (`thinkpad_acpi`) or Dell Latitude (`dell_laptop`, kernel ≥ 6.12). HP EliteBook and Framework fail R5. | A cell held at 100 % in a warm chassis loses capacity fast and can swell; removing the battery makes many Dell/Lenovo boards throttle to ~400 MHz (`PROCHOT#`). |
| R6 | BIOS option to **power on when AC returns** (ThinkPad "Power On with AC Attach"; Dell "AC Recovery → Power On"). | Unattended recovery after the power watch shuts down (g3). |
| R7 | Matte IPS panel (no OLED), no active BIOS/supervisor password, no Computrace/Absolute lock, ≥ 1 year warranty if refurbished. | OLED burn-in and idle draw; a locked BIOS blocks R5/R6. |
| R8 | TPM 2.0 present (all candidates have it). | Not used in r1 (e3); kept so `systemd-creds` stays possible later. |

### b2. Shortlist (from the research; prices are December 2026 estimates, re-check on the day) `[OWNER]`

| Model | Fit | Note |
|---|---|---|
| **Dell Latitude 5450**, Core Ultra 5 135U, refurbished | Recommended default | Intel I219 NIC, Dell AC Recovery, 50/55 % via `dell_laptop`. ≈ €980 with 32 GB + 2 TB. |
| Dell Latitude 5440, i5-1345U, refurbished | Budget | Check the SKU has the Intel NIC, not a Realtek variant. ≈ €650 with upgrades. |
| Lenovo ThinkPad T14 Gen 5 AMD (Ryzen 7 PRO 8840U), refurbished | Most CPU per euro | 45/50 % via `thinkpad_acpi`; Realtek NIC. ≈ €1,220 with upgrades. |
| ThinkPad T14 Gen 6 AMD (Ryzen AI 7 PRO 350) / P14s Gen 5 AMD (IPS only) | New-purchase option | ≈ €1,540–€1,680. Newer silicon may want Ubuntu 24.04 HWE (c1). |
| HP EliteBook 845/645, Framework 13 | Rejected | Fail R3 and/or R5. |

Accessories `[OWNER]`: the NVMe drive (R4), a perforated aluminium stand, a Cat6 cable to the router, a plug-in
wattmeter. Optional and recommended: a small UPS for the **router/modem only**, so the laptop's battery bridge also
keeps connectivity (a1, g3).

### b3. Acceptance tests on delivery (the old PC stays live meanwhile)

| # | Test | Pass |
|---|---|---|
| A1 | Wall-meter idle after c3 tuning, lid half-closed, panel off, all prod units running and idle, 30 min average. | ≤ 8 W (target 5–8 W). Record the number; it replaces every estimate in b4. |
| A2 | Battery thresholds via TLP survive a reboot and a full power cycle. | `tlp-stat -b` shows the configured start/stop; charge stays inside the band over 24 h on AC. |
| A3 | Pull AC with the power watch armed at a test threshold. | Telegram alert within 60 s; orderly shutdown at the threshold (g3); on AC return the laptop boots **without a key press** and every enabled unit is `active` within 5 min. Repeat 3 times (some ThinkPads need a BIOS update or NVRAM reset first). |
| A4 | NIC under `pcie_aspm.policy=powersupersave` + TLP runtime PM, through the owner's RUT241 (100 Mbit/s ports, b5): `iperf3` 10 min each way to the Windows PC, then 72 h soak. | ≥ 90 Mbit/s each way (the router port is the ceiling; ≥ 900 Mbit/s only if a gigabit switch sits between the two machines); zero `NETDEV WATCHDOG` / link resets in `journalctl -k`; link negotiates 100 Mb/s full duplex (`ethtool`), never half duplex; package C-states reached (`powertop` or `turbostat`). |
| A5 | Thermal: 2 h all-core load (`stress-ng --cpu 0`) on the stand. | No thermal shutdown; sustained clocks within 15 % of the first 5 min; NVMe ≤ 70 °C (`nvme smart-log`). |
| A6 | NVMe health. | `nvme smart-log`: 0 media errors, ≥ 99 % spare; drive model is TLC + DRAM as ordered. |
| A7 | 7-day burn-in with the full prod set pointed at a **copy** of the data (h2), never the live stores. | No unit restart loop, no OOM kill, A1 still holds. |

### b4. Cost envelope (research estimates, not verified)

At a marginal €0.39–€0.49/kWh (ORES Namur, 2026) each continuous watt costs ≈ €3.4–€4.3 per year. A tuned laptop
(≈ 7–10 W average with daily compute peaks) is estimated at ≈ €25–€45/year, against ≈ €175–€220/year for the current
≈ 51 W desktop running 24/7. Scheduling batch jobs in the ORES off-peak windows (11:00–17:00, 22:00–07:00) saves only
a few euros a year; idle watts dominate. A1 replaces these numbers with a measurement. Cloud VPS pricing is not
compared because cloud hosting stays forbidden for the site (`deploy/README.md`, D-1).

### b5. Network uplink: the owner's Teltonika RUT241 (4G, unlimited-data SIM)

| Fact (V10) | Consequence for this host |
|---|---|
| LTE Cat 4 cellular uplink, unlimited data | Data volume is not a constraint; no traffic budget needed for collectors, `uv`/`pnpm` installs or backups (the backup pull stays on the LAN). Latency adds roughly 20–60 ms on top of the ≈ 230–260 ms to Tokyo and varies with the cell; still irrelevant for Step 11's daily and 4-hourly cadences. Mobile networks normally sit behind carrier-grade NAT: inbound connections are impossible anyway (good, matches the hard stops), and Tailscale reaches the laptop through NAT traversal or a DERP relay. The owner's phone on mobile data may go through DERP: slower, still encrypted, still Tailscale-only. |
| Mobile towers keep running in a house outage (usually with their own backup) | With the router on a DC UPS the uplink survives a house power cut, which a fixed line in a street cabinet often does not. This makes Q3 effective: the d7 alerts get out. |
| 9–30 VDC input, < 6.5 W max, 4-pin industrial socket | A **12 V DC mini-UPS** fits directly (within range). At ≈ 2–4 W typical and 6.5 W max, a mini-UPS of ≈ 20–30 Wh bridges several hours, longer than the laptop's 89–147 min. The mini-UPS output is usually a 5.5 × 2.1 mm barrel: the owner needs a barrel-to-4-pin cable (or splices the UPS output onto the original PSU's 4-pin lead), polarity checked with a meter before connecting; the input is reverse-polarity protected `[OWNER]`. The stock wall adapter is 9 V, but there is no need to match it: any **regulated 12 V** mini-UPS output sits safely inside the 9–30 VDC input range. Pinout as reported in the owner review: pin 1 `+` (red), pin 2 `−` (black) `[OWNER: confirm against the RUT241 manual's power-socket pinout before wiring]`. |
| **2 × RJ45 at 10/100 Mbit/s** (1 WAN, 1 LAN) | LAN traffic between the PC and the laptop is capped at ≈ 94 Mbit/s: the h5 transfer of the data root runs at ≈ 10–11 MB/s (≈ 30 min per 20 GB) and the weekly backup pull likewise; acceptable. With cellular as the WAN, the WAN port can be reassigned as a second LAN port in RutOS, so the laptop and the Windows PC each get a cable `[OWNER: RutOS Network → WAN/LAN port setting]`. If more wired devices are needed, add a small gigabit switch powered from the **same** DC UPS (otherwise the laptop loses the router in an outage). The laptop must **not** fall back to Wi-Fi (c3 keeps Wi-Fi off). |
| RutOS router with its own firewall, Wi-Fi AP, remote management and a Tailscale package | Owner settings `[OWNER]`: no port forwarding, no DMZ, UPnP off, router web UI and SSH reachable from LAN only, Teltonika RMS cloud management off unless the owner explicitly wants it, change the default admin password, keep RutOS firmware updated. Do **not** install Tailscale on the router as a subnet router or exit node (hard stop). A DHCP reservation for the laptop's MAC keeps its LAN address stable. |

## (c) OS, power and filesystem baseline

### c1. Distribution

- **Debian 13 "trixie"**, netinst, no desktop task, `standard system utilities` + `SSH server` **unticked** (K9).
- Fallback **Ubuntu Server 24.04 LTS** with the HWE kernel, only when the chosen laptop needs drivers newer than
  6.12 `[SPIKE: on delivery, check NIC, battery-threshold driver and `amd_pstate`/`intel_pstate` on the Debian kernel first]`.
- Not Ubuntu 26.04 in r1 (Rust `sudo-rs`/`uutils` script differences unproven against `deploy/` and `scripts/`);
  not Alpine or any musl system (DuckDB is markedly slower on musl).
- Python: the repo pins 3.12 (`.python-version`); `uv` installs and manages it. The system Python 3.13 is never used
  by a unit. Node 22 LTS and pnpm 10 (CI pins both). Installed from Debian or vendor apt repos with signed keys:
  `git`, `sqlite3`, `rsync`, `chrony`, `nftables`, `tlp`, `nvme-cli`, `smartmontools`, `tailscale`, `unattended-upgrades`.

### c2. Disk layout

The whole NVMe is one LVM volume group (`vg0`) after the EFI partition, so every `/var/lib/my_site*` root lives on
the large data space and `/` holds only the OS, `/opt/my_site`, the venvs, `node_modules`, `/var/cache` and the journal
(review r2 #2). Logical volumes grow online (`lvextend -r`); about 15 % of the group stays unallocated for that.

| Logical volume → mount | Size on 2 TB (1 TB: halve the data and backup volumes) | FS, options | Holds |
|---|---|---|---|
| `root` → `/` | 80 GB | ext4, `noatime` | OS, `/opt/my_site`, venvs, `node_modules`, `/var/cache/my_site-deploy`, journal (`SystemMaxUse=2G`), swap file. |
| `data` → `/var/lib/my_site` | 1.1 TB | ext4, `noatime`, `tune2fs -m 1` | `SCREENER_DATA_ROOT`: cache, state, direction, htf, lake, archive, research. |
| `exec` → `/var/lib/my_site_exec` | 16 GB | ext4, `noatime` | Step 11 live state (c4). |
| `execpaper` → `/var/lib/my_site_exec_paper` | 16 GB | ext4, `noatime` | Step 10 paper state (c4). |
| `backup` → `/var/lib/my_site_backup` | 450 GB | ext4, `noatime` | Two local backup sets (g2). Sized ≥ 2 × the data volume's used space; the daily digest warns at 80 % full. |
| swap file on `/` | 8 GiB | `vm.swappiness=10` | Headroom against a burst OOM kill of `mysite-api`; slices still cap each tenant (d1) `[SPIKE: confirm no thrash in A7]`. |

Each root is a real mount point, not a symlink, so `cache._validate_external_root()` accepts the data root. A full
volume stops only its own tenant: the lake or a backup can no longer fill `/` and stop `journald`, sync-main or the OS.
ext4 over XFS because XFS cannot shrink and the workload is SQLite-heavy; no Btrfs (copy-on-write amplification under
WAL). The preflight (f4) checks each root is its own mount with `noatime`.

`fstrim.timer` weekly (Debian default), no `discard` mount option. No full-disk encryption in r1 (unattended reboot
after A3 would need TPM unlock; revisit with e3).

### c3. Headless power profile (all checked by A1/A4)

| Layer | Setting |
|---|---|
| CPU | `amd_pstate=active` or `intel_pstate=active`, governor `powersave`, EPP `balance_power`. If a Ryzen soft-lockup appears, `processor.max_cstate=5`. |
| PCIe / USB / SATA | Kernel `pcie_aspm.policy=powersupersave`. TLP: `RUNTIME_PM_ON_AC=auto`, `PCIE_ASPM_ON_AC=powersupersave`, `USB_AUTOSUSPEND=1`; the NIC's PCI id goes to `RUNTIME_PM_DENYLIST` only if A4 fails. Never `min_power` link power. |
| Battery | ThinkPad `START_CHARGE_THRESH_BAT0=45`, `STOP_CHARGE_THRESH_BAT0=50`; Dell `50` / `55` (V1 floor). |
| Panel | Kernel `video=<eDP connector>:d` (name read from `/sys/class/drm/`) and `consoleblank=60`; HDMI stays usable for recovery. |
| Lid | `/etc/systemd/logind.conf.d/`: `HandleLidSwitch=ignore`, `HandleLidSwitchExternalPower=ignore`, `HandleLidSwitchDocked=ignore`. |
| Radios and devices | Wi-Fi, Bluetooth, webcam, microphone, WWAN, keyboard backlight off in BIOS; `rfkill block all`; modules `btusb`, `uvcvideo`, `snd_hda_intel` blacklisted. Wake-on-LAN (magic packet) on the wired NIC. |
| Sleep | `systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target`. |

These files are templates under `deploy/linux/` (i2) applied by the owner; nothing in the repo runs them.

### c4. Users, groups, directories and permissions (r2)

Three data roots, so no mutable directory is shared between the prod side and an exec process (review r1 #3):

| Root | Holds | Used by |
|---|---|---|
| `/var/lib/my_site` | site and research data (`SCREENER_DATA_ROOT` of every prod and batch unit) | prod units, research worker, backup |
| `/var/lib/my_site_exec` | Step 11 `live` state: `state/exec_ledger.sqlite3`, `state/exec_inbox/` (local fallback), `state/hb/`, `state/watch_hb/`, `state/exec_reports/`, `state/exec_host_key` | `mysite-exec*` only (`P3` and `P4*`, Q1 = B) `[STEP-11 SYNC]` |
| `/var/lib/my_site_exec_paper` | Step 10 testnet / shadow ledger and state; from 12C its own `state/exec_host_key` (Step 12 (j)) | `mysite-exec-paper` only `[STEP-10 SYNC]` |

The exec side reaches the prod side **only over HTTP**, exactly as it would from a remote box (Step 11 a4–a5): it pulls
the feed and the PC inbox from `mysite-api` at the laptop's own `100.x` address and posts signed heartbeats and acks
back. The API keeps its side (`state/exec_inbox/`, received `state/exec_heartbeat.json`, `state/exec_host_pubkey.pem`)
under `/var/lib/my_site/state/`. No exec unit can see `/var/lib/my_site` (`InaccessiblePaths=`), and no prod unit can
see the exec roots. On a shared host Step 10's exec paper mode therefore also uses Step 11's `RemoteSnapshotProvider`
instead of in-process reads `[STEP-10 SYNC]`.

**Users** (all system users, no login shell, home `/nonexistent`):

| User | Groups | Runs |
|---|---|---|
| `mysite` | `mysite`, `mysite-research`, `mysite-llm`, `mysite-operator` | api, web, pair collector and archive, narrative bot, attention refresh, collector(s) |
| `mysite-research` | `mysite-research` | research worker |
| `mysite-watch` | `mysite` (read only, via group bits) | watch-api |
| `mysite-deploy` | `mysite-deploy` | sync-main; owns the checkout and the venvs |
| `mysite-power` | `mysite-exec-hb` | power watch (reads the exec heartbeat, writes nothing) |
| `mysite-backup` | `mysite`, `mysite-research` | weekly backup (reads, writes only the backup staging root) |
| `mysite-exec`, `mysite-exec-watch`, group `mysite-exec-hb` | Step 11 a2 | Step 11 units |
| `mysite-exec-paper` | `mysite-exec-paper` | Step 10 paper exec |
| `mysite-operator-llm`, `mysite-repair`, `mysite-repair-pr`, groups `mysite-llm`, `mysite-operator` | section (k) | Steps O and R |
| `mysite-agent` | `mysite-research`, `mysite-llm` | Step 8A |

**Directories** (created by the owner's install step; a path a unit needs that the install step did not create is a
startup failure, never a silent `mkdir` by a more privileged user):

| Path | Owner:group, mode | Why |
|---|---|---|
| `/var/lib/my_site` | `root:root 0751` | Traverse only. No user can create, rename or delete a top-level entry. |
| `/var/lib/my_site/{cache,direction,htf,htf-budget,quarantine,llm_onboarding,attention,logs,archive,perp,backups,workspaces,lists,portfolio}` | `mysite:mysite 2750` | Prod-owned; setgid so new files stay group `mysite` for the watch and backup readers. The exact top-level list is enumerated from every `data_root() / …` call site `[PLAN VERIFY]`; a preflight check fails on a missing one. `backups` is Step 1's catalog copies, `workspaces` Step 4, `portfolio` Step 12. `lists` holds the four files that main puts directly in the data root, where no unit may create files: every unit that runs `api` code gets `SCREENER_WATCHLIST_PATH`, `SCREENER_EQUITIES_PATH`, `SCREENER_LAYOUT_PATH` and `SCREENER_CHART_MARKERS_PATH` pointing into it. |
| `/var/lib/my_site/research` | `mysite:mysite-research 2770` | Result files of the worker (`backtests/`, `dossiers/`), Step 8's `julia/` and `state/`. The API only reads them. |
| `/var/lib/my_site/state` | `mysite:mysite 2751` | **Not** `root:root`: SQLite creates `-wal` / `-shm` beside `supervisor.sqlite3`, so the owner of the database must be able to create files in this directory. Other users only traverse into their own subdirectories. Residual: `mysite` could rename those subdirectories; it cannot read or write inside them. |
| `/var/lib/my_site/state/direction_computed` | `mysite:mysite 2750` | Step V: calculated direction readings and `sources.json`. Only `mysite-api` opens it. In the backup (g2). |
| `/var/lib/my_site/research/direction` | `mysite:mysite-research 2770`, files `0660` (the worker's `UMask=0007`) | Step V: results of its screener and campaigns. Written by the worker, read by the API. In the backup (g2). |
| `/var/lib/my_site/state/sync` | `mysite-deploy:mysite-deploy 0750` | sync-main progress files, back-off state and its `flock` file. |
| `/var/lib/my_site/state/research` | `mysite:mysite-research 2770` | `experiments.sqlite3` (+ `-wal`/`-shm`): the API enqueues (Step 2), the worker claims and writes results; both must write the WAL. `job_blobs/` (Step 2) is here too. Step 1 creates the queue here from the start. |
| `/var/lib/my_site/lake` | `mysite:mysite-research 2750` | API supervisor jobs are the only lake writer (Step 1 M2); the worker reads through the group. |
| `/var/lib/my_site/lake/tmp/research-worker` | `mysite-research:mysite-research 0750` | Worker DuckDB `temp_directory` and `TMPDIR`. |
| `/var/lib/my_site_exec`, `/var/lib/my_site_exec_paper` | `root:root 0751`, subdirectories per Step 11 a2 (owner `mysite-exec` / `mysite-exec-paper`, heartbeat dirs `0750 …:mysite-exec-hb`) | |
| `/var/lib/my_site_backup` | `mysite-backup:mysite-backup 0750` | Backup staging (g2). |
| `/opt/my_site` | `mysite-deploy:mysite-deploy 0755` | Live checkout (D-37 equivalent), written only by sync-main. |
| `/opt/my_site/web/.next/cache` (and `web/.next-staging/cache` during a build) | `mysite-deploy:mysite 2775` | The only checkout path the web server writes (d5 step 5). |
| `/var/cache/my_site-deploy` | `CacheDirectory=` of sync-main (`mysite-deploy`, `0700`) | `uv`, `pnpm`, npm and XDG caches (d2). |
| `/etc/my_site/*.env` | `root:root 0600` | One file per consumer (e1); read by PID 1 before privileges drop. |

Every prod unit runs with `UMask=0027`. No unit runs as root. Logs go to the persistent journal (`SystemMaxUse=2G`);
the existing file logs under `<DataRoot>/logs/` stay where the code writes them.

**SQLite read-only access `[SPIKE]`.** Several readers open a WAL database they may not write (watch-api reading
`supervisor.sqlite3`, the research worker reading the DuckLake catalog, backup). SQLite can read a WAL database
read-only only when the `-wal` and `-shm` files already exist; the spike proves each reader on Debian 13 with the
pinned SQLite/DuckDB versions while the writer is live, and the fallback for a failing reader is group write on that
one database's directory, never write on the whole data root.

## (d) Systemd units, slices and the Linux ports

### d1. Slices (cgroup v2), sized for 32 GB / 8c16t

| Slice | `CPUWeight` | `IOWeight` | Memory | Members |
|---|---|---|---|---|
| `prod-core.slice` | 500 | 500 | `MemoryLow=4G` | api, web, watch, sync, pair collector/archive, narrative bot, attention refresh, collector(s), power watch |
| `research-batch.slice` | 50 | 100 | `MemoryMax=16G`, `CPUQuota=1000%` (≤ 10 of 16 threads) | research worker, backup |
| `exec-isolated.slice` | 1000 | 1000 | `MemoryMin=1G` | `mysite-exec*`, `mysite-exec-paper` |

A batch job can never take more than 10 threads or 16 GB, and the API and exec keep CPU and I/O priority. On a 6-core
laptop the PLAN scales `CPUQuota` to `(threads − 6) × 100 %` `[PLAN VERIFY]`.

### d2. Unit contract (prod-core and batch; exec per Step 11 with the c4 roots)

**Base hardening set B** (every unit below): `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`,
`PrivateTmp=yes`, `PrivateDevices=yes`, `ProtectKernelTunables=yes`, `ProtectControlGroups=yes`, `LockPersonality=yes`,
`RestrictRealtime=yes`, `UMask=0027`, a `MemoryMax=`, and `InaccessiblePaths=/var/lib/my_site_exec
/var/lib/my_site_exec_paper /var/lib/my_site_backup`. **B has no write path**; each unit gets only the paths in its row
(review r1 #5).

**Nesting rule (systemd.exec(5), checked 10-12-26):** nothing may be nested under a path in `InaccessiblePaths=` (no
`ReadWritePaths=`, `ReadOnlyPaths=`, `BindPaths=` or `BindReadOnlyPaths=` beneath it). A unit that needs one child of a
hidden root instead **drops that root from `InaccessiblePaths=`** and uses `TemporaryFileSystem=<root>:ro` (an empty
read-only tmpfs over the root) plus `BindPaths=` / `BindReadOnlyPaths=` for exactly the child it needs; a `-` prefix on
the bind makes a not-yet-created child (for example before Step 11 exists) a no-op instead of a start failure. Nesting
`ReadWritePaths=` inside `ReadOnlyPaths=` stays allowed (review r2 #1).

| Unit | `User=` | `EnvironmentFile=` | `ExecStart=` (venv interpreter, never `uv run`) | Writable (`ReadWritePaths=`) | Other paths | Memory |
|---|---|---|---|---|---|---|
| `mysite-api` | `mysite` | `-/etc/my_site/api.env` | `/opt/my_site/api/.venv/bin/python -m uvicorn api.main:app --host 100.x.y.z --port 8000 --workers 1` | `/var/lib/my_site` (every prod subdirectory it owns; the c4 modes keep it out of `state/sync`) | — | `MemoryHigh=4G`, `MemoryMax=6G` |
| `mysite-web` | `mysite` | `-/etc/my_site/web.env` (nothing secret) | `/usr/bin/node /opt/my_site/web/node_modules/next/dist/bin/next start -H 100.x.y.z -p 3000` (cwd `web/`) `[PLAN VERIFY: same as start-web.ps1]` | `-/opt/my_site/web/.next/cache` (the `-` prefix: a missing path never fails start with `EXIT_NAMESPACE`) | `InaccessiblePaths=/var/lib/my_site` `[PLAN VERIFY: the web server reads nothing under the data root, including the build marker]` | `MemoryHigh=1536M`, `MemoryMax=2G` |
| `mysite-watch-api` (+ timer) | `mysite-watch` | `-/etc/my_site/watch.env` | d6 | none | `ReadOnlyPaths=/var/lib/my_site/state /var/lib/my_site/cache/pair_trading/_collector` | `MemoryMax=256M` |
| `mysite-sync-main` (+ timer) | `mysite-deploy` | `-/etc/my_site/watch.env` (Telegram alert only) | d5 | `/opt/my_site`; `BindPaths=/var/lib/my_site/state/sync`; `CacheDirectory=my_site-deploy` | `TemporaryFileSystem=/var/lib/my_site:ro` (hides the rest of the data root); `Environment=UV_CACHE_DIR=/var/cache/my_site-deploy/uv XDG_CACHE_HOME=/var/cache/my_site-deploy/xdg npm_config_cache=/var/cache/my_site-deploy/npm npm_config_store_dir=/var/cache/my_site-deploy/pnpm-store HOME=/var/cache/my_site-deploy` `[SPIKE: pnpm hard-links from the store need the store and /opt on the same filesystem (both on `/`)]` | `MemoryMax=3G` (web build) |
| `mysite-pair-collector` | `mysite` | `-/etc/my_site/pair-trading.env` | as `start-pair-collector.ps1` `[SYNCED 22-12-26]` | `/var/lib/my_site/cache/pair_trading` (+ its log path) `[PLAN VERIFY]` | `ReadOnlyPaths=/var/lib/my_site` | `MemoryHigh=1G`, `MemoryMax=2G` |
| `mysite-pair-archive` (+ timer) | `mysite` | `-/etc/my_site/pair-trading.env` | as `start-pair-archive.ps1` `[SYNCED 22-12-26]` | `/var/lib/my_site/cache/pair_trading` `[PLAN VERIFY]` | `ReadOnlyPaths=/var/lib/my_site` | `MemoryMax=2G` |
| `mysite-narrative-bot` | `mysite` | `-/etc/my_site/narrative.env` | `… -m api.data.attention.llm_onboarding_bot` with `SCREENER_NARRATIVE_BOT=1` `[SYNCED 22-12-26]` | `/var/lib/my_site/llm_onboarding` + the bot's state/budget paths `[PLAN VERIFY]` | `ReadOnlyPaths=/var/lib/my_site` | `MemoryHigh=512M`, `MemoryMax=1G` |
| `mysite-attention-refresh` (+ timer) | `mysite` | `-/etc/my_site/attention.env` | the step list of `run-attention-refresh.ps1`, same order, fatal/non-fatal rules and `attention_refresh_failed` alert `[SYNCED 22-12-26]` Settled: one stdlib-only Python driver (`deploy/linux/run_attention.py`) with a `refresh` and a `voices` profile, tested in CI. | `/var/lib/my_site/attention /var/lib/my_site/cache/attention /var/lib/my_site/logs` `[PLAN VERIFY]` | `ReadOnlyPaths=/var/lib/my_site` | `MemoryMax=2G` |
| `mysite-attention-voices` (+ timer) | `mysite` | `-/etc/my_site/attention-voices.env` | `run_attention.py voices`: `telegram_channels`, `news_gov`, `github_dev`, `youtube_channels`, `farcaster`, `tiktok_rotated`, `reddit_monid`, each non-fatal, behind its own `social_gate.py --system` switch, and given only its own key | as `mysite-attention-refresh` | `ReadOnlyPaths=/var/lib/my_site` | `MemoryMax=2G` |
| `mysite-collector` (+ doctor) | `mysite` | `-/etc/my_site/collector.env` | existing unit's module, `--group xreader` venv | `/var/lib/my_site/attention` (+ `_pc_state`) `[PLAN VERIFY]` | `ReadOnlyPaths=/var/lib/my_site` | `MemoryMax=2G` |
| `mysite-research-worker` | `mysite-research` | none (no keys, no network) | `… -m api.scripts.research_worker run` | `BindPaths=/var/lib/my_site/lake/tmp/research-worker /var/lib/my_site/state/research /var/lib/my_site/research`; `UMask=0007` | `TemporaryFileSystem=/var/lib/my_site:ro` + `BindReadOnlyPaths=/var/lib/my_site/lake -/var/lib/my_site/archive` (everything else in the data root, including `supervisor.sqlite3`, `direction/` and `cache/`, is simply absent, Step 1); `IPAddressDeny=any`, `RestrictAddressFamilies=AF_UNIX`, `Nice=10`, `Environment=TMPDIR=/var/lib/my_site/lake/tmp/research-worker` | `MemoryMax=` from the Step 1 soak (≥ DuckDB `memory_limit` + 2 GB) `[SPIKE]` |
| `mysite-power-watch` | `mysite-power` | `-/etc/my_site/watch.env` | d7 | none | B **without** `/var/lib/my_site_exec` in `InaccessiblePaths=`; `TemporaryFileSystem=/var/lib/my_site_exec:ro` + `BindReadOnlyPaths=-/var/lib/my_site_exec/state/hb`; `InaccessiblePaths=/var/lib/my_site` | `MemoryMax=128M` |
| `mysite-backup` (+ timer) | `mysite-backup` | none | g2 | `/var/lib/my_site_backup` | B **without** `/var/lib/my_site_exec` and `/var/lib/my_site_backup` in `InaccessiblePaths=`; `ReadOnlyPaths=/var/lib/my_site`; `TemporaryFileSystem=/var/lib/my_site_exec:ro` + `BindReadOnlyPaths=-/var/lib/my_site_exec/state/exec_reports/backup`; `IPAddressDeny=any` | `MemoryMax=1G` |

Every prod and batch unit: `Environment=SCREENER_DATA_ROOT=/var/lib/my_site`, `Environment=PYTHONUNBUFFERED=1`,
`WorkingDirectory=/opt/my_site`, `After=`/`Wants=network-online.target tailscaled.service` where it uses the network,
`Slice=` per d1. Every timer: `Persistent=true`, local-time schedules written with the `Europe/Brussels` zone suffix so
DST is explicit.

`SocketBindDeny=any` on every unit that does not listen (all except api and web) `[SPIKE: on Debian 13 / systemd 257,
under SocketBindDeny=any, prove that git fetch over HTTPS, uv sync, pnpm install, httpx calls, DNS resolution and a
Telegram send all succeed; drop the directive only from the specific unit whose tool needs a local bind, and record
why]`. The venvs are built by sync-main (`uv sync --project api --frozen --group xreader`; the exec venv with
`--group execution` is separate, Step 10), so `ProtectSystem=strict` never meets a `uv` write at runtime (Step 11 Y9).

### d3. Binding to the Tailscale address

`start-api.ps1` waits (bounded) for the Tailscale address before binding; the Linux units must too. Requirement: an
`ExecStartPre=` helper (`deploy/linux/wait-tailscale-ip`, bounded 120 s, exit non-zero on timeout so `Restart=` retries)
that checks `tailscale ip -4` equals the address rendered into the unit. Not `net.ipv4.ip_nonlocal_bind=1` (it would
let a typo bind silently). The repo keeps the `100.x.y.z` placeholder (as today and as Step 11 a2 requires).
Settled 22-12-26: the owner's install step puts the real address in a systemd drop-in, `<unit>.d/10-host.conf`, that
overrides `Environment=MYSITE_TS_IP=100.x.y.z` from the repo unit. The placeholder cannot bind, so a missing drop-in
fails closed and never binds all interfaces. CORS and the web build use the same address (h6).

### d4. Changes to the three existing units `[STEP-11 SYNC]`

Add `User=mysite`, `Slice=prod-core.slice`, the B set and the d2 row's paths, `MemoryMax=`, the d3 `ExecStartPre=`, and
switch `ExecStart=` from `uv run` to the venv interpreter (api, collector) or `node … next start` (web).
`test_systemd_units_syntax_and_environment_file_isolation` stays green unchanged (V9: it checks substrings
`api.main:app`, `next start`, `api.data.attention_collector`, the env-file and data-root lines, and no `0.0.0.0`; it
does not check `uv run` or `User=`) `[PLAN VERIFY: re-run it on the edited units, and grep every other test under
api/tests/ for assertions on these three files]`. Step 11 a3's Legacy profile still matches them. Step 11 r2.1 listed
these files as "strictly untouched" **for Step 11**; this spec owns the change and lands before Step 11.

### d5. `sync-main` Linux port (same contract as `sync-main.ps1`)

Language: stdlib-only Python, run by `/usr/bin/python3` so a venv rebuild never touches it; behaviour is fixed here and pinned by a new guard
`api/tests/deploy/test_linux_sync_main.py` that runs it in CI (`ubuntu-latest`) against a temporary bare repo and a fake
`systemctl`:

1. Runs as `mysite-deploy` in `/opt/my_site`; takes `flock` on `/var/lib/my_site/state/sync/sync.lock`.
2. `git fetch`; fast-forward only, only when on `main`, clean and fast-forwardable; else logs one `skipped:` line and
   exits 0 (never merge, rebase, reset, stash, clean or force; never uploads).
3. Per-step progress files (`sync-applied-web.txt`, `sync-applied-api.txt`) under `/var/lib/my_site/state/sync/`; each
   step diffs from its own last good HEAD, so a failed step retries later without re-running the other.
4. `api/pyproject.toml` or `api/uv.lock` changed ⇒ `uv sync --project api --frozen --group xreader` first; then, when
   anything under `api/` changed and every earlier step succeeded, restart **every enabled long-running non-exec Python
   daemon**: `mysite-api`, `mysite-pair-collector`, `mysite-narrative-bot`, `mysite-collector` (if enabled) and, once
   Step 1 lands, `mysite-research-worker` (SIGTERM; Step 1's lease expiry re-queues an interrupted job) (review r1
   #8). Timers pick up new code on their next run. A failed sync restarts nothing.
5. `web/package.json` or `web/pnpm-lock.yaml` changed ⇒ `pnpm install --frozen-lockfile` in `web/` first (on main since
   19-12-26); if it fails, nothing is built and the old web keeps serving. `web/` changed ⇒ build into `web/.next-staging` under the shared build lock with
   `NEXT_PUBLIC_API_BASE_URL=http://<tailscale-ip>:8000` (islands then `next build`); before the swap, create
   `web/.next-staging/cache` as `mysite-deploy:mysite 2775`; only on success stop `mysite-web`, swap, start, verify
   the served build id; swap back on failure. A swap that leaves no `web/.next` is rebuilt once in the same run.
6. Web-step back-off 15 min → 1 h → 4 h → daily for the same HEAD; a new HEAD resets it.
7. One Telegram alert per failing step per day; exit 1 on a real failure so `systemctl --failed` shows it.
8. Unit control goes through polkit (d8). `mysite-deploy` may `start` / `stop` / `restart` exactly the prod units in
   step 4 plus `mysite-web`. **No `mysite-exec*` unit is ever in its allowlist**: exec units are started, stopped and
   armed only by the owner (signed commands, Step 9–11).

### d6. `watch-api` Linux port

`api/scripts/probe_api_health.py` is reused unchanged (API, web, pair collector targets; `DOWN: <target>` markers;
Telegram escalation in Python). A thin wrapper running as `mysite-watch` restarts only the down unit(s) through polkit
(d8: `mysite-api`, `mysite-web`, `mysite-pair-collector`, nothing else) and re-probes once, exactly as `watch-api.ps1`
does. The Step 11 `exec` target (a6) is added to the same probe when Step 11 lands; it only alerts, it never restarts or
stops an exec unit. It also sends the external heartbeat pings (j3): the `host` ping first, the `api` ping only after a
healthy final probe, `/fail` if the stack stays unhealthy after the restart attempt. Pings are fail-open (j2).

### d7. Power watch (`mysite-power-watch.service`, `User=mysite-power`)

Reads `/sys/class/power_supply/BAT*/{status,capacity}` and the AC adapter's `online` every 30 s
in a plain loop, without a udev rule; reads `positions_open` from `/var/lib/my_site_exec/state/hb/exec_heartbeat.json`
(read-only, group `mysite-exec-hb`); writes nothing to disk.

| Condition | Action |
|---|---|
| AC lost (status `Discharging`) for ≥ 60 s | `urgent` Telegram `host-on-battery` (with `positions_open` from the exec heartbeat); stop `mysite-research-worker`. |
| AC back | `info` `host-on-ac`; start the research worker again only if it was running before. |
| Capacity ≤ 20 % while discharging, or ≤ 15 min estimated left | `urgent` `host-shutting-down` (says `positions_open = true` explicitly when so); stop in order: `mysite-exec` (Step 9 clean disarm, `TimeoutStopSec=60`), `mysite-exec-paper`, `mysite-pair-collector`, `mysite-narrative-bot`, timers, `mysite-api` (supervisor stop + WAL checkpoint), `mysite-web`; `sync`; power off. |
| Battery `energy_full` below 70 % of `energy_full_design` | monthly `info` reminder to replace the cell. |

`[STEP-11 SYNC]` the shutdown alert must not wait for the exec's own watchdog (which is going down too).
At `host-shutting-down` it also sends the external `host` `/fail` with `positions_open` in the body (j3), and logs
`host-shutting-down` to the journal so `mysite-boot-report` can classify the next boot as `battery_orderly` (j4). It still
writes nothing to disk.
`[PLAN VERIFY]` that Step 9's clean disarm leaves the venue-side reduce-only protective stops in place (Step 10 Q1 = A
already forbids resting entries). The 6–12-monthly visual check for a swollen cell is an owner task in the runbook.

### d8. Unit-control authority (polkit, by UID) `[SPIKE: Debian 13 polkit JS rules for org.freedesktop.systemd1.manage-units with the unit and verb, and org.freedesktop.login1.power-off]`

Polkit authorises by the calling **user**, not by the unit, so each power is given to a user that runs exactly one
kind of job (review r1 #2):

| User | May | May not |
|---|---|---|
| `mysite-power` | `stop` the units in the d7 shutdown order, including `mysite-exec` and `mysite-exec-paper`; `start`/`stop` `mysite-research-worker`; `org.freedesktop.login1.power-off` | anything else |
| `mysite-deploy` | `start`/`stop`/`restart` the d5 step 4 units and `mysite-web` | any `mysite-exec*`, power-off, reboot |
| `mysite-watch` | `restart` `mysite-api`, `mysite-web`, `mysite-pair-collector` | any `mysite-exec*`, power-off, reboot |
| `mysite`, `mysite-research`, `mysite-backup`, exec users | nothing | every unit verb, power-off, reboot |

So a compromised API, web, collector or bot process (all `mysite`) cannot stop or disarm `mysite-exec` or power the host
off; its only route to exec stays the D-42 one, a kill request in `state/exec_inbox/` that the exec pulls (Step 11 a5).
A guard checks the polkit rules file against this table (i3).

## (e) Secrets

### e1. One file per consumer, `root:root 0600`, never in git

| File | Keys | Read by | Windows source (re-entered by hand, never copied) | Tag |
|---|---|---|---|---|
| `api.env` | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `LSE_API_KEY`, `PAIR_TRADING_STORE_KEY` (e4); later `FRED_API_KEY` | `mysite-api` | `telegram.dat`, LSE DPAPI file; the store key is new | `[STEP-1 SYNC]` FRED |
| `watch.env` | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | watch-api (`mysite-watch`), sync-main (`mysite-deploy`), power watch (`mysite-power`) | `telegram.dat` | |
| `web.env` | none (file may be empty or absent) | `mysite-web` | — | |
| `pair-trading.env` | `PAIR_TRADING_COINGECKO_DEMO_KEY`, `PAIR_TRADING_STORE_KEY` (e4) | pair collector, pair archive only | pair-trading key store; the store key is new | `[SYNCED 22-12-26]` |
| `narrative.env` | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_TOKEN`, optional `GROQ_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | narrative bot only | `llm_keys.dat`, `telegram.dat` | `[SYNCED 22-12-26]` |
| `attention.env` | Reddit client id/secret, X token, `ATTENTION_X_LIVE` | attention refresh only, each key exported to its own step | `attention_keys.dat` | `[SYNCED 22-12-26]`; Reddit/X stay off behind `mysite_collector` (D-36) |
| `attention-voices.env` | `NARRATIVE_GITHUB_TOKEN`, `NARRATIVE_YOUTUBE_KEY`, `NARRATIVE_NEYNAR_KEY`, `NARRATIVE_MONID_KEY` | attention voices only, each key passed to its own step only | `stream_keys.dat` | `[SYNCED 22-12-26]` |
| `collector.env` | collector settings, Reddit keys if used | collector only (installed disabled) | — | |
| `discovery.env` | `GROQ_API_KEY` (D-41 discovery budget) | `discover_propose` CLI only | — | `[STEP-8 SYNC]` |
| `exec-paper.env` | Step 10 testnet agent key (no control key while Step 10 a5 says `unavailable-binding`) | `mysite-exec-paper` only | `hl-testnet-agent.dat` | `[STEP-10 SYNC]` |
| `heartbeat.env` | `HEARTBEAT_PING_KEY` (bearer secret for the external dead-man's-switch) | systemd `EnvironmentFile=` for `mysite-watch-api`, `mysite-power-watch`, `mysite-boot-report` only | none (new) | `[STEP-11 SYNC]` (j) |
| `operator-llm.env`, `operator-apply.env`, `repair-pr.env`, `agent.env` | section (k) and Step 8A (i) | Steps O, R, 8A | re-entered by hand | `[STEP-O SYNC]` `[STEP-R SYNC]` |
| `exec.env`, `exec-watch.env` | Step 11 a2 | Step 11 units | DPAPI `-Mainnet` | `P3` and `P4*` (Q1 = B) |

The isolation rules of `operating-instructions.md` / `deploy/README.md` carry over 1:1: the web never sees a secret;
`PAIR_TRADING_COINGECKO_DEMO_KEY` is never in the API, web or watch environment; only the API and watch paths see
Telegram, plus the narrative bot as today. The `EnvironmentFile=-` (optional) prefix is kept exactly where the Windows
launcher treats the key as optional; Step 11's exec files keep no `-`.

### e2. Rules

- A secret never appears on an `Environment=` line, in a unit file, a log, a commit or an agent prompt.
- Because Linux keeps a process's initial environment in `/proc/<pid>/environ` (Step 11 W4), each secret-bearing
  consumer runs under a user nothing else shares, or the secret is not secret from that user (`mysite` holds only
  Telegram, LSE, LLM and CoinGecko keys, all of which already share one Windows user today). Exec keys never live under
  `mysite`.
- No Windows DPAPI blob (`*.dat`) is copied to Linux; they are bound to the Windows user and useless there (h3).

### e3. `systemd-creds` / TPM 2.0: non-goal for r1

Reasons: Step 11's validated guard pins `EnvironmentFile=`; credentials sealed to the TPM die with a mainboard or TPM
reset; the code reads environment variables. Revisit as its own decision after `P3`.

### e4. Encrypted CoinGecko store (added 23-12-26)

`api/data/pair_trading/coingecko_store.py` keeps CoinGecko values encrypted with Windows DPAPI. On Linux it refuses to write, and reads answer
"stored CoinGecko file unreadable". The Pair Trading spec (9.5) leaves the Linux side to this spec:

- **Codec.** A second codec in the same module: AES-256-GCM from `cryptography`, a new random 12-byte nonce per file, and a fixed 8-byte
  format mark in front, also passed as associated data. Reading picks the codec by that mark, so it works on Windows too; a file without the mark goes to DPAPI.
  Writing uses AES-GCM when `PAIR_TRADING_STORE_KEY` is set. Without a key it uses DPAPI on Windows and refuses elsewhere. It never writes clear text.
  `cryptography` is in `uv.lock` only through another package today; it becomes a direct dependency.
- **Key.** 32 random bytes in base64, made once in h3 on the laptop. The API reads the store for its pages, the collector and the archive job
  write it, so the key stands in `api.env` and `pair-trading.env`; `host_preflight.py` compares the two without printing them. It is not the CoinGecko demo key, which stays out of the API.
  The key is not in the backup set. **The owner keeps a copy with their other keys**: without it a restored backup cannot open these files.
- **Conversion, in h5, on the PC.** Only the old Windows user can read the DPAPI files. `api/scripts/pair_trading_store_convert.py`, run by the owner
  as that user, asks for the key (hidden prompt, never an argument), decrypts each file in memory and writes the AES-GCM version into the h5 **staging
  folder** under the same relative name. Clear text never reaches a disk or the network. It covers `cache/pair_trading/coingecko/**/*.bin` and
  `cache/pair_trading/supply/archive/coingecko-supply/*/supply_inputs.json`. The PC's own files are never changed, so the h8 rollback keeps working.
  The h5 manifest is made after the conversion.
- **Archive hashes.** The run records under `runs/` hold the SHA-256 of the old bytes. They are history and are not rewritten; the script writes one
  list with old and new hash per file, kept in the archive folder's parent. `[PLAN VERIFY: no reader compares a member with the hash in runs/]`
- **Files that cannot be read** on the PC are listed and left out. The gate passes only when the owner has seen that list; a day that is left out shows as a gap.
- **After a rollback** the PC can read days that the laptop wrote only when it has the new codec and the key. Otherwise those days are fetched again or stay a gap.
- **Other code that works on Windows only:** the PLAN lists every use of `win32`, `os.name == "nt"`, `msvcrt` and `windll` under `api/`, with its Linux
  branch or the reason it needs none. Read on 23-12-26 (main `4c576136`): this store is the only one in a running part that has none. The paused X and
  Reddit collector has its own Windows-only parts and stays off.

## (f) Network boundary, time and updates

### f1. Tailscale

- Hostname `justowling` (final) / `justowling-staging` during h1–h5. MagicDNS on. Device approval and two-factor on the
  tailnet stay as `deploy/README.md` requires.
- ACL tags `[OWNER]`: `tag:mysite-prod` (laptop): owner devices may reach `:3000`, `:8000` and Tailscale SSH;
  `tag:mysite-exec` (not used under Q1 = B; kept in case a separate host ever comes) may reach `tag:mysite-prod:8000` only.
- No Funnel, no `tailscale serve`, no subnet router, no exit node, no advertised routes, no port forwarding, no dynamic
  DNS. Tailscale SSH replaces `sshd` (K9).
- Keep the phone working (Q5 decided): `NEXT_PUBLIC_API_BASE_URL` is baked into the web build and the phone bookmark
  uses the address. At h6, after the old PC releases it, the laptop takes the old address `<private-address>` (edited in
  the Tailscale admin console; the h6 exit check confirms `tailscale ip -4` shows it), so the build, CORS and the
  bookmark stay valid. Fallback if the console refuses: new address, rebuild and new bookmark.
- MagicDNS bookmark (Q5, optional later): `http://justowling:3000` only works if `SCREENER_CORS_ORIGINS` lists that
  origin too (the browser's origin changes, the baked API URL does not); add it at the same time as the bookmark.

### f2. Listeners allowed

At most: `100.x.y.z:8000` (api), `100.x.y.z:3000` (web), and sockets owned by the `tailscaled` process (its WireGuard
UDP port, and `:22` **if** Tailscale SSH shows up as a host socket at all; it may be handled inside `tailscaled`'s
netstack and not appear in `ss`). Never an `sshd` process. Nothing on `0.0.0.0`, `[::]`, the LAN address or loopback
ports other than what `tailscaled` opens. Checked by `ss -ltnup` in the preflight (f4).

### f3. Host firewall (nftables)

- `TS_DEBUG_FIREWALL_MODE=nftables` in `/etc/default/tailscaled` so both live in nftables (V4) `[SPIKE]`.
- One own table `inet host_fw`, `input` hook, `policy drop`: accept `iif lo`; `ct state established,related`;
  `ct state invalid` drop; ICMPv6 neighbour discovery and router advertisement (or IPv6 breaks); DHCPv4 replies on the
  wired NIC; UDP to `tailscaled`'s WireGuard port (default 41641) on the wired NIC, so LAN peers connect directly
  instead of through a DERP relay (WireGuard packets are authenticated); on `iifname "tailscale0"` TCP 3000 and 8000 and
  ICMP echo. Nothing else from the LAN. Whether Tailscale SSH also needs a TCP 22 accept on `tailscale0` in kernel-TUN
  mode is part of the spike below; if it does, TCP 22 on `tailscale0` only.
- `[SPIKE]` under the final `inet host_fw`: (1) `tailscale ping` from the Windows PC to the laptop reports a **direct**
  path, not `via DERP`; (2) Tailscale SSH from the PC and the phone works; (3) the exec self-pull (K10) works; (4) a LAN
  device without Tailscale gets no answer on 22, 3000 and 8000.
- `/etc/nftables.conf` never contains `flush ruleset` (it would wipe Tailscale's tables); it deletes and recreates only
  `inet host_fw`.
- Every remote firewall change runs behind a 5-minute rollback timer (`systemd-run --on-active=5min … nft delete
  table inet host_fw`) that the owner cancels after confirming access.
- Outbound is not filtered in r1 (the providers are many and already allow-listed in code by `PROVIDER_HOSTS` and the
  resource-host guard); exec outbound is restricted per Step 11 a1.

### f4. Host preflight `api/scripts/host_preflight.py` (owner runs as root; imports nothing from `api.execution`)

Generalises Step 11's `exec_host_preflight.py` `[STEP-11 SYNC]`: exit 0 only if every check passes; prints a JSON
report that Step 11's `arm(live)` reads, now with `host_role` (`cohosted_p3` when any non-exec `mysite-*` unit is enabled, else `dedicated_exec`).

Checks: `tailscale funnel status` and `serve status` empty; no advertised routes or exit node; f2 listeners only;
`inet host_fw` present with policy drop; every `/etc/my_site/*.env` `root:root 0600`; every installed `mysite-*` unit
matches its repo template apart from the rendered address; no unit runs as root; `Unattended-Upgrade::Automatic-Reboot
"false"`; chrony synchronised with offset < 50 ms; battery thresholds active; sleep targets masked; data root is a real
directory on ext4 with `noatime`; no `mysite-*` store path under `/home` or `/root` (K14); every c4 directory exists
with exactly its owner, group and mode; the polkit rules file matches d8.

**Listener check per role `[STEP-11 SYNC]`.** Step 11 a1's `exec_host_preflight.py` requires no listener on a
non-loopback address except `tailscaled`; that assumes an exec-only box. The generalised preflight applies one of two
rules, chosen by `host_role`:

| `host_role` | When | Allowed non-loopback listeners (`ss -ltnup`) | `P` tranches it can arm |
|---|---|---|---|
| `cohosted_p3` | any non-exec `mysite-*` unit enabled (this laptop) | at most `100.x:3000` owned by `mysite-web`, `100.x:8000` owned by `mysite-api`, and sockets owned by `tailscaled` (a `:22` socket is allowed only if `tailscaled` owns it, and is never required, since Tailscale SSH may live in its netstack). Any `sshd`, any other owner, or any of these on another address fails. | `P3`, `P4*` (`Q1 = B`) |
| `dedicated_exec` | only `mysite-exec*` units enabled (optional future profile) | none except `tailscaled` (Step 11 a1 unchanged) | `P3`, `P4*` |

In both roles every exec unit keeps `SocketBindDeny=any` and the preflight checks the running exec processes own no
listening socket. `cohosted_p3` allows `P3` and `P4*` (`Q1 = B`, 14-12-26).

### f5. Time

`chrony` with at least two NTS-capable servers plus the Debian pool; `makestep 1 3`. Offset < 50 ms is required by the
preflight; the Step 10/11 Hyperliquid nonce and skew checks stay the authority.

### f6. Updates and reboots

`unattended-upgrades` for the Debian security suite only, `Automatic-Reboot "false"`. `/run/reboot-required` is reported
in the daily Telegram digest `[PLAN VERIFY: digest owner]`. A reboot is an owner action with a short runbook: check no
exec position is open or disarm first, `systemctl stop 'mysite-*'`, reboot, check A3's "all units active". Kernel and
firmware updates only in that window.

## (g) Storage, backups and data durability

### g1. Data root layout

`/var/lib/my_site` mirrors the Windows `DataRoot` (`C:\Users\jamir\AppData\Local\my_site\data`) one-to-one:
`cache/` (including `pair_trading/`, `perp/` if under cache), `state/` (`supervisor.sqlite3`, the API side of the exec
link `exec_inbox/`, `exec_heartbeat.json`, `exec_host_pubkey.pem`, `sync/`, and later `research/experiments.sqlite3`),
`direction/`, `htf/`, `htf-budget/`, `quarantine/`, `llm_onboarding/approved/`, `attention/`, `logs/`, and later
`lake/`, `archive/`, `research/`. The exec ledgers are **not** here: `exec_ledger.sqlite3` and the rest of Step 11's
state live under `/var/lib/my_site_exec/state/`, Step 10's under `/var/lib/my_site_exec_paper/` (c4). Rules:

- Real directory, never a symlink (V5). Never a network share or USB disk.
- Every store that today falls back to `LOCALAPPDATA`/`$HOME` must resolve under the data root on the server. Known:
  the ETF budget ledger (`htf-budget/budget.sqlite3`, `refresh_htf.py` and `supervisor_store.migrate_legacy_etf_budget()`).
  Requirement: it resolves to `<DataRoot>/htf-budget/` when `SCREENER_DATA_ROOT` is set, and it is **moved, never
  reset** at cutover (README: never reset it to bypass the budget) `[PLAN VERIFY: whether RFC-005 already migrated it
  into the supervisor store]`. A new guard fails on any new `LOCALAPPDATA`/`Path.home()` default outside an allowlist
  (i3).
- The exact Windows locations (inside or outside `DataRoot`: `direction\history.sqlite3`, `htf\`, `htf-budget\`,
  `perp` confirmations, the watchlist path) are read from the running launchers with `-DryRun` on cutover day (h1),
  not from this spec.

### g2. Backups (`mysite-backup.timer`, weekly, Sunday 03:30 Europe/Brussels; off-host pull by the Windows PC)

- **What (corrected 22-12-26).** The whole data root, minus a short list. Listing what to include had left out the lake's
  data files, `archive/` and `cache/attention/`; now a new folder is included unless someone excludes it. Excluded:
  `cache/attention/_pc_state/` (browser profiles and sessions, secrets), `lake/tmp/`, `state/research/job_blobs/`, `state/llm/`,
  `state/operator/`, `state/sync/`, `quarantine/`, `logs/`, `research/julia/`, and lock and temp files. The backup fails with an alert
  when it meets a file it cannot read and that is not on this list. The list is one constant in the backup script, with a
  test that names each entry.
- **On the laptop** (`mysite-backup`, read-only on the data root, writes only `/var/lib/my_site_backup/`), three parts:
  1. **Databases:** every SQLite file, found by its file header and not by a list, through the online backup API (never a file
     copy of a live `-wal`/`-shm`; read-only open per the c4 spike), then `PRAGMA integrity_check` must return `ok`. The lake catalog is the
     exception: the backup takes Step 1's newest daily copy from `backups/lake/` and fails if it is older than 2 days.
  2. **Files that never change once written** (`lake/data/`, `archive/`): one mirror that only copies what is new. For the lake it
     copies every data file the chosen catalog copy names. Step 1 keeps replaced files for 7 days, so they are still there.
  3. **All other files:** copied into the dated set.
  Each set has a SHA-256 manifest over all three parts. The 2 newest sets stay. A mirrored lake file goes only when no kept
  set names it; `archive/` files are never removed from the mirror.
- **Exec ledger:** `mysite-backup` cannot read `/var/lib/my_site_exec`. Step 11's daily ledger snapshot is written
  group-readable to a `state/exec_reports/backup/` directory for a `mysite-exec-backup` group that `mysite-backup` joins
  `[STEP-11 SYNC]`.
- **Off-host copy (Q4 decided):** the Windows PC pulls the newest set over Tailscale SSH as a read-only account
  (`mysite-backup` login restricted by the tailnet SSH ACL to the owner's PC) into a dated folder, keeps 8 weekly sets
  and verifies the manifest after the copy (from the mirror it fetches only files it does not have yet, and it keeps a
  mirrored lake file as long as one of its 8 sets names it), using the `scp` that ships with Windows OpenSSH and `Get-FileHash`.
  The PC is not always on: the laptop's daily digest reports the age of the last confirmed pull and alerts once it is
  older than 14 days. An encrypted USB drive can be added later. No cloud target (hard stop).
- A restore drill runs once in h7 and then quarterly: restore from the PC's copy into a scratch root. It passes when the
  direction hash chain and the confirmations chain read `ok`, the lake opens at the restored catalog (in a root other than the one it was written in: the path-move method proven by Step 1's spike, because one `OVERRIDE_DATA_PATH` does not rewrite the stored path) and every table can be
  read, the number of trials in `experiments.sqlite3` equals the manifest, and one random day each of `archive/` and
  `cache/attention/universe_pit/` opens. Before Step 1 exists the lake and trial checks are skipped and reported as skipped.

### g3. What the battery bridge does and does not cover

It turns a short dip into nothing and a long outage into an orderly shutdown with WAL checkpoints (d7). It does not keep
the internet up unless the router has its own UPS (b2), and it does not replace an off-host watchdog for live positions
(a1). The external heartbeat (j) is the independent signal for that case: if the battery bridge, the router UPS and the
uplink all fail, the owner's phone is still alerted by the provider when the pings stop.

## (h) Zero-data-loss cutover (old PC stays the source of truth until h8)

| Phase | Steps | Exit check |
|---|---|---|
| **h1 Prepare** (PC live) | b3 A1–A6 pass; c1–c4 done; Tailscale up as `justowling-staging`; clone `main` to `/opt/my_site`; `uv sync --frozen --group xreader`; `pnpm install --frozen-lockfile` in `web/`. On the PC, record every task's action, arguments and resolved environment (`Get-ScheduledTask`, each launcher's `-DryRun`). | Inventory matches a2; any extra task stops the cutover until classified. |
| **h2 Burn-in on a copy** | Copy a snapshot of the data (online backups + robocopy) to the laptop; run A7 with every prod unit on the copy and **Telegram tokens absent** (no duplicate alerts, no `409` from two bot pollers). | A7 passes; full backend and web tests green on the laptop (X9). |
| **h3 Secrets** | Re-enter each key into its e1 file from the owner's source; nothing copied from `*.dat`. Make `PAIR_TRADING_STORE_KEY` (e4); the owner stores a copy. | `host_preflight.py` env-file checks pass. |
| **h4 Stop the PC (zero-write window)** | No `sync-main.ps1` or archive run in progress; disable every `mysite-*` task and `my_site sync-main`; stop leftover `uvicorn`/`python`/`node`; ports 8000/3000 free; no `.lock`/`.lock.takeover`/`.takeover` under `perp/` and `cache/pair_trading/`. | `Get-ScheduledTask mysite-*` all `Disabled`; no listener. |
| **h5 Export and transfer** | The lake moves from a Windows path to `/var/lib/my_site/lake/` only by the method Step 1's path-move spike proved (it must still hold on the next attach without an override). Every SQLite DB via `sqlite3 <db> ".backup '<dst>'"` + `PRAGMA integrity_check`; every other file tree to a staging folder with timestamps; the CoinGecko store converted into that folder (e4); SHA-256 manifest on the PC; `rsync -a` over Tailscale; `sha256sum -c` on the laptop; integrity check again. Ownership and modes set **per directory exactly as c4** (no blanket `chown -R`); the four files in the root go into `lists/`. Read checks with the app's own readers: the direction hash chain; the confirmations chain (`LogState == ok`); **Pair Trading** `cache/pair_trading/`: every bar partition opens, `_summary.json` and `_budget/` parse, the collector heartbeat parses, row counts per pair equal the PC's export `[SYNCED 22-12-26]`; the newest file of every CoinGecko source and the first and last `coingecko-supply` day open with the store's own reader (e4), and a new value written on the laptop reads back; **Narrative** `llm_onboarding/approved/*.json`, the onboarding `ledger.json` and the bot's budget file parse and match the PC's hashes `[SYNCED 22-12-26]`. | 0 manifest mismatches; every check `ok`. |
| **h6 Identity and build** | Rename the PC in Tailscale first, then the laptop to `justowling` (no `-1` suffix); move the old address `<private-address>` to the laptop (f1, Q5); render units with the address; `SCREENER_CORS_ORIGINS=http://<ip>:3000`; production web build with the baked API URL. | `tailscale status` shows `justowling` once and `tailscale ip -4` shows `<private-address>` (or the fallback in f1). |
| **h7 Staged start** | Start api → `/api/health` ok, `/api/system/status` all datasets known, supervisor heartbeat fresh, zero quarantines, `/api/direction` history intact, `/api/perp/handover` as before; start web → every route from the PC and from the owner's phone over Tailscale; then enable pair collector, archive, narrative bot, attention refresh, attention voices, watch, sync-main, power watch, backup (restore drill once). From a non-Tailscale LAN device, ports 22/3000/8000 refuse. | X1–X8 pass. |
| **h8 Hold and fall back** | Windows `DataRoot` and private folders stay untouched as a cold copy for **14 days**; Windows tasks stay disabled. **Rollback** within 48 h on a blocking hardware, NIC or permission fault: `systemctl stop 'mysite-*'` on the laptop, give the Tailscale name/address back, re-enable the Windows tasks with `deploy\register-tasks.ps1` and the pair/narrative/attention registrars. The supervisor backfills the gap. Any owner decision written on the laptop during those hours (direction, approvals, confirmations) is copied back by hand before the PC restarts, never overwritten. | Owner signs off after 14 days; D-37/D-28 text switches (i1). |

## (i) Governance, sync amendments, files, non-goals and the Hard Exit Gate

### i1. Governance (approved 21-12-26; written into `decisions.md` with the first ops PR)

| Item | Change |
|---|---|
| New **D-43** (**approved 21-12-26** by the owner) "Linux laptop is the production host" | The site and Steps 1–11 run on one always-on headless Linux laptop at home, Tailscale-only, under `deploy/systemd/` units; the Windows PC is a dev workstation. Live exec on that host runs `P3` and `P4*` with same-box isolation and Healthchecks.io off-host alerting (**Q1 = B**, 14-12-26); no second dedicated exec host. No cloud, no paid hosting, D-1 unchanged. |
| D-37 | Live checkout becomes `/opt/my_site` on the laptop, updated only by `mysite-sync-main`; the Windows path is retired at h8. |
| D-28 | "the PC must fast-forward via `sync-main.ps1`" reads "the production host must fast-forward via its sync-main (PowerShell on Windows, the d5 port on Linux)". |
| D-36 | Unchanged ("owner PC" now means the production host). |
| D-42 item 4 / Step 11 Q2 | Amend: one co-hosted Linux production laptop (`justowling`) runs `P3` and `P4*` with `exec-isolated.slice`, separate `/var/lib/my_site_exec*` roots, and Healthchecks.io off-host alerting (**Q1 = B**, 14-12-26); no second dedicated exec host required `[STEP-11 SYNC]`. |
| New **D-45** (**approved 21-12-26** by the owner) "External dead-man's-switch heartbeat" | An outbound-only heartbeat to an external monitoring service is allowed and required for the production host; it is not hosting and not an inbound path, D-1 and the hard stops are unchanged; the ping key is a bearer secret handled per e1 and j2; the exec units get no new network path for it (`Q7` dropped under **Q1 = B**, 14-12-26). |
| `deploy/README.md` | TL;DR and "PC does not have to be always on" rewritten for the laptop; a Linux section (units, env files, firewall, preflight, rollback). Hard-stop box unchanged. `[PLAN VERIFY: test_readme_pins_required_operator_facts]` |
| `CLAUDE.md` / `AGENTS.md` | Their "Owner standing permissions" name `sync-main.ps1` and "the PC checkout"; the wording change needs the owner's diff check before merge (their own rule). |
| `north-star.md` | Unchanged. |

### i2. Touched (for the PLAN; nothing here is written in this SPEC phase)

- New: `deploy/systemd/` units and timers listed in a2 that do not exist yet, plus `prod-core.slice`,
  `research-batch.slice`, `exec-isolated.slice`; `deploy/linux/` templates (`tlp.conf.d` drop-in, `logind.conf.d`
  drop-in, `nftables.conf`, `wait-tailscale-ip`, polkit rule, `chrony` drop-in, `unattended-upgrades` drop-in, power
  watch, install/render script); the d5 sync port under `scripts/pc-sync/`; `api/scripts/host_preflight.py`;
  `api/tests/deploy/test_linux_sync_main.py`, `test_linux_host_files_guard.py`, `test_linux_polkit_rules.py`; `api/tests/tooling_guards/test_no_home_store_paths.py`.
- Edited: `deploy/systemd/mysite-{api,web,collector}.service` (d4); `api/tests/deploy/test_systemd_units_guard.py`
  (Step 11 a3) gains profiles PROD, BATCH, SLICE, PAPER, POWER `[STEP-11 SYNC]`; `refresh_htf.py` /
  `supervisor_store.py` budget-ledger default (K14); `deploy/README.md`; `scripts/pc-sync/README.md`;
  `process/context/{decisions,architecture,operating-instructions,current-state}.md` at UPDATE PROCESS.
- Sync owners: Step 1 (`mysite-research-worker` unit shape, compaction window), Step 8 (`discovery.env`), Step 10
  (`mysite-exec-paper`, `exec-paper.env`, Linux replacement for `register-exec-task.ps1` / `set-hl-agent-key.ps1`),
  Step 11 (`host_role`, guard profiles, power-watch shutdown alert, d4 lifting "strictly untouched"), Narrative and Pair
  Trading `[SYNCED 22-12-26]` (unit commands, schedules, env files, the new `mysite-attention-voices` task).

New for the heartbeat (j): `api/scripts/heartbeat.py`, `deploy/systemd/mysite-boot-report.service`,
`deploy/linux/` boot-report classifier, `api/tests/deploy/test_heartbeat_guard.py`, edits to `probe_api_health.py` and the
watch wrapper (d6), the power watch (d7), `host_preflight.py` (heartbeat file check), `PROVIDER_HOSTS`,
`deploy/README.md` (provider setup, phone setup, key rotation) and `decisions.md` (D-45) at UPDATE PROCESS.

### i3. Guards

Heartbeat guards are in j6 and run with the others.

| Guard | Rule |
|---|---|
| `test_systemd_units_guard.py` (Step 11, extended) | Every file in `deploy/systemd/` matches exactly one profile. New PROD profile: `User=` one of `mysite`, `mysite-deploy`, `mysite-watch`, `mysite-power`, `mysite-backup` as d2 assigns, `Slice=prod-core.slice` (backup: research-batch), the B set, a `MemoryMax=`, `ExecStart=` not `uv run`, `EnvironmentFile=` under `/etc/my_site/`; api/web bind only `100.x.y.z`; every non-listening unit has `SocketBindDeny=any`. BATCH: `Slice=research-batch.slice`, `IPAddressDeny=any` for the worker. PAPER: Step 10 mode flags, `exec-paper.env`, Step 11 H set. OPERATOR, REPAIR-TEST, REPAIR-PR: section (k). AGENT: Step 8A (i). No unit of the order program or of the worker binds `state/direction_computed` (Step V). Retired names (`mysite-htf-refresh`, `mysite-perp-collector`, `mysite-route-feeder`) and any unknown name fail. |
| `test_linux_host_files_guard.py` | `deploy/linux/*` LF-only ASCII; `nftables.conf` has no `flush ruleset`, has `policy drop`, opens only 3000/8000 on `tailscale0`; no exposure words (`PUBLIC_EXPOSURE_WORDS`), no `0.0.0.0`; `unattended-upgrades` drop-in has `Automatic-Reboot "false"`; no secret-looking assignments. |
| `test_linux_sync_main.py` | d5 behaviours 1–8 against a temp repo and a fake `systemctl`. |
| `test_linux_polkit_rules.py` | The polkit rules file grants exactly the d8 table: no rule names `mysite`, `mysite-research`, `mysite-backup` or an exec user; only `mysite-power` gets `power-off` and any verb on `mysite-exec*`; `mysite-deploy` and `mysite-watch` lists contain no `mysite-exec`. |
| Unit paths (in `test_systemd_units_guard.py`) | No unit has `ReadWritePaths=/var/lib/my_site` except `mysite-api`; `mysite-web` has `InaccessiblePaths=/var/lib/my_site`; the research worker writes only `lake/tmp/research-worker`, `research` and `state/research`; every prod and batch unit hides each exec root either with `InaccessiblePaths=` or with `TemporaryFileSystem=<root>:ro` plus exactly the `Bind*Paths=` that d2 lists for it (power watch: `state/hb`; backup: `state/exec_reports/backup`; sync-main and research worker over the data root as in d2); exec units use `/var/lib/my_site_exec*` and `InaccessiblePaths=/var/lib/my_site`. **Nesting check:** in any unit, no `ReadWritePaths=`, `ReadOnlyPaths=`, `BindPaths=` or `BindReadOnlyPaths=` path lies under one of that unit's `InaccessiblePaths=` (planted violation: the r2 power-watch line fails red). |
| `test_no_home_store_paths.py` | No new `LOCALAPPDATA` / `Path.home()` store default in `api/` outside an allowlist that names each existing one with its data-root override. |
| Unchanged and green | `test_deploy_config_shape.py`, `test_cloud_guard.py`, `test_resource_host_guard.py`, `test_git_flow_guard.py`, `test_no_github_data_jobs.py`, `test_live_checkout_safeguards_shape.py` (the Windows script stays until h8 + cleanup). |

### i4. Non-goals

Cloud or paid hosting of the site; a VPS of any kind (no second dedicated exec host under Q1 = B); a public URL, Funnel, `tailscale serve`, port forwarding; OpenSSH on the host; `systemd-creds`/TPM sealing and
full-disk encryption (r1); Kubernetes, Docker or any container runtime; a desktop environment; Wi-Fi as a link; a Tokyo relay host (≈ 230–260 ms RTT Namur–Tokyo is fine for daily and 4-hourly
cadences; only sub-second strategies would need it, and they are out of scope); automatic reboots; moving agent
worktrees onto the server.

### i5. Hard Exit Gate (all must pass before h8 sign-off)

| Gate | Test | Pass condition |
|---|---|---|
| X1 Static guards | i3 guards in CI | Green; each planted violation (a `0.0.0.0` bind, `flush ruleset`, a unit with no `User=`, `uv run` in `ExecStart=`, `mysite-htf-refresh.service`, `Automatic-Reboot "true"`, a `Path.home()` store default, `ReadWritePaths=/var/lib/my_site` on `mysite-web` or the research worker, a polkit rule letting `mysite` or `mysite-deploy` stop `mysite-exec`, an exec unit with `ReadWritePaths=/var/lib/my_site/state`) fails red. |
| X2 Preflight | `host_preflight.py` on the laptop | Exit 0, `host_role = cohosted_p3`; listener check passes under the `cohosted_p3` rule (f4); every c4 directory has its owner, group and mode; f3 spike items 1–4 pass. |
| X3 Exposure | from a LAN device without Tailscale; from the phone with Tailscale on and off | LAN: 22/3000/8000 refused or dropped; phone on: site works; phone off: unreachable. |
| X4 Hardware | b3 A1–A7 | All pass; A1 watts recorded in `current-state.md`. |
| X5 Power loss | A3 with the real units | Alert, orderly stop in d7 order, WAL checkpoint, auto power-on, all units `active` ≤ 5 min, `PRAGMA integrity_check` `ok` on every DB. |
| X6 Data integrity | h5 | 0 SHA-256 mismatches; direction and confirmations chains `ok`; supervisor datasets and row counts equal to the PC's last export. |
| X7 Sync and watch | d5, d6 live | A real merge to `main` reaches the laptop within 15 min, the web swap serves the new build id; stopping `mysite-web` by hand triggers `web_unreachable`, restart and `RECOVERED`. |
| X8 Backups | g2 drill | Restore from the PC's copy into a scratch root passes every check in g2; a planted new top-level folder is in the next set; no file of `_pc_state/` is in any set. |
| X9 Tests on the laptop | `uv run --project api pytest api/ -q`, `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false` | Green apart from the saved baseline failures in `current-state.md`, and `test_trends_step_propagates_the_fetcher_exit_code` now green (V7). |
| X11 External heartbeat | j7 H1 to H7 on the real laptop and phone (Android, Do Not Disturb on) | All pass; both checks UP before the X10 hold starts; each alert path delivered at least once. |
| X10 14-day hold | h8 | No rollback trigger, no unit in a restart loop, no OOM kill, Telegram digest daily. |

## (j) External dead-man's-switch: off-host heartbeat `[STEP-11 SYNC]` `[OWNER]` (added r2.2, 14-12-26)

Replaces the Windows-targeted drafts `process/general-plans/active/external-heartbeat_10-12-26/` (IDEA and SPEC on `main`,
PR #280), which are **superseded** by this section. Their research (provider comparison, ping contract, timing maths)
carries over; their Windows parts (Task Scheduler, DPAPI, PowerShell, `register-tasks.ps1 -AtStartup`, auto-login)
do not apply to this host.

### j1. Why it is needed

Every alert path in this spec runs on the monitored host or on the Windows PC: `mysite-watch-api`, the d7 power watch,
`mysite-exec-watch` and the PC-side backstop (Step 11 a6). A host cannot report its own death, and the PC backstop is
a dev workstation that is not always on and shares the owner's house power. Real incident that motivated it
(10-12-26): the owner's PC lost power at 00:47, the stack stayed down until 07:28 and no alert reached the owner,
because the Telegram sender died with the host. Gaps this closes for the laptop: kernel hang, NIC or uplink loss,
battery bridge exhausted with the router also down, the PC backstop being off, and a stalled systemd timer. It replaces the second-host watchdog requirement from `P4a` (Q1 = B, 14-12-26), at the cost of an outbound HTTPS request every 2 minutes.

D-1 and the hard stops are untouched: no inbound port, no Funnel, no hosting of the site anywhere. An outbound ping to a
monitoring service is not hosting (Telegram is already an outbound third-party dependency). Needs an explicit mention in
D-45 (i1) so the "no cloud" wording cannot be read against it.

### j2. Design

| Item | Decision |
|---|---|
| Provider | Healthchecks.io hosted, free plan (`https://hc-ping.com/`), 20 checks, native Telegram, ntfy and email integrations, "downtime lasted" in recovery messages, EU hosting, BSD-licensed self-host exit path with the same ping API. Better Stack's free tier has no Telegram or webhooks, Cronitor discards POST bodies, UptimeRobot has no free heartbeats, and a self-hosted Kuma needs a VPS that this spec forbids. **Decided 14-12-26 (Q6).** |
| Checks (per machine, named by hostname) | `justowling-host` (the host, network and the systemd timer are alive) and `justowling-api` (the probe passed). Each machine pings only its own checks, so the Windows PC never masks the laptop. |
| Schedule | Simple, period 2 min, **grace 8 min**. Detection about 8 to 10 min after silence. X5 (auto power-on and all units active within 5 min) is shorter than the grace, so a brief outage that self-heals sends no external alert; the d7 `urgent` Telegram still fires on battery. |
| Check settings | "Only POST" allowed methods (blocks link-preview bots), `?create=1` never used. |
| Alert paths (owner, in the provider UI) | (1) **Telegram** (full detail), (2) **ntfy priority 5 (urgent)** to an Android app channel with "Override Do Not Disturb" enabled, topic name a random 128-bit string, no hostnames or IPs in messages (free ntfy.sh topics are unauthenticated), (3) **email** with hourly reminders while down. Android is the owner's phone (decided 14-12-26). Optional later: Pushover Emergency (repeats until acknowledged; price and terms not verified). Telegram does not repeat while down; the owner also sets the Telegram alert chat to bypass Android Do Not Disturb `[OWNER]`. |
| Ping URL | `https://hc-ping.com/<ping-key>/<slug>` with one project ping key. **A bearer secret**: anyone holding it can forge pings and hide an outage. |
| Secret file | New `heartbeat.env` (`HEARTBEAT_PING_KEY`), `root:root 0600`, loaded by systemd through `EnvironmentFile=` for exactly three units: `mysite-watch-api`, `mysite-power-watch`, `mysite-boot-report` (e1). No exec unit, no API, web or narrative unit reads it. Rotation: revoke the key in the provider UI, create a new one, edit the file, restart the three units. Whether revoking the project key leaves existing check UUID URLs alive is **unverified**; `[SPIKE]` at setup and record the answer in `deploy/README.md`. |
| Transport | `api/scripts/heartbeat.py`, stdlib only, `[PLAN VERIFY]` against `test_resource_host_guard.py` and `PROVIDER_HOSTS` (add `hc-ping.com`, and only for the watch, power and boot-report units). It runs `/usr/bin/curl --disable --config -` with the URL on **stdin**, never in `argv`, with `--max-time 5`, no retries, no redirect following (no `-L`), `--fail --silent --show-error`, method POST, and a hard `subprocess` timeout of 7 s that kills the child. Scheme must be `https` and host exactly `hc-ping.com` or the helper refuses. A response body other than `OK` (for example `OK (not found)`) is logged as a misconfiguration. All log text passes a scrubber that removes any `hc-ping.com/...` substring. No retries by design: the next 2-minute run is the retry. |
| Fail-open | The helper returns a boolean and never raises. A provider outage, DNS blackout or TLS failure must not delay or skip any restart, probe or Telegram alert. Total added time per call is at most about 7 s. |

### j3. Where the pings are sent

| Source | Signal | When |
|---|---|---|
| `mysite-watch-api` (every 2 min, d6) | `host` ping | First action of the run, before the probe and before `wait-tailscale-ip`, so it proves the host, systemd, DNS and the uplink independent of Tailscale. |
| same | `api` ping | Only after the final probe result is healthy (including after a successful restart and re-probe). If the stack is still unhealthy after the restart attempt: `api` **`/fail`** with a short body naming the failed targets, so the alert is immediate and not delayed by the grace. |
| `mysite-power-watch` (d7) | `host` `/fail` with a body such as `shutdown battery 18% positions_open=<bool>` | At `host-shutting-down`, just before the stop order, so the owner hears at once even if the shutdown then takes the network down. The recovery ping after the next boot closes the incident with the downtime. `host` `/log` (no state change) on `host-on-battery`. |
| `mysite-boot-report` (new, j4) | `host` `/log` | Once per boot, after the network is up. |

Steady-state pings carry no body and no `/start` signals. A dry-run mode prints which pings would be sent without sending and without reading the key.

### j4. Boot report (`mysite-boot-report.service`, oneshot, `User=mysite-watch`, `SupplementaryGroups=systemd-journal`, ordered after `network-online.target`)

Classifies the previous boot from the persistent journal (c4 already requires it; add `Storage=persistent`) and kernel
pstore, and records one line in the journal plus one `info` Telegram message and the `/log` body (under 2 KB):

| Evidence in `journalctl -b -1` and pstore | Classification |
|---|---|
| `host-shutting-down` from `mysite-power-watch` followed by a normal poweroff | `battery_orderly` (battery threshold reached; includes `positions_open`) |
| logind "System is rebooting" or "powering off", no earlier `host-shutting-down` | `planned_reboot` / `planned_poweroff` (the initiator is in the same lines) |
| a panic record in `/sys/fs/pstore` | `kernel_panic` |
| the previous journal simply ends, no shutdown target, no pstore record | `abrupt` (sudden power loss, hang or hard reset; the journal cannot tell these apart, and the message says so) |

The service's reported downtime is a lower bound (detection lag of up to the grace period); `journalctl --list-boots`
timestamps are the authoritative timeline. The free tier keeps only the last 100 pings per check (about 3 h 20 min at
this cadence), so the journal line and the Telegram message are the durable record, not the provider's ping log.

### j5. Install and provisioning (owner steps, added to `deploy/README.md`)

1. In the provider: create the project and the `justowling-host` and `justowling-api` checks (Simple 2 min, grace 8 min, Only POST), add the Telegram, ntfy (priority 5) and email integrations, set the email reminder.
2. On the phone: ntfy app, subscribe to the random topic, enable "Override Do Not Disturb" for it; Telegram alert chat exempted from Do Not Disturb.
3. On the laptop: create `/etc/my_site/heartbeat.env` (`root:root 0600`), run `host_preflight.py` (f4 gains a check that the file exists, is `0600` and is referenced by exactly three units), enable `mysite-boot-report.service`.
4. Run the X11 drills (below).
5. Cutover (h7): create the checks before h8 and confirm both are UP before the 14-day hold starts. The Windows PC never pings these checks and no Windows build of the heartbeat is made.

### j6. Guards (extends i3)

| Guard | Rule |
|---|---|
| `test_heartbeat_guard.py` (new) | `heartbeat.py` allows only `https` and host `hc-ping.com`; passes the URL on stdin, never `argv`; has `--max-time 5`; has no `--retry`, no `-L`/`--location`, no `-v`/`--verbose`; never raises (a fault-injection test with a blackholed host returns within 8 s); the scrubber removes `hc-ping.com/<anything>`; `HEARTBEAT_PING_KEY` is referenced only by the three allowed units; no exec unit loads `heartbeat.env`; no repo file contains a ping URL (regex `hc-ping\.com/[0-9a-zA-Z_-]{8,}`) or a real key. |
| `test_systemd_units_guard.py` | The three heartbeat units are the only ones with `EnvironmentFile=/etc/my_site/heartbeat.env`; `mysite-boot-report.service` matches the POWER-or-WATCH profile with `User=mysite-watch`, a `MemoryMax=`, `Slice=prod-core.slice`. |
| `test_resource_host_guard.py` | `hc-ping.com` appears in the allow-list only for the heartbeat helper and nowhere under `api/execution/`. |

### j7. Acceptance (X11, new row in i5)

| ID | Drill | Pass |
|---|---|---|
| H1 | Run the helper under `mysite-watch` and check the response. | Exit 0, body exactly `OK`, the check turns UP. |
| H2 | Send a plain GET to a check URL. | Ignored or rejected (Only POST). The key appears nowhere in logs, `ps` output or the journal. |
| H3 | Blackhole DNS and port 443 on the laptop, then run `mysite-watch-api`. | The helper returns within 8 s, restart logic still runs, no error escapes. |
| H4 | Stop `mysite-watch-api.timer` for 11 min with the phone in Do Not Disturb. | The Telegram, ntfy (audible, despite Do Not Disturb) and email alerts arrive within about 12 min. Restart it: exactly one recovery message with the downtime. |
| H5 | Unplug the router for 11 min (laptop on AC). | Same alerts as H4. |
| H6 | A3 (pull AC to the test threshold). | Immediate `/fail` at the shutdown, d7 Telegram, orderly stop, auto power-on, recovery message, boot report says `battery_orderly`. |
| H7 | Hard-reset the laptop. | After boot the report says `abrupt`; after `systemctl reboot` it says `planned_reboot`. |
| H8 | `P4a` rollout check (Step 11): both laptop checks (`justowling-host`, `justowling-api`) UP, and one H4 drill passed within the last 30 days. | Recorded in the rollout checklist; an owner gate, not read by `arm(live)`. |

### j8. Non-goals

A Windows build, self-hosting the monitor, SMS or phone-call escalation (paid), pinging from any exec unit, and a
heartbeat for the Windows PC.

## Owner decisions and open questions

| # | Question | Status |
|---|---|---|
| Q1 | Where live trading runs once the laptop is the server: (A) laptop for `P3`, dedicated box for `P4*`; (B) laptop for all tranches, amending D-42 and Step 11; (C) no live on the laptop. | **Decided 14-12-26: B** (supersedes 10-12-26 A). One Linux server laptop (`justowling`) runs all tranches `P3` and `P4*` with same-box isolation (`exec-isolated.slice`, separate `/var/lib/my_site_exec*` roots) and Healthchecks.io off-host alerting (Q6); no second dedicated exec host. Amends D-42 item 4 and Step 11 a1/L14 `[STEP-11 SYNC]`. |
| Q2 | Which laptop (b2). | **Decided 10-12-26:** refurbished Dell Latitude 5450 (Core Ultra 5 135U, 32 GB DDR5, 2 TB Kingston KC3000 or Samsung 990 PRO TLC+DRAM): Intel I219 NIC, Dell AC Recovery, 50/55 % via `dell_laptop`. Backup choice: refurbished ThinkPad T14 Gen 5 AMD (Ryzen 7 PRO 8840U) for a better EU deal or more 16-thread headroom. Purchase is `[OWNER]`; b1 R7 checks apply to either. |
| Q3 | Router UPS (b2, b5, g3). | **Decided: yes.** A 12 V DC mini-UPS (≈ €35–€50) for the RUT241 (9–30 VDC, < 6.5 W), with a barrel-to-4-pin cable, so Tailscale and the d7 Telegram alerts still get out during an outage (b5). `[OWNER]` purchase; A3 is repeated with the house power off to prove the alert arrives. |
| Q4 | Backup target (g2). | **Decided:** weekly pull to the Windows PC over Tailscale as the primary off-host copy, 8 weekly sets; an encrypted USB drive may be added later (g2). |
| Q5 | Keep the old Tailscale address `<private-address>` for the laptop (f1). | **Decided: yes**, moved at h6 so the phone bookmark keeps working; later the owner may also bookmark `http://justowling:3000`, which needs that origin in `SCREENER_CORS_ORIGINS` (f1). |
| Q6 | External heartbeat provider (j2). | **Decided 14-12-26:** Healthchecks.io hosted free plan. Phone is Android with Do Not Disturb bypass (decided 14-12-26). Alternatives and why rejected are in j2. |
| Q7 | Dedicated exec host (`P4a`) egress to `hc-ping.com` for `mysite-exec-watch` only (Step 11 a1 amendment). | **Dropped 14-12-26 (superseded by Q1 = B).** No separate `P4a` dedicated exec host exists, so `mysite-exec-watch` needs no `hc-ping.com` egress. |

## Review log (r1 → r2, owner review 10-12-26)

| # | Sev | Finding | Fix in r2 |
|---|---|---|---|
| 1 | CRITICAL | `/var/lib/my_site` `0750 mysite:mysite` locked every other user out of their subdirectories, while class P gave the research worker write on the whole root. | c4 permission table: data root `root:root 0751`, per-owner subdirectories, `state/research/` for the queue, read-only lake for the worker; h5 sets ownership per directory. Deviation from the proposed patch: `state/` is `mysite:mysite 2751`, not `root:root`, because SQLite must create `-wal`/`-shm` beside `supervisor.sqlite3`. |
| 2 | CRITICAL | Power watch as `mysite` meant polkit rights for every `mysite` process to stop exec and power off. | Users `mysite-power`, `mysite-watch`, `mysite-deploy`; d8 authority table; `mysite` controls nothing; new polkit guard. |
| 3 | CRITICAL | Co-hosted exec shared `state/` with the API (inbox and heartbeat collisions, exec write on prod DBs). | Separate roots `/var/lib/my_site_exec` and `/var/lib/my_site_exec_paper`; HTTP-only link; `InaccessiblePaths=` both ways (c4, K16). |
| 4 | HIGH | sync-main had no writable caches under `ProtectHome`/`ProtectSystem`; `.next/cache` could fail web start. | `CacheDirectory=my_site-deploy` with `UV_CACHE_DIR`, `XDG_CACHE_HOME`, npm and pnpm store paths; `-` prefix on the web's cache path; sync-main creates `.next-staging/cache` `2775` before the swap (d2, d5). |
| 5 | HIGH | Class P gave every unit write on the whole data root, web included. | Base set B has no write path; per-unit write/read-only/inaccessible paths (d2); guard row in i3. |
| 6 | HIGH | Listener rule assumed a host `:22` socket; inbound WireGuard not considered. | f2/f4 allow `:22` only if owned by `tailscaled` and never require it; f3 accepts UDP 41641 on the wired NIC and spikes a direct (non-DERP) path. |
| 7 | HIGH | Legacy guard assertions unchecked; `SocketBindDeny=any` unspiked for outbound tools. | Checked (V9: substrings only); `[PLAN VERIFY]` re-run kept; `SocketBindDeny=any` spike against git, uv, pnpm, httpx, DNS and Telegram (d2). |
| 8 | MEDIUM | Only `mysite-api` restarted after an `api/` change; exec not explicitly excluded. | d5 step 4 restarts every enabled non-exec Python daemon; step 8 and d8 exclude `mysite-exec*`. |
| 9 | MEDIUM | Cutover did not verify Pair Trading and Narrative state. | h5 read checks for `cache/pair_trading/` and `llm_onboarding/` `[SYNCED 22-12-26]`. |
| 10 | — | Owner's router identified (Teltonika RUT241, 4G, unlimited data). | b5, K18, V10; A4 threshold 90 Mbit/s; Q3 specifics. |

## Review log (r2 → r2.1, owner review 10-12-26)

| # | Sev | Finding | Fix in r2.1 |
|---|---|---|---|
| 1 | CRITICAL | `ReadOnlyPaths=` / `ReadWritePaths=` nested under `InaccessiblePaths=` (power watch, sync-main, backup; also the research worker's `state/research`) is refused by systemd. | Confirmed in systemd.exec(5). Nesting rule under the B set; those four units use `TemporaryFileSystem=<root>:ro` + exact `Bind*Paths=` (`-` prefix where Step 11 may not exist yet); guard nesting check. |
| 2 | HIGH | Exec, paper and backup roots fell on the 80 GB `/`. | c2: one LVM group, a logical volume per root (`data`, `exec`, `execpaper`, `backup`), `/` only for OS, checkout, caches and journal; preflight checks each mount. |
| 3 | MEDIUM | g1 still placed `experiments.sqlite3` and `exec_ledger.sqlite3` in `state/`; b5 implied matching the 9 V stock adapter. | g1 matches c4; b5 says any regulated 12 V mini-UPS fits the 9–30 VDC input, pinout to confirm against the manual. |

## Review log (r2.1 → r2.2, 14-12-26)

| # | Change | Where |
|---|---|---|
| 1 | Added section (j) external dead-man's-switch; the Windows heartbeat drafts are superseded. Provider Q6 and exec-host egress Q7 added. | (j), a1, a2, d6, d7, e1, g3, i1 D-45, i2, i5 X11, Q6, Q7 |
| 2 | Touches Step 11 a1 and a6 and the P4a rollout checklist (`[STEP-11 SYNC]`), the governance draft (D-45) and the specs README. | Step 11, governance draft, README |

## Sources checked (10-12-26)

`main` `bf6ac2f`: `deploy/README.md` (hard stops, RFC-005 section, attention refresh, narrative bot),
`deploy/systemd/mysite-{api,web,collector}.service`, `deploy/register-*.ps1`, `deploy/watch-api.ps1`,
`deploy/_common.ps1`, `scripts/pc-sync/README.md`, `api/data/cache.py`, `api/data/direction_store.py`,
`api/data/htf_store.py`, `api/data/supervisor_store.py`, `api/scripts/refresh_htf.py`,
`api/tests/deploy/test_deploy_config_shape.py`, `api/tests/deploy/test_live_checkout_safeguards_shape.py`,
`api/tests/tooling_guards/` (listing, `test_cloud_guard.py`, `test_resource_host_guard.py`), `.github/workflows/ci.yml`,
`process/context/{decisions,north-star,current-state}.md`. Branches: `claude/quant-step1-specs` `8f3e8e0`
(governance r3 D-42, Step 1 r5), `claude/quant-step10-nautilus-hl-spec` `ae95f90`,
`claude/quant-step11-live-tca-decay-spec` `b755217`; Step 9 r2 (project copy). Narrative zero-cost pipeline SPEC v2.2 and
follow-up RESEARCH (project copies) for new tasks. External:
[TLP battery care vendor specifics](https://linrunner.de/tlp/settings/bc-vendors.html),
[Debian 13 "trixie" release notice](https://www.debian.org/News/2025/20250809),
[Ubuntu 26.04 LTS release notes](https://documentation.ubuntu.com/release-notes/26.04/changes-since-previous-interim),
[Tailscale firewall mode](https://tailscale.com/docs/features/firewall-mode),
[NautilusTrader on PyPI](https://pypi.org/project/nautilus-trader/),
[Teltonika RUT241 datasheet v1.60](https://www.assetworks.com/eam/wp-content/uploads/sites/8/2026/06/Datasheet_RUT241_1.60_compressed.pdf),
[Teltonika RUT241 flyer 2025](https://teltonika-networks.com/cdn/products/2024/06/667aa67385e600-84379338/data-and-flyer/rut241-flyer-2025-v15.pdf); everything else (tariffs, TCO, idle watts,
battery ageing figures, laptop prices, Namur–Tokyo RTT) is taken from the owner's research document and marked as an
estimate.

## (k) Steps O and R: users, units, keys and guards (22-12-26)

This is the one place that defines them. Step O r2.1 1.3 and Step R d5 describe what the parts do; names, users and
paths come from here. The units start with Step O phase O-4 and Step R phase R4b. If the cutover (h8) comes earlier, the
Windows tasks of O-0 to O-3 and R4a move over as `mysite-operator-llm` and `mysite-narrative-bot`.

| Unit | User (groups) | Env file | Writable | Other | Memory |
|---|---|---|---|---|---|
| `mysite-operator-llm.service` + `mysite-operator.timer` (oneshot) | `mysite-operator-llm` (`mysite-llm`, `mysite-operator`) | `operator-llm.env`: `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_TOKEN`, `GROQ_API_KEY`; `GEMINI_API_KEY` only once the owner switches Gemini on for Step R | `BindPaths=/var/lib/my_site/state/llm /var/lib/my_site/state/operator/results/llm` | `TemporaryFileSystem=/var/lib/my_site:ro` + `BindReadOnlyPaths=/var/lib/my_site/state/operator/requests/llm`; network: the LLM hosts only, enforced by `PROVIDER_HOSTS` | `MemoryMax=512M` |
| `mysite-operator-apply.service` (long running; from O-4 it takes the place of `mysite-narrative-bot`) | `mysite` (`mysite`, `mysite-operator`) | `operator-apply.env`: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `NARRATIVE_GITHUB_TOKEN` (read-only) and, if the O-2 PLAN needs it, its own copy of the CoinGecko demo key; no LLM key | `/var/lib/my_site/llm_onboarding /var/lib/my_site/state/operator` + the coin ledger's folder `[PLAN VERIFY]` | `ReadOnlyPaths=/var/lib/my_site` | `MemoryMax=1G` |
| `mysite-repair-test.service` + `.timer` (oneshot, every 5 min, R4b) | `mysite-repair` (`mysite-operator`) | none | `BindPaths=/var/lib/my_site/state/operator/results/test` | `PrivateNetwork=yes`; `TemporaryFileSystem=/var/lib/my_site:ro` + `BindReadOnlyPaths=/var/lib/my_site/state/operator/requests/test`; the shadow child is a separate transient unit, network limited to the adapter's hosts (Step R d5); how `mysite-repair` may start it (one polkit rule in the d8 table, or a fixed unit) is a `[SPIKE]` for the R4b PLAN | `MemoryMax=2G`, `Slice=research-batch.slice` |
| `mysite-repair-pr.service` + `.timer` (oneshot, every 5 min, R4b) | `mysite-repair-pr` (`mysite-operator`) | `repair-pr.env`: the GitHub token | `BindPaths=/var/lib/my_site/state/operator/results/pr` | `TemporaryFileSystem=/var/lib/my_site:ro` + `BindReadOnlyPaths=/var/lib/my_site/state/operator/requests/pr`; runs no adapter code | `MemoryMax=256M` |

- **Base set B** (d2) applies to all four, with `UMask=0007` for the units that write `state/llm` or `state/operator`.
- **One Telegram reader.** Telegram gives updates to one reader per bot token, so `mysite-narrative-bot` and
  `mysite-operator-apply` never run together (`Conflicts=`).
- **Directories:**

| Path | Owner:group, mode | Holds |
|---|---|---|
| `/var/lib/my_site/state/llm` | `mysite:mysite-llm 2770` | `llm_buckets.sqlite3`, created in advance as `0660`. Writers: narrative bot, `mysite-operator-llm`, `mysite-agent`, Step 8's proposer. Same mode and retry rule as `state/research` (Step 8A (i)) |
| `/var/lib/my_site/state/operator` | `mysite:mysite-operator 2770` | The exchange folders below. Group `mysite-operator`: `mysite`, `mysite-operator-llm`, `mysite-repair`, `mysite-repair-pr` |

- `mysite-narrative-bot` keeps its own row in d2 until O-4 and gains `/var/lib/my_site/state/llm` and
  `/var/lib/my_site/state/operator` as writable paths from O-1.
- **Exchange folders** in `state/operator/`, all `2770` with group `mysite-operator`. One JSON file per job, named by job
  id, written once and atomically. The side that wrote the request removes both files after it has stored the result.

  | Folder | Written by | Read by |
  |---|---|---|
  | `requests/llm/` | Step O: apply (the bot until O-4). Step R: `mysite-api` | `mysite-operator-llm`, highest priority first |
  | `results/llm/` | `mysite-operator-llm` | the side that asked |
  | `requests/test/`, `requests/pr/` | `mysite-api` | `mysite-repair-test`, `mysite-repair-pr` |
  | `results/test/`, `results/pr/` | `mysite-repair-test`, `mysite-repair-pr` | `mysite-api` |
  | `results/owner/` | apply (the bot until O-4): the owner's Telegram answers about repairs | `mysite-api` |

- **Repair episodes.** Only `mysite-api` writes `repair_episodes` in `supervisor.sqlite3`, through `supervisor_store.py`: a
  supervisor job writes the requests and reads the results. No other unit in this table can open that database.
- **Test runner.** Only the runner writes `results/test/`. It starts the patched code in a child that cannot see that folder
  (bubblewrap, no network) `[SPIKE: Debian 13, at the R4b PLAN]`, so the patched code cannot write its own verdict. A job
  that already has a result file is skipped.
- **Owner commands for research** (`discover_propose`, `run_pysr`, `zone_plan`, `zone3_unlock`, `discovery_setup`) never run as
  root: root-owned files would lock the units out. `deploy/linux/owner-run <command>` wraps `systemd-run --pty --wait` with
  `UMask=0007`. `discover_propose` runs as `mysite-agent` with `discovery.env`; the others run as `mysite-research` without
  keys, and only `discovery_setup` has network.
- **Guards** (`test_systemd_units_guard.py`): profile OPERATOR (the two operator units: exact user, env file and paths of
  the table; `operator-llm.env` never named by apply, and `TELEGRAM_`/GitHub files never named by the LLM unit), REPAIR-TEST
  (no `EnvironmentFile=`, `PrivateNetwork=yes`), REPAIR-PR (`repair-pr.env` only). A unit named `mysite-repair-propose`
  fails as unknown. `host_preflight.py` checks the users, groups, directories and exchange folders.

## Note: Step 8A (15-12-26)

`step-08a-research-agent-spec.md` (r1.3.1, D-46 approved 18-12-26) section (i) adds: user `mysite-agent` (group
`mysite-research`), `mysite-research-agent.service` + `.timer` under `research-batch.slice`, env file
`/etc/my_site/agent.env` (Anthropic and Groq keys), and an AGENT profile in `test_systemd_units_guard.py`. Outbound
stays unfiltered as in (f).

r1.2 (16-12-26, owner review) found a defect that exists here today: `state/research/` (`2770`) is written by
`mysite-api` and the research worker, both with `UMask=0027`, so a ledger database created by one of them is `0640`
and the other gets `SQLITE_READONLY`. Step 8A (i) settles it: the install step pre-creates `experiments.sqlite3`,
`experiments_placebo.sqlite3` and `experiments_shadow.sqlite3` as `mysite:mysite-research 0660`
(missing file = startup failure); the worker and the agent run with `UMask=0007`; `mysite-api` keeps `0027`
(SQLite gives `-wal`/`-shm` the database file's mode `[SPIKE]`; fallback `chmod 0660` in `experiments_queue.py`).
The agent unit takes the full Base set B and the nesting pattern `TemporaryFileSystem=/var/lib/my_site:ro` +
`BindPaths=/var/lib/my_site/state/research /var/lib/my_site/state/llm`, with no path globs. The ops PLAN applies the umask and pre-created files
even when Step 8A comes later, since the API + worker pair needs them.

r1.3 (18-12-26, owner audit; corrected 22-12-26: Python cannot set persistent WAL) adds: a first open that fails with
`SQLITE_READONLY` or `SQLITE_CANTOPEN` is retried 3 times, 50 ms apart; a `tmpfiles.d` line creates
`state/research` as `2770 mysite mysite-research`; the Debian 13 spike adds `systemd-analyze verify` and
write/`EROFS`/`ENOENT` checks for the agent unit.

## Note: Step 12 (18-12-26)

`step-12-portfolio-trade-tracking-spec.md` (r1.1.1, D-47 approved 19-12-26) adds `<DataRoot>/state/portfolio/portfolio.sqlite3` (owned by
`mysite`, written by `mysite-api`'s supervisor job) and the owner file `<DataRoot>/portfolio/accounts.json`; both go
into the c4 directory table and the weekly backup (g2), since the venue serves only the latest 10,000 fills.

## Owner approval 21-12-26

D-43 and D-45 approved (decisions brief, option A). The owner's answer asked to confirm that Q1 = B (all live
tranches on the laptop) was intended. Checked: Q1 was changed from A to B on 14-12-26, and r2.2 already carries it
everywhere: the f4 table lets `host_role = cohosted_p3` arm `P3` and `P4*`; Step 11 Q1 is marked superseded; Step 11 b1
item 7 and L14 gate `P4a` on the Linux host class and the Healthchecks.io checks, not on `dedicated_exec`. No change
needed. The role name `cohosted_p3` predates Q1 = B and reads like "P3 only"; PLAN may rename it to `cohosted`
`[PLAN VERIFY]`.

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | On main | Effect |
|---|---|---|
| New task | `mysite-attention-voices` with four keys in `stream_keys.dat` | New unit, env file and h7 step |
| Refresh task | New steps `close_archive`, `perp_oi`, `dex_activity`, `shadow_signals`, `calibration`; calibration is a step, not a task | Unit runs the step list on main at PLAN |
| `sync-main.ps1` | Installs web dependencies when the lock file changed | d5 step 5 |
| Pair Trading launchers | `api.data.pair_trading.collector` with `PAIR_TRADING_COLLECTOR=1`; archive `api/scripts/pair_trading_archive_supply.py`, exit codes 0 to 3 | Units use the same module, flag and codes (1 and 3 count as failed, 2 as success with a warning) |
| Bot | `SCREENER_NARRATIVE_BOT=1` and `SCREENER_REFRESH_WORKER=0` | Both set on the unit |
| MF-1a archives | `archive/` and `state/hl_archive/` under the data root | Included in the h5 transfer and manifest |
| Approach choices | Were left open | All five settled in the text |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Steps O and R | New section (k): one table for their users, units, env files, directories and guard profiles. c4, e1 and i3 point to it. |
| Queue path | Step 1 now creates `state/research/experiments.sqlite3` itself and Step 2 puts `job_blobs/` beside it; nothing moves at the cutover. |
| Step 11 roots | Step 11 a1 to a5 now use the c4 exec roots, so the guard and the units agree. |
| Voices task | PR #344 is merged: hourly 00:30 to 05:30 UTC. |
| Second audit: data root folders | c4 gains `backups`, `workspaces`, `perp` and `portfolio`, and `lists` for four files that main writes directly in the data root (`watchlist.json`, `equities.json`, `layout.json`, `chart_markers.json`). `h5` moves those four into `lists/`. |
| Second audit: `research/` | The worker writes its results there (Steps 5 and 8), but its unit could not see the folder. c4, d2 and the i3 guard corrected. |
| Second audit: repair results | No more `StandardOutput=file:`. Section (k) has one folder per direction, and only `mysite-api` writes `repair_episodes`. |
| Second audit: owner commands | Run through `owner-run`, never as root (k). |
| Backup set (g2, found while writing Step C) | The weekly set left out the lake's data files, `archive/` and `cache/attention/`. It now takes the whole data root minus a named list, and the restore drill opens the lake. |
| CoinGecko store (found 23-12-26 while writing Step Q) | The store works on Windows only, and this spec had no Linux side. New section e4, one key in e1, a conversion in h5 and read checks. |
| Step Q (approved 23-12-26) | `mysite-exec-paper.service` gets `KillMode=mixed`, like `mysite-exec.service` (Step 11 a2), so that a stop reaches the order program and not the filter on its output. The unit guard checks both. |
| Step V (approved 23-12-26) | c4 has two new directories, the unit guard one new rule. Both directories are in the weekly backup, because g2 takes everything that is not excluded. The option price archive falls under `archive/`. |
| The site's private address (23-12-26) | Written as `<private-address>` from now on. It is the PC's present Tailscale address, which moves to the laptop at h6; the owner reads it in the Tailscale app. |
| Consistency check (23-12-26) | Two table rows still said that only tranche `P3` runs on the laptop; under Q1 = B `P4*` does too. D-41, D-43, D-45, D-46 and D-47 are marked approved. |
