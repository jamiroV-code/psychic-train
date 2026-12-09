---
name: note:per-run-burst-vs-share
description: "Lesson (Medium): plans must check a job's per-run request burst against its host share window and the budget acquire timeout, not only the averaged rate"
date: 09-12-26
feature: pair-trading
---

# Per-run burst vs averaged share (lesson note)

- item: per-run-burst-vs-share (Medium, lesson from the Phase 05b go-live, 09-12-26)
- status: OPEN (process rule; fixed for github-releases)
- observation: github-releases read 10 repos per run while the `github.com` share is 6 requests / 60 s and the budget acquire timeout is 30 s. The averaged rate fit the share, but one run needed more tokens than the window gives inside the timeout, so every run ended `budget_exhausted` on the live collector. Tests and probes did not catch it (fixtures, single calls).
- **Fix applied:** rotation, max(1, share-1) urls per run with a persisted cursor (PR #277, `5c60ce53`); `last_success_at` 2026-12-09T13:19:23Z.
- **Rule for plans:** for every job, state the per-run burst (requests in one run) and check burst <= share tokens available within the acquire timeout (here: burst <= share per window, minus headroom for other users of the host). Averaged per-hour or per-day maths is not enough. PVL checks this for each new job on a shared host.
- **Owner:** every phase that adds a collector job (next: Phase 07 governance job on `hub.snapshot.org`).
