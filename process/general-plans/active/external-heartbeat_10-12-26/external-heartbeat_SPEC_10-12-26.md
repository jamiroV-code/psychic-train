# External heartbeat (dead-man's-switch): SPEC (draft for review)

Status: draft v2, not approved, no code written. **Target environment: the future dedicated server laptop (Android phone owner). The current work PC is only the dev and test host.** See section 10, which overrides conflicting earlier sections.
Inputs: [IDEA](external-heartbeat_IDEA_10-12-26.md), the external research file (`Documents\External Heartbeat Spec-Ready Research.md`), the boot-resilience spec (S1 start at boot) and local repo inspection on 10/12/2026.

## 1. Problem

On 10/12/2026 the PC lost power at 00:47. The stack stayed down until 07:28 (about 6.5 hours). Nobody was told, because all alerting (`deploy/watch-api.ps1`, the Telegram sender, the narrative bot) runs on the same PC. A monitor on the monitored host cannot report that host being off.

## 2. Goals and non-goals

**Goals**
- G1: An external service alerts the owner's phone when the PC stops sending heartbeats, including power loss, OS hang, WAN loss and a stalled Task Scheduler.
- G2: One recovery message states the downtime and the likely cause (power loss, BSOD, planned reboot, or network or watchdog stall).
- G3: The heartbeat can never harm local self-healing: it is bounded in time, fail-open and leaks no secrets.

**Non-goals:** hosting a monitor ourselves, changing application code, the start-at-boot fix (that is the boot-resilience spec, S1, and this spec depends on it), a UPS purchase.

## 3. Repo facts that resolve the research's open items

The research could not read the repo. These facts were verified locally:

| Research open item | Verified fact |
|---|---|
| Watchdog topology | `deploy/watch-api.ps1`, Task Scheduler `mysite-watch-api`, one run every 2 minutes, 5-minute execution limit, `MultipleInstances IgnoreNew`. It first waits for the Tailscale IP (`Wait-TailscaleIPv4`), then probes API, web and the pair collector via `uv run ... api.scripts.probe_api_health`, then restarts only the down tasks. |
| Task principal | `jamir`, `LogonType Interactive`, `RunLevel Limited`. It is **not** S4U and not SYSTEM, so the S4U DPAPI trap does not apply. It needs a logged-in session. |
| Secret pattern | DPAPI CurrentUser blob via `ConvertFrom-SecureString`, stored in `%LOCALAPPDATA%\my_site\*.dat`, outside the repo. Examples: `telegram.dat`, with `set-telegram-key.ps1` (`-Prompt`, `-FromClipboard`, `-Status`, `-Remove`) and `Import-TelegramConfig` in `_common.ps1`. |
| curl baseline | `C:\Windows\System32\curl.exe` is 8.13.0 with Schannel and AsynchDNS. Confirmed on this host. |
| Telegram | Bot alerts already exist (`Send-DeployAlert`, the Python sender). |
| Registration | `deploy/register-tasks.ps1 -IncludeWatchdog`, guard test `api/tests/deploy/test_deploy_config_shape.py`. |

**Consequence:** the existing `watch-api` trigger also needs a logon session. While nobody is logged in after a reboot, the heartbeat does not fire either. That is the correct behaviour for a dead-man's-switch (silence means "stack not up"), and it means the external alert will fire in exactly the situation of 10/12. Fixing the boot-time start (boot-resilience S1) then makes the heartbeat resume on its own.

## 4. Decisions

