# REPORT: narrative-onboarding-followup-a

## 1. Task ID
`narrative-onboarding-followup-a` (slice A: live fixes, WP0–WP8, steps 1–66)

## 2. Outcome
`partial` (in progress — WP0–WP6 complete; Draft PR #289 open; proceeding to WP7)

## 3. Summary
- **WP0–WP5 (steps 1–48):** Baseline, pass record + key registry + AST guard, Draft PR #289, settings + pure clock + 23:00–08:00 delivery window, Trends no-hold + `trends_select.select` + `requeued` + migration, Wikipedia verdict + shared `WikimediaGate`, rotating bot log + `/status` + digest stuck line.
- **WP6 (steps 49–55):** Built table-driven `venue_classifier.py` (SPEC B4), updated `spot_volume.py` fetchers (Kraken XBT/XDG aliases and closed rate-limit reasons, Binance 400 JSON code `-1121`), built `venue_status.py` (`attention/_status/spot_volume_last_run.json`, `VenueReport`, `VENUE_WIDE_MIN_ATTEMPTED=2`, 36h staleness, closed-vocabulary `build_reason`), and built `venue_client.py` (IPv4 `0.0.0.0` `httpx.HTTPTransport` factory).
- WP6 gates passed: `test_venue_classifier.py` + `test_spot_volume.py` (53 passed), `test_venue_status.py` + `test_llm_onboarding_status.py` (25 passed), `test_spot_volume.py` + `test_freshness_coverage_guards.py` (46 passed).

## 4. Files changed
- WP0–WP5 files plus:
- `api/data/attention/venue_classifier.py` (new; WP6)
- `api/data/attention/venue_status.py` (new; WP6)
- `api/data/attention/venue_client.py` (new; WP6)
- `api/data/attention/spot_volume.py` (WP6 Kraken aliases/rate-limit strings, Binance 400 code)
- `api/tests/data/attention/test_venue_classifier.py` (new; WP6)
- `api/tests/data/attention/test_venue_status.py` (new; WP6)
- `api/tests/data/test_spot_volume.py` (WP6 `_handler` XBTUSD + 5 pacing/IPv4 tests)

## 5. Commits
- Branch: `claude/narrative-onboarding-followup-a` (Draft PR #289)
- `129ed8ee` — WP0 baseline, validate contract, and initial report
- `53b0fc66` — WP1 pass record, key registry, and AST branch guard
- `7c6bd066` — WP2 optional settings keys and pure pass clock
- `c56828f0` — WP3 Trends no-hold, campaign verdicts, requeued state, and migration
- `39fe9b5f` — WP4 Wikipedia verdict fixes and shared WikimediaGate
- `bfd74a5a` — WP5 bot rotating log, /status renderer, and digest stuck line
- WP6 commit: pending commit immediately after this update

## 6. Tests run

| Command | Result | UTC Timestamp | Commit SHA |
|---|---|---|---|
| WP0–WP5 gates | All green (up to 2714 passed) | 2026-12-12T07:19:09Z | `bfd74a5a` |
| Step 50 gate (`test_venue_classifier.py`, `test_spot_volume.py`) | 53 passed | 2026-12-12T07:22:00Z | working tree |
| Step 52 gate (`test_venue_status.py`, `test_llm_onboarding_status.py`) | 25 passed | 2026-12-13T14:15:47Z | working tree |
| Step 54 gate (`test_spot_volume.py`, `test_freshness_coverage_guards.py`) | 46 passed | 2026-12-13T14:17:20Z | working tree |
| Step 55 venue gate (`test_venue_classifier.py`, `test_venue_status.py`, `test_llm_onboarding_status.py`) | 57 passed | 2026-12-13T14:17:20Z | working tree |

## 7. Tests NOT run
- Full `api/` suite (`pytest api/ -q`): reserved for Step 64 (full-suite budget: 1).
- WP7–WP8 step gates: not yet implemented.

## 8. Deviations
- None in code or plan.

## 9. Blockers
- None.

## 10. Follow-up
- **WP6 tests added:** `test_venue_classifier.py` (22 tests), `test_venue_status.py` (12 tests), 5 pacing/IPv4 tests in `test_spot_volume.py`.
- Next: WP7 (steps 56–60) — Venue job pacing, day-scoped facts, bounded retry/stop, and 5-branch supervisor adapter result.

## 11. Context cost
- Files loaded: WP0–WP5 set plus `test_logbook_and_hardening.py` (lines 600–660), `test_freshness_supervisor.py` (tail).
- Approximate tokens loaded: ~115k.
- Tools available: file read/write/edit, PowerShell command runner (`run_command`), git, gh, uv, pnpm.
