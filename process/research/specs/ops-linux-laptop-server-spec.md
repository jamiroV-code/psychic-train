---
name: research:ops-linux-laptop-server-spec
description: "Ops SPEC: move the justowling production stack from the owner's Windows PC to a 24/7 headless Debian 13 business laptop on mains power (battery capped at 45-55 % as a built-in DC UPS), reachable only over Tailscale. Covers the host role and topology against D-42 and Step 11, hardware requirements and purchase acceptance tests, the OS and power baseline, the systemd unit set with cgroup v2 slices (prod-core, research-batch, exec-isolated), per-service 0600 secrets, the nftables + Tailscale boundary, Linux ports of sync-main and watch-api, storage and backups, the zero-data-loss Windows-to-Linux cutover with a 48 h rollback, the [STEP-n SYNC] and [POST-MERGE SYNC] amendments, and the hard exit gate."
keywords: linux, laptop, server, 24/7, headless, debian 13, trixie, ubuntu 24.04, systemd, cgroup v2, slice, memorymax, tlp, charge threshold, battery, dc ups, power-watch, ac power on, ac recovery, rj45, nvme, tbw, ext4, noatime, tailscale, nftables, magicdns, environmentfile 0600, systemd-creds, unattended-upgrades, chrony, sync-main, watch-api, live checkout, d-37, d-42, step 11, exec host, host_role, migration, cutover, sqlite backup, sha256 manifest, rollback
date: 10-12-26
revision: r1 (10-12-26)
status: DRAFT. No PLAN, no code. Owner Q1 decided 10-12-26 (option A, laptop runs P3 only, dedicated exec host from P4a).
---

# Ops: 24/7 Linux laptop server for the site and the quant platform

**STATUS: DRAFT r1 (Q1 DECIDED: A; PENDING POST-MERGE SYNC).** Spec only: requirements, contracts and acceptance
gates; no implementation plan, no production code. Tags: `[STEP-n SYNC]` an amendment to an earlier quant spec that
must land with or before the step that needs it; `[POST-MERGE SYNC]` depends on the Narrative or Pair Trading work
still being merged and must be re-read against `main` after those merges; `[SPIKE]` a fact the PLAN must prove on the
real laptop or pinned versions before code; `[PLAN VERIFY]` re-check on `main` at PLAN; `[OWNER]` an owner action or
purchase that no agent performs; `[INNOVATE]` an approach choice deliberately left open.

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
| K1 | One laptop runs production **and** Steps 9–11 including `mysite-exec` live, isolated by `exec-isolated.slice`. | D-42 item 4 (draft) and Step 11 a1: the live exec host "runs only the `mysite-exec*` units"; default host a home mini-PC on UPS. Step 11 Q2 allows the (co-hosted) Windows PC to run `live` for `P3` only; `P4*` needs `host_class = linux`, which a co-hosted Linux laptop would satisfy by accident. | Laptop = the "PC" role for Steps 1–10 and `P3` live (same risk the owner accepted in Q2). `P4*` needs a **dedicated** exec host. New preflight field `host_role ∈ {cohosted_p3, dedicated_exec}`; `P4*` requires `dedicated_exec` `[STEP-11 SYNC]`. **Owner Q1 = A (10-12-26).** |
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
| K12 | Groq key belongs to the narrative env. | `deploy/_common.ps1` loads an **optional** `groq_api_key` for the narrative bot; D-41 draft gives discovery its own Groq budget through `llm_client.py`. | Narrative env may hold an optional Groq key `[POST-MERGE SYNC]`; the discovery CLI gets a separate env file `[STEP-8 SYNC]` (e1). |
| K13 | Existing units are ready to copy. | `deploy/systemd/mysite-{api,web,collector}.service` have **no `User=`** (they would run as root), use `uv run` (writes caches), bind `100.x.y.z` with no wait for the Tailscale address, and the web unit has no writable `.next/cache`. | The three units are hardened in place (d4) `[STEP-11 SYNC: Y9 and "strictly untouched" lifted for this spec]`; `test_deploy_config_shape.py`'s existing assertions stay true. |
| K14 | Several POSIX defaults "just work". | `refresh_htf.py` and `supervisor_store.migrate_legacy_etf_budget()` resolve the ETF budget ledger under `LOCALAPPDATA` or **`~/.local/share/my_site/htf-budget`**; with `ProtectHome=yes` and a system user that path is wrong or unreadable, and the README says never reset that ledger. | No store may resolve under `$HOME` on the server: a new guard and an explicit data-root path for the budget ledger (g1, i3). |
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
| V8 | Existing systemd units: `User=` absent, `ExecStart=/usr/local/bin/uv run --project api --frozen …`, `--host 100.x.y.z`; guard `test_systemd_units_syntax_and_environment_file_isolation` requires LF-only ASCII, the three sections, `SCREENER_DATA_ROOT=/var/lib/my_site`, `EnvironmentFile=-/etc/my_site/`, no `0.0.0.0`, no `TELEGRAM_BOT_TOKEN=`. | d4 keeps every asserted line. |

## (a) Host role and topology

### a1. Roles

| Machine | Role after cutover | Runs |
|---|---|---|
| **Laptop** (`justowling`, Debian 13) | Production host = "the PC" in Steps 1–11. `host_role = cohosted_p3`. | API + supervisor, web, collectors, narrative bot, timers, `mysite-research-worker` (Steps 1–8), exec `dry_run` / `testnet` / `shadow_paper` (Steps 9–10), and **`P3` micro-live only** (Q1 option A). |
| Windows PC | Development workstation. | Agent worktrees, owner browser, Claude Code. No `mysite-*` task enabled (h8). Never a second writer. |
| Dedicated exec host (later, `P4*` only) | Step 11 a1 unchanged: only `mysite-exec*`. `host_role = dedicated_exec`. | Pulls the feed from the laptop over Tailscale; the laptop is its off-host backstop (Step 11 a6). Hardware and spend are a separate owner decision (D-42 Q1). |