| ID | Decision | Rationale |
|---|---|---|
| D1 | **Provider: Healthchecks.io hosted free (Hobbyist)**, `https://hc-ping.com/`. | 20 checks, native Telegram, ntfy, Pushover and email, "downtime lasted ..." in recovery messages, EU hosting, BSD self-host exit path with the same API. Better Stack's free tier lacks Telegram and webhooks. Cronitor discards POST bodies. UptimeRobot has no free heartbeats. Self-hosted Kuma needs a VPS plus its own monitoring. |
| D2 | **Two checks:** `host` (the watchdog ran and the network is up) and `api` (the probe passed). | Separates "PC or WAN down" from "stack broken", at no cost. |
| D3 | **Ping-key plus slug URLs** (`https://hc-ping.com/<ping-key>/<slug>`). One secret stored, `?create=1` never used. | One secret to store and rotate for two checks. |
| D4 | **Schedule: Simple, Period 2 min, Grace 10 min.** | Absorbs about 5 missed cycles (boots, rebuilds, `sync-main`). Detection takes about 10 to 12 minutes. The spec accepts that a quick reboot under 10 minutes sends no alert. |
| D5 | **Check settings:** "Only POST" allowed, and no `?create=1`. | Blocks GET link-preview bots from faking a ping. |
| D6 | **Transport: `curl.exe` with `--disable --config -`,** `--max-time 5`, no retries, redirects off (the default), URL passed on stdin. | Wall-clock bound even under a DNS blackout. PowerShell 5.1 `Invoke-RestMethod` can stall 15 seconds or more regardless of `-TimeoutSec`. Keeps the secret out of process command lines. |
| D7 | **Secret storage:** same DPAPI CurrentUser pattern as `telegram.dat`. A new `%LOCALAPPDATA%\my_site\heartbeat.dat` with `deploy/set-heartbeat-key.ps1` (`-Prompt`, `-FromClipboard`, `-Status`, `-Remove`). | Matches the repo convention. Valid because the principal is the interactive user. If tasks are ever moved to S4U, this must change to LocalMachine DPAPI plus an ACL (recorded as a risk). |
| D8 | **Alerts:** Telegram primary, email as fallback (with reminders). | Provider diversity. Telegram does not repeat while down. Email covers a Telegram outage. |
| D9 | **Urgent paging is optional and OS-dependent,** pending the owner's phone OS. Android: ntfy priority 5 with a random 128-bit topic. iPhone: Pushover Emergency (repeats until acknowledged). | ntfy's iOS critical-alert support is unreleased. |
| D10 | **Boot forensics are written locally** (see 6.4), with the summary also sent to Telegram and as a `/log` ping. | The free tier keeps only the last 100 pings per check (about 3h20m at 2-minute cadence), so the ping log is not durable evidence. |

## 5. Requirements

### 5.1 Heartbeat helper (`deploy/_common.ps1`)

- R1: `Send-Heartbeat -Check host|api [-Signal ''|fail|log] [-Body <string>]` returns a boolean and never throws.
- R2: Reads and decrypts `heartbeat.dat` inside the narrowest scope and clears the plaintext in `finally`. Absent or unreadable secret means skip silently (log once per run "heartbeat not configured").
- R3: Validates the URL before sending: scheme `https` and host exactly `hc-ping.com`. Otherwise it refuses.
- R4: Calls `C:\Windows\System32\curl.exe` by full path, with the URL on stdin. Method POST, `--max-time 5`, `--fail`, `--silent`, `--show-error`, no retries, no redirect following. Sets `$ErrorActionPreference = 'Continue'` locally, so native stderr cannot raise a terminating error in the caller, and checks `$LASTEXITCODE`.
- R5: Treats the response body `OK` as success. A body of `OK (not found)` is a misconfiguration, logged as a warning.
- R6: Logs only a scrubbed result (`heartbeat host ok|failed (curl exit N)`). All log and error text passes through a scrubber that removes any `hc-ping.com/...` substring. No `-Verbose` anywhere near the call.
- R7: Total added time per call is at most about 6 seconds, even with DNS or the network blackholed.

### 5.2 Ping placement in `watch-api.ps1`

- R8: **host ping:** sent first in the run, before `Wait-TailscaleIPv4` and the probe. It proves the PC, the scheduler, the network and the watchdog are alive, independent of Tailscale.
- R9: **api ping:** sent only after the final probe result is healthy (including after a successful restart-and-reprobe). If the stack stays unhealthy after the restart attempt, send `/fail` with a short body (which targets are down), so the alert is immediate and not delayed by grace.
- R10: Neither ping may delay or skip any existing restart logic or the existing Telegram alerts. Failures are swallowed.
- R11: Steady-state pings carry no body. No `/start` signals.
- R12: `-DryRun` prints which pings would be sent, without sending and without decrypting the secret.

### 5.3 Boot-recovery report (depends on boot-resilience S1)

- R13: On the first `watch-api` run after a new boot (detected by comparing `LastBootUpTime` against a small state file in `%LOCALAPPDATA%\my_site`), classify the previous shutdown from the System log:

