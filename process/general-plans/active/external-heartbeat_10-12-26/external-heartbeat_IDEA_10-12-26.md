# External heartbeat (dead-man's-switch): IDEA for research

Status: idea only, not approved, no code written. Related: boot-resilience spec (S1 start at boot, S3 recovery message).

## Problem

On 10/12/2026 the PC lost power at 00:47 and the Telegram bot died with it. The stack stayed down until 07:28, because every `mysite-*` task starts only At log on and auto-login is off. Nothing told the owner, because the alerting (`deploy/watch-api.ps1` and the Telegram sender) runs on the same PC. A monitor that lives on the monitored machine cannot report that machine being off.

## Idea

Invert the alert. An **external service expects a ping** from the PC at a regular interval. When pings stop for longer than a grace period, the **service** sends the alert to the owner's phone.

1. `deploy/watch-api.ps1` already runs every 2 minutes and probes `/api/health` (plus web, pair collector). When the probe is healthy, it also does one HTTPS GET to a heartbeat URL (a `Send-Heartbeat` function in `deploy/_common.ps1`, with a short timeout and failures swallowed and logged).
2. Unhealthy probe means no ping. This also catches "PC on but stack broken".
3. The external service has a period of about 2 minutes and a grace period of about 10 minutes, to absorb reboots and `sync-main` rebuilds.
4. It notifies through a channel that does not depend on the PC: Telegram (the service's own bot integration), email or push.
5. Optional: a start and fail signal (`/start`, `/fail`) from the boot and recovery job, so the service can show downtime duration.
6. The heartbeat URL is a secret, because anyone with it can fake pings. It is stored with the existing DPAPI key mechanism (like the Telegram key via `set-telegram-key.ps1`), never in a file or commit. Add a `set-heartbeat-key.ps1` in the same style.

## Questions for the research agent

- Provider comparison for this use case: healthchecks.io (free tier limits, Telegram integration, grace and period handling, `/fail` and `/start`), UptimeRobot heartbeat monitors, Better Stack, Cronitor, and any self-hosted option only if it runs off-PC (e.g. a small VPS).
- Does it support Telegram or push to a phone natively, with repeat reminders while still down, and an "up again" notice with the downtime duration?
- Free-tier limits: number of checks, ping retention, alert channels, minimum period.
- Security: URL secrecy, ping-spoofing risk, rotating the URL, and whether a ping can carry a small body (e.g. uptime or the last-boot reason).
- Windows and PowerShell 5.1 details: `Invoke-WebRequest` / `Invoke-RestMethod` timeouts, TLS 1.2, behaviour with no network (the watchdog currently waits for the Tailscale IP via `Wait-TailscaleIPv4`).
- Should the PC be pinged only when healthy, or always, with a separate health signal?
- Other off-box options: the owner's phone or another always-on device pinging the Tailscale URL, or a free cloud monitor checking a public endpoint (the site is Tailscale-only today).

## Acceptance sketch

- Stop `watch-api` or power off the PC and a phone alert arrives within about 10 minutes, without the PC.
- Exactly one "down" and one "recovered" message per incident.
- The heartbeat URL is never in git, logs or a script argument.
- A heartbeat failure never breaks the watchdog's restart logic.