Why `P3` may run on the shared laptop but `P4*` may not: on one box a power loss, kernel panic or NIC failure takes
down `mysite-exec`, `mysite-exec-watch` and the PC-side backstop together, so nobody is told that positions are open.
The owner accepted that for `P3` on the Windows PC (Step 11 Q2); it is not acceptable once tranches grow. The DC-UPS
power watch (g3) narrows but does not close that gap: a house-wide outage also takes the router down.

**Watchdog during co-hosted `P3` (stated explicitly).** On the laptop only the local `mysite-exec-watch.service` (and the
same-host `probe_api_health.py` exec target, Step 11 a6) runs 24/7. A host cannot watch itself: if the laptop hangs,
loses power past the battery bridge or drops off the network, no alert about open positions is sent. The DC-UPS power
watch (d7) covers a power cut with an orderly, alerted shutdown; it does not cover a kernel hang or a network loss.
This is the residual risk the owner accepted for `P3` (Q1 = A). A **true second-host watchdog is mandatory from `P4a`**:
the dedicated exec host and the laptop then watch each other (the laptop keeps the PC-side backstop of Step 11 a6), and
`arm(live)` for `P4a` requires `host_role = dedicated_exec` plus a fresh off-host backstop heartbeat
`[STEP-11 SYNC]`.

### a2. What runs where (Windows today → Linux unit)

| Windows task / launcher (main) | Linux unit | Schedule / type | Slice | Tag |
|---|---|---|---|---|
| `mysite-api` (`start-api.ps1`, `run-hidden.vbs`) | `mysite-api.service` | simple, `Restart=on-failure` | prod-core | |
| `mysite-web` (`start-web.ps1`, `next start`) | `mysite-web.service` | simple | prod-core | |
| `mysite-watch-api` (`watch-api.ps1` every 2 min) | `mysite-watch-api.service` + `.timer` | oneshot, `OnUnitActiveSec=2min` | prod-core | |
| `my_site sync-main` (`sync-main.ps1` every 15 min) | `mysite-sync-main.service` + `.timer` | oneshot, `OnUnitActiveSec=15min` | prod-core | |
| `mysite-pair-collector` (`deploy/pair-trading/start-pair-collector.ps1`) | `mysite-pair-collector.service` | simple | prod-core | `[POST-MERGE SYNC]` |
| `mysite-pair-archive` (daily 12:00 local) | `mysite-pair-archive.service` + `.timer` | oneshot, `OnCalendar=*-*-* 12:00:00 Europe/Brussels`, `Persistent=true` | prod-core | `[POST-MERGE SYNC]` |
| `mysite-narrative-bot` (at logon, 3 restarts) | `mysite-narrative-bot.service` | simple, `Restart=on-failure` | prod-core | `[POST-MERGE SYNC]` |
| `mysite-attention-refresh` (daily 07:40 local) | `mysite-attention-refresh.service` + `.timer` | oneshot, `OnCalendar=*-*-* 07:40:00 Europe/Brussels`, `Persistent=true` | prod-core | `[POST-MERGE SYNC]` (narrative v4 may add `mysite-attention-calibration` weekly; BC-26 moves the four `monid` slots into the supervisor, not units) |
| `mysite-collector` (paused `turned_off_manual`) | `mysite-collector.service` | simple; **installed disabled** | prod-core | stays off (D-36 switch) |
| `mysite-collector-doctor` (daily, offline) | `mysite-collector-doctor.service` + `.timer` | oneshot; installed disabled with the collector | prod-core | |
| Windows Firewall rule `mysite-collector-browser-block` | nftables `meta skuid` rule for the harvest browser's user | only if the collector is ever enabled | — | `[SPIKE]` |
| — (Step 1, not yet deployed) | `mysite-research-worker.service` | simple, `Nice=10` | research-batch | `[STEP-1 SYNC]` |
| `deploy/register-exec-task.ps1` (Step 10, testnet / shadow) | `mysite-exec-paper.service` | simple | exec-isolated | `[STEP-10 SYNC]` |
| Step 11 units | `mysite-exec{,-watch,-tca}.service`, `mysite-exec-tca.timer` | Step 11 a2 | exec-isolated | `P3` only on this host |
| — (new) | `mysite-power-watch.service` | simple, 30 s loop | prod-core | g3 |
| — (new) | `mysite-backup.service` + `.timer` | oneshot, weekly | research-batch | g2 |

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
| A4 | NIC under `pcie_aspm.policy=powersupersave` + TLP runtime PM: `iperf3` 10 min each way, then 72 h soak. | ≥ 900 Mbit/s; zero `NETDEV WATCHDOG` / link resets in `journalctl -k`; package C-states reached (`powertop` or `turbostat`). |
| A5 | Thermal: 2 h all-core load (`stress-ng --cpu 0`) on the stand. | No thermal shutdown; sustained clocks within 15 % of the first 5 min; NVMe ≤ 70 °C (`nvme smart-log`). |
| A6 | NVMe health. | `nvme smart-log`: 0 media errors, ≥ 99 % spare; drive model is TLC + DRAM as ordered. |
| A7 | 7-day burn-in with the full prod set pointed at a **copy** of the data (h2), never the live stores. | No unit restart loop, no OOM kill, A1 still holds. |

### b4. Cost envelope (research estimates, not verified)