| Observed | Classification |
|---|---|
| 41 and 6008, `BugcheckCode` 0, `PowerButtonTimestamp` 0, no 1074 | power loss (sudden) |
| 41 and 6008, `BugcheckCode` not 0 | blue screen (print the code in hex) |
| 41 and 6008, `PowerButtonTimestamp` not 0 | forced power-button reset |
| 1074 and 6006, no 6008 | planned reboot (record the initiating process) |
| 1074 and 6008 without 6006 | planned reboot that hung |
| no new boot, but the monitor went down | network or watchdog stall |

- R14: Strip the invisible U+200E character (and other format characters) from event timestamps before parsing. Fall back to the raw string if parsing still fails.
- R15: Write the result as one line to a durable local log (`%LOCALAPPDATA%\my_site\logs`), send a one-message Telegram summary (cause, boot time, estimated offline minutes) and send a `/log` ping with the same text, under 2 KB.
- R16: Read access to the System log must work without administrator rights (verified: the default channel permissions allow it).
- R17: Treat the service's reported downtime as a lower bound (detection lag of about 10 minutes). Event 6008 and `LastBootUpTime` are the authoritative timeline.

### 5.4 Provider configuration (manual, documented in `deploy/README.md`)

- R18: Create a project and two checks, `host` and `api`, each with Simple schedule, period 2 min, grace 10 min and "Only POST". Do not enable `?create=1`.
- R19: Connect Telegram (and email, with reminders) integrations.
- R20: On setup, verify whether revoking the project ping key affects existing check URLs, and record the result in the README.
- R21: Rotation runbook: revoke the key, create a new one, run `set-heartbeat-key.ps1`. Treat the ping key as a bearer secret. Anyone holding it can forge success pings and hide an outage.

## 6. Out of scope for this spec but linked

- Boot-resilience S1 (auto-login or a startup trigger), S4 (diagnose the power loss) and a UPS.
- Watching `narrative-bot` and `collector` in `watch-api` (their own check could be added later with the same helper).

## 7. Acceptance and verification

| ID | Test | Pass |
|---|---|---|
| VT-01 | Run the helper under the scheduled-task principal. | curl exit 0, body exactly `OK`, check turns up. |
| VT-02 | Send a plain GET to the ping URL. | Rejected or ignored (Only POST). Zero occurrences of the URL, key or slug in logs, transcripts or process command lines. |
| VT-03 | Blackhole DNS and port 443, then run the helper with the caller's `$ErrorActionPreference = 'Stop'`. | Returns within 6 seconds, no terminating error, restart logic still runs. |
| VT-04 | Run the task after a cold reboot and a logoff and logon cycle. | Decrypts the secret with no "data is invalid" errors. |
| VT-05 | Disable `mysite-watch-api` for 11 minutes, then re-enable. | Telegram and email report DOWN within about 12 minutes. UP message arrives with the downtime duration, exactly one of each. |
| VT-06 | Force an unhealthy API that the restart cannot fix. | `/fail` is sent and the alert is immediate, with the body naming the failed target. |
| VT-07 | Unit-test the classifier with U+200E-tainted 6008 strings and the event 41 variants. | Correct classification for power loss, blue screen, forced reset and planned reboot. Local log, Telegram and `/log` all written. |
| VT-08 | Unplug and replug a laptop on AC (or hard power off), then boot. | Alert within about 12 minutes of power-off. After boot (with S1) a recovery summary shows "power loss". |
| VT-09 | Repo guard test. | `register-tasks` and `watch-api` shape unchanged except for the added calls. No ping URL pattern (`hc-ping.com/`) is committed anywhere. `.gitignore` already excludes `.env` and local data, and the secret lives outside the repo. |

## 8. Risks

| Risk | Mitigation |
|---|---|
| Healthchecks.io has a single operator and may have an outage. | Fail-open 5-second helper, provider-agnostic URL (a one-secret change moves it to a self-hosted instance), and a status page check. |
| The ping key leaks. | stdin-only URL, no `-Verbose`, scrubbed logs, host allowlist, rotation runbook (R21). |
| S4U or a password-less task later breaks CurrentUser DPAPI. | VT-04 guard. If tasks move off the interactive principal, switch to LocalMachine DPAPI with an ACL. |
| False alarm during long `sync-main` rebuilds. | 10-minute grace. Review after the first week of real alerts. |
| iPhone user expects ntfy to wake them overnight. | Ask the owner's OS (decision D9) and use Pushover Emergency if iOS. |
| A recovery alert under-reports downtime by about 10 minutes. | R17: documented as a lower bound, with Windows events as the truth. |


