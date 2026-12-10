# Phase 09 - Baseline B9 (S1, Validate Contract V2, 10-12-26)

Commit: `aafcca1c` (`main`, branch start of `claude/pair-trading-p09-proof`), worktree
`C:/Users/jamir/Documents/my_site-pair-trading`, Windows, before any Phase 09 edit.

| Gate | Command | Result |
|---|---|---|
| Pair Trading + guards | `uv run --project api pytest api/tests/pair_trading api/tests/tooling_guards -q` | 1722 passed, 1 skipped, 9 deselected (19:16) |
| Full API | `UV_FROZEN=1 uv run --project api pytest api/ -q` (single process) | 7710 passed, 2 failed, 34 skipped, 14 deselected (1:18:25) |
| Vitest | `pnpm --filter web test` | 105 files, 1037 passed |
| Types | `pnpm --filter web exec tsc --noEmit --incremental false` | exit 0 |
| Pair Trading E2E set | V4 line 7 | not run at S1 (S7/S8 not reached; Main decision 10-12-26); Phase 07 EVL reference 53 passed |

Pre-existing full-suite failures (same two as `f1512e4c`; not Phase 09):

- `api/tests/data/attention/test_browser_session.py::test_real_reddit_day_guard_cli_vs_worker_atomic_and_survives_restart`
- `api/tests/scripts/test_seed_narrative_fixture.py::test_seed_writes_what_the_manifest_says_via_the_real_readers`
  (`_duckdb.Error: TProtocolException: Invalid data`)

A later gate fails Phase 09 only on a failure beyond this list.