At a marginal €0.39–€0.49/kWh (ORES Namur, 2026) each continuous watt costs ≈ €3.4–€4.3 per year. A tuned laptop
(≈ 7–10 W average with daily compute peaks) is estimated at ≈ €25–€45/year, against ≈ €175–€220/year for the current
≈ 51 W desktop running 24/7. Scheduling batch jobs in the ORES off-peak windows (11:00–17:00, 22:00–07:00) saves only
a few euros a year; idle watts dominate. A1 replaces these numbers with a measurement. Cloud VPS pricing is not
compared because cloud hosting stays forbidden for the site (`deploy/README.md`, D-1).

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

| Mount | FS | Options | Notes |
|---|---|---|---|
| `/` (≈ 80 GB) | ext4 | defaults, `noatime` | OS, `/opt/my_site` (live checkout), venvs, `node_modules`. |
| `/var/lib/my_site` (rest of the disk) | ext4 | `noatime`, `tune2fs -m 1` | `SCREENER_DATA_ROOT`. ext4 over XFS because XFS cannot shrink and the workload is SQLite-heavy; no Btrfs (copy-on-write amplification under WAL). |
| swap | file on `/` | 8 GiB, `vm.swappiness=10` | Headroom against a burst OOM kill of `mysite-api`; slices still cap each tenant (d1) `[SPIKE: confirm no thrash in A7]`. |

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

### c4. Users and directories

| Path / user | Owner, mode | Purpose |
|---|---|---|
| `/opt/my_site` | `mysite-deploy:mysite-deploy`, `0755` | Live checkout (D-37 equivalent). Written **only** by `mysite-sync-main.service`. Services read it. |
| `/var/lib/my_site` | `mysite:mysite`, `0750` | Data root, same relative layout as the Windows `DataRoot` (g1). |
| `/var/lib/my_site/state/exec*` | per Step 11 a2 | Exec users and heartbeat groups exactly as Step 11 defines. |
| `/etc/my_site/*.env` | `root:root 0600` | One file per service (e1). |
| `mysite` | system user, no login shell, home `/nonexistent` | api, web, pair collector, narrative bot, attention refresh, watch, power watch. |
| `mysite-research` | system user | research worker (reads lake `READ_ONLY`, writes `state/experiments.sqlite3` and `lake/tmp/research-worker/`). |
| `mysite-deploy` | system user | sync-main: owns the checkout, the venv and `web/.next*`; may restart named units through a polkit rule (d5). |
| `mysite-exec`, `mysite-exec-watch`, groups `mysite-exec-hb` | Step 11 a2 | Unchanged. |

No unit runs as root except the power watch's final `systemctl poweroff` (through polkit, d7) and the owner's install
steps. Logs go to the journal (`journalctl -u mysite-*`), persistent, `SystemMaxUse=2G`; the existing file logs under
`<DataRoot>/logs/` stay where the code writes them.

## (d) Systemd units, slices and the Linux ports

### d1. Slices (cgroup v2), sized for 32 GB / 8c16t

| Slice | `CPUWeight` | `IOWeight` | Memory | Members |
|---|---|---|---|---|
| `prod-core.slice` | 500 | 500 | `MemoryLow=4G` | api, web, watch, sync, pair collector/archive, narrative bot, attention refresh, collector(s), power watch |
| `research-batch.slice` | 50 | 100 | `MemoryMax=16G`, `CPUQuota=1000%` (≤ 10 of 16 threads) | research worker, backup |
| `exec-isolated.slice` | 1000 | 1000 | `MemoryMin=1G` | `mysite-exec*`, `mysite-exec-paper` |

A batch job can never take more than 10 threads or 16 GB, and the API and exec keep CPU and I/O priority. On a 6-core
laptop the PLAN scales `CPUQuota` to `(threads − 6) × 100 %` `[PLAN VERIFY]`.

### d2. Unit contract (prod-core and batch; exec per Step 11)

| Unit | `User=` | `EnvironmentFile=` | `ExecStart=` (venv interpreter, never `uv run`) | Memory | Hardening class |
|---|---|---|---|---|---|
| `mysite-api` | `mysite` | `-/etc/my_site/api.env` | `/opt/my_site/api/.venv/bin/python -m uvicorn api.main:app --host 100.x.y.z --port 8000 --workers 1` | `MemoryHigh=4G`, `MemoryMax=6G` | P |
| `mysite-web` | `mysite` | `-/etc/my_site/web.env` (holds nothing secret) | `/usr/bin/node /opt/my_site/web/node_modules/next/dist/bin/next start -H 100.x.y.z -p 3000` (cwd `web/`) `[PLAN VERIFY: same as start-web.ps1]` | `MemoryHigh=1536M`, `MemoryMax=2G` | P + `ReadWritePaths=/opt/my_site/web/.next/cache` `[SPIKE]` |
| `mysite-watch-api` | `mysite` | `-/etc/my_site/watch.env` | `… -m api.scripts.probe_api_health …` via the d6 wrapper | `MemoryMax=256M` | P |
| `mysite-sync-main` | `mysite-deploy` | `-/etc/my_site/watch.env` (Telegram alert only) | the d5 port | `MemoryMax=3G` (web build) | P − `ReadWritePaths=/opt/my_site` |
| `mysite-pair-collector` | `mysite` | `-/etc/my_site/pair-trading.env` | as `start-pair-collector.ps1` `[POST-MERGE SYNC]` | `MemoryHigh=1G`, `MemoryMax=2G` | P |
| `mysite-pair-archive` | `mysite` | `-/etc/my_site/pair-trading.env` | as `start-pair-archive.ps1` `[POST-MERGE SYNC]` | `MemoryMax=2G` | P |
| `mysite-narrative-bot` | `mysite` | `-/etc/my_site/narrative.env` | `… -m api.data.attention.llm_onboarding_bot` with `SCREENER_NARRATIVE_BOT=1` `[POST-MERGE SYNC]` | `MemoryHigh=512M`, `MemoryMax=1G` | P |
| `mysite-attention-refresh` | `mysite` | `-/etc/my_site/attention.env` | the step list of `run-attention-refresh.ps1`, same order, fatal/non-fatal rules and `attention_refresh_failed` alert `[POST-MERGE SYNC]` `[INNOVATE: shell wrapper vs a Python driver]` | `MemoryMax=2G` | P |
| `mysite-collector` (+ doctor) | `mysite` | `-/etc/my_site/collector.env` | existing unit's module, `--group xreader` venv | `MemoryMax=2G` | P |
| `mysite-research-worker` | `mysite-research` | none (no keys, no network) | `… -m api.scripts.research_worker run` | `MemoryMax=` from the Step 1 soak (≥ DuckDB `memory_limit` + 2 GB) `[SPIKE]` | P + `IPAddressDeny=any`, `RestrictAddressFamilies=AF_UNIX`, `Nice=10`, `Environment=TMPDIR=/var/lib/my_site/lake/tmp/research-worker` |
| `mysite-power-watch` | `mysite` | `-/etc/my_site/watch.env` | d7 | `MemoryMax=128M` | P |
| `mysite-backup` | `mysite` | none | g2 | `MemoryMax=1G` | P + `ReadWritePaths=` the backup target only |