## 9. Owner answers (10/12/2026)

- Phone is **Android**.
- Alerts must **break through Do Not Disturb**.
- A server laptop is **still to be bought**. Systems are designed for that machine, not for the work PC. Tools are built and tested now, then deployed on the server.

## 10. Re-targeting to the dedicated server laptop (overrides earlier sections where they conflict)

### 10.1 What changes versus the work-PC assumptions

| Earlier assumption (work PC) | Server-laptop design |
|---|---|
| Tasks start At log on, as an interactive user. Needs auto-login (boot-resilience S1 option A). | **Tasks start At startup**, run whether the user is logged on or not, with a stored password (`LogonType Password`), no auto-login and no desktop session. Built in from the first day on a clean machine. |
| Heartbeat secret via DPAPI CurrentUser, valid because the task is interactive. | Same DPAPI CurrentUser pattern **stays valid** because the principal is `LogonType Password`, **not S4U**. Registration script must refuse "do not store password". VT-04 (cold boot, nobody logged in) becomes mandatory. |
| Machine and user names (`DESKTOP-3QG46B4`, `jamir`) implied. | Nothing hardcoded. Hostname, user, data root and paths come from `deploy\config.psd1`. |
| One machine runs the stack. | During the transition two machines could ping. **Each machine has its own checks** (slugs `<hostname>-host` and `<hostname>-api`, from config). The work PC must never ping the server's checks, or it would hide a server outage. At cutover, pause or delete the work-PC checks. |
| Power loss means the PC dies. | A laptop has a battery, which acts as a built-in UPS. The tooling uses it (10.3). |

### 10.2 Server-laptop provisioning checklist (a runbook in `deploy/README.md`, part of this work)

