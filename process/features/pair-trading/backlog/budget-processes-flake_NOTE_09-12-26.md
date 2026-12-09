---
name: note:budget-processes-flake
description: "Backlog (Low): Linux CI test_budget_processes two-process share test failed once, passed on re-run"
date: 09-12-26
feature: pair-trading
---

# Two-process budget test failed once on Linux CI (backlog note)

- item: budget-processes-flake (Low, from the Phase 06 Stage 2b EVL, PR #271 head `4bcaadbe`, 08-12-26)
- status: OPEN (watch)
- reason: Linux CI `api/tests/.../test_budget_processes.py::test_two_processes_never_jointly_exceed_the_share` failed on the first attempt and passed on re-run of the failed job; the file is outside the Stage 2b diff, but the budget code it covers changed in PR #266 (`832b1ba5`: `REPLACE_RETRY_S` 10 s, `LOCK_STALE_S` 15 s).
- **Problem:** a two-process timing test that flakes can hide a real share overrun or make CI unreliable.
- **Source path:** `test_budget_processes.py`; the budget ledger changed in PR #266; process/features/pair-trading/active/pair-trading_16-11-26/phase-06-supply_REPORT_16-11-26.md (Stage 2b, item 6).
- **Fix option:** if it fails again, investigate the timing assumptions against the PR #266 retry and stale-lock windows (root cause before any retry or timeout change); until then, record each recurrence here.