Every unit: `Environment=SCREENER_DATA_ROOT=/var/lib/my_site`, `Environment=PYTHONUNBUFFERED=1`, `WorkingDirectory=/opt/my_site`,
`After=`/`Wants=network-online.target tailscaled.service` where it uses the network, `Slice=` per d1.
Every timer: `Persistent=true`, local-time schedules written with the `Europe/Brussels` zone suffix so DST is explicit.

**Hardening class P** (prod): `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`,
`PrivateDevices=yes`, `ProtectKernelTunables=yes`, `ProtectControlGroups=yes`, `LockPersonality=yes`,
`RestrictRealtime=yes`, `UMask=0027`, `ReadWritePaths=/var/lib/my_site`, a `MemoryMax=`. Not `SocketBindDeny=any`
for api/web (they listen); `SocketBindDeny=any` for every other prod unit, which never listens. The venv is built by
sync-main (`uv sync --project api --frozen --group xreader`, plus `--group execution` only into the separate exec venv
Step 10 defines), so `ProtectSystem=strict` never meets a `uv` cache write (Step 11 Y9).

### d3. Binding to the Tailscale address

`start-api.ps1` waits (bounded) for the Tailscale address before binding; the Linux units must too. Requirement: an
`ExecStartPre=` helper (`deploy/linux/wait-tailscale-ip`, bounded 120 s, exit non-zero on timeout so `Restart=` retries)
that checks `tailscale ip -4` equals the address rendered into the unit. Not `net.ipv4.ip_nonlocal_bind=1` (it would
let a typo bind silently). The repo keeps the `100.x.y.z` placeholder (as today and as Step 11 a2 requires); the
owner's install step renders the real address into `/etc/systemd/system/` copies `[INNOVATE: render script vs
drop-in files]`. CORS and the web build use the same address (h6).

### d4. Changes to the three existing units `[STEP-11 SYNC]`

Add `User=mysite`, `Slice=prod-core.slice`, the P hardening set, `MemoryMax=`, the d3 `ExecStartPre=`, and switch
`ExecStart=` from `uv run` to the venv interpreter (api, collector) or `node … next start` (web). Keep every line
`test_systemd_units_syntax_and_environment_file_isolation` asserts (V8). Step 11 a3's Legacy profile (common checks only)
still matches them. Step 11 r2.1 listed these three files as "strictly untouched" **for Step 11**; this spec owns the
change and lands before Step 11.

### d5. `sync-main` Linux port (same contract as `sync-main.ps1`)

Language `[INNOVATE: POSIX shell vs stdlib-only Python]`; behaviour is fixed here and pinned by a new guard
`api/tests/deploy/test_linux_sync_main.py` that runs it in CI (`ubuntu-latest`) against a temporary bare repo and a fake
`systemctl`:

1. Runs as `mysite-deploy` in `/opt/my_site`; takes `flock` on a lock file under `/var/lib/my_site/state/`.
2. `git fetch`; fast-forward only, only when on `main`, clean and fast-forwardable; else logs one `skipped:` line and
   exits 0 (never merge, rebase, reset, stash, clean or force; never uploads).
3. Per-step progress files (`sync-applied-web.txt`, `sync-applied-api.txt`) under `/var/lib/my_site/state/sync/`; each
   step diffs from its own last good HEAD, so a failed step retries later without re-running the other.
4. `api/pyproject.toml` or `api/uv.lock` changed ⇒ `uv sync --project api --frozen --group xreader`; only on success
   `systemctl restart mysite-api` (and the other Python prod units whose code changed `[PLAN VERIFY: the ps1 restarts
   only mysite-api]`).
5. `web/` changed ⇒ build into `web/.next-staging` under the shared build lock with
   `NEXT_PUBLIC_API_BASE_URL=http://<tailscale-ip>:8000` (islands then `next build`); only on success stop
   `mysite-web`, swap, start, verify the served build id; swap back on failure. A swap that leaves no `web/.next` is
   rebuilt once in the same run.
6. Web-step back-off 15 min → 1 h → 4 h → daily for the same HEAD; a new HEAD resets it.
7. One Telegram alert per failing step per day; exit 1 on a real failure so `systemctl --failed` shows it.
8. Unit restarts go through a polkit rule that allows `mysite-deploy` to `restart`/`stop`/`start` exactly the listed
   `mysite-*.service` names and nothing else `[SPIKE: Debian 13 polkit JS rules]`.

### d6. `watch-api` Linux port