1. **BIOS:** "Restore on AC power loss: Power On" (if offered), and a battery charge limit of about 80% for an always-plugged-in laptop (ASUS and Lenovo offer this).
2. **Windows power:** sleep and hibernate set to Never on AC and battery, **lid close action: Do nothing**, Fast Startup off, disk never sleeps, network adapter power saving off.
3. **Windows Update:** set active hours and restart behaviour so that an update reboot is expected and the stack restarts alone (the reboot must be covered by the grace period).
4. **Dedicated local account** for the stack (not the owner's daily account), password set, tasks registered with that account.
5. **Task registration** in `register-tasks.ps1` gains an `-AtStartup` mode: At startup trigger with a short delay (about 30 seconds, so the network is up), `Password` logon type (password prompted once and never stored in the repo), restart-on-failure kept. The default mode (At log on) stays for the work PC.
6. **Network:** Ethernet preferred over Wi-Fi. Tailscale installed as a service (starts before login).
7. **Secrets:** DPAPI blobs do not move between machines. Re-run `set-telegram-key.ps1`, `set-heartbeat-key.ps1` and the other key scripts **while logged in as the service account**, then verify with `-Status`.
8. **Remote access** (Tailscale SSH or RDP) so a broken server can be fixed without a monitor.
9. **BitLocker:** if enabled, use TPM-only unlock (no PIN), otherwise the server waits for a PIN at boot and never comes back unattended.

### 10.3 New laptop-specific behaviour: battery awareness

- R22: Each `watch-api` run reads the battery state (`Win32_Battery`: `BatteryStatus` and `EstimatedChargeRemaining`).
- R23: On the first run where mains power is gone (running on battery), send **one** Telegram message: "Server on battery, N%". On return to AC, one "mains restored" message. This warns about outages **before** the machine dies, and works because the laptop stays alive.
- R24: If on battery and the charge is at or below a threshold (default 25%, configurable), send the `api` check a **`/fail`** with body `on_battery N%`. That alerts you immediately, without waiting for the grace period, and before the laptop shuts off.
- R25: The boot-recovery classifier (5.3) adds a cause **"power loss, battery empty"** when the shutdown follows an on-battery period (the last state file shows on battery with a low charge), and "power loss, sudden (no battery state recorded)" otherwise.
- R26: When mains power returns, no extra action is needed, because with the BIOS option set the machine starts and the At startup tasks bring the stack back.

### 10.4 Updated decisions (Android, DND break-through)

| ID | Update |
|---|---|
| D4 (revised) | **Period 2 min, Grace 8 min** (detects in about 8 to 10 min). A dedicated server restarts with At startup tasks and no login wait, so 8 minutes covers a normal reboot. Review after the first month, and raise to 10 if Windows Update reboots cause false alarms. |
| D8/D9 (revised) | Three independent paths, all on the free Healthchecks.io plan: **(1) Telegram** (primary, full detail), **(2) ntfy, priority 5 (urgent)** with the Android app's "Override Do Not Disturb" enabled for that topic, using a random topic name of at least 128 bits (the free public server has no auth), **(3) email**, with reminders while down. |
| D9b (new) | **Optional upgrade: Pushover Emergency** if a single push that repeats every few minutes until acknowledged is wanted. It works on Android and breaks through Do Not Disturb. Price and terms have not been verified; check before buying. Not needed for the first release. |
| D9c (new) | Telegram does not repeat alerts while down. Android can be set to let the Telegram channel for that chat bypass Do Not Disturb (per-chat notification channel setting). Verify on the owner's phone during VT-05. |
| D11 (new) | **Everything the helper needs is config-driven** (slug prefix, thresholds, curl path). The server and work PC run the same code. |

### 10.5 Resolved open questions

| Question | Answer based on the server-laptop target |
|---|---|
| 1. Phone OS and Do Not Disturb | Android. ntfy priority 5 with Do Not Disturb override, plus Telegram and email. Pushover Emergency is an optional upgrade (D9b). |
| 2. Two checks? | **Yes**, one `host` and one `api` per machine, named by hostname. |
| 3. Grace? | **8 minutes** on the server (D4). |
| 4. Boot report in the first release? | **Yes.** On a headless server it is the only way to learn why it rebooted. Include the battery causes (R25). |
| 5. Does start-at-boot ship first? | **It ships together with, and as part of, this work** (10.2 items 4 and 5), as the At startup registration mode. Auto-login is **not** used on the server. The work PC keeps the logon trigger. |

### 10.6 Build and test plan (what can be done before the laptop exists)

1. **Now, on the work PC:** build and test the heartbeat helper, `set-heartbeat-key.ps1`, the classifier (unit tests with mock events), the battery reader (mocked) and the config keys. Use a **separate test project** on Healthchecks.io, not the production checks. Run VT-01, 02, 03, 05, 07, 09.
2. **Now:** write `-AtStartup` mode in `register-tasks.ps1` and its guard test. Do a dry run only on the work PC (`-DryRun`), and don't re-register the work PC's live tasks.
3. **When the laptop arrives:** follow the provisioning checklist (10.2), create the production checks with the server hostname, run VT-04 (cold boot, nobody logged in), VT-05, VT-08 (unplug mains, verify the battery alert) and the battery-empty classification.
4. **Cutover:** move the stack, pause the work-PC checks, and update the runbook.

### 10.7 New risks

| Risk | Mitigation |
|---|---|
| The password-based task registration fails or the password changes. | The service account password never expires, and registration is documented. VT-04 catches it. Telegram alert from the heartbeat itself notices (silence). |
| A server on Wi-Fi drops or sleeps its adapter. | Ethernet, adapter power saving off, host ping doesn't depend on Tailscale. |
| Battery swells or degrades when always at 100%. | Charge limit about 80% (10.2 item 1), and a yearly battery report review. |
| BitLocker with a PIN blocks unattended boot. | TPM-only (10.2 item 9). |
| Work PC pings the server's checks. | Per-hostname slugs (10.1). |

## 11. Remaining decisions for the owner

1. Which laptop model? The BIOS options in 10.2 (restore on AC, charge limit) depend on the vendor, so check before buying. ASUS, Lenovo ThinkPad and Dell business models all have both.
2. Should the dedicated service account be a local account (recommended) or your Microsoft account?
3. Do you want the optional Pushover repeat alerts, or are Telegram plus ntfy priority 5 plus email enough to start?
4. Approve moving from draft to PLAN for the parts that can be built now (10.6 steps 1 and 2)?