`api/scripts/probe_api_health.py` is reused unchanged (API, web, pair collector targets; `DOWN: <target>` markers;
Telegram escalation in Python). A thin wrapper restarts only the down unit(s) through the d5 polkit rule (granted to
`mysite` for `mysite-api`, `mysite-web`, `mysite-pair-collector` only) and re-probes once, exactly as `watch-api.ps1`
does. The Step 11 `exec` target (a6) is added to the same probe when Step 11 lands.

### d7. Power watch (`mysite-power-watch.service`)

Reads `/sys/class/power_supply/BAT*/{status,capacity}` and the AC adapter's `online` every 30 s
`[INNOVATE: loop vs udev + timer]`:

| Condition | Action |
|---|---|
| AC lost (status `Discharging`) for ≥ 60 s | `urgent` Telegram `host-on-battery` (with `positions_open` when an exec heartbeat says so); `systemctl stop mysite-research-worker`. |
| AC back | `info` `host-on-ac`; start the research worker again only if it was running before. |
| Capacity ≤ 20 % while discharging, or ≤ 15 min estimated left | `urgent` `host-shutting-down`; stop in order: `mysite-exec` (Step 9 clean disarm, `TimeoutStopSec=60`), `mysite-exec-paper`, `mysite-pair-collector`, `mysite-narrative-bot`, timers, `mysite-api` (supervisor stop + WAL checkpoint), `mysite-web`; `sync`; `systemctl poweroff`. |
| Battery `energy_full` below 70 % of `energy_full_design` | monthly `info` reminder to replace the cell. |

`[STEP-11 SYNC]` with an exec in `live` and positions open, the shutdown alert must say so and must not wait for the
exec's own watchdog (which is going down too). `[PLAN VERIFY]` that Step 9's clean disarm leaves the venue-side
reduce-only protective stops in place (Step 10 Q1 = A already forbids resting entries). The 6–12-monthly visual check
for a swollen cell is an owner task in the runbook.

## (e) Secrets

### e1. One file per consumer, `root:root 0600`, never in git

| File | Keys | Read by | Windows source (re-entered by hand, never copied) | Tag |
|---|---|---|---|---|
| `api.env` | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `LSE_API_KEY`; later `FRED_API_KEY` | `mysite-api` | `telegram.dat`, LSE DPAPI file | `[STEP-1 SYNC]` FRED |
| `watch.env` | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | watch, sync-main, power watch | `telegram.dat` | |
| `web.env` | none (file may be empty or absent) | `mysite-web` | — | |
| `pair-trading.env` | `PAIR_TRADING_COINGECKO_DEMO_KEY` | pair collector, pair archive only | pair-trading key store | `[POST-MERGE SYNC]` |
| `narrative.env` | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_TOKEN`, optional `GROQ_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | narrative bot only | `llm_keys.dat`, `telegram.dat` | `[POST-MERGE SYNC]` |
| `attention.env` | Reddit client id/secret, X token, `ATTENTION_X_LIVE` | attention refresh only, each key exported to its own step | `attention_keys.dat` | `[POST-MERGE SYNC]`; Reddit/X stay off behind `mysite_collector` (D-36) |
| `collector.env` | collector settings, Reddit keys if used | collector only (installed disabled) | — | |
| `discovery.env` | `GROQ_API_KEY` (D-41 discovery budget) | `discover_propose` CLI only | — | `[STEP-8 SYNC]` |
| `exec-paper.env` | Step 10 testnet agent/control keys | `mysite-exec-paper` only | `hl-testnet-agent.dat` | `[STEP-10 SYNC]` |
| `exec.env`, `exec-watch.env` | Step 11 a2 | Step 11 units | DPAPI `-Mainnet` | `P3` only on this host |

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

## (f) Network boundary, time and updates

### f1. Tailscale

- Hostname `justowling` (final) / `justowling-staging` during h1–h5. MagicDNS on. Device approval and two-factor on the
  tailnet stay as `deploy/README.md` requires.
- ACL tags `[OWNER]`: `tag:mysite-prod` (laptop): owner devices may reach `:3000`, `:8000` and Tailscale SSH;
  `tag:mysite-exec` (future dedicated host, Step 11) may reach `tag:mysite-prod:8000` only.
- No Funnel, no `tailscale serve`, no subnet router, no exit node, no advertised routes, no port forwarding, no dynamic
  DNS. Tailscale SSH replaces `sshd` (K9).
- Keep the phone working: `NEXT_PUBLIC_API_BASE_URL` is baked into the web build and the phone bookmark uses the
  address. Preferred `[SPIKE]`: after the old PC releases it, assign the laptop the old address `100.112.66.11` in the
  admin console; fallback: new address, rebuild (h6) and update the bookmark.

### f2. Listeners allowed

Exactly: `100.x.y.z:8000` (api), `100.x.y.z:3000` (web), and `tailscaled`'s own sockets. Nothing on `0.0.0.0`, `[::]`,
the LAN address or loopback ports other than what `tailscaled` opens. Checked by `ss -ltnup` in the preflight (f4).

### f3. Host firewall (nftables)

- `TS_DEBUG_FIREWALL_MODE=nftables` in `/etc/default/tailscaled` so both live in nftables (V4) `[SPIKE]`.
- One own table `inet host_fw`, `input` hook, `policy drop`: accept `iif lo`; `ct state established,related`;
  `ct state invalid` drop; ICMPv6 neighbour discovery and router advertisement (or IPv6 breaks); DHCPv4 replies on the
  wired NIC; on `iifname "tailscale0"` TCP 3000 and 8000 and ICMP echo. Nothing else from the LAN. Whether Tailscale SSH
  (`:22`, served by `tailscaled`) also needs an accept rule in kernel-TUN mode is a `[SPIKE]`; if it does, TCP 22 on
  `tailscale0` only.
- `/etc/nftables.conf` never contains `flush ruleset` (it would wipe Tailscale's tables); it deletes and recreates only
  `inet host_fw`.
- Every remote firewall change runs behind a 5-minute rollback timer (`systemd-run --on-active=5min … nft delete
  table inet host_fw`) that the owner cancels after confirming access.
- Self-pull of the exec feed (K10) to the laptop's own `100.x` address must work under this table `[SPIKE]`.
- Outbound is not filtered in r1 (the providers are many and already allow-listed in code by `PROVIDER_HOSTS` and the
  resource-host guard); exec outbound is restricted per Step 11 a1.

### f4. Host preflight `api/scripts/host_preflight.py` (owner runs as root; imports nothing from `api.execution`)

Generalises Step 11's `exec_host_preflight.py` `[STEP-11 SYNC]`: exit 0 only if every check passes; prints a JSON
report that Step 11's `arm(live)` reads, now with `host_role` (`cohosted_p3` when any non-exec `mysite-*` unit is enabled, else `dedicated_exec`).

Checks: `tailscale funnel status` and `serve status` empty; no advertised routes or exit node; f2 listeners only;
`inet host_fw` present with policy drop; every `/etc/my_site/*.env` `root:root 0600`; every installed `mysite-*` unit
matches its repo template apart from the rendered address; no unit runs as root; `Unattended-Upgrade::Automatic-Reboot
"false"`; chrony synchronised with offset < 50 ms; battery thresholds active; sleep targets masked; data root is a real
directory on ext4 with `noatime`; no `mysite-*` store path under `/home` or `/root` (K14).

**Listener check per role `[STEP-11 SYNC]`.** Step 11 a1's `exec_host_preflight.py` requires no listener on a
non-loopback address except `tailscaled`; that assumes an exec-only box. The generalised preflight applies one of two
rules, chosen by `host_role`:

| `host_role` | When | Allowed non-loopback listeners (`ss -ltnup`) | `P` tranches it can arm |
|---|---|---|---|
| `cohosted_p3` | any non-exec `mysite-*` unit enabled (this laptop) | only on the `tailscale0` address: `:3000` owned by `mysite-web`, `:8000` owned by `mysite-api`, `:22` owned by `tailscaled` (Tailscale SSH); plus `tailscaled`'s own sockets. Anything else, or any of these on another address, fails. | `P3` only |
| `dedicated_exec` | only `mysite-exec*` units enabled | none except `tailscaled` (Step 11 a1 unchanged) | `P3`, `P4*` |

In both roles every exec unit keeps `SocketBindDeny=any` and the preflight checks the running exec processes own no
listening socket. `arm(live)` for a `P4*` tranche refuses `cohosted_p3` with `host-role-not-dedicated`.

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
`cache/` (including `pair_trading/`, `perp/` if under cache), `state/` (`supervisor.sqlite3`, later `experiments.sqlite3`,
`exec_ledger.sqlite3`), `direction/`, `htf/`, `quarantine/`, `llm_onboarding/approved/`, `attention/`, `logs/`, and
later `lake/`, `archive/`, `research/`. Rules:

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

### g2. Backups (`mysite-backup.timer`, weekly, Sunday 03:30 Europe/Brussels)

- Each SQLite database through the online backup API (never a file copy of a live `-wal`/`-shm`), then
  `PRAGMA integrity_check` must return `ok`. Covered: `state/supervisor.sqlite3`, `direction/history.sqlite3`, the ETF
  budget ledger, `htf` checkpoints, later `lake/catalog.sqlite3` (Step 1 keeps its own 14 daily catalog backups) and
  `exec_ledger.sqlite3`.
- Append-only files (`perp` confirmations and CSV/JSONL history, `llm_onboarding/approved/`, `htf/`) by `rsync`
  with a SHA-256 manifest.
- Target `[OWNER]`: an encrypted external drive on the laptop, or a pull from the Windows PC over Tailscale; keep 8
  weekly sets. No cloud target (hard stop).
- A restore drill runs once in h7 and then quarterly: restore into a scratch root and verify the direction hash chain
  and the confirmations chain read `ok`.

### g3. What the battery bridge does and does not cover

It turns a short dip into nothing and a long outage into an orderly shutdown with WAL checkpoints (d7). It does not keep
the internet up unless the router has its own UPS (b2), and it does not replace an off-host watchdog for live positions
(a1).

## (h) Zero-data-loss cutover (old PC stays the source of truth until h8)

| Phase | Steps | Exit check |
|---|---|---|
| **h1 Prepare** (PC live) | b3 A1–A6 pass; c1–c4 done; Tailscale up as `justowling-staging`; clone `main` to `/opt/my_site`; `uv sync --frozen --group xreader`; `pnpm install --frozen-lockfile` in `web/`. On the PC, record every task's action, arguments and resolved environment (`Get-ScheduledTask`, each launcher's `-DryRun`). | Inventory matches a2; any extra task stops the cutover until classified. |
| **h2 Burn-in on a copy** | Copy a snapshot of the data (online backups + robocopy) to the laptop; run A7 with every prod unit on the copy and **Telegram tokens absent** (no duplicate alerts, no `409` from two bot pollers). | A7 passes; full backend and web tests green on the laptop (X9). |
| **h3 Secrets** | Re-enter each key into its e1 file from the owner's source; nothing copied from `*.dat`. | `host_preflight.py` env-file checks pass. |
| **h4 Stop the PC (zero-write window)** | No `sync-main.ps1` or archive run in progress; disable every `mysite-*` task and `my_site sync-main`; stop leftover `uvicorn`/`python`/`node`; ports 8000/3000 free; no `.lock`/`.lock.takeover`/`.takeover` under `perp/` and `cache/pair_trading/`. | `Get-ScheduledTask mysite-*` all `Disabled`; no listener. |
| **h5 Export and transfer** | Every SQLite DB via `sqlite3 <db> ".backup '<dst>'"` + `PRAGMA integrity_check`; every other file tree to a staging folder with timestamps; SHA-256 manifest on the PC; `rsync -a` over Tailscale; `sha256sum -c` on the laptop; integrity check again; `chown -R mysite:mysite`; verify the direction hash chain and confirmations chain (`LogState == ok`) with the app's own readers. | 0 manifest mismatches; every check `ok`. |
| **h6 Identity and build** | Rename the PC in Tailscale first, then the laptop to `justowling` (no `-1` suffix); take over the old address if possible (f1); render units with the address; `SCREENER_CORS_ORIGINS=http://<ip>:3000`; production web build with the baked API URL. | `tailscale status` shows `justowling` once. |
| **h7 Staged start** | Start api → `/api/health` ok, `/api/system/status` all datasets known, supervisor heartbeat fresh, zero quarantines, `/api/direction` history intact, `/api/perp/handover` as before; start web → every route from the PC and from the owner's phone over Tailscale; then enable pair collector, archive, narrative bot, attention refresh, watch, sync-main, power watch, backup (restore drill once). From a non-Tailscale LAN device, ports 22/3000/8000 refuse. | X1–X8 pass. |
| **h8 Hold and fall back** | Windows `DataRoot` and private folders stay untouched as a cold copy for **14 days**; Windows tasks stay disabled. **Rollback** within 48 h on a blocking hardware, NIC or permission fault: `systemctl stop 'mysite-*'` on the laptop, give the Tailscale name/address back, re-enable the Windows tasks with `deploy\register-tasks.ps1` and the pair/narrative/attention registrars. The supervisor backfills the gap. Any owner decision written on the laptop during those hours (direction, approvals, confirmations) is copied back by hand before the PC restarts, never overwritten. | Owner signs off after 14 days; D-37/D-28 text switches (i1). |

## (i) Governance, sync amendments, files, non-goals and the Hard Exit Gate

### i1. Governance (drafted here, recorded at UPDATE PROCESS after owner approval)

| Item | Change |
|---|---|
| New **D-43** (draft) "Linux laptop is the production host" | The site and Steps 1–10 run on one always-on headless Linux laptop at home, Tailscale-only, under `deploy/systemd/` units; the Windows PC is a dev workstation. Live exec on that host only for `P3`; `P4*` on a dedicated host with an off-host watchdog (Q1 = A). No cloud, no paid hosting, D-1 unchanged. |
| D-37 | Live checkout becomes `/opt/my_site` on the laptop, updated only by `mysite-sync-main`; the Windows path is retired at h8. |
| D-28 | "the PC must fast-forward via `sync-main.ps1`" reads "the production host must fast-forward via its sync-main (PowerShell on Windows, the d5 port on Linux)". |
| D-36 | Unchanged ("owner PC" now means the production host). |
| D-42 item 4 / Step 11 Q2 | Add: a shared Linux production host counts like the Windows PC in Q2 (`P3` only); `P4*` requires `host_role = dedicated_exec` `[STEP-11 SYNC]`. |
| `deploy/README.md` | TL;DR and "PC does not have to be always on" rewritten for the laptop; a Linux section (units, env files, firewall, preflight, rollback). Hard-stop box unchanged. `[PLAN VERIFY: test_readme_pins_required_operator_facts]` |
| `CLAUDE.md` / `AGENTS.md` | Their "Owner standing permissions" name `sync-main.ps1` and "the PC checkout"; the wording change needs the owner's diff check before merge (their own rule). |
| `north-star.md` | Unchanged. |

### i2. Touched (for the PLAN; nothing here is written in this SPEC phase)

- New: `deploy/systemd/` units and timers listed in a2 that do not exist yet, plus `prod-core.slice`,
  `research-batch.slice`, `exec-isolated.slice`; `deploy/linux/` templates (`tlp.conf.d` drop-in, `logind.conf.d`
  drop-in, `nftables.conf`, `wait-tailscale-ip`, polkit rule, `chrony` drop-in, `unattended-upgrades` drop-in, power
  watch, install/render script); the d5 sync port under `scripts/pc-sync/`; `api/scripts/host_preflight.py`;
  `api/tests/deploy/test_linux_sync_main.py`, `test_linux_host_files_guard.py`; `api/tests/tooling_guards/test_no_home_store_paths.py`.
- Edited: `deploy/systemd/mysite-{api,web,collector}.service` (d4); `api/tests/deploy/test_systemd_units_guard.py`
  (Step 11 a3) gains profiles PROD, BATCH, SLICE, PAPER, POWER `[STEP-11 SYNC]`; `refresh_htf.py` /
  `supervisor_store.py` budget-ledger default (K14); `deploy/README.md`; `scripts/pc-sync/README.md`;
  `process/context/{decisions,architecture,operating-instructions,current-state}.md` at UPDATE PROCESS.
- Sync owners: Step 1 (`mysite-research-worker` unit shape, compaction window), Step 8 (`discovery.env`), Step 10
  (`mysite-exec-paper`, `exec-paper.env`, Linux replacement for `register-exec-task.ps1` / `set-hl-agent-key.ps1`),
  Step 11 (`host_role`, guard profiles, power-watch shutdown alert, d4 lifting "strictly untouched"), Narrative and Pair
  Trading `[POST-MERGE SYNC]` (unit commands, schedules, env files, new tasks such as `mysite-attention-calibration`).

### i3. Guards

| Guard | Rule |
|---|---|
| `test_systemd_units_guard.py` (Step 11, extended) | Every file in `deploy/systemd/` matches exactly one profile. New PROD profile: `User=mysite` (or `mysite-deploy` for sync), `Slice=prod-core.slice`, the P set, a `MemoryMax=`, `ExecStart=` not `uv run`, `EnvironmentFile=` under `/etc/my_site/`; api/web bind only `100.x.y.z`; every non-listening unit has `SocketBindDeny=any`. BATCH: `Slice=research-batch.slice`, `IPAddressDeny=any` for the worker. PAPER: Step 10 mode flags, `exec-paper.env`, Step 11 H set. Retired names (`mysite-htf-refresh`, `mysite-perp-collector`, `mysite-route-feeder`) and any unknown name fail. |
| `test_linux_host_files_guard.py` | `deploy/linux/*` LF-only ASCII; `nftables.conf` has no `flush ruleset`, has `policy drop`, opens only 3000/8000 on `tailscale0`; no exposure words (`PUBLIC_EXPOSURE_WORDS`), no `0.0.0.0`; `unattended-upgrades` drop-in has `Automatic-Reboot "false"`; no secret-looking assignments. |
| `test_linux_sync_main.py` | d5 behaviours 1–8 against a temp repo and a fake `systemctl`. |
| `test_no_home_store_paths.py` | No new `LOCALAPPDATA` / `Path.home()` store default in `api/` outside an allowlist that names each existing one with its data-root override. |
| Unchanged and green | `test_deploy_config_shape.py`, `test_cloud_guard.py`, `test_resource_host_guard.py`, `test_git_flow_guard.py`, `test_no_github_data_jobs.py`, `test_live_checkout_safeguards_shape.py` (the Windows script stays until h8 + cleanup). |

### i4. Non-goals

Cloud or paid hosting of the site; a VPS of any kind for anything but a Step 11 dedicated exec host with spend approval
(D-42); a public URL, Funnel, `tailscale serve`, port forwarding; OpenSSH on the host; `systemd-creds`/TPM sealing and
full-disk encryption (r1); Kubernetes, Docker or any container runtime; a desktop environment; Wi-Fi as a link; running
`P4*` live on the shared laptop; a Tokyo relay host (≈ 230–260 ms RTT Namur–Tokyo is fine for daily and 4-hourly
cadences; only sub-second strategies would need it, and they are out of scope); automatic reboots; moving agent
worktrees onto the server.

### i5. Hard Exit Gate (all must pass before h8 sign-off)

| Gate | Test | Pass condition |
|---|---|---|
| X1 Static guards | i3 guards in CI | Green; each planted violation (a `0.0.0.0` bind, `flush ruleset`, a unit with no `User=`, `uv run` in `ExecStart=`, `mysite-htf-refresh.service`, `Automatic-Reboot "true"`, a `Path.home()` store default) fails red. |
| X2 Preflight | `host_preflight.py` on the laptop | Exit 0, `host_role = cohosted_p3`; listener check passes under the `cohosted_p3` rule (f4). |
| X3 Exposure | from a LAN device without Tailscale; from the phone with Tailscale on and off | LAN: 22/3000/8000 refused or dropped; phone on: site works; phone off: unreachable. |
| X4 Hardware | b3 A1–A7 | All pass; A1 watts recorded in `current-state.md`. |
| X5 Power loss | A3 with the real units | Alert, orderly stop in d7 order, WAL checkpoint, auto power-on, all units `active` ≤ 5 min, `PRAGMA integrity_check` `ok` on every DB. |
| X6 Data integrity | h5 | 0 SHA-256 mismatches; direction and confirmations chains `ok`; supervisor datasets and row counts equal to the PC's last export. |
| X7 Sync and watch | d5, d6 live | A real merge to `main` reaches the laptop within 15 min, the web swap serves the new build id; stopping `mysite-web` by hand triggers `web_unreachable`, restart and `RECOVERED`. |
| X8 Backups | g2 drill | Restore into a scratch root reads `ok`. |
| X9 Tests on the laptop | `uv run --project api pytest api/ -q`, `pnpm --filter web test`, `pnpm --filter web exec tsc --noEmit --incremental false` | Green apart from the saved baseline failures in `current-state.md`, and `test_trends_step_propagates_the_fetcher_exit_code` now green (V7). |
| X10 14-day hold | h8 | No rollback trigger, no unit in a restart loop, no OOM kill, Telegram digest daily. |

## Owner decisions and open questions

| # | Question | Status |
|---|---|---|
| Q1 | Where live trading runs once the laptop is the server: (A) laptop for `P3`, dedicated box for `P4*`; (B) laptop for all tranches, amending D-42 and Step 11; (C) no live on the laptop. | **Decided 10-12-26: A.** D-42 and Step 11 stay as written; the laptop replaces the Windows PC as the allowed co-hosted `P3` host; the second box is bought only when a strategy reaches `P4a`. Preflight roles `cohosted_p3` / `dedicated_exec` (f4) and the `P3` watchdog limit (a1) added at the owner's request. |
| Q2 | Which laptop (b2). Default recommendation: refurbished Dell Latitude 5450, 32 GB, 2 TB TLC+DRAM. | Open `[OWNER]`; purchase is owner spend. |
| Q3 | Router UPS (b2, g3). | Open, recommended. |
| Q4 | Backup target (g2): external encrypted drive vs pull to the Windows PC. | Open. |
| Q5 | Keep the old Tailscale address `100.112.66.11` for the laptop (f1). | Open, recommended if the admin console allows it `[SPIKE]`. |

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
[NautilusTrader on PyPI](https://pypi.org/project/nautilus-trader/); everything else (tariffs, TCO, idle watts,
battery ageing figures, laptop prices, Namur–Tokyo RTT) is taken from the owner's research document and marked as an
estimate.
